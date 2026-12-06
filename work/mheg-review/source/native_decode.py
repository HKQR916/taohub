"""Opt-in, bounded admin-only raw-TS experiment. No video transcoder or mux fallback."""
from collections import deque
from fractions import Fraction
import json
import subprocess
import threading
import time
import uuid

DURATION = 120
RING_BYTES = 32 * 1024 * 1024
MAX_RATE = 40_000_000 // 8


def eligible(principal, enabled, admin_diagnostic=False):
    policy = principal.get('limits', {})
    return bool(enabled and principal.get('username') and principal.get('role') == 'admin'
                and (admin_diagnostic or (policy.get('max_bitrate_kbps', 0) >= 40000
                and policy.get('max_height', 0) >= 2160 and policy.get('max_fps', 0) >= 60
                and set(policy.get('codecs', [])) == {'h264', 'h265'})))


def crc32(data):
    value = 0xffffffff
    for byte in data:
        value ^= byte << 24
        for _ in range(8):
            value = ((value << 1) ^ (0x04c11db7 if value & 0x80000000 else 0)) & 0xffffffff
    return value


class Inspector:
    """Small bounded PSI/PES-header parser; never decodes video/audio."""
    def __init__(self):
        self.pending = bytearray()
        self.sections = {}
        self.programs = {}
        self.pmt = None
        self.service_id = None
        self.video_pid = self.audio_pid = self.pcr_pid = None
        self.data_pids = set()
        self.first_audio_pts = self.first_video_pts = None
        self.codec = None
        self.video_tail = b''

    def feed(self, data):
        self.pending.extend(data)
        while len(self.pending) >= 188:
            packet = bytes(self.pending[:188]); del self.pending[:188]
            if packet[0] != 0x47:
                raise ValueError('The upstream is not aligned MPEG-TS.')
            pid = ((packet[1] & 31) << 8) | packet[2]
            if packet[1] & 0x80 or packet[3] & 0xc0:
                raise ValueError('Scrambled/corrupt transport is not supported by this experiment.')
            control = (packet[3] >> 4) & 3
            if not control & 1:
                continue
            offset = 5 + packet[4] if control == 3 else 4
            if offset >= 188:
                continue
            payload = packet[offset:]
            if pid == self.video_pid and self.codec == 'mpeg2video':
                video_bytes = self.video_tail + payload
                for at in range(max(0, len(video_bytes)-len(payload)-7), len(video_bytes)-7):
                    if video_bytes[at:at+4] == b'\0\0\1\xb3':
                        width = (video_bytes[at+4]<<4)|(video_bytes[at+5]>>4)
                        height = ((video_bytes[at+5]&15)<<8)|video_bytes[at+6]
                        rate = video_bytes[at+7]&15
                        if not 0<width<=4096 or not 0<height<=2160 or not 1<=rate<=5:
                            raise ValueError('MPEG-2 sequence exceeds the bounded native-test policy.')
                self.video_tail = video_bytes[-7:]
            if packet[1] & 0x40 and pid in (self.video_pid, self.audio_pid):
                if len(payload) >= 14 and payload[:3] == b'\0\0\1' and payload[7] & 0x80:
                    p = payload[9:14]
                    pts = ((p[0] & 14) << 29) | (p[1] << 22) | ((p[2] & 254) << 14) | (p[3] << 7) | (p[4] >> 1)
                    if pid == self.audio_pid and self.first_audio_pts is None:
                        self.first_audio_pts = pts
                    if pid == self.video_pid and self.first_video_pts is None:
                        self.first_video_pts = pts
            if pid not in (0, self.pmt):
                continue
            if packet[1] & 0x40:
                pointer = payload[0]
                if pointer + 1 > len(payload):
                    continue
                self.sections[pid] = bytearray(payload[1 + pointer:])
            elif pid in self.sections:
                self.sections[pid].extend(payload)
            else:
                continue
            section = self.sections[pid]
            if len(section) < 3:
                continue
            length = 3 + (((section[1] & 15) << 8) | section[2])
            if length > 4096:
                raise ValueError('Oversized PSI section.')
            if len(section) < length:
                continue
            raw = bytes(section[:length]); self.sections.pop(pid, None)
            if crc32(raw):
                continue
            if pid == 0 and raw[0] == 0:
                programs = {int.from_bytes(raw[i:i+2], 'big'): ((raw[i+2] & 31) << 8) | raw[i+3]
                            for i in range(8, len(raw)-4, 4) if i+4 <= len(raw)-4 and raw[i:i+2] != b'\0\0'}
                if len(programs) != 1:
                    raise ValueError('Only a single-service channel stream is allowed; full mux relay is forbidden.')
                service, pmt = next(iter(programs.items()))
                if self.service_id is not None and (service != self.service_id or pmt != self.pmt):
                    raise ValueError('The channel transport identity changed. Start a new test.')
                self.service_id, self.pmt, self.programs = service, pmt, programs
            elif raw[0] == 2 and len(raw) >= 16:
                if int.from_bytes(raw[3:5], 'big') != self.service_id:
                    raise ValueError('PMT does not match the selected service.')
                pcr = ((raw[8] & 31) << 8) | raw[9]
                index = 12 + (((raw[10] & 15) << 8) | raw[11])
                videos, audios, data_pids = [], [], set()
                while index + 5 <= len(raw)-4:
                    kind = raw[index]; stream = ((raw[index+1] & 31) << 8) | raw[index+2]
                    size = ((raw[index+3] & 15) << 8) | raw[index+4]
                    if index+5+size > len(raw)-4:
                        raise ValueError('Invalid PMT descriptors.')
                    if kind in (2, 0x1b, 0x24): videos.append((stream, {2:'mpeg2video',0x1b:'h264',0x24:'hevc'}[kind]))
                    if kind in (0x0f, 0x11): audios.append(stream)
                    if kind in (6, 11, 13): data_pids.add(stream)
                    index += 5+size
                if len(videos) != 1 or len(audios) != 1:
                    raise ValueError('This test needs one video and exactly one AAC audio stream.')
                video, codec = videos[0]
                if self.video_pid is not None and (video != self.video_pid or audios[0] != self.audio_pid or data_pids != self.data_pids or pcr != self.pcr_pid or codec != self.codec):
                    raise ValueError('The programme tracks changed. Start a new test.')
                self.video_pid, self.codec, self.audio_pid, self.pcr_pid, self.data_pids = video, codec, audios[0], pcr, data_pids

    def metadata(self):
        if self.video_pid is None or self.first_audio_pts is None:
            return None
        return dict(service_id=self.service_id, video_pid=self.video_pid, audio_pid=self.audio_pid,
                    pcr_pid=self.pcr_pid, data_pids=sorted(self.data_pids), pmt_pid=self.pmt,
                    first_audio_pts=self.first_audio_pts, first_video_pts=self.first_video_pts, codec=self.codec)


class RawSession:
    native_test = True
    captions = datacast = sleep_timer = None
    protected = True
    media_token = ''
    def __init__(self, channel, owner, revision, connection, opener, ffprobe, clock=time.monotonic):
        self.id = uuid.uuid4().hex
        self.channel, self.owner, self.revision = channel, owner, revision
        self.connection, self.opener, self.ffprobe, self.clock = connection, opener, ffprobe, clock
        self.created = self.last_seen = clock()
        self.closed = False
        self.error = None
        self.output = None
        self.response = self.probe = None
        self.blocks = deque(); self.start = self.end = 0
        self.lock = threading.Condition(threading.RLock())
        self.inspector = Inspector()
        self.claimed = False
        self.on_close = None
        self.timer = threading.Timer(DURATION, self.expire); self.timer.daemon = True

    def begin(self):
        self.timer.start()
        threading.Thread(target=self.feed, daemon=True).start()

    def expire(self):
        self.fail('The 120-second native experiment has finished. Return to normal playback or start another test.')

    def fail(self, message):
        with self.lock:
            self.error = self.error or message
        self.stop()

    def stop(self):
        with self.lock:
            first = not self.closed
            self.closed = True; self.lock.notify_all()
        self.timer.cancel()
        if self.sleep_timer: self.sleep_timer.cancel()
        if self.probe and self.probe.poll() is None: self.probe.kill()
        if first and self.on_close: self.on_close(self)
        # The feed thread owns the bounded-timeout socket; do not block /stop
        # while another thread is reading it.

    def feed(self):
        budget, previous = float(MAX_RATE*2), self.clock()
        prefix = bytearray()
        try:
            # A single fixed selected-channel source; never accepts a client URL/mux/PID.
            self.response = self.opener('/stream/channel/'+self.channel, {'profile':'pass'}, timeout=12, connection=self.connection)
            while not self.closed:
                block = self.response.read(188*174)
                if self.closed: break
                if not block: raise OSError('ended')
                now = self.clock(); budget = min(MAX_RATE*2, budget+(now-previous)*MAX_RATE)-len(block); previous = now
                if budget < 0:
                    self.fail('The original transport exceeds the 40 Mbps experiment budget. Use normal transcoding.'); return
                self.inspector.feed(block)
                with self.lock:
                    self.blocks.append((self.end, block)); self.end += len(block)
                    while self.blocks and self.end-self.blocks[0][0] > RING_BYTES:
                        at, old = self.blocks.popleft(); self.start = at+len(old)
                    self.lock.notify_all()
                if self.output is None:
                    prefix.extend(block)
                    if len(prefix) > 4*1024*1024:
                        self.fail('Stream headers could not be verified within the bounded probe.'); return
                    if len(prefix) >= 1024*1024 and self.inspector.metadata():
                        self.verify_headers(bytes(prefix)); prefix.clear()
        except (OSError, ValueError):
            if not self.closed: self.fail('The selected raw channel is unavailable or its transport is unsupported. Use normal playback.')
        finally:
            if self.response:
                try: self.response.close()
                except OSError: pass

    def verify_headers(self, prefix):
        self.probe = subprocess.Popen([self.ffprobe,'-v','error','-skip_frame','all','-probesize','1048576',
            '-analyzeduration','1000000','-show_entries','stream=codec_type,codec_name,width,height,field_order,r_frame_rate',
            '-of','json','-i','pipe:0'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
        try:
            result, _ = self.probe.communicate(prefix, timeout=8)
            if len(result) > 131072: raise ValueError('metadata bound')
            entries = json.loads(result)['streams']; video = next(s for s in entries if s.get('codec_type')=='video')
            rate = Fraction(video.get('r_frame_rate','0/1'))
            if (video.get('codec_name') != 'mpeg2video' or not 0<video.get('width',0)<=4096
                    or not 0<video.get('height',0)<=2160 or not 0<rate<=30): raise ValueError('policy')
            metadata = self.inspector.metadata()
            if not metadata: raise ValueError('transport headers')
            self.output = dict(metadata,mode='native-test',width=video['width'],height=video['height'],
                               frame_rate=str(rate),field_order=video.get('field_order','unknown'),duration_seconds=DURATION)
        except (ValueError, KeyError, StopIteration, subprocess.TimeoutExpired):
            if self.probe.poll() is None:
                self.probe.kill(); self.probe.communicate()
            self.fail('Source headers exceed the experiment policy or could not be verified. Use normal playback.')

    def status(self):
        self.last_seen = self.clock()
        return dict(id=self.id, ready=bool(self.output) and not self.closed,error=self.error,
                    output=self.output, native_test=True, seconds_remaining=max(0,int(DURATION-(self.clock()-self.created))))

    def claim(self):
        with self.lock:
            if self.claimed or self.closed or not self.output or self.start != 0: return False
            self.claimed = True; return True

    def read(self, cursor, maximum=65536):
        with self.lock:
            if cursor < self.start: raise ValueError('The native reader fell behind the bounded buffer.')
            if cursor == self.end and not self.closed: self.lock.wait(1)
            if cursor < self.start: raise ValueError('The native reader fell behind the bounded buffer.')
            data = bytearray()
            for at, block in self.blocks:
                if at+len(block)<=cursor: continue
                skip=max(0,cursor-at); part=block[skip:skip+maximum-len(data)];data.extend(part);cursor+=len(part)
                if len(data)>=maximum: break
            return bytes(data), self.closed
