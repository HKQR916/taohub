/* TV presentation/command adapter. UI and remote focus live in native Android views.
 * No native JS bridge, iframe access, credential storage or native bridge. Opt-in native test uses the common authenticated API. */
(() => {
 'use strict';
 if (window.TaoTV?.version === 3) return;
 const $=id=>document.getElementById(id), text=e=>String(e?.textContent||'').trim().slice(0,256);
 const login=!!$('login-form');
 const shell=document.querySelector('.player-shell');
 if(!login&&(!$('brand-home')||!shell))return;
 const style=document.createElement('style');style.id='tao-tv-presentation';
 style.textContent=`
 html.tao-tv,html.tao-tv body{margin:0!important;padding:0!important;width:100%!important;height:100%!important;overflow:hidden!important;background:#080a0f!important}
 .tao-tv body>*:not(#tao-tv-surface):not(script):not(style){display:none!important}
 #tao-tv-surface{position:fixed;inset:0;overflow:hidden;background:#080a0f}
 #tao-tv-surface .player-shell{position:absolute!important;inset:0!important;width:100%!important;height:100%!important;max-width:none!important;aspect-ratio:auto!important;border:0!important;border-radius:0!important;margin:0!important}
 #tao-tv-surface .player-stage{width:100%!important;height:100%!important;transform:none!important}
 #tao-tv-surface #live-controls,#tao-tv-surface #data-full-remote,#tao-tv-surface #play-ready{display:none!important}
 #tao-tv-surface video{object-fit:contain}
 `;
 document.head.append(style);document.documentElement.classList.add('tao-tv');
 if(shell){const surface=document.createElement('div');surface.id='tao-tv-surface';document.body.append(surface);surface.append(shell);}
 const settings=['subtitle','audio','codec','resolution','bitrate','frame-rate','audio-bitrate'];
 let rows=new Map(),recordings=new Map(),released=false,nativeRequest=null;
 const consentTokens=new WeakMap();let nextConsent=1;
 function consent(){const e=[...document.querySelectorAll('dialog[open]:not([id])')].find(e=>e.querySelector('h2')?.textContent==='Send data to broadcaster?');if(!e)return null;if(!consentTokens.has(e))consentTokens.set(e,nextConsent++);return e;}
 function collect(){
  rows=new Map();
  // Reuse the application's ACL-filtered catalogue and common play path. IDs,
  // rather than labels/row positions, remain stable across EPG refreshes.
  if(typeof visibleChannels==='function'&&typeof play==='function'){
   for(const channel of visibleChannels().slice(0,2000)){
    const key=String(channel.id);if(!key||key.length>512)continue;
    const event=typeof activeEvent==='function'?activeEvent(channel):null;
    rows.set(key,{key,name:String(channel.name||'').slice(0,256),number:String(channel.number||'').slice(0,32),programme:String(event?.title||'').slice(0,256),tags:Array.isArray(channel.tags)?channel.tags.filter(t=>typeof t==='string'&&t.length<=512).slice(0,128):[],
     favourite:typeof favourites!=='undefined'&&favourites.has(channel.id),
     selected:typeof selected!=='undefined'&&selected?.id===channel.id&&!selected?.recording,
     run:()=>play(channel),star:()=>{if(typeof toggleFavourite==='function')toggleFavourite(channel);}});
   }
  }
  recordings=new Map();
  for(const row of [...document.querySelectorAll('#recordings-list .recording-entry')].slice(0,2000)){
   const button=row.querySelector('.recording-row');if(!button||button.disabled)continue;
   const link=row.querySelector('.recording-download');let key;
   try{key=new URL(link?.href,location.href).searchParams.get('recording');}catch{}
   if(!key||key.length>512)continue;
   recordings.set(key,{button,key,name:text(row.querySelector('strong')),programme:text(row.querySelector('.muted')),selected:button.getAttribute('aria-pressed')==='true'});
  }
 }
 function click(id){const e=$(id);if(!e||e.disabled)return false;e.click();return true;}
 function snapshot(){
  if(login)return {version:3,mode:'login',message:text($('login-message')),busy:!!$('login-button')?.disabled};
  collect();const pending=consent(),usedTags=new Set([...rows.values()].flatMap(r=>r.tags));
  return {version:3,mode:'tv',nativeRequest,active:!!$('stop')&&!$('stop').disabled,paused:$('video')?.paused!==false,
   title:text($('watch-title')),channel:text($('watch-channel')),message:text($('message')),recording:shell?.dataset.recording==='true',
   dataActive:!!document.querySelector('.player-stage.data-active'),canData:!!$('open-data')&&!$('open-data').disabled,
   tags:typeof allTags!=='undefined'&&Array.isArray(allTags)?allTags.filter(t=>usedTags.has(String(t.id))).slice(0,2000).map(t=>({id:String(t.id),name:String(t.name||'').slice(0,256)})):[],
   channels:[...rows.values()].map(({run,star,...row})=>row),recordings:[...recordings.values()].map(({button,...row})=>row),
   recordingsMessage:text($('recordings-status')),sleep:!!$('sleep-timer'),sleepLabel:text($('sleep-timer')),sleepStatus:text($('sleep-status')),dataStatus:text($('data-status')),released,consent:pending?{token:consentTokens.get(pending),title:text(pending.querySelector('h2')),message:[...pending.querySelectorAll('p,pre')].map(e=>String(e.textContent).slice(0,2048)).join('\n').slice(0,4096)}:null,

   settings:settings.filter(id=>$(id)).map(id=>({id,value:$(id).value,disabled:$(id).disabled,options:[...$(id).options].slice(0,100).map(e=>({value:e.value,label:text(e),disabled:e.disabled}))}))};
 }
 function command(action,arg={}){
  if(!arg||typeof arg!=='object')return false;
  if(login){
   if(action==='login'&&typeof arg.username==='string'&&arg.username.length<=64&&typeof arg.password==='string'&&arg.password.length<=256&&!$('login-button')?.disabled){
    $('username').value=arg.username;$('password').value=arg.password;if($('remember-login'))$('remember-login').checked=arg.remember===true;
    $('login-button').click();return true;
   }return false;
  }
  if(action==='native-clear'){nativeRequest=null;return true;}
  if(action==='native-start'){
   if(nativeRequest?.pending)return false;
   if(typeof selected==='undefined'||!selected||selected.recording||typeof selected.id!=='string')return false;
   const channel=selected.id;nativeRequest={pending:true};
   (async()=>{try{
    const capabilities=await api('/api/native-decode',undefined,10000);
    if(!capabilities.enabled)throw Error('Native test requires an enabled server and an unrestricted administrator account.');
    await stopPlayback();const result=await api('/api/native-decode',{channel},15000);
    nativeRequest={id:result.id};
   }catch(e){nativeRequest={error:String(e.message||'Unable to start native test').slice(0,400)};}})();return true;
  }
  if(action==='layout'){
   if(typeof arg.left!=='number'||!Number.isFinite(arg.left)||arg.left<0||arg.left>0.6)return false;
   const surface=$('tao-tv-surface');if(!surface)return false;surface.style.left=(arg.left*100)+'%';return true;
  }
  if(action==='consent'){
   const e=consent();if(!e||consentTokens.get(e)!==arg.token||typeof arg.allow!=='boolean')return false;
   const button=e.querySelector(arg.allow?'button.primary':'button.subtle');if(!button)return false;button.click();return true;
  }
  if(action==='release'||action==='sign-in'){
   Promise.resolve(window.HarbourAccess?.beforeSignOut ? window.HarbourAccess.beforeSignOut() : $('stop')?.onclick?.()).then(()=>{released=true;if(action==='sign-in')location.assign('/login');}).catch(()=>{});return true;
  }
  if(action==='sleep'){
   if(!Number.isInteger(arg.minutes)||arg.minutes<1||arg.minutes>1440||!['start','cancel','save'].includes(arg.action)||!$('sleep-minutes'))return false;
   $('sleep-minutes').value=String(arg.minutes);return click('sleep-'+arg.action);
  }
  if(action==='tune'||action==='recording'||action==='favourite'){
   collect();const row=(action==='recording'?recordings:rows).get(arg.key);
   if(!row)return false;
   if(action==='recording'){if(!row.button?.isConnected||row.button.disabled)return false;if(row.selected&&$('stop')&&!$('stop').disabled)return true;row.button.click();return true;}
   if(action==='favourite'){row.star();return true;}
   if(row.selected&&$('stop')&&!$('stop').disabled)return true;row.run();return true;
  }
  if(action==='setting'){
   if(!settings.includes(arg.id)||typeof arg.value!=='string')return false;
   const e=$(arg.id);if(!e||e.disabled||![...e.options].some(o=>o.value===arg.value&&!o.disabled))return false;
   e.value=arg.value;e.dispatchEvent(new Event('change',{bubbles:true}));return true;
  }
  if(action==='data-key'){
   if(!Number.isInteger(arg.key)||arg.key<1||arg.key>24)return false;
   const e=document.querySelector(`[data-bml-key="${arg.key}"]`);if(!e||e.disabled)return false;e.click();return true;
  }
  if(action==='seek'){
   const video=$('video');if(shell?.dataset.recording!=='true'||!video||![-30,30].includes(arg.seconds))return false;
   const timeline=$('recording-position');if(!timeline||timeline.disabled)return false;
   timeline.value=String(Math.max(0,Math.min(Number(timeline.max)||0,Number(timeline.value)+arg.seconds)));
   timeline.dispatchEvent(new Event('change',{bubbles:true}));return true;
  }
  const actions={play:'live-toggle',stop:'stop',reconnect:'reconnect',data:'open-data','close-data':'close-data',recordings:'recordings-refresh'};
  return Object.hasOwn(actions,action)?click(actions[action]):false;
 }
 window.TaoTV={version:3,snapshot,command};
})();
