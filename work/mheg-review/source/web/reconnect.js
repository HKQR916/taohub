/* Device-local live playback recovery. Recordings and manual pauses stay under user control. */
'use strict';
(function(root,factory){
 const api=factory();
 if(typeof module==='object'&&module.exports)module.exports=api;
 else root.TaoReconnect=api;
})(typeof globalThis!=='undefined'?globalThis:this,function(){
 const KEY='taohub-auto-reconnect';
 const delays=[10,15,30,60,120];
 const defaults=Object.freeze({enabled:true,timeout_seconds:15});
 function normalize(value){
  const seconds=Number(value?.timeout_seconds);
  return {enabled:value?.enabled!==false,timeout_seconds:delays.includes(seconds)?seconds:defaults.timeout_seconds};
 }
 function load(storage){
  try{return normalize(JSON.parse(storage?.getItem(KEY)||'null'));}catch{return {...defaults};}
 }
 function save(storage,value){
  const settings=normalize(value);
  try{storage?.setItem(KEY,JSON.stringify(settings));}catch{}
  return settings;
 }
 function create({settings=defaults,now=()=>performance.now(),setTimer=setTimeout,clearTimer=clearTimeout,retry=()=>{},status=()=>{}}={}){
  let config=normalize(settings),timer=null,timerReason='',stallAt=null,lastTime=null,lastToken=null;
  function clearPending(){if(timer!==null)clearTimer(timer);timer=null;timerReason='';}
  function configure(value){config=normalize(value);if(!config.enabled){clearPending();stallAt=null;}return {...config};}
  function recovered(){clearPending();stallAt=null;lastTime=null;lastToken=null;}
  function stop(){recovered();}
  function interrupt(reason,token){
   if(!config.enabled)return false;
   if(timer!==null&&lastToken===token)return true;
   clearPending();stallAt=null;lastToken=token;timerReason=reason||'interrupted';
   status({reason:timerReason,seconds:config.timeout_seconds});
   timer=setTimer(()=>{timer=null;timerReason='';retry({reason,lastToken:token});},config.timeout_seconds*1000);
   return true;
  }
  function sample({active=false,paused=false,hidden=false,time=0,token=null}={}){
   if(!active){stallAt=null;lastTime=null;return false;}
   if(paused){stallAt=null;lastTime=time;if(timerReason==='stalled')clearPending();return false;}
   if(hidden){stallAt=null;lastTime=time;return false;}
   if(lastTime===null||Math.abs(time-lastTime)>0.1){lastTime=time;stallAt=now();return false;}
   if(stallAt===null)stallAt=now();
   if(now()-stallAt<config.timeout_seconds*1000)return false;
   if(timer!==null)return true;
   lastToken=token;timerReason='stalled';status({reason:'stalled',seconds:0});retry({reason:'stalled',lastToken:token});stallAt=now();return true;
  }
  return {configure,interrupt,sample,recovered,stop,get settings(){return {...config};},get pending(){return timer!==null;}};
 }
 return {KEY,delays,defaults,normalize,load,save,create};
});
