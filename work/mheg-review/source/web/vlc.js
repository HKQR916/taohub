/* Own-session HLS handoff. No upstream URL, saved credential or persistent token. */
(function(root){'use strict';
 const path=/^\/(?:tvh\/[a-f0-9]{32}\/)?hls\/[a-f0-9]{32}\/[a-f0-9]{48}\/(?:master|index)\.m3u8$/;
 function streamUrl(value,base){
  const origin=new URL(base),url=new URL(value,origin);
  if(!['http:','https:'].includes(url.protocol)||url.origin!==origin.origin||url.username||url.password||url.search||url.hash||!path.test(url.pathname))throw new Error('No current TaoHub HLS stream.');
  return url.href;
 }
 function platform(nav={}){const ua=nav.userAgent||'';return /iPad|iPhone|iPod/i.test(ua)||(nav.platform==='MacIntel'&&nav.maxTouchPoints>1)?'ios':/Android/i.test(ua)?'android':/Windows/i.test(ua)?'windows':/Mac/i.test(ua)?'macos':'linux';}
 function launchUrl(url,device,desktop='taohub'){
  // streamUrl's ASCII-only path and URL's host normalization make this portable.
  url=streamUrl(url,new URL(url).origin);
  if(device==='ios')return 'vlc-x-callback://x-callback-url/stream?url='+encodeURIComponent(url);
  if(device==='android'){const u=new URL(url);return 'intent://'+u.host+u.pathname+'#Intent;scheme='+u.protocol.slice(0,-1)+';package=org.videolan.vlc;type=application/vnd.apple.mpegurl;end';}
  if(desktop==='cvlc'){
   if(device==='macos'){if(new URL(url).protocol!=='https:')throw new Error('The legacy EPGStation macOS cvlc setup requires HTTPS. Choose the TaoHub launcher for HTTP/LAN addresses.');return 'cvlc://'+url.slice(8);}
   return 'cvlc://'+url;
  }
  return 'taohub-vlc://open/'+btoa(url).replace(/\+/g,'-').replace(/\//g,'_').replace(/=+$/,'');
 }
 function playlist(url){return '#EXTM3U\n#EXTINF:-1,TaoHub\n'+streamUrl(url,new URL(url).origin)+'\n';}
 function mount({before,onHandoff,onResume,t=x=>x,navigate=url=>location.assign(url)}){
  const el=(tag,text)=>{const n=document.createElement(tag);if(text)n.textContent=t(text);return n;};
  const button=el('button','Open in VLC');button.type='button';button.id='open-vlc';button.className='subtle';button.disabled=true;button.setAttribute('aria-label',t('HLS Playback: Open in VLC'));before.before(button);
  const dialog=el('dialog');dialog.id='vlc-dialog';dialog.style.cssText='width:min(560px,calc(100vw - 32px));box-sizing:border-box';dialog.setAttribute('aria-labelledby','vlc-title');
  const title=el('h2','HLS Playback');title.id='vlc-title';
  const note=el('p','VLC must be installed on this device. Desktop systems need the one-time launcher setup below. If VLC does not open, download the playlist and open it with VLC. If the session expires during setup, use Reconnect before trying again.');
  const sessionNote=el('p','This link only works while the current playback session is active. Stop playback, change channel or sign out to end it. Treat the playlist and copied link as private. Data broadcast and web-only overlays stay in TaoHub. VLC needs access to this server address; browser-only proxy sign-ins cannot be transferred.');
  const actions=el('div');actions.className='form-actions';actions.style.flexWrap='wrap';
  const open=el('a','Open in VLC');open.id='vlc-launch';open.className='primary';open.rel='noreferrer';
  const download=el('button','Download playlist'),copy=el('button','Copy HLS link'),resume=el('button','Resume in TaoHub'),close=el('button','Close');
  for(const n of [download,copy,resume,close]){n.type='button';n.className='subtle';}download.id='vlc-playlist';copy.id='vlc-copy';resume.id='vlc-resume';
  const status=el('p');status.setAttribute('role','status');
  const field=el('input');field.readOnly=true;field.hidden=true;field.setAttribute('aria-label',t('Private HLS link'));field.style.cssText='width:100%;box-sizing:border-box';
  const setup=el('details'),summary=el('summary','Desktop launcher setup');setup.append(summary);
  for(const [os,file,command] of [['Windows','windows.ps1','powershell -NoProfile -ExecutionPolicy Bypass -File .\\windows.ps1'],['macOS','macos.command','bash macos.command'],['Linux','linux.sh','bash linux.sh']]){
   const p=el('p'),link=el('a',os+' setup');link.href='/vlc-launcher/'+file;link.download=file;p.append(link,document.createTextNode(' — '));const code=el('code');code.textContent=command;p.append(code);setup.append(p);
  }
  const desktop=el('select');desktop.id='vlc-desktop-launcher';desktop.setAttribute('aria-label',t('Desktop VLC launcher'));
  for(const [value,label] of [['taohub','TaoHub launcher'],['cvlc','Existing EPGStation cvlc handler']]){const option=el('option',label);option.value=value;desktop.append(option);}
  try{if(localStorage.getItem('taohub-vlc-desktop-launcher')==='cvlc')desktop.value='cvlc';}catch{}
  const desktopLabel=el('label','Desktop VLC launcher');desktopLabel.append(desktop);desktopLabel.hidden=['ios','android'].includes(platform(navigator));summary.after(desktopLabel);
  setup.append(el('p','Choose Existing EPGStation cvlc handler only if it is already registered on this computer. The legacy EPGStation macOS example requires HTTPS; TaoHub setup also supports HTTP/LAN.'));
  setup.append(el('p','Run setup on the viewing computer, not the TaoHub server. Linux also requires Python 3 and xdg-utils. Add --uninstall on macOS/Linux or -Uninstall on Windows to remove the launcher. Browser or macOS security prompts may still require confirmation.'));
  actions.append(open,download,copy,resume,close);dialog.append(title,note,sessionNote,actions,status,field,setup);document.body.append(dialog);
  let current=null,rawLaunch=null;
  function updateLaunch(){rawLaunch=null;open.removeAttribute('href');if(!current)return;try{rawLaunch=launchUrl(current,platform(navigator),desktop.value);open.setAttribute('href',rawLaunch);status.textContent='';}catch(e){status.textContent=t(e.message);setup.open=true;}}
  desktop.onchange=()=>{try{localStorage.setItem('taohub-vlc-desktop-launcher',desktop.value==='cvlc'?'cvlc':'taohub');}catch{}updateLaunch();};
  function handoff(){onHandoff();status.textContent=t('Web playback is paused. VLC requests keep this same session active; no second stream is created.');}
  open.onclick=e=>{if(!current||!rawLaunch){e.preventDefault();return;}handoff();if(rawLaunch.startsWith('cvlc:')){e.preventDefault();navigate(rawLaunch);}};
  button.onclick=()=>{if(!current)return;dialog.showModal();if(rawLaunch)open.click();};
  download.onclick=()=>{if(!current)return;const blob=new Blob([playlist(current)],{type:'audio/x-mpegurl'}),url=URL.createObjectURL(blob),a=el('a');a.href=url;a.download='TaoHub.m3u';document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);handoff();};
  copy.onclick=async()=>{if(!current)return;const expected=current;try{await navigator.clipboard.writeText(expected);if(current===expected)status.textContent=t('HLS link copied.');}catch{if(current!==expected)return;field.value=expected;field.hidden=false;field.focus();field.select();status.textContent=t('Copy the selected link manually.');}};
  resume.onclick=()=>{dialog.close();onResume();};close.onclick=()=>dialog.close();
  function clear(){current=null;rawLaunch=null;button.disabled=true;open.removeAttribute('href');field.value='';field.hidden=true;status.textContent='';if(dialog.open)dialog.close();}
  return {clear,handoffUrl(){if(!current)return null;handoff();return current;},setStream(stream){clear();try{current=streamUrl(stream.external.url,location.href);updateLaunch();button.disabled=false;}catch{}},button};
 }
 const api={streamUrl,platform,launchUrl,playlist,mount};if(typeof module==='object'&&module.exports)module.exports=api;else root.TaoVLC=api;
})(globalThis);
