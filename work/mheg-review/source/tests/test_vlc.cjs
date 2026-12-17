'use strict';
const assert=require('node:assert/strict'),v=require('../web/vlc.js');
const token='a'.repeat(48),id='b'.repeat(32),base='https://tv.example:8787',url=base+'/hls/'+id+'/'+token+'/master.m3u8',raw=base+'/ts/'+id+'/'+token+'/stream.ts';
assert.equal(v.streamUrl(url,base),url);
assert.equal(v.streamUrl(raw,base),raw);
assert.equal(v.isRawTs(raw),true);assert.equal(v.isRawTs(url),false);
const scoped=base+'/tvh/'+'c'.repeat(32)+'/hls/'+id+'/'+token+'/index.m3u8',scopedRaw=base+'/tvh/'+'c'.repeat(32)+'/ts/'+id+'/'+token+'/stream.ts';
assert.equal(v.streamUrl(scoped,base),scoped);assert.equal(v.streamUrl(scopedRaw,base),scopedRaw);
for(const bad of ['https://other.example'+new URL(url).pathname,'file:///etc/passwd',url+'?option=bad',url+'#bad',url.replace(token+'/',''),'https://u:p@tv.example:8787'+new URL(url).pathname,raw+'?a=1'])assert.throws(()=>v.streamUrl(bad,base));
for(const [nav,want] of [[{userAgent:'iPhone'},'ios'],[{platform:'MacIntel',maxTouchPoints:5},'ios'],[{userAgent:'Android TV'},'android'],[{userAgent:'Windows NT'},'windows'],[{userAgent:'Macintosh'},'macos'],[{userAgent:'Linux x86_64'},'linux']])assert.equal(v.platform(nav),want);
const ios=new URL(v.launchUrl(url,'ios'));assert.equal(ios.protocol,'vlc-x-callback:');assert.equal(ios.searchParams.get('url'),url);
const android=v.launchUrl(url,'android');assert.ok(android.startsWith('intent://tv.example:8787/hls/'));assert.ok(android.endsWith('#Intent;scheme=https;package=org.videolan.vlc;type=application/vnd.apple.mpegurl;end'));
const androidRaw=v.launchUrl(raw,'android');assert.ok(androidRaw.startsWith('intent://tv.example:8787/ts/'));assert.ok(androidRaw.endsWith('#Intent;scheme=https;package=org.videolan.vlc;type=video/mp2t;end'));
for(const os of ['windows','macos','linux']){const link=v.launchUrl(scoped,os);assert.match(link,/^taohub-vlc:\/\/open\/[A-Za-z0-9_-]+$/);assert.equal(Buffer.from(link.split('/').at(-1),'base64url').toString(),scoped);const rawLink=v.launchUrl(scopedRaw,os);assert.equal(Buffer.from(rawLink.split('/').at(-1),'base64url').toString(),scopedRaw);}
assert.equal(v.launchUrl(url,'windows','cvlc'),'cvlc://'+url);assert.equal(v.launchUrl(raw,'windows','cvlc'),'cvlc://'+raw);assert.equal(v.launchUrl(url,'macos','cvlc'),'cvlc://'+url.slice(8));assert.throws(()=>v.launchUrl(url.replace('https:','http:'),'macos','cvlc'));assert.equal(v.launchUrl(url,'ios','cvlc'),v.launchUrl(url,'ios'));
assert.equal(v.playlist(url),'#EXTM3U\n#EXTINF:-1,TaoHub\n'+url+'\n');assert.equal(v.playlist(raw),'#EXTM3U\n#EXTINF:-1,TaoHub\n'+raw+'\n');assert.throws(()=>v.playlist('file:///etc/passwd'));
// Verify Settings mode toggle, early raw stream readiness, and fallback when raw_url is omitted.
{
 const fs=require('node:fs'),vm=require('node:vm'),store=new Map();
 const makeEl=(tag)=>({tagName:tag,children:[],attrs:{},className:'',textContent:'',value:'',hidden:false,disabled:false,style:{},listeners:{},append(...nodes){this.children.push(...nodes);},after(){},before(){},setAttribute(k,val){this.attrs[k]=String(val);},removeAttribute(k){delete this.attrs[k];},addEventListener(n,fn){this.listeners[n]=fn;},showModal(){this.open=true;},close(){this.open=false;},remove(){},focus(){},select(){}});
 const stop=makeEl('button'),modeSelect=makeEl('select');
 const scope={URL,Blob,btoa,localStorage:{getItem:k=>store.get(k)??null,setItem:(k,val)=>store.set(k,val)},location:{href:base+'/'},navigator:{userAgent:'Linux x86_64'},document:{createElement:makeEl,createTextNode:text=>({textContent:text}),body:{append(){}}}};
 scope.globalThis=scope;
 vm.runInNewContext(fs.readFileSync(require.resolve('../web/vlc.js'),'utf8'),scope);
 let lastHandoff=null;
 const ui=scope.TaoVLC.mount({before:stop,modeSelect,onHandoff:info=>lastHandoff=info,onResume:()=>{}});
 assert.equal(ui.mode(),'ts');assert.equal(modeSelect.value,'ts');
 ui.setStream({external:{raw_url:'/ts/'+id+'/'+token+'/stream.ts'}},{early:true});
 assert.equal(ui.button.disabled,false,'default ts mode enables Open in VLC immediately for live/recording');
 assert.equal(ui.handoffUrl(),raw);assert.equal(lastHandoff.raw,true);
 modeSelect.value='hls';modeSelect.listeners.change();
 assert.equal(ui.mode(),'hls');assert.equal(store.get('taohub-vlc-stream-mode'),'hls');
 assert.equal(ui.button.disabled,true,'hls mode waits until HLS is ready');
 ui.setStream({external:{url:'/hls/'+id+'/'+token+'/master.m3u8'}});
 assert.equal(ui.button.disabled,false);
 assert.equal(ui.handoffUrl(),url,'restricted accounts fall back cleanly to HLS');assert.equal(lastHandoff.raw,false);
 modeSelect.value='ts';modeSelect.listeners.change();
 assert.equal(ui.mode(),'ts');assert.equal(store.get('taohub-vlc-stream-mode'),'ts');
 ui.setStream({external:{raw_url:'/ts/'+id+'/'+token+'/stream.ts',url:'/hls/'+id+'/'+token+'/master.m3u8'}});
 assert.equal(ui.handoffUrl(),raw);
}
console.log('VLC platform links / scoped bearer validation / playlist: passed');
// Execute the real application handoff and queued-error handlers, not copies.
(async()=>{
 const fs=require('node:fs'),vm=require('node:vm');const src=fs.readFileSync(require.resolve('../web/app.js'),'utf8');
 let rejected,stops=0,failures=0;const dom=new Map(),pending=new Promise((_,reject)=>rejected=reject);
 const context={session:'active-session',selected:{recording:{}},externalPlayback:false,recordingPaused:false,recordingPosition:0,recordingTime:()=>42,generation:7,heartbeat:1,watchdog:2,startupTimer:3,captionPlayer:{stop:()=>stops++},hls:{destroy:()=>{}},reconnectRecovery:{stop:()=>{},interrupt:()=>{throw Error('Unexpected reconnect');}},clearInterval:()=>{},clearTimeout:()=>{},taoText:x=>x,message:()=>{},fail:()=>failures++,video:{play:()=>pending,pause:()=>{},removeAttribute:()=>{},load:()=>{}},$:(id)=>{if(!dom.has(id))dom.set(id,{hidden:false});return dom.get(id);}};
 vm.createContext(context);
 vm.runInContext(src.slice(src.indexOf('function handoffToExternal('),src.indexOf('async function release()')),context);
 vm.runInContext(src.slice(src.indexOf('function playbackInterrupted('),src.indexOf('async function fail(')),context);
 vm.runInContext(src.slice(src.indexOf('function requestPlay('),src.indexOf('async function play(')),context);
 context.requestPlay(7);context.handoffToExternal();rejected(new Error('AbortError'));await new Promise(resolve=>setImmediate(resolve));
 assert.equal(context.session,'active-session');assert.equal(context.externalPlayback,true);assert.equal(context.recordingPaused,true);assert.equal(context.recordingPosition,42);assert.equal(stops,1);assert.equal(failures,0);assert.equal(context.heartbeat,null);assert.equal(context.watchdog,null);assert.equal(context.$('#play-ready').hidden,true);
 context.playbackInterrupted(new Error('late HLS error'),7);assert.equal(failures,0);
 console.log('Real app external handoff / recording pause / queued media errors: passed');
})().catch(e=>{console.error(e);process.exitCode=1;});
