const assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs');
(async()=>{
 const events={},deleted=[],reads=[],network=[];
 const scope={URL,Promise,self:{location:{origin:'https://tv.example'},addEventListener:(n,f)=>events[n]=f,skipWaiting:async()=>{},clients:{claim:async()=>{}}},
  caches:{keys:async()=>['taohub-playback-engine-20261111','taohub-public-old','unrelated-app','taohub-public-mobile-layout-20261222'],delete:async k=>deleted.push(k),open:async k=>({addAll:async()=>{},match:async request=>{reads.push([k,request.url]);return 'current locale';}})},fetch:async r=>{network.push(r);return 'network';}};
 vm.runInNewContext(fs.readFileSync(require.resolve('../web/sw.js'),'utf8'),scope);
 let job;events.activate({waitUntil:p=>job=p});await job;
 assert.deepEqual(deleted,['taohub-playback-engine-20261111','taohub-public-old']);
 let response;events.fetch({request:{url:'https://tv.example/locales.js',method:'GET'},respondWith:p=>response=p});assert.equal(await response,'current locale');
 assert.equal(reads[0][0],'taohub-public-mobile-layout-20261222');
 for(const path of ['/api/me','/api/captions/private','/hls/session/token/master.m3u8','/locales.js?token=private']){
  let intercepted=false;events.fetch({request:{url:'https://tv.example'+path,method:'GET'},respondWith:()=>intercepted=true});assert.equal(intercepted,false);
 }
 assert.equal(network.length,0);console.log('Service worker: current locale cache, legacy cleanup and private request exclusion passed');
})().catch(e=>{console.error(e);process.exitCode=1;});
