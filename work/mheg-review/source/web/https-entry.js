/* Optional host-managed Tailscale entry. No automatic redirect or token transfer. */
'use strict';
(async()=>{try{
 const r=await fetch('/api/https-entry',{cache:'no-store'});if(!r.ok)return;
 const {url}=await r.json();if(typeof url!=='string'||!/^https:\/\/[a-z0-9-]+\.[a-z0-9-]+\.ts\.net(?::[0-9]{1,5})?$/.test(url))return;
 if(new URL(url).origin===location.origin)return;
 const a=document.createElement('a');a.className='nav-item';a.href=url+'/';a.textContent='Tailscale HTTPS · PWA';
 const target=document.querySelector('#sidebar-settings')||document.querySelector('#login-form');if(!target)return;
 if(target.id==='sidebar-settings')target.after(a);else target.append(a);
 }catch{}})();
