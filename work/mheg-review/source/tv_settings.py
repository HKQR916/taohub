"""Revisioned TV presentation/receiver policy; no device settings are migrated implicitly."""
import copy
import json
from pathlib import Path
import re
import threading
from urllib.parse import urlsplit
from access import atomic_json

CC_DEFAULTS = dict(position='broadcast', font='monospace', size=100, foreground='broadcast',
                   background='black', opacity=100, edge='shadow')
RECEIVER_DEFAULTS = dict(zipcode='', prefecture=255, regioncode=0, network=False,
                         always_allow=False, read_origins=[], submit_origins=[])
# ARIB receiver codes, matching the existing device receiver table.
REGIONS = [363,363,1127,1492,1880,2758,3660,430,3177,3640,2443,1611,455,2732,1388,1230,
           1337,1702,2349,3402,2514,2661,2650,2406,732,3300,1434,3250,1652,2707,918,
           3363,795,693,2865,2968,3682,2484,413,739,1581,2393,2603,2215,3213,3356,3397,882,2732,3397]
COLOURS = ('white','black','yellow','green','cyan','blue','magenta','red')


def origin(value):
    if not isinstance(value, str) or len(value)>253 or any(ord(c)<33 or ord(c)>126 for c in value):
        raise ValueError('Use an exact HTTP(S) origin, for example https://data.example.jp.')
    p=urlsplit(value)
    if (p.scheme not in ('http','https') or not p.hostname or p.username is not None or
            p.password is not None or p.path not in ('','/') or p.query or p.fragment):
        raise ValueError('Use an origin without a path, credentials, query or fragment.')
    if p.port not in (None, 80 if p.scheme=='http' else 443):
        raise ValueError('Data broadcasting supports standard HTTP(S) ports only.')
    if not re.fullmatch(r'[a-zA-Z0-9.-]+',p.hostname) or '.' not in p.hostname or '..' in p.hostname:
        raise ValueError('Use an exact public DNS name; wildcards are not supported.')
    return p.scheme+'://'+p.hostname.lower()


def validate(kind, value):
    defaults=CC_DEFAULTS if kind=='cc' else RECEIVER_DEFAULTS
    if kind!='cc' and isinstance(value,dict) and set(value)==set(defaults)-{'always_allow'}:
        value={**value,'always_allow':False}
    if not isinstance(value,dict) or set(value)!=set(defaults):
        raise ValueError('Provide all TV settings fields.')
    v=copy.deepcopy(value)
    if kind=='cc':
        choices=dict(position=('broadcast','bottom'),font=('monospace','sans-serif','serif'),
                     foreground=('broadcast',)+COLOURS, background=('transparent',)+COLOURS,
                     edge=('none','shadow','outline'))
        for key,values in choices.items():
            if v[key] not in values:raise ValueError('Invalid CC '+key+'.')
        if type(v['opacity']) is not int or not 0 <= v['opacity'] <= 100:raise ValueError('Invalid CC opacity.')
        for key,values in [('size',(75,100,125,150,200))]:
            if type(v[key]) is not int or v[key] not in values:raise ValueError('Invalid CC '+key+'.')
    else:
        if not isinstance(v['zipcode'],str) or not re.fullmatch(r'(?:[0-9]{7})?',v['zipcode']):
            raise ValueError('Enter seven postal-code digits or leave blank.')
        if type(v['prefecture']) is not int or v['prefecture'] not in (*range(1,51),255):
            raise ValueError('Invalid residence area.')
        v['regioncode']=REGIONS[v['prefecture']-1] if v['prefecture']!=255 else 0
        if type(v['network']) is not bool:raise ValueError('Invalid network setting.')
        if type(v['always_allow']) is not bool:raise ValueError('Invalid Always Allow setting.')
        for key in ('read_origins','submit_origins'):
            if not isinstance(v[key],list) or len(v[key])>32:raise ValueError('Allow at most 32 origins.')
            v[key]=sorted(set(origin(x) for x in v[key]))
        if set(v['submit_origins'])-set(v['read_origins']):
            raise ValueError('Submission origins must also be allowed for reading.')
        if any(not x.startswith('https://') for x in v['submit_origins']):
            raise ValueError('Interactive submissions require HTTPS.')
    return v


class TVSettings:
    def __init__(self,directory,kind):
        self.path=Path(directory)/('cc-settings.json' if kind=='cc' else 'receiver-settings.json')
        self.kind=kind
        self.defaults=CC_DEFAULTS if kind=='cc' else RECEIVER_DEFAULTS
        self.lock=threading.RLock()

    def snapshot(self,can_edit=False):
        with self.lock:
            data=json.loads(self.path.read_text()) if self.path.exists() else dict(revision=0,settings=self.defaults)
            return dict(revision=data['revision'],settings=copy.deepcopy({**self.defaults,**data['settings']}),scope='server',can_edit=can_edit)

    def save(self,body):
        with self.lock:
            data=self.snapshot()
            if type(body.get('revision')) is not int:raise ValueError('Reload TV settings before saving.')
            if body['revision']!=data['revision']:return None
            settings=validate(self.kind,body.get('settings'))
            atomic_json(self.path,dict(revision=data['revision']+1,settings=settings))
            return self.snapshot(True)
