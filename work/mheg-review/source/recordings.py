"""Read-only DVR catalogue and bounded, seekable playback via authenticated TVH."""
import json
import math
from pathlib import Path
import re
import secrets
import subprocess
import threading
import time
from email.message import Message
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import HTTPError, URLError
from urllib.parse import quote

UUID = re.compile(r'^[a-f0-9]{32}$')


def text(value):
    if isinstance(value, dict):
        value = next((v for v in value.values() if isinstance(v, str)), '')
    return str(value or '')[:8000]


def catalogue(tvh_json, connection):
    rows, seen = [], set()
    start = 0
    while start < 10000:
        data = tvh_json('/api/dvr/entry/grid_finished', {'start': start, 'limit': min(500,10000-start)}, connection=connection)
        entries = data.get('entries', [])
        for raw in entries:
            identity = raw.get('uuid')
            if not isinstance(identity, str) or not UUID.fullmatch(identity) or identity in seen:
                continue
            seen.add(identity)
            if raw.get('fileremoved') or raw.get('sched_status') != 'completed' or not raw.get('filesize'):
                continue
            start_real = int(raw.get('start_real') or raw.get('start') or 0)
            stop_real = int(raw.get('stop_real') or raw.get('stop') or 0)
            duration = min(604800, max(1, stop_real-start_real or int(raw.get('duration') or 1)))
            rows.append({'id': identity, 'channel': raw.get('channel') if isinstance(raw.get('channel'), str) and UUID.fullmatch(raw['channel']) else None,
                         'channel_name': text(raw.get('channelname')), 'title': text(raw.get('disp_title') or raw.get('title')) or 'Recording',
                         'description': text(raw.get('disp_description') or raw.get('disp_summary')),
                         'start': start_real, 'duration': duration, 'size': max(0, int(raw['filesize']))})
        start += len(entries)
        if not entries or start >= int(data.get('total', start)):
            break
    return sorted(rows, key=lambda r: r['start'], reverse=True)


class SourceBridge:
    """Local-only Range proxy. No Tvheadend password or URL enters FFmpeg args."""
    def __init__(self, opener, recording, allowed=lambda: True):
        self.on_chunk = None
        bridge = self
        token = secrets.token_hex(24)
        path = '/' + token
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass
            def do_HEAD(self):
                self.serve(True)
            def do_GET(self):
                self.serve(False)
            def serve(self, head):
                if self.path != path or not allowed():
                    self.send_error(404);return
                headers = {}
                requested = self.headers.get('Range')
                if requested:
                    if not re.fullmatch(r'bytes=\d+-\d*', requested):
                        self.send_error(416);return
                    headers['Range'] = requested
                try:
                    with opener('/dvrfile/' + recording, headers=headers, method='HEAD' if head else 'GET') as source:
                        code = getattr(source, 'status', 200)
                        if code not in (200, 206):
                            self.send_error(502);return
                        self.send_response(code)
                        for name in ('Content-Length', 'Content-Range', 'Accept-Ranges'):
                            value = source.headers.get(name)
                            if value and re.fullmatch(r'[A-Za-z0-9 */=,.-]+', value):
                                self.send_header(name, value)
                        self.send_header('Content-Type', 'application/octet-stream')
                        self.send_header('Connection', 'close')
                        self.end_headers()
                        if not head:
                            while allowed():
                                block = source.read(65536)
                                if not block or not allowed():break
                                self.wfile.write(block)
                                callback = bridge.on_chunk
                                if callback:
                                    # Observe the exact bytes already requested by
                                    # FFmpeg; no second download or TS remux.
                                    callback(block)
                except (BrokenPipeError, ConnectionResetError):
                    pass
                except (HTTPError, URLError, OSError):
                    self.close_connection = True
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.server.daemon_threads = True
        self.url = 'http://127.0.0.1:' + str(self.server.server_port) + path
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
    def close(self):
        if getattr(self, "closed", False):return
        self.closed=True
        self.on_chunk = None
        self.server.shutdown()
        self.server.server_close()


def push_data(item, block):
    """A BML failure must never break the recording's video HTTP transfer."""
    receiver = item.datacast
    if item.closed or receiver is None or not getattr(item, 'recording_data_ready', False):
        return
    try:
        receiver.push(block)
    except Exception:
        receiver.error = 'Recording data broadcast decoding failed. Close and reopen d Data.'
        try:
            receiver.close()
        except Exception:
            pass


def inspect_source(app, bridge):
    if not app.PROBE_LIMIT.acquire(timeout=1):
        raise ValueError('Source detection is busy. Try this recording again shortly.')
    try:
        result = subprocess.run([app.FFPROBE, '-v', 'error', '-analyzeduration', '4000000', '-probesize', '6000000',
            '-read_intervals', '%+0.6', '-show_frames', '-show_entries',
            'format=duration:stream=index,codec_name,profile,codec_type,width,height,field_order,r_frame_rate,avg_frame_rate,closed_captions:stream_tags=language:stream_disposition=attached_pic:frame=media_type,interlaced_frame:frame_side_data=side_data_type',
            '-of', 'json', bridge.url], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=20)
    except subprocess.TimeoutExpired:
        raise ValueError('Recording detection timed out. Check Tvheadend recording access and try again.') from None
    finally:
        app.PROBE_LIMIT.release()
    if result.returncode or len(result.stdout)>2*1024*1024:
        raise ValueError('Unable to inspect this recording. Check Tvheadend recording access and file availability.')
    metadata = json.loads(result.stdout)
    info = app.describe_tracks(metadata)
    raw_duration = metadata.get('format', {}).get('duration', 0)
    try:duration = float(raw_duration) if not isinstance(raw_duration, bool) else 0
    except (TypeError, ValueError):duration = 0
    if math.isfinite(duration) and 0 < duration <= 604800:
        info['recording_duration'] = duration
    if not info['has_video'] and not info['has_audio']:
        raise ValueError('This recording has no playable video or audio.')
    dvb=[t for t in info['subtitles'] if t['codec']=='dvb_subtitle']
    if dvb:
        if not app.PROBE_LIMIT.acquire(timeout=1):raise ValueError('Source detection is busy. Try again shortly.')
        try:
            packets=subprocess.run([app.FFPROBE,'-v','error','-read_intervals','%+3','-select_streams','s',
                '-show_packets','-show_data','-show_entries','packet=stream_index,data','-of','json',bridge.url],
                stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=15)
            if packets.returncode or len(packets.stdout)>4*1024*1024:raise ValueError('Unable to inspect recording subtitle layout.')
            canvases=app.subtitle_canvases(json.loads(packets.stdout))
            for track in dvb:track['canvas']=list(canvases.get(track['stream_index'],(720,576)))
        except subprocess.TimeoutExpired:raise ValueError('Recording subtitle detection timed out.') from None
        finally:app.PROBE_LIMIT.release()
    return info



TRACKS = {}
TRACK_LOCK = threading.Lock()

def find(app,handler,identity,connection):
    if not isinstance(identity,str) or not UUID.fullmatch(identity):raise ValueError('Invalid recording ID.')
    row=next((r for r in catalogue(app.tvh_json,connection) if r['id']==identity and handler.recording_allowed(r)),None)
    if not row:raise app.ChannelAccessDenied('This recording is unavailable for your account.')
    return row

def source_tracks(app,record,connection,bridge=None,refresh=False):
    key=(app.visibility_scope(),connection['url'],connection.get('username',''),record['id'],record['size'])
    with TRACK_LOCK:
        entry=TRACKS.get(key)
        if entry and not refresh and time.monotonic()-entry[0]<60:return dict(entry[1])
    own=bridge is None
    if own:bridge=SourceBridge(lambda path,**kwargs:app.upstream(path,connection=connection,**kwargs),record['id'])
    try:info=inspect_source(app,bridge)
    finally:
        if own:bridge.close()
    with TRACK_LOCK:
        if len(TRACKS)>=32:TRACKS.pop(next(iter(TRACKS)))
        TRACKS[key]=(time.monotonic(),info)
    return dict(info)

def resolved_recording(record, info):
    """Use the seekable file's duration; DVR scheduling metadata can be stale."""
    value = info.get('recording_duration')
    if type(value) in (int, float) and math.isfinite(value) and 0 < value <= 604800:
        return {**record, 'reported_duration': record['duration'], 'duration': value}
    return dict(record)


def tracks(app,handler,identity,refresh=False):
    connection=app.connection_snapshot()
    row=find(app,handler,identity,connection)
    info=source_tracks(app,row,connection,refresh=refresh)
    return {**info,'recording':resolved_recording(row,info)}


def download(app, handler, identity):
    """Stream the original recording; apply the same grant as playback first."""
    connection = app.connection_snapshot()
    record = find(app, handler, identity, connection)
    headers = {}
    requested = handler.headers.get('Range')
    if requested:
        if len(requested)>100 or not re.fullmatch(r'bytes=(?:\d+-\d*|-\d+)', requested):
            return handler.send(416, {'error':'Use a single byte range.'})
        headers['Range'] = requested
    try:
        source = app.upstream('/dvrfile/'+identity, connection=connection, headers=headers,
                              method='HEAD' if handler.command=='HEAD' else 'GET', timeout=30)
    except HTTPError as error:
        if error.code!=416:raise
        error.close()
        return handler.send(416, {'error':'This byte range is unavailable.'})
    with source:
        code = getattr(source, 'status', 200)
        if code not in (200,206):
            return handler.send(502, {'error':'Unable to download this recording.'})
        disposition=Message()
        disposition['Content-Disposition']=source.headers.get('Content-Disposition','')
        extension=Path(disposition.get_filename() or '').suffix.lower()
        if extension not in ('.ts','.mkv','.mp4','.m4v','.webm','.mpg','.mpeg','.mp3','.aac','.m4a','.ogg','.flac','.wav'):
            extension={'video/mp2t':'.ts','video/x-matroska':'.mkv','video/mp4':'.mp4','audio/mpeg':'.mp3'}.get(source.headers.get('Content-Type','').split(';')[0],'.ts')
        title=re.sub(r'[\x00-\x1f\x7f/\\:*?"<>|]', '_', record['title']).strip(' .')[:120] or 'Recording'
        filename=title+extension
        handler.send_response(code)
        handler.extra_headers()
        handler.send_header('Content-Type','application/octet-stream')
        handler.send_header('Content-Disposition', 'attachment; filename="recording-'+identity+extension+'"; filename*=UTF-8\'\''+quote(filename,safe=''))
        for name, pattern in (('Content-Length',r'\d{1,20}'),('Content-Range',r'bytes \d+-\d+/\d+')):
            value=source.headers.get(name,'')
            if re.fullmatch(pattern,value):handler.send_header(name,value)
        handler.send_header('Accept-Ranges','bytes')
        handler.send_header('Cache-Control','no-store')
        handler.send_header('X-Content-Type-Options','nosniff')
        handler.send_header('Connection','close')
        handler.end_headers()
        handler.close_connection=True
        if handler.command!='HEAD':
            try:
                while True:
                    block=source.read(65536)
                    if not block:break
                    source_check=getattr(handler,'source_access_allowed',None)
                    if callable(source_check) and not source_check():break
                    handler.wfile.write(block)
            except (OSError,TimeoutError):
                # Headers have already been sent; a broken transfer must close.
                pass


def preferences(app,handler,identity,settings=None):
    find(app,handler,identity,app.connection_snapshot())
    username=handler.principal.get('username')
    if not username:raise app.ChannelAccessDenied('Device preferences are saved in this browser.')
    return {'settings':app.ACCESS.preferences(username,app.visibility_scope()+':recordings',identity,settings)}


def start(app, handler, body):
    identity = body.get('recording')
    if not isinstance(identity, str) or not UUID.fullmatch(identity):
        raise ValueError('Invalid recording ID.')
    connection, revision = app.connection_snapshot(), app.CONFIG_REVISION
    rows = catalogue(app.tvh_json, connection)
    record = next((r for r in rows if r['id']==identity and handler.recording_allowed(r)), None)
    if not record:
        raise app.ChannelAccessDenied('This recording is unavailable for your account.')
    try:offset = float(body.get('offset', 0))
    except (TypeError, ValueError):raise ValueError('Invalid recording position.') from None
    if not math.isfinite(offset) or not 0<=offset<604800:
        raise ValueError('Invalid recording position.')
    source_check=getattr(handler,'source_access_allowed',None)
    bridge = SourceBridge(lambda path, **kwargs: app.upstream(path, connection=connection, **kwargs), identity,allowed=source_check if callable(source_check) else lambda:True)
    try:
        info = source_tracks(app,record,connection,bridge=bridge)
        record = resolved_recording(record,info)
        if offset >= record['duration']:raise ValueError('Invalid recording position.')
        options = app.playback_options(body,info,handler.principal,handler.headers)
        policy = handler.principal['limits']
        class RecordingPlayback(app.Playback):
            def status(self):
                state = super().status()
                if state['ready']:
                    self.recording_data_ready = True
                return state
            def encoder_command(self, folder, *args):
                command=app.command(folder,*args)
                i=command.index('-i');command[i+1]=bridge.url
                command[i:i]=['-readrate','1','-ss',str(offset)]
                # Recorded timestamp gaps must not bend the audio pitch. Fill or
                # trim samples instead of the live pipeline's soft compensation.
                if '-af' in command:
                    a=command.index('-af')+1
                    command[a]=command[a].replace('aresample=48000:async=1000:first_pts=0',
                                                  'aresample=48000:async=1:first_pts=0')
                return command
            def feed(self):
                # FFmpeg reads the seekable local bridge instead of stdin.
                self.proc.stdin.close()
            def stop(self):
                try:super().stop()
                finally:bridge.close()
        with app.LOCK:
            if revision!=app.CONFIG_REVISION or handler.principal['revision']!=app.ACCESS.config['revision']:
                raise ValueError('Settings changed. Reload recordings and try again.')
            if len(app.SESSIONS)>=app.MAX_SESSIONS or (app.ACCESS.config['enabled'] and sum(getattr(s,'owner',None)==handler.principal['owner'] for s in app.SESSIONS.values())>=policy['max_sessions']):
                raise ValueError('The simultaneous playback limit has been reached. Stop another player first.')
            item=RecordingPlayback(record['channel'],**options)
            item.recording=record;item.recording_offset=offset;item.owner=handler.principal['owner']
            item.recording_data_ready = False
            # FFmpeg's existing readrate/seek controls this stream. Starting or
            # seeking a recording creates a new bridge/receiver, discarding the
            # previous file position's carousel rather than opening live TV.
            bridge.on_chunk = lambda block: push_data(item, block)
            app.SESSIONS[item.id]=item
        return {'id':item.id,'recording':record,'offset':offset}
    except Exception:
        bridge.close();raise
