'use strict';
const fs=require('node:fs'),vm=require('node:vm'),path=require('node:path'),assert=require('node:assert/strict');
let sequence=0,calls=0;const native=new Map(),timers=new Map();
const context={requestAnimationFrame:f=>{const id=++sequence;native.set(id,f);return id;},cancelAnimationFrame:id=>native.delete(id),setTimeout:f=>{const id=++sequence;timers.set(id,f);return id;},clearTimeout:id=>timers.delete(id),performance:{now:()=>123}};
const code=fs.readFileSync(path.join(__dirname,'../bml-build/frame-clock.js'),'utf8').replace(/export function /g,'function ')+'\nglobalThis.clock={requestAnimationFrame,cancelAnimationFrame};';
vm.runInNewContext("(function(){"+code+"})()",context);const clock=context.clock;
clock.requestAnimationFrame(t=>{calls++;assert.equal(t,123);});
const timeout=[...timers.values()][0];timeout();assert.equal(calls,1);assert.equal(native.size,0);
// A late native callback or repeated timeout must not execute interpreter work twice.
timeout();assert.equal(calls,1);timers.clear();
clock.requestAnimationFrame(t=>{calls++;assert.equal(t,456);});
[...native.values()][0](456);assert.equal(calls,2);assert.equal(timers.size,0);
const id=clock.requestAnimationFrame(()=>calls++);const stale=[...timers.values()][0];clock.cancelAnimationFrame(id);stale();assert.equal(calls,2);assert.equal(native.size,0);assert.equal(timers.size,0);
console.log('BML tasks progress with suspended paints, preserve native timing, and cancel safely.');
