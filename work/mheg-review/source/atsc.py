"""Bounded CEA-608/708 text extraction from the player's own demuxed video."""
import os
import json
import queue
import re
import shutil
import subprocess
import threading
from translation import CaptionSession

ENGINE = os.getenv('CCEXTRACTOR', '/usr/local/bin/ccextractor')
CODECS = ('eia_608', 'cea_708')
BLOCK = 32768


def available():
    return bool(shutil.which(ENGINE))


def services(data):
    """Inspect A/53 cc_data tuples in an already bounded probe capture.

    Validate complete A/53 tuple blocks as well as discovering active services.
    Padding is useful evidence during breaks when no caption is on screen.
    """
    analog, digital = set(), set()
    channel = {0: 1, 1: 1}
    packet = bytearray()
    packet_size = 0
    present = False
    for match in re.finditer(b'GA94\x03', data):
        pos = match.end()
        if pos + 2 > len(data) or not data[pos] & 0x40:
            continue
        count = data[pos] & 31
        end = pos + 2 + count * 3
        if (count and end < len(data) and data[end] == 0xff and
                all(data[i] & 0xf8 == 0xf8 for i in range(pos + 2, end, 3))):
            present = True
        for offset in range(pos + 2, min(pos + 2 + count * 3, len(data) - 2), 3):
            flag, a, b = data[offset:offset + 3]
            if flag & 0xf8 != 0xf8 or not flag & 4:
                continue
            kind = flag & 3
            if kind < 2:
                a, b = a & 127, b & 127
                if not (a or b):
                    continue
                if 0x10 <= a <= 0x1f:
                    channel[kind] = 2 if a & 8 else 1
                analog.add(kind * 2 + channel[kind])
            else:
                if kind == 3:
                    packet = bytearray([b]); packet_size = ((a & 63) or 64) * 2 - 1
                elif packet_size:
                    packet.extend((a, b))
                if packet_size and len(packet) >= packet_size:
                    i = 0
                    while i < packet_size:
                        header = packet[i]; i += 1
                        service, size = header >> 5, header & 31
                        if service == 7:
                            if i >= packet_size:break
                            service = packet[i] & 63; i += 1
                        if i + size > packet_size:break
                        if service and size:digital.add(service)
                        i += size
                    packet_size = 0
    return {'608': sorted(analog), '708': sorted(digital), 'present': present}


def tracks(data, video, first):
    detected = (video.get('closed_captions') == 1 or any(
        s.get('side_data_type') == 'ATSC A53 Part 4 Closed Captions'
        for f in data.get('frames', []) for s in f.get('side_data_list', [])))
    found = data.get('closed_caption_services') or {}
    if not detected and not (found.get('present') and video.get('codec_name') in ('mpeg2video','h264','hevc')):
        return []
    choices = [('eia_608', n) for n in found.get('608', [])] + [('cea_708', n) for n in found.get('708', [])]
    if not choices:choices = [('eia_608', 1), ('cea_708', 1)]
    # Also allow the standard alternate channels/services to be selected when
    # a short probe lands during padding or a commercial break.
    standard = [(c, n) for c, maximum in [('eia_608', 4), ('cea_708', 6)]
                for n in range(1, maximum + 1)]
    choices += [pair for pair in standard if pair not in choices]
    # Display active services first, while preserving saved indices for the
    # standard services even when a new probe lands during silence/padding.
    slots = standard + sorted(pair for pair in choices if pair not in standard)
    indices = {pair: first+i for i, pair in enumerate(slots)}
    return [dict(index=indices[(c,n)], stream_index=None, language='eng', codec=c,
                 cc_service=n, canvas=None,
                 label=f'English · CEA-608 CC{n}' if c == 'eia_608' else f'English · CEA-708 service {n}')
            for c,n in choices if indices[(c,n)] < 32]


def selection(track):
    codec, service = track.get('codec'), track.get('cc_service')
    if codec not in CODECS or type(service) is not int or not 1 <= service <= (4 if codec == 'eia_608' else 63):
        raise ValueError('Invalid ATSC closed-caption service.')
    return dict(codec=codec, cc_service=service)


def command(track):
    track = selection(track)
    args = [ENGINE, '--stdin', '--stdout', '-in=ts', '-out=srt', '--no-bom',
            '--no-fontcolor', '--no-typesetting', '--no-htmlescape', '--no-progress-bar', '--forceflush',
            '--no-bufferinput', '--no-goptime']
    n = track['cc_service']
    return args + (['--service', str(n)] if track['codec'] == 'cea_708'
                   else ['-1' if n <= 2 else '-2'] + (['--cc2'] if n % 2 == 0 else []))


def srt_event(lines):
    if len(lines) < 2:
        return None
    timing = next((i for i, line in enumerate(lines[:2]) if '-->' in line), None)
    if timing is None:return None
    match = re.fullmatch(r'(\d{1,5}):(\d{2}):(\d{2})[,.](\d{3}) --> (\d{1,5}):(\d{2}):(\d{2})[,.](\d{3})', lines[timing].strip())
    if not match:return None
    a = list(map(int, match.groups()))
    if any(a[i] >= 60 for i in (1, 2, 5, 6)):return None
    start, end = a[0]*3600+a[1]*60+a[2]+a[3]/1000, a[4]*3600+a[5]*60+a[6]+a[7]/1000
    if not 0 <= start < end or end-start > 3600:return None
    text = ''.join(c for c in '\n'.join(lines[timing+1:])[:5000]
                   if c in '\n\t' or ord(c)>=32 and ord(c)!=127).strip()
    return dict(start=start, end=end, japanese=text, original=text)


def screen_event(raw):
    """Validate the opt-in decoder protocol; never accept HTML/CSS from captions."""
    try:
        value=json.loads(raw)
        if value.get('tao_cc')!=1:return None
        rows,cols=value['rows'],value['cols']
        if (rows,cols) not in ((15,32),(75,210)):return None
        start,end=value['start']/1000,value['end']/1000
        if not 0<=start<end or end-start>3600:return None
        cells=value['cells']
        # CCExtractor can flush an empty grid with an old show timestamp at EOF.
        # The preceding screen already carries its exact hide time; do not truncate it.
        if not isinstance(cells,list) or not cells or len(cells)>960:return None
        screen=[]; previous=(-1,-1); text=[]
        step=1 if rows==15 else 5
        for cell in cells:
            if not isinstance(cell,list) or len(cell)!=6:return None
            r,c,ch,color,italic,underline=cell
            if (type(r) is not int or type(c) is not int or not 0<=r<rows or not 0<=c<cols
                    or (r,c)<=previous or not isinstance(ch,str) or len(ch)!=1
                    or ord(ch)<32 or 0xd800<=ord(ch)<=0xdfff
                    or not isinstance(color,str) or not re.fullmatch(r'[a-f0-9]{6}',color)
                    or type(italic) is not int or italic not in (0,1)
                    or type(underline) is not int or underline not in (0,1)):return None
            if text and r!=previous[0]:text.append('\n')
            elif text and c>previous[1]+step:text.append(' ')
            text.append(ch);previous=(r,c)
            style=dict(color='#'+color,italic=bool(italic),underline=bool(underline))
            x,y=round(5+90*c/cols,4),round(5+90*r/rows,4)
            width,height=round(90*step/cols,4),round(90*step/rows,4)
            # CCExtractor omits blank cells. Keep internal row spaces in the
            # preceding run so their background is painted, including style changes.
            if screen and screen[-1]['y']==y:
                gap=x-(screen[-1]['x']+screen[-1]['width'])
                missing=round(gap/width)
                if 1 <= missing <= 4 and abs(gap-missing*width)<.03:
                    screen[-1]['text']+=' '*missing
                    screen[-1]['width']=round(screen[-1]['width']+gap,4)
            if (screen and screen[-1]['y']==y and abs(screen[-1]['x']+screen[-1]['width']-x)<.02
                    and all(screen[-1][k]==v for k,v in style.items())):
                screen[-1]['text']+=ch;screen[-1]['width']=round(screen[-1]['width']+width,4)
            else:screen.append(dict(x=x,y=y,width=width,height=height,text=ch,**style))
        original=''.join(text)
        return dict(start=start,end=end,japanese=original,original=original,screen=screen)
    except (ValueError,TypeError,KeyError,OverflowError):return None


class ClosedCaptionSession(CaptionSession):
    """Always drain FFmpeg; decoder failure cannot block the video output."""
    def __init__(self, transport, folder, track, runtime=None, revision=0, settings=None):
        super().__init__(None, runtime, revision, settings or {'layout':'ja-zh','target_language':'zh-Hant'}, source_language='en')
        self.transport = transport
        self.failed = threading.Event()
        self.input = queue.Queue(maxsize=64)  # At most 2 MiB, including bursts.
        try:
            self.proc = subprocess.Popen(command(track), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL, cwd=folder, env={**{k:os.environ[k] for k in ('PATH','LANG','LD_LIBRARY_PATH') if k in os.environ},'TAOHUB_CC_JSON':'1'})
        except Exception:
            self.closed.set()
            raise
        self.workers = [threading.Thread(target=target,daemon=True) for target in (self._drain,self._write,self._read)]
        for thread in self.workers:thread.start()

    def fail(self):
        if not self.closed.is_set():
            self.error = 'ATSC caption decoding stopped. Reconnect playback; video remains available.'
        self.failed.set()
        if self.proc.poll() is None:self.proc.terminate()

    def _drain(self):
        try:
            while not self.closed.is_set():
                block = self.transport.read(BLOCK)
                if not block:break
                if not self.failed.is_set():
                    try:self.input.put_nowait(block)
                    except queue.Full:self.fail()
        except (OSError,ValueError):pass
        finally:
            try:self.transport.close()
            except (OSError,ValueError):pass
            try:self.input.put(None,timeout=.5)
            except queue.Full:self.fail()

    def _write(self):
        try:
            while not self.closed.is_set() and not self.failed.is_set():
                try:block=self.input.get(timeout=.5)
                except queue.Empty:continue
                if block is None:break
                self.proc.stdin.write(block);self.proc.stdin.flush()
        except (OSError,ValueError):self.fail()
        finally:
            try:self.proc.stdin.close()
            except (OSError,ValueError):pass

    def _read(self):
        lines, size = [], 0
        try:
            while not self.closed.is_set():
                raw = self.proc.stdout.readline(131073)
                if not raw:break
                if raw.startswith(b'{'):
                    if len(raw)>131072:self.fail();break
                    event=screen_event(raw)
                    if event:self.accept(event)
                    continue
                size += len(raw)
                if len(raw)>8192 or size>32768:self.fail();break
                line=raw.decode('utf-8',errors='replace').strip('\r\n')
                if line:lines.append(line)
                else:
                    event=srt_event(lines)
                    if event:self.accept(event)
                    lines,size=[],0
            if lines and not self.closed.is_set():
                event=srt_event(lines)
                if event:self.accept(event)
        except (OSError,ValueError):self.fail()
        finally:
            self.proc.stdout.close()

    def close(self):
        super().close()
        if self.proc.poll() is None:
            self.proc.terminate()
            try:self.proc.wait(timeout=2)
            except subprocess.TimeoutExpired:self.proc.kill();self.proc.wait(timeout=2)
        # A blocked transport read ends when Playback stops FFmpeg immediately
        # after this method returns; never close its buffered reader here.
        for thread in self.workers:thread.join(timeout=.2)
