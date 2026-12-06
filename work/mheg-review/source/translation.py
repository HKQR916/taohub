"""Subtitle translation configuration, Alibaba ACS3 client and bounded runtime."""
import copy
from concurrent.futures import Future, ThreadPoolExecutor
from collections import OrderedDict
from datetime import datetime, timezone, timedelta
import hashlib
import hmac
import json
from pathlib import Path
import re
import threading
import time
from urllib.parse import urlsplit, urlencode
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError, URLError
from access import atomic_json
try:
    from opencc import OpenCC
except ImportError:
    OpenCC = None

DEFAULT_TRANSLATION = dict(provider='later', endpoint='', model='', target_language='zh-Hant',
                           layout='ja-zh', default_mode='bilingual')
RUNTIME_DEFAULTS = dict(enabled=False, access_key_id='', monthly_limit=900000, timeout_seconds=3)
PRESENTATION_DEFAULTS = dict(font='noto-tc', size=100, background_opacity=65, position_x=50, position_y=5)
PRESENTATION_FONTS = {
    'system':'sans-serif',
    'noto-tc':'Tao-noto-tc-latin,Tao-noto-tc-cjk,Tao-noto-jp-kana,sans-serif',
    'noto-jp':'Tao-noto-jp-latin,Tao-noto-jp-japanese,Tao-noto-jp-kana,sans-serif',
    'wenkai':'Tao-wenkai-latin,Tao-wenkai-cjk,Tao-wenkai-kana,serif',
    'sans-serif':'sans-serif', 'serif':'serif', 'monospace':'monospace'}
PUBLIC_FIELDS = ('provider', 'target_language', 'layout', 'default_mode', 'enabled', 'font', 'size', 'background_opacity', 'position_x', 'position_y')

def presentation(settings):
    font=settings.get('font','noto-tc');size=settings.get('size',100)
    out=dict(font=font if isinstance(font,str) and font in PRESENTATION_FONTS else 'noto-tc',
                size=size if type(size) is int and size in (50,75,100,125,150,200) else 100)
    for key,maximum in (('background_opacity',100),('position_x',100),('position_y',80)):
        value=settings.get(key,PRESENTATION_DEFAULTS[key]);out[key]=value if type(value) is int and 0<=value<=maximum else PRESENTATION_DEFAULTS[key]
    return out

ALI_ENDPOINT = 'https://mt.cn-hangzhou.aliyuncs.com/'
QWEN_ENDPOINT = 'https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions'
QWEN_MODEL = 'qwen-mt-flash'
CONNECTED_PROVIDERS = ('aliyun', 'qwen_mt')


def qwen_endpoint(value):
    """China official endpoints only; never send a saved key to arbitrary hosts."""
    if not isinstance(value,str):raise ValueError('Use a valid China DashScope endpoint.')
    value = value or QWEN_ENDPOINT
    parsed = urlsplit(value)
    try:
        port_ok = parsed.port in (None,443)
    except ValueError:
        port_ok = False
    host = parsed.hostname or ''
    host_ok = host == 'dashscope.aliyuncs.com' or re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9-]{0,127}\.cn-beijing\.maas\.aliyuncs\.com',host)
    path = parsed.path.rstrip('/')
    if (parsed.scheme != 'https' or not host_ok or not port_ok or parsed.username is not None
            or parsed.password is not None or parsed.query or parsed.fragment
            or any(c.isspace() or ord(c)<32 or ord(c)==127 for c in value)
            or path not in ('','/compatible-mode/v1','/compatible-mode/v1/chat/completions')):
        raise ValueError('Use the official China (Beijing) DashScope HTTPS endpoint.')
    return 'https://' + host + '/compatible-mode/v1/chat/completions'



def validate_translation(value, old_key='', old_id=''):
    if not isinstance(value, dict):
        raise ValueError('Translation settings must be an object.')
    allowed = set(DEFAULT_TRANSLATION) | set(RUNTIME_DEFAULTS) | set(PRESENTATION_DEFAULTS) | {'api_key', 'clear_api_key', 'clear_credentials'}
    if set(value) - allowed or not set(DEFAULT_TRANSLATION).issubset(value):
        raise ValueError('Provide all translation setup fields.')
    value = {**RUNTIME_DEFAULTS, **PRESENTATION_DEFAULTS, **value}
    choices = dict(provider=('later', 'local', 'translation_api', 'chat_api', 'aliyun', 'qwen_mt'),
                   target_language=('zh-Hant', 'zh-Hans', 'yue'), layout=('ja-zh', 'zh-ja'),
                   default_mode=('bilingual', 'original'))
    out = {}
    for key, options in choices.items():
        if value[key] not in options:
            raise ValueError('Invalid translation ' + key)
        out[key] = value[key]
    for key, limit in [('endpoint', 2048), ('model', 200), ('api_key', 2048), ('access_key_id', 200)]:
        item = value.get(key, '')
        if not isinstance(item, str) or len(item) > limit or any(ord(c) < 32 or ord(c) == 127 for c in item):
            raise ValueError('Invalid translation ' + key)
        out[key] = item.strip()
    if out['endpoint']:
        endpoint = urlsplit(out['endpoint'])
        try:
            valid_port = endpoint.port is None or 1 <= endpoint.port <= 65535
        except ValueError:
            valid_port = False
        if (endpoint.scheme not in ('http', 'https') or not endpoint.hostname or not valid_port
                or endpoint.username is not None or endpoint.password is not None
                or endpoint.query or endpoint.fragment or any(c.isspace() for c in out['endpoint'])):
            raise ValueError('Use an HTTP(S) translation address without credentials, query or fragment.')
    if out['provider'] == 'qwen_mt':
        out['endpoint'] = qwen_endpoint(out['endpoint'])
        out['model'] = out['model'] or QWEN_MODEL
        if not re.fullmatch(r'qwen-mt-[a-z0-9][a-z0-9.-]{0,100}',out['model']):
            raise ValueError('Choose a Qwen-MT model, for example qwen-mt-flash or qwen-mt-plus.')
    for key, lower, upper in [('monthly_limit', 0, 100000000), ('timeout_seconds', 1, 8)]:
        if type(value[key]) is not int or not lower <= value[key] <= upper:
            raise ValueError('Invalid translation ' + key)
        out[key] = value[key]
    if type(value['enabled']) is not bool:
        raise ValueError('Invalid translation enabled')
    out['enabled'] = value['enabled']
    if not isinstance(value['font'],str) or value['font'] not in PRESENTATION_FONTS:
        raise ValueError('Choose an available translation font.')
    if type(value['size']) is not int or value['size'] not in (50,75,100,125,150,200):
        raise ValueError('Choose an available translation size.')
    out.update(font=value['font'],size=value['size'])
    for key,maximum in (('background_opacity',100),('position_x',100),('position_y',80)):
        if type(value[key]) is not int or not 0<=value[key]<=maximum:raise ValueError('Invalid translation '+key+'.')
        out[key]=value[key]
    clear = value.get('clear_api_key', False)
    clear_all = value.get('clear_credentials', False)
    if type(clear) is not bool or type(clear_all) is not bool or ((clear or clear_all) and out['api_key']):
        raise ValueError('Enter new credentials or clear them, not both.')
    out['api_key'] = '' if clear or clear_all else out['api_key'] or old_key
    out['access_key_id'] = '' if clear_all else out['access_key_id'] or old_id
    if out['target_language']=='yue' and out['provider']!='qwen_mt':
        raise ValueError('Cantonese translation requires Qwen-MT.')
    if out['enabled']:
        if out['provider'] == 'qwen_mt':
            if not out['api_key']:raise ValueError('Enter a China (Beijing) DashScope API key before enabling Qwen-MT.')
        elif out['provider'] != 'aliyun' or not out['api_key'] or not out['access_key_id']:
            raise ValueError('Enable Alibaba translation only after providing both AccessKey ID and Secret.')
    return out


class TranslationConfig:
    def __init__(self, directory):
        self.path = Path(directory) / 'subtitle-translation.json'
        self.lock = threading.RLock()

    def _read(self):
        return json.loads(self.path.read_text()) if self.path.exists() else dict(
            revision=0, settings={**DEFAULT_TRANSLATION, **RUNTIME_DEFAULTS, 'api_key': ''})

    def private(self):
        with self.lock:
            data = self._read()
            return data['revision'], {**DEFAULT_TRANSLATION, **RUNTIME_DEFAULTS, **PRESENTATION_DEFAULTS, **data['settings']}

    def runtime_private(self):
        with self.lock:
            data=self._read()
            return data.get('service_revision',data['revision']), {**DEFAULT_TRANSLATION,**RUNTIME_DEFAULTS,**PRESENTATION_DEFAULTS,**data['settings']}

    def snapshot(self, can_edit=False):
        revision, saved = self.private()
        key, key_id = saved.pop('api_key', ''), saved.pop('access_key_id', '')
        available = saved['provider'] in CONNECTED_PROVIDERS
        credentials = bool(key) and (saved['provider'] == 'qwen_mt' or bool(key_id))
        needs_conversion = saved['provider']=='qwen_mt' or saved['target_language'] in ('zh-Hant','yue')
        active = available and saved['enabled'] and credentials and (not needs_conversion or OpenCC is not None)
        if active:
            message = ('Qwen-MT' if saved['provider']=='qwen_mt' else 'Alibaba') + ' ARIB / ATSC translation enabled. Reconnect playback after changing settings. Saving never calls the API.'
        elif not available:
            message = 'Choose Alibaba Cloud or Qwen-MT China to connect translation. Other saved provider types are not connected yet.'
        elif not credentials:
            message = ('Enter a China (Beijing) DashScope API key, then enable Qwen-MT.' if saved['provider']=='qwen_mt' else 'Enter both Alibaba AccessKey ID and Secret, then enable translation.') + ' Original subtitles remain available.'
        elif needs_conversion and OpenCC is None:
            message = 'Install requirements.txt or rebuild Docker to enable local Chinese script conversion.'
        else:
            message = 'Translation is disabled. Original subtitles remain available.'
        if not can_edit:
            saved = {name: saved[name] for name in PUBLIC_FIELDS}
        return dict(revision=revision, scope='server', settings=saved,
                    can_edit=can_edit, has_api_key=bool(key) if can_edit else None,
                    has_access_key_id=bool(key_id) if can_edit else None,
                    runtime_available=available, active=active, status='active' if active else 'setup_only',
                    message=message)

    def save(self, body):
        with self.lock:
            data = self._read()
            if type(body.get('revision')) is not int:
                raise ValueError('Reload translation settings before saving.')
            if body['revision'] != data['revision']:
                return None
            submitted=body.get('settings')
            if not isinstance(submitted,dict):raise ValueError('Translation settings must be an object.')
            previous = data['settings']
            same_provider = submitted.get('provider') == previous.get('provider','later')
            # No implicit credential reuse when changing services or workspace hosts.
            reuse = same_provider and (submitted.get('provider')!='qwen_mt' or qwen_endpoint(submitted.get('endpoint',''))==qwen_endpoint(previous.get('endpoint','')))
            settings = validate_translation({**presentation(previous),**submitted}, previous.get('api_key','') if reuse else '', previous.get('access_key_id','') if same_provider else '')
            old={**DEFAULT_TRANSLATION,**RUNTIME_DEFAULTS,**PRESENTATION_DEFAULTS,**data['settings']}
            service=lambda value:{k:v for k,v in value.items() if k not in PRESENTATION_DEFAULTS}
            runtime_revision=data.get('service_revision',data['revision']) if service(old)==service(settings) else data['revision']+1
            atomic_json(self.path, dict(revision=data['revision'] + 1, service_revision=runtime_revision, settings=settings))
            return self.snapshot(can_edit=True)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def signed_request(text, key_id, secret, date=None, nonce=None, source_language='ja'):
    """Alibaba ACS3-HMAC-SHA256, TranslateGeneral form parameters (no query)."""
    import uuid
    if source_language not in ('ja', 'en'):
        raise ValueError('Unsupported caption source language.')
    body = urlencode(dict(FormatType='text', SourceLanguage=source_language, TargetLanguage='zh',
                          SourceText=text, Scene='general')).encode('utf-8')
    digest = hashlib.sha256(body).hexdigest()
    headers = {'content-type': 'application/x-www-form-urlencoded',
               'host': 'mt.cn-hangzhou.aliyuncs.com', 'x-acs-action': 'TranslateGeneral',
               'x-acs-version': '2018-10-12', 'x-acs-date': date or datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
               'x-acs-signature-nonce': nonce or uuid.uuid4().hex, 'x-acs-content-sha256': digest}
    names = ';'.join(sorted(headers))
    canonical_headers = ''.join(k + ':' + headers[k].strip() + '\n' for k in sorted(headers))
    canonical = 'POST\n/\n\n' + canonical_headers + '\n' + names + '\n' + digest
    to_sign = 'ACS3-HMAC-SHA256\n' + hashlib.sha256(canonical.encode()).hexdigest()
    signature = hmac.new(secret.encode(), to_sign.encode(), hashlib.sha256).hexdigest()
    headers['Authorization'] = f'ACS3-HMAC-SHA256 Credential={key_id},SignedHeaders={names},Signature={signature}'
    return Request(ALI_ENDPOINT, data=body, headers=headers, method='POST')


class ProviderError(RuntimeError):
    """Only fixed descriptions and sanitized error codes can reach the UI."""
    pass


def provider_error(data, status, settings):
    code = str(data.get('Code', 'UnknownError')) if isinstance(data, dict) else 'InvalidResponse'
    if (not re.fullmatch(r'[A-Za-z0-9_.-]{1,80}', code)
            or any(value and value in code for value in (settings['api_key'], settings['access_key_id']))):
        code = 'UnknownError'
    prefix = f'Alibaba HTTP {status} / {code}. '
    if code == 'NoPermission' or code.startswith('Forbidden.RAM'):
        return ProviderError(prefix + 'Grant alimt:TranslateGeneral to the RAM user, then reconnect playback.')
    if code.startswith('InvalidAccessKeyId') or code.startswith('SignatureDoesNotMatch'):
        return ProviderError(prefix + 'Check the saved AccessKey ID and Secret.')
    return ProviderError(prefix + 'Check Alibaba service activation, permissions, balance and request limits.')


def aliyun_translate(text, settings):
    # Fixed HTTPS endpoint; neither credentials nor captions can follow redirects.
    request = signed_request(text, settings['access_key_id'], settings['api_key'],
                             source_language=settings.get('source_language', 'ja'))
    try:
        try:
            with build_opener(NoRedirect).open(request, timeout=settings['timeout_seconds']) as response:
                status, raw = response.status, response.read(65537)
        except HTTPError as exc:
            status, raw = exc.code, exc.read(65537)
        if len(raw) > 65536:
            raise ValueError()
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise ValueError()
        if status != 200 or str(data.get('Code')) != '200':
            raise provider_error(data, status, settings)
        payload = data.get('Data')
        if not isinstance(payload, dict) or not isinstance(payload.get('Translated'), str):
            raise ValueError()
        result = payload['Translated'].strip()
        if not result or len(result) > 10000:
            raise ValueError()
        return result
    except ProviderError:
        raise
    except TimeoutError:
        raise ProviderError('Alibaba request timed out; showing Japanese. Check the connection or increase request timeout.') from None
    except URLError:
        raise ProviderError('Alibaba connection failed; showing Japanese. Check server DNS, TLS certificates and network access.') from None
    except Exception:
        # Never return provider messages, bodies, headers, credentials or caption text.
        raise ProviderError('Alibaba returned an invalid response; showing Japanese. Check service settings.') from None


def qwen_translate(text, settings):
    try:
        source = settings.get('source_language','ja')
        if source not in ('ja','en'):raise ValueError()
        endpoint = qwen_endpoint(settings.get('endpoint',''))
        model = settings.get('model') or QWEN_MODEL
        if not re.fullmatch(r'qwen-mt-[a-z0-9][a-z0-9.-]{0,100}',model):raise ValueError()
        key = settings.get('api_key','')
        if not isinstance(key,str) or not key or any(ord(c)<32 or ord(c)==127 for c in key):raise ValueError()
        payload = {'model':model,'messages':[{'role':'user','content':text}],
                   'translation_options':{'source_lang':'Japanese' if source=='ja' else 'English','target_lang':'Cantonese' if settings.get('target_language')=='yue' else 'Chinese'},'stream':False}
        request = Request(endpoint,data=json.dumps(payload,ensure_ascii=False).encode('utf-8'),
                          headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'},method='POST')
        try:
            with build_opener(NoRedirect).open(request,timeout=settings['timeout_seconds']) as response:
                status, raw = response.status, response.read(65537)
        except HTTPError as error:
            try:status, raw = error.code, error.read(65537)
            finally:error.close()
        if status != 200:
            hint = 'Check the China DashScope API key and model access.' if status in (401,403) else 'Check quota, billing and request limits.' if status==429 else 'Check the Qwen-MT model and China endpoint.'
            raise ProviderError('Qwen-MT HTTP '+str(status)+'. '+hint)
        if len(raw)>65536:raise ValueError()
        data=json.loads(raw);choices=data.get('choices') if isinstance(data,dict) else None
        if not isinstance(choices,list) or len(choices)!=1 or not isinstance(choices[0],dict) or choices[0].get('finish_reason')!='stop':raise ValueError()
        message=choices[0].get('message');result=message.get('content') if isinstance(message,dict) else None
        if not isinstance(result,str) or not result.strip() or len(result)>10000:raise ValueError()
        return result.strip()
    except ProviderError:raise
    except TimeoutError:raise ProviderError('Qwen-MT request timed out; showing original captions. Check the connection or request timeout.') from None
    except URLError:raise ProviderError('Qwen-MT connection failed; showing original captions. Check DNS, TLS and China endpoint access.') from None
    except Exception:raise ProviderError('Qwen-MT returned an invalid response; showing original captions. Check service settings.') from None


def translate_caption(text,settings):
    if settings['provider']=='qwen_mt':return qwen_translate(text,settings)
    if settings['provider']=='aliyun':return aliyun_translate(text,settings)
    raise ProviderError('This translation provider is not connected.')


class TranslationRuntime:
    def __init__(self, config, provider=None):
        self.config, self.provider = config, provider or translate_caption
        self.path = config.path.with_name('subtitle-translation-usage.json')
        self.lock = threading.RLock()
        self.cache = OrderedDict()
        self.pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix='caption-translation')
        self.slots = threading.BoundedSemaphore(16)
        self.cooldown = 0
        self.converter = None
        self.converter_mode = None
        self.last_error = None
        self.last_latency_ms = None
        self.completed = 0

    def usage(self):
        with self.lock:
            month = datetime.now(timezone(timedelta(hours=8))).strftime('%Y-%m')
            data = json.loads(self.path.read_text()) if self.path.exists() else {}
            return data if data.get('month') == month else dict(month=month, characters=0, requests=0)

    def diagnostics(self):
        with self.lock:
            return dict(last_error=self.last_error, last_latency_ms=self.last_latency_ms, completed=self.completed)

    def submit(self, text, revision, source_language='ja'):
        current, settings = self.config.runtime_private()
        if current != revision or not settings['enabled'] or settings['provider'] not in CONNECTED_PROVIDERS:
            raise RuntimeError('Translation settings changed. Reconnect to apply them.')
        if not text or len(text) > 5000:
            raise RuntimeError('Caption is empty or too long.')
        if source_language not in ('ja', 'en'):
            raise ValueError('Unsupported caption source language.')
        key = (revision, source_language, text)
        settings = {**settings, 'source_language': source_language}
        with self.lock:
            cached = self.cache.get(key)
            if cached:
                self.cache.move_to_end(key)
                return cached
            if time.monotonic() < self.cooldown:
                raise ProviderError(self.last_error or 'Translation temporarily unavailable; showing Japanese.')
            if not self.slots.acquire(blocking=False):
                raise RuntimeError('Translation is busy or temporarily unavailable; showing Japanese.')
            try:
                usage = self.usage()
                if usage['characters'] + len(text) > settings['monthly_limit']:
                    raise RuntimeError('Monthly TaoHub translation limit reached; showing Japanese.')
                # Reserve before network I/O; failed attempts count conservatively.
                usage.update(characters=usage['characters'] + len(text), requests=usage['requests'] + 1)
                atomic_json(self.path, usage)
                future = self.pool.submit(self._translate, text, settings, revision)
                self.cache[key] = future
                while len(self.cache) > 512:
                    self.cache.popitem(last=False)
                future.add_done_callback(lambda f: self._done(key, f))
                return future
            except Exception:
                self.slots.release()
                raise

    def _translate(self, text, settings, revision):
        current, latest = self.config.runtime_private()
        if current != revision or not latest['enabled']:
            raise RuntimeError('Translation settings changed; reconnect playback.')
        started = time.monotonic()
        result = self.provider(text, settings)
        with self.lock:
            self.last_latency_ms = round((time.monotonic() - started) * 1000)
        conversion = 's2t' if settings['target_language'] in ('zh-Hant','yue') else 't2s' if settings['provider']=='qwen_mt' else None
        if conversion:
            if OpenCC is None:
                raise RuntimeError('OpenCC is not installed; showing Japanese.')
            with self.lock:
                if self.converter is None or self.converter_mode!=conversion:
                    self.converter = OpenCC(conversion)
                    self.converter_mode = conversion
                result = self.converter.convert(result)
        return result

    def _done(self, key, future):
        with self.lock:
            if future.cancelled() or future.exception():
                error = None if future.cancelled() else future.exception()
                self.last_error = str(error) if isinstance(error, ProviderError) else 'Translation unavailable; check service settings.'
                self.cache.pop(key, None)
                self.cooldown = time.monotonic() + 30
            else:
                self.last_error = None
                self.completed += 1
        self.slots.release()

    def close(self):
        self.pool.shutdown(wait=False, cancel_futures=True)


def ass_event(line):
    if not line.startswith('Dialogue: '):
        return None
    parts = line[len('Dialogue: '):].rstrip('\r\n').split(',', 9)
    if len(parts) != 10:
        return None
    def seconds(value):
        h, m, s = value.split(':')
        return int(h) * 3600 + int(m) * 60 + float(s)
    try:
        start, end = seconds(parts[1]), seconds(parts[2])
    except (ValueError, TypeError):
        return None
    text = re.sub(r'\{[^}]*\}', '', parts[9]).replace('\\N', '\n').replace('\\n', '\n').replace('\\h', ' ')
    text = ''.join(c for c in text if c in '\n\t' or ord(c) >= 32).replace('\u200b', '').strip()
    return dict(start=max(0, start), end=max(start + .04, min(end, start + 15)), japanese=text[:5000])


class CaptionSession:
    """Tail the ASS output of the SAME demuxer as video; no second TVH connection."""
    def __init__(self, path, runtime, revision, settings, source_language='ja'):
        self.path, self.runtime, self.revision, self.settings = Path(path) if path else None, runtime, revision, settings
        self.source_language = source_language
        self.lock = threading.RLock()
        self.events = []
        self.sequence = 0
        self.error = None
        self.closed = threading.Event()
        self.thread = threading.Thread(target=self._tail, daemon=True) if path else None
        if self.thread:
            self.thread.start()

    def accept(self, item):
        with self.lock:
            if self.closed.is_set():
                return
            if self.events:
                self.events[-1]['end'] = min(self.events[-1]['end'], item['start'])
            self.sequence += 1
            event = dict(id=self.sequence, **item, chinese='')
            self.events.append(event)
            self.events = [e for e in self.events[-256:] if e['end'] >= item['start'] - 90]
        if not event['japanese'] or self.runtime is None:
            return
        try:
            queued = time.monotonic()
            future = (self.runtime.submit(event['japanese'], self.revision) if self.source_language == 'ja'
                      else self.runtime.submit(event['japanese'], self.revision, self.source_language))
            def finish(f):
                with self.lock:
                    if self.closed.is_set():
                        return
                    try:
                        event['chinese'] = f.result()
                        event['translation_ms'] = round((time.monotonic() - queued) * 1000)
                        self.error = None
                    except Exception as exc:
                        self.error = str(exc) if isinstance(exc, ProviderError) else 'Translation unavailable; showing original subtitles. Check service settings or monthly limit.'
            future.add_done_callback(finish)
        except Exception as exc:
            with self.lock:
                self.error = str(exc)

    def _tail(self):
        offset, pending = 0, ''
        while not self.closed.wait(.15):
            try:
                with self.path.open(encoding='utf-8') as file:
                    file.seek(offset)
                    block = file.read(65536)
                    offset = file.tell()
                pending += block
                lines = pending.split('\n')
                pending = lines.pop()[-32768:]
                for line in lines:
                    event = ass_event(line)
                    if event is not None:
                        self.accept(event)
            except (OSError, UnicodeError):
                continue

    def snapshot(self):
        with self.lock:
            return dict(events=copy.deepcopy(self.events), layout=self.settings['layout'],
                        language=self.settings['target_language'], source_language=self.source_language,
                        translated=self.runtime is not None, translation_style=presentation(self.settings), error=self.error)

    def close(self):
        self.closed.set()
        if self.thread:
            self.thread.join(timeout=1)
