'use strict';
const assert=require('node:assert/strict');
const gestures=require('../web/touch-gestures.js');
let assertions=0;
function check(a,b){assert.equal(a,b);assertions++;}
function fixture(navigator={userAgent:'iPhone',maxTouchPoints:5}){
 let time=0;const handlers=new Map(),options=new Map();
 const document={addEventListener(type,handler,opt){handlers.set(type,handler);options.set(type,opt);},removeEventListener(type){handlers.delete(type);}};
 const view={navigator,performance:{now:()=>time},MouseEvent:class{constructor(type,options){Object.assign(this,{type},options);}}};
 const stop=gestures.install(document,view);
 function target(){return {isConnected:true,clicks:0,events:[],closest(){return this.disabled?this:null;},dispatchEvent(event){this.events.push(event.type);if(event.type==='click')this.clicks++;}};}
 const button=target();
 function send(type,element=button,patch={}){
  const point={clientX:10,clientY:20,identifier:1};
  const e={touches:type==='touchend'?[]:[point],changedTouches:[point],target:element,cancelable:true,defaultPrevented:false,preventDefault(){this.defaultPrevented=true;},...patch};
  handlers.get(type)?.(e);return e;
 }
 function tap(element=button,patch={}){
  const start=send('touchstart',element,patch);time+=30;const end=send('touchend',element);
  if(!start.defaultPrevented&&!end.defaultPrevented)element.dispatchEvent(new view.MouseEvent('click',{}));
  time+=70;return {start,end};
 }
 return {document,view,handlers,options,stop,button,target,send,tap,advance(t){time+=t;}};
}
let f=fixture();check(f.options.get('touchstart').passive,false);check(f.options.get('touchend').passive,false);
check(f.tap().start.defaultPrevented,false);let tap=f.tap();check(tap.start.defaultPrevented,true);check(tap.end.defaultPrevented,true);check(f.button.clicks,2);
f.tap();check(f.button.clicks,3);check(f.button.events.slice(-3).join(','),'mousedown,mouseup,click');
check(f.send('dblclick').defaultPrevented,true);
check(gestures.install(f.document,f.view),f.stop);f.stop();check(f.handlers.size,0);
f=fixture({userAgent:'Mozilla Macintosh',platform:'MacIntel',maxTouchPoints:5});f.tap();check(f.tap().start.defaultPrevented,true);check(f.button.clicks,2);
f=fixture({userAgent:'Desktop Mac',platform:'MacIntel',maxTouchPoints:0});check(f.handlers.size,0);
f=fixture();f.tap();f.advance(500);check(f.tap().start.defaultPrevented,false);check(f.button.clicks,2);
f=fixture();f.tap();let point={clientX:200,clientY:200,identifier:1};check(f.send('touchstart',f.button,{touches:[point]}).defaultPrevented,false);
f=fixture();f.tap();check(f.send('touchstart',f.button,{touches:[{},{}]}).defaultPrevented,false);f.send('touchend');check(f.tap().start.defaultPrevented,false);
f=fixture();f.tap();f.send('touchstart');f.send('touchmove',f.button,{touches:[{clientX:60,clientY:20}]});f.send('touchend');check(f.button.clicks,1);
f=fixture();f.tap();f.send('touchstart');f.send('touchcancel');f.send('touchend');check(f.button.clicks,1);check(f.tap().start.defaultPrevented,false);
f=fixture();f.tap();f.button.disabled=true;f.tap();check(f.button.clicks,1);
f=fixture();f.tap();f.button.isConnected=false;f.tap();check(f.button.clicks,1);
f=fixture();f.tap();const other=f.target();f.tap(other);check(other.clicks,1);check(f.button.clicks,1);
f=fixture();f.tap();f.send('touchstart');f.advance(600);f.send('touchend');check(f.button.clicks,1);
console.log(assertions+' iOS double-tap / repeated activation / scroll / multi-touch assertions passed');
