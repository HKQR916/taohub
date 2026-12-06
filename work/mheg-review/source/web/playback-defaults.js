'use strict';
(function(root){
 const initial={mode:'vaapi',deinterlacer:'vaapi_bob',codec:'h264',bitrate_kbps:8000,max_height:0,frame_rate:'auto',compatibility:'auto',subtitle_mode:'auto',subtitle_language:'any',cpu_preset:'auto',vaapi_quality:-1};
 function channel(effective,overrides={},ios=false,defaults=effective,hardware={}){
  const result={...effective,audio_bitrate_kbps:160,audio:0,subtitle:'default',subtitle_translation:'default',...overrides};
  if(result.compatibility==='auto')result.compatibility=ios?'ios':'standard';
  if(['auto','vaapi_bob'].includes(defaults.deinterlacer)&&!Object.hasOwn(overrides,'deinterlacer'))result.deinterlacer=result.mode==='vaapi'&&hardware.bob_available!==false?'vaapi_bob':'bwdif';
  if(!Object.hasOwn(overrides,'deinterlacer')&&hardware.bob_available===false&&result.deinterlacer==='vaapi_bob')result.deinterlacer='bwdif';
  if(result.mode!=='vaapi'&&result.deinterlacer==='vaapi_bob')result.deinterlacer='bwdif';
  return result;
 }
 function changed(overrides,current,key){
  const result={...overrides,[key]:current[key]};
  if(key==='deinterlacer'&&current.deinterlacer==='vaapi_bob')result.mode='vaapi';
  if(key==='mode'&&current.mode!=='vaapi'&&result.deinterlacer==='vaapi_bob')result.deinterlacer=current.deinterlacer;
  return result;
 }
 function gpu(hardware){
  const selectable=hardware.selectable??hardware.available;
  return {selectable, label:!selectable?'Intel GPU · Device unavailable':hardware.available?'Intel GPU':'Intel GPU · Check failed · Try manually'};
 }
 const api={initial,channel,changed,gpu};
 if(typeof module==='object'&&module.exports)module.exports=api;
 else root.TaoDefaults=api;
})(typeof window==='object'?window:globalThis);
