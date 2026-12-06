import {decodeTS} from '../../bml-build/node_modules/web-bml/dist/server/decode_ts.js';
console.log=console.warn=console.error=()=>{};
onmessage=event=>{
 const data=event.data;
 if(!(data instanceof ArrayBuffer)||data.byteLength>262144){postMessage({error:'Invalid test input'});return;}
 try{
  const events:any[]=[];const reader=decodeTS({serviceId:1,parsePES:false,sendCallback:message=>{if(events.length<128)events.push(message);}});
  const bytes=new Uint8Array(data);for(let i=0;i<bytes.length;i+=188)reader.push(bytes.subarray(i,i+188));
  postMessage({events,nodeRuntime:typeof process!=='undefined'});
 }catch{postMessage({error:'Transport decode failed'});}
};
