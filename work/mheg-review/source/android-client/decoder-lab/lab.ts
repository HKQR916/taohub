import {demuxMPEGTS, ARIBB24JapaneseJIS8Tokenizer, ARIBB24JapaneseInitialParserState, CanvasMainThreadRenderer} from 'aribb24.js';
import {toBrowserTokenWithoutBitmap} from './node_modules/aribb24.js/dist/es/runtime/browser/types.mjs';
import fixture from './fixture.json';
declare const WORKER_SOURCE:string, BML_FRAME:string;
const results:any[]=[];const output=document.getElementById('result')!;
function check(value:boolean,name:string){results.push({name,pass:!!value});output.textContent=JSON.stringify(results,null,2);}
const bytes=Uint8Array.from(atob(fixture.transport),c=>c.charCodeAt(0));
async function run(){
 const worker=new Worker(URL.createObjectURL(new Blob([WORKER_SOURCE],{type:'text/javascript'})));
 const data:any=await Promise.race([new Promise(resolve=>{worker.onerror=e=>resolve({error:e.message});worker.onmessage=e=>resolve(e.data);worker.postMessage(bytes.buffer.slice(0));}),new Promise(resolve=>setTimeout(()=>resolve({error:'Worker timeout'}),8000))]);const rejected:any=await new Promise(resolve=>{worker.onmessage=e=>resolve(e.data);worker.postMessage(new ArrayBuffer(262145));});check(!!rejected.error,'Oversized test input rejected');worker.terminate();
 check(data.nodeRuntime===false,'No Node runtime needed for transport decoding');check(!data.error,'Browser worker reads raw TS'+(data.error?' · '+data.error:''));
 const events=data.events||[];check(events.some(e=>e.type==='pmt'&&e.components.some(c=>c.componentId===64)),'BML PMT decoded locally');
 const downloaded=events.find(e=>e.type==='moduleDownloaded');check(!!downloaded?.files.some(f=>atob(f.dataBase64).includes('BML DECODED ON THIS DEVICE')),'DSM-CC carousel reassembled locally');
 const iframe=document.getElementById('bml') as HTMLIFrameElement;iframe.sandbox.add('allow-scripts');
 const frameMessages:any[]=[];
 const loaded=new Promise(resolve=>{
  addEventListener('message',e=>{if(e.source!==iframe.contentWindow||!e.data?.taohubBML)return;frameMessages.push(e.data);if(e.data.type==='ready'){iframe.contentWindow!.postMessage({taohubBML:true,type:'receiver',settings:{network:false}},'*');iframe.contentWindow!.postMessage({taohubBML:true,type:'events',events},'*');}if(e.data.type==='loaded')resolve(true);});
  setTimeout(()=>resolve(false),7000);
 });
 iframe.srcdoc=BML_FRAME;const pageLoaded=await loaded;check(iframe.contentDocument===null&&!iframe.sandbox.contains('allow-same-origin'),'BML iframe remains opaque');check(pageLoaded as boolean,'BML page loaded in opaque local sandbox'+(pageLoaded?'':' · '+JSON.stringify(frameMessages).slice(0,1200))); 
 const captions:any[]=[];const readable=new ReadableStream({start(c){c.enqueue(bytes);c.close();}});
 for await(const e of demuxMPEGTS(readable,{serviceId:1,offset:'NONE'}))captions.push(e);
 check(captions.length>=2,'ARIB caption PES/data groups demuxed locally');
 const tokenizer=new ARIBB24JapaneseJIS8Tokenizer();let text='',clears=0;
 const renderer=new CanvasMainThreadRenderer({resize:{target:'container'}});renderer.onAttach(document.getElementById('caption')!);renderer.onContainerResize(960,540);
 let drew=false,cleared=false,visibleTokens:any[]=[],clearTokens:any[]=[];
 for(const event of captions){
  if(event.data.tag!=='CaptionStatement')continue;
  const tokens=tokenizer.tokenize(event.data);text+=tokens.filter(t=>t.tag==='Character').map((t:any)=>t.character).join('');clears+=tokens.filter(t=>t.tag==='ClearScreen').length;
  renderer.render(ARIBB24JapaneseInitialParserState,toBrowserTokenWithoutBitmap(tokens),{association:'ARIB',language:'jpn'});
  const canvas=renderer.getPresentationCanvas(),pixels=canvas.getContext('2d')!.getImageData(0,0,canvas.width,canvas.height).data;
  const hasPixels=pixels.some((v,i)=>i%4===3&&v>0);if(hasPixels){drew=true;visibleTokens=tokens;}else if(drew){cleared=true;clearTokens=tokens;}
 }
 check(text.includes(fixture.expected),'Japanese characters decoded from broadcast bytes');check(clears>=2,'ARIB clear commands decoded');check(drew,'ARIB caption bitmap rendered on device');check(cleared,'Clear command removes bitmap');
 if(drew&&cleared){let show=true;const draw=()=>{renderer.render(ARIBB24JapaneseInitialParserState,toBrowserTokenWithoutBitmap(show?visibleTokens:clearTokens),{association:'ARIB',language:'jpn'});show=!show;};draw();setInterval(draw,2000);}
 document.getElementById('summary')!.textContent=results.every(r=>r.pass)?'PASS · local synthetic decoding':'Some tests failed · see results';
 (window as any).TaoLabResults=results;
}
run().catch(e=>{check(false,String(e));(window as any).TaoLabResults=results;});
