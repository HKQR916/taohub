"""Linux IANA timezone validation, auto-DST conversion, and revisioned settings."""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
import threading
import time
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError, available_timezones
from access import atomic_json

DEFAULT_TIMEZONE = 'Asia/Hong_Kong'
CANONICAL_PREFIXES = (
    'Africa/',
    'America/',
    'Antarctica/',
    'Arctic/',
    'Asia/',
    'Atlantic/',
    'Australia/',
    'Europe/',
    'Indian/',
    'Pacific/',
)
_LOCAL_DT_RE = re.compile(r'^(\d{4}-\d{2}-\d{2})T(\d{2}:\d{2})(?::(\d{2}))?$')


_CACHE_LOCK = threading.Lock()
_AVAILABLE_CACHE = None
_LIST_CACHE = (None, None)


def _available():
    global _AVAILABLE_CACHE
    if _AVAILABLE_CACHE is None:
        with _CACHE_LOCK:
            if _AVAILABLE_CACHE is None:
                _AVAILABLE_CACHE = frozenset(available_timezones())
    return _AVAILABLE_CACHE


def validate_timezone(value, allow_default=False):
    if allow_default and value == 'default':
        return 'default'
    if not isinstance(value, str) or not 1 <= len(value) <= 64:
        raise ValueError('Choose a valid Linux IANA timezone.')
    if value not in _available():
        raise ValueError('Choose a valid Linux IANA timezone.')
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError, KeyError) as exc:
        raise ValueError('Choose a valid Linux IANA timezone.') from exc
    return value


def format_offset(td):
    total_minutes = int(round((td or timedelta(0)).total_seconds() / 60))
    sign = '+' if total_minutes >= 0 else '-'
    abs_min = abs(total_minutes)
    hours, minutes = divmod(abs_min, 60)
    return f'UTC{sign}{hours:02d}:{minutes:02d}'


def zone_info(tz_name, now=None):
    name = validate_timezone(tz_name)
    ts = time.time() if now is None else now
    dt = datetime.fromtimestamp(ts, tz=ZoneInfo(name))
    offset_td = dt.utcoffset() or timedelta(0)
    offset_minutes = int(round(offset_td.total_seconds() / 60))
    dst_td = dt.dst() or timedelta(0)
    return {
        'id': name,
        'offset': format_offset(offset_td),
        'offset_minutes': offset_minutes,
        'abbr': dt.tzname() or format_offset(offset_td),
        'dst': bool(dst_td.total_seconds()),
    }


def list_timezones(now=None):
    global _LIST_CACHE
    ts = time.time() if now is None else now
    bucket = int(ts // 60)
    if now is None:
        with _CACHE_LOCK:
            if _LIST_CACHE[0] == bucket and _LIST_CACHE[1] is not None:
                return _LIST_CACHE[1]
    avail = _available()
    names = []
    if 'UTC' in avail:
        names.append('UTC')
    names.extend(sorted(z for z in avail if z.startswith(CANONICAL_PREFIXES)))
    result = []
    for name in names:
        try:
            result.append(zone_info(name, ts))
        except (ZoneInfoNotFoundError, ValueError, KeyError):
            continue
    if now is None:
        with _CACHE_LOCK:
            _LIST_CACHE = (bucket, result)
    return result


def local_to_epoch(local_str, tz_name):
    name = validate_timezone(tz_name)
    if not isinstance(local_str, str):
        raise ValueError('Enter a valid recording date and time.')
    match = _LOCAL_DT_RE.match(local_str.strip())
    if not match:
        raise ValueError('Enter a valid recording date and time.')
    date_part, hm_part, sec_part = match.groups()
    iso = f'{date_part}T{hm_part}:{sec_part or "00"}'
    try:
        naive = datetime.fromisoformat(iso)
    except ValueError as exc:
        raise ValueError('Enter a valid recording date and time.') from exc
    aware = naive.replace(tzinfo=ZoneInfo(name))
    return int(aware.timestamp())


def convert_rule_times(start_min, stop_min, start_window_min, weekdays, from_tz, to_tz, ref_epoch=None):
    src_tz = validate_timezone(from_tz)
    dst_tz = validate_timezone(to_tz)
    if src_tz == dst_tz:
        return start_min, stop_min, start_window_min, weekdays, 0
    ts = time.time() if ref_epoch is None else ref_epoch
    src_off = int(round((datetime.fromtimestamp(ts, tz=ZoneInfo(src_tz)).utcoffset() or timedelta(0)).total_seconds() / 60))
    dst_off = int(round((datetime.fromtimestamp(ts, tz=ZoneInfo(dst_tz)).utcoffset() or timedelta(0)).total_seconds() / 60))
    delta_min = dst_off - src_off

    def shift(value):
        if type(value) is not int or value < 0:
            return value
        return (value + delta_min) % 1440

    anchor = None
    for candidate in (start_min, start_window_min, stop_min):
        if type(candidate) is int and candidate >= 0:
            anchor = candidate
            break
    day_shift = (anchor + delta_min) // 1440 if anchor is not None else 0

    new_weekdays = weekdays
    if isinstance(weekdays, list) and day_shift != 0:
        shifted = {((d - 1 + day_shift) % 7) + 1 for d in weekdays if type(d) is int and 1 <= d <= 7}
        new_weekdays = sorted(shifted)

    return shift(start_min), shift(stop_min), shift(start_window_min), new_weekdays, day_shift


class TimezoneSettings:
    def __init__(self, directory):
        self.path = Path(directory) / 'timezone.json'
        self.lock = threading.RLock()

    def _default_doc(self):
        return {
            'revision': 0,
            'default_timezone': DEFAULT_TIMEZONE,
            'server_timezone': DEFAULT_TIMEZONE,
            'accounts': {},
        }

    def read(self):
        if not self.path.exists():
            return self._default_doc()
        raw = json.loads(self.path.read_text())
        if not isinstance(raw, dict):
            return self._default_doc()
        doc = self._default_doc()
        doc.update(raw)
        if type(doc.get('revision')) is not int:
            doc['revision'] = 0
        try:
            doc['default_timezone'] = validate_timezone(doc.get('default_timezone'))
        except ValueError:
            doc['default_timezone'] = DEFAULT_TIMEZONE
        try:
            doc['server_timezone'] = validate_timezone(doc.get('server_timezone'))
        except ValueError:
            doc['server_timezone'] = DEFAULT_TIMEZONE
        if not isinstance(doc.get('accounts'), dict):
            doc['accounts'] = {}
        return doc

    def snapshot(self, username=None, can_edit=False, include_list=True):
        with self.lock:
            d = self.read()
            pref = d['accounts'].get(username, 'default') if username else 'default'
            try:
                pref = validate_timezone(pref, allow_default=True)
            except ValueError:
                pref = 'default'
            effective = d['default_timezone'] if pref == 'default' else pref
            now = time.time()
            result = {
                'revision': d['revision'],
                'default_timezone': d['default_timezone'],
                'server_timezone': d['server_timezone'],
                'preference': pref,
                'effective': effective,
                'account': bool(username),
                'can_edit': bool(can_edit),
                'info': zone_info(effective, now),
                'server_info': zone_info(d['server_timezone'], now),
            }
            if include_list:
                result['timezones'] = list_timezones(now)
            return result

    def save(self, body, username=None, defaults=False, active_accounts=()):
        if not isinstance(body, dict):
            raise ValueError('Invalid timezone settings payload.')
        with self.lock:
            d = self.read()
            if defaults:
                if type(body.get('revision')) is not int:
                    raise ValueError('Reload timezone settings before saving.')
                if body['revision'] != d['revision']:
                    return None
                new_default = validate_timezone(body.get('default_timezone'))
                new_server = validate_timezone(body.get('server_timezone', d['server_timezone']))
                d['default_timezone'] = new_default
                d['server_timezone'] = new_server
            else:
                if not isinstance(username, str) or not username or len(username) > 64:
                    raise ValueError('Sign in to save account timezone.')
                tz = validate_timezone(body.get('timezone'), allow_default=True)
                d['accounts'] = {k: v for k, v in d['accounts'].items() if k in active_accounts}
                if tz == 'default':
                    d['accounts'].pop(username, None)
                else:
                    if username not in d['accounts'] and len(d['accounts']) >= 2048:
                        raise ValueError('Too many saved timezone preferences.')
                    d['accounts'][username] = tz
            d['revision'] += 1
            atomic_json(self.path, d)
            return self.snapshot(username, defaults)
