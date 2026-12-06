#!/usr/bin/env python3
"""Optional host-side Tailscale Serve setup; no TLS keys or account edits.

Uses the already installed/logged-in Tailscale daemon. Never installs Tailscale,
changes tailnet policy, resets Serve, enables Funnel or overwrites another route.
"""
import argparse,json,os,re,shutil,socket,subprocess,sys
from pathlib import Path

MARKER='# Managed by TaoHub Tailscale HTTPS setup v1\n'
def cli():
    for value in [shutil.which('tailscale'),'/var/packages/Tailscale/target/bin/tailscale']:
        if value and Path(value).is_file():return value
    raise RuntimeError('Tailscale is not installed; HTTP remains available.')
def run(ts,*args):
    r=subprocess.run([ts,*args],stdout=subprocess.PIPE,stderr=subprocess.PIPE,universal_newlines=True,timeout=20)
    if r.returncode:raise RuntimeError('Tailscale command failed; check daemon login and operator/root permissions. HTTP remains available.')
    if len(r.stdout)>2*1024*1024:raise RuntimeError('Tailscale response is too large.')
    return r.stdout
def discover(ts):
    status=json.loads(run(ts,'status','--json'))
    if status.get('BackendState')!='Running':raise RuntimeError('Tailscale is not connected; HTTP remains available.')
    dns=status.get('Self',{}).get('DNSName','').rstrip('.')
    if not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.[a-z0-9-]+\.ts\.net',dns):raise RuntimeError('No valid Tailscale DNS name; enable MagicDNS. HTTP remains available.')
    if dns not in (status.get('CertDomains') or []):
        raise RuntimeError('HTTPS certificate issuance is not enabled for '+dns+'. Enable HTTPS certificates in https://login.tailscale.com/admin/dns then rerun. HTTP remains available.')
    return dns,json.loads(run(ts,'serve','status','--json'))
def route(config,dns,port):return config.get('Web',{}).get(dns+':'+str(port),{}).get('Handlers',{}).get('/')
def available(config,port):
    # A whole listener belongs to its existing service, even if / is absent.
    return str(port) not in config.get('TCP',{}) and not any(k.endswith(':'+str(port)) for k in config.get('Web',{}))
def host_port_available(port):
    # Serve intercepts the node's Tailscale address. Do not shadow an existing
    # ordinary host service on that port, even when Serve itself has no route.
    with socket.socket() as sock:
        try:sock.bind(('0.0.0.0',port));return True
        except OSError:return False
def choose(config):
    for port in (443,8443,10000):
        if available(config,port) and host_port_available(port):return port
    raise RuntimeError('Tailscale HTTPS ports 443/8443/10000 are occupied; existing services were preserved.')
def save(path,text):
    if path.is_symlink():raise RuntimeError('Refusing symlink: '+path.name)
    temp=path.with_name(path.name+'.tmp')
    with temp.open('x') as out:out.write(text)
    temp.chmod(0o600);os.replace(str(temp),str(path))
def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('action',choices=['check','prepare','enable']);ap.add_argument('--directory',default='.');ap.add_argument('--service',default='harbour-tv');ap.add_argument('--http-port',type=int,default=8787);args=ap.parse_args()
    if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}',args.service) or not 1<=args.http_port<=55535:raise RuntimeError('Invalid service / HTTP port.')
    root=Path(args.directory).resolve();state=root/'tailscale-https.state.json';overlay=root/'compose.tailscale.yaml';ts=cli();dns,config=discover(ts)
    old=None
    if state.exists():
        if state.is_symlink():raise RuntimeError('Refusing symlink state.')
        old=json.loads(state.read_text())
        if old.get('dns')!=dns or old.get('service')!=args.service or old.get('http_port')!=args.http_port:raise RuntimeError('Existing HTTPS setup belongs to a different service/name; review it first.')
    port=old['https_port'] if old else choose(config);proxy=old['proxy_port'] if old else args.http_port+10000
    target='http://127.0.0.1:'+str(proxy);origin='https://'+dns+(':'+str(port) if port!=443 else '')
    current=route(config,dns,port)
    if current is not None and current!={'Proxy':target}:raise RuntimeError('Existing Tailscale route differs; it was preserved.')
    if current is None and not available(config,port):raise RuntimeError('Another Tailscale listener occupies the selected port.')
    if config.get('AllowFunnel',{}).get(dns+':'+str(port)):raise RuntimeError('Selected port has Funnel enabled; refusing public exposure.')
    if args.action=='check':print('[TaoHub HTTPS] Available: '+origin);return
    if not old:
        with socket.socket() as sock:
            try:sock.bind(('127.0.0.1',proxy))
            except OSError:raise RuntimeError('Dedicated loopback port is occupied; HTTP remains available.')
    text=MARKER+'services:\n  '+args.service+':\n    environment:\n      TAOHUB_TAILSCALE_HTTPS_URL: "'+origin+'"\n      TAOHUB_TAILSCALE_PROXY_PORT: "'+str(proxy)+'"\n'
    if overlay.exists() and (overlay.is_symlink() or overlay.read_text()!=text):raise RuntimeError('Existing compose.tailscale.yaml differs; it was preserved.')
    if args.action=='prepare':
        if not overlay.exists():save(overlay,text)
        if not old:save(state,json.dumps(dict(dns=dns,https_port=port,proxy_port=proxy,service=args.service,http_port=args.http_port,before=config),indent=2)+'\n')
        print('[TaoHub HTTPS] Prepared '+origin+' (HTTP retained)');return
    if not old or not overlay.exists():raise RuntimeError('Run prepare and start Compose with compose.tailscale.yaml before enable.')
    # Do not activate a route until the dedicated application listener is ready.
    with socket.create_connection(('127.0.0.1',proxy),timeout=3):pass
    if current is None:run(ts,'serve','--bg','--yes','--https='+str(port),target)
    after=json.loads(run(ts,'serve','status','--json'))
    if route(after,dns,port)!={'Proxy':target} or after.get('AllowFunnel',{}).get(dns+':'+str(port)):raise RuntimeError('Serve verification failed.')
    # Other listeners/routes must remain exactly as they were.
    for key,value in config.items():
        if key not in ('TCP','Web') and after.get(key)!=value:raise RuntimeError('Unexpected Serve configuration change.')
    for key in ('TCP','Web'):
        for name,value in config.get(key,{}).items():
            if after.get(key,{}).get(name)!=value:raise RuntimeError('An existing Serve service changed.')
    print('[TaoHub HTTPS] Ready: '+origin+'/ (certificate managed by Tailscale; HTTP retained)')
if __name__=='__main__':
    try:main()
    except (RuntimeError,ValueError,OSError,subprocess.SubprocessError) as exc:
        print('[TaoHub HTTPS] '+str(exc),file=sys.stderr);sys.exit(2)
