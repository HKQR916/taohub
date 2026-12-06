'use strict';
var taoText = value => globalThis.TaoI18n?.t(value) ?? value;
/* Broadcast BML runs in an opaque sandbox. Only validated display messages return. */
window.TaoDatacast={create({api,frameHTML,video}){
 const $=id=>document.getElementById(id),stage=document.querySelector('.player-stage'),plane=$('av-plane');
 let networkBusy=false,consentCancel=null;
 let storageReady=false,storageEnabled=false,storageChanges={},storageTimer=null,storageChain=Promise.resolve();
 function flushStorage(){
  clearTimeout(storageTimer);storageTimer=null;
  if(!storageEnabled||!Object.keys(storageChanges).length)return storageChain;
  const changes=storageChanges;storageChanges={};const session=id,generation=receiverGeneration,token=epoch;
  storageChain=storageChain.catch(()=>{}).then(()=>api('/api/data-storage',{id:session,generation,action:'save',changes},8000)).catch(error=>{if(token===epoch)status('Receiver data could not be saved: '+error.message);});
  return storageChain;
 }

 let id=null,epoch=0,frame=null,ready=false,sequence=0,busy=false,timer=null,receiverGeneration=null,initTimer=null,engineIssue=null,pageLoaded=false,renderer='bml',keyQueue=Promise.resolve(),pendingKeys=0;
 const status=value=>$('data-status').textContent=engineIssue||taoText(value);
 function removeFrame(){consentCancel?.();clearTimeout(initTimer);initTimer=null;frame?.remove();frame=null;}
 function resetPlane(){for(const name of ['left','top','width','height'])plane.style.removeProperty(name);}
 function post(value){
  if(renderer==='mheg5'){
   if(value.type==='key'&&id&&pendingKeys<16){const session=id,token=epoch;pendingKeys++;keyQueue=keyQueue.catch(()=>{}).then(()=>{if(token===epoch)return api('/api/data-broadcast',{id:session,action:'key',key:value.key});}).catch(error=>{if(token===epoch)status(error.message);}).finally(()=>pendingKeys--);}
   return;
  }
  if(ready&&frame)frame.contentWindow.postMessage({taohubBML:true,...value},'*');
 }
 function videoRect(r){
  if(!r||!['left','top','width','height'].every(k=>Number.isFinite(r[k])))return;
  const left=Math.max(0,Math.min(1,r.left)),top=Math.max(0,Math.min(1,r.top));
  plane.style.left=left*100+'%';plane.style.top=top*100+'%';plane.style.width=Math.max(0,Math.min(1-left,r.width))*100+'%';plane.style.height=Math.max(0,Math.min(1-top,r.height))*100+'%';
 }
 function mheg(data){
  const changed=renderer!=='mheg5'||receiverGeneration!==data.generation;
  if(changed){
   removeFrame();renderer='mheg5';ready=true;engineIssue=null;pageLoaded=false;resetPlane();
   frame=document.createElement('img');frame.className='bml-frame mheg-frame';frame.alt=taoText('MHEG-5 interactive broadcast');frame.style.pointerEvents='none';stage.append(frame);
  }
  if(data.frame&&typeof data.frame.png==='string'&&data.frame.png.length<=4*1024*1024&&/^[A-Za-z0-9+/]*={0,2}$/.test(data.frame.png)){
   frame.src='data:image/png;base64,'+data.frame.png;videoRect(data.frame.videoRect);
  }
  receiverGeneration=data.generation;sequence=changed&&!data.frame?0:data.sequence;pageLoaded=!!data.loaded;status(data.status);
 }
 function mount(html){
  storageReady=false;storageEnabled=false;storageChanges={};
  renderer='bml';ready=false;sequence=0;removeFrame();engineIssue=null;pageLoaded=false;resetPlane();
  frame=document.createElement('iframe');frame.className='bml-frame';frame.title=taoText('Japanese data broadcast');frame.setAttribute('sandbox','allow-scripts');frame.setAttribute('referrerpolicy','no-referrer');frame.srcdoc=html;stage.append(frame);initTimer=setTimeout(()=>{if(!ready){engineIssue=taoText('Data browser did not initialize. Reload the page and try d Data again.');status('');}},12000);
 }
 async function poll(){
  if(!id||!ready||busy)return;busy=true;const token=epoch,target=frame;
  try{
   const data=await api('/api/data-broadcast/'+id+'?after='+sequence,undefined,8000);
   if(token!==epoch||target!==frame)return;
   if(data.engine==='mheg5'){mheg(data);return;}
   if(renderer==='mheg5'){
    const html=await frameHTML();if(token!==epoch||target!==frame)return;
    receiverGeneration=data.generation;mount(html);return;
   }
   if(receiverGeneration!==null&&receiverGeneration!==data.generation){receiverGeneration=data.generation;const html=frame.srcdoc;mount(html);return;}
   receiverGeneration=data.generation;
   // A missed carousel update needs a fresh receiver, rather than replaying into stale state.
   if(data.reset&&sequence){const html=frame.srcdoc;mount(html);return;}
   if(!storageReady){
    const saved=await api('/api/data-storage',{id,generation:receiverGeneration,action:'load'},8000);
    if(token!==epoch||target!==frame)return;
    storageEnabled=saved.scope==='account';post({type:'storage-hydrate',values:saved.values});storageReady=true;
   }
   post({type:'events',events:data.events});sequence=data.sequence;status(pageLoaded?data.status:data.status+taoText(' · Waiting for the BML page'));
  }catch(error){if(token===epoch)status(error.message);}
  finally{busy=false;}
 }
 function consent(url,encoded){
  if(consentCancel)return Promise.resolve(false);
  return new Promise(resolve=>{
   const dialog=document.createElement('dialog'),title=document.createElement('h2'),description=document.createElement('p'),details=document.createElement('pre'),buttons=document.createElement('div'),yes=document.createElement('button'),no=document.createElement('button');
   title.textContent='Send data to broadcaster?';description.textContent='POST '+url+'\nThis may submit a vote or receiver information. Form data:';
   try{details.textContent=atob(encoded);}catch{resolve(false);return;}
   details.style.whiteSpace='pre-wrap';details.style.overflowWrap='anywhere';details.style.maxHeight='30vh';details.style.overflow='auto';
   yes.textContent='Send once';yes.className='primary';no.textContent='Cancel';no.className='subtle';buttons.className='form-actions';buttons.append(no,yes);dialog.append(title,description,details,buttons);document.body.append(dialog);
   let finished=false;
   const done=value=>{if(finished)return;finished=true;consentCancel=null;clearTimeout(timeout);dialog.close();dialog.remove();resolve(value);};
   const timeout=setTimeout(()=>done(false),30000);consentCancel=()=>done(false);
   dialog.oncancel=event=>{event.preventDefault();done(false);};no.onclick=()=>done(false);yes.onclick=()=>done(true);dialog.showModal();
  });
 }
 async function network(data){
  if(!id||!ready||renderer!=='bml'||networkBusy||!Number.isSafeInteger(data.request)||data.request<1||data.request>1000000||!['GET','POST','CHECK'].includes(data.method)||typeof data.url!=='string'||data.url.length>2048||typeof data.body!=='string'||data.body.length>5464)return;
  if(data.method==='CHECK'&&(data.body||!Number.isInteger(data.timeout_ms)||data.timeout_ms<100||data.timeout_ms>5000))return;
  const token=epoch,target=frame,session=id;networkBusy=true;let result=null;
  const body={id:session,generation:receiverGeneration,url:data.url,method:data.method,body:data.body};
  if(data.method==='CHECK')body.timeout_ms=data.timeout_ms;
  try{
   if(data.method==='POST'){
    await TaoDataSettings.refresh();
    if(token!==epoch||target!==frame)return;
    if(!TaoDataSettings.read().always_allow){
     if(!await consent(data.url,data.body))return;
     if(token!==epoch||target!==frame)return;
     const approval=await api('/api/data-network/approve',body,8000);body.consent=approval.consent;
    }
   }
   if(token!==epoch||target!==frame)return;
   result=await api('/api/data-network',body,15000);
  }catch(error){if(token===epoch&&target===frame)status(data.method==='POST'?'The broadcaster did not confirm this submission. It may already have been received; check before trying again.':error.message+' · '+(()=>{try{return new URL(data.url).origin;}catch{return 'Invalid origin';}})());}
  finally{networkBusy=false;if(token===epoch&&target===frame)post({type:'network-result',request:data.request,result});}
 }
 function receive(event){
  if(!frame||event.source!==frame.contentWindow||!event.data?.taohubBML)return;
  const data=event.data;
  if(data.type==='ready'){clearTimeout(initTimer);initTimer=null;engineIssue=null;ready=true;const target=frame;TaoDataSettings.refresh().catch(()=>{}).then(()=>{if(frame===target){post({type:'receiver',settings:TaoDataSettings.read()});poll();}});}
  if(data.type==='network')network(data);
  if(data.type==='storage-change'&&storageReady&&storageEnabled&&typeof data.key==='string'&&data.key.startsWith('nvram_')&&!data.key.startsWith('nvram_prefix=receiverinfo%2F')&&data.key.length<=512&&(data.value===null||typeof data.value==='string'&&data.value.length<=8192)){
   if(Object.keys(storageChanges).length<512){storageChanges[data.key]=data.value;clearTimeout(storageTimer);storageTimer=setTimeout(flushStorage,250);}
  }
  if(data.type==='loaded'){pageLoaded=true;engineIssue=null;status(taoText('Data broadcast · Use arrows, OK and colour keys'));}
  if(data.type==='engine-error'&&typeof data.text==='string'){engineIssue=taoText('Data browser: ')+data.text.replace(/[\x00-\x1f]/g,' ').slice(0,220);status('');}
  if(data.type==='status'&&typeof data.text==='string')status(data.text.slice(0,500));
  if(data.type==='invisible'){
   // Keep the iframe rendered: hiding it suspends the BML engine's animation-frame queue in WebKit.
   frame.style.pointerEvents=data.value?'none':'auto';if(data.value)resetPlane();
  }
  if(data.type==='videoRect'){
   videoRect(data.rect);
  }
 }
 addEventListener('message',receive);
 addEventListener('pagehide',()=>{if(storageEnabled&&Object.keys(storageChanges).length){navigator.sendBeacon('/api/data-storage',new Blob([JSON.stringify({id,generation:receiverGeneration,action:'save',changes:storageChanges})],{type:'application/json'}));storageChanges={};}});
 async function close(){
  await flushStorage();storageEnabled=false;storageReady=false;storageChanges={};
  const old=id;id=null;epoch++;clearInterval(timer);timer=null;ready=false;removeFrame();renderer='bml';engineIssue=null;pageLoaded=false;resetPlane();stage.classList.remove('data-active');$('data-panel').hidden=true;$('data-idle').hidden=false;receiverGeneration=null;$('live-data-remote').hidden=true;$('data-full-remote').hidden=true;$('open-data').setAttribute('aria-expanded','false');
  if(old)await api('/api/data-broadcast',{id:old,action:'stop'},5000).catch(()=>{});
 }
 $('close-data').onclick=$('live-close-data').onclick=close;
 $('live-data-remote').onclick=()=>{if(document.querySelector('.player-shell').classList.contains('fullscreen-active'))$('data-full-remote').hidden=!$('data-full-remote').hidden;else $('show-data-remote').click();};
 for(const button of document.querySelectorAll('[data-bml-key]'))button.onclick=()=>post({type:'key',key:Number(button.dataset.bmlKey)});
 function remoteKey(event){
  if(event.defaultPrevented)return;
  if(event.ctrlKey||event.metaKey||event.altKey||(event.key==='Enter'&&event.target.closest?.('button')))return;
  const keys={ArrowUp:1,ArrowDown:2,ArrowLeft:3,ArrowRight:4,Enter:18,Backspace:19,d:20,b:21,r:22,g:23,y:24};
  for(let number=0;number<=9;number++)keys[String(number)]=number+5;
  if(Object.hasOwn(keys,event.key)){event.preventDefault();post({type:'key',key:keys[event.key]});}
 }
 $('data-panel').addEventListener('keydown',remoteKey);
 $('data-remote-popup').addEventListener('keydown',remoteKey);
 return {close,async reloadReceiver(){await flushStorage();if(frame&&renderer==='bml')mount(frame.srcdoc);},get active(){return !!id;},async open(session){
  if(id){post({type:'key',key:20});return;}
  if(!session)return;
  const token=++epoch;id=session;receiverGeneration=null;$('data-idle').hidden=true;$('data-panel').hidden=false;status(taoText('Receiving data broadcast…'));$('open-data').setAttribute('aria-expanded','true');
  try{
   await api('/api/data-broadcast',{id:session,action:'start'});
   if(token!==epoch)return;
   const html=await frameHTML();if(token!==epoch)return;
   stage.classList.add('data-active');$('live-data-remote').hidden=false;mount(html);timer=setInterval(poll,750);
  }catch(error){if(token===epoch){await close();$('data-panel').hidden=false;status(error.message);}}
 }};
}};
