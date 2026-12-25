"""Local access control, playback policy and account preferences (stdlib only)."""
import base64
import copy
import hashlib
import hmac
import ipaddress
import json
import os
from pathlib import Path
import re
import secrets
import tempfile
import threading
import time

UI_LANGUAGES = ('en', 'zh-Hant', 'ja')
DEFAULT_INTERFACE = dict(revision=0, global_default='en', new_user_default='default', all_users='default')


def session_cookie_value(header, name):
    """Read only our hex token; unrelated applications may send non-RFC cookies."""
    if not isinstance(header, str) or len(header) > 65536:
        return ''
    values = set()
    present = False
    for item in header.split(';'):
        key, sep, value = item.strip().partition('=')
        if not sep or key != name:
            continue
        present = True
        if len(value) >= 2 and value[0] == value[-1] == '"':
            value = value[1:-1]
        if not re.fullmatch(r'(?:[0-9a-f]{64}|loggedout)', value):
            return ''
        values.add(value)
    return next(iter(values)) if len(values) == 1 else '' if present else None


def ui_language(value, inherit=True):
    if not isinstance(value, str) or value not in ((*UI_LANGUAGES, 'default') if inherit else UI_LANGUAGES):
        raise ValueError('Choose English, Traditional Chinese or Japanese.')
    return value


DEFAULT_LIMITS = dict(max_bitrate_kbps=40000, max_height=2160, max_fps=60,
                      max_sessions=3, codecs=['h264', 'h265'])


def atomic_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix='.' + path.stem, dir=path.parent)
    try:
        with os.fdopen(fd, 'w') as handle:
            json.dump(data, handle, ensure_ascii=False)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def password_hash(password):
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac('sha256', password.encode(), salt, 600000)
    return 'pbkdf2_sha256$600000$' + salt.hex() + '$' + digest.hex()


def password_matches(password, encoded):
    try:
        algorithm, count, salt, expected = encoded.split('$')
        if algorithm != 'pbkdf2_sha256' or int(count) != 600000:
            return False
        actual = hashlib.pbkdf2_hmac('sha256', password.encode(), bytes.fromhex(salt), int(count))
        return hmac.compare_digest(actual.hex(), expected)
    except (ValueError, TypeError):
        return False


def limits(value):
    if not isinstance(value, dict):
        raise ValueError('Playback limits must be an object.')
    result = {}
    for key, low, high in [('max_bitrate_kbps', 500, 40000), ('max_height', 144, 4320),
                           ('max_fps', 1, 120), ('max_sessions', 1, 32)]:
        number = value.get(key, DEFAULT_LIMITS[key])
        if type(number) is not int or not low <= number <= high:
            raise ValueError(f'Invalid {key}: enter {low} to {high}.')
        result[key] = number
    codecs = value.get('codecs', DEFAULT_LIMITS['codecs'])
    if not isinstance(codecs, list) or not codecs or any(c not in ('h264', 'h265') for c in codecs):
        raise ValueError('Allow at least one of H.264 and H.265.')
    result['codecs'] = sorted(set(codecs))
    return result


def default_channel_access():
    return dict(mode='all', scope=None, tags=[], channels=[], excluded=[])


def channel_access(value):
    """Validate persisted allow rules; explicit channel exclusions always win."""
    if not isinstance(value, dict) or value.get('mode') not in ('all', 'selected'):
        raise ValueError('Choose All channels or Selected tags and channels.')
    result = dict(mode=value['mode'], scope=value.get('scope'))
    if result['scope'] is not None and (not isinstance(result['scope'], str)
            or not re.fullmatch(r'[a-f0-9]{64}', result['scope'])):
        raise ValueError('Invalid Tvheadend scope in channel permissions.')
    for key, maximum in [('tags', 1000), ('channels', 10000), ('excluded', 10000)]:
        values = value.get(key, [])
        if not isinstance(values, list) or len(values) > maximum:
            raise ValueError('Too many channel permissions.')
        for item in values:
            if (not isinstance(item, str) or not item or len(item) > 128
                    or any(ord(c) < 32 for c in item)
                    or (key != 'tags' and not re.fullmatch(r'[a-f0-9]{32}', item))):
                raise ValueError('Invalid channel or tag ID in permissions.')
        result[key] = sorted(set(values))
    if channel_access_restricted(result) and result['scope'] is None:
        raise ValueError('Select a Tvheadend connection before restricting channels.')
    return result


def channel_access_restricted(rule):
    return rule.get('mode', 'all') != 'all' or bool(rule.get('excluded'))


def channel_allowed(rule, channel, scope):
    if not channel_access_restricted(rule):
        return True
    if rule.get('scope') != scope or channel['id'] in rule.get('excluded', []):
        return False
    return (rule['mode'] == 'all' or channel['id'] in rule.get('channels', [])
            or bool(set(channel.get('tags', [])) & set(rule.get('tags', []))))


def filter_channels(rule, items, scope):
    if not channel_access_restricted(rule):
        return list(items)
    if rule.get('scope') != scope:
        return []
    excluded, granted, tags = set(rule['excluded']), set(rule['channels']), set(rule['tags'])
    return [c for c in items if c['id'] not in excluded and
            (rule['mode'] == 'all' or c['id'] in granted or tags.intersection(c.get('tags', [])))]


def normalize_ip(value):
    address = ipaddress.ip_address(value)
    return address.ipv4_mapped or address if isinstance(address, ipaddress.IPv6Address) else address


def inside(value, networks):
    try:
        address = normalize_ip(value)
        return any(address in ipaddress.ip_network(n) for n in networks)
    except ValueError:
        return False


def client_address(peer, forwarded, proxies):
    peer = str(normalize_ip(peer))
    if not inside(peer, proxies) or not forwarded:
        return peer
    hops = [str(normalize_ip(part.strip())) for part in forwarded.split(',')]
    hops.append(peer)
    while len(hops) > 1 and inside(hops[-1], proxies):
        hops.pop()
    return hops[-1]


def validate_preferences(data):
    if not isinstance(data, dict):
        raise ValueError('Playback preferences must be an object.')
    out = {}
    choices = {'mode': ('cpu', 'vaapi', 'copy'), 'codec': ('h264', 'h265', 'audio'),
               'compatibility': ('standard', 'hq', 'ios', 'sd_smooth', 'sd_low', 'oneseg'),
               'subtitle_translation': ('default', 'off', 'bilingual'),
               'deinterlacer': ('bwdif', 'yadif', 'bob', 'vaapi_bob'),
               'frame_rate': ('auto', '25', '30', '50', '60', '30000/1001', '60000/1001')}
    for key, allowed in choices.items():
        if key in data:
            if data[key] not in allowed:
                raise ValueError('Invalid saved ' + key)
            out[key] = data[key]
    for key, low, high in [('audio_bitrate_kbps', 32, 256), ('bitrate_kbps', 500, 40000), ('max_height', 0, 4320), ('audio', 0, 7), ('subtitle', 0, 31)]:
        if key in data:
            if key == 'subtitle' and (data[key] is None or data[key] == 'default'):
                out[key] = data[key]
                continue
            if type(data[key]) is not int or not low <= data[key] <= high:
                raise ValueError('Invalid saved ' + key)
            out[key] = data[key]
    return out


DEFAULT_PLAYBACK = dict(subtitle_mode='off', subtitle_language='any', deinterlacer='bwdif')

# Server policy supplies inherited values; per-channel preferences remain overrides.
ENCODER_PRESETS = ('ultrafast', 'superfast', 'veryfast', 'faster', 'fast', 'medium')
ENCODER_DEFAULTS = dict(cpu_preset='auto', vaapi_quality=-1)
DEFAULT_TRANSCODING = dict(mode='vaapi', deinterlacer='vaapi_bob', codec='h264',
                           bitrate_kbps=8000, max_height=0, frame_rate='auto',
                           compatibility='auto', subtitle_mode='auto', subtitle_language='any',
                           **ENCODER_DEFAULTS)


def validate_transcoding(data):
    if not isinstance(data, dict) or set(data) not in (set(DEFAULT_TRANSCODING), set(DEFAULT_TRANSCODING)-set(ENCODER_DEFAULTS)):
        raise ValueError('Provide all global transcoding settings.')
    data = {**ENCODER_DEFAULTS, **data}
    choices = dict(mode=('auto', 'cpu', 'vaapi'),
                   deinterlacer=('auto', 'bwdif', 'yadif', 'bob', 'vaapi_bob'),
                   codec=('h264', 'h265'), compatibility=('auto', 'standard', 'hq', 'ios', 'sd_smooth', 'sd_low', 'oneseg'),
                   frame_rate=('auto', '25', '30', '50', '60', '30000/1001', '60000/1001'),
                   subtitle_mode=('auto', 'off'), subtitle_language=('any', 'chi', 'jpn', 'eng'),
                   cpu_preset=('auto', *ENCODER_PRESETS))
    for key, allowed in choices.items():
        if data[key] not in allowed:
            raise ValueError('Invalid global ' + key)
    if type(data['bitrate_kbps']) is not int or not 500 <= data['bitrate_kbps'] <= 40000:
        raise ValueError('Global bitrate must be between 500 and 40000 kbps.')
    if type(data['max_height']) is not int or data['max_height'] not in (0, 360, 480, 576, 720, 1080, 1440, 2160):
        raise ValueError('Invalid global maximum resolution.')
    if data['mode'] == 'cpu' and data['deinterlacer'] == 'vaapi_bob':
        raise ValueError('Intel GPU bob requires Auto or Intel GPU processing.')
    if type(data['vaapi_quality']) is not int or data['vaapi_quality'] not in (-1, 1, 2, 3, 4, 5, 6, 7):
        raise ValueError('Intel encoding quality must be Auto or a level from 1 to 7.')
    return dict(data)


def validate_defaults(data):
    if not isinstance(data, dict):
        raise ValueError('Playback defaults must be an object.')
    choices = dict(subtitle_mode=('off', 'auto'), subtitle_language=('any', 'chi', 'jpn', 'eng'),
                   deinterlacer=('bwdif', 'yadif', 'bob', 'vaapi_bob'))
    out = {}
    for key, allowed in choices.items():
        value = data.get(key, DEFAULT_PLAYBACK[key])
        if value not in allowed:
            raise ValueError('Invalid default ' + key)
        out[key] = value
    return out


class Access:
    def __init__(self, directory):
        self.path = Path(directory) / 'access.json'
        self.preferences_path = Path(directory) / 'playback-preferences.json'
        self.defaults_path = Path(directory) / 'playback-defaults.json'
        self.transcoding_path = Path(directory) / 'transcoding-defaults.json'
        self.lock = threading.RLock()
        self.config = json.loads(self.path.read_text()) if self.path.exists() else dict(
            version=1, revision=0, enabled=False, trusted_cidrs=[], proxy_cidrs=[],
            guest_limits=copy.deepcopy(DEFAULT_LIMITS), accounts=[])
        if 'guest_channel_access' in self.config:
            self.config['guest_channel_access'] = channel_access(self.config['guest_channel_access'])
        for account in self.config['accounts']:
            if 'channel_access' in account:
                account['channel_access'] = channel_access(account['channel_access'])
        self.sessions, self.cache, self.failures = {}, {}, {}
        self.remembered_path = Path(directory) / 'remembered-sessions.json'
        self.remembered = json.loads(self.remembered_path.read_text()) if self.remembered_path.exists() else {}

    def snapshot(self):
        with self.lock:
            data = copy.deepcopy(self.config)
            data.setdefault('guest_channel_access', default_channel_access())
            for account in data['accounts']:
                account['has_password'] = bool(account.pop('password_hash', ''))
                account.setdefault('channel_access', default_channel_access())
            return data

    def save(self, body):
        with self.lock:
            if body.get('revision') != self.config['revision']:
                return None
            if type(body.get('enabled')) is not bool:
                raise ValueError('Choose whether authentication is enabled.')
            candidate = dict(version=1, revision=self.config['revision'] + 1, enabled=body['enabled'])
            for key in ('trusted_cidrs', 'proxy_cidrs'):
                raw = body.get(key, [])
                if not isinstance(raw, list) or len(raw) > 128:
                    raise ValueError('Enter at most 128 IP networks.')
                if any(not isinstance(c, str) for c in raw):
                    raise ValueError('IP networks must be text.')
                candidate[key] = [str(ipaddress.ip_network(c.strip(), strict=False)) for c in raw if c.strip()]
            candidate['guest_limits'] = limits(body.get('guest_limits', {}))
            candidate['guest_channel_access'] = channel_access(body.get('guest_channel_access', self.config.get('guest_channel_access', default_channel_access())))
            existing = {a['username']: a for a in self.config['accounts']}
            raw = body.get('accounts')
            if not isinstance(raw, list) or len(raw) > 100:
                raise ValueError('Enter at most 100 accounts.')
            accounts, names = [], set()
            for value in raw:
                if not isinstance(value, dict):
                    raise ValueError('Each account must be an object.')
                name = value.get('username', '')
                if not isinstance(name, str) or not re.fullmatch(r'[A-Za-z0-9_.@-]{1,64}', name) or name in names:
                    raise ValueError('Use a unique account name: letters, numbers, _, ., @ or - (up to 64).')
                names.add(name)
                role = value.get('role', 'viewer')
                if role not in ('admin', 'viewer') or type(value.get('enabled', True)) is not bool:
                    raise ValueError('Invalid account role or enabled state.')
                password = value.get('password', '')
                if not isinstance(password, str) or len(password) > 256 or (password and len(password) < 8):
                    raise ValueError('New passwords must contain 8 to 256 characters.')
                encoded = password_hash(password) if password else existing.get(name, {}).get('password_hash')
                if not encoded:
                    raise ValueError('Set a password for every new account.')
                accounts.append(dict(username=name, role=role, enabled=value.get('enabled', True),
                                     password_hash=encoded, limits=limits(value.get('limits', {})),
                                     interface_language=ui_language(existing.get(name, {}).get('interface_language',
                                         self.config.get('interface_language', DEFAULT_INTERFACE)['new_user_default'] if name not in existing else 'default')),
                                     channel_access=channel_access(value.get('channel_access', existing.get(name, {}).get('channel_access', default_channel_access())))))
            if candidate['enabled'] and not any(a['enabled'] and a['role'] == 'admin' for a in accounts):
                raise ValueError('Keep at least one enabled administrator before enabling authentication.')
            candidate['interface_language'] = copy.deepcopy(self.config.get('interface_language', DEFAULT_INTERFACE))
            candidate['accounts'] = accounts
            atomic_json(self.path, candidate)
            self.config = candidate
            self.sessions.clear()
            self.remembered.clear()
            atomic_json(self.remembered_path, self.remembered)
            self.cache.clear()
            return self.snapshot()

    def authenticate(self, authorization, cookie, ip, explicit=False):
        with self.lock:
            now = time.monotonic()
            for token in list(self.sessions):
                if self.sessions[token]['expires'] < now:
                    del self.sessions[token]
            principal = None
            key = hashlib.sha256(cookie.encode()).hexdigest() if cookie else ''
            session = self.sessions.get(key)
            remembered = self.remembered.get(key)
            if remembered and not explicit:
                account = self.account(remembered['username'])
                if (remembered['expires'] > time.time() and account and
                        hmac.compare_digest(remembered['credential'], hashlib.sha256(account['password_hash'].encode()).hexdigest())):
                    principal = account
            if session and not explicit:
                principal = self.account(session['username'])
            # An explicit sign-in cookie outranks browser-cached HTTP Basic credentials.
            # /api/login still validates its supplied identity to allow deliberate switching.
            if authorization and (explicit or (principal is None and cookie != 'loggedout')):
                if len(authorization) > 2048:
                    return None
                cache_key = hashlib.sha256(authorization.encode()).hexdigest()
                cached = self.cache.get(cache_key)
                if cached and cached[0] > now:
                    principal = self.account(cached[1])
                else:
                    recent = [t for t in self.failures.get(ip, []) if t > now - 300]
                    if len(recent) >= 20:
                        return None
                    try:
                        kind, encoded = authorization.split(' ', 1)
                        if kind.lower() != 'basic':
                            raise ValueError()
                        name, password = base64.b64decode(encoded, validate=True).decode('utf-8').split(':', 1)
                        account = self.account(name)
                        if not account or not password_matches(password, account['password_hash']):
                            raise ValueError()
                    except (ValueError, UnicodeError):
                        if len(self.failures) > 2048:
                            self.failures.clear()
                        self.failures[ip] = recent + [now]
                        return None
                    principal = account
                    if len(self.cache) > 512:
                        self.cache.clear()
                    self.cache[cache_key] = (now + 60, name)
                    self.failures.pop(ip, None)
            if principal:
                return dict(username=principal['username'], role=principal['role'],
                            owner='account:' + principal['username'], revision=self.config['revision'], limits=copy.deepcopy(principal['limits']),
                            channel_access=copy.deepcopy(principal.get('channel_access', default_channel_access())))
            if explicit:
                return None
            if not self.config['enabled']:
                return dict(username=None, role='admin', owner='open:' + ip, revision=self.config['revision'], limits=copy.deepcopy(DEFAULT_LIMITS), channel_access=default_channel_access())
            if inside(ip, self.config['trusted_cidrs']):
                return dict(username=None, role='viewer', owner='guest:' + ip, revision=self.config['revision'], limits=copy.deepcopy(self.config['guest_limits']),
                            channel_access=copy.deepcopy(self.config.get('guest_channel_access', default_channel_access())))
            return None

    def account(self, username):
        return next((a for a in self.config['accounts'] if a['username'] == username and a['enabled']), None)

    def login(self, principal, remember=False):
        with self.lock:
            if len(self.sessions) >= 2048:
                self.sessions.pop(next(iter(self.sessions)))
            token = secrets.token_hex(32)
            key = hashlib.sha256(token.encode()).hexdigest()
            if remember:
                self.remembered = {k:v for k,v in self.remembered.items() if v['expires'] > time.time()}
                while len(self.remembered) >= 2048:
                    self.remembered.pop(next(iter(self.remembered)))
                self.remembered[key] = dict(username=principal['username'], expires=time.time()+30*86400,
                    credential=hashlib.sha256(self.account(principal['username'])['password_hash'].encode()).hexdigest())
                atomic_json(self.remembered_path, self.remembered)
            else:
                self.sessions[key] = dict(username=principal['username'], expires=time.monotonic() + 43200)
            return token

    def logout(self, cookie):
        with self.lock:
            key = hashlib.sha256(cookie.encode()).hexdigest()
            self.sessions.pop(key, None)
            if self.remembered.pop(key, None) is not None:
                atomic_json(self.remembered_path, self.remembered)

    def preferences(self, username, scope, channel, body=None):
        with self.lock:
            data = json.loads(self.preferences_path.read_text()) if self.preferences_path.exists() else {}
            key = username + ':' + scope
            if body is not None:
                value = validate_preferences(body)
                data.setdefault(key, {})[channel] = value
                atomic_json(self.preferences_path, data)
                return value
            return data.get(key, {}).get(channel, {})


    def playback_defaults(self, username, body=None):
        with self.lock:
            data = json.loads(self.defaults_path.read_text()) if self.defaults_path.exists() else {}
            if body is not None:
                value = validate_defaults(body)
                data[username] = value
                atomic_json(self.defaults_path, data)
                return value
            return {**DEFAULT_PLAYBACK, **data.get(username, {})}

    def interface_language(self, username=None, body=None, policy=False):
        """Language changes never alter authentication revision, ACLs or sessions."""
        with self.lock:
            settings = {**DEFAULT_INTERFACE, **self.config.get('interface_language', {})}
            account = self.account(username) if username else None
            if body is not None:
                candidate = copy.deepcopy(self.config)
                if policy:
                    if (set(body) != {'revision', 'global_default', 'new_user_default', 'all_users'}
                            or type(body['revision']) is not int):
                        raise ValueError('Provide all interface language settings.')
                    if body['revision'] != settings['revision']:
                        return None
                    settings = dict(revision=settings['revision'] + 1,
                        global_default=ui_language(body['global_default'], False),
                        new_user_default=ui_language(body['new_user_default']),
                        all_users=ui_language(body['all_users']))
                else:
                    if not account or set(body) != {'language'}:
                        raise ValueError('Choose a language for your own account.')
                    language = ui_language(body['language'])
                    if settings['all_users'] != 'default':
                        raise ValueError('Your administrator has set the language for all users.')
                    target = next(a for a in candidate['accounts'] if a['username'] == username)
                    target['interface_language'] = language
                candidate['interface_language'] = settings
                atomic_json(self.path, candidate)
                self.config = candidate
                account = self.account(username) if username else None
            preference = account.get('interface_language', 'default') if account else 'default'
            effective = settings['all_users'] if settings['all_users'] != 'default' else (
                preference if preference != 'default' else settings['global_default'])
            return dict(**settings, preference=preference, effective=effective,
                        account=bool(account))

    def transcoding_defaults(self, body=None):
        with self.lock:
            data = json.loads(self.transcoding_path.read_text()) if self.transcoding_path.exists() else dict(revision=0, settings=dict(DEFAULT_TRANSCODING))
            data['settings'] = validate_transcoding(data['settings'])
            if body is not None:
                if type(body.get('revision')) is not int:
                    raise ValueError('Reload global settings before saving.')
                if body['revision'] != data['revision']:
                    return None
                submitted = body.get('settings')
                if isinstance(submitted, dict) and set(submitted) == set(DEFAULT_TRANSCODING)-set(ENCODER_DEFAULTS):
                    submitted = {**{k: data['settings'][k] for k in ENCODER_DEFAULTS}, **submitted}
                data = dict(revision=data['revision'] + 1, settings=validate_transcoding(submitted))
                atomic_json(self.transcoding_path, data)
            return copy.deepcopy(data)
