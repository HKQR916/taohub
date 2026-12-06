'use strict';
const assert=require('node:assert/strict'),G=require('../web/tao-gags.js');let checks=0;
const equal=(a,b)=>{assert.deepEqual(a,b);checks++;};
// HK time, including midnight, must be independent of the device's local timezone.
equal(G.hongKongHour(new Date('2026-10-21T15:00:00Z')),23);
equal(G.hongKongHour(new Date('2026-10-21T16:00:00Z')),0);
equal(G.hongKongHour(new Date('2026-10-21T22:00:00Z')),6);
for(const options of [{},{hour:23},{hour:0},{hour:5},{hour:6,slot:1},{paused:true,muted:true,hour:0},{muted:true},{slot:3}])equal(G.radioCue(options),'堂主陪你聽多陣');
// Six taps cannot activate the secret; timeout and successful activation both reset it.
const tap=G.taps();for(let i=0;i<6;i++)equal(tap(i*100),false);
equal(tap(600),true);equal(tap(700),false);equal(tap(10000),false);
for(let i=1;i<6;i++)equal(tap(10000+i*100),false);equal(tap(10600),true);
// A retry toast belongs to one successful playback, never preparation, old events or settings.
const cue=G.recovery();equal(cue.played(1),'');cue.start(1,'reconnect');equal(cue.played(0),'');
equal(cue.played(1),G.line('reconnected'));equal(cue.played(1),'');
cue.start(2,'reconnect');cue.start(3,'settings');equal(cue.played(2),'');equal(cue.played(3),'');
cue.start(4,'reconnect');cue.cancel();equal(cue.played(4),'');equal(G.line('unknown'),'');
console.log(`${checks} Director gag timing and state assertions passed`);
