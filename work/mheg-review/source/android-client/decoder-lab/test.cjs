'use strict';
const {spawn}=require('node:child_process'),fs=require('node:fs'),os=require('node:os'),path=require('node:path');
(async()=>{
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),'taohub-local-decode-'));
 const chrome=spawn(process.env.CHROME_BIN||'google-chrome',['--headless','--no-sandbox','--disable-gpu','--allow-file-access-from-files','--remote-debugging-port=0','--user-data-dir='+profile,'about:blank'],{stdio:['ignore','ignore','pipe']});
 let ws;
 try{
  let logs='';const endpoint=await new Promise((resolve,reject)=>{const timeout=setTimeout(()=>reject(Error('Chrome startup timeout')),10000);chrome.stderr.on('data',b=>{logs+=b;const m=logs.match(/DevTools listening on ws:\/\/127\.0\.0\.1:(\d+)/);if(m){clearTimeout(timeout);resolve('http://127.0.0.1:'+m[1]);}});});
  const target=await (await fetch(endpoint+'/json/new?'+encodeURIComponent('file://'+path.resolve(__dirname,'../assets/decoder-lab.html')),{method:'PUT'})).json();
  ws=new WebSocket(target.webSocketDebuggerUrl);await new Promise((r,j)=>{ws.onopen=r;ws.onerror=j;});let id=0;const pending=new Map();
  ws.onmessage=e=>{const m=JSON.parse(e.data);if(pending.has(m.id)){pending.get(m.id)(m);pending.delete(m.id);}};
  function evaluate(expression){return new Promise(resolve=>{const n=++id;pending.set(n,resolve);ws.send(JSON.stringify({id:n,method:'Runtime.evaluate',params:{expression,returnByValue:true}}));});}
  let results;
  for(let i=0;i<45;i++){
   const m=await evaluate('window.TaoLabResults || null');results=m.result?.result?.value;if(results)break;
   await new Promise(r=>setTimeout(r,500));
  }
  if(!results){const m=await evaluate('document.getElementById("result").textContent');throw Error('Lab did not finish: '+m.result?.result?.value);}
  console.log(JSON.stringify(results,null,2));
  if(results.some(r=>!r.pass))process.exitCode=1;
 }finally{ws?.close();chrome.kill();await new Promise(r=>chrome.once('exit',r));await new Promise(r=>setTimeout(r,300));try{fs.rmSync(profile,{recursive:true,force:true,maxRetries:5,retryDelay:200});}catch{};}
})().catch(e=>{console.error(String(e));process.exitCode=1;});
