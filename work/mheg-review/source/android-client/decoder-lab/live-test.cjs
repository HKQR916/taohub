'use strict';
const {spawn}=require('node:child_process'),fs=require('node:fs'),os=require('node:os'),path=require('node:path');
(async()=>{
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),'taohub-local-decode-'));
 const chrome=spawn(process.env.CHROME_BIN||'google-chrome',['--headless','--no-sandbox','--disable-gpu','--allow-file-access-from-files','--remote-debugging-port=0','--user-data-dir='+profile,'about:blank'],{stdio:['ignore','ignore','pipe']});
 let ws;
 try{
  let logs='';const endpoint=await new Promise((resolve,reject)=>{const timeout=setTimeout(()=>reject(Error('Chrome startup timeout')),10000);chrome.stderr.on('data',b=>{logs+=b;const m=logs.match(/DevTools listening on ws:\/\/127\.0\.0\.1:(\d+)/);if(m){clearTimeout(timeout);resolve('http://127.0.0.1:'+m[1]);}});});
  const target=await (await fetch(endpoint+'/json/new?'+encodeURIComponent('file://'+path.resolve(__dirname,'../assets/native-live.html')),{method:'PUT'})).json();
  ws=new WebSocket(target.webSocketDebuggerUrl);await new Promise((r,j)=>{ws.onopen=r;ws.onerror=j;});let id=0;const pending=new Map();
  ws.onmessage=e=>{const m=JSON.parse(e.data);if(pending.has(m.id)){pending.get(m.id)(m);pending.delete(m.id);}};
  function evaluate(expression){return new Promise(resolve=>{const n=++id;pending.set(n,resolve);ws.send(JSON.stringify({id:n,method:'Runtime.evaluate',params:{expression,returnByValue:true}}));});}
  const fixture=require('./fixture.json');
  async function value(expression){const r=await evaluate(expression);if(r.result?.exceptionDetails)throw Error(JSON.stringify(r.result.exceptionDetails));return r.result?.result?.value;}
  const wait=ms=>new Promise(r=>setTimeout(r,ms)),results=[];
  function check(pass,name){results.push({pass:!!pass,name});}
  for(let i=0;i<60;i++){if(await value('typeof TaoNative!=="undefined"'))break;await wait(100);}
  await value('TaoNative.init({service_id:1,first_audio_pts:0})');
  for(let i=0;i<30;i++){await wait(100);if(JSON.parse(await value('TaoNative.tick(0,null)')).ready)break;}
  let state=JSON.parse(await value('TaoNative.tick(0,'+JSON.stringify(fixture.transport)+')'));
  for(let i=0;i<30;i++){await wait(100);state=JSON.parse(await value('TaoNative.tick(0,null)'));if(state.captionCount>=2&&state.moduleCount>=1)break;}
  check(!state.error,'Live worker accepts chunked filtered transport');check(state.captionCount>=2,'ARIB groups decoded locally');check(state.moduleCount>=1,'DSM-CC module reassembled locally');
  function pixels(){return value(`(()=>{const c=document.querySelector('#caption canvas');if(!c)return false;const b=c.getContext('2d').getImageData(0,0,c.width,c.height).data;return b.some((v,i)=>i%4===3&&v>0)})()`);}
  for(let i=0;i<12;i++){await value('TaoNative.tick(.75,null)');await wait(80);}
  check(await pixels(),'ARIB text painted at native audio PTS');
  for(let i=0;i<12;i++){await value('TaoNative.tick(1.75,null)');await wait(80);}
  check(!await pixels(),'ARIB clear removes stale caption at original PTS');
  await value('TaoNative.data(true)');
  for(let i=0;i<60;i++){await wait(100);state=JSON.parse(await value('TaoNative.tick(1.75,null)'));if(state.bmlLoaded)break;}
  check(state.bmlLoaded,'Local BML loads cached carousel when opened');
  check(await value("document.querySelector('iframe').contentDocument===null&&!document.querySelector('iframe').sandbox.contains('allow-same-origin')"),'Opaque BML origin retained');
  check(await value("document.querySelector('iframe').sandbox.toString()==='allow-scripts'"),'No form, navigation, storage or same-origin privilege');
  await value('TaoNative.data(false)');check(await value('!document.querySelector("iframe")'),'Closing data releases BML frame');
  const oversized=Buffer.alloc(65536+188).toString('base64');await value('TaoNative.tick(1.75,'+JSON.stringify(oversized)+')');await wait(300);
  check(!!JSON.parse(await value('TaoNative.tick(1.75,null)')).error,'Oversized / unaligned worker input rejected');
  console.log(JSON.stringify(results,null,2));if(results.some(r=>!r.pass))process.exitCode=1;
 }finally{ws?.close();chrome.kill();await new Promise(r=>chrome.once('exit',r));await new Promise(r=>setTimeout(r,300));try{fs.rmSync(profile,{recursive:true,force:true,maxRetries:5,retryDelay:200});}catch{};}
})().catch(e=>{console.error(String(e));process.exitCode=1;});
