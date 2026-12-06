"""Private account receiver location and bounded, service-isolated BML cells."""
import copy
import json
import threading
from pathlib import Path
from access import atomic_json
from tv_settings import validate

LOCK = threading.RLock()
LOCATION = ('zipcode', 'prefecture', 'regioncode')


def profile(directory, username, shared, body=None):
    with LOCK:
        path = Path(directory) / 'receiver-accounts.json'
        data = json.loads(path.read_text()) if path.exists() else {}
        current = data.get(username, dict(revision=0, settings={k: shared[k] for k in LOCATION}))
        if body is not None:
            if type(body.get('revision')) is not int:
                raise ValueError('Reload receiver settings before saving.')
            if body['revision'] != current['revision']:
                return None
            value = body.get('settings')
            if not isinstance(value, dict) or set(value) != set(LOCATION):
                raise ValueError('Provide the receiver location fields.')
            checked = validate('receiver', {**shared, **value})
            current = dict(revision=current['revision']+1, settings={k: checked[k] for k in LOCATION})
            data[username] = current
            atomic_json(path, data)
        return dict(**copy.deepcopy(current), scope='account', can_edit=True)


def cells(directory, username, service, changes=None):
    with LOCK:
        path = Path(directory) / 'bml-storage.json'
        data = json.loads(path.read_text()) if path.exists() else {}
        account = data.get(username, {})
        value = dict(account.get(service, {}))
        if changes is not None:
            if not isinstance(changes, dict) or len(changes) > 512:
                raise ValueError('Invalid receiver storage update.')
            for key, item in changes.items():
                if (not isinstance(key, str) or not key.startswith('nvram_') or
                        key.startswith('nvram_prefix=receiverinfo%2F') or len(key) > 512 or
                        (item is not None and (not isinstance(item, str) or len(item) > 8192))):
                    raise ValueError('Invalid receiver storage cell.')
                if item is None:
                    value.pop(key, None)
                else:
                    value[key] = item
            if len(value) > 512 or len(json.dumps(value).encode()) > 65536:
                raise ValueError('Receiver storage is full for this service.')
            account = {**account, service: value}
            if len(account) > 128 or len(json.dumps(account).encode()) > 1024*1024:
                raise ValueError('Account receiver storage is full.')
            data[username] = account
            atomic_json(path, data)
        return dict(scope='account', values=value)
