"""Bounded, on-demand ARIB carousel decoder. Never blocks the TV encoder."""
from collections import deque
import json
import os
from pathlib import Path
import queue
import shutil
import subprocess
import threading
import time
from mheg5 import CarouselTransport, MhegSession

DECODER = Path(__file__).with_name('bml-decoder.cjs')
NODE = os.getenv('BML_NODE', 'node')
TYPES = {'pmt', 'programInfo', 'currentTime', 'bit', 'pcr',
         'moduleDownloaded', 'moduleListUpdated', 'esEventUpdated'}
MAX_BYTES = 32 * 1024 * 1024
INPUT_BLOCK = 32768
INPUT_BLOCKS = 512  # At most 16 MiB; seekable HTTP input can arrive in bursts.


class DataSourceError(ValueError):
    """A fixed, credential-free configuration message from the resolver."""


def available():
    return bool(shutil.which(NODE) and DECODER.is_file())


class DatacastSession:
    def __init__(self, service_id=None):
        self.lock = threading.RLock()
        self.cache = {}
        self.ring = deque()
        self.cache_bytes = self.ring_bytes = self.sequence = 0
        self.input_bytes = 0
        self.closed = False
        self.error = None
        self.created = time.monotonic()
        self.queue = queue.Queue(maxsize=INPUT_BLOCKS)
        env = {key: os.environ[key] for key in ('PATH', 'LANG', 'TZ') if key in os.environ}
        if service_id is not None:
            if type(service_id) is not int or not 1 <= service_id <= 65535:
                raise ValueError('Invalid BML service ID.')
            env['BML_SERVICE_ID'] = str(service_id)
        self.proc = subprocess.Popen([NODE, '--max-old-space-size=192', str(DECODER)],
                                     env=env,
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL)
        threading.Thread(target=self._write, daemon=True).start()
        threading.Thread(target=self._read, daemon=True).start()

    def push(self, block):
        if self.closed or self.error:
            return
        try:
            for offset in range(0, len(block), INPUT_BLOCK):
                chunk = block[offset:offset + INPUT_BLOCK]
                self.queue.put_nowait(chunk)
                self.input_bytes += len(chunk)
        except queue.Full:
            self._fail('Data decoding could not keep up. Close and reopen Data broadcast.')

    def _fail(self, message):
        self.error = message
        if self.proc.poll() is None:
            self.proc.terminate()

    def _write(self):
        try:
            while not self.closed and not self.error:
                try:
                    block = self.queue.get(timeout=.5)
                except queue.Empty:
                    continue
                self.proc.stdin.write(block)
                self.proc.stdin.flush()
        except (OSError, ValueError):
            pass
        finally:
            try:
                self.proc.stdin.close()
            except (OSError, ValueError):
                pass

    def accept(self, message):
        kind = message.get('type')
        if kind not in TYPES:
            return
        size = len(json.dumps(message, ensure_ascii=False).encode())
        if size > 8 * 1024 * 1024:
            raise ValueError('Data module exceeded the size limit.')
        component = message.get('componentId')
        key = (kind, component, message.get('moduleId'))
        with self.lock:
            if kind == 'moduleListUpdated':
                valid = {(m['id'], m['version']) for m in message.get('modules', [])}
                for old_key, (_, old, old_size) in list(self.cache.items()):
                    if old_key[:2] == ('moduleDownloaded', component) and (
                        old.get('dataEventId') != message.get('dataEventId') or
                        (old['moduleId'], old['version']) not in valid):
                        self.cache_bytes -= old_size
                        del self.cache[old_key]
            previous = self.cache.get(key)
            if previous and previous[1] == message:
                return
            total = self.cache_bytes + size - (previous[2] if previous else 0)
            if total > MAX_BYTES or (key not in self.cache and len(self.cache) >= 2048):
                raise ValueError('Data broadcast exceeded the memory limit.')
            self.sequence += 1
            entry = (self.sequence, message, size)
            self.cache[key] = entry
            self.cache_bytes = total
            self.ring.append(entry)
            self.ring_bytes += size
            while len(self.ring) > 512 or self.ring_bytes > MAX_BYTES:
                self.ring_bytes -= self.ring.popleft()[2]

    def _read(self):
        try:
            while not self.closed:
                line = self.proc.stdout.readline(8 * 1024 * 1024 + 1)
                if not line:
                    break
                if len(line) > 8 * 1024 * 1024:
                    raise ValueError()
                self.accept(json.loads(line))
        except (ValueError, KeyError, TypeError, OSError):
            self._fail('The data broadcast could not be decoded safely. Close and reopen it.')
        finally:
            self.proc.stdout.close()
            if not self.closed and not self.error:
                self.error = 'The data decoder stopped. Close and reopen Data broadcast.'

    def diagnostics(self):
        with self.lock:
            pmt = next((entry[1] for key, entry in self.cache.items() if key[0] == 'pmt'), None)
            return {'input_bytes': getattr(self, 'input_bytes', 0), 'pmt': pmt is not None,
                    'bml_component': bool(pmt and any(c.get('streamType') == 13 and c.get('dataComponentId') == 12 for c in pmt.get('components', []))),
                    'modules': sum(key[0] == 'moduleDownloaded' for key in self.cache),
                    'carousel': any(key[0] == 'moduleListUpdated' for key in self.cache)}

    def snapshot(self, after=0):
        with self.lock:
            reset = not after or (self.ring and after < self.ring[0][0] - 1)
            priority = {'programInfo': 0, 'bit': 1, 'pmt': 2, 'currentTime': 3, 'pcr': 4, 'moduleListUpdated': 5, 'moduleDownloaded': 6, 'esEventUpdated': 7}
            entries = sorted(self.cache.values(), key=lambda e: (priority[e[1]['type']], e[0])) if reset else [e for e in self.ring if e[0] > after]
            modules = any(key[0] == 'moduleDownloaded' for key in self.cache)
            status = ('Data broadcast received' if modules else
                      'No BML carousel received yet. This channel may not carry data broadcasting.'
                      if time.monotonic() - self.created > 25 else 'Receiving data broadcast…')
            return {'sequence': self.sequence, 'reset': bool(reset), 'events': [e[1] for e in entries],
                    'status': self.error or status, 'error': bool(self.error)}

    def close(self):
        self.closed = True
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=2)


class DataReceiver:
    """Prefer the existing channel feed; recover BML from a service-scoped mux."""
    def __init__(self, fallback=None, identity=None):
        self.lock = threading.RLock()
        self.closed = threading.Event()
        self.decoder = DatacastSession()
        self.generation = 1
        self.source = 'channel'
        self.error = None
        self.fallback = fallback
        self.identity = identity
        self.created = time.monotonic()
        self.transport = CarouselTransport(self._mheg_service, self._mheg_section)
        if fallback:
            threading.Thread(target=self._monitor, daemon=True).start()

    def push(self, block):
        with self.lock:
            if self.source == 'channel' and not self.closed.is_set():
                self._push(block)

    def _push(self, block):
        self.transport.push(block)
        if not isinstance(self.decoder, MhegSession):
            self.decoder.push(block)

    def _mheg_service(self, service, components):
        if self.closed.is_set():
            return
        if not components:
            if isinstance(self.decoder, MhegSession):
                old, self.decoder = self.decoder, DatacastSession(service_id=service['serviceId'])
                self.generation += 1
                old.close()
            return
        try:
            decoder = MhegSession()
        except RuntimeError as exc:
            self.error = str(exc)
            return
        old, self.decoder = self.decoder, decoder
        self.generation += 1
        decoder.send(service)
        old.close()
        if self.identity or self.fallback:
            # Pass profiles may rewrite the TS SID to 1. Resolve the original
            # programme identity without blocking the video feed or opening a mux.
            def identify():
                try:
                    if self.identity:
                        identity = self.identity()
                    else:
                        factory, sid = self.fallback()
                        identity = {'serviceId': sid}
                        if callable(getattr(factory, 'mheg_identity', None)):
                            identity.update(factory.mheg_identity())
                    with self.lock:
                        if self.decoder is decoder and not self.closed.is_set():
                            decoder.send({**service, **identity})
                except Exception:
                    with self.lock:
                        if self.decoder is decoder:
                            self.error = 'MHEG-5 could not resolve this channel service. Check Tvheadend API permissions and its service mapping.'
            threading.Thread(target=identify, daemon=True).start()

    def _mheg_section(self, section):
        if isinstance(self.decoder, MhegSession):
            self.decoder.send(section)

    def key(self, key):
        with self.lock:
            if self.closed.is_set() or not isinstance(self.decoder, MhegSession):
                raise ValueError('MHEG-5 is not active for this playback session.')
            self.decoder.key(key)

    def _monitor(self):
        while not self.closed.wait(.5):
            state = self.decoder.diagnostics()
            age = time.monotonic() - self.created
            if state['modules'] or (state.get('mheg_component') and state['carousel']):
                return
            if (state['pmt'] and not state['bml_component'] and not state.get('mheg_component') and age > 2) or age > 12:
                self._original_mux()
                return

    def _original_mux(self):
        try:
            with self.lock:
                if self.closed.is_set():
                    return
                self.source = 'preparing_mux'
            factory, service_id = self.fallback()
            if self.closed.is_set():
                return
            decoder = DatacastSession(service_id=service_id)
            with self.lock:
                if self.closed.is_set():
                    decoder.close()
                    return
                old, self.decoder = self.decoder, decoder
                self.generation += 1
                self.source = 'original_mux'
                self.transport = CarouselTransport(self._mheg_service, self._mheg_section, service_id)
            old.close()
            started = time.monotonic()
            with factory() as stream:
                while not self.closed.is_set() and not self.decoder.error:
                    block = stream.read(32768)
                    if not block:
                        raise OSError('Original mux ended')
                    with self.lock:
                        self._push(block)
                        state = self.decoder.diagnostics()
                    if time.monotonic() - started > 90 and not state['modules']:
                        self.error = 'No data application arrived from the original mux. Check DSM-CC input data and the service mapping.'
                        break
                    if state['pmt'] and not state['bml_component'] and not state.get('mheg_component') and time.monotonic() - started > 4:
                        self.error = 'The original Tvheadend mux does not advertise a supported data application for this service. Check the upstream source.'
                        break
        except DataSourceError as exc:
            self.error = str(exc)
        except Exception:
            # Do not expose URLs, upstream authentication or response bodies.
            self.error = 'The channel output has no data application, and the original Tvheadend mux could not be read. Check Tvheadend API / mux streaming permissions.'
        finally:
            if self.source != 'channel':
                self.decoder.close()

    def snapshot(self, after=0):
        with self.lock:
            result = self.decoder.snapshot(after)
            state = self.decoder.diagnostics()
            result.update(generation=self.generation, source=self.source, diagnostics=state)
            if self.error:
                result.update(status=self.error, error=True)
            elif result.get('engine') == 'mheg5':
                pass
            elif result['error']:
                pass
            elif self.source == 'preparing_mux':
                result['status'] = 'Channel output has no BML data. Opening the original Tvheadend mux…'
            elif self.source == 'original_mux':
                result['status'] = ('Original mux · BML data received' if state['modules'] else 'Original mux · Receiving data broadcast…')
            elif state['pmt'] and not state['bml_component']:
                result['status'] = 'Tvheadend channel output does not advertise BML data. Checking the original mux…'
            return result

    def close(self):
        self.closed.set()
        with self.lock:
            decoder = self.decoder
        decoder.close()
