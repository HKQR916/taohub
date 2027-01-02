'use strict';
var taoText = value => globalThis.TaoI18n?.t(value) ?? value;
var taoFormat = (value, vars) => taoText(value).replace(/\{(\w+)\}/g,(match,key)=>String(vars[key]??match));
const $ = s => document.querySelector(s);
const THEME_KEY='taohub-interface-theme';
const THEME_VALUES=new Set(['classic','hello']);
let interfaceTheme='classic';
try {const saved=localStorage.getItem(THEME_KEY);if(THEME_VALUES.has(saved))interfaceTheme=saved;}catch{}
document.documentElement.dataset.theme=interfaceTheme;
function applyInterfaceTheme(theme){
 if(!THEME_VALUES.has(theme))return;
 interfaceTheme=theme;document.documentElement.dataset.theme=theme;
 try{localStorage.setItem(THEME_KEY,theme);}catch{}
 document.querySelectorAll('[data-theme-choice]').forEach(button=>button.setAttribute('aria-pressed',String(button.dataset.themeChoice===theme)));
}
const video = $('#video');
let captionPlayer=null,recordingUI=null;
let externalPlayback=false;
const vlcUI=TaoVLC.mount({before:$('#stop'),modeSelect:$('#vlc-stream-mode'),onHandoff:handoffToExternal,onResume:()=>{if(selected)play(selected,'reconnect');},t:taoText});
let allChannels = [], allTags = [], nowEvents = {}, selected = null, session = null, hls = null;
let filter = 'all', generation = 0, heartbeat = null;
let sleepTimer=null;
sleepTimer=TaoSleep.mount({before:$('#stop'),api,getSession:()=>session,t:taoText,onExpire:()=>stopPlayback(true)});
let connectionEpoch = 0, configured = false, channelsLoaded=false;
let catalogRevision=null,catalogGeneration=0;
let savedIdentity = null;
let subtitleGeneration=0;
let sourceInfo=null, audioOnly=false;
let recordingOffset=0,recordingPosition=0,recordingPreparing=false,recordingPaused=false,recordingEditing=false;
let recordingStop=Promise.resolve();
function updateRecording(row){
 if(!row||!selected?.recording||selected.id!==row.id)return;
 selected.recording={...selected.recording,...row};
 $('#recording-position').max=String(Math.max(0,row.duration-1));
 text($('#recording-time'),recordingUI.clock(recordingTime())+' / '+recordingUI.clock(row.duration));
}
function recordingTime(){return selected?.recording?Math.min(selected.recording.duration,recordingOffset+(video.currentTime||0)):0;}
function playRecording(row,reason="watch",seek=null){return play({id:row.id,name:row.title,number:"REC",recording:row},reason,seek);}
let identity=null, defaultEncoder='cpu', preferenceBusy=false;
let playbackDefaults={...TaoDefaults.initial}, globalDefaults=null, channelOverrides={};
const deinterlacerNames={bwdif:'BWDIF',yadif:'YADIF 2×',bob:taoText('CPU bob'),vaapi_bob:taoText('Intel GPU bob')};
let preferenceWrites=Promise.resolve();
let hiddenChannels=new Set(), hiddenDraft=new Set(), visibilityState=null, visibilityEditor=null;
let visibilitySyncing=false, visibilitySaving=false, legacyVisibility=[];
let watchdog=null, progressTime=0, progressAt=0, startupTimer=null;
const ghost=window.TaoGhost?.create({retry:()=>{if(selected)play(selected,'reconnect');},hasChannel:()=>!!selected,audioOnly:()=>audioOnly,summon:()=>closeNavigation()})||{setState(){}};
const gags=window.TaoGags?.create({closeMenu:()=>closeNavigation(),audioOnly:()=>audioOnly,radioState:()=>$('#placeholder').dataset.state})||{say(){},sayText(){},dismiss(){},radio(){}};
const recovery=window.TaoGags?.recovery()||{start(){},played(){return '';},cancel(){}};
let reconnectSettings=TaoReconnect.load(localStorage);
function showReconnectSettings(){
 $('#auto-reconnect').checked=reconnectSettings.enabled;
 $('#auto-reconnect-timeout').value=String(reconnectSettings.timeout_seconds);
 $('#auto-reconnect-timeout').disabled=!reconnectSettings.enabled;
}
function saveReconnectSettings(){
 reconnectSettings=TaoReconnect.save(localStorage,{enabled:$('#auto-reconnect').checked,timeout_seconds:Number($('#auto-reconnect-timeout').value)});
 reconnectRecovery.configure(reconnectSettings);showReconnectSettings();
}
const reconnectRecovery=TaoReconnect.create({settings:reconnectSettings,
 retry:({lastToken})=>{if(lastToken===generation&&selected&&!selected.recording)play(selected,'auto-reconnect');},
 status:({reason,seconds})=>{
  const value=reason==='stalled'?taoText('Playback stalled. Reconnecting now…'):taoFormat('Playback interrupted. Reconnecting automatically in {seconds} seconds…',{seconds});
  message(value);ghost.setState('buffering');
 }});
$('#auto-reconnect').onchange=saveReconnectSettings;
$('#auto-reconnect-timeout').onchange=saveReconnectSettings;
showReconnectSettings();
const isIOS=/iPad|iPhone|iPod/.test(navigator.userAgent)||(navigator.platform==='MacIntel'&&navigator.maxTouchPoints>1);
$('#compatibility').value=isIOS?'ios':'standard';
let favourites;
try { favourites = new Set(JSON.parse(localStorage.getItem(window.TaoServers?.key('harbour-favourites')||'harbour-favourites') || '[]')); }
catch { favourites = new Set(); }
const text = (element, value) => element.textContent = value;
const activeTz = () => globalThis.TaoTimezone?.current?.() || 'Asia/Hong_Kong';
const time = seconds => new Date(seconds * 1000).toLocaleTimeString(globalThis.TaoI18n?.language||'en-GB', {timeZone:activeTz(), hour:'2-digit', minute:'2-digit', hour12:false});
async function api(path, body, timeout=0) {
  const controller=timeout?new AbortController():null,timer=controller?setTimeout(()=>controller.abort(),timeout):null;
  try {
  const headers=identity?{'X-Harbour-Account':identity.username||'-guest'}:{};
  const response = await fetch(window.TaoServers?.url(path)||path, {...(body === undefined ? {cache:'no-store',headers} : {method:'POST', headers:{...headers,'Content-Type':'application/json'}, body:JSON.stringify(body)}),...(controller?{signal:controller.signal}:{})});
  const raw = await response.text();
  if (response.status === 401) {
    location.href = '/login';
    const error = new Error(taoText('Sign in to TaoHub.'));
    error.status = 401;
    throw error;
  }
  let data = null;
  if (raw) {
    try { data = JSON.parse(raw); } catch { data = null; }
  }
  if (!response.ok) {
    if (data?.account_changed) location.reload();
    const error = new Error(taoText(data?.error) || taoFormat('Server returned HTTP {status}. Please try again.', {status: response.status}));
    error.status = response.status;
    throw error;
  }
  if (data === null || typeof data !== 'object') {
    throw new Error(taoText('The server returned an unexpected non-JSON response. Please refresh and try again.'));
  }
  return data;
  } finally {if(timer)clearTimeout(timer);}
}
const datacast=TaoDatacast.create({api,video,frameHTML:async()=>{
 const response=await fetch('/bml-frame.html',{cache:'no-store',headers:identity?{'X-Harbour-Account':identity.username||'-guest'}:{}});
 if(!response.ok)throw new Error(taoText('Unable to load the data broadcast browser. Sign in again or rebuild the server.'));
 return response.text();
}});
TaoDataSettings.init(()=>datacast.reloadReceiver(),()=>closeNavigation(),api);
TaoTVSettings.init({api,closeNavigation});
$('#open-data').onclick=()=>datacast.open(session);
const mobileRemote=TaoDataRemote.create();
$('#show-data-remote').onclick=()=>guide.sidebar('remote');
$('#mobile-open-data').onclick=()=>guide.sidebar('remote');
function message(value) { text($('#message'), value); if($('#watch-view').hidden){text($('#app-notice'),value);$('#app-notice').hidden=!value;} }
function loadLegacyVisibility(url){
 if(window.TaoServers&&window.TaoServers.active!=='default')return;
 try{const value=JSON.parse(localStorage.getItem('harbour-hidden-channels:'+url)||'[]');legacyVisibility=Array.isArray(value)?value.filter(id=>typeof id==='string'&&/^[a-f0-9]{32}$/.test(id)):[];}
 catch{legacyVisibility=[];}
 $('#import-visibility').hidden=!legacyVisibility.length;
}
function applyVisibility(data){
 if(visibilityState?.scope===data.scope&&data.revision<visibilityState.revision)return;
 const changed=JSON.stringify([...hiddenChannels].sort())!==JSON.stringify([...data.hidden].sort());
 const changedScope=visibilityState?.scope!==data.scope;visibilityState=data;hiddenChannels=new Set(data.hidden);if(changedScope)loadRecent();
 if(changed){renderTags();renderChannels();}
}
async function syncVisibility(){
 if(!configured||document.hidden||visibilitySyncing)return;
 visibilitySyncing=true;const epoch=connectionEpoch;
 try{
  const data=await api('/api/channel-visibility');if(epoch!==connectionEpoch)return;
  const changedServer=visibilityState&&visibilityState.scope!==data.scope;
  const changedCatalogue=catalogRevision&&data.catalog_revision&&catalogRevision!==data.catalog_revision;
  applyVisibility(data);
  if(changedServer){const config=await api('/api/settings');if(epoch!==connectionEpoch)return;loadLegacyVisibility(config.url);applyConnectionForm(config);text($('#source'),config.url);await loadChannels();}
  else if(changedCatalogue)await loadChannels();
 }catch{} // The editor reports failures; background polling retries automatically.
 finally{visibilitySyncing=false;}
}
function visibleChannels(){return allChannels.filter(c=>!hiddenChannels.has(c.id));}
function renderTags(){
 const previous=$('#channel-tag').value;
 const visible=visibleChannels();
 $('#channel-tag').replaceChildren(new Option(taoText('All tags · ')+visible.length,'all'));
 for(const tag of allTags){const count=visible.filter(c=>(c.tags||[]).includes(tag.id)).length;$('#channel-tag').add(new Option(tag.name+' · '+count,tag.id));}
 const untagged=visible.filter(c=>!(c.tags||[]).length).length;
 if(untagged)$('#channel-tag').add(new Option(taoText('Untagged · ')+untagged,'untagged'));
 $('#channel-tag').value=[...$('#channel-tag').options].some(o=>o.value===previous)?previous:'all';renderTagChips();renderLibraryTags();guide.changed();searchUI.changed();
}
function renderChannels() {
  syncWatchTag();
  const search = $('#search').value.trim().toLowerCase();
  const tag=$('#channel-tag').value;
  const visible=visibleChannels();
  text($('#visibility-summary'),visible.length+taoText(' shown overall · ')+(allChannels.length-visible.length)+taoText(' hidden · Shared across devices'));
  const rows = visible.filter(c => (tag==='all'||(tag==='untagged'?!(c.tags||[]).length:(c.tags||[]).includes(tag))) && (filter !== 'fav' || favourites.has(c.id)) && (c.name.toLowerCase().includes(search) || String(c.number).includes(search) || (activeEvent(c)?.title||'').toLowerCase().includes(search)));
  text($('#count'), rows.length);
  $('#channels').replaceChildren();
  if (!rows.length) { const p=document.createElement('p'); p.className='muted'; p.textContent=!visible.length&&allChannels.length?taoText('All channels are hidden. Open Show / hide channels to show them.'):filter==='fav'?taoText('Select a star beside a channel to add a favourite.'):taoText('No matching channels.'); $('#channels').append(p);renderHome(); }
  for (const c of rows) {
    const row = document.createElement('div'); row.className = 'channel' + (selected?.id === c.id ? ' selected' : '');
    const button = document.createElement('button'); button.className='channel-main'; button.setAttribute('aria-label',taoText('Watch ')+c.name); button.setAttribute('aria-pressed', selected?.id===c.id?'true':'false');
    const badge = document.createElement('span'); badge.className='channel-number'; badge.textContent=c.number || 'TV';
    const copy = document.createElement('span'); copy.className='channel-copy';
    const name = document.createElement('span'); name.className='channel-name'; name.textContent=c.name;
    const programme = document.createElement('span'); programme.className='channel-now'; programme.textContent=activeEvent(c)?.title || taoText('Live television');
    copy.append(name,programme); button.append(badge,copy); button.onclick=()=>play(c);
    const star=document.createElement('button'); star.className='fav'+(favourites.has(c.id)?' on':''); star.textContent=favourites.has(c.id)?'★':'☆'; star.setAttribute('aria-label', (favourites.has(c.id)?taoText('Unfavourite '):taoText('Favourite '))+c.name); star.setAttribute('aria-pressed',String(favourites.has(c.id)));
    star.onclick=()=>toggleFavourite(c);
    row.append(button,star); $('#channels').append(row);
  }
  renderHome();
}
async function loadChannels(refresh=false) {
  const epoch=connectionEpoch,requestToken=++catalogGeneration;
  $('#refresh').disabled=true;
  try {
    const data=await api('/api/channels'+(refresh?'?refresh=1':''));
    const visibility=await api('/api/channel-visibility');
    if(epoch!==connectionEpoch||requestToken!==catalogGeneration)return;
    channelsLoaded=true;allChannels=data.channels;allTags=data.tags||[];catalogRevision=data.catalog_revision||visibility.catalog_revision||null;
    const allowed=new Set(allChannels.map(c=>c.id));nowEvents=Object.fromEntries(Object.entries(nowEvents).filter(([id])=>allowed.has(id)));
    if(selected&&!selected.recording&&!allowed.has(selected.id)){
      ++generation;++subtitleGeneration;await release();if(epoch!==connectionEpoch||requestToken!==catalogGeneration)return;
      selected=null;sourceInfo=null;
      text($('#watch-title'),taoText('Ready when you are'));text($('#watch-channel'),'');text($('#player-details'),'');text($('#channel-label'),taoText('LIVE TELEVISION'));text($('#radio-title'),taoText('Live radio'));
      text($('#programmes'),taoText('Choose a channel to see what’s on now and next.'));$('#subtitle').replaceChildren(new Option(taoText('Use global subtitle default'),'default'),new Option(taoText('Off'),'off'));$('#stop').disabled=true;
      history.replaceState(null,'','#/home');lastRoute='';activatePage('home');
    }
    applyVisibility(visibility);renderTags();renderChannels();
    $('#tag-message').hidden=!data.tag_error;text($('#tag-message'),data.tag_error||'');
    text($('#connection'),taoText('Tvheadend connected')); $('#connection').classList.add('online');
    if(!selected)message('');
    await loadNow();
    if(window.TaoDvr?.canManage())window.TaoDvr.sync(false).catch(()=>{});
    route();
  } catch(error) {if(epoch!==connectionEpoch||requestToken!==catalogGeneration)return;text($('#connection'),taoText('Connection failed'));$('#connection').classList.remove('online');message(error.message+taoText(' Open Connection settings to update your server or sign in.'));text($('#channels'),error.message);}
  finally {if(requestToken===catalogGeneration)$('#refresh').disabled=false;}
}
let nowBusy=false;
async function loadNow() {
  if(nowBusy)return;nowBusy=true;
  const epoch=connectionEpoch;
  try {const data=await api('/api/now',undefined,5000);if(epoch!==connectionEpoch)return;nowEvents=HarbourCatalog.nowMap(data.events);renderChannels();if(selected)watchHeading();}
  catch {} // EPG failure must not prevent live playback.
  finally {nowBusy=false;}
}
let lastWatchEpg=null;
function renderWatchProgrammes() {
  if(!lastWatchEpg||!selected||selected.recording||selected.id!==lastWatchEpg.channel.id)return;
  const {channel,events:items}=lastWatchEpg;
  $('#programmes').replaceChildren();
  if(!items.length){text($('#programmes'),taoText('No program information'));const note=document.createElement('p');note.className='tao-inline-gag';note.lang='zh-Hant';note.textContent=window.TaoGags?.line('no_programme')||'';$('#programmes').append(note);return;}
  for(const e of items){
    const rec=window.TaoDvr?.statusForEvent?window.TaoDvr.statusForEvent(channel.id,e):(e?.dvrState==='recording'||e?.dvrState==='scheduled'?e.dvrState:null);
    const row=document.createElement('article');row.className='programme'+(rec?' rec-'+rec:'');
    const timing=document.createElement('time');timing.textContent=time(e.start)+' – '+time(e.stop);
    const body=document.createElement('div');
    const badges=document.createElement('div');badges.className='programme-badges';
    const current=document.createElement('span');current.className='current';
    const active=e.start<=Date.now()/1000 && e.stop>Date.now()/1000;current.textContent=active?taoText('ON NOW'):taoText('UP NEXT');
    badges.append(current);
    if(rec){
      const badge=document.createElement('span');badge.className='rec-badge rec-'+rec;
      const dot=document.createElement('span');dot.className='rec-dot';dot.setAttribute('aria-hidden','true');
      badge.append(dot,document.createTextNode(rec==='recording'?taoText('Recording now'):taoText('Scheduled to record')));
      badges.append(badge);
    }
    const title=document.createElement('h3');title.textContent=e.title;
    const detail=document.createElement('p');detail.textContent=e.description||e.summary||'';
    body.append(badges,title,detail);
    if(active){const progress=document.createElement('div');progress.className='progress';const bar=document.createElement('i');bar.style.width=Math.max(0,Math.min(100,100*(Date.now()/1000-e.start)/(e.stop-e.start)))+'%';progress.append(bar);body.append(progress);}
    if(window.TaoDvr?.canManage()){
      const actions=document.createElement('div');actions.className='programme-actions';
      const recBtn=document.createElement('button');recBtn.type='button';recBtn.className='subtle';
      recBtn.textContent=active?taoText('● Record program'):taoText('Record once');
      recBtn.onclick=()=>{if(active)window.TaoDvr.recordProgram(channel,e).catch(()=>{});else window.TaoDvr.fromEpg(channel,e,false).catch(err=>message(err.message));};
      actions.append(recBtn);body.append(actions);
    }
    row.append(timing,body);$('#programmes').append(row);
  }
}
async function loadEpg(channel,quiet=false) {
  const epoch=connectionEpoch;
  if(channel.recording){lastWatchEpg=null;$('#programmes').textContent=channel.recording.description||taoText('No programme description.');return;}
  if(!quiet)text($('#programmes'),taoText('Loading programme information…'));
  try {
    const data=await api('/api/epg?channel='+encodeURIComponent(channel.id),undefined,5000);
    if(epoch!==connectionEpoch||selected?.id!==channel.id) return;
    const live=HarbourCatalog.nowMap(data.events)[channel.id];if(live)nowEvents[channel.id]=live;else delete nowEvents[channel.id];renderChannels();watchHeading();
    lastWatchEpg={channel,events:data.events};
    renderWatchProgrammes();
  } catch(error){if(selected?.id===channel.id)text($('#programmes'),error.message);}
}
function fpsLabel(value){const [a,b='1']=String(value).split('/').map(Number);return (a/b).toFixed(3).replace(/\.?0+$/,'');}
function describeSource(data){
 if(data.audio_only)return taoText('Detected source: audio only · AAC 160 kbps output · No video encoding required.');
 if(!data.source_frame_rate)return taoText('Source frame rate not detected. Choose a manual rate if Auto fails.');
 if(!data.scan_known)return taoText('Detected rate: ')+fpsLabel(data.source_frame_rate)+taoText(' fps · Scan type unknown. Choose a manual rate if Auto fails.');
 const source=data.interlaced?Number(data.source_frame_rate.split('/')[0])/Number(data.source_frame_rate.split('/')[1]||1)*2:null;
 const label=data.interlaced?(source.toFixed(3).replace(/\.?0+$/,'')+'i'):(fpsLabel(data.source_frame_rate)+'p');
 if($('#compatibility').value==='ios'){
  let output=source??Number(data.source_frame_rate.split('/')[0])/Number(data.source_frame_rate.split('/')[1]||1);
  return taoText('Detected source: ')+data.width+' × '+data.height+' · '+label+' → '+output.toFixed(3).replace(/\.?0+$/,'')+taoText('p in iPhone / iPad mode');
 }
 if($('#compatibility').value==='oneseg'){
  return taoText('Detected source: ')+data.width+' × '+data.height+' · '+label+taoText(' → 320 × 180 · 15p in 1seg mode');
 }
 if($('#compatibility').value==='hq'){
  let output=source??Number(data.source_frame_rate.split('/')[0])/Number(data.source_frame_rate.split('/')[1]||1);
  return taoText('Detected source: ')+data.width+' × '+data.height+' · '+label+' → '+output.toFixed(3).replace(/\.?0+$/,'')+taoText('p in High quality H.264 mode');
 }
 if($('#compatibility').value==='sd_smooth'){
  let output=Math.min(60,source??Number(data.source_frame_rate.split('/')[0])/Number(data.source_frame_rate.split('/')[1]||1));
  return taoText('Detected source: ')+data.width+' × '+data.height+' · '+label+' → 854 × 480 · '+output.toFixed(3).replace(/\.?0+$/,'')+taoText('p in 480p 50/60fps · 1 Mbps HQ mode');
 }
 if($('#compatibility').value==='sd_low'){
  let rawRate=Number(data.source_frame_rate.split('/')[0])/Number(data.source_frame_rate.split('/')[1]||1);
  let output=rawRate>30?rawRate/2:rawRate;
  return taoText('Detected source: ')+data.width+' × '+data.height+' · '+label+' → 854 × 480 · '+output.toFixed(3).replace(/\.?0+$/,'')+taoText('p in 480p 25/30fps · 1 Mbps HQ mode');
 }
 return taoText('Detected source: ')+data.width+' × '+data.height+' · '+label+(data.interlaced?' → '+source.toFixed(3).replace(/\.?0+$/,'')+taoText('p in Auto'):taoText(' · Native rate in Auto'));
}
async function loadTracks(channel,refresh=false){
 const token=++subtitleGeneration,epoch=connectionEpoch;
 $('#detect-tracks').disabled=true;text($('#subtitle-message'),taoText('Detecting subtitle tracks…'));
 try{
  const data=await api(channel.recording?'/api/recordings/tracks?recording='+channel.id+(refresh?'&refresh=1':''):'/api/tracks?channel='+encodeURIComponent(channel.id)+(refresh?'&refresh=1':''));
  if(token!==subtitleGeneration||epoch!==connectionEpoch||selected?.id!==channel.id)return;
  sourceInfo=data;
  if(channel.recording)updateRecording(data.recording);
  if(data.audio_tracks){
   const previousAudio=$('#audio').value;
   $('#audio').replaceChildren(...Array.from({length:data.audio_tracks},(_,i)=>new Option(taoText('Track ')+(i+1),String(i))));
   $('#audio').value=Number(previousAudio)<data.audio_tracks?previousAudio:'0';
  }
  const previous=$('#subtitle').value;
  $('#subtitle').replaceChildren(new Option(taoText('Use global subtitle default'),'default'),new Option(taoText('Off'),'off'));
  for(const track of data.subtitles){
   const option=new Option(track.label+(track.supported===false?taoText(' · Unavailable on this server'):''),String(track.index));
   option.disabled=track.supported===false;$('#subtitle').add(option);
  }
  $('#subtitle').value=[...$('#subtitle').options].some(o=>o.value===previous&&!o.disabled)?previous:'default';
  text($('#source-format'),describeSource(data));
  const unavailable=data.subtitles.find(track=>track.supported===false);
  text($('#subtitle-message'),data.audio_only?taoText('Radio streams play as audio only. Video and subtitle settings do not apply.'):unavailable?unavailable.unavailable_reason:data.subtitles.some(t=>['eia_608','cea_708'].includes(t.codec))?taoText('ATSC closed captions use synchronized text tracks. Choose CC1 or a CEA-708 service; translation uses the existing server settings. Changing a track restarts playback.'):data.subtitles.length?taoText('Original subtitles preserve broadcast layout and are burned into the video. ARIB bilingual mode uses a synchronized text track. Changing a track restarts playback.'):taoText('No DVB, ARIB or ATSC captions were detected on this channel.'));
  updateProcessingControls();
 }catch(error){if(token===subtitleGeneration&&epoch===connectionEpoch)text($('#subtitle-message'),error.message);}
 finally{if(token===subtitleGeneration)$('#detect-tracks').disabled=false;}
}

function subtitleRequest(){
 const value=$('#subtitle').value;
 return {subtitle:$('#mode').value==='copy'?null:value==='default'?(playbackDefaults.subtitle_mode==='auto'?'auto':null):value==='off'?null:Number(value),subtitle_language:playbackDefaults.subtitle_language};
}
const globalSelectors={mode:'#default-mode',deinterlacer:'#default-deinterlacer',codec:'#default-codec',bitrate_kbps:'#default-bitrate',max_height:'#default-resolution',frame_rate:'#default-frame-rate',compatibility:'#default-compatibility',subtitle_mode:'#default-subtitles',subtitle_language:'#default-subtitle-language',cpu_preset:'#default-cpu-preset',vaapi_quality:'#default-vaapi-quality'};
async function loadPlaybackDefaults(){
 const data=await api('/api/transcoding-defaults');
 globalDefaults=data;playbackDefaults={...data.settings};
 defaultEncoder=data.effective.mode;
 const gpu=TaoDefaults.gpu(data.hardware),option=$('#mode').querySelector('[value="vaapi"]');
 option.disabled=!gpu.selectable;option.textContent=taoText(gpu.label);
 $('#deinterlacer').querySelector('[value="vaapi_bob"]').disabled=!gpu.selectable;
 text($('#gpu-message'),taoText(data.hardware.reason));
 return data;
}
async function openPlaybackDefaults(){
 closeNavigation();$('#playback-defaults-dialog').showModal();
 text($('#defaults-message'),taoText('Loading global settings…'));
 $('#save-playback-defaults').disabled=true;
 $('#global-defaults-fields').disabled=true;
 try{
  const data=await loadPlaybackDefaults();await loadServerStatus();
  for(const [key,selector] of Object.entries(globalSelectors))$(selector).value=String(data.settings[key]);
  text($('#defaults-scope'),taoText('Server-wide · Shared by every account and device')+(data.can_edit?taoText(' · Administrator settings'): taoText(' · Read-only')));
  text($('#defaults-hardware'),taoText(data.hardware.reason)+taoText(' Current defaults: ')+(data.effective.mode==='vaapi'?taoText('Intel GPU encoding'):taoText('CPU encoding'))+' / '+deinterlacerNames[data.effective.deinterlacer]+'.');
  const details=[data.hardware.encode_error?taoText('Encoding check:\n')+data.hardware.encode_error:'',data.hardware.bob_error?taoText('Bob check:\n')+data.hardware.bob_error:''].filter(Boolean).join('\n\n');
  text($('#gpu-diagnostics'),details);$('#gpu-diagnostics-panel').hidden=!details;
  text($('#defaults-message'),taoText('Saved channel choices take priority. Account limits and iPhone / iPad compatibility still apply. Changes apply when starting or reconnecting a channel.'));
  $('#global-defaults-fields').disabled=!data.can_edit;
  $('#save-playback-defaults').disabled=!data.can_edit;
  $('#save-playback-defaults').hidden=!data.can_edit;
 }catch(e){text($('#defaults-message'),taoText('Could not load global settings: ')+e.message);}
}
$('#open-playback-defaults').onclick=$('#watch-playback-defaults').onclick=openPlaybackDefaults;
$('#close-playback-defaults').onclick=$('#cancel-playback-defaults').onclick=()=>$('#playback-defaults-dialog').close();
$('#playback-defaults-form').onsubmit=async event=>{
 event.preventDefault();$('#save-playback-defaults').disabled=true;
 const settings={};
 for(const [key,selector] of Object.entries(globalSelectors))settings[key]=['bitrate_kbps','max_height','vaapi_quality'].includes(key)?Number($(selector).value):$(selector).value;
 try{
  const saved=await api('/api/transcoding-defaults',{revision:globalDefaults.revision,settings});
  globalDefaults=saved;playbackDefaults={...saved.settings};
  $('#playback-defaults-dialog').close();
  if(selected)play(selected,'global-defaults');
 }catch(e){text($('#defaults-message'),e.message);}
 finally{$('#save-playback-defaults').disabled=!globalDefaults?.can_edit;}
};
const translationUI=TaoTranslation.create({api,closeNavigation,sourceLanguage:()=>{const tracks=sourceInfo?.subtitles||[],value=$('#subtitle').value;const chosen=/^\d+$/.test(value)?tracks.find(t=>t.index===Number(value)):tracks.find(t=>['arib_caption','eia_608','cea_708'].includes(t.codec));return chosen?.codec==='arib_caption'?'ja':['eia_608','cea_708'].includes(chosen?.codec)?'en':'auto';}});
const preferenceSelectors={mode:'#mode',codec:'#codec',audio_bitrate_kbps:'#audio-bitrate',bitrate_kbps:'#bitrate',max_height:'#resolution',frame_rate:'#frame-rate',audio:'#audio',subtitle:'#subtitle',compatibility:'#compatibility',deinterlacer:'#deinterlacer',subtitle_translation:'#subtitle-translation'};
function currentPreferences(){const out={};for(const [key,selector] of Object.entries(preferenceSelectors)){const value=$(selector).value;out[key]=key==='subtitle'?(value==='off'?null:value==='default'?'default':Number(value)):['audio_bitrate_kbps','bitrate_kbps','max_height','audio'].includes(key)?Number(value):value;}return out;}
function preferenceKey(channel){if(channel.recording)return 'taohub-recording-settings:'+(identity?.username||'device')+':'+(visibilityState?.scope||'')+':'+channel.id;return 'harbour-playback-v1:'+(visibilityState?.scope||'')+':'+channel.id;}
function applyPlaybackPolicy(){
 if(!identity?.auth_enabled)return;
 const p=identity.limits,compat=$('#compatibility').value,h264Locked=['ios','hq','oneseg'].includes(compat);
 for(const option of $('#codec').options)option.disabled=option.value!=='audio'&&!p.codecs.includes(option.value);
 if($('#codec').value!=='audio'&&!p.codecs.includes($('#codec').value))$('#codec').value=p.codecs[0];
 for(const val of ['ios','hq','oneseg']){const opt=$('#compatibility').querySelector(`[value="${val}"]`);if(opt)opt.disabled=!p.codecs.includes('h264');}
 if(h264Locked&&!p.codecs.includes('h264'))$('#compatibility').value='standard';
 if(['ios','hq','oneseg'].includes($('#compatibility').value)&&$('#codec').value!=='audio')$('#codec').value='h264';
 const sdCompat=['sd_low','sd_smooth'].includes($('#compatibility').value);
 const maximum=Math.min(p.max_bitrate_kbps,$('#compatibility').value==='ios'?4000:sdCompat?1000:40000);
 // Include an exact administrator-set limit even when it is not a preset.
 if(![...$('#bitrate').options].some(o=>Number(o.value)===maximum))$('#bitrate').add(new Option(maximum/1000+' Mbps',maximum));
 for(const option of $('#bitrate').options)option.disabled=Number(option.value)>maximum;
 if(Number($('#bitrate').value)>maximum)$('#bitrate').value=String(maximum);
 for(const option of $('#resolution').options)option.disabled=Number(option.value)>p.max_height;
 if(Number($('#resolution').value)>p.max_height)$('#resolution').value='0';
 for(const option of $('#frame-rate').options)option.disabled=option.value!=='auto'&&Number(option.value.split('/')[0])/Number(option.value.split('/')[1]||1)>p.max_fps;
 if($('#frame-rate').selectedOptions[0]?.disabled)$('#frame-rate').value='auto';
 if($('#mode').value==='copy')$('#mode').value=defaultEncoder==='vaapi'?'vaapi':'cpu';
}
function savePreferences(channel,key){
 channelOverrides=TaoDefaults.changed(channelOverrides,currentPreferences(),key);
 const settings={...channelOverrides};
 text($('#preference-message'),taoText('Saving settings for this channel…'));
 if(identity?.username){
  const account=identity.username;
  preferenceWrites=preferenceWrites.catch(()=>{}).then(()=>api(channel.recording?'/api/recordings/preferences':'/api/preferences',{...(channel.recording?{recording:channel.id}:{channel:channel.id}),settings}));
  preferenceWrites.then(()=>{if(selected?.id===channel.id&&identity?.username===account)text($('#preference-message'),taoText('Saved for ')+account+(channel.recording?taoText(' · This recording'):taoText(' · This channel'))+taoText(' · Shared across devices'));}).catch(e=>{if(selected?.id===channel.id)text($('#preference-message'),taoText('Could not save settings: ')+e.message);});
 }else{try{localStorage.setItem(preferenceKey(channel),JSON.stringify(settings));text($('#preference-message'),channel.recording?taoText('Saved for this recording on this device'):taoText('Saved for this channel on this device'));}catch{text($('#preference-message'),taoText('This browser could not save playback settings.'));}}
}
async function restorePreferences(channel,token){
 preferenceBusy=true;updateProcessingControls();
 await loadPlaybackDefaults();if(token!==generation){preferenceBusy=false;return;}
 let settings=TaoDefaults.channel(globalDefaults.effective,{},isIOS,playbackDefaults,globalDefaults.hardware),failure='';
 channelOverrides={};
 try{
  let saved;
  if(identity?.username){await preferenceWrites.catch(()=>{});saved=(await api(channel.recording?'/api/recordings/preferences?recording='+channel.id:'/api/preferences?channel='+channel.id)).settings;}
  else{try{saved=JSON.parse(localStorage.getItem(preferenceKey(channel))||'{}');}catch{saved={};}}
  channelOverrides=saved&&typeof saved==='object'&&!Array.isArray(saved)?saved:{};
  settings=TaoDefaults.channel(globalDefaults.effective,channelOverrides,isIOS,playbackDefaults,globalDefaults.hardware);
 }catch(e){failure=e.message;}
 if(token!==generation){preferenceBusy=false;return;}
 for(const [key,selector] of Object.entries(preferenceSelectors)){if(['audio','subtitle'].includes(key))continue;const v=String(settings[key]);if(key==='audio_bitrate_kbps'&&!([...$(selector).options].some(o=>o.value===v)))$(selector).add(new Option(settings[key]+' kbps',v));if(key==='bitrate_kbps'&&!([...$(selector).options].some(o=>o.value===v)))$(selector).add(new Option((settings[key]/1000)+' Mbps',v));if([...$(selector).options].some(o=>o.value===v))$(selector).value=v;}
 $('#audio').value='0';applyPlaybackPolicy();
 await loadTracks(channel);
 if(token!==generation){preferenceBusy=false;return;}
 for(const key of ['audio','subtitle']){const selector=preferenceSelectors[key],v=key==='subtitle'&&settings[key]===null?'off':String(settings[key]);if([...$(selector).options].some(o=>o.value===v&&!o.disabled))$(selector).value=v;}
 preferenceBusy=false;updateProcessingControls();
 text($('#preference-message'),failure?taoText('Could not load saved settings: ')+failure:(Object.keys(channelOverrides).length?taoText('Channel overrides'):taoText('Following global defaults'))+(identity?.username?' · '+identity.username+taoText(' · Shared across devices'):channel.recording?taoText(' · Recording overrides saved on this device'):taoText(' · Channel overrides saved on this device')));
 $('#reset-channel-defaults').disabled=!!failure;
}

$('#reset-channel-defaults').onclick=async()=>{
 if(!selected)return;
 const channel=selected;$('#reset-channel-defaults').disabled=true;
 try{
  if(identity?.username){
   preferenceWrites=preferenceWrites.catch(()=>{}).then(()=>api(channel.recording?'/api/recordings/preferences':'/api/preferences',{...(channel.recording?{recording:channel.id}:{channel:channel.id}),settings:{}}));
   await preferenceWrites;
  }else localStorage.removeItem(preferenceKey(channel));
  if(selected?.id===channel.id){channelOverrides={};play(channel,'reset-defaults');}
 }catch(e){text($('#preference-message'),taoText('Could not reset channel settings: ')+e.message);}
 finally{$('#reset-channel-defaults').disabled=false;}
};

function updateProcessingControls(){
 $('#fullscreen-mode').disabled=false;
 applyPlaybackPolicy();
 const compat=$('#compatibility').value;
 const compatible=compat==='ios',oneseg=compat==='oneseg',hq=compat==='hq',sdSmooth=compat==='sd_smooth',sdLow=compat==='sd_low',sdMode=sdSmooth||sdLow,h264Mode=compatible||oneseg||hq,noCopyMode=h264Mode||sdMode;
 const sourceRadio=!!sourceInfo?.audio_only;
 if(sourceRadio)$('#codec').value='audio';
 if(h264Mode&&$('#codec').value==='h265')$('#codec').value='h264';
 $('#codec').querySelector('[value="h265"]').disabled=h264Mode||!!identity?.auth_enabled&&!identity.limits.codecs.includes('h265');
 const radio=sourceRadio||$('#codec').value==='audio';
 $('#audio-bitrate').hidden=!radio;$('#bitrate').hidden=radio;
 const bitrateLabel=$('#bitrate-secret').querySelector('span')||$('#bitrate-secret');
 bitrateLabel.removeAttribute('data-i18n');bitrateLabel.textContent=taoText(radio?'Audio bitrate':'Video bitrate');
 $('#bitrate-secret').setAttribute('aria-label',taoText(radio?'Audio bitrate':'Video bitrate'));
 $('#audio-bitrate').disabled=!radio;
 if($('#mode').value==='vaapi'&&$('#mode').querySelector('[value="vaapi"]').disabled)$('#mode').value='cpu';
 $('#compatibility').disabled=false;$('#mode').disabled=radio;$('#audio').disabled=false;
 if(noCopyMode&&!radio&&$('#mode').value==='copy')$('#mode').value=$('#mode').querySelector('[value="vaapi"]').disabled?'cpu':'vaapi';
 $('#mode').querySelector('[value="copy"]').disabled=(noCopyMode||!!identity?.auth_enabled)&&!radio;
 const copy=$('#mode').value==='copy';
 $('#frame-rate').disabled=copy||radio||oneseg||sdMode;
 $('#subtitle').disabled=copy||radio;
 $('#deinterlacer').disabled=copy||radio;
 $('#subtitle-translation').disabled=copy||radio||!sourceInfo?.subtitles?.some(t=>['arib_caption','eia_608','cea_708'].includes(t.codec));
 text($('#translation-playback-note'),TaoTranslation.notice(sourceInfo,$('#subtitle').value,$('#subtitle-translation').value));
 const gpuAvailable=!$('#mode').querySelector('[value="vaapi"]').disabled;
 $('#deinterlacer').querySelector('[value="vaapi_bob"]').disabled=!gpuAvailable;
 if($('#deinterlacer').value==='vaapi_bob'&&$('#mode').value!=='vaapi')$('#deinterlacer').value='bwdif';
 text($('#deinterlace-message'),copy||radio?taoText('Deinterlacing does not apply to this output.'):$('#deinterlacer').value==='vaapi_bob'?taoText('Intel GPU: VAAPI decode → bob → scale → encode. DVB / ARIB subtitle composition uses CPU and frame transfers. Source codec support is required.'):deinterlacerNames[$('#deinterlacer').value]+taoText(' uses CPU decoding / deinterlacing')+($('#mode').value==='vaapi'?taoText(' and Intel GPU encoding.'):taoText(' and CPU encoding.'))+taoText(' Auto preserves 50 / 59.94 / 60 fps; account limits still apply.'));
 $('#codec').disabled=sourceRadio;$('#bitrate').disabled=copy||radio||oneseg;$('#resolution').disabled=copy||radio||oneseg||sdMode;
 if(preferenceBusy)document.querySelectorAll('.settings select:not(#fullscreen-mode):not(#vlc-stream-mode)').forEach(s=>s.disabled=true);
 const hevc=$('#codec').value==='h265';
 const supported=!!video.canPlayType('video/mp4; codecs="hvc1.1.6.L123.B0"')||!!window.MediaSource?.isTypeSupported('video/mp4; codecs="hvc1.1.6.L123.B0"');
 text($('#codec-message'),radio?taoText('Audio-only AAC output. No video decoding, video encoding or subtitle processing.'):oneseg?taoText('1seg mode: H.264 Main (Level 3.1), 320 × 180, 15 fps, 350 kbps video and 64 kbps AAC for ultra-low data usage. DVB / ARIB subtitles remain available.'):sdSmooth?taoText('480p 50/60fps · 1 Mbps HQ: 854 × 480, field-rate 50 / 59.94 / 60 fps, up to 1 Mbps video and 96 kbps AAC using B-frames, HQ scaling and adaptive quantization. Supports H.264 or HEVC (even sharper at 1 Mbps).'):sdLow?taoText('480p 25/30fps · 1 Mbps HQ: 854 × 480, 25 / 29.97 / 30 fps, up to 1 Mbps video and 96 kbps AAC using B-frames, HQ scaling and adaptive quantization. Supports H.264 or HEVC (even sharper at 1 Mbps).'):hq?taoText('High quality H.264 mode: H.264 High profile, Lanczos scaling, at least 16 Mbps video and 256 kbps AAC. Account limits still apply.'):compatible?taoText('iPhone / iPad mode: H.264 Main, up to 720p / 60 fps and 4 Mbps, AAC-LC. Auto preserves 50 / 59.94 / 60 fps deinterlacing. DVB / ARIB subtitles remain available.'):copy?taoText('Original video keeps the source codec, bitrate and frame rate.'):hevc?(taoText('H.265 requires browser and encoder support. ')+(!supported?taoText('This browser did not report HEVC support; use H.264 if playback fails.'):taoText('Video bitrate is a target, excluding audio and overhead.'))):taoText('Video bitrate is a target, excluding audio and streaming overhead.'));
 if(copy||radio){$('#subtitle').value='off';text($('#subtitle-message'),radio?taoText('Radio streams play as audio only. Video and subtitle settings do not apply.'):taoText('Original video keeps the source frame rate. Select Intel or CPU processing for DVB / ARIB subtitles.'));}
 if(sourceInfo)text($('#source-format'),describeSource(sourceInfo));
}
function handoffToExternal(info){
 if(!session)return;if(selected?.recording){recordingPosition=recordingTime();recordingPaused=true;}externalPlayback=true;clearInterval(heartbeat);heartbeat=null;clearInterval(watchdog);watchdog=null;clearTimeout(startupTimer);startupTimer=null;reconnectRecovery.stop();
 if(hls){hls.destroy();hls=null;}video.pause();video.removeAttribute('src');video.load();captionPlayer?.stop();captionPlayer=null;
 $('#placeholder').hidden=false;$('#play-ready').hidden=true;message(taoText(info?.raw?'Playing original stream in VLC (no transcoding). Use Reconnect to return to TaoHub.':'Playing in an external player. Use Reconnect to return to TaoHub.'));
}
async function release() {
  vlcUI.clear();externalPlayback=false;
  await recordingUI?.close();
  await recordingStop;
  const old=session;session=null;
  await datacast.close();$('#open-data').disabled=true;
  captionPlayer?.stop();captionPlayer=null;
  clearInterval(heartbeat);heartbeat=null;
  clearInterval(watchdog);watchdog=null;clearTimeout(startupTimer);startupTimer=null;
  reconnectRecovery.stop();
  if(hls){hls.destroy();hls=null;}
  video.pause();video.removeAttribute('src');video.load();
  $('#placeholder').hidden=false;
  $('#play-ready').hidden=true;
  audioOnly=false;$('#radio-card').hidden=true;$('#radio-feed').hidden=true;$('#audio-feed').removeAttribute('href');
  if(old) await api('/api/stop',{id:old},5000).catch(()=>{});
}
function playbackInterrupted(error,token){
 if(externalPlayback)return;
 if(token!==generation)return;
 if(!selected?.recording&&reconnectRecovery.interrupt(error.message,token))return;
 fail(error,token);
}
async function fail(error, token) {
  if(token!==generation)return;
  recovery.cancel();gags.dismiss();
  const failureToken=++generation;
  await release();if(failureToken!==generation)return;
  $('#stop').disabled=true;message(error.message);ghost.setState('error',error.message,error.status);
}
function requestPlay(token){
 const promise=video.play();
 if(promise)promise.catch(error=>{
  if(token!==generation||externalPlayback)return;
  $('#play-ready').hidden=false;ghost.setState('ready');
  message(error.name==='NotAllowedError'?taoText('Your stream is ready. Tap Play stream to allow playback with sound.'):taoText('Your stream is ready. Tap Play stream, or use Reconnect if playback does not start.'));
 });
}
async function play(channel,reason='watch',seek=null) {
  if(sleepTimer.check())return;
  const isRecording=!!channel.recording;
  const position=isRecording?(seek??(selected?.id===channel.id?(recordingPaused?recordingPosition:recordingTime()):0)):0;
  recordingPreparing=isRecording;recordingPaused=false;
  const token=++generation;
  const newChannel=selected?.id!==channel.id,switching=!!selected&&newChannel;
  selected=channel;showWatch(channel);if(switching)gags.say('switch');else if(['hevc','sixty'].includes(reason))gags.say(reason);renderChannels();loadEpg(channel);watchHeading();
  if(newChannel){sourceInfo=null;$('#subtitle').replaceChildren(new Option(taoText('Use global subtitle default'),'default'),new Option(taoText('Off'),'off'));}
  text($('#channel-label'),isRecording?'RECORDING':'CH '+channel.number+taoText(' · LIVE'));watchHeading();
  $('#stop').disabled=false;message(taoText('Preparing your stream…'));
  text($('#player-details'),'');
  $('#reconnect').disabled=false;
  ghost.setState('preparing');
  await release();
  if(token!==generation)return;
  recordingOffset=recordingPosition=isRecording?Math.max(0,Math.min(channel.recording.duration-1,position)):0;
  if(isRecording){$('#recording-position').max=String(channel.recording.duration-1);$('#recording-position').value=String(recordingOffset);text($('#recording-time'),recordingUI.clock(recordingOffset)+' / '+recordingUI.clock(channel.recording.duration));}
  recovery.start(token,reason);
  ghost.setState('preparing');
  startupTimer=setTimeout(()=>{if(token===generation)fail(new Error(taoText('The channel did not start in time. Check the connection or try Reconnect.')),token);},90000);
  try {
    let standbyId=null;
    if(vlcUI.mode?.()==='ts'){
      try{
        const raw=await api('/api/vlc-session',isRecording?{recording:channel.id}:{channel:channel.id},8000);
        if(token!==generation){await api('/api/stop',{id:raw.id},5000).catch(()=>{});return;}
        session=standbyId=raw.id;vlcUI.setStream(raw,{early:true});
      }catch{}
    }
    if(token!==generation||(typeof externalPlayback!=='undefined'&&externalPlayback))return;
    if(newChannel||['watch','reconnect','global-defaults','reset-defaults'].includes(reason)){await restorePreferences(channel,token);if(token!==generation||(typeof externalPlayback!=='undefined'&&externalPlayback))return;}
    const data=await api(isRecording?'/api/recordings/play':'/api/play',{...(isRecording?{recording:channel.id,offset:recordingOffset}:{channel:channel.id}),...(standbyId?{replace:standbyId}:{}),subtitle_translation:$('#subtitle-translation').value,mode:$('#mode').value,audio:Number($('#audio').value),frame_rate:$('#frame-rate').value,codec:$('#codec').value,audio_bitrate_kbps:Number($('#audio-bitrate').value)||160,compatibility:$('#compatibility').value,bitrate_kbps:Number($('#bitrate').value),max_height:Number($('#resolution').value),deinterlacer:$('#deinterlacer').value,...subtitleRequest()});
    if(token!==generation){if(!data.passthrough)await api('/api/stop',{id:data.id});return;}
    session=data.id;
    vlcUI.setStream(data,{early:true});
    if(data.passthrough||(typeof externalPlayback!=='undefined'&&externalPlayback))return;
    if(isRecording)updateRecording(data.recording);
    if(sleepTimer.check())return;
    await sleepTimer.sync();if(token!==generation)return;
    let stream;
    for(let i=0;i<50;i++) {
      if(token!==generation||(typeof externalPlayback!=='undefined'&&externalPlayback))return;
      stream=await api('/api/session/'+data.id);
      if(token!==generation||(typeof externalPlayback!=='undefined'&&externalPlayback))return;
      if(stream.error)throw new Error(stream.error);
      if(stream.ready)break;
      await new Promise(resolve=>setTimeout(resolve,1000));
    }
    if(typeof externalPlayback!=='undefined'&&externalPlayback)return;
    if(!stream?.ready)throw new Error(taoText('Stream preparation timed out. Please try again.'));
    vlcUI.setStream(stream);
    audioOnly=!!stream.output?.audio_only;
    $('#open-data').disabled=audioOnly||isRecording;
    $('#radio-card').hidden=!audioOnly;$('#radio-feed').hidden=!audioOnly;gags.radio();
    if(audioOnly){text($('#radio-title'),'廣播電台');$('#audio-feed').href=stream.url;text($('#channel-label'),isRecording?taoText('RADIO · RECORDING'):taoText('RADIO · LIVE'));}
    $('#placeholder').hidden=true;
    const engine=TaoPlayerLayout.hlsEngine({native:!!video.canPlayType('application/vnd.apple.mpegurl'),mse:!!window.Hls?.isSupported(),ios:isIOS,userAgent:navigator.userAgent,vendor:navigator.vendor});
    if(engine==='native') {
      video.src=stream.url;
      video.load();
    } else if(engine==='hlsjs') {
      hls=new Hls({...(isRecording?{startPosition:0,maxLiveSyncPlaybackRate:1}:{}),liveSyncDurationCount:3,maxBufferLength:20,backBufferLength:30,renderTextTracksNatively:!(stream.output?.translation||stream.output?.text_captions)});
      hls.loadSource(stream.url);hls.attachMedia(video);
      hls.on(Hls.Events.ERROR,(_,error)=>{if(error.fatal)playbackInterrupted(new Error(taoText('Playback was interrupted. If using H.265, try H.264; otherwise select the channel to reconnect.')),token);});
    } else {throw new Error(taoText('Playback is not supported in this browser. Try Safari, Chrome, or Firefox.'));}
    message(taoText('Buffering…'));ghost.setState('buffering');
    clearTimeout(startupTimer);startupTimer=setTimeout(()=>{if(token===generation&&video.readyState<2)fail(new Error(taoText('No media arrived from the stream. Check the connection or try Reconnect.')),token);},30000);
    const output=stream.output;
    text($('#player-details'),output?.audio_only?'AAC · '+output.bitrate_kbps+' kbps · '+taoText('Audio only'):output?(output.codec==='h265'?'HEVC':'H.264')+' · '+fpsLabel(output.frame_rate)+' fps · '+(output.bitrate_kbps<1000?output.bitrate_kbps+taoText(' kbps target · '):output.bitrate_kbps/1000+taoText(' Mbps target · '))+(output.compatibility==='ios'?taoText('iPhone / iPad mode'):output.compatibility==='oneseg'?taoText('1seg mode'):output.compatibility==='sd_smooth'?taoText('480p 50/60fps · 1 Mbps HQ mode'):output.compatibility==='sd_low'?taoText('480p 25/30fps · 1 Mbps HQ mode'):output.compatibility==='hq'?taoText('High quality H.264 mode'):taoText('Standard mode'))+' · '+(output.mode==='vaapi'?taoText('Intel GPU encoding'):output.mode==='cpu'?taoText('CPU encoding'):taoText('Original video'))+' · '+(deinterlacerNames[output.deinterlacer]||'BWDIF')+(output.subtitle!==null&&output.subtitle!==undefined?taoText(' · Subtitles on'):''):'');
    if(output?.translation||output?.text_captions)captionPlayer=TaoCaptions.create({video,api,mediaUrl:stream.url,path:'/api/captions/'+data.id,note:$('#translation-playback-note'),warning:$('#translation-warning'),overlay:$('#bilingual-captions'),sourceLanguage:output.caption_language||'ja',translated:!!output.translation});
    recordingPreparing=false;requestPlay(token);
    progressTime=video.currentTime;progressAt=performance.now();
    watchdog=setInterval(()=>{
      if(token!==generation)return;
      if(reconnectSettings.enabled){reconnectRecovery.sample({active:!!session&&!selected?.recording,paused:video.paused,hidden:document.hidden,time:video.currentTime,token});return;}
      if(video.paused||document.hidden){progressAt=performance.now();return;}
      if(Math.abs(video.currentTime-progressTime)>0.1){progressTime=video.currentTime;progressAt=performance.now();return;}
      if(performance.now()-progressAt>15000){$('#play-ready').hidden=false;message(taoText('Playback is stalled. Tap Play stream or Reconnect. Try iPhone / iPad mode if Standard mode stalls.'));ghost.setState('stalled');}
    },1000);
    heartbeat=setInterval(async()=>{try{const state=await api('/api/session/'+data.id);if(state.error)throw new Error(state.error);}catch(e){playbackInterrupted(e,token);}},15000);
  }catch(error){recordingPreparing=false;await fail(error,token);}
}
video.addEventListener('playing',()=>{if(externalPlayback)return;if(!session)return;clearTimeout(startupTimer);startupTimer=null;reconnectRecovery.recovered();ghost.setState('playing');gags.radio();gags.sayText(recovery.played(generation));rememberChannel();message(selected?.recording?taoText('Watching recording'):(audioOnly?taoText('Listening live'):taoText('Watching live'))+taoText(' · Playback includes a buffer delay'));$('#play-ready').hidden=true;progressAt=performance.now();});
video.addEventListener('waiting',()=>{if(externalPlayback)return;if(session){message(taoText('Buffering…'));ghost.setState('buffering');}});
video.addEventListener('error',()=>{if(externalPlayback)return;if(session&&!selected?.recording)playbackInterrupted(new Error(taoText('Playback was interrupted. If using H.265, try H.264; otherwise select the channel to reconnect.')),generation);});
video.addEventListener('ended',()=>{if(externalPlayback)return;if(session&&!selected?.recording)playbackInterrupted(new Error(taoText('The live stream ended unexpectedly.')),generation);});
video.addEventListener('pause',()=>{if(externalPlayback)return;
 if(selected?.recording&&session&&!recordingPreparing){recordingPosition=recordingTime();recordingPaused=true;++generation;const old=session;session=null;clearInterval(heartbeat);clearInterval(watchdog);captionPlayer?.stop();captionPlayer=null;recordingStop=api('/api/stop',{id:old},5000).catch(()=>{});message(taoText('Paused · Resume from ')+recordingUI.clock(recordingPosition));ghost.setState('paused');}
 else if(session){message(taoText('Paused · Resume or press LIVE to catch up'));ghost.setState('paused');gags.radio();}
});
video.addEventListener('play',()=>{if(externalPlayback)return;if(selected?.recording&&recordingPaused&&!recordingPreparing)play(selected,'resume',recordingPosition>=selected.recording.duration-1?0:recordingPosition);});
video.addEventListener('timeupdate',()=>{if(!selected?.recording||recordingPreparing||recordingEditing||recordingPaused)return;recordingPosition=recordingTime();$('#recording-position').value=String(recordingPosition);text($('#recording-time'),recordingUI.clock(recordingPosition)+' / '+recordingUI.clock(selected.recording.duration));});
video.addEventListener('ended',()=>{if(selected?.recording){recordingPosition=selected.recording.duration;recordingPaused=true;message(taoText('Recording finished. Press Play to watch again.'));}});
$('#recording-position').oninput=()=>{recordingEditing=true;text($('#recording-time'),recordingUI.clock(Number($('#recording-position').value))+' / '+recordingUI.clock(selected?.recording?.duration));};
$('#recording-position').onchange=()=>{recordingEditing=false;if(selected?.recording)play(selected,'seek',Number($('#recording-position').value));};
$('#recording-back').onclick=()=>{if(selected?.recording)play(selected,'seek',Math.max(0,(recordingPaused?recordingPosition:recordingTime())-30));};
$('#recording-forward').onclick=()=>{if(selected?.recording)play(selected,'seek',Math.min(selected.recording.duration-1,(recordingPaused?recordingPosition:recordingTime())+30));};
$('#recordings-back').onclick=()=>navigatePage('recordings');
video.addEventListener('error',()=>{if(session&&video.error&&selected?.recording)fail(new Error(taoText('Unable to decode this stream. Try iPhone / iPad mode, or select Reconnect.')),generation);});
async function stopPlayback(slept=false){sleepTimer.cancel();const token=++generation;await release();if(token!==generation)return;$('#stop').disabled=true;message(taoText(slept?'Sleep timer finished. Playback stopped.':'Playback stopped.'));ghost.setState('stopped');}
$('#stop').onclick=()=>stopPlayback();
$('#play-ready').onclick=()=>{if(session)requestPlay(generation);};
$('#reconnect').onclick=()=>{if(selected)play(selected,'reconnect');};
$('#compatibility').onchange=()=>{
 const compat=$('#compatibility').value;
 if(['ios','hq','oneseg','sd_low','sd_smooth'].includes(compat)&&$('#mode').value==='copy')$('#mode').value=$('#mode').querySelector('[value="vaapi"]').disabled?'cpu':'vaapi';
 if(compat==='hq'&&Number($('#bitrate').value)<16000){const hqOpt=$('#bitrate').querySelector('[value="16000"]');if(hqOpt&&!hqOpt.disabled)$('#bitrate').value='16000';}
 if(['sd_low','sd_smooth'].includes(compat)&&Number($('#bitrate').value)>1000){const sdOpt=$('#bitrate').querySelector('[value="1000"]');if(sdOpt&&!sdOpt.disabled)$('#bitrate').value='1000';}
 updateProcessingControls();if(selected){savePreferences(selected,'compatibility');play(selected,'settings');}
};
$('#mode').onchange=$('#audio').onchange=$('#frame-rate').onchange=$('#subtitle').onchange=$('#codec').onchange=$('#audio-bitrate').onchange=$('#bitrate').onchange=$('#resolution').onchange=$('#deinterlacer').onchange=event=>{if(event.target.id==='mode'&&!Object.hasOwn(channelOverrides,'deinterlacer'))$('#deinterlacer').value=$('#mode').value==='vaapi'&&playbackDefaults.deinterlacer==='auto'&&globalDefaults?.hardware.bob_available!==false?'vaapi_bob':playbackDefaults.deinterlacer==='auto'?'bwdif':playbackDefaults.deinterlacer;if(event.target.id==='deinterlacer'&&$('#deinterlacer').value==='vaapi_bob')$('#mode').value='vaapi';updateProcessingControls();const cue=event.target.id==='codec'&&$('#codec').value==='h265'?'hevc':event.target.id==='frame-rate'&&['60','60000/1001'].includes($('#frame-rate').value)?'sixty':'settings';if(selected){savePreferences(selected,Object.keys(preferenceSelectors).find(k=>preferenceSelectors[k]==='#'+event.target.id));play(selected,cue);}};
$('#subtitle-translation').onchange=()=>{updateProcessingControls();if(selected){savePreferences(selected,'subtitle_translation');play(selected,'settings');}};
$('#detect-tracks').onclick=()=>{if(selected)loadTracks(selected,true);};
$('#channel-tag').onchange=()=>{homeLimit=48;renderTagChips();renderLibraryTags();renderChannels();};
$('#search').oninput=()=>{if(homePage!=='search'){homeLimit=48;renderChannels();}};$('#refresh').onclick=async()=>{await loadChannels(true);guide.refresh();searchUI.refresh();};
function visibilityRows(){
 const search=$('#visibility-search').value.trim().toLowerCase(),tag=$('#visibility-tag').value;
 return allChannels.filter(c=>(tag==='all'||(tag==='untagged'?!(c.tags||[]).length:(c.tags||[]).includes(tag)))&&(c.name.toLowerCase().includes(search)||String(c.number).includes(search)));
}
function renderVisibility(){
 const rows=visibilityRows();
 $('#visibility-list').replaceChildren();
 text($('#visibility-count'),rows.length+taoText(' matching · ')+allChannels.filter(c=>!hiddenDraft.has(c.id)).length+taoText(' shown'));
 if(!rows.length)text($('#visibility-list'),taoText('No matching channels.'));
 for(const channel of rows){
  const label=document.createElement('label');label.className='visibility-row';
  const checkbox=document.createElement('input');checkbox.type='checkbox';checkbox.checked=!hiddenDraft.has(channel.id);checkbox.setAttribute('aria-label',taoText('Show ')+channel.name);
  checkbox.onchange=()=>{checkbox.checked?hiddenDraft.delete(channel.id):hiddenDraft.add(channel.id);text($('#visibility-count'),rows.length+taoText(' matching · ')+allChannels.filter(c=>!hiddenDraft.has(c.id)).length+taoText(' shown'));};
  const number=document.createElement('span');number.className='visibility-number';number.textContent=channel.number||'—';
  const name=document.createElement('span');name.textContent=channel.name;
  label.append(checkbox,number,name);$('#visibility-list').append(label);
 }
}
$('#open-channels').onclick=$('#manage-channels').onclick=async()=>{
 closeNavigation();const epoch=connectionEpoch;$('#open-channels').disabled=$('#manage-channels').disabled=true;
 try{
 const data=await api('/api/channel-visibility');if(epoch!==connectionEpoch)return;
 applyVisibility(data);visibilityEditor={scope:data.scope,revision:data.revision};$('#save-visibility').disabled=false;
 hiddenDraft=new Set(data.hidden);$('#visibility-search').value='';
 $('#visibility-tag').replaceChildren(new Option(taoText('All tags'),'all'));
 for(const tag of allTags)$('#visibility-tag').add(new Option(tag.name,tag.id));
 $('#visibility-tag').add(new Option('Untagged','untagged'));
 $('#visibility-tag').value=$('#channel-tag').value;
 text($('#visibility-message'),taoText('Uncheck to hide · Check to show · Save changes to sync every device.'));renderVisibility();$('#channels-dialog').showModal();
 }catch(error){message(error.message);}
 finally{$('#open-channels').disabled=$('#manage-channels').disabled=false;}
};
$('#close-channels').onclick=$('#cancel-channels').onclick=()=>$('#channels-dialog').close();
$('#channels-dialog').addEventListener('cancel',event=>{if(visibilitySaving)event.preventDefault();});
$('#visibility-search').oninput=$('#visibility-tag').onchange=renderVisibility;
$('#show-filtered').onclick=()=>{for(const c of visibilityRows())hiddenDraft.delete(c.id);renderVisibility();};
$('#hide-filtered').onclick=()=>{for(const c of visibilityRows())hiddenDraft.add(c.id);renderVisibility();};
$('#import-visibility').onclick=()=>{hiddenDraft=new Set(legacyVisibility);renderVisibility();text($('#visibility-message'),taoText('Previous browser choices loaded. Save to apply them to every device.'));};
$('#channels-form').onsubmit=async event=>{
 event.preventDefault();
 if(visibilitySaving)return;
 visibilitySaving=true;
 const controls=[...$('#channels-form').querySelectorAll('button,input,select')];controls.forEach(c=>c.disabled=true);
 text($('#visibility-message'),taoText('Saving shared channel settings…'));
 try{
  const newlyHidden=[...hiddenDraft].some(id=>!hiddenChannels.has(id));
  const data=await api('/api/channel-visibility',{...visibilityEditor,hidden:[...hiddenDraft]});
  applyVisibility(data);renderTags();renderChannels();$('#channels-dialog').close();if(newlyHidden)gags.say('hidden');
 }catch(error){
  if(error.status===409){
   try{const data=await api('/api/channel-visibility');applyVisibility(data);visibilityEditor={scope:data.scope,revision:data.revision};hiddenDraft=new Set(data.hidden);renderVisibility();text($('#visibility-message'),taoText('Settings changed on another device. Latest choices loaded; review them and save again.'));}
   catch{text($('#visibility-message'),taoText('Unable to reload shared settings. Close and reopen Show / hide channels before saving.'));visibilityEditor=null;}
  }else text($('#visibility-message'),error.message);
 }finally{visibilitySaving=false;controls.forEach(c=>c.disabled=false);if(!visibilityEditor)$('#save-visibility').disabled=true;}
};
document.querySelectorAll('[data-filter]').forEach(button=>button.onclick=()=>{filter=button.dataset.filter;document.querySelectorAll('[data-filter]').forEach(b=>{b.classList.toggle('active',b===button);b.setAttribute('aria-pressed',String(b===button));});renderChannels();});
// Native iOS playback may outlive the page during fullscreen / app transitions.
// Explicit Stop and the server's idle reaper own teardown; pagehide is not Stop.
function clock(){
 const now=Date.now()/1000,zone=activeTz();
 text($('#clock'),globalThis.TaoTimezone?.formatClockHeader?globalThis.TaoTimezone.formatClockHeader(now,zone,globalThis.TaoI18n?.language):new Date(now*1000).toLocaleString(globalThis.TaoI18n?.language||'en-GB',{timeZone:zone,month:'long',day:'numeric',weekday:'long'})+'\n'+new Date(now*1000).toLocaleTimeString(globalThis.TaoI18n?.language||'en-GB',{timeZone:zone,hour:'2-digit',minute:'2-digit',hour12:false}));
}
globalThis.TaoTimezone?.onChange?.(()=>{clock();render();watchDetails();});
clock();setInterval(clock,30000);
async function init() {
 try {
  identity=await HarbourAccess.init();window.TaoDvr?.access();window.TaoDvr?.loadSettings?.().catch(()=>{});
  if(window.TaoServers&&!await window.TaoServers.bootstrap(identity))return;
  await loadServerStatus();await loadPlaybackDefaults();
  const config=await api('/api/settings');
  loadLegacyVisibility(config.url);
  applyConnectionForm(config);
  configured=config.configured;
  text($('#source'),config.url||taoText('NO TVHEADEND SERVER CONFIGURED'));
  if(configured)loadChannels();
  else {text($('#connection'),taoText('Setup required'));message(taoText('Open Connection settings to add your Tvheadend server.'));text($('#channels'),taoText('Add a Tvheadend connection to load channels.'));if(identity.role==='admin')$('#connection-dialog').showModal();}
 }catch(error){message(error.message);}
}
function applyConnectionForm(config){
 savedIdentity=config;
 $('#tvh-url').value=config.url;
 $('#tvh-user').value=config.username||'';
 $('#tvh-password').value='';
 $('#clear-password').checked=false;
 text($('#password-state'),config.has_password?taoText('saved on server'):taoText('optional'));
}
function updatePasswordState(){
 const same=savedIdentity && $('#tvh-url').value.trim().replace(/\/+$/,'')===savedIdentity.url && $('#tvh-user').value===savedIdentity.username;
 text($('#password-state'),same && savedIdentity.has_password?taoText('saved on server'):taoText('optional'));
}
$('#tvh-url').addEventListener('input',updatePasswordState);
$('#tvh-user').addEventListener('input',updatePasswordState);
function connectionBody(){return {url:$('#tvh-url').value.trim(),username:$('#tvh-user').value,password:$('#tvh-password').value,clear_password:$('#clear-password').checked};}
function formMessage(value,success=false){text($('#settings-message'),value);$('#settings-message').classList.toggle('success',success);}
function busySettings(busy){$('#test-connection').disabled=busy;$('#save-connection').disabled=busy;$('#close-settings').disabled=busy;}
$('#open-settings').onclick=async()=>{
 closeNavigation();try{applyConnectionForm(await api('/api/settings'));formMessage(taoText('Test the connection, then save your settings.'));$('#connection-dialog').showModal();}
 catch(error){message(error.message);}
};
$('#close-settings').onclick=()=>{$('#tvh-password').value='';$('#connection-dialog').close();};
$('#connection-dialog').addEventListener('close',()=>{$('#tvh-password').value='';});
$('#test-connection').onclick=async()=>{
 if(!$('#connection-form').reportValidity())return;
 const candidate=connectionBody();busySettings(true);formMessage(taoText('Testing your Tvheadend connection…'));
 try{const result=await api('/api/settings/test',candidate);formMessage(result.message+taoText(' Settings have not been saved.'),true);}
 catch(error){formMessage(error.message);}
 finally{busySettings(false);}
};
$('#connection-form').onsubmit=async event=>{
 event.preventDefault();const candidate=connectionBody();busySettings(true);formMessage(taoText('Saving connection settings…'));
 try{
  const result=await api('/api/settings',candidate);
  loadLegacyVisibility(result.url);visibilityState=null;catalogRevision=null;hiddenChannels=new Set();
  ++generation;++connectionEpoch;await release();
  selected=null;sourceInfo=null;updateProcessingControls();allChannels=[];allTags=[];nowEvents={};configured=true;++subtitleGeneration;
  renderTags();text($('#source-format'),taoText('Auto detects frame rate and interlacing before playback.'));
  $('#subtitle').replaceChildren(new Option(taoText('Use global subtitle default'),'default'),new Option(taoText('Off'),'off'));$('#detect-tracks').disabled=true;
  text($('#subtitle-message'),taoText('Select a channel to detect DVB / ARIB subtitles.'));
  text($('#watch-title'),taoText('Ready when you are'));text($('#channel-label'),taoText('LIVE TELEVISION'));$('#stop').disabled=true;
  text($('#programmes'),taoText('Choose a channel to see what’s on now and next.'));
  text($('#source'),result.url);applyConnectionForm(result);
  $('#connection-dialog').close();lastRoute='';history.replaceState(null,'','#/home');activatePage('home');await loadChannels();
 }catch(error){formMessage(error.message);}
 finally{busySettings(false);}
};
async function loadServerStatus(){try{const s=await api('/api/status');
 text($('#defaults-codecs'),taoText('Media decoder capabilities')+' · '+taoText(s.broadcast_decoders?.avs_plus_advertised?'AVS+ decoder available.':'AVS+ decoder unavailable. The ordinary bundled FFmpeg supports AVS JiZhun only. An AVS+ capable FFmpeg and matching FFprobe are required; selecting Intel GPU does not add this decoder.'));
 if(!s.ffmpeg_available)message(taoText('FFmpeg is not installed on the TaoHub server.'));
}catch{} }
let homePage='home',homeLimit=48;
let recentIds=[];
recordingUI=TaoRecordings.create({api,selected:()=>selected,watch:row=>playRecording(row)});
TaoDvr.mount({api,identity:()=>identity,onReloadFinished:()=>recordingUI.open(false),onStateChange:()=>{recordingUI.render();guide.renderDvr?.();searchUI.renderDvr?.();renderWatchProgrammes?.();},getLiveContext:()=>({channel:selected&&!selected.recording?selected:null,event:selected&&!selected.recording?activeEvent(selected):null,notify:message})});
const guide=TaoGuide.create({remote:()=>{mobileRemote.show();if(session&&!audioOnly&&!datacast.active)datacast.open(session);},api,channels:()=>allChannels,tags:()=>allTags,hidden:()=>hiddenChannels,favourites:()=>favourites,selected:()=>selected?.recording?null:selected,scope:()=>connectionEpoch+':'+(visibilityState?.scope||'')+':'+(catalogRevision||''),watch:channel=>play(channel),fullGuide:()=>navigatePage('guide')});
const searchUI=TaoSearch.create({api,channels:()=>allChannels,tags:()=>allTags,hidden:()=>hiddenChannels,favourites:()=>favourites,nowEvents:()=>nowEvents,scope:()=>connectionEpoch+':'+(visibilityState?.scope||'')+':'+(catalogRevision||''),watch:channel=>play(channel),showDetail:(channel,event)=>guide.detail(channel,event),jumpToGuide:start=>navigatePage('guide').then(()=>guide.jumpTo(start)),openSearchPage:hash=>navigateSearch(hash),onHashSync:hash=>{lastRoute=hash;}});
function syncWatchTag(){
 const source=$('#channel-tag'),target=$('#watch-channel-tag');
 const signature=[...source.options].map(o=>o.value+'|'+o.textContent).join('\n');
 if(target.dataset.options!==signature){target.replaceChildren(...[...source.options].map(o=>new Option(o.textContent,o.value)));target.dataset.options=signature;}
 target.value=source.value;
}
function renderLibraryTags(){
 const query=$('#library-tag-search').value.trim().toLocaleLowerCase(),visible=visibleChannels();
 const counts=new Map();for(const c of visible)for(const tag of c.tags||[])counts.set(tag,(counts.get(tag)||0)+1);
 text($('#library-tag-count'),allTags.length);$('#library-tags').replaceChildren();
 const choices=[...allTags];if(visible.some(c=>!(c.tags||[]).length))choices.push({id:'untagged',name:taoText('Untagged')});
 for(const tag of choices.filter(t=>t.name.toLocaleLowerCase().includes(query))){
  const b=document.createElement('button');b.type='button';b.className='nav-item library-tag';
  const label=document.createElement('span');label.textContent=tag.name;const count=document.createElement('small');count.textContent=tag.id==='untagged'?visible.filter(c=>!(c.tags||[]).length).length:counts.get(tag.id)||0;
  b.append(label,count);b.setAttribute('aria-pressed',String($('#channel-tag').value===tag.id));
  b.onclick=()=>{$('#channel-tag').value=tag.id;filter='all';document.querySelectorAll('[data-filter]').forEach(el=>{el.classList.toggle('active',el.dataset.filter==='all');el.setAttribute('aria-pressed',String(el.dataset.filter==='all'));});renderTagChips();renderLibraryTags();renderChannels();navigatePage('channels');};
  $('#library-tags').append(b);
 }
 if(!$('#library-tags').children.length)text($('#library-tags'),allTags.length?taoText('No matching tags.'):taoText('No channel tags available.'));
}
$('#library-tag-search').oninput=renderLibraryTags;
$('#watch-channel-tag').onchange=()=>{$('#channel-tag').value=$('#watch-channel-tag').value;homeLimit=48;renderTagChips();renderLibraryTags();renderChannels();};

function historyKey(){return 'harbour-recent-channels:'+(visibilityState?.scope||'');}
function loadRecent(){try{const stored=JSON.parse(localStorage.getItem(historyKey())||'[]');recentIds=Array.isArray(stored)?stored.filter(x=>typeof x==='string'&&/^[a-f0-9]{32}$/.test(x)).slice(0,50):[];}catch{recentIds=[];}}
function rememberChannel(){
 if(!selected||selected.recording)return;recentIds=[selected.id,...recentIds.filter(id=>id!==selected.id)].slice(0,50);
 try{localStorage.setItem(historyKey(),JSON.stringify(recentIds));}catch{}
}
function activeEvent(channel){return HarbourCatalog.current(nowEvents[channel.id]);}
function watchHeading(){
 if(!selected)return;window.TaoRetro?.update({id:selected.id,number:selected.recording?'REC':selected.number,name:selected.recording?.channel_name||selected.name,title:selected.recording?.title||activeEvent(selected)?.title||'',recording:!!selected.recording,schedule:!selected.recording&&activeEvent(selected)?time(activeEvent(selected).start)+' – '+time(activeEvent(selected).stop):''});if(selected.recording){text($('#watch-title'),selected.recording.title);text($('#watch-channel'),selected.recording.channel_name+' · '+new Date(selected.recording.start*1000).toLocaleString(globalThis.TaoI18n?.language||'en-GB',{timeZone:activeTz()}));document.title=selected.recording.title+' · TaoHub';window.TaoDvr?.updateLiveControls?.();return;}const e=activeEvent(selected);text($('#watch-title'),e?.title||selected.name);
 text($('#watch-channel'),selected.name+(e?' · '+time(e.start)+' – '+time(e.stop):''));
 const fav=favourites.has(selected.id);text($('#watch-favourite'),fav?taoText('★ Favourited'):taoText('☆ Favourite'));$('#watch-favourite').setAttribute('aria-pressed',String(fav));
 document.title=(e?.title||selected.name)+' · TaoHub';
 window.TaoDvr?.updateLiveControls?.();
}
function toggleFavourite(channel){
 favourites.has(channel.id)?favourites.delete(channel.id):favourites.add(channel.id);
 try{localStorage.setItem(window.TaoServers?.key('harbour-favourites')||'harbour-favourites',JSON.stringify([...favourites]));}catch{}
 renderChannels();if(selected)watchHeading();guide.changed();searchUI.changed();if(favourites.has(channel.id))gags.say('favourite');
}
function closeNavigation(){
 const wasOpen=$('#sidebar').classList.contains('open');document.body.classList.remove('drawer-open');$('#sidebar').classList.remove('open');$('#sidebar').inert=true;$('#nav-backdrop').hidden=true;$('#menu-toggle').setAttribute('aria-expanded','false');
 for(const el of [$('.topbar'),$('.site-nav'),$('main')])el.inert=false;
 if(wasOpen)$('#menu-toggle').focus({preventScroll:true});
}
function openNavigation(){
 document.body.classList.add('drawer-open');$('#sidebar').classList.add('open');$('#sidebar').inert=false;$('#nav-backdrop').hidden=false;$('#menu-toggle').setAttribute('aria-expanded','true');
 for(const el of [$('.topbar'),$('.site-nav'),$('main')])el.inert=true;
 $('#close-menu').focus({preventScroll:true});
}
function activatePage(page,hash){
 gags.dismiss();
 if(page!=='watch')ghost.setState('idle');
 if(page!=='watch'){document.body.classList.remove('watching-recording');$('#watch-recording-panel').hidden=true;}
 homePage=page;$('#recordings-view').hidden=page!=='recordings';$('#status-view').hidden=page!=='status';$('#home-view').hidden=page==='watch'||page==='guide'||page==='recordings'||page==='search'||page==='status';$('#watch-view').hidden=page!=='watch';$('#guide-view').hidden=page!=='guide';$('#search-view').hidden=page!=='search';$('.browse-bar').hidden=page==='watch'||page==='guide'||page==='recordings'||page==='search'||page==='status';document.body.dataset.page=page;guide.close();if(page!=='search')searchUI.close();
 document.querySelectorAll('[data-page]').forEach(b=>{b.classList.toggle('active',b.dataset.page===page);b.setAttribute('aria-current',b.dataset.page===page?'page':'false');});
 closeNavigation();
 if(page!=='recordings')recordingUI.close();
 if(page!=='status')window.TaoTvhStatus?.close();
 if(page==='recordings'){document.title=taoText('Recordings · TaoHub');recordingUI.open();}else if(page==='status'){document.title=taoText('Tvheadend status · TaoHub');window.TaoTvhStatus?.open();}else if(page==='guide'){document.title=taoText('Programme guide · TaoHub');guide.open();}else if(page==='search'){document.title=taoText('Search · TaoHub');searchUI.open(hash);}else if(page!=='watch'){document.title=taoText('TaoHub · Live now');renderHome();}else if(!selected?.recording)guide.watch();
}
async function navigateSearch(hash,push=true){
 const token=++generation;await release();if(token!==generation)return;selected=null;sourceInfo=null;homeLimit=48;
 const target=hash&&hash.startsWith('#/search')?hash:'#/search';
 if(push&&location.hash!==target)history.pushState(null,'',target);
 lastRoute=location.hash||target;
 activatePage('search',target);window.scrollTo({top:0});
}
async function navigatePage(page,push=true){
 if(page==='search')return navigateSearch(searchUI.buildHash(),push);
 if(page==='status'&&HarbourAccess.current?.role!=='admin')page='home';
 if(!['home','channels','fav','recent','guide','recordings','status'].includes(page))page='home';
 const token=++generation;await release();if(token!==generation)return;selected=null;sourceInfo=null;homeLimit=48;
 if(push&&location.hash!=='#/'+page)history.pushState(null,'','#/'+page);
 lastRoute=location.hash||'#/home';
 activatePage(page);renderTagChips();window.scrollTo({top:0});
}
function showWatch(channel){
 $('#watch-view').setAttribute('aria-label',channel.recording?taoText('Watch recorded television'):taoText('Watch live television'));video.setAttribute('aria-label',channel.recording?taoText('Recorded programme'):taoText('Live television'));text($('#watch-schedule-title'),channel.recording?taoText('Recording details'):taoText('Now & next'));text($('#reset-channel-defaults'),channel.recording?taoText('Use global defaults for this recording'):taoText('Use global defaults for this channel'));
 if(channel.recording&&$('.player-shell').dataset.recording!=='true')$('.playback-settings').open=true;
 $('#recording-download').hidden=!channel.recording;if(channel.recording)$('#recording-download').href=window.TaoServers?.url('/api/recordings/download?recording='+channel.recording.id)||'/api/recordings/download?recording='+channel.recording.id;else $('#recording-download').removeAttribute('href');
 document.body.classList.toggle('watching-recording',!!channel.recording);$('.player-shell').dataset.recording=channel.recording?'true':'false';$('#recording-timeline').hidden=!channel.recording;$('#watch-recording-panel').hidden=!channel.recording;if(channel.recording){mobileRemote.dismiss(false);recordingUI.sidebar();}
 activatePage('watch');$('#app-notice').hidden=true;
 window.TaoDvr?.onLiveChannelChange?.(channel);
 const hash='#/'+(channel.recording?'recording/':'watch/')+channel.id;if(location.hash!==hash)history.pushState(null,'',hash);
 lastRoute=hash;
 window.scrollTo({top:0});
}
let lastRoute='';
function route(){
 if(!channelsLoaded)return;
 const hash=location.hash||'#/home';if(hash===lastRoute)return;lastRoute=hash;
 const recording=/^#\/recording\/([a-f0-9]{32})$/.exec(hash);
 if(recording){const expected=hash;recordingUI.find(recording[1]).then(row=>{if(location.hash!==expected)return;if(row)playRecording(row);else {navigatePage('recordings');message(taoText('This recording is unavailable for your account.'));}});return;}
 const match=/^#\/watch\/([a-f0-9]{32})$/.exec(hash);
 if(match){const channel=visibleChannels().find(c=>c.id===match[1]);if(channel){if(selected?.id!==channel.id||homePage!=='watch')play(channel);return;}}
 if(hash==='#/search'||hash.startsWith('#/search?')){navigateSearch(hash,false);return;}
 navigatePage(hash.slice(2),false);
}
function renderTagChips(){
 syncWatchTag();
 $('#top-favourites').setAttribute('aria-current',homePage==='fav'?'page':'false');
 const active=$('#channel-tag').value;$('#tag-chips').replaceChildren();
 const favourite=document.createElement('button');favourite.className='tag-chip';favourite.textContent=taoText('☆ Favourites');favourite.setAttribute('aria-pressed',String(homePage==='fav'));favourite.onclick=()=>navigatePage('fav');$('#tag-chips').append(favourite);
 const choices=[{id:'all',name:taoText('All')},...allTags.filter(t=>visibleChannels().some(c=>(c.tags||[]).includes(t.id))).slice(0,14)];
 for(const tag of choices){const b=document.createElement('button');b.type='button';b.className='tag-chip';b.textContent=tag.name;b.setAttribute('aria-pressed',String(active===tag.id));b.onclick=()=>{$('#channel-tag').value=tag.id;homeLimit=48;renderTagChips();renderLibraryTags();renderChannels();};$('#tag-chips').append(b);}
}
function renderHome(){
 const titles={home:[taoText('Live now'),taoText("Your next programme is already on.")],channels:[taoText('All channels'),taoText('Every visible channel, with what’s on right now.')],fav:[taoText('Favourites'),taoText('Current programmes on your favourite channels.')],recent:[taoText('Recently watched'),taoText('Your recent channels. Select one to join its current live broadcast.')]};
 const [heading,subtitle]=titles[homePage]||titles.home;
 text($('#home-title'),heading);text($('#home-subtitle'),subtitle);$('#home-gag').hidden=homePage!=='home';$('#home-sort').disabled=homePage==='recent';
 const rows=HarbourCatalog.rows(allChannels,nowEvents,{hidden:hiddenChannels,favourites,recent:recentIds,page:homePage,tag:$('#channel-tag').value,query:$('#search').value,sort:$('#home-sort').value});
 text($('#home-count'),taoFormat(rows.length===1?'{count} live channel':'{count} live channels',{count:rows.length}));$('#programme-grid').replaceChildren();
 $('#load-more').hidden=rows.length<=homeLimit;
 if(!rows.length){const empty=document.createElement('div');empty.className='empty-state';empty.textContent=!configured?taoText('Connect your Tvheadend server to load programmes.'):!allChannels.length?(channelsLoaded?taoText('No channels are available for your account. Ask an administrator to review channel access.'):taoText('Loading your channels…')):homePage==='fav'&&!favourites.size?taoText('Star a channel to see its live programmes here.'):homePage==='recent'&&!recentIds.length?taoText('The channels you watch will appear here.'):taoText('No matching programmes. Try another search or show more channels.');
 if(!configured){const b=document.createElement('button');b.type='button';b.className='primary';b.textContent=taoText('Connection settings');b.onclick=()=>$('#open-settings').click();empty.append(document.createElement('br'),b);}$('#programme-grid').append(empty);return;}
 const shades=['#24201b','#1c2528','#27211e','#21231e','#282126','#1d232a'];
 for(const {channel:c,event:e} of rows.slice(0,homeLimit)){
  const article=document.createElement('article');article.className='programme-card';
  const open=document.createElement('button');open.type='button';open.className='programme-open';open.setAttribute('aria-label',taoFormat('Watch {programme} on {channel}',{programme:e?.title||c.name,channel:c.name}));open.onclick=()=>play(c);
  const thumb=document.createElement('div');thumb.className='programme-thumb';thumb.style.setProperty('--art-bg',shades[Math.abs(Math.trunc(Number(c.number)||c.id.charCodeAt(0)))%shades.length]);
  const fallback=document.createElement('div');fallback.className='thumb-fallback';const large=document.createElement('strong');large.textContent=c.name;const small=document.createElement('small');small.textContent=String(c.number||'TV')+' · '+c.name;const signal=document.createElement('span');signal.className='cover-signal';signal.textContent=taoText('LIVE / ')+String(c.number||'TV');fallback.append(signal,large,small);thumb.append(fallback);
  const artwork=c.artwork;
  if(typeof artwork==='string'&&(/^\/artwork\/[a-f0-9]{16}\/(?:[a-f0-9]{32}\/[a-f0-9]{32}\/)?\d{1,20}$/.test(artwork)||/^\/channel-logo\/[a-f0-9]{16}\/[a-f0-9]{32}\/[a-f0-9]{32}$/.test(artwork))){
   const img=document.createElement('img');img.className='programme-art channel-logo';img.alt='';img.loading='lazy';img.decoding='async';img.onload=()=>thumb.classList.add('has-channel-logo');img.onerror=()=>{thumb.classList.remove('has-channel-logo');img.remove();};img.src=artwork;thumb.append(img);
  }
  const tag=document.createElement('span');tag.className='thumb-tag';tag.textContent='CH '+(c.number||'TV');const live=document.createElement('span');live.className='live-pill';live.textContent=taoText('● LIVE');thumb.append(tag,live);
  if(e){const progress=document.createElement('div');progress.className='programme-progress';const bar=document.createElement('i');bar.style.width=Math.max(0,Math.min(100,100*(Date.now()/1000-e.start)/(e.stop-e.start)))+'%';progress.append(bar);thumb.append(progress);}
  open.append(thumb);article.append(open);
  const meta=document.createElement('div');meta.className='programme-meta';const info=document.createElement('button');info.type='button';info.className='programme-open';info.onclick=()=>play(c);
  const copy=document.createElement('div');copy.className='programme-copy';const avatar=document.createElement('span');avatar.className='channel-avatar';avatar.textContent=c.number||'TV';
  const content=document.createElement('div');content.className='programme-text';const title=document.createElement('h3');title.textContent=c.name;const channel=document.createElement('p');channel.textContent=e?.title||taoText('No program information');const timing=document.createElement('p');timing.className='airtime';timing.textContent=e?time(e.start)+' – '+time(e.stop)+taoText(' · On now'):taoText('Live television · Programme guide unavailable');content.append(title,channel,timing);copy.append(avatar,content);info.append(copy);
  const star=document.createElement('button');star.type='button';star.className='fav'+(favourites.has(c.id)?' on':'');star.textContent=favourites.has(c.id)?'★':'☆';star.setAttribute('aria-label',(favourites.has(c.id)?taoText('Unfavourite '):taoText('Favourite '))+c.name);star.setAttribute('aria-pressed',String(favourites.has(c.id)));star.onclick=()=>toggleFavourite(c);meta.append(info,star);article.append(meta);$('#programme-grid').append(article);
 }
}
$('#menu-toggle').onclick=()=>$('#sidebar').classList.contains('open')?closeNavigation():openNavigation();
$('#close-menu').onclick=$('#nav-backdrop').onclick=closeNavigation;
window.addEventListener('resize',()=>{if($('#sidebar').classList.contains('open'))closeNavigation();});
document.addEventListener('keydown',event=>{
 if(!$('#sidebar').classList.contains('open'))return;
 if(event.key==='Escape'){event.preventDefault();closeNavigation();return;}
 if(event.key==='Tab'){
  const controls=[...$('#sidebar').querySelectorAll('button:not(:disabled),a[href],input:not(:disabled),select:not(:disabled)')].filter(e=>e.getClientRects().length);
  const first=controls[0],last=controls.at(-1);
  if(event.shiftKey&&document.activeElement===first){event.preventDefault();last.focus();}
  else if(!event.shiftKey&&document.activeElement===last){event.preventDefault();first.focus();}
 }
});
$('#brand-home').onclick=e=>{e.preventDefault();navigatePage('home');};
$('#sidebar-settings').onclick=()=>{closeNavigation();$('#open-settings').click();};
$('#open-theme').onclick=()=>{closeNavigation();$('#theme-dialog').showModal();};
$('#close-theme').onclick=()=>$('#theme-dialog').close();
document.querySelectorAll('[data-theme-choice]').forEach(button=>{
 button.onclick=()=>{applyInterfaceTheme(button.dataset.themeChoice);$('#theme-dialog').close();};
});
applyInterfaceTheme(interfaceTheme);
$('#watch-favourite').onclick=()=>{if(selected)toggleFavourite(selected);};
$('#search-form').onsubmit=e=>{e.preventDefault();searchUI.submit();};
$('#home-sort').onchange=()=>{homeLimit=48;renderHome();};
$('#load-more').onclick=()=>{homeLimit+=48;renderHome();};
window.addEventListener('popstate',route);window.addEventListener('hashchange',route);
document.querySelectorAll('[data-page]').forEach(b=>b.onclick=()=>navigatePage(b.dataset.page));

HarbourAccess.beforeSignOut=async()=>{sleepTimer.cancel();++generation;await release();};
HarbourAccess.beforeInterfaceReload=async()=>{sleepTimer.cancel();++generation;await release();};
updateProcessingControls();
activatePage('home');
init();
function refreshLiveEpg(){if(configured&&!document.hidden){loadNow();if(selected&&!selected.recording)loadEpg(selected,true);}}
setInterval(refreshLiveEpg,15000);
let epgSignature='';setInterval(()=>{if(!configured||document.hidden)return;const signature=JSON.stringify(Object.entries(HarbourCatalog.nowMap(Object.values(nowEvents))).map(([id,e])=>[id,e.eventId,e.start,e.stop,e.title]));if(signature!==epgSignature){epgSignature=signature;renderChannels();if(selected)watchHeading();refreshLiveEpg();}},1000);
window.addEventListener('focus',refreshLiveEpg);document.addEventListener('visibilitychange',refreshLiveEpg);
setInterval(syncVisibility,5000);
window.addEventListener('focus',syncVisibility);
document.addEventListener('visibilitychange',syncVisibility);
