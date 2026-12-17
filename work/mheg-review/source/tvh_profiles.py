"""Per-request TVH runtime dispatch. Credentials stay on the backend; no mixed catalogues."""
import atexit
import shutil
import copy
import hashlib
import importlib.util
import io
from http.server import BaseHTTPRequestHandler
import json
from pathlib import Path
import re
import secrets
import sys
import threading
from urllib.parse import urlsplit
from access import atomic_json

ID=re.compile(r'(?:default|[a-f0-9]{32})\Z')
GLOBAL={'/api/https-entry','/api/me','/api/login','/api/logout','/api/access','/api/transcoding-defaults','/api/playback-defaults','/api/subtitle-translation','/api/cc-settings','/api/receiver-settings','/api/receiver-profile','/api/sleep-preferences','/api/recordings/settings'}
def display_name(value):
    if not isinstance(value,str) or not 1<=len(value.strip())<=80 or any(ord(c)<32 for c in value):raise ValueError('Enter a server name of at most 80 characters.')
    return value.strip()

def source_of(item):
    return vars(item).get('source_profile','default') if item is not None else 'default'

def rewrite_urls(value,profile,key=None):
    if isinstance(value,dict):return {k:rewrite_urls(v,profile,k) for k,v in value.items()}
    if isinstance(value,list):return [rewrite_urls(v,profile,key) for v in value]
    if isinstance(value,str) and key in ('url','raw_url','artwork','logo','download_url','stream_url','thumbnail') and value.startswith(('/hls/','/ts/','/api/','/artwork/','/logo/','/logos/','/channel-logo/')):
        return '/tvh/'+profile+value
    return value

class Profiles:
    def __init__(self,root):
        self.root=root;self.path=root.DATA_DIR/'tvh-servers.json';self.lock=threading.RLock();self.runtime_lock=threading.RLock();self.modules={'default':root};self.handlers={'default':root.Handler};self.classes={};self.work_dirs=[];self.release_runtime=None
        atexit.register(self.cleanup)
    def cleanup(self):
        for folder in self.work_dirs:shutil.rmtree(folder,ignore_errors=True)
    def read(self):
        with self.lock:
            data=json.loads(self.path.read_text()) if self.path.exists() else {'revision':0,'servers':[{'id':'default','name':'Default TVH'}],'grants':{},'guest_servers':['default']}
            return copy.deepcopy(data)
    def permitted(self,principal,profile):
        if not principal or not isinstance(profile,str) or not ID.fullmatch(profile):return False
        data=self.read();ids={row['id'] for row in data['servers']}
        if profile not in ids:return False
        username=principal.get('username')
        allowed=data['grants'].get(username) if username else data['guest_servers']
        if allowed is None:allowed=ids if principal.get('role')=='admin' else ['default']
        return profile in allowed
    def owner_principal(self,item):
        if not self.root.ACCESS.config['enabled']:return {'username':None,'role':'viewer'}
        owner=getattr(item,'owner','') or ''
        if owner.startswith('account:'):
            with self.root.ACCESS.lock:
                account=self.root.ACCESS.account(owner[8:])
                return dict(account,username=owner[8:]) if account else None
        if owner.startswith('guest:'):return {'username':None,'role':'viewer'}
        return None
    def item_allowed(self,item,profile):
        return item is not None and source_of(item)==profile and self.permitted(self.owner_principal(item),profile)
    def snapshot(self,principal):
        data=self.read();admin=principal.get('role')=='admin';allowed=[r for r in data['servers'] if self.permitted(principal,r['id'])]
        result={'revision':data['revision'],'servers':allowed,'can_edit':admin,'all_servers':[]}
        if admin:
            for row in data['servers']:
                config=self.root.connection_snapshot() if row['id']=='default' else json.loads((self.root.DATA_DIR/'tvh-profiles'/row['id']/'connection.json').read_text())
                result['all_servers'].append({**row,'url':config['url'],'username':config['username'],'has_password':bool(config['password'])})
            result.update(grants=data['grants'],guest_servers=data['guest_servers'],users=[{'username':a['username'],'role':a['role']} for a in self.root.ACCESS.config['accounts']])
        return result
    def stop_disallowed(self,removed=None):
        with self.root.LOCK:items=list(self.root.SESSIONS.items())
        for key,item in items:
            profile=source_of(item)
            if profile==removed or not self.permitted(self.owner_principal(item),profile):self.root.dispose(key)
    def save(self,principal,body):
        if principal.get('role')!='admin':raise PermissionError('Administrator access is required.')
        default_snapshot=self.root.connection_snapshot();pending=None
        with self.lock:
            data=self.read()
            if type(body.get('revision')) is not int:raise ValueError('Reload TVH servers before saving.')
            if body['revision']!=data['revision']:return None
            action=body.get('action');profile=body.get('id');rows=data['servers'];row=next((r for r in rows if r['id']==profile),None)
            if action in ('add','update'):
                if action=='add' and len(rows)>=8:raise ValueError('At most eight TVH servers are supported.')
                if action=='update' and row is None:raise ValueError('The TVH server no longer exists.')
                name=display_name(body.get('name'))
                url=self.root.validate_address(body.get('url',''));username=body.get('username','');password=body.get('password','')
                if not isinstance(username,str) or not isinstance(password,str) or len(username)>256 or len(password)>1024:raise ValueError('Invalid TVH credentials.')
                if action=='add':profile=secrets.token_hex(16);row={'id':profile,'name':name.strip()};rows.append(row);old=None
                else:
                    row['name']=name.strip();old=default_snapshot if profile=='default' else json.loads((self.root.DATA_DIR/'tvh-profiles'/profile/'connection.json').read_text())
                if old and not password and old['url']==url and old['username']==username:password=old['password']
                config=dict(url=url,username=username,password=password)
                if profile=='default':
                    if config!=old:pending=(self.root,config)
                else:
                    folder=self.root.DATA_DIR/'tvh-profiles'/profile;folder.mkdir(parents=True,exist_ok=True);folder.chmod(0o700)
                    if config!=old:
                        atomic_json(folder/'connection.json',config)
                        module=self.modules.get(profile)
                        if module:pending=(module,config)
            elif action=='rename':
                if row is None:raise ValueError('The TVH server no longer exists.')
                row['name']=display_name(body.get('name'))
            elif action=='remove':
                if not row or profile=='default':raise ValueError('The original server cannot be removed.')
                data['servers']=[r for r in rows if r['id']!=profile]
                data['grants']={u:[i for i in ids if i!=profile] for u,ids in data['grants'].items()};data['guest_servers']=[i for i in data['guest_servers'] if i!=profile]
            elif action=='permissions':
                grants=body.get('grants');guests=body.get('guest_servers');ids={r['id'] for r in rows};users={a['username'] for a in self.root.ACCESS.config['accounts']}
                def valid(value):return isinstance(value,list) and len(value)<=8 and all(isinstance(i,str) and i in ids for i in value) and len(set(value))==len(value)
                if not isinstance(grants,dict) or set(grants)-users or not all(valid(v) for v in grants.values()) or not valid(guests):raise ValueError('Choose existing users and TVH servers.')
                data['grants']=copy.deepcopy(grants);data['guest_servers']=list(guests)
            else:raise ValueError('Invalid TVH server action.')
            data['revision']+=1;atomic_json(self.path,data)
        if pending:pending[0].save_settings(pending[1])
        self.stop_disallowed(profile if action=='remove' else None)
        if action=='remove':
            if self.release_runtime:self.release_runtime(profile)
            file=self.root.DATA_DIR/'tvh-profiles'/profile/'connection.json'
            if file.exists():file.unlink()
        return self.snapshot(principal)
    def runtime(self,profile):
        if profile=='default':return self.root
        with self.runtime_lock:
            if profile in self.modules:return self.modules[profile]
            if profile not in {r['id'] for r in self.read()['servers']}:raise ValueError('Unknown TVH server.')
            path=self.root.DATA_DIR/'tvh-profiles'/profile
            module_name='_taohub_tvh_'+hashlib.sha256(str(self.root.DATA_DIR).encode()).hexdigest()[:12]+'_'+profile
            spec=importlib.util.spec_from_file_location(module_name,self.root.ROOT/'server.py');module=importlib.util.module_from_spec(spec)
            module._PROFILE_DATA_DIR=str(path);module._PROFILE_ID=profile;sys.modules[module_name]=module
            try:spec.loader.exec_module(module)
            except Exception:sys.modules.pop(module_name,None);raise
            self.work_dirs.append(module.WORK)
            module.TRANSLATOR.close()
            for key in ('ACCESS','TRANSLATION','TRANSLATOR','CC_SETTINGS','RECEIVER_SETTINGS','DVR_SETTINGS','FONT_SETTINGS','SESSIONS','LOCK','SAVE_LOCK','PROBE_LIMIT'):
                setattr(module,key,getattr(self.root,key))
            module.VISIBILITY_FILE=self.root.VISIBILITY_FILE
            module.visibility_scope=lambda:hashlib.sha256((profile+':'+module.connection_snapshot()['url']).encode()).hexdigest()
            # APK0.5.0's separate laboratory cannot yet carry a profile identifier.
            # Standard web playback/captions/data remain supported on every source.
            module.NATIVE_TEST_ENABLED=False
            self.modules[profile]=module;self.handlers[profile]=module.Handler
            return module

def install(root):
    registry=Profiles(root);root.TVH_PROFILES=registry
    original_handlers={}
    def instrument(profile,module):
        if profile in original_handlers:return
        cls=registry.handlers[profile];old_allowed=cls.playback_allowed;old_send=cls.send
        def allowed(self,item):return registry.item_allowed(item,profile) and old_allowed(self,item)
        def send(self,status,data,*args,**kwargs):
            path=urlsplit(self.path).path
            if status==200 and getattr(self,'_tvh_sensitive',False) and isinstance(data,(dict,list)) and not registry.permitted(getattr(self,'principal',None),profile):
                if isinstance(data,dict) and isinstance(data.get('id'),str):
                    with root.LOCK:item=root.SESSIONS.get(data['id'])
                    if item is not None and source_of(item)==profile:root.dispose(data['id'])
                return old_send(self,403,{'error':'Your TVH server access changed. Choose an allowed server.'})
            if profile!='default' and isinstance(data,(dict,list)):data=rewrite_urls(data,profile)
            return old_send(self,status,data,*args,**kwargs)
        cls.source_access_allowed=lambda self:registry.permitted(self.identity(),profile)
        cls.playback_allowed=allowed;cls.send=send;original_handlers[profile]=cls
    instrument('default',root)
    def release_runtime(profile):
        with registry.runtime_lock:
            module=registry.modules.pop(profile,None);registry.handlers.pop(profile,None);registry.classes.pop(profile,None);original_handlers.pop(profile,None)
            if module:sys.modules.pop(module.__name__,None)
    registry.release_runtime=release_runtime
    class Dispatch:
        def do_GET(self):self.dispatch('GET')
        def do_HEAD(self):self.dispatch('HEAD')
        def do_POST(self):self.dispatch('POST')
        def log_message(self,fmt,*args):
            safe=tuple(re.sub(r'/(?:hls|ts|api/session|api/captions|api/native-decode)/[^ ?\"]+','/[private]',str(a)) for a in args)
            return BaseHTTPRequestHandler.log_message(self,fmt,*safe)
        def dispatch(self,method):
            original_path=self.path;original_file=self.rfile;body=b'';self._tvh_sensitive=False
            try:
                requested=None;match=re.match(r'^/tvh/([^/]+)(/.*)$',self.path)
                if match:requested=match[1];self.path=match[2]
                header=self.headers.get('X-Harbour-Server')
                if header:
                    if requested and requested!=header:raise PermissionError('TVH server selection does not match.')
                    requested=header
                if requested and not ID.fullmatch(requested):raise ValueError('Invalid TVH server identifier.')
                path=urlsplit(self.path).path
                if method=='POST':
                    size=int(self.headers.get('Content-Length','0'));limit=8*1024*1024 if path=='/api/access' else 512*1024 if path=='/api/channel-visibility' else 96*1024 if path in ('/api/data-storage','/api/tvh-servers') else 8192
                    if size<0 or size>limit:return original_handlers['default'].send(self,413,{'error':'Request is too large.'})
                    body=self.rfile.read(size);self.rfile=io.BytesIO(body)
                if path=='/api/tvh-servers':
                    self.__class__=registry.classes['default']
                    if not self.require(admin=method=='POST'):return
                    if method!='POST':return original_handlers['default'].send(self,200,registry.snapshot(self.principal))
                    origin=self.headers.get('Origin')
                    if origin:
                        parsed=urlsplit(origin)
                        if parsed.netloc!=self.headers.get('Host') or parsed.scheme not in ('http','https'):raise PermissionError('Request origin does not match.')
                    value=json.loads(body)
                    if not isinstance(value,dict):raise ValueError('Provide TVH server settings.')
                    data=registry.save(self.principal,value)
                    return original_handlers['default'].send(self,200 if data else 409,data or {'error':'TVH server settings changed. Reload before saving.'})
                sensitive=(path.startswith('/api/') and path not in GLOBAL and not path.startswith(('/api/interface-fonts','/api/interface-language'))) or path.startswith(('/hls/','/ts/','/artwork/','/logo/','/logos/','/channel-logo/'))
                profile=requested or 'default';self._tvh_sensitive=sensitive
                if sensitive:
                    media=re.fullmatch(r'/(?:hls|ts)/([a-f0-9]{32})/([a-f0-9]{48})/[^/]+',path)
                    session_match=re.match(r'^/(?:api/(?:session|captions|data-broadcast|native-decode)|hls|ts)/([a-f0-9]{32})(?:/|$)',path)
                    item=None
                    if session_match:
                        with root.LOCK:item=root.SESSIONS.get(session_match[1])
                    if method=='POST' and path in ('/api/stop','/api/data-broadcast','/api/data-storage','/api/data-network','/api/data-network/approve','/api/sleep-timer'):
                        parsed=json.loads(body)
                        if isinstance(parsed,dict) and isinstance(parsed.get('id'),str):
                            with root.LOCK:item=root.SESSIONS.get(parsed['id'])
                    if item is not None:
                        source=source_of(item)
                        if requested and requested!=source:raise PermissionError('This session belongs to another TVH server.')
                        profile=source
                    principal=self.identity()
                    delegated=bool(media and item and secrets.compare_digest(getattr(item,'media_token',''),media[2]) and registry.item_allowed(item,profile))
                    if not delegated and not registry.permitted(principal,profile):
                        if not principal:
                            self.challenge=True
                            return original_handlers['default'].send(self,401,{'error':'Sign in to TaoHub.'})
                        raise PermissionError('Your account cannot access this TVH server.')
                else:profile='default'
                module=registry.runtime(profile);instrument(profile,module)
                if profile not in registry.classes:registry.classes[profile]=type('ProfileHandler',(Dispatch,registry.handlers[profile]),{})
                self.__class__=registry.classes[profile]
                handler=registry.handlers[profile]
                return getattr(handler,'do_GET' if method=='HEAD' else 'do_'+method)(self)
            except PermissionError as error:return original_handlers['default'].send(self,403,{'error':str(error)})
            except (ValueError,KeyError,json.JSONDecodeError):return original_handlers['default'].send(self,400,{'error':'Invalid or unavailable TVH server settings.'})
            finally:self.path=original_path;self.rfile=original_file
    registry.classes['default']=type('TaoHubHandler',(Dispatch,registry.handlers['default']),{})
    return registry.classes['default']
