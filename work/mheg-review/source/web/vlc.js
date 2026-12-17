/* Own-session external stream handoff (HLS or original TS passthrough). No upstream URL, saved credential or persistent token. */
(function(root){'use strict';
 const MODE_KEY='taohub-vlc-stream-mode';
 const path=/^\/(?:tvh\/[a-f0-9]{32}\/)?(?:hls\/[a-f0-9]{32}\/[a-f0-9]{48}\/(?:master|index)\.m3u8|ts\/[a-f0-9]{32}\/[a-f0-9]{48}\/stream\.ts)$/;
 function streamUrl(value,base){
  const origin=new URL(base),url=new URL(value,origin);
  if(!['http:','https:'].includes(url.protocol)||url.origin!==origin.origin||url.username||url.password||url.search||url.hash||!path.test(url.pathname))throw new Error('No current TaoHub stream.');
  return url.href;
 }
 function isRawTs(url){
  try{return new URL(url).pathname.endsWith('/stream.ts');}catch{return false;}
 }
 function platform(nav={}){const ua=nav.userAgent||'';return /iPad|iPhone|iPod/i.test(ua)||(nav.platform==='MacIntel'&&nav.maxTouchPoints>1)?'ios':/Android/i.test(ua)?'android':/Windows/i.test(ua)?'windows':/Mac/i.test(ua)?'macos':'linux';}
 function launchUrl(url,device,desktop='taohub'){
  // streamUrl's ASCII-only path and URL's host normalization make this portable.
  url=streamUrl(url,new URL(url).origin);
  if(device==='ios')return 'vlc-x-callback://x-callback-url/stream?url='+encodeURIComponent(url);
  if(device==='android'){const u=new URL(url),mime=isRawTs(url)?'video/mp2t':'application/vnd.apple.mpegurl';return 'intent://'+u.host+u.pathname+'#Intent;scheme='+u.protocol.slice(0,-1)+';package=org.videolan.vlc;type='+mime+';end';}
  if(desktop==='cvlc'){
   if(device==='macos'){if(new URL(url).protocol!=='https:')throw new Error('The legacy EPGStation macOS cvlc setup requires HTTPS. Choose the TaoHub launcher for HTTP/LAN addresses.');return 'cvlc://'+url.slice(8);}
   return 'cvlc://'+url;
  }
  return 'taohub-vlc://open/'+btoa(url).replace(/\+/g,'-').replace(/\//g,'_').replace(/=+$/,'');
 }
 function playlist(url){return '#EXTM3U\n#EXTINF:-1,TaoHub\n'+streamUrl(url,new URL(url).origin)+'\n';}
 function readMode(modeSelect){
  try{const saved=localStorage.getItem(MODE_KEY);if(saved==='hls'||saved==='ts')return saved;}catch{}
  return modeSelect?.value==='hls'?'hls':'ts';
 }
 function mount({before,onHandoff,onResume,modeSelect=null,t=x=>x,navigate=url=>location.assign(url)}){
  const el=(tag,text)=>{const n=document.createElement(tag);if(text)n.textContent=t(text);return n;};
  const button=el('button','Open in VLC');button.type='button';button.id='open-vlc';button.className='subtle';button.disabled=true;button.setAttribute('aria-label',t('HLS Playback: Open in VLC'));before.before(button);
  const dialog=el('dialog');dialog.id='vlc-dialog';dialog.style.cssText='width:min(560px,calc(100vw - 32px));box-sizing:border-box';dialog.setAttribute('aria-labelledby','vlc-title');
  const title=el('h2','HLS Playback');title.id='vlc-title';
  const note=el('p','VLC must be installed on this device. Desktop systems need the one-time launcher setup below. If VLC does not open, download the playlist and open it with VLC. If the session expires during setup, use Reconnect before trying again.');
  const sessionNote=el('p','This link only works while the current playback session is active. Stop playback, change channel or sign out to end it. Treat the playlist and copied link as private. Data broadcast and web-only overlays stay in TaoHub. VLC needs access to this server address; browser-only proxy sign-ins cannot be transferred.');
  const modeSelectDialog=el('select');modeSelectDialog.id='vlc-dialog-mode';modeSelectDialog.setAttribute('aria-label',t('VLC stream format'));
  for(const [value,label] of [['ts','Original TS · No transcoding (all tracks · default)'],['hls','Transcoded HLS']]){const option=el('option',label);option.value=value;modeSelectDialog.append(option);}
  const modeLabel=el('label','VLC stream format');modeLabel.append(modeSelectDialog);modeLabel.hidden=true;modeLabel.style.cssText='display:grid;gap:6px;margin-bottom:12px';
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
  setup.append(el('p','Run setup on the viewing computer, not the TaoHub server. Linux also requires Python 3 and xdg-utils. Re-run setup once if you previously installed an older launcher and want desktop Original TS links. Add --uninstall on macOS/Linux or -Uninstall on Windows to remove the launcher. Browser or macOS security prompts may still require confirmation.'));
  actions.append(open,download,copy,resume,close);dialog.append(title,note,sessionNote,modeLabel,actions,status,field,setup);document.body.append(dialog);
  let hlsUrl=null,rawUrl=null,current=null,rawLaunch=null,streamMode=readMode(modeSelect);
  function syncModeSelectors(){
   if(modeSelect)modeSelect.value=streamMode;
   modeSelectDialog.value=streamMode;
  }
  syncModeSelectors();
  function activeUrl(){
   if(streamMode==='ts'&&rawUrl)return rawUrl;
   return hlsUrl;
  }
  function updateLabels(raw){
   title.textContent=t(raw?'Original TS Playback':'HLS Playback');
   button.setAttribute('aria-label',t(raw?'Original TS Playback: Open in VLC':'HLS Playback: Open in VLC'));
   copy.textContent=t(raw?'Copy stream link':'Copy HLS link');
   field.setAttribute('aria-label',t(raw?'Private stream link':'Private HLS link'));
   note.textContent=t(raw?'VLC must be installed on this device. All original tracks (video, audio and subtitles) pass through directly without transcoding. Desktop systems need the updated one-time launcher setup below. If VLC does not open, download the playlist and open it with VLC.':'VLC must be installed on this device. Desktop systems need the one-time launcher setup below. If VLC does not open, download the playlist and open it with VLC. If the session expires during setup, use Reconnect before trying again.');
  }
  function updateLaunch(){
   current=activeUrl();rawLaunch=null;open.removeAttribute('href');
   const raw=!!current&&isRawTs(current);
   updateLabels(raw);
   modeLabel.hidden=!rawUrl;
   button.disabled=!current;
   if(!current)return;
   try{rawLaunch=launchUrl(current,platform(navigator),desktop.value);open.setAttribute('href',rawLaunch);status.textContent='';}catch(e){status.textContent=t(e.message);setup.open=true;}
  }
  function setMode(next){
   streamMode=next==='ts'?'ts':'hls';
   try{localStorage.setItem(MODE_KEY,streamMode);}catch{}
   syncModeSelectors();
   field.value='';field.hidden=true;
   updateLaunch();
  }
  if(modeSelect)modeSelect.addEventListener('change',()=>setMode(modeSelect.value));
  modeSelectDialog.onchange=()=>setMode(modeSelectDialog.value);
  desktop.onchange=()=>{try{localStorage.setItem('taohub-vlc-desktop-launcher',desktop.value==='cvlc'?'cvlc':'taohub');}catch{}updateLaunch();};
  function handoff(){
   const raw=!!current&&isRawTs(current);
   onHandoff({raw});
   status.textContent=t(raw?'Web playback stopped for direct passthrough. VLC receives the original stream with all tracks and no transcoding.':'Web playback is paused. VLC requests keep this same session active; no second stream is created.');
  }
  open.onclick=e=>{if(!current||!rawLaunch){e.preventDefault();return;}handoff();if(rawLaunch.startsWith('cvlc:')){e.preventDefault();navigate(rawLaunch);}};
  button.onclick=()=>{if(!current)return;dialog.showModal();if(rawLaunch)open.click();};
  download.onclick=()=>{if(!current)return;const blob=new Blob([playlist(current)],{type:'audio/x-mpegurl'}),url=URL.createObjectURL(blob),a=el('a');a.href=url;a.download='TaoHub.m3u';document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);handoff();};
  copy.onclick=async()=>{if(!current)return;const expected=current;const raw=isRawTs(expected);try{await navigator.clipboard.writeText(expected);if(current===expected)status.textContent=t(raw?'Stream link copied.':'HLS link copied.');}catch{if(current!==expected)return;field.value=expected;field.hidden=false;field.focus();field.select();status.textContent=t('Copy the selected link manually.');}};
  resume.onclick=()=>{dialog.close();onResume();};close.onclick=()=>dialog.close();
  function clear(){hlsUrl=null;rawUrl=null;current=null;rawLaunch=null;button.disabled=true;modeLabel.hidden=true;open.removeAttribute('href');field.value='';field.hidden=true;status.textContent='';updateLabels(false);if(dialog.open)dialog.close();}
  function setStream(stream,{early=false}={}){
   if(!early)clear();
   else{hlsUrl=null;rawUrl=null;}
   try{if(stream?.external?.url)hlsUrl=streamUrl(stream.external.url,location.href);}catch{}
   try{if(stream?.external?.raw_url)rawUrl=streamUrl(stream.external.raw_url,location.href);}catch{}
   updateLaunch();
  }
  return {clear,mode:()=>streamMode,setMode,handoffUrl(){if(!current)return null;handoff();return current;},setStream,button};
 }
 const api={streamUrl,isRawTs,platform,launchUrl,playlist,mount};if(typeof module==='object'&&module.exports)module.exports=api;else root.TaoVLC=api;
})(globalThis);
