"""DVR management, catalogue and bounded, seekable playback via authenticated TVH."""
import copy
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
from urllib.request import Request, urlopen
from access import atomic_json
import timezone_settings

UUID = re.compile(r'^[a-f0-9]{32}$')


def text(value):
    if isinstance(value, dict):
        value = next((v for v in value.values() if isinstance(v, str)), '')
    return str(value or '')[:8000]


def _safe_int(value, default=0):
    if isinstance(value, bool) or value is None:
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def entry_category(raw):
    sched = raw.get('sched_status')
    status = str(raw.get('status') or '')
    if sched in ('scheduled', 'recording', 'nostate', None, ''):
        return 'upcoming'
    if bool(raw.get('fileremoved')) or status == 'File missing':
        return 'removed'
    if (sched in ('failed', 'missed', 'invalid', 'completedError', 'completedWarning')
            or bool(raw.get('errorcode'))
            or status in ('Time missed', 'Too many data errors', 'File not created', 'Aborted by user', 'Not enough disk space')):
        return 'failed'
    return 'finished'


def catalogue(tvh_json, connection):
    rows, seen = [], set()
    start = 0
    while start < 10000:
        try:
            data = tvh_json('/api/dvr/entry/grid_finished', {'start': start, 'limit': min(500,10000-start)}, connection=connection)
        except HTTPError as error:
            if error.code in (401, 403):
                raise ValueError('Tvheadend denied DVR access. Use an account with recording management permissions in Connection settings.') from None
            raise
        entries = data.get('entries', []) if isinstance(data, dict) else None
        if not isinstance(entries, list):
            raise ValueError('Invalid Tvheadend recordings response.')
        for raw in entries:
            if not isinstance(raw, dict):
                continue
            identity = raw.get('uuid')
            if not isinstance(identity, str) or not UUID.fullmatch(identity) or identity in seen:
                continue
            seen.add(identity)
            filesize = _safe_int(raw.get('filesize'), 0)
            if raw.get('fileremoved') or raw.get('status') == 'File missing' or raw.get('sched_status') != 'completed' or filesize <= 0:
                continue
            start_real = _safe_int(raw.get('start_real') or raw.get('start'), 0)
            stop_real = _safe_int(raw.get('stop_real') or raw.get('stop'), 0)
            duration = min(604800, max(1, (stop_real - start_real) if stop_real > start_real else _safe_int(raw.get('duration'), 1)))
            rows.append({'id': identity, 'channel': raw.get('channel') if isinstance(raw.get('channel'), str) and UUID.fullmatch(raw['channel']) else None,
                         'channel_name': text(raw.get('channelname')), 'title': text(raw.get('disp_title') or raw.get('title')) or 'Recording',
                         'description': text(raw.get('disp_description') or raw.get('disp_summary')),
                         'start': start_real, 'duration': duration, 'size': max(0, filesize)})
        start += len(entries)
        if not entries or start >= _safe_int(data.get('total', start), start):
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


def dvb_subtitle_canvases(app, bridge, max_bytes=6 * 1024 * 1024):
    """Read a bounded prefix from the recording bridge; missing/late DDS falls back to 720x576."""
    try:
        req = Request(bridge.url, headers={'Range': f'bytes=0-{max_bytes - 1}'})
        with urlopen(req, timeout=8) as response:
            sample = response.read(max_bytes)
    except (HTTPError, URLError, TimeoutError, OSError, ValueError):
        return {}
    if not sample:
        return {}
    if not app.PROBE_LIMIT.acquire(timeout=1):
        return {}
    try:
        packets = subprocess.run(
            [app.FFPROBE, '-v', 'error', '-select_streams', 's',
             '-show_packets', '-show_data', '-show_entries', 'packet=stream_index,data',
             '-of', 'json', '-i', 'pipe:0'],
            input=sample, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=5
        )
        if packets.returncode or len(packets.stdout) > 4 * 1024 * 1024:
            return {}
        return app.subtitle_canvases(json.loads(packets.stdout))
    except (subprocess.TimeoutExpired, ValueError, UnicodeError, OSError):
        return {}
    finally:
        app.PROBE_LIMIT.release()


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
        canvases = dvb_subtitle_canvases(app, bridge)
        for track in dvb:
            track['canvas'] = list(canvases[track['stream_index']]) if track['stream_index'] in canvases else None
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
    replace_id = body.get('replace')
    adopt_fn = getattr(app, 'adopt_passthrough', None)
    if callable(adopt_fn):
        with app.LOCK:
            adopt_mode, old = adopt_fn(replace_id, handler.principal['owner'], recording_id=identity)
            if adopt_mode == 'keep':
                return {'id': old.id, 'recording': old.recording or record, 'offset': offset, 'passthrough': True, 'external': old.external_urls()}
    source_check=getattr(handler,'source_access_allowed',None)
    bridge = SourceBridge(lambda path, **kwargs: app.upstream(path, connection=connection, **kwargs), identity,allowed=source_check if callable(source_check) else lambda:True)
    try:
        info = source_tracks(app,record,connection,bridge=bridge)
        record = resolved_recording(record,info)
        if offset >= record['duration']:raise ValueError('Invalid recording position.')
        options = app.playback_options(body,info,handler.principal,handler.headers)
        policy = handler.principal['limits']
        use_dvb_interleave = (options.get('subtitle') is not None
                              and options.get('subtitle_codec') == 'dvb_subtitle'
                              and options.get('mode') not in ('copy', 'audio')
                              and not options.get('translation')
                              and not options.get('closed_caption')
                              and app.os.getenv('TAOHUB_DVB_INTERLEAVE', '1') != '0')
        class RecordingPlayback(app.Playback):
            def status(self):
                state = super().status()
                if state['ready']:
                    self.recording_data_ready = True
                return state
            def interleave_command(self):
                return app.dvb_interleave_command(bridge.url, ('-readrate', '1', '-ss', str(offset)))
            def encoder_command(self, folder, *args):
                command=app.command(folder,*args)
                if not use_dvb_interleave:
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
                if self.feed_input:
                    self.feed_input.close()
            def stop(self):
                try:super().stop()
                finally:bridge.close()
        with app.LOCK:
            adopt_mode, old = adopt_fn(replace_id, handler.principal['owner'], recording_id=identity) if callable(adopt_fn) else (None, None)
            if adopt_mode == 'keep':
                bridge.close()
                return {'id': old.id, 'recording': old.recording or record, 'offset': offset, 'passthrough': True, 'external': old.external_urls()}
            excluded = {old.id} if adopt_mode == 'replace' else set()
            if revision!=app.CONFIG_REVISION or handler.principal['revision']!=app.ACCESS.config['revision']:
                raise ValueError('Settings changed. Reload recordings and try again.')
            if sum(1 for k in app.SESSIONS if k not in excluded)>=app.MAX_SESSIONS or (app.ACCESS.config['enabled'] and sum(getattr(s,'owner',None)==handler.principal['owner'] for k,s in app.SESSIONS.items() if k not in excluded)>=policy['max_sessions']):
                raise ValueError('The simultaneous playback limit has been reached. Stop another player first.')
            item=RecordingPlayback(record['channel'],**options)
            item.recording=record;item.recording_offset=offset;item.owner=handler.principal['owner']
            raw_check = getattr(app, 'raw_ts_principal_allowed', None)
            item.raw_ts_allowed = bool(raw_check(handler.principal)) if callable(raw_check) else False
            item.recording_data_ready = False
            if adopt_mode == 'replace':
                old.closed = True
                if old.sleep_timer:
                    old.sleep_timer.cancel()
                item.id = old.id
                if hasattr(item, 'media_token'):
                    item.media_token = old.media_token
            # FFmpeg's existing readrate/seek controls this stream. Starting or
            # seeking a recording creates a new bridge/receiver, discarding the
            # previous file position's carousel rather than opening live TV.
            bridge.on_chunk = lambda block: push_data(item, block)
            app.SESSIONS[item.id]=item
        result = {'id':item.id,'recording':record,'offset':offset}
        external = item.external_urls() if callable(getattr(item, 'external_urls', None)) else None
        if external is not None:
            result['external'] = external
        return result
    except Exception:
        bridge.close();raise

class DvrConflict(ValueError):
    pass


# DVR administration is separate from read-only playback permissions.
DVR_FIELDS = {
    'entry': {'enabled','channel','config_name','title','start','stop','start_extra','stop_extra','comment','pri','retention','removal'},
    'autorec': {'enabled','name','title','channel','config_name','comment','weekdays','start','start_window','minduration','maxduration','fulltext','pri','record','start_extra','stop_extra','maxcount','maxsched','retention','removal'},
    'timerec': {'enabled','name','title','channel','config_name','comment','weekdays','start','stop','pri','retention','removal'},
}
DVR_LOCK = threading.RLock()


def dvr_revision(kind, row):
    import hashlib
    # Playback counters, file sizes and localized status change without editing.
    fields = DVR_FIELDS[kind] | {'uuid', 'sched_status'}
    return hashlib.sha256(json.dumps({k:v for k,v in row.items() if k in fields},sort_keys=True,ensure_ascii=False).encode()).hexdigest()


def dvr_settings(kind, conf):
    if not isinstance(conf,dict) or not conf or set(conf)-DVR_FIELDS[kind]:
        raise ValueError('Invalid recording settings fields.')
    for key,value in conf.items():
        if key in ('enabled','fulltext'):
            valid = type(value) is bool
        elif key=='weekdays':
            valid = isinstance(value,list) and len(value)<=7 and all(type(v) is int and 1<=v<=7 for v in value) and len(set(value))==len(value)
        elif key=='title' and kind=='entry':
            valid = isinstance(value,dict) and 0<len(value)<=16 and all(isinstance(k,str) and re.fullmatch('[a-z]{3}',k) and isinstance(v,str) and len(v)<=512 for k,v in value.items())
        elif key in ('start','stop','start_window'):
            valid = type(value) is int and (0<=value<=4102444800 if kind=='entry' else (-1 if kind=='autorec' else 0)<=value<=1439)
        elif key in ('start_extra','stop_extra'):
            valid = type(value) is int and -1<=value<=1440
        elif key=='pri':
            valid = type(value) is int and 0<=value<=6
        elif key=='record':
            valid = type(value) is int and 0<=value<=15
        elif key in ('minduration','maxduration'):
            valid = type(value) is int and 0<=value<=604800
        elif key in ('maxcount','maxsched','retention','removal'):
            valid = type(value) is int and 0<=value<=2147483647
        elif key in ('channel','config_name'):
            valid = isinstance(value,str) and (value=='' or UUID.fullmatch(value))
        else:
            valid = isinstance(value,str) and len(value)<=1024 and '\x00' not in value
        if not valid:raise ValueError('Invalid recording field: '+key)
    return dict(conf)


def _server_timezone(app):
    tz_settings = getattr(app, 'TIMEZONE_SETTINGS', None)
    return tz_settings.snapshot(include_list=False)['server_timezone'] if tz_settings else timezone_settings.DEFAULT_TIMEZONE


def order_dvr_profiles(profiles):
    """Place Tvheadend's built-in Default profile first while preserving relative order."""
    default_idx = None
    for idx, profile in enumerate(profiles):
        if not str(profile.get('name') or '').strip():
            default_idx = idx
            break
    if default_idx is None:
        for idx, profile in enumerate(profiles):
            if str(profile.get('name') or '').strip().lower() in ('default', '(default profile)', 'default profile'):
                default_idx = idx
                break
    ordered = list(profiles)
    if default_idx is not None and default_idx > 0:
        ordered.insert(0, ordered.pop(default_idx))
    return [{'uuid': p['uuid'], 'name': str(p.get('name') or '').strip() or 'Default'} for p in ordered]


def management(app, handler, body=None):
    if handler.principal.get('role')!='admin' or not handler.principal.get('username'):
        raise app.ChannelAccessDenied('Recording management requires a signed-in administrator.')
    scope=app.visibility_scope()
    kind=action=identity=None;conf={}
    if body is not None:
        kind=body.get('kind');action=body.get('action');identity=body.get('uuid')
        if body.get('scope')!=scope:raise DvrConflict('TVH changed. Reopen recording management.')
        if not isinstance(kind,str) or kind not in DVR_FIELDS or action not in ('save','delete','remove','stop'):
            raise ValueError('Invalid DVR operation.')
        if identity is not None and (not isinstance(identity,str) or not UUID.fullmatch(identity)):
            raise ValueError('Invalid DVR ID.')
        if not identity and action!='save':raise ValueError('A DVR ID is required.')
        if kind!='entry' and action in ('remove','stop'):raise ValueError('Invalid rule operation.')
        if identity and (not isinstance(body.get('revision'),str) or not re.fullmatch('[a-f0-9]{64}',body['revision'])):
            raise ValueError('Refresh recording settings before saving.')
        if action=='save':
            raw_settings=body.get('settings')
            req_tz=(body.get('timezone') or '').strip() if isinstance(body.get('timezone'),str) else ''
            if req_tz:
                req_tz=timezone_settings.validate_timezone(req_tz)
                if kind=='entry' and isinstance(raw_settings,dict):
                    raw_settings=dict(raw_settings)
                    if body.get('start_local'):raw_settings['start']=timezone_settings.local_to_epoch(body['start_local'],req_tz)
                    if body.get('stop_local'):raw_settings['stop']=timezone_settings.local_to_epoch(body['stop_local'],req_tz)
            conf=dvr_settings(kind,raw_settings)
            if req_tz and kind!='entry':
                server_tz=_server_timezone(app)
                if req_tz!=server_tz:
                    n_start,n_stop,n_window,n_days,_=timezone_settings.convert_rule_times(
                        conf.get('start',-1),conf.get('stop',-1),conf.get('start_window',-1),conf.get('weekdays'),req_tz,server_tz)
                    if 'start' in conf:conf['start']=n_start
                    if 'stop' in conf:conf['stop']=n_stop
                    if 'start_window' in conf:conf['start_window']=n_window
                    if 'weekdays' in conf:conf['weekdays']=n_days
        if action=='save' and not identity:
            if not {'channel','config_name','title'}<=conf.keys():raise ValueError('Channel, profile and title are required.')
            if not (any(v.strip() for v in conf['title'].values()) if kind=='entry' else conf['title'].strip()):raise ValueError('A recording title or title pattern is required.')
            if kind=='entry' and (type(conf.get('start')) is not int or type(conf.get('stop')) is not int or conf['stop']<=conf['start']):raise ValueError('Recording end must follow start.')
    connection=app.connection_snapshot()
    checked=set()
    def permitted(row):
        channel=row.get('channel')
        if channel:
            if channel not in checked:handler.allowed_channel(channel);checked.add(channel)
        elif app.channel_access_restricted(handler.channel_rule()):
            raise app.ChannelAccessDenied('Unrestricted channel access is required for an all-channel rule.')
    # New target ACL must be checked before profiles or recording objects are opened.
    if body is not None and 'channel' in conf:permitted(conf)
    def call(path, params, write=False):
        try:
            with app.upstream(path,params,connection=connection,method='POST' if write else 'GET',timeout=12) as response:
                payload=response.read(4*1024*1024+1)
        except HTTPError as error:
            if error.code in (401,403):raise ValueError('Tvheadend denied DVR access. Use an account with recording management permissions in Connection settings.') from None
            raise
        if len(payload)>4*1024*1024:raise ValueError('Tvheadend DVR response is too large.')
        try:result=json.loads(payload)
        except (ValueError,UnicodeError):raise ValueError('Invalid Tvheadend DVR response.') from None
        if not isinstance(result,dict) or result.get('error'):raise ValueError('Tvheadend rejected the recording operation. Check its recording permissions.')
        return result
    def grid(group):
        rows=[];seen=set()
        for start in range(0,10000,500):
            result=call('/api/dvr/'+group+'/grid',{'start':start,'limit':500})
            page=result.get('entries',[])
            total=result.get('total',start+len(page) if isinstance(page,list) else 0)
            if type(total) is not int or total<0:raise ValueError('Invalid Tvheadend DVR list size.')
            if not isinstance(page,list) or len(page)>500 or any(not isinstance(r,dict) or not isinstance(r.get('uuid'),str) or not UUID.fullmatch(r['uuid']) for r in page):raise ValueError('Invalid Tvheadend DVR list.')
            for row in page:
                if row['uuid'] in seen:raise ValueError('Tvheadend DVR list changed. Refresh it.')
                seen.add(row['uuid']);rows.append(row)
            if len(rows)>=total or not page:return rows
        raise ValueError('Too many DVR objects. Narrow the recording list in Tvheadend.')
    def public_row(group,raw):
        row={k:v for k,v in raw.items() if k in DVR_FIELDS[group] or k in ('uuid','disp_title','channelname','sched_status','status')}
        if group!='entry':
            for field in ('start','stop','start_window'):
                value=row.get(field)
                if value in ('Any',''):row[field]=-1
                elif isinstance(value,str) and re.fullmatch(r'\d{1,2}:\d{2}',value):
                    hour,minute=map(int,value.split(':'));row[field]=hour*60+minute
        if group=='entry':
            category=entry_category(raw)
            row['category']=category
            row['failed']=category=='failed'
            row['removed']=category=='removed'
            row['filesize']=max(0,_safe_int(raw.get('filesize'),0))
            broadcast=_safe_int(raw.get('broadcast'),0)
            if broadcast>0:row['broadcast']=broadcast
            start_real=_safe_int(raw.get('start_real') or raw.get('start'),0)
            stop_real=_safe_int(raw.get('stop_real') or raw.get('stop'),0)
            row['duration']=min(604800,max(0,(stop_real-start_real) if stop_real>start_real else _safe_int(raw.get('duration'),0)))
            row['disp_description']=text(raw.get('disp_description') or raw.get('disp_summary'))
        row['revision']=dvr_revision(group,raw)
        return row
    with DVR_LOCK:
        if body is None:
            profiles=grid('config');result={'scope':scope,'server_timezone':_server_timezone(app),'profiles':order_dvr_profiles(profiles),
                'channels':[{'id':c['id'],'name':c.get('name',''),'number':c.get('number','')} for c in handler.permitted_channels()],
                'all_channels':not app.channel_access_restricted(handler.channel_rule())}
            for group in DVR_FIELDS:
                rows=[]
                for raw in grid(group):
                    try:permitted(raw)
                    except (app.ChannelAccessDenied,ValueError):continue
                    rows.append(public_row(group,raw))
                result[group]=rows
            return result
        row=None
        if identity:
            row=next((r for r in grid(kind) if r['uuid']==identity),None)
            if row is None:raise ValueError('DVR object no longer exists.')
            permitted(row)
            if body['revision']!=dvr_revision(kind,row):raise DvrConflict('Recording settings changed. Refresh before saving.')
        if action!='save':
            if kind=='entry':
                if action=='stop' and row.get('sched_status')!='recording':raise ValueError('This recording is not running.')
                if action=='remove' and row.get('sched_status') in ('scheduled','recording'):raise ValueError('Stop or cancel the recording before deleting its file.')
                if action=='delete' and row.get('sched_status')=='recording':raise ValueError('Stop the recording before deleting its entry and file.')
                if action=='delete' and row.get('sched_status') not in ('scheduled','nostate',None):result=call('/api/idnode/delete',{'uuid':identity},True)
                else:result=call('/api/dvr/entry/'+('cancel' if action=='delete' else action),{'uuid':identity},True)
            else:result=call('/api/idnode/delete',{'uuid':identity},True)
        else:
            if kind=='entry' and row and row.get('sched_status') not in ('scheduled','nostate',None):raise ValueError('Only scheduled recordings can be edited. Use Stop for a running recording.')
            merged={**(public_row(kind,row) if row else {}),**conf};permitted(merged)
            profile=conf.get('config_name')
            if profile is not None and profile not in {p['uuid'] for p in grid('config')}:raise ValueError('Invalid recording profile.')
            if not identity and not {'channel','config_name','title'}<=conf.keys():raise ValueError('Channel, profile and title are required.')
            if not identity and not (any(v.strip() for v in conf['title'].values()) if kind=='entry' else conf['title'].strip()):raise ValueError('A recording title or title pattern is required.')
            if kind=='entry':
                if not merged.get('channel') or type(merged.get('start')) is not int or type(merged.get('stop')) is not int or merged['stop']<=merged['start']:raise ValueError('Recording end must follow start and a channel is required.')
                if not identity and merged['stop']<=time.time():raise ValueError('This program has already ended.')
            elif kind=='timerec':
                if not merged.get('channel') or any(type(merged.get(k)) is not int or not 0<=merged[k]<=1439 for k in ('start','stop')) or merged['start']==merged['stop']:raise ValueError('Select a channel and different start/end times.')
            elif merged.get('maxduration',0) and merged['maxduration']<merged.get('minduration',0):raise ValueError('Maximum duration must not be less than minimum duration.')
            if kind!='entry':
                for field in ('start','stop','start_window'):
                    if field in conf:conf[field]='Any' if conf[field]<0 else f"{conf[field]//60:02d}:{conf[field]%60:02d}"
            if identity:result=call('/api/idnode/save',{'node':json.dumps({'uuid':identity,**conf})},True)
            else:result=call('/api/dvr/'+kind+'/create',{'conf':json.dumps(conf)},True)
        return {'saved':True,**({'uuid':result['uuid']} if isinstance(result.get('uuid'),str) and UUID.fullmatch(result['uuid']) else {})}


DVR_SETTINGS_DEFAULTS = dict(instant_record_minutes=30)


def validate_dvr_settings(value):
    if not isinstance(value, dict) or set(value) != set(DVR_SETTINGS_DEFAULTS):
        raise ValueError('Provide all recording settings fields.')
    minutes = value['instant_record_minutes']
    if type(minutes) is not int or not 1 <= minutes <= 1440:
        raise ValueError('Default instant record time must be between 1 and 1440 whole minutes.')
    return dict(instant_record_minutes=minutes)


class DvrSettings:
    def __init__(self, directory):
        self.path = Path(directory) / 'dvr-settings.json'
        self.lock = threading.RLock()

    def snapshot(self, can_edit=False):
        with self.lock:
            data = json.loads(self.path.read_text()) if self.path.exists() else dict(revision=0, settings=DVR_SETTINGS_DEFAULTS)
            settings = validate_dvr_settings({**DVR_SETTINGS_DEFAULTS, **data.get('settings', {})})
            return dict(revision=data['revision'], settings=copy.deepcopy(settings), scope='server', can_edit=can_edit)

    def save(self, body):
        with self.lock:
            data = self.snapshot()
            if type(body.get('revision')) is not int:
                raise ValueError('Reload recording settings before saving.')
            if body['revision'] != data['revision']:
                return None
            settings = validate_dvr_settings(body.get('settings'))
            atomic_json(self.path, dict(revision=data['revision'] + 1, settings=settings))
            return self.snapshot(True)
