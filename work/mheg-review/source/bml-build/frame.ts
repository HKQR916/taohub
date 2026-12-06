import {BMLBrowser,OverlayInputApplication} from 'web-bml';
import {localStorage as receiverStorage,hydrateStorage,watchStorage} from './memory-storage.js';
import {networkBridge} from './network.js';
import touchGestures from '../web/touch-gestures.js';
touchGestures.install(document,window);
declare const TaoBMLFonts:any;
const send=(type:string,extra:any={})=>parent.postMessage({taohubBML:true,type,...extra},'*');
const network=networkBridge(send);
watchStorage((key:string,value:string|null)=>send('storage-change',{key,value}));
const root=document.querySelector('#root') as HTMLElement;
const content=document.querySelector('#content') as HTMLElement;
const media=document.querySelector('#media') as HTMLElement;
let width=960,height=540,started=false,pendingData=false,dataTimer:any=null,dataAttempts=0;
function openData(){
 if(!pendingData)return;
 clearTimeout(dataTimer);
 // A broadcaster may subscribe only after its startup timer/module locks finish.
 // Sending d before that subscription silently loses the key (notably TBS).
 const subscribed=(browser as any).documentElement?.querySelector('beitem[type="DataButtonPressed"][subscribe="subscribe"][onoccur]');
 if(!subscribed){if(dataAttempts++<480)dataTimer=setTimeout(openData,250);return;}
 pendingData=false;started=true;browser.content.processKeyDown(20);browser.content.processKeyUp(20);
}
function autoData(){if(!started&&browser.content.invisible===true){pendingData=true;openData();}}
const browser=new BMLBrowser({
 containerElement:content,mediaElement:media,videoPlaneModeEnabled:true,tabIndex:0,
 fonts:TaoBMLFonts,
 inputApplication:new OverlayInputApplication(document.querySelector('#input') as HTMLElement),
 ip:network.ip,
 showErrorMessage:(title,message)=>send('status',{text:(title+': '+message).slice(0,500)}),
 indicator:{setUrl(){},setReceivingStatus(receiving){send('receiving',{receiving});},setNetworkingGetStatus(){},setNetworkingPostStatus(){},setEventName(){}},
 log:{level:'error'}
});
function fit(){const scale=Math.min(innerWidth/width,innerHeight/height);root.style.width=width+'px';root.style.height=height+'px';root.style.transform=`translate(-50%,-50%) scale(${scale})`;}
function rect(){
 const element=browser.getVideoElement();
 if(!element)return;
 const r=element.getBoundingClientRect();
 send('videoRect',{rect:{left:r.left/innerWidth,top:r.top/innerHeight,width:r.width/innerWidth,height:r.height/innerHeight}});
}
browser.addEventListener('load',event=>{
 width=event.detail.resolution.width;height=event.detail.resolution.height;fit();
 send('loaded',{width,height});setTimeout(rect,0);
 setTimeout(autoData,500);
});
browser.addEventListener('videochanged',rect);
browser.addEventListener('invisible',event=>{send('invisible',{value:event.detail});if(event.detail)setTimeout(autoData,250);});
addEventListener('resize',()=>{fit();rect();});
addEventListener('message',event=>{
 if(event.source!==parent||!event.data?.taohubBML)return;
 network.receive(event.data);
 if(event.data.type==='storage-hydrate')hydrateStorage(event.data.values);
 if(event.data.type==='receiver'){
  network.setEnabled(event.data.settings?.network===true);
  const value=event.data.settings||{},prefix='nvram_prefix=receiverinfo%2F';
  const store=(key:string,bytes:number[])=>receiverStorage.setItem(prefix+key,btoa(String.fromCharCode(...bytes)));
  // Whitelisted receiver fields only. Broadcast documents never see application storage.
  if(typeof value.zipcode==='string'&&/^\d{7}$/.test(value.zipcode))store('zipcode',[...value.zipcode].map(c=>c.charCodeAt(0)));
  else receiverStorage.removeItem(prefix+'zipcode');
  store('prefecture',[Number.isInteger(value.prefecture)&&value.prefecture>=1&&value.prefecture<=50?value.prefecture:255]);
  const region=Number.isInteger(value.regioncode)&&value.regioncode>=0&&value.regioncode<=4095?value.regioncode:0;
  store('regioncode',[region>>8,region&255]);
 }
 if(event.data.type==='events')for(const message of event.data.events||[]){try{browser.emitMessage(message);}catch{send('status',{text:'This data page uses an unsupported BML feature.'});}}
 if(event.data.type==='key'&&event.data.key===20){started=true;pendingData=true;dataAttempts=0;openData();return;}
 if(event.data.type==='key'&&Number.isInteger(event.data.key)&&event.data.key>=1&&event.data.key<=26){browser.content.processKeyDown(event.data.key);browser.content.processKeyUp(event.data.key);}
});
fit();send('ready');
