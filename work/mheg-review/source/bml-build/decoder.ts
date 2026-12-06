import {decodeTS} from 'web-bml/ts';
// The transport is JSON only; upstream diagnostic text must never enter stdout.
console.log=console.warn=console.error=()=>{};
let lastPCR=0;
const sid=Number(process.env.BML_SERVICE_ID);
const serviceId=Number.isInteger(sid)&&sid>0&&sid<=65535?sid:undefined;
const reader=decodeTS({serviceId,parsePES:false,sendCallback(message){
 if(message.type==='pcr'){
  if(Date.now()-lastPCR<250)return;
  lastPCR=Date.now();
 }
 process.stdout.write(JSON.stringify(message)+'\n');
}});
process.stdin.on('data',chunk=>{
 try{reader.push(chunk);}catch(error){process.exitCode=1;process.stdin.destroy();}
});
process.stdin.on('end',()=>process.exit());
