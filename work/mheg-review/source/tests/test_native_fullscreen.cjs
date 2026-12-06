'use strict';
const vm=require('node:vm'),fs=require('node:fs'),assert=require('node:assert/strict');
const source=fs.readFileSync(require('node:path').join(__dirname,'../web/player.js'),'utf8');
function fixture(ua,preference='auto'){
 const ids=new Map(),events={};let native=0,page=0;
 const element=()=>({dataset:{},hidden:false,value:'',paused:true,ended:false,muted:false,volume:1,readyState:4,seekable:{length:0},classList:{values:new Set(),contains(x){return this.values.has(x);},add(x){this.values.add(x);},remove(x){this.values.delete(x);},toggle(x,on){if(on)this.add(x);else this.remove(x);}},style:{removeProperty(){}},setAttribute(){},addEventListener(n,f){(this.events??={})[n]=f;},dispatchEvent(){}});
 const get=id=>{if(!ids.has(id))ids.set(id,element());return ids.get(id);};
 const video=get('video');video.webkitEnterFullscreen=()=>native++;
 const stage=element(),shell=element();shell.clientWidth=390;shell.clientHeight=844;shell.querySelector=()=>stage;shell.requestFullscreen=async()=>{page++;};
 const document={body:element(),getElementById:get,querySelector(s){return s==='#video'?video:s==='.player-shell'?shell:get(s.slice(1));},addEventListener(n,f){events[n]=f;}};
 vm.runInNewContext(source,{document,window:{TaoPlayerLayout:require('../web/player-layout.js'),addEventListener(){}},screen:{},navigator:{userAgent:ua},localStorage:{getItem:()=>preference,setItem(){}},MutationObserver:class{observe(){}},Event:class{},setTimeout,clearTimeout});
 return {get,video,shell,stage,native:()=>native,page:()=>page};
}
(async()=>{
 let f=fixture('iPhone');await f.get('live-fullscreen').onclick();assert.equal(f.native(),1);assert.equal(f.page(),0);assert.equal(f.shell.classList.contains('theater-fullscreen'),false);
 f=fixture('iPhone','page');await f.get('live-fullscreen').onclick();assert.equal(f.native(),0);assert.equal(f.page(),1);
 f=fixture('iPhone');f.video.readyState=0;await f.get('live-fullscreen').onclick();assert.equal(f.native(),0);assert.match(f.get('message').textContent,/Wait/);
 f=fixture('iPhone');f.stage.classList.add('data-active');await f.get('live-fullscreen').onclick();assert.equal(f.native(),1);assert.equal(f.page(),0);assert.match(f.get('message').textContent,/data broadcast/);
 f=fixture('Desktop');await f.get('live-fullscreen').onclick();assert.equal(f.native(),0);assert.equal(f.page(),1);
 f=fixture('Desktop');f.shell.dataset.recording='true';f.video.events.emptied();assert.equal(f.get('live-edge').hidden,true);f.shell.dataset.recording='false';f.video.events.emptied();assert.equal(f.get('live-edge').hidden,false);
 console.log('14 native fullscreen selection assertions passed');
})().catch(e=>{console.error(e);process.exitCode=1;});
