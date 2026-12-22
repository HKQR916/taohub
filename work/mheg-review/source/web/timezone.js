/* Linux IANA timezone selection, auto-DST conversion, and searchable pickers. */
(function(root){
 'use strict';
 const DEFAULT_TZ='Asia/Hong_Kong';
 const STORAGE_KEY='taohub-timezone';
 const t=v=>root.TaoI18n?.t(v)??v;
 const pad2=n=>String(n).padStart(2,'0');

 function valid(tz){
  if(typeof tz!=='string'||!tz||tz.length>64)return false;
  try{new Intl.DateTimeFormat('en-GB',{timeZone:tz});return true;}catch{return false;}
 }

 function parts(epochSec,tz){
  const zone=valid(tz)?tz:DEFAULT_TZ;
  const dtf=new Intl.DateTimeFormat('en-GB',{
   timeZone:zone,year:'numeric',month:'2-digit',day:'2-digit',
   hour:'2-digit',minute:'2-digit',second:'2-digit',hourCycle:'h23'
  });
  const out={};
  for(const p of dtf.formatToParts(new Date(epochSec*1000)))if(p.type!=='literal')out[p.type]=Number(p.value);
  if(out.hour===24)out.hour=0;
  return out;
 }

 function offsetMinutes(epochSec,tz){
  const zone=valid(tz)?tz:DEFAULT_TZ;
  const ts=Math.trunc(epochSec);
  const p=parts(ts,zone);
  const asUtc=Date.UTC(p.year,p.month-1,p.day,p.hour,p.minute,p.second);
  return Math.round((asUtc-ts*1000)/60000);
 }

 function formatOffset(minutes){
  const m=Math.round(Number(minutes)||0);
  const sign=m>=0?'+':'-';
  const abs=Math.abs(m);
  return 'UTC'+sign+pad2(Math.floor(abs/60))+':'+pad2(abs%60);
 }

 function abbr(epochSec,tz){
  const zone=valid(tz)?tz:DEFAULT_TZ;
  try{
   const dtf=new Intl.DateTimeFormat('en-US',{timeZone:zone,timeZoneName:'short'});
   const found=dtf.formatToParts(new Date(epochSec*1000)).find(p=>p.type==='timeZoneName');
   return found?.value||formatOffset(offsetMinutes(epochSec,zone));
  }catch{
   return formatOffset(offsetMinutes(epochSec,zone));
  }
 }

 function dateKey(epochSec,tz){
  const p=parts(epochSec,tz);
  return `${p.year}-${pad2(p.month)}-${pad2(p.day)}`;
 }

 function zonedEpoch(dateStr,clockStr,tz){
  const zone=valid(tz)?tz:DEFAULT_TZ;
  if(!/^\d{4}-\d{2}-\d{2}$/.test(dateStr||''))return NaN;
  const cm=/^(\d{2}):(\d{2})(?::(\d{2}))?$/.exec(clockStr||'');
  if(!cm)return NaN;
  const [y,mo,d]=dateStr.split('-').map(Number);
  const [h,mi,sc]=[Number(cm[1]),Number(cm[2]),Number(cm[3]||'0')];
  if(h>23||mi>59||sc>59)return NaN;
  const check=new Date(Date.UTC(y,mo-1,d,h,mi,sc));
  if(check.getUTCFullYear()!==y||check.getUTCMonth()!==mo-1||check.getUTCDate()!==d)return NaN;
  const targetMs=check.getTime();
  let guess=targetMs/1000-offsetMinutes(targetMs/1000,zone)*60;
  for(let i=0;i<3;i++){
   const off=offsetMinutes(guess,zone)*60;
   const next=targetMs/1000-off;
   if(next===guess)break;
   guess=next;
  }
  return Math.trunc(guess);
 }

 function dayStart(epochSec,tz){
  return zonedEpoch(dateKey(epochSec,tz),'00:00:00',tz);
 }

 function addDaysKey(dateStr,deltaDays){
  const [y,mo,d]=dateStr.split('-').map(Number);
  const dt=new Date(Date.UTC(y,mo-1,d+deltaDays));
  return `${dt.getUTCFullYear()}-${pad2(dt.getUTCMonth()+1)}-${pad2(dt.getUTCDate())}`;
 }

 function nextDayStart(dayStartEpoch,tz){
  const nextKey=addDaysKey(dateKey(dayStartEpoch,tz),1);
  return zonedEpoch(nextKey,'00:00:00',tz);
 }

 function formatDateTimeLocal(epochSec,tz){
  const p=parts(epochSec,tz);
  return `${p.year}-${pad2(p.month)}-${pad2(p.day)}T${pad2(p.hour)}:${pad2(p.minute)}:${pad2(p.second)}`;
 }

 function formatTime(epochSec,tz,lang){
  const zone=valid(tz)?tz:DEFAULT_TZ;
  return new Date(epochSec*1000).toLocaleTimeString(lang||root.TaoI18n?.language||'en-GB',{timeZone:zone,hour:'2-digit',minute:'2-digit',hour12:false});
 }

 function formatDateTime(epochSec,tz,lang){
  const zone=valid(tz)?tz:DEFAULT_TZ;
  return new Date(epochSec*1000).toLocaleString(lang||root.TaoI18n?.language||'en-GB',{timeZone:zone});
 }

 function formatStamp(epochSec,tz,lang){
  const zone=valid(tz)?tz:DEFAULT_TZ;
  return new Date(epochSec*1000).toLocaleString(lang||root.TaoI18n?.language||'en-GB',{timeZone:zone,weekday:'short',day:'2-digit',month:'short',hour:'2-digit',minute:'2-digit',hour12:false});
 }

 function formatClockHeader(epochSec,tz,lang){
  const zone=valid(tz)?tz:DEFAULT_TZ;
  const loc=lang||root.TaoI18n?.language||'en-GB';
  const d=new Date(epochSec*1000);
  return d.toLocaleString(loc,{timeZone:zone,month:'long',day:'numeric',weekday:'long'})+'\n'+
   d.toLocaleTimeString(loc,{timeZone:zone,hour:'2-digit',minute:'2-digit',hour12:false})+' '+abbr(epochSec,zone);
 }

 function convertRuleClock(startMin,stopMin,windowMin,weekdays,fromTz,toTz,refEpoch=Date.now()/1000){
  const src=valid(fromTz)?fromTz:DEFAULT_TZ;
  const dst=valid(toTz)?toTz:DEFAULT_TZ;
  if(src===dst)return {start:startMin,stop:stopMin,start_window:windowMin,weekdays:Array.isArray(weekdays)?[...weekdays]:weekdays,dayShift:0};
  const delta=offsetMinutes(refEpoch,dst)-offsetMinutes(refEpoch,src);
  const shift=v=>(typeof v==='number'&&Number.isFinite(v)&&v>=0)?(((v+delta)%1440)+1440)%1440:v;
  let anchor=null;
  for(const c of [startMin,windowMin,stopMin]){
   if(typeof c==='number'&&Number.isFinite(c)&&c>=0){anchor=c;break;}
  }
  const dayShift=anchor!==null?Math.floor((anchor+delta)/1440):0;
  let nextDays=weekdays;
  if(Array.isArray(weekdays)&&dayShift!==0){
   nextDays=[...new Set(weekdays.filter(d=>Number.isInteger(d)&&d>=1&&d<=7).map(d=>((((d-1+dayShift)%7)+7)%7)+1))].sort((a,b)=>a-b);
  }
  return {start:shift(startMin),stop:shift(stopMin),start_window:shift(windowMin),weekdays:nextDays,dayShift};
 }

 function labelFor(item){
  if(!item)return '';
  if(item.id==='default')return item.label||t('Default timezone');
  return `${item.id} (${item.offset}${item.abbr&&item.abbr!==item.offset?' · '+item.abbr:''})`;
 }

 function normalizeQuery(v){
  return String(v??'').normalize('NFKC').trim().toLocaleLowerCase();
 }

 function filterItems(items,rawQuery){
  const q=normalizeQuery(rawQuery);
  if(!q)return items;
  const tokens=q.split(/\s+/).filter(Boolean);
  return items.filter(item=>{
   const hay=[item.id,item.label,item.offset,item.abbr].filter(Boolean).join(' ').normalize('NFKC').toLocaleLowerCase();
   return tokens.every(tok=>hay.includes(tok));
  });
 }

 let state={revision:0,default_timezone:DEFAULT_TZ,server_timezone:DEFAULT_TZ,preference:'default',effective:DEFAULT_TZ,account:false,can_edit:false,timezones:[]};
 let listeners=new Set(),initialized=false,closeActivePicker=null;

 const readGuest=()=>{try{const v=localStorage.getItem(STORAGE_KEY)||'default';return v==='default'||valid(v)?v:'default';}catch{return 'default';}};
 const saveGuest=v=>{try{if(v==='default')localStorage.removeItem(STORAGE_KEY);else localStorage.setItem(STORAGE_KEY,v);}catch{}};
 const current=()=>state.effective||state.default_timezone||DEFAULT_TZ;
 const serverTimezone=()=>state.server_timezone||DEFAULT_TZ;
 const defaultTimezone=()=>state.default_timezone||DEFAULT_TZ;

 function listItems(includeDefault=false){
  const raw=Array.isArray(state.timezones)&&state.timezones.length?state.timezones:[{id:DEFAULT_TZ,offset:formatOffset(offsetMinutes(Date.now()/1000,DEFAULT_TZ)),abbr:abbr(Date.now()/1000,DEFAULT_TZ)}];
  const items=raw.map(z=>({value:z.id,id:z.id,offset:z.offset,abbr:z.abbr,label:labelFor(z)}));
  if(includeDefault){
   const defId=defaultTimezone();
   items.unshift({value:'default',id:'default',offset:'',abbr:'',label:t('Server default')+' ('+defId+')'});
  }
  return items;
 }

 function shortLabel(tz){
  const zone=valid(tz)?tz:current();
  return abbr(Date.now()/1000,zone);
 }

 function updateTopButton(){
  const btn=document.getElementById('open-timezone-top');
  if(!btn)return;
  const zone=current();
  btn.textContent='🌐 '+shortLabel(zone);
  btn.title=t('Timezone')+': '+zone+' ('+formatOffset(offsetMinutes(Date.now()/1000,zone))+')';
  btn.setAttribute('aria-label',btn.title);
 }

 function notify(){
  updateTopButton();
  const tz=current();
  for(const fn of listeners){try{fn(tz,state);}catch{}}
 }

 function onChange(fn){
  if(typeof fn==='function')listeners.add(fn);
  return ()=>listeners.delete(fn);
 }

 async function request(path,body){
  const r=await fetch(path,body===undefined?{cache:'no-store'}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  const data=await r.json();
  if(!r.ok)throw new Error(t(data.error||'Request failed.'));
  return data;
 }

 async function load(){
  const data=await request('/api/timezone');
  state=data;
  if(!data.account){
   const guest=readGuest();
   state.preference=guest;
   state.effective=guest==='default'?data.default_timezone:guest;
  }
  notify();
  return state;
 }

 function buildPicker(select,items,options={}){
  const make=(tag,cls,text)=>{const n=document.createElement(tag);if(cls)n.className=cls;if(text!==undefined)n.textContent=text;return n;};
  select.replaceChildren();
  for(const item of items){
   const o=document.createElement('option');
   o.value=item.value;o.textContent=item.label;
   select.append(o);
  }
  select.hidden=true;
  select.tabIndex=-1;
  select.setAttribute('aria-hidden','true');

  const picker=make('div','tz-picker');
  const trigger=make('button','dvr-channel-trigger tz-trigger');
  trigger.type='button';
  if(options.triggerId)trigger.id=options.triggerId;
  trigger.setAttribute('aria-haspopup','listbox');
  trigger.setAttribute('aria-expanded','false');
  const triggerText=make('span','dvr-channel-trigger-text','');
  const caret=make('span','dvr-channel-caret','▾');
  caret.setAttribute('aria-hidden','true');
  trigger.append(triggerText,caret);

  const menu=make('div','dvr-channel-menu tz-menu');
  menu.hidden=true;
  const search=make('input','dvr-channel-search tz-search');
  search.type='search';search.autocomplete='off';
  const ph=t('Search timezone (city, region or UTC offset)');
  search.placeholder=ph;search.setAttribute('aria-label',ph);
  const listbox=make('div','dvr-channel-options tz-options');
  listbox.setAttribute('role','listbox');
  menu.append(search,listbox);
  picker.append(select,trigger,menu);

  let filtered=items.slice(),activeIndex=0;

  function syncTrigger(){
   const found=items.find(i=>i.value===select.value)||items[0];
   triggerText.textContent=found?found.label:'';
  }
  function updateActive(scroll=false){
   const children=listbox.children||[];
   for(let i=0;i<children.length;i++){
    const ch=children[i];
    if(ch.getAttribute?.('role')==='option'){
     ch.classList.toggle('active',i===activeIndex);
     if(i===activeIndex&&scroll)ch.scrollIntoView?.({block:'nearest'});
    }
   }
  }
  function render(){
   listbox.replaceChildren();
   if(!filtered.length){listbox.append(make('div','dvr-channel-empty',t('No matching timezones.')));return;}
   activeIndex=Math.max(0,Math.min(activeIndex,filtered.length-1));
   for(let i=0;i<filtered.length;i++){
    const item=filtered[i];
    const btn=make('button','dvr-channel-option',item.label);
    btn.type='button';btn.setAttribute('role','option');
    btn.dataset.value=item.value;
    btn.setAttribute('aria-selected',String(item.value===select.value));
    btn.classList.toggle('active',i===activeIndex);
    btn.onclick=e=>{e?.stopPropagation?.();choose(item.value,true);};
    listbox.append(btn);
   }
  }
  function closeMenu(returnFocus=false){
   menu.hidden=true;trigger.setAttribute('aria-expanded','false');
   if(closeActivePicker===closer)closeActivePicker=null;
   if(returnFocus)trigger.focus();
  }
  function closer(target){
   if(menu.hidden)return;
   if(target&&typeof picker.contains==='function'&&picker.contains(target))return;
   closeMenu(false);
  }
  function openMenu(){
   if(closeActivePicker&&closeActivePicker!==closer)closeActivePicker();
   closeActivePicker=closer;
   menu.hidden=false;trigger.setAttribute('aria-expanded','true');
   search.value='';filtered=items.slice();
   const idx=filtered.findIndex(i=>i.value===select.value);
   activeIndex=idx>=0?idx:0;
   render();updateActive(true);search.focus();
  }
  function choose(value,close=true){
   if(select.value===value){syncTrigger();if(close)closeMenu(true);return;}
   select.value=value;syncTrigger();
   const children=listbox.children||[];
   for(let i=0;i<children.length;i++){
    const ch=children[i];
    if(ch.getAttribute?.('role')==='option')ch.setAttribute('aria-selected',String(ch.dataset.value===value));
   }
   select.dispatchEvent?.(new Event('change'));
   if(typeof options.onChange==='function')options.onChange(value);
   if(close)closeMenu(true);
  }

  picker.onclick=e=>e?.stopPropagation?.();
  trigger.onclick=e=>{e?.stopPropagation?.();if(menu.hidden)openMenu();else closeMenu(false);};
  trigger.onkeydown=e=>{if(['ArrowDown','ArrowUp','Enter',' '].includes(e.key)){e.preventDefault();openMenu();}};
  search.oninput=()=>{
   filtered=filterItems(items,search.value);
   const q=normalizeQuery(search.value);
   activeIndex=q?0:Math.max(0,filtered.findIndex(i=>i.value===select.value));
   render();
  };
  search.onkeydown=e=>{
   if(e.key==='ArrowDown'){e.preventDefault();if(!filtered.length)return;activeIndex=(activeIndex+1)%filtered.length;updateActive(true);}
   else if(e.key==='ArrowUp'){e.preventDefault();if(!filtered.length)return;activeIndex=(activeIndex-1+filtered.length)%filtered.length;updateActive(true);}
   else if(e.key==='Enter'){e.preventDefault();if(filtered[activeIndex])choose(filtered[activeIndex].value,true);}
   else if(e.key==='Escape'){e.preventDefault();e.stopPropagation?.();closeMenu(true);}
  };
  select.onchange=syncTrigger;
  syncTrigger();
  return {element:picker,select,sync:syncTrigger,close:()=>closeMenu(false)};
 }

 function populateDialog(){
  const myHost=document.getElementById('tz-my-picker-host');
  const defHost=document.getElementById('tz-default-picker-host');
  const srvHost=document.getElementById('tz-server-picker-host');
  const mySel=document.getElementById('tz-my-select');
  const defSel=document.getElementById('tz-default-select');
  const srvSel=document.getElementById('tz-server-select');
  const adminFields=document.getElementById('tz-admin-fields');
  if(!mySel||!myHost)return;
  const userItems=listItems(true);
  const myPicker=buildPicker(mySel,userItems,{triggerId:'tz-my-trigger'});
  mySel.value=userItems.some(i=>i.value===state.preference)?state.preference:'default';
  myPicker.sync();
  myHost.replaceChildren(myPicker.element);

  if(adminFields)adminFields.hidden=!state.can_edit;
  if(state.can_edit&&defSel&&defHost&&srvSel&&srvHost){
   const zoneItems=listItems(false);
   const defPicker=buildPicker(defSel,zoneItems,{triggerId:'tz-default-trigger'});
   defSel.value=zoneItems.some(i=>i.value===state.default_timezone)?state.default_timezone:DEFAULT_TZ;
   defPicker.sync();
   defHost.replaceChildren(defPicker.element);

   const srvPicker=buildPicker(srvSel,zoneItems,{triggerId:'tz-server-trigger'});
   srvSel.value=zoneItems.some(i=>i.value===state.server_timezone)?state.server_timezone:DEFAULT_TZ;
   srvPicker.sync();
   srvHost.replaceChildren(srvPicker.element);
  }
 }

 async function openDialog(){
  root.closeNavigation?.();
  const dialog=document.getElementById('timezone-dialog');
  const msg=document.getElementById('tz-message');
  if(!dialog)return;
  if(msg)msg.textContent='';
  try{await load();}catch(e){if(msg)msg.textContent=e.message;}
  populateDialog();
  if(!dialog.open)dialog.showModal();
 }

 function init(){
  if(initialized)return;
  initialized=true;
  const dialog=document.getElementById('timezone-dialog');
  const openTop=document.getElementById('open-timezone-top');
  const openSide=document.getElementById('open-timezone');
  const closeBtn=document.getElementById('close-timezone');
  const mySave=document.getElementById('save-tz-my');
  const adminForm=document.getElementById('tz-admin-form');
  const msg=document.getElementById('tz-message');

  if(openTop)openTop.onclick=openDialog;
  if(openSide)openSide.onclick=openDialog;
  if(closeBtn)closeBtn.onclick=()=>dialog?.close();
  if(dialog){
   dialog.onclick=e=>closeActivePicker?.(e?.target);
   dialog.addEventListener('close',()=>{closeActivePicker?.();closeActivePicker=null;});
  }
  if(mySave)mySave.onclick=async()=>{
   const value=document.getElementById('tz-my-select')?.value||'default';
   mySave.disabled=true;if(msg)msg.textContent='';
   try{
    if(state.account){
     state=await request('/api/timezone',{timezone:value});
    }else{
     saveGuest(value);
     state.preference=value;
     state.effective=value==='default'?state.default_timezone:value;
    }
    notify();
    if(msg)msg.textContent=t('Timezone saved.')+' '+current()+' ('+formatOffset(offsetMinutes(Date.now()/1000,current()))+')';
   }catch(e){if(msg)msg.textContent=e.message;}
   finally{mySave.disabled=false;}
  };
  if(adminForm)adminForm.onsubmit=async e=>{
   e.preventDefault();if(!state.can_edit)return;
   const btn=document.getElementById('save-tz-defaults');
   if(btn)btn.disabled=true;if(msg)msg.textContent='';
   try{
    const defTz=document.getElementById('tz-default-select')?.value||DEFAULT_TZ;
    const srvTz=document.getElementById('tz-server-select')?.value||DEFAULT_TZ;
    state=await request('/api/timezone/defaults',{revision:state.revision,default_timezone:defTz,server_timezone:srvTz});
    if(!state.account){
     const guest=readGuest();
     state.preference=guest;
     state.effective=guest==='default'?state.default_timezone:guest;
    }
    populateDialog();
    notify();
    if(msg)msg.textContent=t('Default and server timezones saved.');
   }catch(err){if(msg)msg.textContent=err.message;}
   finally{if(btn)btn.disabled=false;}
  };
  updateTopButton();
  if(location.pathname!=='/offline.html'&&!document.body?.classList.contains('login-body')){
   load().catch(()=>{});
  }
 }

 const api={
  DEFAULT_TZ,valid,offsetMinutes,formatOffset,abbr,dateKey,zonedEpoch,dayStart,addDaysKey,nextDayStart,
  formatDateTimeLocal,formatTime,formatDateTime,formatStamp,formatClockHeader,convertRuleClock,
  listItems,buildPicker,current,serverTimezone,defaultTimezone,shortLabel,onChange,load,openDialog,init
 };
 if(typeof module==='object'&&module.exports)module.exports=api;
 else{
  root.TaoTimezone=api;
  if(typeof document!=='undefined'){
   if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',init,{once:true});
   else init();
  }
 }
})(typeof window==='undefined'?globalThis:window);
