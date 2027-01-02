"""Read-only, admin-only Tvheadend status monitor. Never leaks credentials or upstream URLs."""
import time
from urllib.error import HTTPError, URLError

MAX_ENTRIES = 500
MAX_CAPS = 64
MAX_STR = 240
SCALE_NONE = 0
SCALE_RELATIVE = 1
SCALE_DECIBEL = 2


def _clean_str(value, limit=MAX_STR):
    if value is None:
        return ''
    text = str(value).replace('\r', ' ').replace('\n', ' ').strip()
    return text[:limit]


def _safe_int(value, default=0, minimum=None):
    if isinstance(value, bool):
        return default
    try:
        num = int(value)
    except (TypeError, ValueError, OverflowError):
        return default
    if minimum is not None and num < minimum:
        return minimum
    return num


def format_signal(value, scale, is_snr=False):
    """Normalize Tvheadend signal/SNR reading into (percent_or_none, display_text)."""
    scale_int = _safe_int(scale, SCALE_NONE)
    if scale_int == SCALE_RELATIVE:
        raw = _safe_int(value, 0, minimum=0)
        pct = max(0, min(100, round(raw * 100 / 65535)))
        return pct, f'{pct}%'
    if scale_int == SCALE_DECIBEL:
        raw = _safe_int(value, 0)
        if raw == 0:
            return None, ''
        db = raw * 0.001
        if is_snr:
            pct = max(0, min(100, round(db / 40.0 * 100)))
            return pct, f'{db:.1f} dB'
        pct = max(0, min(100, round((db + 100.0) / 80.0 * 100)))
        return pct, f'{db:.1f} dBm'
    return None, ''


def _fetch_json(app, conn, path):
    try:
        data = app.tvh_json(path, connection=conn)
    except HTTPError as exc:
        code = _safe_int(getattr(exc, 'code', 0), 0)
        if code in (401, 403):
            return None, f'Tvheadend denied Status access (HTTP {code}). Enable Admin / Status permission for this Tvheadend account.', True
        return None, f'Tvheadend returned HTTP {code}.', False
    except (URLError, TimeoutError, OSError):
        return None, 'Could not reach Tvheadend.', False
    except ValueError:
        return None, 'Invalid Tvheadend status response.', False
    if not isinstance(data, dict):
        return None, 'Invalid Tvheadend status response.', False
    return data, None, False


def normalize_serverinfo(data):
    if not isinstance(data, dict):
        return None
    caps_raw = data.get('capabilities')
    caps = []
    if isinstance(caps_raw, list):
        for item in caps_raw[:MAX_CAPS]:
            cleaned = _clean_str(item, 64)
            if cleaned:
                caps.append(cleaned)
    return {
        'name': _clean_str(data.get('name') or 'Tvheadend', 120),
        'sw_version': _clean_str(data.get('sw_version'), 120),
        'api_version': _safe_int(data.get('api_version'), 0, minimum=0),
        'build_timestamp': _clean_str(data.get('build_timestamp'), 64),
        'capabilities': caps,
    }


def normalize_inputs(entries):
    if not isinstance(entries, list):
        return []
    rows = []
    for item in entries[:MAX_ENTRIES]:
        if not isinstance(item, dict):
            continue
        subs = _safe_int(item.get('subs'), 0, minimum=0)
        stream = _clean_str(item.get('stream'))
        bps = _safe_int(item.get('bps'), 0, minimum=0)
        active = bool(subs > 0 or stream or bps > 0)
        sig_scale = _safe_int(item.get('signal_scale'), SCALE_NONE)
        snr_scale = _safe_int(item.get('snr_scale'), SCALE_NONE)
        sig_pct, sig_text = format_signal(item.get('signal'), sig_scale, is_snr=False)
        snr_pct, snr_text = format_signal(item.get('snr'), snr_scale, is_snr=True)
        pids = item.get('pids')
        pid_count = len(pids) if isinstance(pids, list) else 0
        rows.append({
            'uuid': _clean_str(item.get('uuid'), 64),
            'input': _clean_str(item.get('input')),
            'stream': stream,
            'subs': subs,
            'weight': _safe_int(item.get('weight'), 0, minimum=0),
            'bps': bps,
            'active': active,
            'signal_raw': _safe_int(item.get('signal'), 0),
            'signal_scale': sig_scale,
            'signal_pct': sig_pct,
            'signal_text': sig_text,
            'snr_raw': _safe_int(item.get('snr'), 0),
            'snr_scale': snr_scale,
            'snr_pct': snr_pct,
            'snr_text': snr_text,
            'ber': _safe_int(item.get('ber'), 0, minimum=0),
            'unc': _safe_int(item.get('unc'), 0, minimum=0),
            'te': _safe_int(item.get('te'), 0, minimum=0),
            'cc': _safe_int(item.get('cc'), 0, minimum=0),
            'ec_bit': _safe_int(item.get('ec_bit'), 0, minimum=0),
            'tc_bit': _safe_int(item.get('tc_bit'), 0, minimum=0),
            'ec_block': _safe_int(item.get('ec_block'), 0, minimum=0),
            'tc_block': _safe_int(item.get('tc_block'), 0, minimum=0),
            'pid_count': pid_count,
        })
    rows.sort(key=lambda x: (not x['active'], -x['subs'], x['input'].lower()))
    return rows


def normalize_subscriptions(entries):
    if not isinstance(entries, list):
        return []
    rows = []
    for item in entries[:MAX_ENTRIES]:
        if not isinstance(item, dict):
            continue
        in_bytes = _safe_int(item.get('in'), 0, minimum=0)
        out_bytes = _safe_int(item.get('out'), 0, minimum=0)
        pids = item.get('pids')
        pid_count = len(pids) if isinstance(pids, list) else 0
        rows.append({
            'id': _safe_int(item.get('id'), 0, minimum=0),
            'start': _safe_int(item.get('start'), 0, minimum=0),
            'state': _clean_str(item.get('state'), 64),
            'errors': _safe_int(item.get('errors'), 0, minimum=0),
            'username': _clean_str(item.get('username'), 128),
            'client': _clean_str(item.get('client'), 180),
            'title': _clean_str(item.get('title'), 180),
            'hostname': _clean_str(item.get('hostname'), 128),
            'channel': _clean_str(item.get('channel'), 180),
            'service': _clean_str(item.get('service'), 240),
            'profile': _clean_str(item.get('profile'), 120),
            'descramble': _clean_str(item.get('descramble'), 120),
            'pid_count': pid_count,
            'in_bytes_per_sec': in_bytes,
            'out_bytes_per_sec': out_bytes,
            'in_bps': in_bytes * 8,
            'out_bps': out_bytes * 8,
            'total_in': _safe_int(item.get('total_in'), 0, minimum=0),
            'total_out': _safe_int(item.get('total_out'), 0, minimum=0),
        })
    rows.sort(key=lambda x: (-x['start'], x['id']))
    return rows


def normalize_connections(entries):
    if not isinstance(entries, list):
        return []
    rows = []
    for item in entries[:MAX_ENTRIES]:
        if not isinstance(item, dict):
            continue
        rows.append({
            'id': _safe_int(item.get('id'), 0, minimum=0),
            'user': _clean_str(item.get('user'), 128),
            'type': _clean_str(item.get('type'), 64),
            'peer': _clean_str(item.get('peer'), 128),
            'peer_port': _safe_int(item.get('peer_port'), 0, minimum=0),
            'server': _clean_str(item.get('server'), 128),
            'server_port': _safe_int(item.get('server_port'), 0, minimum=0),
            'started': _safe_int(item.get('started'), 0, minimum=0),
            'streaming': bool(_safe_int(item.get('streaming'), 0) > 0 or item.get('streaming') is True),
        })
    rows.sort(key=lambda x: (not x['streaming'], -x['started'], x['id']))
    return rows


def _build_summary(inputs, subscriptions, connections):
    users = set()
    peers = set()
    for sub in subscriptions:
        if sub['username']:
            users.add(sub['username'])
        if sub['hostname']:
            peers.add(sub['hostname'])
    for conn in connections:
        if conn['user']:
            users.add(conn['user'])
        if conn['peer']:
            peers.add(conn['peer'])
    return {
        'inputs_total': len(inputs),
        'inputs_active': sum(1 for x in inputs if x['active']),
        'inputs_bps': sum(x['bps'] for x in inputs),
        'subscriptions_total': len(subscriptions),
        'subscriptions_in_bps': sum(x['in_bps'] for x in subscriptions),
        'subscriptions_out_bps': sum(x['out_bps'] for x in subscriptions),
        'subscriptions_errors': sum(x['errors'] for x in subscriptions),
        'connections_total': len(connections),
        'connections_streaming': sum(1 for x in connections if x['streaming']),
        'unique_users': len(users),
        'unique_peers': len(peers),
    }


def snapshot(app, handler):
    """Return normalized Tvheadend status snapshot for administrators only."""
    principal = getattr(handler, 'principal', None)
    if not isinstance(principal, dict) or principal.get('role') != 'admin':
        raise app.ChannelAccessDenied('Administrator access is required.')

    conn = app.connection_snapshot()
    fetched_at = int(time.time())
    if not isinstance(conn, dict) or not conn.get('url'):
        return {
            'configured': False,
            'fetched_at': fetched_at,
            'server': None,
            'inputs': [],
            'subscriptions': [],
            'connections': [],
            'errors': {},
            'permission_denied': False,
            'summary': _build_summary([], [], []),
        }

    errors = {}
    permission_denied = False

    raw_server, err, denied = _fetch_json(app, conn, '/api/serverinfo')
    if err:
        errors['server'] = err
        permission_denied = permission_denied or denied
    server = normalize_serverinfo(raw_server)

    raw_inputs, err, denied = _fetch_json(app, conn, '/api/status/inputs')
    if err:
        errors['inputs'] = err
        permission_denied = permission_denied or denied
    inputs = normalize_inputs(raw_inputs.get('entries') if raw_inputs else None)

    raw_subs, err, denied = _fetch_json(app, conn, '/api/status/subscriptions')
    if err:
        errors['subscriptions'] = err
        permission_denied = permission_denied or denied
    subscriptions = normalize_subscriptions(raw_subs.get('entries') if raw_subs else None)

    raw_conns, err, denied = _fetch_json(app, conn, '/api/status/connections')
    if err:
        errors['connections'] = err
        permission_denied = permission_denied or denied
    connections = normalize_connections(raw_conns.get('entries') if raw_conns else None)

    return {
        'configured': True,
        'fetched_at': fetched_at,
        'server': server,
        'inputs': inputs,
        'subscriptions': subscriptions,
        'connections': connections,
        'errors': errors,
        'permission_denied': permission_denied,
        'summary': _build_summary(inputs, subscriptions, connections),
    }
