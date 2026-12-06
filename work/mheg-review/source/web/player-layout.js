/* Player geometry, fullscreen compatibility and HLS engine selection. */
(function(root){
 'use strict';
var taoText = value => globalThis.TaoI18n?.t(value) ?? value;
 function fit(width,height,rotate=false){
  width=Math.max(0,Number(width)||0);height=Math.max(0,Number(height)||0);
  const availableWidth=rotate?height:width,availableHeight=rotate?width:height;
  const w=Math.min(availableWidth,availableHeight*16/9);
  return {width:w,height:w*9/16,rotate:!!rotate};
 }
 function orientationLock(orientation){
  let wanted=false,owned=false;
  function release(){
   wanted=false;
   if(owned){owned=false;try{orientation.unlock();}catch{}}
  }
  return {
   async acquire(){
    wanted=true;
    if(typeof orientation?.lock!=='function')return false;
    try{
     await orientation.lock('landscape');owned=true;
     // Exiting while the browser was still considering the request must not leave a lock.
     if(!wanted){release();return false;}
     return true;
    }catch{return false;}
   },release
  };
 }
 function hlsEngine({native,mse,ios=false,userAgent='',vendor=''}){
  // Chrome can report native HLS support without handling every live stream.
  // Keep Apple's native fullscreen/caption path; prefer bounded MSE elsewhere.
  const safari=vendor==='Apple Computer, Inc.'&&/Safari\//.test(userAgent)&&!/Chrome|Chromium|CriOS|Edg|OPR|Android/.test(userAgent);
  if(native&&(ios||safari))return 'native';
  if(mse)return 'hlsjs';
  return native?'native':null;
 }
 const api={fit,orientationLock,hlsEngine};
 if(typeof module==='object'&&module.exports)module.exports=api;else root.TaoPlayerLayout=api;
})(typeof window==='undefined'?globalThis:window);
