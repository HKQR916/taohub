import {decodeTS} from '../../bml-build/node_modules/web-bml/dist/server/decode_ts.js';
import {demuxMPEGTS} from 'aribb24.js';
console.log=console.warn=console.error=()=>{};
let reader:any, stream:ReadableStreamDefaultController<Uint8Array>, count=0, total=0, outstanding=0, failed=false, captionCount=0,captionBytes=0,transportBytes=0;
function fail(){if(failed)return;failed=true;postMessage({error:'Local transport resource limit / decode failure'});try{stream?.error(new Error('stopped'));}catch{}}
onmessage=e=>{if(failed)return;try{
 if(e.data?.init){if(reader)throw Error();const service=e.data.service;if(!Number.isInteger(service)||service<1||service>65535)throw Error();
  reader=decodeTS({serviceId:service,parsePES:false,sendCallback:message=>{
   if(message.type==='pcr')return; // Presentation PCR comes from native audio, not network arrival.
   if(++count>512)throw Error();
   const size=JSON.stringify(message).length;if(size>2*1024*1024||total+size>4*1024*1024)throw Error();total+=size;postMessage({event:message});
  }});
  const input=new ReadableStream<Uint8Array>({start(c){stream=c;}});
  (async()=>{try{for await(const caption of demuxMPEGTS(input,{serviceId:service,offset:'NONE'})){
   if(++captionCount>4096)throw Error();
   const units=caption.data.units||[];if(units.length>256||units.some((u:any)=>u.tag==='Bitmap'||u.data.byteLength>65536))throw Error();
   captionBytes+=units.reduce((s:number,u:any)=>s+u.data.byteLength,0);if(captionBytes>4*1024*1024)throw Error();postMessage({caption});
  }}catch{fail();}})();postMessage({ready:true});return;
 }
 const bytes=e.data?.bytes;if(!reader||!(bytes instanceof Uint8Array)||bytes.length>65536||bytes.length%188)throw Error();count=0;total=0;transportBytes+=bytes.length;if(transportBytes>32*1024*1024)throw Error();
 if(outstanding+bytes.length>1024*1024)throw Error();outstanding+=bytes.length;
 // Pull stream backpressure bounds both decoder queues, not just postMessage input.
 if(stream.desiredSize!==null&&stream.desiredSize< -8)throw Error();
 for(let i=0;i<bytes.length;i+=188)reader.push(bytes.subarray(i,i+188));stream.enqueue(bytes);outstanding-=bytes.length;postMessage({ack:true});
 }catch{fail();}};
