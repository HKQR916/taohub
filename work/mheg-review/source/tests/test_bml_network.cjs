'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const source=fs.readFileSync(path.join(__dirname,'../bml-build/network.js'),'utf8').replace('export function networkBridge','function networkBridge')+'\nglobalThis.factory=networkBridge;';
const context={Uint8Array,Headers,btoa,atob,Map,Promise,setTimeout,clearTimeout,Error,Number};
vm.runInNewContext(source,context);const factory=context.factory;
(async()=>{
 const requests=[];const bridge=factory((type,value)=>requests.push({type,...value}));
 assert.equal(bridge.ip.isIPConnected(),0);assert.equal(Object.keys(await bridge.ip.get('https://data.example.jp/')).length,0);assert.equal(requests.length,0);
 bridge.setEnabled(true);assert.equal(bridge.ip.isIPConnected(),1);
 const get=bridge.ip.get('https://data.example.jp/news');assert.equal(requests[0].method,'GET');
 bridge.receive({type:'network-result',request:1,result:{status:200,body:btoa('BML'),headers:{'content-type':'text/x-arib-bml'}}});
 const response=await get;assert.equal(response.statusCode,200);assert.equal(Buffer.from(response.response).toString(),'BML');assert.equal(response.headers.get('content-type'),'text/x-arib-bml');
 const post=bridge.ip.transmitTextDataOverIP('https://data.example.jp/vote',new Uint8Array([65,66]));assert.equal(requests[1].body,btoa('AB'));
 bridge.receive({type:'network-result',request:2,result:null});assert.equal((await post).resultCode,-1);
 // Invalid, oversized or unsolicited responses never become receiver data.
 const invalid=bridge.ip.get('https://data.example.jp/');bridge.receive({type:'network-result',request:3,result:{status:200,body:'not base64'}});assert.equal(Object.keys(await invalid).length,0);
 const check=bridge.ip.confirmIPNetwork('d.tv-asahi.co.jp',false,3000);assert.equal(requests[3].method,'CHECK');assert.equal(requests[3].url,'http://d.tv-asahi.co.jp/');assert.equal(requests[3].timeout_ms,3000);assert.equal(requests[3].body,'');
 bridge.receive({type:'network-result',request:4,result:{connection:{success:true,ipAddress:'93.184.216.34',responseTimeMillis:12}}});assert.equal((await check).success,true);
 const failed=bridge.ip.confirmIPNetwork('d.tv-asahi.co.jp',false,99999);assert.equal(requests[4].timeout_ms,5000);bridge.receive({type:'network-result',request:5,result:{connection:{success:false,ipAddress:null,responseTimeMillis:null}}});assert.equal((await failed).success,false);
 const malformed=bridge.ip.confirmIPNetwork('d.tv-asahi.co.jp',false,3000);bridge.receive({type:'network-result',request:6,result:{connection:{success:true,ipAddress:'93.184.216.34',responseTimeMillis:-1}}});assert.equal(await malformed,null);
 assert.equal(await bridge.ip.confirmIPNetwork('d.tv-asahi.co.jp',true,3000),null);assert.equal(await bridge.ip.confirmIPNetwork('private.example.jp:22',false,3000),null);assert.equal(requests.length,6);
 bridge.setEnabled(false);assert.equal(Object.keys(await bridge.ip.get('https://data.example.jp/')).length,0);
 assert.equal(await bridge.ip.confirmIPNetwork('d.tv-asahi.co.jp',false,3000),null);assert.equal(requests.length,6);
 // A BML page may ask for images and shared scripts in one burst. The parent
 // accepts one request at a time: every accepted resource must still complete.
 const burst=[],serial=factory((type,value)=>burst.push({type,...value}));serial.setEnabled(true);
 const resources=Array.from({length:20},(_,i)=>serial.ip.get('https://data.example.jp/asset'+i));
 assert.equal(burst.length,1);
 serial.receive({type:'network-result',request:2,result:{status:200,body:btoa('unsolicited')}});assert.equal(burst.length,1);
 for(let i=0;i<20;i++){
  assert.equal(burst.length,i+1);assert.equal(burst[i].url,'https://data.example.jp/asset'+i);
  serial.receive({type:'network-result',request:burst[i].request,result:i===4?null:{status:200,body:btoa('asset'+i)}});
 }
 const values=await Promise.all(resources);assert.equal(values.length,20);assert.equal(Object.keys(values[4]).length,0);
 assert.equal(Buffer.from(values[19].response).toString(),'asset19');
 assert.equal(values[0].headers.get('cache-control'),'private, max-age=60');
 const stopped=[],stop=factory((type,value)=>stopped.push(value));stop.setEnabled(true);
 const old=stop.ip.get('https://data.example.jp/active'),queued=stop.ip.get('https://data.example.jp/queued');
 stop.setEnabled(false);assert.equal(Object.keys(await old).length,0);assert.equal(Object.keys(await queued).length,0);
 stop.setEnabled(true);const resumed=stop.ip.get('https://data.example.jp/resumed');assert.equal(stopped.length,1);
 stop.receive({type:'network-result',request:stopped[0].request,result:null});assert.equal(stopped.length,2);
 stop.receive({type:'network-result',request:stopped[1].request,result:{status:200,body:btoa('resumed')}});assert.equal(Buffer.from((await resumed).response).toString(),'resumed');
 const bounded=[],budget=factory((type,value)=>bounded.push(value));budget.setEnabled(true);
 const large=Array.from({length:16},(_,i)=>budget.ip.get('https://data.example.jp/'+i));
 const megabyte=Buffer.alloc(1048576).toString('base64');
 for(let i=0;i<8;i++)budget.receive({type:'network-result',request:bounded[i].request,result:{status:200,body:megabyte}});
 const limited=await Promise.all(large);assert.equal(bounded.length,8);assert.equal(Object.keys(limited[15]).length,0);
 console.log('Concurrent BML resources complete in order, errors advance the queue, disable cancels queued work, and the byte budget stops downloads.');
 const html=fs.readFileSync(path.join(__dirname,'../web/bml-frame.html'),'utf8');
 assert.match(html,/connect-src 'none'/);assert.match(html,/form-action 'none'/);
 console.log('BML network bridge: offline, GET/POST, bounded TCP check, malformed/ICMP rejection and sandbox CSP passed');
})().catch(error=>{console.error(error);process.exitCode=1;});
