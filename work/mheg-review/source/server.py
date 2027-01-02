#!/usr/bin/env python3
"""TaoHub: a LAN frontend and HLS bridge for an existing Tvheadend."""
import atexit
import receiver_storage
import native_decode
from concurrent.futures import Future
from fractions import Fraction
from functools import lru_cache
import hashlib
import hmac
import json
import mimetypes
import math
import os
from pathlib import Path
import re
import shutil
import signal
import secrets
import ssl
import sys
from http.cookies import SimpleCookie
import subprocess
import tempfile
import threading
import time
from types import SimpleNamespace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import (Request, build_opener, HTTPDigestAuthHandler,
                            HTTPBasicAuthHandler, HTTPPasswordMgrWithDefaultRealm,
                            HTTPRedirectHandler)
import uuid

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from epg import GuideCache, guide_range, guide_search_query, guide_search_params, filter_search_events
import zh_search
try:
    import anthem_guard
except ImportError:
    anthem_guard = None
from access import (session_cookie_value, Access, validate_preferences, client_address, inside,
                    default_channel_access, channel_access_restricted, channel_allowed, filter_channels, DEFAULT_PLAYBACK,
                    ENCODER_PRESETS)
from translation import TranslationConfig, TranslationRuntime, CaptionSession, presentation as translation_presentation
from font_settings import FontSettings
import timezone_settings
from tv_settings import TVSettings
import bml_network
from mheg5 import MhegSession
import http.client
from datacast import DataReceiver as DatacastSession, DataSourceError, available as datacast_available
import hls_captions
import atsc
import recordings
import tvh_status
import logos
DATA_DIR = Path(globals().get('_PROFILE_DATA_DIR',os.getenv('DATA_DIR', str(ROOT / 'data'))))
_PROFILE_ID = globals().get('_PROFILE_ID','default')
SETTINGS_FILE = DATA_DIR / 'connection.json'
VISIBILITY_FILE = DATA_DIR / 'channel-visibility.json'
FFMPEG = os.getenv('FFMPEG', 'ffmpeg')
FFPROBE = os.getenv('FFPROBE', str(Path(FFMPEG).with_name('ffprobe')) if '/' in FFMPEG else 'ffprobe')
ENCODER = os.getenv('ENCODER', 'vaapi')
VAAPI_DEVICE = os.getenv('VAAPI_DEVICE', '/dev/dri/renderD128')
CPU_PRESET = os.getenv('CPU_PRESET', 'veryfast')
if CPU_PRESET not in ('ultrafast', 'superfast', 'veryfast', 'faster', 'fast', 'medium'):
    raise ValueError('CPU_PRESET must be an x264 preset from ultrafast to medium.')
ARIB_FONT = os.getenv('ARIB_FONT', 'Noto Sans CJK JP,Hiragino Maru Gothic ProN')
HOST, PORT = os.getenv('HOST', '0.0.0.0'), int(os.getenv('PORT', '8787'))
LEGACY_COOKIE_NAME = 'harbour_session' if PORT == 8787 else 'harbour_session_' + str(PORT)
COOKIE_NAME = 'taohub_session_' + str(PORT)
MAX_SESSIONS = int(os.getenv('MAX_SESSIONS', '3'))
IDLE_SECONDS = 60
WORK = Path(tempfile.mkdtemp(prefix='harbour-tv-'))
LOCK = threading.RLock()
SESSIONS = {}
NATIVE_TEST_ENABLED = os.getenv("TAOHUB_NATIVE_TEST", "0") == "1"
# Explicit operator-authorized two-minute admin diagnostic budget, not an account edit.
NATIVE_TEST_ADMIN_DIAGNOSTIC = os.getenv("TAOHUB_NATIVE_TEST_ADMIN_DIAGNOSTIC", "0") == "1"
CACHE = {'at': 0, 'channels': []}
TRACK_CACHE = {}
TRACK_INFLIGHT = {}
TAG_CACHE = {'at': 0, 'items': []}
GUIDE_CACHE = GuideCache()
PROBE_LIMIT = threading.BoundedSemaphore(2)
CONFIG = {'url': os.getenv('TVH_URL', '').rstrip('/'),
          'username': os.getenv('TVH_USER', ''), 'password': os.getenv('TVH_PASSWORD', '')}
CONFIG_REVISION = 0
SAVE_LOCK = threading.Lock()
ACCESS = Access(DATA_DIR)
TRANSLATION = TranslationConfig(DATA_DIR)
TRANSLATOR = TranslationRuntime(TRANSLATION)
CC_SETTINGS = TVSettings(DATA_DIR, "cc")
RECEIVER_SETTINGS = TVSettings(DATA_DIR, "receiver")
DVR_SETTINGS = recordings.DvrSettings(DATA_DIR)
FONT_SETTINGS = FontSettings(DATA_DIR)
TIMEZONE_SETTINGS = timezone_settings.TimezoneSettings(DATA_DIR)
ARTWORK_SECRET = secrets.token_bytes(32)


class ChannelAccessDenied(PermissionError):
    pass


def gpu_probe_input():
    # The shipped FFmpeg disables avdevice, so lavfi is not an input format.
    # Feed four black NV12 frames directly; no device/filter source is required.
    frame = b'\x10' * (720 * 576) + b'\x80' * (720 * 576 // 2)
    return (['-f', 'rawvideo', '-pixel_format', 'nv12', '-video_size', '720x576',
             '-framerate', '25', '-i', 'pipe:0'], frame * 4)


def _vaapi_probe(device, bob=False):
    filters = 'format=nv12,' + ('setfield=tff,' if bob else '') + 'hwupload'
    if bob:
        filters += ',deinterlace_vaapi=mode=bob:rate=field:auto=1'
    try:
        source, frames = gpu_probe_input()
        result = subprocess.run([FFMPEG, '-hide_banner', '-loglevel', 'error', '-nostdin',
                                 '-init_hw_device', 'vaapi=check:' + device, '-filter_hw_device', 'check',
                                 *source, '-vf', filters,
                                 '-frames:v', '4', '-c:v', 'h264_vaapi', '-b:v', '1000k', '-f', 'null', '-'],
                                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                                input=frames, timeout=5)
        if result.returncode == 0:
            return True, ''
        detail = getattr(result, 'stderr', '') or 'FFmpeg exited with status ' + str(result.returncode)
        if isinstance(detail, bytes):
            detail = detail.decode('utf-8', errors='replace')
    except subprocess.TimeoutExpired:
        detail = 'FFmpeg check timed out after 5 seconds.'
    except OSError as exc:
        detail = 'Unable to run the FFmpeg check: ' + str(exc)
    detail = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', '', detail)[-2000:].strip()
    print('Intel VAAPI ' + ('Bob' if bob else 'encoding') + ' check failed: ' + detail, file=sys.stderr, flush=True)
    return False, detail


@lru_cache(maxsize=2)
def _intel_bob_capability(device, minute):
    """Encoding and Bob are independent; failed smoke tests never lock out manual GPU use."""
    result = dict(available=False, selectable=False, bob_available=False, encode_error='', bob_error='')
    vendor = Path('/sys/class/drm') / Path(device).name / 'device/vendor'
    try:
        if not Path(device).exists():
            return dict(result, reason='No Intel render device is available to this TaoHub process. Check the Docker device mapping.')
        if vendor.exists() and vendor.read_text().strip().lower() != '0x8086':
            return dict(result, reason='The configured render device is not Intel.')
        if not os.access(device, os.R_OK | os.W_OK):
            return dict(result, reason='The render device is not readable and writable. Check its group permissions.')
    except OSError as exc:
        return dict(result, reason='Unable to inspect the render device: ' + str(exc))
    result['selectable'] = True
    result['available'], result['encode_error'] = _vaapi_probe(device)
    if result['available']:
        result['bob_available'], result['bob_error'] = _vaapi_probe(device, bob=True)
        reason = ('Intel GPU encoding and Bob checks passed.' if result['bob_available'] else
                  'Intel GPU encoding passed; Bob check failed. Auto uses CPU BWDIF with Intel GPU encoding. Manual Bob remains available.')
    else:
        reason = 'The Intel device is accessible, but the encoding check failed. Auto uses CPU. You can still select Intel GPU manually.'
    return dict(result, reason=reason)


def intel_bob_capability():
    return dict(_intel_bob_capability(VAAPI_DEVICE, int(time.monotonic() // 60)))



def dvb_interleave_command(input_url='pipe:0', input_args=()):
    # Stream copy orders late subtitle PES before video reaches sub2video. Never
    # decode, retime captions or pass upstream credentials to another process.
    return [FFMPEG, '-hide_banner', '-loglevel', 'error', '-nostdin',
            '-fflags', '+genpts+discardcorrupt', '-analyzeduration', '3000000',
            '-probesize', '5000000', '-thread_queue_size', '512',
            *input_args, '-i', input_url,
            '-map', '0:v:0', '-map', '0:a?', '-map', '0:s?', '-c', 'copy',
            '-max_interleave_delta', '4000000', '-max_muxing_queue_size', '4096',
            '-muxing_queue_data_threshold', '16777216',
            '-muxdelay', '0', '-muxpreload', '0', '-f', 'mpegts', 'pipe:1']


def terminate_encoder(process):
    if process is not None and process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=3)


def dvb_overlay_graph(main, subtitle, width, height, output='picture'):
    # Resize/composite the subtitle surface on VAAPI; the main video never leaves it.
    return (main + '[base];' + subtitle + '[sub];[base][sub]'
            f'overlay_vaapi=x=0:y=0:w={width}:h={height}:'
            f'eof_action=pass:repeatlast=0:shortest=0[{output}]')


def dvb_overlay_pixels_valid(data):
    width,height=128,96
    size=width*height*3//2
    if len(data)!=size*4:return False
    for frame,target in enumerate((235,150,64,235)):
        offset=frame*size
        if abs(data[offset+24*width+24]-target)>8:return False
        for x,y in ((2,2),(8,24),(24,80)):
            if abs(data[offset+y*width+x]-64)>4:return False
    return True


def _dvb_overlay_probe(device):
    # Exercise scaling, opaque / half-alpha / clear / redraw with synthetic pixels.
    # Exit status alone is insufficient: some drivers blend alpha differently.
    try:
        with tempfile.TemporaryDirectory(prefix='taohub-dvb-probe-') as directory:
            directory=Path(directory);main=directory/'base.nv12';sub=directory/'sub.bgra'
            main.write_bytes((bytes([64])*(128*96)+bytes([128])*(128*96//2))*4)
            frames=[]
            for alpha in (255,128,0,255):
                frame=bytearray(64*48*4)
                for y in range(8,16):
                    for x in range(8,24):frame[(y*64+x)*4:(y*64+x)*4+4]=bytes((255,255,255,alpha))
                frames.append(frame)
            sub.write_bytes(b''.join(frames))
            graph=dvb_overlay_graph('[0:v]hwupload','[1:v]hwupload',128,96,'blend')+';[blend]hwdownload,format=nv12[out]'
            args=[FFMPEG,'-hide_banner','-loglevel','error','-nostdin',
                  '-init_hw_device','vaapi=va:'+device,'-filter_hw_device','va',
                  '-f','rawvideo','-pixel_format','nv12','-video_size','128x96','-framerate','25','-i',str(main),
                  '-f','rawvideo','-pixel_format','bgra','-video_size','64x48','-framerate','25','-i',str(sub),
                  '-filter_complex',graph,'-map','[out]','-frames:v','4','-f','rawvideo','pipe:1']
            result=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=5)
            return result.returncode==0 and dvb_overlay_pixels_valid(result.stdout)
    except (OSError,subprocess.TimeoutExpired):return False


@lru_cache(maxsize=4)
def _intel_dvb_overlay_capability(device, epoch):
    vendor=Path('/sys/class/drm')/Path(device).name/'device/vendor'
    try:
        if not Path(device).exists() or not os.access(device,os.R_OK|os.W_OK):return False
        if vendor.exists() and vendor.read_text().strip().lower()!='0x8086':return False
    except OSError:return False
    return _dvb_overlay_probe(device)


def intel_dvb_overlay_available():
    if os.getenv('TAOHUB_DVB_GPU_OVERLAY','1')=='0':return False
    return _intel_dvb_overlay_capability(VAAPI_DEVICE,int(time.monotonic()//300))


def raw_ts_principal_allowed(principal):
    if not ACCESS.config['enabled']:
        return True
    if not principal:
        return False
    if principal.get('role') == 'admin' and principal.get('username'):
        return True
    policy = principal.get('limits', {})
    return (policy.get('max_bitrate_kbps', 0) >= 40000
            and policy.get('max_height', 0) >= 2160
            and policy.get('max_fps', 0) >= 60
            and set(policy.get('codecs', [])) == {'h264', 'h265'})


class PassthroughSession:
    def __init__(self, channel, owner, connection, recording=None):
        self.id = uuid.uuid4().hex
        self.media_token = secrets.token_hex(24)
        self.owner = owner
        self.source_profile = _PROFILE_ID
        self.channel = channel
        self.recording = recording
        self.recording_offset = 0
        self.connection = connection
        self.protected = ACCESS.config['enabled']
        self.raw_ts_allowed = True
        self.passthrough = False
        self.claimed = False
        self.closed = False
        self.error = None
        self.last_seen = time.monotonic()
        self.created = self.last_seen
        self.raw_lock = threading.Lock()
        self.raw_streams = set()
        self.raw_reader = 0
        self.datacast = None
        self.captions = None
        self.sleep_timer = None
        self.output = {'mode': 'passthrough'}

    def external_urls(self):
        return {'raw_url': '/ts/' + self.id + '/' + self.media_token + '/stream.ts'}

    def enter_passthrough(self):
        with self.raw_lock:
            self.passthrough = True
            self.claimed = True

    def status(self):
        self.last_seen = time.monotonic()
        return {'id': self.id, 'ready': True, 'passthrough': True, 'error': self.error,
                'external': self.external_urls(), 'output': self.output,
                'recording': self.recording, 'offset': self.recording_offset, 'finished': False}

    def stop(self):
        self.closed = True
        if self.sleep_timer:
            self.sleep_timer.cancel()
        with self.raw_lock:
            streams = list(self.raw_streams)
            self.raw_streams.clear()
        for raw in streams:
            try:
                raw.close()
            except OSError:
                pass


def adopt_passthrough(replace_id, owner, channel=None, recording_id=None):
    if not isinstance(replace_id, str) or not re.fullmatch(r'[a-f0-9]{32}', replace_id):
        return None, None
    old = SESSIONS.get(replace_id)
    if not isinstance(old, PassthroughSession) or old.closed or old.owner != owner:
        return None, None
    if getattr(old, 'source_profile', 'default') != _PROFILE_ID:
        return None, None
    if recording_id is not None:
        if not old.recording or old.recording.get('id') != recording_id:
            return None, None
    elif old.recording is not None or old.channel != channel:
        return None, None
    return ('keep' if old.claimed else 'replace'), old


def resolve_transcoding(settings, hardware, overrides=None):
    overrides = overrides or {}
    values = {**settings, **overrides}
    mode = values['mode']
    if mode == 'auto' or ('mode' not in overrides and mode == 'vaapi' and not hardware['available']):
        mode = 'vaapi' if hardware['available'] else 'cpu'
    algorithm = values['deinterlacer']
    if algorithm == 'auto':
        algorithm = 'vaapi_bob' if mode == 'vaapi' and hardware.get('bob_available', hardware['available']) else 'bwdif'
    elif algorithm == 'vaapi_bob' and 'deinterlacer' not in overrides and (mode != 'vaapi' or not hardware.get('bob_available', hardware['available'])):
        algorithm = 'bwdif'
    return {**values, 'mode': mode, 'deinterlacer': algorithm}


def transcoding_snapshot():
    saved = ACCESS.transcoding_defaults()
    hardware = intel_bob_capability()
    return dict(scope='server', **saved, hardware=hardware,
                effective=resolve_transcoding(saved['settings'], hardware))


def validate_address(value):
    if not isinstance(value, str) or len(value) > 2048:
        raise ValueError('Enter a valid Tvheadend HTTP or HTTPS address.')
    value = value.strip().rstrip('/')
    parsed = urlsplit(value)
    if (parsed.scheme not in ('http', 'https') or not parsed.hostname
            or parsed.username is not None or parsed.password is not None
            or parsed.query or parsed.fragment or any(c.isspace() for c in value)
            or any(ord(c) < 32 for c in value)):
        raise ValueError('Use an HTTP(S) server address without credentials, a query, or a fragment.')
    try:
        parsed.port
    except ValueError:
        raise ValueError('The server port is invalid.') from None
    return value


if SETTINGS_FILE.exists():
    saved = json.loads(SETTINGS_FILE.read_text())
    CONFIG = {'url': validate_address(saved['url']),
              'username': str(saved.get('username', '')), 'password': str(saved.get('password', ''))}


def connection_snapshot():
    with LOCK:
        return dict(CONFIG)


def public_settings():
    config = connection_snapshot()
    return {'url': config['url'], 'username': config['username'],
            'has_password': bool(config['password']), 'configured': bool(config['url'])}


def candidate_settings(body):
    current = connection_snapshot()
    address = validate_address(body.get('url', ''))
    username, password = body.get('username', ''), body.get('password', '')
    if not isinstance(username, str) or not isinstance(password, str):
        raise ValueError('Username and password must be text.')
    if len(username) > 256 or len(password) > 1024:
        raise ValueError('Username or password is too long.')
    # Never forward a saved password to a newly entered server or identity.
    if not password and not body.get('clear_password'):
        if address == current['url'] and username == current['username']:
            password = current['password']
    return {'url': address, 'username': username, 'password': password}


def save_settings(candidate):
    global CONFIG_REVISION
    with SAVE_LOCK:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        descriptor, name = tempfile.mkstemp(prefix='.connection-', dir=DATA_DIR)
        try:
            with os.fdopen(descriptor, 'w') as handle:
                json.dump(candidate, handle)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(name, SETTINGS_FILE)
        finally:
            if os.path.exists(name):
                os.unlink(name)
        with LOCK:
            CONFIG.clear()
            CONFIG.update(candidate)
            CONFIG_REVISION += 1
            CACHE.update(at=0, channels=[])
            TRACK_CACHE.clear()
            GUIDE_CACHE.clear()
            TAG_CACHE.update(at=0, items=[])
            old_ids = [key for key,item in SESSIONS.items() if vars(item).get('source_profile','default')==_PROFILE_ID]
            old_sessions = [SESSIONS.pop(key) for key in old_ids]
        for item in old_sessions:
            item.stop()


def visibility_scope():
    return hashlib.sha256(connection_snapshot()['url'].encode()).hexdigest()


def catalog_revision(items):
    # Include only the caller's permitted catalogue; blocked channels cannot
    # influence their counts or reveal changes through this revision.
    data = sorted((c['id'], c.get('name', ''), c.get('number', 0), sorted(c.get('tags', []))) for c in items)
    return hashlib.sha256(json.dumps(data, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()


def visibility_store():
    if not VISIBILITY_FILE.exists():
        return {'version': 1, 'servers': {}}
    return json.loads(VISIBILITY_FILE.read_text())


def visibility_snapshot():
    with SAVE_LOCK:
        scope = visibility_scope()
        saved = visibility_store()['servers'].get(scope, {})
        return {'scope': scope, 'revision': saved.get('revision', 0),
                'hidden': saved.get('hidden', [])}


def save_visibility(body):
    hidden, revision = body.get('hidden'), body.get('revision')
    if (not isinstance(hidden, list) or len(hidden) > 10000
            or any(not isinstance(item, str) or not re.fullmatch(r'[a-f0-9]{32}', item) for item in hidden)
            or type(revision) is not int or revision < 0):
        raise ValueError('Invalid channel visibility settings.')
    with SAVE_LOCK:
        scope = visibility_scope()
        store = visibility_store()
        previous = store['servers'].get(scope, {})
        if body.get('scope') != scope or revision != previous.get('revision', 0):
            return None
        saved = {'revision': revision + 1, 'hidden': sorted(set(hidden))}
        store['servers'][scope] = saved
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        descriptor, name = tempfile.mkstemp(prefix='.visibility-', dir=DATA_DIR)
        try:
            with os.fdopen(descriptor, 'w') as handle:
                json.dump(store, handle)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(name, VISIBILITY_FILE)
        finally:
            if os.path.exists(name):
                os.unlink(name)
        return {'scope': scope, **saved}


class DigestAuth(HTTPDigestAuthHandler):
    def get_algorithm_impls(self, algorithm):
        algorithms = {'MD5': 'md5', 'SHA': 'sha1', 'SHA-256': 'sha256', 'SHA-512-256': 'sha512_256'}
        name = algorithms.get(algorithm.upper())
        if not name:
            return super().get_algorithm_impls(algorithm)
        def digest(value):
            return hashlib.new(name, value.encode('utf-8')).hexdigest()
        return digest, lambda secret, data: digest(secret + ':' + data)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise HTTPError(req.full_url, code, 'Tvheadend redirected the request. Use its direct API address.', headers, fp)


def upstream(path, params=None, timeout=12, connection=None, headers=None, method=None):
    config = connection if connection is not None else connection_snapshot()
    if not config['url']:
        raise ValueError('Open Connection settings and enter your Tvheadend address.')
    manager = HTTPPasswordMgrWithDefaultRealm()
    manager.add_password(None, config['url'], config['username'], config['password'])
    opener = build_opener(DigestAuth(manager), HTTPBasicAuthHandler(manager), NoRedirect())
    data = urlencode(params or {}).encode() if method == 'POST' else None
    url = config['url'] + path + (('?' + urlencode(params)) if params and method != 'POST' else '')
    request_headers = {'User-Agent': 'TaoHub/0.27', **({'Content-Type':'application/x-www-form-urlencoded'} if data is not None else {}), **(headers or {})}
    return opener.open(Request(url, data=data, headers=request_headers, method=method), timeout=timeout)


def tvh_json(path, params=None, connection=None):
    with upstream(path, params, connection=connection) as response:
        payload = response.read(8 * 1024 * 1024 + 1)
    if len(payload) > 8 * 1024 * 1024:
        raise ValueError('Tvheadend response is too large.')
    try:
        return json.loads(payload)
    except (ValueError, UnicodeError):
        raise ValueError('Invalid Tvheadend response.') from None


def number(channel):
    try:
        return float(channel.get('number', 0))
    except (ValueError, TypeError):
        return 0


def channels():
    with LOCK:
        if time.monotonic() - CACHE['at'] < 30:
            return list(CACHE['channels'])
        config, revision = dict(CONFIG), CONFIG_REVISION
    items = fetch_channels(config)
    with LOCK:
        if revision == CONFIG_REVISION:
            CACHE.update(at=time.monotonic(), channels=items)
    return items


def fetch_channels(connection):
    entries, seen, start = [], set(), 0
    while True:
        data = tvh_json('/api/channel/grid', {'start': start, 'limit': 500}, connection=connection)
        page = data.get('entries', [])
        fresh = [c for c in page if c['uuid'] not in seen]
        entries.extend(fresh)
        seen.update(c['uuid'] for c in fresh)
        start += len(page)
        total = data.get('total', data.get('totalCount'))
        if not fresh or (total is not None and start >= int(total)) or (total is None and len(page) < 500):
            break
    items = [{'id': c['uuid'], 'name': c['name'], 'number': c.get('number', 0),
              'tags': list(c.get('tags', [])), 'artwork': artwork_reference(c.get('icon_public_url') or c.get('icon'), c['uuid']) or logos.reference(c.get('icon_public_url') or c.get('icon'),c['uuid'],connection,ARTWORK_SECRET)}
             for c in entries if c.get('enabled', True)]
    items.sort(key=lambda c: (number(c), c['name']))
    return items


def channel_tags():
    with LOCK:
        if time.monotonic() - TAG_CACHE['at'] < 30:
            return list(TAG_CACHE['items'])
        config, revision = dict(CONFIG), CONFIG_REVISION
    data = tvh_json('/api/channeltag/list', connection=config)
    items = [{'id': item['key'], 'name': item['val']} for item in data.get('entries', [])]
    items.sort(key=lambda item: item['name'].casefold())
    with LOCK:
        if revision == CONFIG_REVISION:
            TAG_CACHE.update(at=time.monotonic(), items=items)
    return items


def known_channel(value):
    if not isinstance(value, str) or not re.fullmatch(r'[a-f0-9]{32}', value):
        raise ValueError('Invalid channel ID.')
    if not any(c['id'] == value for c in channels()):
        raise ValueError('This channel is unavailable. Refresh the channel list.')
    return value


def track_info(channel, refresh=False):
    with LOCK:
        revision, config = CONFIG_REVISION, dict(CONFIG)
        cached = TRACK_CACHE.get((revision, channel))
        if not refresh and cached and time.monotonic() - cached[0] < 300:
            return cached[1]
        key = (revision, channel)
        future = TRACK_INFLIGHT.get(key)
        owner = future is None
        if owner:
            future = Future()
            TRACK_INFLIGHT[key] = future
    if not owner:
        return future.result(timeout=25)
    acquired = PROBE_LIMIT.acquire(timeout=1)
    try:
        if not acquired:
            raise ValueError('Source detection is busy. Try Detect tracks again in a moment.')
        result = probe_tracks(channel, config)
        if result['subtitles'] and (result['width'] <= 0 or result['height'] <= 0):
            raise ValueError('Video dimensions were not detected yet. Try Detect tracks again.')
        with LOCK:
            if revision != CONFIG_REVISION:
                raise ValueError('The connection changed. Select the channel again.')
            TRACK_CACHE[(revision, channel)] = (time.monotonic(), result)
        future.set_result(result)
        return result
    except Exception as exc:
        future.set_exception(exc)
        raise
    finally:
        if acquired:
            PROBE_LIMIT.release()
        with LOCK:
            TRACK_INFLIGHT.pop(key, None)


def probe_tracks(channel, connection):
    metadata = tempfile.TemporaryFile()
    captured, capture_lock = bytearray(), threading.Lock()
    process = subprocess.Popen([FFPROBE, '-v', 'error', '-analyzeduration', '4000000',
        '-probesize', '6000000', '-read_intervals', '%+0.6', '-show_frames', '-show_entries',
        'stream=index,codec_name,profile,codec_type,width,height,field_order,r_frame_rate,avg_frame_rate,closed_captions:stream_tags=language:stream_disposition=attached_pic:frame=media_type,interlaced_frame:frame_side_data=side_data_type',
        '-of', 'json', '-i', 'pipe:0'], stdin=subprocess.PIPE,
        stdout=metadata, stderr=subprocess.DEVNULL)
    errors = []
    def feed_probe():
        try:
            with upstream('/stream/channel/' + channel, {'profile': 'pass'}, connection=connection) as stream:
                remaining = 6 * 1024 * 1024
                while remaining > 0 and process.poll() is None:
                    block = stream.read(min(32768, remaining))
                    if not block:
                        break
                    with capture_lock:
                        captured.extend(block)
                    process.stdin.write(block)
                    remaining -= len(block)
        except (HTTPError, URLError, TimeoutError, OSError) as exc:
            errors.append(exc)
        finally:
            try:
                process.stdin.close()
            except (OSError, ValueError):
                pass
    threading.Thread(target=feed_probe, daemon=True).start()
    try:
        process.wait(timeout=16)
        metadata.seek(0)
        output = metadata.read(2 * 1024 * 1024)
        if errors and isinstance(errors[0], HTTPError):
            raise errors[0]
        if process.returncode:
            raise ValueError('Unable to inspect subtitle tracks. Try Detect tracks again.')
        data = json.loads(output)
        with capture_lock:
            data['closed_caption_services'] = atsc.services(bytes(captured))
        result = describe_tracks(data)
        if not result['has_video'] and not result['has_audio']:
            raise ValueError('No video or audio was detected. Try Detect tracks again.')
        if result.get('video_codec') == 'cavs' and (not result.get('scan_known') or not result.get('source_frame_rate') or not result.get('video_profile')):
            with capture_lock:
                sample = bytes(captured)
            result = probe_avs_sequence(result, sample)
        dvb_tracks = [track for track in result['subtitles'] if track['codec'] == 'dvb_subtitle']
        if dvb_tracks:
            # FFprobe does not expose DVB decoder canvas dimensions in streams.
            # Inspect only subtitle packets from the same bounded source sample.
            with capture_lock:
                sample = bytes(captured)
            packets = subprocess.run([FFPROBE, '-v', 'quiet', '-select_streams', 's',
                '-show_packets', '-show_data', '-show_entries', 'packet=stream_index,data',
                '-of', 'json', '-i', 'pipe:0'], input=sample, capture_output=True, timeout=5)
            if packets.returncode:
                raise ValueError('Unable to inspect the DVB subtitle canvas. Try Detect tracks again.')
            canvases = subtitle_canvases(json.loads(packets.stdout))
            for track in dvb_tracks:
                track['canvas'] = list(canvases[track['stream_index']]) if track['stream_index'] in canvases else None
        return result
    except subprocess.TimeoutExpired:
        raise ValueError('Source detection timed out. Try Detect tracks again.') from None
    finally:
        if process.poll() is None:
            process.kill()
            process.wait(timeout=3)
        metadata.close()


def avs_sequence_info(elementary):
    """Read AVS1-P2/P16 sequence metadata from demuxed video, never raw TS.

    Layout follows FFmpeg's cavsdec.c decode_seq_header. AVS frame-rate codes
    describe frames, so interlaced 25 fps becomes 50 fields/s in Auto.
    """
    rates = {1: '24000/1001', 2: '24', 3: '25', 4: '30000/1001',
             5: '30', 6: '50', 7: '60000/1001', 8: '60'}
    start = 0
    while True:
        start = elementary.find(b'\x00\x00\x01\xb0', start)
        if start < 0:
            return None
        start += 4
        header = elementary[start:start + 8]
        if len(header) < 8:
            return None
        bits = int.from_bytes(header, 'big')
        profile = bits >> 56
        progressive = bool((bits >> 47) & 1)
        width, height = (bits >> 33) & 0x3fff, (bits >> 19) & 0x3fff
        chroma, precision = (bits >> 17) & 3, (bits >> 14) & 7
        aspect, rate = (bits >> 10) & 15, (bits >> 6) & 15
        if (profile not in (0x20, 0x48) or not 0 < width <= 8192 or not 0 < height <= 8192
                or chroma != 1 or precision != 1 or aspect not in (1, 2, 3, 4) or rate not in rates):
            continue
        return {'width': width, 'height': height, 'source_frame_rate': rates[rate],
                'interlaced': not progressive, 'scan_known': True,
                'scan_detection': 'avs_sequence',
                'video_profile': 'Guangdian' if profile == 0x48 else 'JiZhun'}


def probe_avs_sequence(info, sample):
    # Reuse the bounded capture: do not open a second live TV connection or
    # rely on the decoder producing a frame inside FFprobe's short interval.
    try:
        result = subprocess.run([FFMPEG, '-hide_banner', '-loglevel', 'error', '-nostdin',
            '-analyzeduration', '3000000', '-probesize', '5000000', '-i', 'pipe:0',
            '-map', '0:v:0', '-c:v', 'copy', '-an', '-sn', '-dn', '-f', 'cavsvideo', 'pipe:1'],
            input=sample, capture_output=True, timeout=5)
        header = avs_sequence_info(result.stdout) if result.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        header = None
    if not header:
        return info
    # Preserve decoded scan evidence and independently known frame rates.
    merged = {**info}
    if not info.get('scan_known'):
        merged.update(interlaced=header['interlaced'], scan_known=True,
                      scan_detection=header['scan_detection'])
    if not info.get('source_frame_rate'):
        merged['source_frame_rate'] = header['source_frame_rate']
    for key in ('width', 'height', 'video_profile'):
        if not merged.get(key):
            merged[key] = header[key]
    return merged


def subtitle_canvases(data):
    """DVB display definition (EN 300 743); DDS wins, PCS bounds infer HD vs SD.

    Coordinates include the display-window offsets in the decoder, so scale
    the complete display canvas, never the cropped glyph/region rectangle.
    Streams with neither DDS nor valid PCS are omitted so FFmpeg auto-adapts.
    """
    result = {}
    pcs_bounds = {}
    for packet in data.get('packets', []):
        raw = bytearray()
        for line in packet.get('data', '').splitlines():
            if ':' not in line:
                continue
            value = line.split(':', 1)[1].split('  ', 1)[0].replace(' ', '')
            try:
                raw.extend(bytes.fromhex(value))
            except ValueError:
                continue
        offset = 2 if len(raw) >= 2 and raw[0] == 0x20 and raw[1] == 0x00 else 0
        while offset + 6 <= len(raw) and raw[offset] == 0x0f:
            kind = raw[offset + 1]
            size = int.from_bytes(raw[offset + 4:offset + 6], 'big')
            body = offset + 6
            if body + size > len(raw):
                break
            if kind == 0x14 and size >= 5:
                width = int.from_bytes(raw[body + 1:body + 3], 'big') + 1
                height = int.from_bytes(raw[body + 3:body + 5], 'big') + 1
                if not (0 < width <= 8192 and 0 < height <= 8192):
                    raise ValueError('The DVB subtitle canvas is too large.')
                result[packet['stream_index']] = (width, height)
            elif kind == 0x10 and size >= 8:
                stream_idx = packet['stream_index']
                max_x, max_y = pcs_bounds.get(stream_idx, (0, 0))
                for pos in range(body + 2, body + size - 5, 6):
                    rx = int.from_bytes(raw[pos + 2:pos + 4], 'big')
                    ry = int.from_bytes(raw[pos + 4:pos + 6], 'big')
                    if rx > max_x:
                        max_x = rx
                    if ry > max_y:
                        max_y = ry
                pcs_bounds[stream_idx] = (max_x, max_y)
            offset = body + size
    for stream_idx, (max_x, max_y) in pcs_bounds.items():
        if stream_idx not in result:
            result[stream_idx] = (1920, 1080) if (max_x >= 720 or max_y >= 576) else (720, 576)
    return result


def describe_tracks(data):
    streams = data.get('streams', [])
    video = next((s for s in streams if s.get('codec_type') == 'video'
                  and not s.get('disposition', {}).get('attached_pic')), {})
    audio_streams = [s for s in streams if s.get('codec_type') == 'audio']
    subtitle_streams = [s for s in streams if s.get('codec_type') == 'subtitle']
    names = {'chi':'Chinese', 'zho':'Chinese', 'chs':'Chinese (Simplified)',
             'cht':'Chinese (Traditional)', 'eng':'English', 'jpn':'Japanese'}
    tracks = []
    for ordinal, item in enumerate(subtitle_streams):
        codec = item.get('codec_name')
        if codec not in ('dvb_subtitle', 'arib_caption'):
            continue
        language = str(item.get('tags', {}).get('language', '')).lower()
        if codec == 'arib_caption' and not language:
            language = 'jpn'
        label = names.get(language, language.upper() or 'Unknown language')
        tracks.append({'index': ordinal, 'stream_index': item.get('index'), 'language': language,
                       'codec': codec, 'canvas': None,
                       'label': f'{label} · {"ARIB" if codec == "arib_caption" else "DVB"} track {ordinal + 1}'})
    tracks.extend(atsc.tracks(data, video, len(subtitle_streams)))
    rate = None
    for value in (video.get('avg_frame_rate'), video.get('r_frame_rate')):
        try:
            candidate = Fraction(str(value))
            if 1 <= candidate <= 120:
                rate = candidate
                break
        except (ValueError, ZeroDivisionError):
            pass
    field_order = video.get('field_order', 'unknown')
    video_frames = [frame for frame in data.get('frames', []) if frame.get('media_type') == 'video']
    interlaced = field_order in ('tt', 'bb', 'tb', 'bt') or any(frame.get('interlaced_frame') for frame in video_frames)
    known_scan = interlaced or field_order == 'progressive' or any(
        frame.get('interlaced_frame') in (0, 1) for frame in video_frames)
    return {'subtitles': tracks, 'has_video': bool(video), 'has_audio': bool(audio_streams),
            'video_codec': video.get('codec_name'), 'video_profile': video.get('profile'),
            'audio_codecs': [s.get('codec_name') for s in audio_streams],
            'audio_only': not video and bool(audio_streams), 'audio_tracks': len(audio_streams),
            'width': int(video.get('width', 0)),
            'height': int(video.get('height', 0)), 'source_frame_rate': str(rate) if rate else None,
            'interlaced': interlaced, 'scan_known': known_scan}


@lru_cache(maxsize=4)
def arib_decoder_available(executable):
    try:
        result = subprocess.run([executable, '-hide_banner', '-decoders'],
                                capture_output=True, text=True, timeout=5)
        return result.returncode == 0 and bool(re.search(r'^\s*S\S*\s+libaribcaption\s', result.stdout, re.M))
    except (OSError, subprocess.TimeoutExpired):
        return False


@lru_cache(maxsize=4)
def broadcast_decoder_capabilities(executable):
    """Inspect the executable used by this process, including containers."""
    try:
        result = subprocess.run([executable, '-hide_banner', '-decoders'],
                                capture_output=True, text=True, timeout=5)
        listing = result.stdout if result.returncode == 0 else ''
    except (OSError, subprocess.TimeoutExpired):
        listing = ''
    cavs = re.search(r'^\s*V\S*\s+cavs\s+([^\n]+)', listing, re.M)
    return {'cavs': bool(cavs),
            'avs_plus_advertised': bool(cavs and re.search(r'P16|Guangdian|AVS\+', cavs[1], re.I)),
            'dra': bool(re.search(r'^\s*A\S*\s+(?:libdra|dra)\s', listing, re.M))}


def subtitle_capabilities(info):
    tracks = []
    for item in info['subtitles']:
        arib = item.get('codec') == 'arib_caption'
        closed_caption = item.get('codec') in atsc.CODECS
        supported = atsc.available() if closed_caption else not arib or arib_decoder_available(FFMPEG)
        tracks.append({**item, 'supported': supported,
            'unavailable_reason': None if supported else 'ATSC captions require the bundled CCExtractor engine. Rebuild the updated server image.' if closed_caption else
                'ARIB subtitles require FFmpeg with libaribcaption. Rebuild the v0.6 Docker image or install an ARIB-capable FFmpeg build.'})
    return {**info, 'subtitles': tracks}


def resolve_processing(info, requested):
    source = Fraction(info['source_frame_rate']) if info.get('source_frame_rate') else None
    if requested == 'auto':
        if source is None or not info.get('scan_known'):
            raise ValueError('Source frame rate or scan type could not be detected. Detect tracks again or select a manual frame rate.')
        output = source * 2 if info['interlaced'] else source
    else:
        output = Fraction(str(requested))
    if info.get('scan_known') and not info.get('interlaced'):
        method = 'none'
    else:
        method = 'send_field' if output > (source * Fraction(3, 2) if source else 30) else 'send_frame'
    return {'frame_rate': str(output), 'deinterlace': method,
            'source_frame_rate': str(source) if source else None, 'interlaced': info.get('interlaced')}


def select_auto_subtitle(info, language='any'):
    aliases = {'chi': ('chi', 'zho', 'zh', 'yue', 'cmn'), 'jpn': ('jpn', 'ja'), 'eng': ('eng', 'en')}
    tracks = [t for t in info.get('subtitles', []) if t.get('supported', True)
              and (t.get('codec') != 'arib_caption' or arib_decoder_available(FFMPEG))
              and (t.get('codec') not in atsc.CODECS or atsc.available())]
    preferred = [t for t in tracks if str(t.get('language', '')).lower() in aliases.get(language, ())]
    return (preferred or tracks)[0]['index'] if tracks else None


class PlaybackUnavailable(ValueError):
    pass

def playback_options(body, info, principal, headers):
    defaults = ACCESS.transcoding_defaults()['settings']
    if 'cpu_preset' in body or 'vaapi_quality' in body:
        raise ValueError('Encoding presets are server-wide. Use Global transcoding settings.')
    audio_only = body.get('codec') == 'audio' or info.get('audio_only', False)
    hardware = dict(available=False,bob_available=False) if audio_only else intel_bob_capability()
    settings = resolve_transcoding(defaults, hardware, body)
    mode, audio = settings['mode'], int(body.get('audio', 0))
    requested_rate = str(settings['frame_rate'])
    codec = settings['codec']
    compatibility = settings['compatibility']
    if compatibility == 'auto':
        compatibility = 'ios' if re.search(r'iPhone|iPad|iPod', headers.get('User-Agent', '')) else 'standard'
    bitrate_kbps = settings['bitrate_kbps']
    subtitle = body.get('subtitle', 'auto' if defaults['subtitle_mode'] == 'auto' and mode != 'copy' else None)
    deinterlacer = settings['deinterlacer']
    if deinterlacer not in ('bwdif', 'yadif', 'bob', 'vaapi_bob'):
        raise ValueError('Invalid deinterlacer.')
    if deinterlacer == 'vaapi_bob' and mode != 'vaapi':
        raise ValueError('Hardware bob requires Intel GPU processing. Select CPU bob on an ARM / CPU server.')
    subtitle_language = body.get('subtitle_language', defaults['subtitle_language'])
    if subtitle_language not in ('any', 'chi', 'jpn', 'eng'):
        raise ValueError('Invalid subtitle language.')
    max_height = settings['max_height']
    if type(max_height) is not int or not 0 <= max_height <= 4320:
        raise ValueError('Invalid maximum video height.')
    if (mode not in ('vaapi', 'cpu', 'copy') or not 0 <= audio <= 7
            or requested_rate not in ('auto', '25', '50', '30', '60', '30000/1001', '60000/1001')
            or codec not in ('h264', 'h265', 'audio') or compatibility not in ('standard', 'hq', 'ios', 'sd_smooth', 'sd_low', 'oneseg') or isinstance(bitrate_kbps, bool)
            or not isinstance(bitrate_kbps, int) or not 500 <= bitrate_kbps <= 40000):
        raise ValueError('Invalid playback settings.')
    if subtitle is not None:
        if subtitle != 'auto' and (isinstance(subtitle, bool) or not isinstance(subtitle, int) or not 0 <= subtitle <= 31):
            raise ValueError('Invalid subtitle track.')
        if mode == 'copy':
            raise ValueError('Subtitles require Intel or CPU video processing.')
    audio_bitrate = body.get('audio_bitrate_kbps', 160)
    if type(audio_bitrate) is not int or not 32 <= audio_bitrate <= 256:
        raise ValueError('Audio bitrate must be between 32 and 256 kbps.')
    if audio_only:
        if info.get('audio_tracks') == 0:raise PlaybackUnavailable('No audio track was detected for this channel.')
        mode, subtitle, bitrate_kbps = 'audio', None, audio_bitrate
    elif subtitle == 'auto':
        subtitle = select_auto_subtitle(info, subtitle_language)
    video_codec = info.get('video_codec')
    audio_codecs = info.get('audio_codecs', [])
    if (not audio_only and video_codec == 'cavs') or (audio < len(audio_codecs) and audio_codecs[audio] == 'dra'):
        capabilities = broadcast_decoder_capabilities(FFMPEG)
        if not audio_only and video_codec == 'cavs' and mode != 'copy' and not capabilities['cavs']:
            raise PlaybackUnavailable('This FFmpeg build has no CAVS decoder. Install an AVS+ capable FFmpeg and matching FFprobe.')
        profile = info.get('video_profile')
        if (not audio_only and video_codec == 'cavs' and (profile == 72 or re.search(r'Guangdian|AVS\+|P16',str(profile),re.I))
                and not capabilities.get('avs_plus_advertised', True)):
            raise PlaybackUnavailable('This FFmpeg build advertises only AVS JiZhun, not AVS+ Guangdian. Select an AVS+ capable FFmpeg and matching FFprobe.')
        if audio < len(audio_codecs) and audio_codecs[audio] == 'dra' and not capabilities['dra']:
            raise PlaybackUnavailable('This FFmpeg build has no DRA audio decoder. Install a DRA-capable FFmpeg and matching FFprobe.')
    if not audio_only and video_codec in ('cavs', 'avs2', 'avs3'):
        if mode == 'copy':
            raise ValueError('AVS video requires transcoding to H.264 or HEVC. Select Intel GPU or CPU mode.')
        if mode == 'vaapi' and deinterlacer == 'vaapi_bob':
            # Decode/deinterlace AVS on CPU, then upload to the VAAPI encoder.
            deinterlacer = 'bwdif'
    if audio_only:
        mode, subtitle = 'audio', None
    elif compatibility in ('ios', 'oneseg', 'hq', 'sd_low', 'sd_smooth') and mode == 'copy':
        raise ValueError('This playback mode requires Intel or CPU video processing.')
    if info.get('audio_tracks') and audio >= info['audio_tracks']:
        raise ValueError('This audio track is unavailable. Select another audio track.')
    processing = resolve_processing(info, requested_rate) if mode not in ('copy', 'audio') else None
    if compatibility == 'ios' and processing:
        codec, bitrate_kbps = 'h264', min(bitrate_kbps, 4000)
        if Fraction(processing['frame_rate']) > 60:
            processing = resolve_processing(info, '60')
    elif compatibility == 'hq' and processing:
        codec, bitrate_kbps = 'h264', max(bitrate_kbps, 16000)
    elif compatibility == 'oneseg' and processing:
        codec, bitrate_kbps = 'h264', min(bitrate_kbps, 350)
        max_height = min(max_height, 180) if max_height else 180
        processing = {'deinterlace': 'send_frame' if info.get('interlaced') else 'none', 'frame_rate': '15'}
    elif compatibility == 'sd_low' and processing:
        bitrate_kbps = min(bitrate_kbps, 1000)
        max_height = min(max_height, 480) if max_height else 480
        src = Fraction(info['source_frame_rate']) if info.get('source_frame_rate') else None
        if src is not None:
            if info.get('interlaced'):
                target, deint = src / 2 if src > 30 else src, 'send_frame'
            else:
                target, deint = src / 2 if src > 30 else src, 'none'
        else:
            cur = Fraction(processing['frame_rate'])
            target = cur / 2 if cur > 30 else cur
            deint = 'none' if info.get('scan_known') and not info.get('interlaced') else 'send_frame'
        processing = {**processing, 'frame_rate': str(target), 'deinterlace': deint}
    elif compatibility == 'sd_smooth' and processing:
        bitrate_kbps = min(bitrate_kbps, 1000)
        max_height = min(max_height, 480) if max_height else 480
        if info.get('source_frame_rate') and info.get('scan_known'):
            processing = resolve_processing(info, 'auto')
        if Fraction(processing['frame_rate']) > 60:
            processing = resolve_processing(info, '60')
    policy = principal['limits']
    if ACCESS.config['enabled']:
        if mode != 'audio' and compatibility in ('ios', 'oneseg', 'hq') and 'h264' not in policy['codecs']:
            raise ChannelAccessDenied('Your account does not allow H.264 required by this playback mode.')
        if 'codec' not in body and codec not in policy['codecs']:
            codec = policy['codecs'][0]
        if mode == 'copy':
            raise ChannelAccessDenied('Original video mode is unavailable with account limits. Choose Intel GPU or CPU.')
        if mode != 'audio' and codec not in policy['codecs']:
            raise ChannelAccessDenied('This codec is not allowed for your account.')
        bitrate_kbps = min(bitrate_kbps, policy['max_bitrate_kbps'])
        max_height = min(max_height or policy['max_height'], policy['max_height'])
        if processing and Fraction(processing['frame_rate']) > policy['max_fps']:
            source = Fraction(info['source_frame_rate']) if info.get('source_frame_rate') else None
            capped = source if source and source <= policy['max_fps'] and info.get('interlaced') else Fraction(policy['max_fps'])
            processing = resolve_processing(info, str(capped))
    frame_rate = processing['frame_rate'] if processing else '50' 
    canvas, subtitle_canvas, subtitle_codec, closed_caption = None, None, 'dvb_subtitle', None
    if subtitle is not None:
        tracks = info
        if not any(item['index'] == subtitle for item in tracks['subtitles']):
            raise ValueError('This subtitle track is unavailable. Detect tracks again.')
        if not (0 < tracks['width'] <= 8192 and 0 < tracks['height'] <= 8192):
            raise ValueError('Unable to determine the subtitle canvas size. Detect tracks again.')
        canvas = (tracks['width'], tracks['height'])
        selected_track = next(item for item in tracks['subtitles'] if item['index'] == subtitle)
        subtitle_codec = selected_track.get('codec', 'dvb_subtitle')
        if subtitle_codec in atsc.CODECS:
            if not atsc.available():
                raise PlaybackUnavailable('ATSC captions require the bundled CCExtractor engine. Rebuild the updated server image.')
            closed_caption = atsc.selection(selected_track)
        if subtitle_codec == 'arib_caption' and not arib_decoder_available(FFMPEG):
            raise PlaybackUnavailable('ARIB subtitles require FFmpeg with libaribcaption. Rebuild the v0.6 Docker image or install an ARIB-capable FFmpeg build.')
        if subtitle_codec == 'arib_caption' or closed_caption:
            subtitle_canvas = canvas
        else:
            raw_canvas = selected_track.get('canvas')
            subtitle_canvas = None if raw_canvas is None else tuple(raw_canvas)
        if subtitle_canvas is not None and (len(subtitle_canvas) != 2 or
                not all(isinstance(n, int) and 0 < n <= 8192 for n in subtitle_canvas)):
            raise ValueError('Invalid subtitle canvas. Detect tracks again.')
    if mode == 'vaapi' and not Path(VAAPI_DEVICE).exists():
        raise PlaybackUnavailable('This TaoHub server has no Intel GPU device. Run it on the Linux GPU host, or select CPU mode.')
    translation = None
    choice = body.get('subtitle_translation', 'default')
    if choice not in ('default', 'off', 'bilingual'):
        raise ValueError('Invalid subtitle translation mode.')
    revision, translation_settings = TRANSLATION.runtime_private()
    if (subtitle is not None and (subtitle_codec == 'arib_caption' or closed_caption) and mode not in ('copy', 'audio')
            and TRANSLATION.snapshot()['active'] and choice != 'off'
            and (choice == 'bilingual' or translation_settings['default_mode'] == 'bilingual')):
        translation = (revision, {**translation_settings, 'source_language':'en' if closed_caption else 'ja'})
    if mode=='vaapi' and deinterlacer=='vaapi_bob' and subtitle is not None and subtitle_codec=='dvb_subtitle':
        intel_dvb_overlay_available()  # Warm the bounded probe before taking the playback lock.
    return dict(mode=mode,audio=audio,frame_rate=frame_rate,subtitle=subtitle,canvas=canvas,
        codec=codec,bitrate_kbps=bitrate_kbps,processing=processing,subtitle_canvas=subtitle_canvas,
        subtitle_codec=subtitle_codec,compatibility=compatibility,max_height=max_height,
        deinterlacer=deinterlacer,translation=translation,
        cpu_preset=defaults['cpu_preset'],vaapi_quality=defaults['vaapi_quality'],closed_caption=closed_caption)


def software_deinterlace(algorithm, method):
    if method == 'none':
        return 'null'
    if algorithm == 'bob':
        # Extract both fields with their original PTS, then linearly scale each
        # half-height field. -r below enforces a requested/account rate ceiling.
        return 'separatefields,scale=iw:ih*2:flags=bilinear'
    if algorithm not in ('bwdif', 'yadif'):
        raise ValueError('This deinterlacer requires Intel GPU processing.')
    return f'{algorithm}=mode={method}:parity=auto:deint=interlaced'


def cpu_encoding_preset(codec, preset='auto'):
    if preset in (None, 'auto'):
        return 'ultrafast' if codec == 'h265' else CPU_PRESET
    if preset not in ENCODER_PRESETS:
        raise ValueError('Invalid CPU encoding preset.')
    return preset


def command(folder, mode, audio=0, frame_rate=50, subtitle=None, canvas=None,
            codec='h264', bitrate_kbps=8000, processing=None, subtitle_canvas=None,
            subtitle_codec='dvb_subtitle', compatibility='standard', max_height=0, deinterlacer='bwdif', translation=None,
            cpu_preset='auto', vaapi_quality=-1, closed_caption=None):
    if type(vaapi_quality) is not int or vaapi_quality not in (-1, 1, 2, 3, 4, 5, 6, 7):
        raise ValueError('Invalid Intel encoding quality.')
    args = [FFMPEG, '-hide_banner', '-loglevel', 'error', '-nostdin', '-y']
    if closed_caption:
        atsc.selection(closed_caption)
        if mode in ('copy', 'audio'):
            raise ValueError('ATSC captions require Intel or CPU video processing.')
        # Keep the main video decode/Bob/encode path. A second output carries
        # only the original compressed video to the bounded caption worker.
        subtitle = None
    hardware_bob = mode == 'vaapi' and deinterlacer == 'vaapi_bob'
    if hardware_bob:
        args += ['-init_hw_device', 'vaapi=va:' + VAAPI_DEVICE, '-filter_hw_device', 'va',
                 '-hwaccel', 'vaapi', '-hwaccel_device', 'va', '-hwaccel_output_format', 'vaapi']
    elif mode == 'vaapi':
        args += ['-vaapi_device', VAAPI_DEVICE]
    args += ['-fflags', '+genpts+discardcorrupt', '-analyzeduration', '3000000', '-probesize', '5000000']
    if subtitle is not None and canvas:
        if subtitle_codec == 'arib_caption':
            args += [f'-c:s:{subtitle}', 'libaribcaption', f'-sub_type:s:{subtitle}', 'ass' if translation else 'bitmap',
                     f'-font:s:{subtitle}', ARIB_FONT]
            args += [f'-canvas_size:s:{subtitle}', f'{canvas[0]}x{canvas[1]}']
        elif subtitle_codec != 'dvb_subtitle':
            raise ValueError('Unsupported subtitle format.')
        elif subtitle_canvas:
            args += [f'-canvas_size:s:{subtitle}', f'{subtitle_canvas[0]}x{subtitle_canvas[1]}']
    if subtitle is not None and subtitle_codec == 'dvb_subtitle' and mode not in ('copy', 'audio') and not translation:
        args += ['-thread_queue_size', '512']
    args += ['-i', 'pipe:0']
    translated_track = subtitle if translation else None
    if translation and not closed_caption:
        args[args.index('-i'):args.index('-i')] = [f'-ass_single_rect:s:{subtitle}', '1']
        subtitle = None
    # Keep actual AAC samples continuous across source clock gaps. Native HLS
    # players cannot rely on hls.js repairing missing/overlapping audio frames.
    if mode == 'audio':
        return args + ['-map', f'0:a:{audio}', '-vn', '-sn', '-dn',
            '-af', 'aresample=48000:async=1000:first_pts=0',
             '-c:a', 'aac', '-profile:a', 'aac_low', '-b:a', str(bitrate_kbps if type(bitrate_kbps) is int and 32 <= bitrate_kbps <= 256 else 160)+'k', '-ac', '2', '-ar', '48000',
            '-f', 'hls', '-hls_time', '2', '-hls_list_size', '6',
            '-hls_delete_threshold', '3', '-hls_flags', 'delete_segments+temp_file',
            '-master_pl_name', 'master.m3u8',
            '-hls_segment_filename', str(folder / 'seg%08d.ts'), str(folder / 'index.m3u8')]
    rate = Fraction(str(frame_rate))
    gop = math.ceil(rate * 2)
    method = processing['deinterlace'] if processing else ('send_field' if rate > 30 else 'send_frame')
    deinterlace = ('null' if method == 'none' else 'deinterlace_vaapi=mode=bob:rate=' + ('field' if method == 'send_field' else 'frame') + ':auto=1') if hardware_bob else software_deinterlace(deinterlacer, method)
    pixel_format = 'format=nv12,hwupload' if mode == 'vaapi' else 'format=yuv420p'
    # Stretch the complete picture, including burned-in captions, to 16:9.
    # Encode this geometry so native fullscreen and external HLS players agree.
    sd_hq = compatibility in ('sd_low', 'sd_smooth')
    ceiling = min(max_height or 8192, 180 if compatibility == 'oneseg' else 480 if sd_hq else 720 if compatibility == 'ios' else 8192)
    height = f'min(ih,{ceiling})' if ceiling < 8192 else 'ih'
    scale_flags = ':flags=lanczos' if compatibility in ('hq', 'sd_low', 'sd_smooth') else ''
    scale = (f"scale=w='round(oh*16/9/2)*2':h='trunc({height}/2)*2'{scale_flags},"
             'setsar=1,setdar=16/9,')
    if hardware_bob:
        vaapi_scale_mode = ':mode=hq' if sd_hq else ''
        gpu_scale = (f"scale_vaapi=w='round(oh*16/9/2)*2':h='trunc({height}/2)*2'{vaapi_scale_mode}:format=nv12,"
                     'setsar=1,setdar=16/9')
        if subtitle is None:
            args += ['-map', '0:v:0', '-vf', deinterlace + ',' + gpu_scale]
        else:
            # DVB bitmap composition stays on GPU only after an alpha/clear probe.
            # Unsupported drivers and other bitmap codecs retain the CPU fallback.
            out_h = min(canvas[1], ceiling) // 2 * 2
            out_w = math.floor(out_h * 16 / 9 / 2 + .5) * 2
            if subtitle_codec=='dvb_subtitle' and intel_dvb_overlay_available():
                graph=dvb_overlay_graph(f'[0:v:0]{deinterlace},{gpu_scale}',
                                        f'[0:s:{subtitle}]scale={out_w}:{out_h}:flags=bilinear,setsar=1,format=bgra,hwupload',out_w,out_h)
                args += ['-filter_complex',graph,'-map','[picture]']
            else:
                args += ['-filter_complex', f'[0:v:0]{deinterlace},{gpu_scale},hwdownload,format=nv12[base];'
                         f'[0:s:{subtitle}]scale={out_w}:{out_h}:flags=bilinear,setsar=1[sub];'
                         '[base][sub]overlay=x=0:y=0:eof_action=pass:repeatlast=0:shortest=0,'
                         'format=nv12,setsar=1,setdar=16/9,hwupload[picture]', '-map', '[picture]']
    elif subtitle is not None:
        args += ['-filter_complex', f'[0:v:0]{deinterlace}[base];'
                 f'[0:s:{subtitle}]scale={canvas[0]}:{canvas[1]}:flags=bilinear,setsar=1[sub];'
                 f'[base][sub]overlay=x=0:y=0:eof_action=pass:repeatlast=0:shortest=0,'
                 f'{scale}{pixel_format}[picture]', '-map', '[picture]']
    else:
        args += ['-map', '0:v:0']
        if mode != 'copy':
            args += ['-vf', deinterlace + ',' + scale + pixel_format]
    args += ['-map', f'0:a:{audio}?', '-sn', '-dn']
    # Software algorithms decode/filter on CPU; VAAPI bob decodes/filters on GPU.
    if mode == 'vaapi':
        args += ['-c:v', 'hevc_vaapi' if codec == 'h265' else 'h264_vaapi',
                 '-profile:v', 'main' if codec == 'h265' else 'high', '-bf', '2' if sd_hq else '0']
        if vaapi_quality != -1:
            args += ['-quality', str(vaapi_quality)]
        elif sd_hq and codec == 'h264':
            args += ['-quality', '1']
    elif mode == 'cpu':
        preset = ('veryfast' if codec == 'h265' else 'fast') if sd_hq and cpu_preset in (None, 'auto') else cpu_encoding_preset(codec, cpu_preset)
        args += ['-c:v', 'libx265' if codec == 'h265' else 'libx264', '-preset', preset]
        if codec == 'h265':
            x265_aq = ':aq-mode=2' if sd_hq else ''
            args += ['-x265-params', f'log-level=error:open-gop=0:scenecut=0:keyint={gop}:min-keyint={gop}:pools=4:frame-threads=2{x265_aq}']
        else:
            args += ['-keyint_min', str(gop), '-sc_threshold', '0']
            if sd_hq:
                args += ['-aq-mode', '2']
    elif mode == 'copy':
        args += ['-c:v', 'copy']
    else:
        raise ValueError('Invalid encoding mode.')
    if closed_caption:
        # CC is exposed as our selectable WebVTT rendition. Do not also pack
        # decoded A/53 into the new video: large broadcast payloads can exceed
        # VAAPI's SEI buffer, and native players would offer duplicate captions.
        args += ['-sei:v', '-a53_cc'] if mode == 'vaapi' else ['-a53cc', '0']
    if compatibility == 'ios' and mode != 'copy':
        args += ['-profile:v', 'main', '-level:v', '3.2' if rate > 30 else '3.1', '-bf', '0']
    elif compatibility == 'oneseg' and mode != 'copy':
        args += ['-profile:v', 'main', '-level:v', '3.1', '-bf', '0']
    if mode != 'copy':
        bufsize = bitrate_kbps * 3 if sd_hq else bitrate_kbps * 2
        args += ['-b:v', f'{bitrate_kbps}k', '-maxrate', str(bitrate_kbps if ACCESS.config['enabled'] else math.ceil(bitrate_kbps * 1.25)) + 'k',
                 '-bufsize', f'{bufsize}k', '-r', str(rate), '-g', str(gop), '-flags', '+cgop']
    if translation and mode != 'copy':
        args += ['-bf', '0']
    fragmented = mode != 'copy'
    if fragmented:
        args += ['-tag:v', 'hvc1' if codec == 'h265' else 'avc1']
    audio_b = '64k' if compatibility == 'oneseg' else '96k' if sd_hq else '256k' if compatibility == 'hq' else '160k'
    args += ['-af', 'aresample=48000:async=1000:first_pts=0',
             '-c:a', 'aac', '-profile:a', 'aac_low', '-b:a', audio_b, '-ac', '2', '-ar', '48000',
             '-max_muxing_queue_size', '2048', '-f', 'hls', '-hls_time', '2',
             '-hls_list_size', '6', '-hls_delete_threshold', '3',
             '-hls_flags', 'delete_segments+temp_file' + ('+independent_segments' if mode != 'copy' else '')]
    if fragmented:
        args += ['-hls_segment_type', 'fmp4', '-hls_fmp4_init_filename', 'init.mp4']
    if mode != 'copy':
        args += ['-master_pl_name', 'master.m3u8']
    args += ['-hls_segment_filename', str(folder / ('seg%08d.m4s' if fragmented else 'seg%08d.ts')), str(folder / 'index.m3u8')]
    if translation and not closed_caption:
        args += ['-map', f'0:s:{translated_track}', '-c:s', 'ass', '-flush_packets', '1',
                 '-f', 'ass', str(folder / 'captions.ass')]
    if closed_caption:
        args += ['-map', '0:v:0', '-c:v', 'copy', '-an', '-sn', '-dn', '-flush_packets', '1',
                 '-f', 'mpegts', '-muxdelay', '0', 'pipe:1']
    return args


def hevc_codec_string(path):
    """Derive RFC 6381 metadata from hvcC; FFmpeg 7.1 hardcodes HLS constraints."""
    try:
        with Path(path).open('rb') as file:
            data = file.read(1024 * 1024 + 1)
    except OSError:
        return None
    if len(data) > 1024 * 1024:
        return None
    def find(start, end, depth=0):
        if depth > 8:
            return None
        while start + 8 <= end:
            size = int.from_bytes(data[start:start + 4], 'big')
            kind, header = data[start + 4:start + 8], 8
            if size == 1:
                if start + 16 > end:
                    return None
                size, header = int.from_bytes(data[start + 8:start + 16], 'big'), 16
            elif size == 0:
                size = end - start
            if size < header or start + size > end:
                return None
            payload, limit = start + header, start + size
            if kind == b'hvcC' and limit - payload >= 23 and data[payload] == 1:
                return data[payload:payload + 23]
            skip = {b'moov': 0, b'trak': 0, b'mdia': 0, b'minf': 0,
                    b'stbl': 0, b'stsd': 8, b'hvc1': 78, b'hev1': 78}.get(kind)
            if skip is not None:
                found = find(payload + skip, limit, depth + 1)
                if found:
                    return found
            start = limit
        return None
    config = find(0, len(data))
    if not config:
        return None
    profile_space = ('', 'A', 'B', 'C')[config[1] >> 6]
    profile, tier = config[1] & 31, 'H' if config[1] & 32 else 'L'
    compatible = int(f'{int.from_bytes(config[2:6], "big"):032b}'[::-1], 2)
    constraints = config[6:12].rstrip(b'\0')
    suffix = ''.join('.' + format(value, 'X') for value in constraints)
    return f'hvc1.{profile_space}{profile}.{compatible:X}.{tier}{config[12]}{suffix}'


def playback_media(item, file):
    if hls_captions.rendition(file.name):
        return hls_captions.media(item, file.name, CC_SETTINGS.snapshot()['settings'], TRANSLATION.private()[1])
    data = file.read_bytes()
    if file.name == 'master.m3u8' and item.output.get('codec') == 'h265':
        codec = hevc_codec_string(item.folder / 'init.mp4')
        if codec:
            data = re.sub(rb'\bhvc1\.[A-Za-z0-9.]+', codec.encode('ascii'), data)
    if file.name == 'master.m3u8' and getattr(item, 'captions', None):
        data = hls_captions.master(data, getattr(item.captions, 'source_language', 'ja'),
                                   item.output.get('translation', True), getattr(item.captions,'settings',{}).get('target_language','zh-Hant'))
    return data


def data_broadcast_node(item, uuid):
    if not isinstance(uuid, str) or not re.fullmatch(r'[a-f0-9]{32}', uuid):
        raise DataSourceError('Tvheadend returned an invalid service reference.')
    entries = tvh_json('/api/idnode/load', {'uuid': uuid}, connection=item.connection).get('entries', [])
    if len(entries) != 1:
        raise DataSourceError('Tvheadend did not return the selected channel service.')
    return {p['id']: p.get('value') for p in entries[0].get('params', [])}


def data_broadcast_identity(item):
    # Identity lookup never opens a mux. Duplicate tuner mappings are safe only
    # when every mapped service has the same complete DVB triplet.
    services = data_broadcast_node(item, item.channel).get('services', [])
    if (not isinstance(services, list) or not 1 <= len(services) <= 8
            or any(not isinstance(s, str) or not re.fullmatch(r'[a-f0-9]{32}', s) for s in services)):
        raise DataSourceError('MHEG-5 needs a valid, bounded service mapping for this channel.')
    result = None
    for service_id in services:
        service = data_broadcast_node(item, service_id)
        multiplex = data_broadcast_node(item, service.get('multiplex_uuid'))
        sid, onid, tsid = service.get('sid'), multiplex.get('onid'), multiplex.get('tsid')
        if (type(sid) is not int or not 1 <= sid <= 65535
                or type(onid) is not int or not 0 <= onid <= 65535
                or type(tsid) is not int or not 0 <= tsid <= 65535):
            raise DataSourceError('Tvheadend did not provide a complete MHEG-5 service identity.')
        identity = dict(serviceId=sid, networkId=onid, transportId=tsid)
        if result is not None and identity != result:
            raise DataSourceError('MHEG-5 channel mappings identify different programmes. Use matching service mappings.')
        result = identity
    return result


def data_broadcast_source(item):
    # Resolve through the same authenticated Tvheadend connection and the fixed
    # playback channel. Neither a mux UUID nor a URL is accepted from the client.
    def node(uuid):
        return data_broadcast_node(item, uuid)
    services = node(item.channel).get('services', [])
    if not isinstance(services, list) or len(services) != 1:
        raise DataSourceError('Raw BML recovery needs one mapped service for this channel. Select a channel with one service in Tvheadend.')
    service = node(services[0])
    mux, sid = service.get('multiplex_uuid'), service.get('sid')
    if not isinstance(mux, str) or not re.fullmatch(r'[a-f0-9]{32}', mux) or type(sid) is not int or not 1 <= sid <= 65535:
        raise DataSourceError('Tvheadend did not provide the original mux and service ID.')
    def factory():
        return upstream('/stream/mux/' + mux, {'pids': 'all', 'weight': 5},
                        timeout=12, connection=item.connection)
    def mheg_identity():
        multiplex = node(mux)
        identity = {'serviceId': sid}
        for field, target in [('onid', 'networkId'), ('tsid', 'transportId')]:
            value = multiplex.get(field)
            if type(value) is int and 0 <= value <= 65535:
                identity[target] = value
        return identity
    factory.mheg_identity = mheg_identity
    return factory, sid


def _cached_anthem_guard(channel_id, mode):
    if anthem_guard is None or getattr(anthem_guard, 'np', None) is None:
        return None
    with LOCK:
        ch_info = next((c for c in CACHE.get('channels', ()) if c.get('id') == channel_id), None)
        tag_items = list(TAG_CACHE.get('items', ()))
    if ch_info is None:
        return None
    return anthem_guard.create_for_channel(
        channel_id, ch_info, tag_items, ffmpeg_bin=FFMPEG, mode=mode,
    )


class Playback:
    def __init__(self, channel, mode, audio, frame_rate=50, subtitle=None, canvas=None,
                 codec='h264', bitrate_kbps=8000, processing=None, subtitle_canvas=None,
                 subtitle_codec='dvb_subtitle', compatibility='standard', max_height=0, deinterlacer='bwdif', translation=None,
                 cpu_preset='auto', vaapi_quality=-1, closed_caption=None):
        self.id = uuid.uuid4().hex
        self.media_token = secrets.token_hex(24)
        self.owner = None
        self.source_profile = _PROFILE_ID
        self.protected = ACCESS.config['enabled']
        self.raw_ts_allowed = False
        self.passthrough = False
        self.raw_lock = threading.Lock()
        self.raw_streams = set()
        self.raw_reader = 0
        self.folder = WORK / self.id
        self.folder.mkdir()
        self.last_seen = time.monotonic()
        self.created = self.last_seen
        self.closed = False
        self.error = None
        self.response = None
        self.connection = connection_snapshot()
        self.output = {'codec': codec, 'bitrate_kbps': bitrate_kbps, 'frame_rate': str(frame_rate),
                       'mode': mode, 'processing': processing, 'audio_only': mode == 'audio',
                       'compatibility': compatibility, 'max_height': max_height,
                       'subtitle_codec': subtitle_codec if subtitle is not None else None,
                       'deinterlacer': deinterlacer, 'subtitle': subtitle,
                       'cpu_preset': cpu_encoding_preset(codec,cpu_preset) if mode == 'cpu' else None,
                       'vaapi_quality': vaapi_quality if mode == 'vaapi' else None}
        if mode == 'audio':
            self.output.update(codec='aac', bitrate_kbps=bitrate_kbps if type(bitrate_kbps) is int and 32 <= bitrate_kbps <= 256 else 160, frame_rate=None, max_height=0, deinterlacer=None)
        else:
            self.output['audio_bitrate_kbps'] = 64 if compatibility == 'oneseg' else 96 if compatibility in ('sd_low', 'sd_smooth') else 256 if compatibility == 'hq' else 160
        if subtitle is not None and subtitle_codec=='dvb_subtitle':
            self.output['subtitle_compositor']='vaapi' if mode=='vaapi' and deinterlacer=='vaapi_bob' and intel_dvb_overlay_available() else 'cpu'
        self.datacast = None
        self.captions = None
        self.output['translation'] = bool(translation)
        self.output['text_captions'] = bool(translation or closed_caption)
        self.output['caption_language'] = 'en' if closed_caption else 'ja'
        self.log = open(self.folder / 'encoder.log', 'wb')
        self.interleaver = None
        try:
            encoder_args = self.encoder_command(self.folder, mode, audio, frame_rate, subtitle, canvas, codec, bitrate_kbps, processing, subtitle_canvas, subtitle_codec, compatibility, max_height, deinterlacer, translation,cpu_preset,vaapi_quality,closed_caption)
            # Recording's seekable bridge keeps its existing direct-input path.
            # Live data broadcast continues to receive the original TS below.
            interleave = (subtitle is not None and subtitle_codec == 'dvb_subtitle'
                          and mode not in ('copy', 'audio') and not translation and not closed_caption
                          and encoder_args[encoder_args.index('-i') + 1] == 'pipe:0'
                          and os.getenv('TAOHUB_DVB_INTERLEAVE', '1') != '0')
            if interleave:
                inter_args = self.interleave_command()
                inter_pipe = inter_args[inter_args.index('-i') + 1] == 'pipe:0'
                self.interleaver = subprocess.Popen(inter_args,
                                                    stdin=subprocess.PIPE if inter_pipe else subprocess.DEVNULL,
                                                    stdout=subprocess.PIPE, stderr=self.log)
            self.proc = subprocess.Popen(encoder_args,
                stdin=self.interleaver.stdout if self.interleaver else subprocess.PIPE,
                stdout=subprocess.PIPE if closed_caption else subprocess.DEVNULL, stderr=self.log)
            self.feed_input = (self.interleaver.stdin if inter_pipe else None) if self.interleaver else self.proc.stdin
            if self.interleaver:
                self.interleaver.stdout.close()  # Only the encoder owns the read end.
            if subtitle is not None and subtitle_codec == 'dvb_subtitle':
                self.output['subtitle_clock'] = 'interleaved' if interleave else 'source'
        except Exception:
            terminate_encoder(getattr(self, 'proc', None))
            terminate_encoder(self.interleaver)
            if self.interleaver:
                if self.interleaver.stdin:
                    self.interleaver.stdin.close()
                self.interleaver.stdout.close()
            self.log.close()
            shutil.rmtree(self.folder)
            raise
        if closed_caption:
            revision, settings = translation or (0, {'layout':'ja-zh','target_language':'zh-Hant'})
            try:
                self.captions = atsc.ClosedCaptionSession(self.proc.stdout, self.folder, closed_caption,
                    TRANSLATOR if translation else None, revision, settings)
            except Exception:
                self.stop()
                raise
        elif translation:
            revision, settings = translation
            self.captions = CaptionSession(self.folder / 'captions.ass', TRANSLATOR, revision, settings, source_language=settings.get('source_language','ja'))
        self.channel, self.mode = channel, mode
        self.anthem_guard = None
        threading.Thread(target=self.feed, daemon=True).start()

    def interleave_command(self):
        return dvb_interleave_command()

    def encoder_command(self, *args):
        return command(*args)

    def feed(self):
        if self.feed_input is None:
            return
        guard = None
        if not getattr(self, 'recording', None):
            try:
                guard = _cached_anthem_guard(self.channel, 'audio' if getattr(self, 'mode', 'hls') == 'audio' else 'hls')
                self.anthem_guard = guard
            except Exception as exc:
                print(f'AnthemGuard init skipped: {exc}', flush=True)
        try:
            with upstream('/stream/channel/' + self.channel, {'profile': 'pass'}, connection=self.connection) as stream:
                self.response = stream
                while not self.closed and not getattr(self, 'passthrough', False):
                    block = stream.read(32768)
                    if not block:
                        if not self.closed and not getattr(self, 'passthrough', False):
                            self.error = 'Tvheadend ended the stream. Select the channel to reconnect.'
                        break
                    out_block = guard.process(block) if guard else block
                    if out_block:
                        self.feed_input.write(out_block)
                    decoder = self.datacast
                    if decoder:
                        decoder.push(block)
                if guard and not self.closed and not getattr(self, 'passthrough', False):
                    tail = guard.flush()
                    if tail:
                        self.feed_input.write(tail)
        except HTTPError as exc:
            if not getattr(self, 'passthrough', False):
                self.error = f'Tvheadend returned HTTP {exc.code}. Check Connection settings and account access.'
        except (URLError, TimeoutError, OSError):
            if not self.closed and not getattr(self, 'passthrough', False) and self.proc.poll() is None:
                self.error = 'The Tvheadend stream was interrupted. Check the connection.'
        finally:
            if guard:
                try:
                    guard.close()
                except Exception:
                    pass
                self.anthem_guard = None
            try:
                if self.feed_input:
                    self.feed_input.close()
            except (OSError, ValueError):
                pass

    def external_urls(self):
        if not re.fullmatch(r'[a-f0-9]{48}', getattr(self, 'media_token', '')):
            return None
        urls = {'url': '/hls/' + self.id + '/' + self.media_token + ('/master.m3u8' if (self.folder / 'master.m3u8').exists() else '/index.m3u8')}
        if getattr(self, 'raw_ts_allowed', False):
            urls['raw_url'] = '/ts/' + self.id + '/' + self.media_token + '/stream.ts'
        return urls

    def enter_passthrough(self):
        lock = getattr(self, 'raw_lock', None)
        if lock is None:
            self.raw_lock = lock = threading.Lock()
        with lock:
            if getattr(self, 'closed', False) or getattr(self, 'passthrough', False):
                return
            self.passthrough = True
            datacast = getattr(self, 'datacast', None)
            captions = getattr(self, 'captions', None)
            guard = getattr(self, 'anthem_guard', None)
            self.datacast = None
            self.captions = None
            self.anthem_guard = None
        if guard:
            try:
                guard.close()
            except Exception:
                pass
        if datacast:
            datacast.close()
        if captions:
            captions.close()
        terminate_encoder(getattr(self, 'interleaver', None))
        terminate_encoder(getattr(self, 'proc', None))

    def status(self):
        self.last_seen = time.monotonic()
        url_path = '/hls/' + self.id + ('/' + self.media_token if getattr(self, 'protected', False) else '') + ('/master.m3u8' if (self.folder / 'master.m3u8').exists() else '/index.m3u8')
        if getattr(self, 'passthrough', False):
            return {'id': self.id, 'ready': True, 'passthrough': True, 'error': self.error,
                    'url': url_path, 'external': self.external_urls(),
                    'output': self.output, 'recording': getattr(self, 'recording', None),
                    'offset': getattr(self, 'recording_offset', 0), 'finished': False}
        playlist = self.folder / 'index.m3u8'
        # Native HLS needs a live window before starting; a single first segment
        # is not yet a useful playback buffer.
        content = playlist.read_text() if playlist.exists() else ''
        ready = (content.count('#EXTINF:') >= 3 or ('#EXT-X-ENDLIST' in content and content.count('#EXTINF:') >= 1)) and all(
            (self.folder / line.strip()).is_file()
            for line in content.splitlines() if line.strip() and not line.startswith('#'))
        if '#EXT-X-MAP:' in content and not (self.folder / 'init.mp4').is_file():
            ready = False
        interleaver = getattr(self, 'interleaver', None)
        if interleaver is not None and interleaver.poll() not in (None, 0) and not self.error:
            self.error = 'Subtitle stream preparation stopped. Reconnect to try again.'
        if self.proc.poll() is not None and not self.error and not (getattr(self, 'recording', None) and self.proc.returncode == 0):
            diagnostic = (self.folder / 'encoder.log').read_text(errors='replace')[-2000:]
            print('FFmpeg stopped: ' + diagnostic, flush=True)
            self.error = ('Encoding stopped. Check the server logs. '
                          'For Intel bob, the source codec must support VAAPI decoding. Try BWDIF with Intel encoding or CPU processing if GPU decoding / filters fail.')
        if not ready and time.monotonic() - self.created > 40 and not self.error:
            self.error = 'Stream preparation timed out. Stop playback and check the Tvheadend source.'
        guard = getattr(self, 'anthem_guard', None)
        return {'id': self.id, 'ready': ready, 'error': self.error,
                'url': url_path, 'external': self.external_urls(),
                'output': self.output, 'recording': getattr(self, 'recording', None), 'offset': getattr(self, 'recording_offset', 0),
                'finished': bool(getattr(self, 'recording', None) and self.proc.poll() == 0),
                'anthem_mute': guard.status() if guard else None}

    def stop(self):
        self.closed = True
        raw_lock = getattr(self, 'raw_lock', None)
        streams = ()
        if raw_lock:
            with raw_lock:
                streams = list(getattr(self, 'raw_streams', ()))
                if hasattr(self, 'raw_streams'):
                    self.raw_streams.clear()
        for raw in streams:
            try:
                raw.close()
            except OSError:
                pass
        sleep_timer = getattr(self, 'sleep_timer', None)
        if sleep_timer:
            sleep_timer.cancel()
        if self.datacast:
            self.datacast.close()
        if self.captions:
            self.captions.close()
        guard = getattr(self, 'anthem_guard', None)
        if guard:
            try:
                guard.close()
            except Exception:
                pass
            self.anthem_guard = None
        if self.error:
            diagnostic = (self.folder / 'encoder.log').read_text(errors='replace')[-2500:]
            print('Playback ended: ' + self.error + '\n' + diagnostic, flush=True)
        terminate_encoder(getattr(self, 'interleaver', None))
        terminate_encoder(self.proc)
        self.log.close()
        # The upstream socket has a timeout; closing in the feed thread avoids
        # blocking this request while another thread is reading the socket.
        shutil.rmtree(self.folder, ignore_errors=True)


def dispose(session_id):
    with LOCK:
        item = SESSIONS.pop(session_id, None)
    if item:
        item.stop()


def set_sleep_timer(item, seconds):
    if type(seconds) is not int or not 0 <= seconds <= 86400:
        raise ValueError('Sleep timer must be 0–86400 whole seconds.')
    with LOCK:
        if SESSIONS.get(item.id) is not item:
            return False
        previous = getattr(item, 'sleep_timer', None)
        if previous:
            previous.cancel()
        item.sleep_timer = None
        if seconds:
            def expire():
                with LOCK:
                    if SESSIONS.get(item.id) is not item or item.sleep_timer is not timer:
                        return
                    SESSIONS.pop(item.id)
                    item.sleep_timer = None
                item.stop()
            timer = threading.Timer(seconds, expire)
            timer.daemon = True
            item.sleep_timer = timer
            timer.start()
    return True


def cleanup():
    with LOCK:
        ids = list(SESSIONS)
    for item in ids:
        dispose(item)
    shutil.rmtree(WORK, ignore_errors=True)


def reaper():
    while True:
        time.sleep(10)
        reap_once()


def reap_once():
    with LOCK:
        expired = [key for key, item in SESSIONS.items()
                   if time.monotonic() - item.last_seen > IDLE_SECONDS]
    for key in expired:
        dispose(key)


class Handler(BaseHTTPRequestHandler):
    def native_valid(self, item):
        if not isinstance(item, native_decode.RawSession) or not self.identity(): return False
        return bool(native_decode.eligible(self.principal, NATIVE_TEST_ENABLED and ACCESS.config['enabled'], NATIVE_TEST_ADMIN_DIAGNOSTIC)
                    and item.owner == self.principal['owner'] and item.revision == self.principal['revision']
                    and self.playback_allowed(item) and SESSIONS.get(item.id) is item)

    def native_stream(self, session_id, query):
        with LOCK: item=SESSIONS.get(session_id)
        if self.command != 'GET': return self.send(405, {'error':'Use GET for a native stream.'})
        if query or not self.native_valid(item): return self.send(404, {'error':'This native test has ended.'})
        if self.headers.get('Range'): return self.send(416, {'error':'Native test is sequential, not a downloadable file.'})
        if not item.claim(): return self.send(409, {'error':'The native test already has a reader or is not ready.'})
        self.send_response(200);self.extra_headers();self.send_header('Content-Type','video/mp2t')
        self.send_header('Cache-Control','no-store');self.send_header('Connection','close');self.send_header('X-Content-Type-Options','nosniff');self.end_headers()
        self.connection.settimeout(3);self.close_connection=True
        cursor=0
        try:
            while self.native_valid(item):
                block, ended=item.read(cursor)
                if block:
                    if not self.native_valid(item): break
                    self.wfile.write(block);cursor+=len(block);item.last_seen=time.monotonic()
                if ended: break
        except (OSError, ValueError): pass
        finally: dispose(session_id)

    def tailscale_client(self):
        origin = getattr(self.server, 'tailscale_origin', '')
        if not origin:
            return None
        # Only the dedicated loopback listener trusts Serve headers. The normal
        # HTTP listener keeps the administrator's existing proxy policy.
        if (not inside(self.client_address[0], ['127.0.0.1/32']) or
                self.headers.get('Host') != urlsplit(origin).netloc or
                self.headers.get('X-Forwarded-Host') != urlsplit(origin).netloc or
                self.headers.get('X-Forwarded-Proto') != 'https' or
                self.headers.get('Tailscale-Funnel-Request')):
            raise ValueError('Invalid Tailscale HTTPS proxy request.')
        ip = self.headers.get('X-Forwarded-For', '')
        if ',' in ip or not inside(ip, ['100.64.0.0/10', 'fd7a:115c:a1e0::/48']):
            raise ValueError('Invalid Tailscale HTTPS client address.')
        return ip

    def parse_request(self):
        if not super().parse_request():
            return False
        try:
            self.tailscale_client()
        except ValueError:
            self.send_error(403, 'Invalid Tailscale HTTPS proxy request')
            return False
        return True

    def cookie_secure(self):
        return bool(self.tailscale_client()) or isinstance(self.connection, ssl.SSLSocket) or (inside(self.client_address[0], ACCESS.config['proxy_cidrs'])
                  and self.headers.get('X-Forwarded-Proto', '').lower() == 'https')

    def cookie_name(self):
        return COOKIE_NAME + ('_https' if self.cookie_secure() else '_http')

    def identity(self, explicit=False):
        header = self.headers.get('Cookie', '')
        selected = session_cookie_value(header, self.cookie_name())
        self.legacy_cookie = session_cookie_value(header, LEGACY_COOKIE_NAME) or ''
        self.cookie = self.legacy_cookie if selected is None else selected
        with ACCESS.lock:
            config = ACCESS.config
            ip = self.tailscale_client() or client_address(self.client_address[0], self.headers.get('X-Forwarded-For'), config['proxy_cidrs'])
            self.principal = ACCESS.authenticate(self.headers.get('Authorization'), self.cookie, ip, explicit)
        return self.principal

    def require(self, admin=False):
        if not self.identity():
            self.challenge = True
            self.send(401, {'error': 'Sign in to TaoHub.'})
            return False
        expected = self.headers.get('X-Harbour-Account')
        if expected is not None and expected != (self.principal['username'] or '-guest'):
            self.send(409, {'error': 'Your signed-in account changed. Reload this page.', 'account_changed': True})
            return False
        if admin and self.principal['role'] != 'admin':
            self.send(403, {'error': 'Administrator access is required.'})
            return False
        return True

    def owns(self, item):
        return bool(item and (not ACCESS.config['enabled'] or self.principal['role'] == 'admin'
                              or getattr(item, 'owner', None) == self.principal['owner']))

    def channel_rule(self):
        return self.principal.get('channel_access', default_channel_access()) if ACCESS.config['enabled'] else default_channel_access()

    def permitted_channels(self):
        rule, scope = self.channel_rule(), visibility_scope()
        return filter_channels(rule, channels(), scope)

    def recording_allowed(self, record):
        rule = self.channel_rule()
        if not channel_access_restricted(rule):
            return True
        channel = next((c for c in channels() if c['id'] == record.get('channel')), None)
        return bool(channel and channel_allowed(rule, channel, visibility_scope()))

    def allowed_channel(self, value):
        if not isinstance(value, str) or not re.fullmatch(r'[a-f0-9]{32}', value):
            raise ValueError('Invalid channel ID.')
        channel = next((c for c in channels() if c['id'] == value), None)
        if channel is None:
            raise ValueError('This channel is unavailable. Refresh the channel list.')
        if not channel_allowed(self.channel_rule(), channel, visibility_scope()):
            raise ChannelAccessDenied('Your account cannot access this channel.')
        return value

    def playback_allowed(self, item):
        # Native HLS carries a media token, so check the session owner's rule
        # as well as the token when membership of a Channel Tag changes.
        if not item:
            return False
        if not ACCESS.config['enabled']:
            return True
        with ACCESS.lock:
            owner = getattr(item, 'owner', '') or ''
            if owner.startswith('account:'):
                account = ACCESS.account(owner[len('account:'):])
                if not account:
                    return False
                rule = dict(account.get('channel_access', default_channel_access()))
            elif owner.startswith('guest:'):
                rule = dict(ACCESS.config.get('guest_channel_access', default_channel_access()))
            else:
                return False
        if not channel_access_restricted(rule):
            return True
        channel = next((c for c in channels() if c['id'] == getattr(item, 'channel', None)), None)
        return bool(channel and channel_allowed(rule, channel, visibility_scope()))

    def session_cookie(self, token, remember=False):
        secure = self.cookie_secure()
        self.pending_cookie = self.cookie_name() + '=' + token + '; Path=/; HttpOnly; SameSite=Strict; Max-Age=' + str(30*86400 if remember else 43200) + ('; Secure' if secure else '')

    def extra_headers(self):
        if getattr(self, 'challenge', False):
            self.send_header('WWW-Authenticate', 'Basic realm="TaoHub", charset="UTF-8"')
        if getattr(self, 'pending_cookie', None):
            self.send_header('Set-Cookie', self.pending_cookie)
        self.send_header('Referrer-Policy', 'same-origin')
        self.send_header('X-Frame-Options', 'SAMEORIGIN')
        self.send_header('Content-Security-Policy', "frame-ancestors 'self'")

    def me(self):
        return {**{k: v for k, v in self.principal.items() if k not in ('owner', 'revision', 'channel_access')},
                'auth_enabled': ACCESS.config['enabled'], 'server_max_sessions': MAX_SESSIONS,
                'preferences': 'account' if self.principal['username'] else 'device',
                'channel_access_restricted': channel_access_restricted(self.channel_rule())}

    def log_message(self, format, *args):
        # Paths contain no upstream credentials. Avoid logging playback IDs.
        if args and re.match(r'(?:GET|HEAD) /(?:hls|ts|api/session|api/native-decode)/', str(args[0])):
            return
        super().log_message(format, *args)

    def raw_ts_allowed(self, item):
        if not item or isinstance(item, native_decode.RawSession):
            return False
        if not ACCESS.config['enabled']:
            return True
        with ACCESS.lock:
            owner = getattr(item, 'owner', '') or ''
            if owner.startswith('account:'):
                name = owner[len('account:'):]
                account = ACCESS.account(name)
                if not account:
                    return False
                principal = {**account, 'username': name}
            elif owner.startswith('guest:'):
                principal = {'username': None, 'role': 'viewer',
                             'limits': copy.deepcopy(ACCESS.config.get('guest_limits', DEFAULT_LIMITS))}
            else:
                return False
        return raw_ts_principal_allowed(principal)

    def serve_raw_ts(self, session_id, token):
        with LOCK:
            item = SESSIONS.get(session_id)
        if (not item or isinstance(item, native_decode.RawSession)
                or getattr(item, 'closed', False)
                or not secrets.compare_digest(getattr(item, 'media_token', ''), token)
                or not self.playback_allowed(item)
                or not self.raw_ts_allowed(item)):
            return self.send(404, {'error': 'This playback session has ended.'})
        item.last_seen = time.monotonic()
        conn = getattr(item, 'connection', None) or connection_snapshot()
        rec = getattr(item, 'recording', None)
        if rec:
            headers = {}
            requested = self.headers.get('Range')
            if requested:
                if len(requested) > 100 or not re.fullmatch(r'bytes=(?:\d+-\d*|-\d+)', requested):
                    return self.send(416, {'error': 'Use a single byte range.'})
                headers['Range'] = requested
            if self.command != 'HEAD':
                item.enter_passthrough()
            try:
                source = upstream('/dvrfile/' + rec['id'], connection=conn, headers=headers,
                                  method='HEAD' if self.command == 'HEAD' else 'GET', timeout=30)
            except HTTPError as error:
                if error.code != 416:
                    raise
                error.close()
                return self.send(416, {'error': 'This byte range is unavailable.'})
            raw_lock = getattr(item, 'raw_lock', None)
            if raw_lock is None:
                item.raw_lock = raw_lock = threading.Lock()
            if not hasattr(item, 'raw_streams'):
                item.raw_streams = set()
            with raw_lock:
                if getattr(item, 'closed', False):
                    source.close()
                    return self.send(404, {'error': 'This playback session has ended.'})
                item.raw_streams.add(source)
            try:
                code = getattr(source, 'status', 200)
                if code not in (200, 206):
                    return self.send(502, {'error': 'Unable to open this recording.'})
                content_type = source.headers.get('Content-Type', '').split(';', 1)[0].strip().lower()
                mime = content_type if content_type in (
                    'video/mp2t', 'video/x-matroska', 'video/mp4', 'video/mpeg', 'video/webm',
                    'audio/mpeg', 'audio/aac', 'audio/mp4', 'audio/ogg', 'audio/flac', 'audio/wav'
                ) else 'video/mp2t'
                self.send_response(code)
                self.extra_headers()
                self.send_header('Content-Type', mime)
                for name, pattern in (('Content-Length', r'\d{1,20}'), ('Content-Range', r'bytes \d+-\d+/\d+')):
                    value = source.headers.get(name, '')
                    if re.fullmatch(pattern, value):
                        self.send_header(name, value)
                self.send_header('Accept-Ranges', 'bytes')
                self.send_header('Cache-Control', 'no-store')
                self.send_header('X-Content-Type-Options', 'nosniff')
                self.send_header('Connection', 'close')
                self.end_headers()
                self.close_connection = True
                if self.command != 'HEAD':
                    checked_at = time.monotonic()
                    try:
                        while True:
                            block = source.read(65536)
                            if not block:
                                break
                            now = time.monotonic()
                            item.last_seen = now
                            if now - checked_at >= 2:
                                with LOCK:
                                    active = SESSIONS.get(session_id) is item
                                if (not active or getattr(item, 'closed', False)
                                        or not self.playback_allowed(item)
                                        or not self.raw_ts_allowed(item)):
                                    break
                                checked_at = now
                            self.wfile.write(block)
                    except (OSError, TimeoutError):
                        pass
            finally:
                with raw_lock:
                    item.raw_streams.discard(source)
                try:
                    source.close()
                except OSError:
                    pass
            return

        if self.command == 'HEAD':
            self.send_response(200)
            self.extra_headers()
            self.send_header('Content-Type', 'video/mp2t')
            self.send_header('Accept-Ranges', 'none')
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Connection', 'close')
            self.end_headers()
            self.close_connection = True
            return

        item.enter_passthrough()
        source = upstream('/stream/channel/' + item.channel, {'profile': 'pass'}, timeout=12, connection=conn)
        raw_lock = getattr(item, 'raw_lock', None)
        if raw_lock is None:
            item.raw_lock = raw_lock = threading.Lock()
        if not hasattr(item, 'raw_streams'):
            item.raw_streams = set()
        superseded = ()
        with raw_lock:
            if getattr(item, 'closed', False):
                source.close()
                return self.send(404, {'error': 'This playback session has ended.'})
            item.raw_reader = getattr(item, 'raw_reader', 0) + 1
            reader_id = item.raw_reader
            superseded = list(item.raw_streams)
            item.raw_streams.clear()
            item.raw_streams.add(source)
        for old in superseded:
            try:
                old.close()
            except OSError:
                pass
        try:
            self.send_response(200)
            self.extra_headers()
            self.send_header('Content-Type', 'video/mp2t')
            self.send_header('Accept-Ranges', 'none')
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Connection', 'close')
            self.end_headers()
            self.close_connection = True
            checked_at = time.monotonic()
            raw_guard = None
            if not getattr(item, 'recording', None):
                try:
                    raw_guard = _cached_anthem_guard(item.channel, 'raw_ts')
                except Exception as exc:
                    print(f'AnthemGuard raw_ts init skipped: {exc}', flush=True)
            try:
                while True:
                    block = source.read(32768)
                    if not block:
                        break
                    now = time.monotonic()
                    item.last_seen = now
                    with LOCK:
                        active = SESSIONS.get(session_id) is item
                    if not active or getattr(item, 'closed', False) or getattr(item, 'raw_reader', 0) != reader_id:
                        break
                    if now - checked_at >= 2:
                        if not self.playback_allowed(item) or not self.raw_ts_allowed(item):
                            break
                        checked_at = now
                    out_block = raw_guard.process(block) if raw_guard else block
                    if out_block:
                        self.wfile.write(out_block)
                if raw_guard:
                    tail = raw_guard.flush()
                    if tail:
                        self.wfile.write(tail)
            except (OSError, TimeoutError):
                pass
        finally:
            if raw_guard:
                try:
                    raw_guard.close()
                except Exception:
                    pass
            with raw_lock:
                item.raw_streams.discard(source)
            try:
                source.close()
            except OSError:
                pass

    def send(self, code, data, mime='application/json; charset=utf-8', cache='no-store'):
        if isinstance(data, (dict, list)):
            data = json.dumps(data, ensure_ascii=False).encode()
        if isinstance(data, str):
            data = data.encode()
        self.send_response(code)
        self.extra_headers()
        self.send_header('Content-Type', mime)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', cache)
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(data)

    def send_media(self, data, mime):
        total = len(data)
        requested = self.headers.get('Range')
        start, end = 0, total - 1
        if requested:
            match = re.fullmatch(r'bytes=(\d*)-(\d*)', requested.strip())
            valid = match is not None and any(match.groups()) and total > 0
            if valid:
                if match[1]:
                    start = int(match[1]); end = min(int(match[2]), total - 1) if match[2] else total - 1
                else:
                    start = max(0, total - int(match[2]))
                valid = 0 <= start <= end < total
            if not valid:
                self.send_response(416)
                self.send_header('Content-Range', f'bytes */{total}')
                self.send_header('Content-Length', '0')
                self.end_headers()
                return
        self.send_response(206 if requested else 200)
        self.extra_headers()
        self.send_header('Content-Type', mime)
        self.send_header('Accept-Ranges', 'bytes')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        if requested:
            self.send_header('Content-Range', f'bytes {start}-{end}/{total}')
        self.send_header('Content-Length', str(end - start + 1))
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(data[start:end + 1])

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        try:
            self.get()
        except (BrokenPipeError, ConnectionResetError):
            pass
        except PlaybackUnavailable as exc:
            self.send(503, {'error': str(exc)})
        except recordings.DvrConflict as exc:
            self.send(409, {'error': str(exc)})
        except ChannelAccessDenied as exc:
            self.send(403, {'error': str(exc)})
        except FileNotFoundError:
            self.send(503, {'error': 'FFprobe was not found. Install it alongside FFmpeg to detect subtitle tracks.'})
        except HTTPError as exc:
            self.send(502, {'error': f'Tvheadend returned HTTP {exc.code}. Check the address, username, password, and existing account access rules in Connection settings.'})
        except (URLError, TimeoutError, OSError):
            self.send(502, {'error': 'Unable to reach Tvheadend. Check the address in Connection settings and the network.'})
        except (ValueError, KeyError) as exc:
            self.send(400, {'error': str(exc) or 'Invalid request. Check Connection settings if the server is not configured.'})

    def interface_page(self, file, username=None):
        language = ACCESS.interface_language(username)
        marker = ('<html lang="' + language['effective'] + '" data-language-account="' +
                  ('1' if language['account'] else '0') + '" data-language-forced="' +
                  language['all_users'] + '" data-language-preference="' + language['preference'] + '">')
        return file.read_text().replace('<html lang="en">', marker, 1).encode()

    def get(self):
        request = urlsplit(self.path)
        path, query = request.path, parse_qs(request.query)
        public = {'/fonts/LiberationSans-Regular.ttf': 'fonts/LiberationSans-Regular.ttf', '/fonts/LiberationSans-Bold.ttf': 'fonts/LiberationSans-Bold.ttf', '/fonts/LiberationSans-Italic.ttf': 'fonts/LiberationSans-Italic.ttf', '/fonts/LiberationSans-BoldItalic.ttf': 'fonts/LiberationSans-BoldItalic.ttf', '/fonts/LiberationSerif-Regular.ttf': 'fonts/LiberationSerif-Regular.ttf', '/fonts/LiberationSerif-Bold.ttf': 'fonts/LiberationSerif-Bold.ttf', '/fonts/LiberationSerif-Italic.ttf': 'fonts/LiberationSerif-Italic.ttf', '/fonts/LiberationSerif-BoldItalic.ttf': 'fonts/LiberationSerif-BoldItalic.ttf', '/fonts/Liberation-OFL.txt': 'fonts/Liberation-OFL.txt', '/https-entry.js': 'https-entry.js', '/fonts.js': 'fonts.js', '/fonts.css': 'fonts.css', '/fonts/NotoSansTC-VF.ttf': 'fonts/NotoSansTC-VF.ttf', '/fonts/NotoSansJP-VF.ttf': 'fonts/NotoSansJP-VF.ttf', '/fonts/LXGWWenKai-Regular.ttf': 'fonts/LXGWWenKai-Regular.ttf', '/fonts/Noto-OFL.txt': 'fonts/Noto-OFL.txt', '/fonts/LXGW-OFL.txt': 'fonts/LXGW-OFL.txt', '/touch-gestures.js': 'touch-gestures.js', '/i18n.js': 'i18n.js', '/locales.js': 'locales.js', '/login': 'login.html', '/login.js': 'login.js', '/style.css': 'style.css',
                  '/manifest.webmanifest': 'manifest.webmanifest', '/sw.js': 'sw.js',
                  '/offline.html': 'offline.html', '/icons/icon-192.png': 'icons/icon-192.png',
                  '/icons/tao-ghost.png': 'icons/tao-ghost.png', '/icons/icon-512.png': 'icons/icon-512.png', '/icons/apple-touch-icon.png': 'icons/apple-touch-icon.png'}
        if path == '/api/https-entry':
            return self.send(200, {'url': tailscale_origin() or None})
        if path == '/api/interface-fonts/public':
            return self.send(200, FONT_SETTINGS.snapshot(public=True))
        if path == '/api/interface-language/public':
            data = ACCESS.interface_language()
            return self.send(200, {k: data[k] for k in ('revision', 'global_default', 'all_users')})
        if path in public:
            file = ROOT / 'web' / public[path]
            if path.startswith('/fonts/') and path.endswith('.ttf'):
                return self.send(200, file.read_bytes(), 'font/ttf', cache='public, max-age=31536000, immutable')
            return self.send(200, self.interface_page(file) if file.name in ('login.html', 'offline.html') else file.read_bytes(), 'application/manifest+json' if path.endswith('webmanifest') else mimetypes.guess_type(file.name)[0] or 'text/plain')
        media = re.fullmatch(r'/hls/([a-f0-9]{32})/([a-f0-9]{48})/((?:index|master|captions)\.m3u8|(?:caption\d{8}|captions)\.vtt|init\.mp4|seg\d{8}\.(?:ts|m4s))', path)
        if media:
            with LOCK:
                item = SESSIONS.get(media[1])
            if not self.playback_allowed(item):
                return self.send(404, {'error': 'This playback session has ended.'})
            with LOCK:
                item = SESSIONS.get(media[1])
                if not item or not hasattr(item, 'folder') or not secrets.compare_digest(getattr(item, 'media_token', ''), media[2]):
                    return self.send(404, {'error': 'This playback session has ended.'})
                file = item.folder / media[3]
                if not file.is_file() and not (hls_captions.rendition(file.name) and getattr(item, 'captions', None)):
                    return self.send(404, {'error': 'This stream segment is not ready.'})
                item.last_seen = time.monotonic()
                try:
                    data = playback_media(item, file)
                except FileNotFoundError:
                    return self.send(404, {'error': 'This stream segment is not ready.'})
            mime = 'application/vnd.apple.mpegurl' if path.endswith('.m3u8') else ('text/vtt; charset=utf-8' if path.endswith('.vtt') else 'video/mp2t' if path.endswith('.ts') else 'video/mp4')
            return self.send(200, data, mime) if path.endswith('.m3u8') else self.send_media(data, mime)
        raw = re.fullmatch(r'/ts/([a-f0-9]{32})/([a-f0-9]{48})/stream\.ts', path)
        if raw:
            return self.serve_raw_ts(raw[1], raw[2])
        if path == '/' and not self.identity():
            return self.send(200, self.interface_page(ROOT / 'web/login.html'), 'text/html; charset=utf-8')
        if not self.require():
            return
        if path == '/api/native-decode':
            return self.send(200, {'enabled': native_decode.eligible(self.principal, NATIVE_TEST_ENABLED and ACCESS.config['enabled'], NATIVE_TEST_ADMIN_DIAGNOSTIC), 'duration_seconds':native_decode.DURATION})
        direct = re.fullmatch(r'/api/native-decode/([a-f0-9]{32})/stream', path)
        if direct:
            return self.native_stream(direct[1], query)
        if path == '/api/interface-fonts':
            return self.send(200, FONT_SETTINGS.snapshot(self.principal['username'], self.principal['role'] == 'admin'))
        if path == '/api/timezone':
            return self.send(200, TIMEZONE_SETTINGS.snapshot(self.principal['username'], self.principal['role'] == 'admin'))
        if path == '/api/recordings/download':
            return recordings.download(sys.modules[__name__],self,query.get('recording',[''])[0])
        if path == '/api/recordings/preferences':
            return self.send(200,recordings.preferences(sys.modules[__name__],self,query.get('recording',[''])[0]))
        if path == '/api/recordings/tracks':
            return self.send(200,recordings.tracks(sys.modules[__name__],self,query.get('recording',[''])[0],refresh=query.get('refresh',['0'])[0]=='1'))
        if path == '/api/recordings/manage':
            return self.send(200,recordings.management(sys.modules[__name__],self))
        if path == '/api/recordings/settings':
            return self.send(200, DVR_SETTINGS.snapshot(self.principal['role'] == 'admin' and bool(self.principal.get('username'))))
        if path == '/api/recordings':
            rows=recordings.catalogue(tvh_json,connection_snapshot())
            return self.send(200, {'recordings':[r for r in rows if self.recording_allowed(r)]})
        if path == '/api/interface-language':
            return self.send(200, {**ACCESS.interface_language(self.principal['username']), 'can_edit': self.principal['role'] == 'admin'})
        if path == '/api/receiver-profile':
            if not self.principal['username']:return self.send(200, {'scope':'server'})
            return self.send(200, receiver_storage.profile(ACCESS.path.parent, self.principal['username'], RECEIVER_SETTINGS.snapshot()['settings']))
        if path == '/api/me':
            return self.send(200, self.me())
        if path == '/api/access/catalog':
            if self.principal['role'] != 'admin':
                return self.send(403, {'error': 'Administrator access is required.'})
            if not connection_snapshot()['url']:
                return self.send(200, {'scope': visibility_scope(), 'channels': [], 'tags': [], 'tag_error': 'Connect Tvheadend to select channel tags and channels.'})
            items = channels()
            try:
                tags, error = channel_tags(), None
            except (HTTPError, URLError, TimeoutError, ValueError):
                tags, error = [], 'Channel tags could not be read. Manual channel selection is still available.'
            return self.send(200, {'scope': visibility_scope(), 'channels': items, 'tags': tags, 'tag_error': error})
        if path == '/api/access':
            if self.principal['role'] != 'admin':
                return self.send(403, {'error': 'Administrator access is required.'})
            return self.send(200, {**ACCESS.snapshot(), 'catalog_scope': visibility_scope()})
        if path == '/api/preferences':
            channel = self.allowed_channel(query.get('channel', [''])[0])
            if not self.principal['username']:
                return self.send(200, {'scope': 'device', 'settings': {}})
            return self.send(200, {'scope': 'account', 'settings': ACCESS.preferences(self.principal['username'], visibility_scope(), channel)})
        if path == '/api/playback-defaults':
            return self.send(200, {'scope': 'account' if self.principal['username'] else 'device',
                                   'settings': ACCESS.playback_defaults(self.principal['username']) if self.principal['username'] else dict(DEFAULT_PLAYBACK)})
        if path in ('/api/cc-settings','/api/receiver-settings'):
            config=CC_SETTINGS if path=='/api/cc-settings' else RECEIVER_SETTINGS
            return self.send(200,config.snapshot(self.principal['role']=='admin'))
        if path == '/api/transcoding-defaults':
            return self.send(200, {**transcoding_snapshot(), 'can_edit': self.principal['role'] == 'admin'})
        if path == '/api/subtitle-translation':
            result = TRANSLATION.snapshot(can_edit=self.principal['role'] == 'admin')
            if self.principal['role'] == 'admin':
                result['usage'] = TRANSLATOR.usage()
                result['diagnostics'] = TRANSLATOR.diagnostics()
            return self.send(200, result)
        if path == '/api/tvh-status':
            return self.send(200, tvh_status.snapshot(sys.modules[__name__], self))
        if path == '/api/status':
            return self.send(200, {'encoder': ENCODER, 'gpu_device_present': Path(VAAPI_DEVICE).exists(),
                                   'intel_bob': intel_bob_capability(),
                                   'ffmpeg_available': shutil.which(FFMPEG) is not None,
                                   'broadcast_decoders': broadcast_decoder_capabilities(FFMPEG),
                                   'arib_subtitles_available': arib_decoder_available(FFMPEG),
                                   'data_broadcast_available': datacast_available(),
                                   'cpu_preset': CPU_PRESET, 'architecture': os.uname().machine})
        if path == '/api/settings':
            settings = public_settings()
            if self.principal['role'] != 'admin':
                settings = {k: settings[k] for k in ('url', 'configured')}
            return self.send(200, settings)
        logo = re.fullmatch(r'/channel-logo/([a-f0-9]{16})/([a-f0-9]{32})/([a-f0-9]{32})',path)
        if logo:
            if logo[1]!=hashlib.sha256(connection_snapshot()['url'].encode()).hexdigest()[:16]:return self.send(404,{'error':'Logo is unavailable.'})
            self.allowed_channel(logo[2])
            try:data,mime=logos.read(*logo.groups())
            except (ValueError,OSError,FileNotFoundError):return self.send(404,{'error':'The configured channel logo is unavailable.'})
            return self.send(200,data,mime)
        artwork = re.fullmatch(r'/artwork/([a-f0-9]{16})/(?:(?P<channel>[a-f0-9]{32})/(?P<signature>[a-f0-9]{32})/)?(?P<image>\d{1,20})', path)
        if artwork:
            config = connection_snapshot()
            if artwork[1] != hashlib.sha256(config['url'].encode()).hexdigest()[:16]:
                return self.send(404, {'error': 'This artwork belongs to another Tvheadend connection.'})
            if artwork['channel']:
                expected = artwork_signature(artwork[1], artwork['channel'], artwork['image'])
                if not hmac.compare_digest(expected, artwork['signature']):
                    return self.send(404, {'error': 'Artwork is unavailable.'})
                self.allowed_channel(artwork['channel'])
            elif channel_access_restricted(self.channel_rule()):
                return self.send(403, {'error': 'Channel-scoped artwork is required for your account.'})
            with upstream('/imagecache/' + artwork['image'], timeout=8, connection=config) as response:
                mime = response.headers.get_content_type()
                if mime not in ('image/jpeg', 'image/png', 'image/webp', 'image/gif', 'image/avif'):
                    return self.send(415, {'error': 'Unsupported artwork format.'})
                data = response.read(2 * 1024 * 1024 + 1)
            if len(data) > 2 * 1024 * 1024:
                return self.send(413, {'error': 'Artwork is too large.'})
            return self.send(200, data, mime)
        if path == '/api/channel-visibility':
            saved = dict(visibility_snapshot())
            permitted = self.permitted_channels()
            saved['catalog_revision'] = catalog_revision(permitted)
            if self.principal['role'] != 'admin':
                allowed = {c['id'] for c in permitted}
                saved['hidden'] = [c for c in saved['hidden'] if c in allowed]
            return self.send(200, saved)
        if path == '/api/channels':
            if query.get('refresh', ['0'])[0] == '1':
                with LOCK:
                    CACHE['at'] = 0
                    TAG_CACHE['at'] = 0
                GUIDE_CACHE.clear()
            items = self.permitted_channels()
            try:
                tags, tag_error = channel_tags(), None
            except (HTTPError, URLError, TimeoutError, ValueError):
                tags, tag_error = [], 'Channel tags could not be read. Check the account access and refresh channels.'
            if channel_access_restricted(self.channel_rule()):
                used_tags = {t for c in items for t in c.get('tags', [])}
                tags = [t for t in tags if t['id'] in used_tags]
            return self.send(200, {'channels': items, 'tags': tags, 'tag_error': tag_error, 'catalog_revision': catalog_revision(items)})
        if path == '/api/tracks':
            channel = self.allowed_channel(query.get('channel', [''])[0])
            return self.send(200, subtitle_capabilities(track_info(channel, query.get('refresh', ['0'])[0] == '1')))
        if path == '/api/now':
            data = tvh_json('/api/epg/events/grid', {'mode': 'now', 'limit': 10000})
            allowed = {c['id'] for c in self.permitted_channels()}
            return self.send(200, {'events': [event(e) for e in data.get('entries', []) if e.get('channelUuid') in allowed]})
        if path == '/api/guide':
            start, stop, channel = guide_range(query)
            if channel:
                self.allowed_channel(channel)
            # Never query the upstream EPG for an account with no channel grants.
            permitted = {c['id'] for c in self.permitted_channels()}
            revision, config = CONFIG_REVISION, connection_snapshot()
            items = GUIDE_CACHE.get((revision, config['url']), start, stop, channel,
                                    lambda path, params: tvh_json(path, params, connection=config),
                                    refresh=query.get('refresh', ['0'])[0] == '1') if permitted else []
            if revision != CONFIG_REVISION:
                return self.send(409, {'error': 'The Tvheadend connection changed. Refresh the guide.'})
            # Refresh a principal whose permissions changed during an upstream read.
            if self.principal['revision'] != ACCESS.config['revision'] and not self.require():
                return
            # Re-evaluate tags after a potentially slow upstream fetch / shared cache hit.
            permitted = {c['id'] for c in self.permitted_channels()}
            return self.send(200, {'from': start, 'to': stop, 'events': [event(e) for e in items if e.get('channelUuid') in permitted]})
        if path == '/api/guide/search':
            q, channel, start_after, stop_before = guide_search_params(query)
            if channel:
                self.allowed_channel(channel)
            permitted_list = self.permitted_channels()
            permitted_map = {c['id']: c for c in permitted_list}
            if not permitted_map:
                return self.send(200, {'query': q, 'events': [], 'truncated': False})
            revision, config = CONFIG_REVISION, connection_snapshot()
            refresh = query.get('refresh', ['0'])[0] == '1'
            fetch = lambda p, params: tvh_json(p, params, connection=config)
            items, truncated = GUIDE_CACHE.search(
                (revision, config['url']), q, channel, fetch,
                refresh=refresh, start_after=start_after, stop_before=stop_before,
            )
            filtered = [e for e in items if e.get('channelUuid') in permitted_map and (not channel or e.get('channelUuid') == channel)]
            tokens = [tok for tok in q.split() if tok]
            if q and not filtered and len(tokens) >= 2:
                def matches_any_channel(tok):
                    tl = zh_search.fold_zh(tok).lower()
                    return any(tl == str(c.get('number') or '').lower() or tl in zh_search.fold_zh(c.get('name') or '').lower() for c in permitted_list)
                non_ch_tokens = [tok for tok in tokens if not matches_any_channel(tok)]
                if non_ch_tokens and len(non_ch_tokens) < len(tokens):
                    fallback_term = ' '.join(non_ch_tokens)
                elif non_ch_tokens:
                    fallback_term = max(non_ch_tokens, key=len)
                else:
                    fallback_term = max(tokens, key=len)
                fb_items, fb_truncated = GUIDE_CACHE.search(
                    (revision, config['url']), fallback_term, channel, fetch,
                    refresh=refresh, start_after=start_after, stop_before=stop_before,
                )
                filtered = filter_search_events(fb_items, permitted_map, q)
                if channel:
                    filtered = [e for e in filtered if e.get('channelUuid') == channel]
                truncated = truncated or fb_truncated
            elif q and not filtered and not channel and len(tokens) == 1:
                ql = zh_search.fold_zh(q).lower()
                matched_chs = [c for c in permitted_list if ql == str(c.get('number') or '').lower() or ql in zh_search.fold_zh(c.get('name') or '').lower()]
                if 1 <= len(matched_chs) <= 3:
                    merged, seen = [], set()
                    for ch in matched_chs:
                        ch_items, ch_truncated = GUIDE_CACHE.search(
                            (revision, config['url']), '', ch['id'], fetch,
                            refresh=refresh, limit=100, start_after=start_after, stop_before=stop_before,
                        )
                        truncated = truncated or ch_truncated
                        for row in ch_items:
                            ident = (row.get('channelUuid'), row.get('start'), row.get('stop'), str(row.get('eventId', row.get('title', ''))))
                            if ident not in seen:
                                seen.add(ident)
                                merged.append(row)
                    filtered = sorted(merged, key=lambda e: e['start'])
            if revision != CONFIG_REVISION:
                return self.send(409, {'error': 'The Tvheadend connection changed. Refresh the guide.'})
            if self.principal['revision'] != ACCESS.config['revision'] and not self.require():
                return
            permitted_map = {c['id']: c for c in self.permitted_channels()}
            final_items = [e for e in filtered if e.get('channelUuid') in permitted_map and (not channel or e.get('channelUuid') == channel)]
            return self.send(200, {'query': q, 'events': [event(e) for e in final_items], 'truncated': bool(truncated)})
        if path == '/api/epg':
            channel = self.allowed_channel(query.get('channel', [''])[0])
            now_data = tvh_json('/api/epg/events/grid', {'channel': channel, 'mode': 'now', 'limit': 1})
            items = now_data.get('entries', [])
            if items and items[0].get('nextEventId'):
                following = tvh_json('/api/epg/events/load', {'eventId': items[0]['nextEventId']})
                items += following.get('entries', [])
            return self.send(200, {'events': [event({**e, 'channelUuid': channel}) for e in items if e.get('channelUuid', channel) == channel]})
        if path.startswith('/api/data-broadcast/'):
            if isinstance(SESSIONS.get(path.rsplit('/',1)[-1]),native_decode.RawSession):
                return self.send(400, {'error':'The native test decodes receiver data on the client.'})
            with LOCK:
                item = SESSIONS.get(path.rsplit('/', 1)[-1])
            # Checking channel grants can refresh the upstream catalogue. Never
            # hold the media/session lock across that network request.
            if not self.playback_allowed(item) or not self.owns(item):
                return self.send(404, {'error': 'This playback session has ended.'})
            with LOCK:
                if SESSIONS.get(path.rsplit('/', 1)[-1]) is not item:
                    return self.send(404, {'error': 'This playback session has ended.'})
                decoder = item.datacast
            if not decoder:
                return self.send(409, {'error': 'Open Data broadcast first.'})
            after = int(query.get('after', ['0'])[0])
            return self.send(200, decoder.snapshot(max(0, after)))
        if path.startswith('/api/captions/'):
            with LOCK:
                item = SESSIONS.get(path.rsplit('/', 1)[-1])
            if not self.playback_allowed(item) or not self.owns(item):
                return self.send(404, {'error': 'This playback session has ended.'})
            snapshot=item.captions.snapshot() if item.captions else {'events': []}
            if snapshot.get('source_language')=='en':snapshot['cc_settings']=CC_SETTINGS.snapshot()['settings']
            snapshot['translation_style']=translation_presentation(TRANSLATION.private()[1])
            return self.send(200,snapshot)
        if path.startswith('/api/session/'):
            with LOCK:
                item = SESSIONS.get(path.rsplit('/', 1)[-1])
            if isinstance(item,native_decode.RawSession) and not self.native_valid(item):
                return self.send(404, {'error':'This native test has ended.'})
            if not self.playback_allowed(item):
                return self.send(404, {'error': 'This playback session has ended.'})
            with LOCK:
                item = SESSIONS.get(path.rsplit('/', 1)[-1])
                data = item.status() if self.owns(item) else None
            if data and isinstance(data.get('external'), dict) and 'raw_url' in data['external'] and not self.raw_ts_allowed(item):
                data['external'] = {k: v for k, v in data['external'].items() if k != 'raw_url'}
            return self.send(200 if data else 404, data or {'error': 'This playback session has ended.'})
        match = re.fullmatch(r'/hls/([a-f0-9]{32})/((?:index|master|captions)\.m3u8|(?:caption\d{8}|captions)\.vtt|init\.mp4|seg\d{8}\.(?:ts|m4s))', path)
        if match:
            with LOCK:
                item = SESSIONS.get(match[1])
            if not self.playback_allowed(item):
                return self.send(404, {'error': 'This playback session has ended.'})
            with LOCK:
                item = SESSIONS.get(match[1])
                file = item.folder / match[2] if self.owns(item) and hasattr(item, 'folder') and not isinstance(item,native_decode.RawSession) else None
                if file and (file.is_file() or (hls_captions.rendition(file.name) and getattr(item, 'captions', None))):
                    item.last_seen = time.monotonic()
                    try:
                        data = playback_media(item, file)
                    except FileNotFoundError:
                        return self.send(404, {'error': 'This stream segment is not ready.'})
                else:
                    return self.send(404, {'error': 'This stream segment is not ready.'})
            mime = 'application/vnd.apple.mpegurl' if path.endswith('.m3u8') else ('text/vtt; charset=utf-8' if path.endswith('.vtt') else 'video/mp2t' if path.endswith('.ts') else 'video/mp4')
            return self.send(200, data, mime) if path.endswith('.m3u8') else self.send_media(data, mime)
        raw = re.fullmatch(r'/ts/([a-f0-9]{32})/([a-f0-9]{48})/stream\.ts', path)
        if raw:
            return self.serve_raw_ts(raw[1], raw[2])
        if re.fullmatch(r'/backgrounds/[1-9][0-9]{0,3}\.jpg',path):
            file=ROOT/'web'/path.lstrip('/')
            if not file.is_file():return self.send(404,{'error':'Photo not found.'})
            return self.send(200,file.read_bytes(),'image/jpeg')
        allowed = {'/retro-player.js':'retro-player.js', '/retro-player.css':'retro-player.css', '/tvh-servers.js':'tvh-servers.js', '/tvh-status.js':'tvh-status.js', '/backgrounds.js':'backgrounds.js', '/tv-settings.js':'tv-settings.js', '/recordings.js': 'recordings.js', '/data-remote.js': 'data-remote.js', '/data-settings.js': 'data-settings.js', '/datacast.js': 'datacast.js', '/bml-frame.html': 'bml-frame.html', '/captions.js': 'captions.js', '/': 'index.html', '/app.js': 'app.js', '/translation-ui.js': 'translation-ui.js', '/playback-defaults.js': 'playback-defaults.js', '/reconnect.js': 'reconnect.js', '/player.js': 'player.js', '/player-layout.js': 'player-layout.js', '/ghost.js': 'ghost.js', '/tao-gags.js': 'tao-gags.js', '/catalog.js': 'catalog.js', '/guide.js': 'guide.js', '/guide-ui.js': 'guide-ui.js', '/channel-picker.js': 'channel-picker.js', '/zh-variants.js': 'zh-variants.js', '/search.js': 'search.js', '/search-ui.js': 'search-ui.js', '/timezone.js': 'timezone.js', '/access-ui.js': 'access-ui.js', '/channel-access.js': 'channel-access.js', '/style.css': 'style.css',
                   '/vendor/hls.min.js': 'vendor/hls.min.js'}
        allowed['/sleep-timer.js'] = 'sleep-timer.js'
        allowed['/sleep-timer.js'] = 'sleep-timer.js'
        allowed['/vlc.js'] = 'vlc.js'
        for name in ('windows.ps1', 'macos.command', 'linux.sh'):
            allowed['/vlc-launcher/' + name] = 'vlc-launcher/' + name
        if path in allowed:
            file = ROOT / 'web' / allowed[path]
            return self.send(200, self.interface_page(file, self.principal['username']) if file.name == 'index.html' else file.read_bytes(), 'application/octet-stream' if path.startswith('/vlc-launcher/') else mimetypes.guess_type(file.name)[0] or 'text/plain')
        self.send(404, {'error': 'Page not found.'})

    def do_POST(self):
        try:
            origin = self.headers.get('Origin')
            if origin and urlsplit(origin).netloc != self.headers.get('Host'):
                return self.send(403, {'error': 'Request origin does not match.'})
            size = int(self.headers.get('Content-Length', '0'))
            limit = 8 * 1024 * 1024 if self.path == '/api/access' else (512 * 1024 if self.path == '/api/channel-visibility' else (96*1024 if self.path=='/api/data-storage' else 8192))
            if size < 0 or size > limit:
                return self.send(413, {'error': 'Request is too large.'})
            body = json.loads(self.rfile.read(size) or b'{}')
            if not isinstance(body, dict):
                raise ValueError()
            if self.path == '/api/login':
                if not self.identity(explicit=True):
                    return self.send(401, {'error': 'Invalid account or password, or too many attempts. Try again later.'})
                remember = body.get('remember', False)
                if type(remember) is not bool:raise ValueError('Invalid saved sign-in option.')
                self.session_cookie(ACCESS.login(self.principal, remember), remember)
                return self.send(200, self.me())
            if not self.require(admin=self.path in ('/api/native-decode', '/api/access', '/api/channel-visibility', '/api/settings', '/api/settings/test', '/api/transcoding-defaults', '/api/subtitle-translation', '/api/interface-language/policy', '/api/interface-fonts/defaults', '/api/timezone/defaults', '/api/cc-settings', '/api/receiver-settings')):
                return
            if self.path in ('/api/timezone', '/api/timezone/defaults'):
                defaults = self.path.endswith('/defaults')
                if not defaults and not self.principal['username']:
                    return self.send(403, {'error': 'Device timezone is saved in this browser.'})
                saved = TIMEZONE_SETTINGS.save(body, self.principal['username'], defaults,
                    [a['username'] for a in ACCESS.config['accounts'] if a['enabled']])
                if saved is None:
                    return self.send(409, {'error': 'Timezone settings changed. Reopen this dialog and review your changes.'})
                return self.send(200, TIMEZONE_SETTINGS.snapshot(self.principal['username'], self.principal['role'] == 'admin'))
            if self.path in ('/api/interface-fonts', '/api/interface-fonts/defaults'):
                defaults = self.path.endswith('/defaults')
                if not defaults and not self.principal['username']:
                    return self.send(403, {'error': 'Device fonts are saved in this browser.'})
                saved = FONT_SETTINGS.save(body, self.principal['username'], defaults,
                    [a['username'] for a in ACCESS.config['accounts'] if a['enabled']])
                if saved is None:
                    return self.send(409, {'error': 'Font settings changed. Reopen this dialog and review your changes.'})
                return self.send(200, FONT_SETTINGS.snapshot(self.principal['username'], self.principal['role'] == 'admin'))
            if self.path in ('/api/interface-language', '/api/interface-language/policy'):
                if self.path == '/api/interface-language' and not self.principal['username']:
                    return self.send(403, {'error': 'Device language is saved in this browser.'})
                saved = ACCESS.interface_language(self.principal['username'], body,
                    policy=self.path.endswith('/policy'))
                if saved is None:
                    return self.send(409, {'error': 'Language settings changed. Reopen this dialog and review your changes.'})
                return self.send(200, {**saved, 'can_edit': self.principal['role'] == 'admin'})
            if self.path == '/api/logout':
                ACCESS.logout(self.cookie)
                if self.legacy_cookie and self.legacy_cookie != self.cookie:
                    ACCESS.logout(self.legacy_cookie)
                self.session_cookie('loggedout')
                return self.send(200, {'ok': True})
            if self.path == '/api/access':
                with LOCK:
                    saved = ACCESS.save(body)
                    if saved is None:
                        return self.send(409, {'error': 'Access settings changed. Reopen Access control and review your changes.'})
                    old = list(SESSIONS.values())
                    SESSIONS.clear()
                for item in old:
                    item.stop()
                self.session_cookie('loggedout')
                return self.send(200, saved)
            if self.path == '/api/playback-defaults':
                if not self.principal['username']:
                    return self.send(403, {'error': 'Device defaults are saved in this browser.'})
                return self.send(200, {'settings': ACCESS.playback_defaults(self.principal['username'], body)})
            if self.path in ('/api/cc-settings','/api/receiver-settings'):
                config=CC_SETTINGS if self.path=='/api/cc-settings' else RECEIVER_SETTINGS
                saved=config.save(body)
                if saved is None:return self.send(409,{'error':'TV settings changed. Reopen this dialog and review your changes.'})
                return self.send(200,saved)
            if self.path == '/api/receiver-profile':
                if not self.principal['username']:return self.send(403, {'error':'Sign in to save your receiver location.'})
                saved=receiver_storage.profile(ACCESS.path.parent, self.principal['username'], RECEIVER_SETTINGS.snapshot()['settings'], body)
                return self.send(200 if saved else 409, saved or {'error':'Receiver settings changed. Reopen this dialog.'})
            if self.path == '/api/data-storage':
                if not self.principal['username']:return self.send(200, {'scope':'memory','values':{}})
                with LOCK:
                    item=SESSIONS.get(body.get('id'))
                    receiver=getattr(item,'datacast',None)
                    if (not item or getattr(item,'owner',None)!=self.principal['owner'] or not self.playback_allowed(item) or receiver is None or
                            isinstance(getattr(receiver,'decoder',None),MhegSession) or
                            type(body.get('generation')) is not int or receiver.generation!=body['generation']):
                        return self.send(404, {'error':'This playback session has ended.'})
                    if body.get('action') not in ('load','save'):raise ValueError('Invalid receiver storage action.')
                    service=hashlib.sha256((visibility_scope()+':'+str(item.channel)).encode()).hexdigest()
                    result=receiver_storage.cells(ACCESS.path.parent,self.principal['username'],service,
                        body.get('changes') if body['action']=='save' else None)
                return self.send(200,result)
            if self.path in ('/api/data-network','/api/data-network/approve'):
                with LOCK:item=SESSIONS.get(body.get('id'))
                receiver=getattr(item,'datacast',None);decoder=getattr(receiver,'decoder',None)
                def allowed():
                    with LOCK:current=SESSIONS.get(body.get('id')) is item
                    return (current and self.playback_allowed(item) and self.owns(item) and receiver is not None and item.datacast is receiver
                        and getattr(receiver,'decoder',None) is decoder and not isinstance(decoder,MhegSession)
                        and type(body.get('generation')) is int and body['generation']==receiver.generation)
                if not allowed():return self.send(404,{'error':'This playback session has ended.'})
                method=body.get('method','GET');url=body.get('url');payload=body.get('body','')
                if method not in ('GET','POST','CHECK') or not isinstance(payload,str) or len(payload)>5464:
                    raise ValueError('Invalid data network request.')
                policy=RECEIVER_SETTINGS.snapshot()['settings']
                bml_network.target(url,policy,method)
                fingerprint=hashlib.sha256(json.dumps([url,payload,id(receiver),body['generation']]).encode()).hexdigest()
                with LOCK:
                    now=time.monotonic()
                    approvals={k:v for k,v in getattr(item,'network_approvals',{}).items() if v[1]>now}
                    item.network_approvals=approvals
                    if self.path.endswith('/approve'):
                        if method!='POST' or len(approvals)>=8:raise ValueError('Invalid submission approval.')
                        token=secrets.token_hex(24);approvals[token]=(fingerprint,now+30)
                        return self.send(200,{'consent':token})
                    if method=='POST' and not policy.get('always_allow',False):
                        approval=approvals.pop(body.get('consent',''),None)
                        if not approval or approval[0]!=fingerprint:raise ValueError('Confirm this submission before sending it.')
                    calls=[t for t in getattr(item,'network_calls',[]) if t>now-60]
                    if len(calls)>=30 or getattr(item,'network_busy',False):
                        return self.send(429,{'error':'Data network is busy. Try again shortly.'})
                    item.network_calls=calls+[now];item.network_busy=True
                try:
                    def still_allowed():
                        return allowed() and RECEIVER_SETTINGS.snapshot()['settings']==policy
                    if method=='CHECK':
                        result=dict(status=200,body='',headers={},connection=bml_network.check(
                            url,payload,policy,still_allowed,body.get('timeout_ms',4000)))
                    else:result=bml_network.fetch(url,method,payload,policy,still_allowed)
                    if not still_allowed():return self.send(404,{'error':'This playback session has ended.'})
                    return self.send(200,result)
                except PermissionError:
                    return self.send(404,{'error':'This playback session has ended.'})
                except (OSError,TimeoutError,ValueError,http.client.HTTPException):
                    return self.send(502,{'error':'Data broadcast network request failed or was blocked. Check the allowed origins and receiver network settings.'})
                finally:
                    with LOCK:item.network_busy=False
            if self.path == '/api/transcoding-defaults':
                if ACCESS.transcoding_defaults(body) is None:
                    return self.send(409, {'error': 'Global settings changed on another device. Reopen this dialog and review your changes.'})
                return self.send(200, {**transcoding_snapshot(), 'can_edit': True})
            if self.path == '/api/subtitle-translation':
                saved = TRANSLATION.save(body)
                if saved is None:
                    return self.send(409, {'error': 'Translation settings changed on another device. Reopen this dialog and review your changes.'})
                saved['usage'] = TRANSLATOR.usage()
                saved['diagnostics'] = TRANSLATOR.diagnostics()
                return self.send(200, saved)
            if self.path == '/api/preferences':
                channel = self.allowed_channel(body.get('channel', ''))
                if not self.principal['username']:
                    return self.send(403, {'error': 'Device preferences are saved in this browser.'})
                return self.send(200, {'settings': ACCESS.preferences(self.principal['username'], visibility_scope(), channel, body.get('settings', {}))})
            if self.path == '/api/channel-visibility':
                saved = save_visibility(body)
                if saved is None:
                    return self.send(409, {'error': 'Channel settings changed on another device or the Tvheadend connection changed. Reload settings and review your choices.'})
                return self.send(200, saved)
            if self.path in ('/api/settings/test', '/api/settings'):
                candidate = candidate_settings(body)
                if self.path.endswith('/test'):
                    items = fetch_channels(candidate)
                    return self.send(200, {'ok': True, 'channels': len(items),
                                           'message': f'Connected. {len(items)} channels available.'})
                save_settings(candidate)
                return self.send(200, {'ok': True, **public_settings()})
            if self.path == '/api/data-broadcast':
                if isinstance(SESSIONS.get(str(body.get('id',''))),native_decode.RawSession):
                    return self.send(400, {'error':'Native receiver data is decoded on the client.'})
                with LOCK:
                    item = SESSIONS.get(body.get('id'))
                if not self.playback_allowed(item) or not self.owns(item):
                    return self.send(404, {'error': 'This playback session has ended.'})
                with LOCK:
                    if SESSIONS.get(body.get('id')) is not item:
                        return self.send(404, {'error': 'This playback session has ended.'})
                    action = body.get('action')
                    if action not in ('start', 'stop', 'key'):
                        raise ValueError('Choose start, stop or key.')
                    if action == 'key':
                        if not item.datacast:
                            return self.send(409, {'error': 'Open Data broadcast first.'})
                        item.datacast.key(body.get('key'))
                        return self.send(200, {'ok': True})
                    if action == 'stop':
                        old, item.datacast = item.datacast, None
                    else:
                        if item.output.get('audio_only'):
                            raise ValueError('Data broadcast is available for television channels.')
                        if not datacast_available():
                            return self.send(503, {'error': 'Data broadcast requires Node.js 22 and the bundled decoder. Rebuild the server image.'})
                        if not item.datacast:
                            fallback = None if getattr(item, 'recording', None) else lambda: data_broadcast_source(item)
                            identity = None if getattr(item, 'recording', None) else lambda: data_broadcast_identity(item)
                            item.datacast = DatacastSession(fallback=fallback, identity=identity)
                        old = None
                if old:
                    old.close()
                return self.send(200, {'ok': True})
            if self.path == '/api/recordings/preferences':
                return self.send(200,recordings.preferences(sys.modules[__name__],self,body.get('recording'),body.get('settings',{})))
            if self.path == '/api/recordings/manage':
                result = recordings.management(sys.modules[__name__],self,body)
                GUIDE_CACHE.clear()
                return self.send(200,result)
            if self.path == '/api/recordings/settings':
                if self.principal['role'] != 'admin' or not self.principal.get('username'):
                    return self.send(403, {'error': 'Recording settings require a signed-in administrator.'})
                saved = DVR_SETTINGS.save(body)
                if saved is None:
                    return self.send(409, {'error': 'Recording settings changed. Reopen Recording settings and review your changes.'})
                return self.send(200, saved)
            if self.path == '/api/recordings/play':
                return self.send(200,recordings.start(sys.modules[__name__],self,body))
            if self.path == '/api/sleep-timer':
                if isinstance(SESSIONS.get(str(body.get('id',''))),native_decode.RawSession):
                    return self.send(400, {'error':'The native experiment has its own fixed two-minute deadline.'})
                with LOCK:
                    item = SESSIONS.get(str(body.get('id', '')))
                if not item or not self.owns(item) or not self.playback_allowed(item):
                    return self.send(404, {'error': 'This playback session has ended.'})
                if not set_sleep_timer(item, body.get('seconds')):
                    return self.send(404, {'error': 'This playback session has ended.'})
                return self.send(200, {'ok': True})
            if self.path == '/api/native-decode':
                if not native_decode.eligible(self.principal, NATIVE_TEST_ENABLED and ACCESS.config['enabled'], NATIVE_TEST_ADMIN_DIAGNOSTIC):
                    return self.send(403, {'error':'Native decode is a disabled-by-default, unrestricted-administrator experiment. Normal playback is unchanged.'})
                if set(body) != {'channel'}:
                    raise ValueError('Only a selected channel ID is accepted for the native test.')
                channel = self.allowed_channel(body['channel'])
                owner, revision = self.principal['owner'], self.principal['revision']
                connection, connection_revision = connection_snapshot(), CONFIG_REVISION
                self.allowed_channel(channel)
                with LOCK:
                    if revision != ACCESS.config['revision'] or connection_revision != CONFIG_REVISION:
                        return self.send(409, {'error':'Settings changed. Start the test again.'})
                    if len(SESSIONS) >= MAX_SESSIONS or sum(getattr(x,'owner',None)==owner for x in SESSIONS.values()) >= self.principal['limits']['max_sessions']:
                        return self.send(429, {'error':'The playback limit has been reached. Stop another player first.'})
                    item = native_decode.RawSession(channel,owner,revision,connection,upstream,FFPROBE)
                    item.source_profile = _PROFILE_ID
                    SESSIONS[item.id] = item
                    def native_closed(closed):
                        with LOCK:
                            if SESSIONS.get(closed.id) is closed: SESSIONS.pop(closed.id, None)
                    item.on_close = native_closed
                item.begin()
                return self.send(200, {'id':item.id,'native_test':True})
            if self.path == '/api/stop':
                with LOCK:
                    item = SESSIONS.get(str(body.get('id', '')))
                    if item and ((isinstance(item,native_decode.RawSession) and item.owner!=self.principal['owner']) or not self.owns(item)):
                        return self.send(403, {'error': 'This playback session belongs to another account.'})
                    dispose(str(body.get('id', '')))
                return self.send(200, {'ok': True})
            if self.path == '/api/vlc-session':
                if not raw_ts_principal_allowed(self.principal):
                    return self.send(403, {'error': 'Original TS passthrough requires administrator access or unrestricted account limits.'})
                with LOCK:
                    requested_revision = CONFIG_REVISION
                    access_revision = self.principal['revision']
                has_channel = 'channel' in body
                has_recording = 'recording' in body
                if has_channel == has_recording:
                    raise ValueError('Select one channel or recording.')
                conn = connection_snapshot()
                if has_channel:
                    channel = self.allowed_channel(body.get('channel', ''))
                    rec = None
                else:
                    rec = recordings.find(sys.modules.get(__name__) or SimpleNamespace(tvh_json=tvh_json, ChannelAccessDenied=ChannelAccessDenied), self, body.get('recording', ''), conn)
                    channel = rec['channel']
                policy = self.principal['limits']
                with LOCK:
                    if requested_revision != CONFIG_REVISION or access_revision != ACCESS.config['revision']:
                        return self.send(409, {'error': 'Settings changed. Start playback again.'})
                    if len(SESSIONS) >= MAX_SESSIONS:
                        return self.send(429, {'error': 'The playback limit has been reached. Stop another player first.'})
                    if ACCESS.config['enabled'] and sum(getattr(s, 'owner', None) == self.principal['owner'] for s in SESSIONS.values()) >= policy['max_sessions']:
                        return self.send(429, {'error': 'Your account has reached its simultaneous playback limit.'})
                    item = PassthroughSession(channel, self.principal['owner'], conn, recording=rec)
                    SESSIONS[item.id] = item
                return self.send(200, {'id': item.id, 'external': item.external_urls()})
            if self.path != '/api/play':
                return self.send(404, {'error': 'Unknown action.'})
            with LOCK:
                requested_revision = CONFIG_REVISION
                access_revision = self.principal['revision']
            channel = self.allowed_channel(body.get('channel', ''))
            replace_id = body.get('replace')
            with LOCK:
                adopt_mode, old = adopt_passthrough(replace_id, self.principal['owner'], channel=channel)
                if adopt_mode == 'keep':
                    return self.send(200, {'id': old.id, 'passthrough': True, 'external': old.external_urls()})
            options = playback_options(body,track_info(channel),self.principal,self.headers)
            policy = self.principal['limits']
            self.allowed_channel(channel)
            with LOCK:
                adopt_mode, old = adopt_passthrough(replace_id, self.principal['owner'], channel=channel)
                if adopt_mode == 'keep':
                    return self.send(200, {'id': old.id, 'passthrough': True, 'external': old.external_urls()})
                excluded = {old.id} if adopt_mode == 'replace' else set()
                if requested_revision != CONFIG_REVISION or access_revision != ACCESS.config['revision']:
                    return self.send(409, {'error': 'The Tvheadend connection changed. Refresh channels and try again.'})
                if sum(1 for k in SESSIONS if k not in excluded) >= MAX_SESSIONS:
                    return self.send(429, {'error': 'The playback limit has been reached. Stop another player first.'})
                if ACCESS.config['enabled'] and sum(getattr(s, 'owner', None) == self.principal['owner'] for k, s in SESSIONS.items() if k not in excluded) >= policy['max_sessions']:
                    return self.send(429, {'error': 'Your account has reached its simultaneous playback limit.'})
                item = Playback(channel,*[options[k] for k in ('mode','audio','frame_rate','subtitle','canvas','codec','bitrate_kbps','processing','subtitle_canvas','subtitle_codec','compatibility')],max_height=options['max_height'],deinterlacer=options['deinterlacer'],translation=options['translation'],cpu_preset=options['cpu_preset'],vaapi_quality=options['vaapi_quality'],closed_caption=options['closed_caption'])
                item.owner = self.principal['owner']
                item.raw_ts_allowed = raw_ts_principal_allowed(self.principal)
                if adopt_mode == 'replace':
                    old.closed = True
                    if old.sleep_timer:
                        old.sleep_timer.cancel()
                    item.id = old.id
                    if isinstance(Playback, type) and isinstance(item, Playback):
                        item.media_token = old.media_token
                SESSIONS[item.id] = item
            payload = {'id': item.id}
            if isinstance(Playback, type) and isinstance(item, Playback):
                payload['external'] = item.external_urls()
            self.send(200, payload)
        except PlaybackUnavailable as exc:
            self.send(503, {'error': str(exc)})
        except recordings.DvrConflict as exc:
            self.send(409, {'error': str(exc)})
        except ChannelAccessDenied as exc:
            self.send(403, {'error': str(exc)})
        except FileNotFoundError:
            self.send(503, {'error': 'FFmpeg was not found. Install it or set the FFMPEG environment variable.'})
        except HTTPError as exc:
            self.send(502, {'error': f'Tvheadend returned HTTP {exc.code}. Check the address, username, password, and existing account access rules.'})
        except (URLError, TimeoutError):
            self.send(502, {'error': 'Unable to reach Tvheadend. Check Connection settings and the network.'})
        except OSError:
            self.send(500, {'error': 'Unable to save settings or start playback. Check the data volume permissions and server logs.'})
        except (ValueError, TypeError, KeyError) as exc:
            self.send(400, {'error': str(exc) or 'Invalid request format.'})


def artwork_signature(scope, channel, image):
    return hmac.new(ARTWORK_SECRET, f'{scope}/{channel}/{image}'.encode(), hashlib.sha256).hexdigest()[:32]


def artwork_reference(value, channel=None):
    # Only Tvheadend's own cached raster artwork is exposed. Never proxy a URL.
    if not isinstance(value, str):
        return None
    match = re.fullmatch(r'/?imagecache/(\d{1,20})(?:\.(?:png|jpe?g|webp|gif|avif))?', value)
    if not match:
        return None
    scope = hashlib.sha256(connection_snapshot()['url'].encode()).hexdigest()[:16]
    if channel and re.fullmatch(r'[a-f0-9]{32}', channel):
        return '/artwork/' + scope + '/' + channel + '/' + artwork_signature(scope, channel, match[1]) + '/' + match[1]
    return '/artwork/' + scope + '/' + match[1]


_DVR_STATE_MAP = {
    'recording': 'recording',
    'scheduled': 'scheduled',
    'completed': 'completed',
    'recordingError': 'failed',
    'completedError': 'failed',
    'missed': 'failed',
}


def event(item):
    result = {key: item.get(key) for key in ('eventId', 'channelUuid', 'title', 'start', 'stop', 'summary', 'description')}
    result['artwork'] = next((ref for key in ('imageStill', 'imageBackdrop', 'image', 'imagePoster')
                              if (ref := artwork_reference(item.get(key), item.get('channelUuid')))), None)
    dvr_state = _DVR_STATE_MAP.get(item.get('dvrState'))
    if dvr_state:
        result['dvrState'] = dvr_state
    dvr_uuid = item.get('dvrUuid')
    if isinstance(dvr_uuid, str) and re.fullmatch(r'[a-f0-9]{32}', dvr_uuid):
        result['dvrUuid'] = dvr_uuid
    return result


def configure_tls(server, cert, key):
    if bool(cert) != bool(key):
        raise ValueError('Set both TLS_CERT and TLS_KEY to enable HTTPS.')
    if cert:
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        context.load_cert_chain(cert, key)
        server.socket = context.wrap_socket(server.socket, server_side=True)
    return bool(cert)


def tailscale_origin():
    value = os.getenv('TAOHUB_TAILSCALE_HTTPS_URL', '')
    if not value:
        return ''
    if not re.fullmatch(r'https://[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.[a-z0-9-]+\.ts\.net(?::[0-9]{1,5})?', value):
        raise ValueError('Invalid Tailscale HTTPS origin.')
    parsed = urlsplit(value)
    if parsed.port is not None and not 1 <= parsed.port <= 65535:
        raise ValueError('Invalid Tailscale HTTPS port.')
    return value


def tailscale_listener(handler):
    origin = tailscale_origin()
    if not origin:
        return None
    port = int(os.getenv('TAOHUB_TAILSCALE_PROXY_PORT', '18787'))
    if not 1024 <= port <= 65535 or port == PORT:
        raise ValueError('Invalid Tailscale loopback port.')
    listener = ThreadingHTTPServer(('127.0.0.1', port), handler)
    listener.tailscale_origin = origin
    return listener


if __name__ == '__main__':
    if CONFIG['url']:
        validate_address(CONFIG['url'])
    atexit.register(cleanup)
    def stop_signal(*_):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, stop_signal)
    threading.Thread(target=reaper, daemon=True).start()
    import tvh_profiles
    Handler = tvh_profiles.install(sys.modules[__name__])
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    secure = configure_tls(server, os.getenv('TLS_CERT'), os.getenv('TLS_KEY'))
    proxy = tailscale_listener(Handler)
    if proxy:
        threading.Thread(target=proxy.serve_forever, daemon=True).start()
    print(f'TaoHub: {"https" if secure else "http"}://{HOST}:{PORT}', flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        if proxy:
            proxy.shutdown()
            proxy.server_close()
        cleanup()
