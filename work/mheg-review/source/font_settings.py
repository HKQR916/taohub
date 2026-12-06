"""Bounded, revisioned interface typography; never changes broadcast rendering."""
import copy
import json
from pathlib import Path
import threading
from access import atomic_json

CHOICES = ('system', 'noto-tc', 'noto-jp', 'wenkai', 'macos', 'linux')
LATIN_CHOICES = CHOICES + ('arial', 'times-new-roman', 'liberation-sans', 'liberation-serif')
DEFAULT = dict(mode='unified', unified='system', han='system', japanese='system', latin='system')


def validate(value):
    if not isinstance(value, dict) or set(value) != set(DEFAULT):
        raise ValueError('Provide all interface font fields.')
    if value['mode'] not in ('unified', 'split'):
        raise ValueError('Invalid interface font mode.')
    for k in ('unified', 'han', 'japanese', 'latin'):
        if not isinstance(value[k], str) or value[k] not in (LATIN_CHOICES if k == 'latin' else CHOICES):
            raise ValueError('Choose an available interface font.')
    return dict(value)


class FontSettings:
    def __init__(self, directory):
        self.path = Path(directory) / 'interface-fonts.json'
        self.lock = threading.RLock()

    def read(self):
        return json.loads(self.path.read_text()) if self.path.exists() else dict(revision=0, defaults=DEFAULT, accounts={})

    def snapshot(self, username=None, can_edit=False, public=False):
        with self.lock:
            d = self.read()
            result = dict(revision=d['revision'], defaults=copy.deepcopy(d['defaults']), enforced=d.get('enforced', False))
            if not public:
                preference = d['accounts'].get(username) if username else None
                result.update(preference=copy.deepcopy(preference), effective=copy.deepcopy(d['defaults'] if result['enforced'] else preference or d['defaults']), account=bool(username), can_edit=can_edit)
            return result

    def save(self, body, username=None, defaults=False, active_accounts=()):
        with self.lock:
            d = self.read()
            if type(body.get('revision')) is not int:
                raise ValueError('Reload font settings before saving.')
            if body['revision'] != d['revision']:
                return None
            value = body.get('settings')
            if defaults or value is not None:
                value = validate(value)
            if defaults:
                enforced = body.get('enforced', d.get('enforced', False))
                if type(enforced) is not bool:
                    raise ValueError('Choose whether interface fonts apply to everyone.')
                d['defaults'] = value
                d['enforced'] = enforced
            else:
                if not isinstance(username, str) or not username or len(username) > 64:
                    raise ValueError('Sign in to save interface fonts.')
                # Discard removed accounts on an explicit write, never during reads.
                d['accounts'] = {k: v for k, v in d['accounts'].items() if k in active_accounts}
                if value is None:
                    d['accounts'].pop(username, None)
                else:
                    if username not in d['accounts'] and len(d['accounts']) >= 2048:
                        raise ValueError('Too many saved font preferences.')
                    d['accounts'][username] = value
            d['revision'] += 1
            atomic_json(self.path, d)
            return self.snapshot(username, defaults)
