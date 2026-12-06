/* Explicit, device-local sleep timer. Only its preferred duration is persisted. */
'use strict';
(function(root,factory){
 const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else root.TaoSleep=api;
})(typeof globalThis!=='undefined'?globalThis:this,function(){
 const KEY='taohub-sleep-minutes',DEFAULT=30;
 function minutes(value){if(!['string','number'].includes(typeof value))return null;const n=Number(value);return Number.isInteger(n)&&n>=1&&n<=1440?n:null;}
 function load(storage){try{return minutes(storage?.getItem(KEY))||DEFAULT;}catch{return DEFAULT;}}
 function save(storage,value){const n=minutes(value);if(n===null)throw new Error('Choose 1–1440 whole minutes.');try{if(!storage)throw new Error();storage.setItem(KEY,String(n));}catch{throw new Error('This browser cannot save the default duration.');}return n;}
 function create({now=Date.now,onExpire=()=>{},onChange=()=>{}}={}){
  let deadline=0;
  function remaining(){return deadline?Math.max(0,Math.ceil((deadline-now())/1000)):0;}
  function check(){if(deadline&&now()>=deadline){deadline=0;onChange();onExpire();return true;}return false;}
  function start(value){const n=minutes(value);if(n===null)throw new Error('Choose 1–1440 whole minutes.');deadline=now()+n*60000;onChange();}
  function cancel(){deadline=0;onChange();}
  return {start,cancel,remaining,check,get active(){return deadline>0;}};
 }
 function mount({before,api,getSession,onExpire,t=x=>x,storage}){
  if(storage===undefined)try{storage=globalThis.localStorage;}catch{}
  const el=(tag,text)=>{const node=document.createElement(tag);if(text)node.textContent=text;return node;};
  const button=el('button');button.type='button';button.id='sleep-timer';button.className='subtle';button.setAttribute('aria-haspopup','dialog');
  before.before(button);
  const dialog=el('dialog');dialog.id='sleep-timer-dialog';dialog.style.width='min(420px,calc(100vw - 32px))';dialog.style.boxSizing='border-box';dialog.setAttribute('aria-labelledby','sleep-title');
  const title=el('h2',t('Sleep timer'));title.id='sleep-title';
  const label=el('label',t('Countdown duration (minutes)')),input=el('input');input.id='sleep-minutes';input.type='number';input.min='1';input.max='1440';input.step='1';input.required=true;input.value=String(load(storage));input.style.display='block';input.style.width='100%';input.style.boxSizing='border-box';label.append(input);
  const status=el('p');status.id='sleep-status';status.setAttribute('role','status');
  const note=el('p',t('Off by default. Saving a duration does not start the timer.'));
  const start=el('button',t('Start timer')),cancel=el('button',t('Cancel timer')),defaults=el('button',t('Save default duration')),close=el('button',t('Close'));
  for(const node of [start,cancel,defaults,close]){node.type='button';node.className='subtle';}start.className='primary';
  start.id='sleep-start';cancel.id='sleep-cancel';defaults.id='sleep-save';
  const actions=el('div');actions.className='form-actions';actions.style.flexWrap='wrap';actions.append(start,cancel,defaults,close);
  dialog.append(title,label,note,status,actions);document.body.append(dialog);
  let busy=false,notice='',writes=Promise.resolve();
  function enqueue(fn){const next=writes.catch(()=>{}).then(fn);writes=next;return next;}
  function clock(seconds){const h=Math.floor(seconds/3600),m=Math.floor(seconds%3600/60),s=seconds%60;return(h?String(h).padStart(2,'0')+':':'')+String(m).padStart(2,'0')+':'+String(s).padStart(2,'0');}
  function render(){
   const active=timer.active;button.textContent='☾ '+t('Sleep timer')+(active?' · '+clock(timer.remaining()):'');button.classList.toggle('primary',active);
   start.disabled=busy||!getSession();cancel.disabled=busy||!active;defaults.disabled=busy;
   status.textContent=notice||(active?t('Time remaining')+': '+clock(timer.remaining()):t('Timer is off.'));
  }
  const timer=create({onExpire,onChange:()=>render()});
  function sync(){return enqueue(async()=>{if(timer.check()||!timer.active)return;const id=getSession();if(id)await api('/api/sleep-timer',{id,seconds:timer.remaining()},5000);});}
  button.onclick=()=>{notice='';input.value=String(load(storage));render();dialog.showModal();};close.onclick=()=>dialog.close();
  defaults.onclick=()=>{if(!input.reportValidity())return;try{save(storage,input.value);notice=t('Default duration saved.');}catch(e){notice=t(e.message);}render();};
  start.onclick=async()=>{
   if(busy||!getSession()||!input.reportValidity())return;busy=true;notice='';timer.start(input.value);render();
   try{await sync();}catch{notice=t('Unable to update the sleep timer. Try again.');}finally{busy=false;render();}
  };
  cancel.onclick=async()=>{
   if(busy)return;busy=true;notice='';render();
   try{await enqueue(async()=>{const id=getSession();if(id)try{await api('/api/sleep-timer',{id,seconds:0},5000);}catch(e){if(e.status!==404)throw e;}timer.cancel();});}catch{notice=t('Unable to update the sleep timer. Try again.');}finally{busy=false;render();}
  };
  const tick=()=>{timer.check();render();};setInterval(tick,1000);document.addEventListener('visibilitychange',tick);globalThis.addEventListener('focus',tick);render();
  return {check:timer.check,cancel:timer.cancel,sync};
 }
 return {minutes,load,save,create,mount};
});
