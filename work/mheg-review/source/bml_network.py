"""Explicit-origin, bounded BML HTTP transport. Never forwards app/upstream credentials."""
import base64
import http.client
import ipaddress
import json
import socket
import ssl
import threading
import time
from urllib.parse import urlsplit, urlencode
from tv_settings import origin

MAX_RESPONSE=1024*1024
MAX_BODY=4096
GATE=threading.BoundedSemaphore(4)
DNS_GATE=threading.BoundedSemaphore(4)


def target(url,policy,method):
    if not isinstance(url,str) or len(url)>2048 or any(ord(c)<33 or ord(c)>126 for c in url):
        raise ValueError('Invalid data broadcast URL.')
    p=urlsplit(url)
    if p.fragment:raise ValueError('Data broadcast fragments are not HTTP destinations.')
    site=origin(p.scheme+'://'+p.netloc)
    key='submit_origins' if method=='POST' else 'read_origins'
    if not policy['network'] or (not policy.get('always_allow',False) and site not in policy[key]):
        raise ValueError('This data broadcast origin is not enabled in Receiver settings.')
    return p,site


def public_dns(host,port):
    """Resolve proxy fake-IP names over authenticated HTTPS, never route fake IPs."""
    # Do not disclose or reinterpret literal/private receiver destinations.
    try:ipaddress.ip_address(host)
    except ValueError:pass
    else:raise ValueError('Data broadcasting cannot connect to special addresses.')
    if (not isinstance(host,str) or len(host)>253 or '.' not in host or
            any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-.' for c in host) or
            host.lower().rstrip('.').endswith(('.local','.lan','.internal','.localhost'))):
        raise ValueError('Invalid public data broadcast DNS name.')
    conn=http.client.HTTPConnection('cloudflare-dns.com',443,timeout=2)
    sock=socket.create_connection(('1.1.1.1',443),timeout=2)
    try:
        conn.sock=ssl.create_default_context().wrap_socket(sock,server_hostname='cloudflare-dns.com')
        conn.request('GET','/dns-query?'+urlencode({'name':host,'type':'A'}),headers={
            'Accept':'application/dns-json','Accept-Encoding':'identity','Connection':'close'})
        response=conn.getresponse()
        if response.status!=200 or response.getheader('Content-Encoding','identity') not in ('','identity'):
            raise ValueError('Public data broadcast DNS failed.')
        raw=response.read(16385)
        if len(raw)>16384:raise ValueError('Public data broadcast DNS exceeded the limit.')
        value=json.loads(raw)
        if value.get('Status')!=0 or value.get('TC') or not isinstance(value.get('Answer'),list) or len(value['Answer'])>32:
            raise ValueError('Invalid public data broadcast DNS response.')
        rows=[]
        for answer in value['Answer']:
            if answer.get('type')==1:
                ip=ipaddress.IPv4Address(answer['data'])
                rows.append((socket.AF_INET,socket.SOCK_STREAM,socket.IPPROTO_TCP,'',(str(ip),port)))
        if not rows:raise ValueError('No public data broadcast DNS addresses.')
        return rows
    finally:
        conn.close();sock.close()


def addresses(host,port):
    if not DNS_GATE.acquire(blocking=False):raise ValueError('Data network DNS is busy.')
    done=threading.Event();result=[]
    def lookup():
        try:
            rows=socket.getaddrinfo(host,port,type=socket.SOCK_STREAM)
            if rows and all(ipaddress.ip_address(row[4][0]) in ipaddress.ip_network('198.18.0.0/15') for row in rows):
                rows=public_dns(host,port)
            result.append(rows)
        except (OSError,ValueError,KeyError,TypeError):result.append(None)
        finally:DNS_GATE.release();done.set()
    threading.Thread(target=lookup,daemon=True).start()
    if not done.wait(3):raise TimeoutError('Data broadcast DNS timed out.')
    rows=result[0]
    if not rows or len(rows)>32:raise ValueError('Invalid data broadcast DNS response.')
    # Reject mixed public/private DNS answers too. The chosen IP is pinned at connect.
    for row in rows:
        ip=ipaddress.ip_address(row[4][0])
        transition=(ip.version==6 and (ip.ipv4_mapped is not None or ip.sixtofour is not None or
                    ip.teredo is not None or ip in ipaddress.ip_network('64:ff9b::/96') or
                    ip in ipaddress.ip_network('64:ff9b:1::/48')))
        if not ip.is_global or ip.is_reserved or transition or ip.is_multicast:
            raise ValueError('Data broadcasting cannot connect to private or special addresses.')
    return rows


def check(url,encoded,policy,allowed,timeout_ms=4000):
    """Public TCP/80 reachability for ARIB confirmIPNetwork(type=0)."""
    p,_=target(url,policy,'GET')
    if (encoded or p.scheme!='http' or p.path not in ('','/') or p.query or
            type(timeout_ms) is not int or not 100<=timeout_ms<=5000):
        raise ValueError('Invalid data broadcast connection check.')
    if not GATE.acquire(blocking=False):raise ValueError('Data network is busy. Try again shortly.')
    sock=None
    try:
        if not allowed():raise PermissionError('This playback session has ended.')
        start=time.monotonic();rows=addresses(p.hostname,80)
        if not allowed():raise PermissionError('This playback session has ended.')
        family,socktype,proto,_,address=rows[0]
        remaining=timeout_ms/1000-(time.monotonic()-start)
        if remaining<=0:return dict(success=False,ipAddress=None,responseTimeMillis=None)
        try:
            sock=socket.socket(family,socktype,proto);sock.settimeout(remaining)
            sock.connect(address)
        except OSError:
            if not allowed():raise PermissionError('This playback session has ended.')
            return dict(success=False,ipAddress=None,responseTimeMillis=None)
        if not allowed():raise PermissionError('This playback session has ended.')
        return dict(success=True,ipAddress=address[0],responseTimeMillis=round((time.monotonic()-start)*1000))
    finally:
        if sock:sock.close()
        GATE.release()


def fetch(url,method,encoded,policy,allowed):
    if method not in ('GET','POST'):raise ValueError('Only GET and POST are supported.')
    p,site=target(url,policy,method)
    try:body=base64.b64decode(encoded,validate=True) if method=='POST' else b''
    except (ValueError,TypeError):raise ValueError('Invalid data broadcast submission.') from None
    if len(body)>MAX_BODY:raise ValueError('Data broadcast submission is too large.')
    if method=='GET' and encoded:raise ValueError('GET cannot submit a body.')
    # Per-playback limits and the global gate bound both queued work and bandwidth.
    if not GATE.acquire(blocking=False):raise ValueError('Data network is busy. Try again shortly.')
    conn=None
    try:
        if not allowed():raise PermissionError('This playback session has ended.')
        port=443 if p.scheme=='https' else 80
        rows=addresses(p.hostname,port)
        if not allowed():raise PermissionError('This playback session has ended.')
        family,socktype,proto,_,address=rows[0]
        conn=http.client.HTTPConnection(p.hostname,port,timeout=5)
        sock=socket.socket(family,socktype,proto);sock.settimeout(5)
        try:
            sock.connect(address)
            if p.scheme=='https':sock=ssl.create_default_context().wrap_socket(sock,server_hostname=p.hostname)
        except BaseException:
            sock.close();raise
        conn.sock=sock
        headers={'User-Agent':'TaoHub-BML/1','Accept-Encoding':'identity','Connection':'close'}
        if method=='POST':headers['Content-Type']='application/x-www-form-urlencoded'
        path=(p.path or '/')+('?' + p.query if p.query else '')
        if not allowed():raise PermissionError('This playback session has ended.')
        conn.request(method,path,body=body if method=='POST' else None,headers=headers)
        response=conn.getresponse()
        # No redirects, cookies, authorization, referer or custom broadcast headers.
        if 300<=response.status<400:raise ValueError('Data broadcast redirects require an explicitly configured destination.')
        if response.getheader('Content-Encoding','identity').lower() not in ('identity',''):
            raise ValueError('Compressed data broadcast responses are unsupported.')
        deadline=time.monotonic()+8
        raw=bytearray()
        while len(raw)<=MAX_RESPONSE:
            if not allowed():raise PermissionError('This playback session has ended.')
            remaining=deadline-time.monotonic()
            if remaining<=0:raise TimeoutError()
            chunk=response.read1(min(65536,MAX_RESPONSE+1-len(raw)))
            if not chunk:break
            raw.extend(chunk)
        if len(raw)>MAX_RESPONSE:raise ValueError('Data broadcast response is too large.')
        mime=response.getheader('Content-Type','application/octet-stream')[:256]
        result=dict(status=response.status,body=base64.b64encode(raw).decode(),headers={'content-type':mime,'cache-control':'no-store'})
        # KonomiTV's proxy presents completed HTTP exchanges as 200 to BML.
        # Match only NHK's observed empty connectivity probe, never a vote or
        # receiver-data submission; retain the upstream status for diagnostics.
        if (policy.get('always_allow',False) and method=='POST' and
                p.scheme=='http' and p.hostname=='beacon.nhk.jp' and
                p.path in ('','/') and not p.query and body==b'Denbun=' and
                response.status==470 and raw==b'1'):
            result.update(status=200,upstream_status=470,compatibility='nhk-empty-beacon')
        return result
    finally:
        if conn:conn.close()
        GATE.release()
