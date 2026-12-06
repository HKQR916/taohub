"""Channel logos from Tvheadend metadata. No arbitrary client URL proxy."""
import hashlib
import hmac
import http.client
import ipaddress
import socket
import ssl
import threading
from urllib.parse import urlsplit, urljoin, quote

SOURCES={}
LOCK=threading.Lock()
MIMES={'image/png','image/jpeg','image/webp','image/gif','image/avif'}

def reference(value,channel,connection,secret):
    if not isinstance(value,str) or len(value)>8192:return None
    try:
        url=urlsplit(value)
        if url.scheme not in ('http','https') or not url.hostname or url.username or url.password:return None
        if url.port not in (None,80,443):return None
    except ValueError:return None
    scope=hashlib.sha256(connection['url'].encode()).hexdigest()[:16]
    signature=hmac.new(secret,(scope+'/'+channel+'/'+value).encode(),hashlib.sha256).hexdigest()[:32]
    with LOCK:
        if len(SOURCES)>=10000:SOURCES.pop(next(iter(SOURCES)))
        SOURCES[(scope,channel,signature)]=value
    return '/channel-logo/'+scope+'/'+channel+'/'+signature

def read(scope,channel,signature):
    with LOCK:value=SOURCES.get((scope,channel,signature))
    if value is None:raise FileNotFoundError('Channel logo is unavailable.')
    for _ in range(4):
        u=urlsplit(value)
        if u.scheme not in ('http','https') or not u.hostname or u.username or u.password or u.port not in (None,80,443):raise ValueError('Invalid channel logo source.')
        host=u.hostname.encode('idna').decode('ascii');port=u.port or (443 if u.scheme=='https' else 80)
        addresses=socket.getaddrinfo(host,port,type=socket.SOCK_STREAM)
        if not addresses or any(not ipaddress.ip_address(a[4][0]).is_global for a in addresses):raise ValueError('Channel logo requires a public image source.')
        # Pin the validated address for the connection, including TLS SNI.
        raw=socket.create_connection((addresses[0][4][0],port),timeout=8)
        conn=http.client.HTTPConnection(host,port,timeout=8)
        try:
            conn.sock=ssl.create_default_context().wrap_socket(raw,server_hostname=host) if u.scheme=='https' else raw
            target=quote(u.path or '/',safe="/%:@!$&'()*+,;=-._~")+('?' + quote(u.query,safe="%:@!$&'()*+,;=/?-._~") if u.query else '')
            conn.request('GET',target,headers={'User-Agent':'TaoHub logo','Accept':'image/*'})
            response=conn.getresponse()
            if response.status in (301,302,303,307,308):
                location=response.getheader('Location')
                if not location:raise ValueError('Invalid logo redirect.')
                value=urljoin(value,location);continue
            if response.status!=200:raise ValueError('The configured logo is unavailable.')
            mime=(response.getheader('Content-Type') or '').split(';')[0].strip().lower()
            if mime not in MIMES:raise ValueError('Unsupported logo image format.')
            data=response.read(2*1024*1024+1)
            if len(data)>2*1024*1024:raise ValueError('Channel logo is too large.')
            return data,mime
        except http.client.HTTPException:raise ValueError('The configured logo could not be read.') from None
        finally:conn.close();raw.close()
    raise ValueError('Too many logo redirects.')
