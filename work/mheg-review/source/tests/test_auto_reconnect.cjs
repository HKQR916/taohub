'use strict';
const assert=require('node:assert/strict'),reconnect=require('../web/reconnect.js');
let checks=0;
function equal(actual,expected){assert.deepEqual(actual,expected);checks++;}
equal(reconnect.normalize(null),{enabled:true,timeout_seconds:15});
equal(reconnect.normalize({enabled:false,timeout_seconds:30}),{enabled:false,timeout_seconds:30});
equal(reconnect.normalize({enabled:true,timeout_seconds:9}),{enabled:true,timeout_seconds:15});
const store={value:null,getItem(){return this.value;},setItem(_,v){this.value=v;}};
equal(reconnect.load(store),{enabled:true,timeout_seconds:15});
reconnect.save(store,{enabled:false,timeout_seconds:60});equal(reconnect.load(store),{enabled:false,timeout_seconds:60});

let clock=0,sequence=0,retries=[],statuses=[],timers=new Map(),cleared=[];
const controller=reconnect.create({settings:{enabled:true,timeout_seconds:10},now:()=>clock,
 setTimer(fn,ms){const id=++sequence;timers.set(id,{fn,ms});return id;},
 clearTimer(id){cleared.push(id);timers.delete(id);},retry:value=>retries.push(value),status:value=>statuses.push(value)});
equal(controller.interrupt('fatal',7),true);equal([...timers.values()].map(x=>x.ms),[10000]);equal(statuses,[{reason:'fatal',seconds:10}]);
controller.recovered();equal(timers.size,0);equal(cleared,[1]);
controller.interrupt('ended',8);const pending=[...timers.values()][0];pending.fn();equal(retries,[{reason:'ended',lastToken:8}]);
controller.configure({enabled:false,timeout_seconds:10});equal(controller.interrupt('fatal',9),false);

controller.configure({enabled:true,timeout_seconds:10});controller.recovered();retries=[];clock=0;
controller.sample({active:true,time:1,token:11});clock=9000;controller.sample({active:true,time:1,token:11});equal(retries,[]);
clock=10000;controller.sample({active:true,time:1,token:11});equal(retries,[{reason:'stalled',lastToken:11}]);
// Progress resets the stall clock, but a fatal interruption remains armed until a real playing event.
controller.interrupt('network',12);controller.sample({active:true,time:2,token:12});equal(controller.pending,true);
controller.recovered();equal(controller.pending,false);
clock=25000;controller.sample({active:true,time:3,token:12});clock=40000;controller.sample({active:true,paused:true,time:3,token:12});equal(retries.length,1);
// Hidden pages are not diagnosed as stalled; a real fatal event can still arm recovery.
clock=60000;controller.sample({active:true,hidden:true,time:3,token:13});clock=90000;controller.sample({active:true,hidden:true,time:3,token:13});equal(retries.length,1);
controller.interrupt('fatal',13);equal(controller.pending,true);controller.stop();equal(controller.pending,false);
console.log(`${checks} auto reconnect defaults, persistence, interruption, recovery and stall assertions passed`);
