import {MPEGTSFeeder,muxDatagroup,muxIndependentPES,CanvasMainThreadRenderer} from 'aribb24.js';
declare const WORKER_SOURCE:string,BML_FRAME:string;
const W=window as any;let worker:Worker,feeder:MPEGTSFeeder,renderer:CanvasMainThreadRenderer,base=0,now:number|null=null,error='',busy=false,ready=false;
let frame:HTMLIFrameElement|null=null,frameReady=false,rect:any=null,cache=new Map<string,any>(),cacheSize=0,last:any,captionCount=0,moduleCount=0,bmlLoaded=false;
const wrap=2**33/90000;
function unwrap(time:number){return base+((time-base+wrap/2)%wrap+wrap)%wrap-wrap/2;}
function post(data:any){frame?.contentWindow?.postMessage({taohubBML:true,...data},'*');}
function store(event:any){
 if(event.type==='pcr')return;
 if(event.type==='moduleListUpdated'){
  const ids=new Set(event.modules.map((m:any)=>m.id));
  for(const [key,old] of cache)if(old.type==='moduleDownloaded'&&old.componentId===event.componentId&&(!ids.has(old.moduleId)||old.dataEventId!==event.dataEventId)){cacheSize-=JSON.stringify(old).length;cache.delete(key);}
 }
 const key=event.type==='moduleDownloaded'?event.type+':'+event.componentId+':'+event.moduleId:event.type==='moduleListUpdated'?event.type+':'+event.componentId:event.type;
 if(cache.has(key))cacheSize-=JSON.stringify(cache.get(key)).length;
 cache.set(key,event);cacheSize+=JSON.stringify(event).length;if(cacheSize>32*1024*1024||cache.size>1024)throw Error('Carousel cache limit');
 if(frameReady)post({type:'events',events:[event]});
}
addEventListener('message',e=>{if(!frame||e.source!==frame.contentWindow||!e.data?.taohubBML)return;
 if(e.data.type==='ready'){frameReady=true;post({type:'receiver',settings:{network:false}});post({type:'events',events:[...cache.values()]});}
 if(e.data.type==='loaded')bmlLoaded=true;
 if(e.data.type==='videoRect'){
  const r=e.data.rect;if(!r||!['left','top','width','height'].every(k=>Number.isFinite(r[k]))||r.left<0||r.top<0||r.width<.05||r.height<.05||r.left+r.width>1.001||r.top+r.height>1.001)return;
  rect={left:r.left,top:r.top,right:Math.min(1,r.left+r.width),bottom:Math.min(1,r.top+r.height)};
  const target=document.getElementById('caption')!;Object.assign(target.style,{left:r.left*100+'%',top:r.top*100+'%',width:r.width*100+'%',height:r.height*100+'%'});resize();
 }
});
function resize(){const r=document.getElementById('caption')!.getBoundingClientRect();renderer?.onContainerResize(r.width,r.height);}
addEventListener('resize',resize);
W.TaoNative={
 init(meta:any){base=meta.first_audio_pts/90000;feeder=new MPEGTSFeeder({receive:{language:0}});renderer=new CanvasMainThreadRenderer({resize:{target:'container'}});renderer.onAttach(document.getElementById('caption')!);resize();
  worker=new Worker(URL.createObjectURL(new Blob([WORKER_SOURCE],{type:'text/javascript'})));worker.onerror=()=>{error='Worker failed';};worker.onmessage=e=>{try{
   if(e.data.error){error=e.data.error;return;}if(e.data.ready){ready=true;return;}if(e.data.ack){busy=false;return;}
   if(e.data.event){if(e.data.event.type==='moduleDownloaded')moduleCount++;store(e.data.event);}
   if(e.data.caption){captionCount++;const c=e.data.caption;feeder.feedB24(muxIndependentPES({tag:'Caption',data:muxDatagroup(c.data)}),unwrap(c.pts),unwrap(c.dts));}
  }catch{error='Caption / BML input rejected';}};worker.postMessage({init:true,service:meta.service_id});return true;
 },
 tick(time:number|null,data:string|null){try{
  if(error)return JSON.stringify({error});
  if(data){if(!ready||busy){error='Worker backpressure exceeded';return JSON.stringify({error});}const bytes=Uint8Array.from(atob(data),c=>c.charCodeAt(0));busy=true;worker.postMessage({bytes},[bytes.buffer]);}
  if(Number.isFinite(time)&&time!==null){now=time;const current=feeder?.content(time);if(current&&time<current.pts+current.duration){if(last!==current){renderer.render(current.state,current.data,current.info);last=current;}}else{renderer?.clear();last=null;}
   if(frameReady)post({type:'events',events:[{type:'pcr',pcrBase:Math.round(time*90000)%(2**33),pcrExtension:0}]});
  }
  return JSON.stringify({...(rect?{videoRect:rect}:{}),ready,busy,captionCount,moduleCount,bmlLoaded,captionPts:last?.pts??null});
 }catch{error='Local decoder rejected input';return JSON.stringify({error});}},
 data(open:boolean){if(open&&!frame){frame=document.createElement('iframe');frame.title='Local BML';frame.sandbox.add('allow-scripts');document.body.prepend(frame);frame.srcdoc=BML_FRAME;}else if(!open&&frame){frame.remove();frame=null;frameReady=false;rect=null;Object.assign(document.getElementById('caption')!.style,{left:'0',top:'0',width:'100%',height:'100%'});resize();}},
 key(key:number){if(Number.isInteger(key)&&key>=1&&key<=24)post({type:'key',key});}
};
