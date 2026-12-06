'use strict';
const assert=require('node:assert/strict'),L=require('../web/player-layout.js');let checks=0;
const check=value=>{assert.ok(value);checks++;};
(async()=>{
 for(const [w,h] of [[390,844],[844,390],[768,1024],[1024,768],[1512,949],[1920,1080]]){
  for(const rotate of [false,true]){
   const stage=L.fit(w,h,rotate);
   check(Math.abs(stage.width/stage.height-16/9)<1e-9);
   const boundWidth=rotate?stage.height:stage.width,boundHeight=rotate?stage.width:stage.height;
   check(boundWidth<=w+1e-9&&boundHeight<=h+1e-9);
   check(Math.abs(boundWidth-w)<1e-9||Math.abs(boundHeight-h)<1e-9);
  }
 }
 check(L.fit(0,0).width===0);check(L.fit(-20,NaN).height===0);
 check(await L.orientationLock(undefined).acquire()===false);
 let unlocked=0,requested='';
 const good=L.orientationLock({lock:async value=>{requested=value;},unlock:()=>unlocked++});
 check(await good.acquire());check(requested==='landscape');good.release();good.release();check(unlocked===1);
 const denied=L.orientationLock({lock:async()=>{throw new Error('NotSupportedError');},unlock:()=>unlocked++});
 check(await denied.acquire()===false);denied.release();check(unlocked===1);
 let resolve;
 const pending=L.orientationLock({lock:()=>new Promise(done=>{resolve=done;}),unlock:()=>unlocked++});
 const result=pending.acquire();pending.release();resolve();check(await result===false);check(unlocked===2);
 console.log(`${checks} player geometry and orientation assertions passed`);
})().catch(error=>{console.error(error);process.exitCode=1;});
