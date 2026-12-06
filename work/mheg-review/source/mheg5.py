"""Service-scoped DVB object carousel transport and isolated MHEG-5 renderer."""
import base64
import json
import os
import queue
import shutil
import subprocess
import threading
import time

ENGINE = os.getenv('MHEG_ENGINE', '/usr/local/bin/taohub-mheg')
KEYS = {**{n: n for n in range(1, 15)}, 18: 15, 19: 16,
        20: 104, 21: 103, 22: 100, 23: 101, 24: 102}


def available():
    return bool(shutil.which(ENGINE))


class CarouselTransport:
    """Only forward carousel sections advertised by the selected service PMT."""
    def __init__(self, on_service, on_section, service_id=None):
        self.on_service, self.on_section = on_service, on_section
        self.service_id = service_id
        self.pending = bytearray()
        self.buffers, self.counters = {}, {}
        self.pmt_pids, self.components = set(), {}
        self.transport_id = 0
        self.signature = None

    def push(self, block):
        self.pending.extend(block)
        position = 0
        while position + 188 <= len(self.pending):
            if self.pending[position] != 0x47:
                position += 1
                continue
            packet = self.pending[position:position + 188]
            position += 188
            pid = ((packet[1] & 31) << 8) | packet[2]
            if pid != 0 and pid not in self.pmt_pids and pid not in self.components:
                continue
            if packet[1] & 0x80 or not packet[3] & 0x10:
                self.buffers.pop(pid, None)
                continue
            cc = packet[3] & 15
            old = self.counters.get(pid)
            if old == cc:
                continue
            if old is not None and cc != (old + 1) % 16:
                self.buffers.pop(pid, None)
            self.counters[pid] = cc
            offset = 4 + (1 + packet[4] if packet[3] & 0x20 else 0)
            payload = packet[offset:]
            if not payload:
                continue
            if packet[1] & 0x40:
                pointer = payload[0]
                if pointer > len(payload) - 1:
                    self.buffers.pop(pid, None)
                    continue
                if pid in self.buffers:
                    self._consume(pid, payload[1:1 + pointer])
                self.buffers[pid] = bytearray()
                self._consume(pid, payload[1 + pointer:])
            elif pid in self.buffers:
                self._consume(pid, payload)
        del self.pending[:position]

    def _consume(self, pid, payload):
        buffer = self.buffers.setdefault(pid, bytearray())
        buffer.extend(payload)
        while len(buffer) >= 3:
            length = 3 + ((buffer[1] & 15) << 8) + buffer[2]
            if buffer[0] == 255 or length < 12 or length > 4096:
                buffer.clear()
                return
            if len(buffer) < length:
                return
            section = bytes(buffer[:length])
            del buffer[:length]
            self._section(pid, section)

    def _section(self, pid, data):
        if pid == 0 and data[0] == 0:
            self.transport_id = int.from_bytes(data[3:5], 'big')
            services = [(int.from_bytes(data[p:p + 2], 'big'),
                         ((data[p + 2] & 31) << 8) | data[p + 3])
                        for p in range(8, len(data) - 7, 4) if data[p:p + 2] != b'\0\0']
            if self.service_id is None and services:
                self.service_id = services[0][0]
            self.pmt_pids = {pmt for sid, pmt in services if sid == self.service_id}
        elif pid in self.pmt_pids and data[0] == 2:
            if int.from_bytes(data[3:5], 'big') != self.service_id or len(data) < 16:
                return
            pos = 12 + ((data[10] & 15) << 8) + data[11]
            components = {}
            while pos + 5 <= len(data) - 4:
                stream_type, es_pid = data[pos], ((data[pos + 1] & 31) << 8) | data[pos + 2]
                length = ((data[pos + 3] & 15) << 8) | data[pos + 4]
                end = pos + 5 + length
                if end > len(data) - 4:
                    return
                descriptors = {}
                start = pos + 5
                while start + 2 <= end:
                    size = data[start + 1]
                    if start + 2 + size > end:
                        return
                    descriptors[data[start]] = data[start + 2:start + 2 + size]
                    start += 2 + size
                broadcast = descriptors.get(0x66, b'')
                if stream_type in (11, 13) and broadcast[:2] == b'\x01\x06':
                    tag, carousel = descriptors.get(0x52, b''), descriptors.get(0x13, b'')
                    if tag and len(carousel) >= 4:
                        components[es_pid] = {'componentTag': tag[0],
                                              'carouselId': int.from_bytes(carousel[:4], 'big')}
                pos = end
            signature = (self.service_id, tuple((p, c['componentTag'], c['carouselId'])
                                               for p, c in sorted(components.items())))
            if signature != self.signature:
                self.signature = signature
                self.components = components
                self.on_service({'type': 'service', 'serviceId': self.service_id,
                                 'transportId': self.transport_id}, components)
        elif pid in self.components and data[0] in (0x3b, 0x3c, 0x3d):
            self.on_section({'type': 'section', **self.components[pid],
                             'data': base64.b64encode(data).decode('ascii')})


class MhegSession:
    def __init__(self):
        if not available():
            raise RuntimeError('MHEG-5 requires the updated server image with its bundled engine.')
        self.lock = threading.RLock()
        self.queue = queue.Queue(maxsize=128)
        self.closed = False
        self.error = None
        self.frame, self.loaded, self.sequence = None, False, 0
        self.sections = 0
        self.created = time.monotonic()
        env = {k: os.environ[k] for k in ('PATH', 'LANG', 'TZ', 'FFMPEG') if k in os.environ}
        env.update(QT_QPA_PLATFORM='offscreen', TZ='Asia/Hong_Kong')
        self.proc = subprocess.Popen([ENGINE], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL, env=env)
        threading.Thread(target=self._write, daemon=True).start()
        threading.Thread(target=self._read, daemon=True).start()

    def send(self, message):
        if self.closed or self.error:
            return
        try:
            self.queue.put_nowait(json.dumps(message, separators=(',', ':')).encode() + b'\n')
            if message['type'] == 'section':
                self.sections += 1
        except queue.Full:
            self.error = 'MHEG-5 decoding could not keep up. Close and reopen Data broadcast.'
            self.proc.terminate()

    def key(self, key):
        if type(key) is not int or key not in KEYS:
            raise ValueError('Choose a supported remote key.')
        self.send({'type': 'key', 'key': KEYS[key]})

    def _write(self):
        try:
            while not self.closed and not self.error:
                try:
                    data = self.queue.get(timeout=.5)
                except queue.Empty:
                    continue
                self.proc.stdin.write(data)
                self.proc.stdin.flush()
        except (OSError, ValueError):
            pass
        finally:
            try:
                self.proc.stdin.close()
            except (OSError, ValueError):
                pass

    def _read(self):
        try:
            while not self.closed:
                line = self.proc.stdout.readline(8 * 1024 * 1024 + 1)
                if not line:
                    break
                if len(line) > 8 * 1024 * 1024:
                    raise ValueError()
                data = json.loads(line)
                with self.lock:
                    if data.get('type') == 'mhegFrame':
                        if not isinstance(data.get('png'), str) or len(data['png']) > 4 * 1024 * 1024:
                            raise ValueError()
                        self.frame = data
                        self.loaded = True
                        self.sequence += 1
                    elif data.get('type') == 'mhegStatus':
                        self.loaded = bool(data.get('loaded'))
                    elif data.get('type') == 'mhegError':
                        self.error = 'The MHEG-5 application uses an unsupported feature.'
        except (ValueError, TypeError, OSError):
            self.error = 'The MHEG-5 application could not be decoded. Close and reopen Data broadcast.'
        finally:
            self.proc.stdout.close()
            if not self.closed and not self.error:
                self.error = 'The MHEG-5 engine stopped. Close and reopen Data broadcast.'

    def diagnostics(self):
        with self.lock:
            return {'pmt': True, 'bml_component': False, 'mheg_component': True,
                    'modules': int(self.loaded), 'carousel': self.sections > 0,
                    'sections': self.sections, 'input_bytes': 0}

    def snapshot(self, after=0):
        with self.lock:
            status = ('MHEG-5 · Use the colour key shown on screen, then numbers, arrows and OK' if self.loaded else
                      'MHEG-5 · Receiving the broadcast application…')
            if not self.loaded and time.monotonic() - self.created > 60:
                status = 'MHEG-5 · Waiting for a complete application carousel. Keep this channel open.'
            return {'engine': 'mheg5', 'sequence': self.sequence, 'reset': not after,
                    'events': [], 'frame': self.frame if after != self.sequence or not after else None,
                    'loaded': self.loaded, 'status': self.error or status, 'error': bool(self.error)}

    def close(self):
        self.closed = True
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=2)
