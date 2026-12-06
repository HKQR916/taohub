'use strict';
const vm=require('node:vm'),fs=require('node:fs'),assert=require('node:assert/strict');
const source=fs.readFileSync(require('node:path').join(__dirname,'../web/player.js'),'utf8');
function fixture(){
 const timers=new Map(),ids=new Map();let sequence=0;
 function element(){return {dataset:{},hidden:false,value:'',paused:true,ended:false,muted:false,volume:1,readyState:4,seekable:{length:0},attributes:{},events:{},
  classList:{values:new Set(),contains(x){return this.values.has(x);},add(x){this.values.add(x);},remove(x){this.values.delete(x);},toggle(x,on){if(on)this.add(x);else this.remove(x);}},
  style:{removeProperty(){}},contains(x){return this===x||x?.parent===this;},setAttribute(n,v){this.attributes[n]=v;},
  addEventListener(n,f){(this.events[n]??=[]).push(f);},emit(n,event={}){for(const fn of this.events[n]||[])fn(event);},dispatchEvent(){}};}
 const get=id=>{if(!ids.has(id))ids.set(id,element());return ids.get(id);};
 const video=get('video'),stage=element(),shell=element();shell.clientWidth=640;shell.clientHeight=360;shell.querySelector=()=>stage;
 const document=Object.assign(element(),{body:element(),getElementById:get,querySelector(s){return s==='#video'?video:s==='.player-shell'?shell:get(s.slice(1));}});
 const window=Object.assign(element(),{TaoPlayerLayout:require('../web/player-layout.js')});
 vm.runInNewContext(source,{document,window,screen:{},navigator:{userAgent:'Android'},localStorage:{getItem:()=>null,setItem(){}},MutationObserver:class{observe(){}},Event:class{},setTimeout(fn,ms){const id=++sequence;timers.set(id,{fn,ms});return id;},clearTimeout(id){timers.delete(id);}});
 const expire=()=>{const list=[...timers.values()];timers.clear();for(const t of list){assert.equal(t.ms,3500);t.fn();}};
 return {get,video,shell,document,window,expire,timers};
}
let checks=0;
function visible(f,value){const unfocused=!f.get('live-controls').contains(f.document.activeElement);assert.equal(f.shell.classList.contains('controls-awake'),value);assert.equal(f.get('live-controls').inert,!value&&unfocused);assert.equal(f.get('live-controls').attributes['aria-hidden'],String(!value&&unfocused));checks+=3;}
const f=fixture();visible(f,true);assert.equal(f.timers.size,0);checks++;
f.video.paused=false;f.video.emit('playing');visible(f,true);f.expire();visible(f,false);
// Touch/click focus stays on the fullscreen button; it must not pin controls open.
const button=f.get('live-fullscreen');button.parent=f.get('live-controls');f.document.activeElement=button;
f.shell.emit('pointerdown',{target:button});f.window.emit('pointerup');f.shell.emit('focusin');visible(f,true);f.expire();visible(f,false);
// Tapping the picture or moving a mouse reveals the controls again.
for(const event of ['pointerdown','pointermove']){f.shell.emit(event,{target:f.video});visible(f,true);f.expire();visible(f,false);}
// Holding a volume slider must not lose the adjustment under the pointer.
f.shell.emit('pointerdown',{target:button});f.expire();visible(f,true);f.window.emit('pointerup');f.expire();visible(f,false);
// Keyboard navigation keeps focused controls usable; leaving restarts the timer.
f.document.emit('keydown',{key:'Tab'});f.shell.emit('focusin');f.expire();visible(f,true);
f.document.activeElement=f.video;f.shell.emit('focusout');f.expire();visible(f,false);
// Pausing, finishing and resuming have explicit visibility/timer behaviour.
f.video.paused=true;f.video.emit('pause');visible(f,true);assert.equal(f.timers.size,0);checks++;
f.video.paused=false;f.video.emit('playing');f.expire();visible(f,false);
f.video.ended=true;f.video.emit('ended');visible(f,true);assert.equal(f.timers.size,0);checks++;
console.log(`${checks} player control timeout, pointer, keyboard and pause assertions passed`);
