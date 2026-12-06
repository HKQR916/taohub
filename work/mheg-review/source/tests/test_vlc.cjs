'use strict';
const assert=require('node:assert/strict'),v=require('../web/vlc.js');
const token='a'.repeat(48),id='b'.repeat(32),base='https://tv.example:8787',url=base+'/hls/'+id+'/'+token+'/master.m3u8';
assert.equal(v.streamUrl(url,base),url);
const scoped=base+'/tvh/'+'c'.repeat(32)+'/hls/'+id+'/'+token+'/index.m3u8';assert.equal(v.streamUrl(scoped,base),scoped);
for(const bad of ['https://other.example'+new URL(url).pathname,'file:///etc/passwd',url+'?option=bad',url+'#bad',url.replace(token+'/',''),'https://u:p@tv.example:8787'+new URL(url).pathname])assert.throws(()=>v.streamUrl(bad,base));
for(const [nav,want] of [[{userAgent:'iPhone'},'ios'],[{platform:'MacIntel',maxTouchPoints:5},'ios'],[{userAgent:'Android TV'},'android'],[{userAgent:'Windows NT'},'windows'],[{userAgent:'Macintosh'},'macos'],[{userAgent:'Linux x86_64'},'linux']])assert.equal(v.platform(nav),want);
const ios=new URL(v.launchUrl(url,'ios'));assert.equal(ios.protocol,'vlc-x-callback:');assert.equal(ios.searchParams.get('url'),url);
const android=v.launchUrl(url,'android');assert.ok(android.startsWith('intent://tv.example:8787/hls/'));assert.ok(android.endsWith('#Intent;scheme=https;package=org.videolan.vlc;type=application/vnd.apple.mpegurl;end'));
for(const os of ['windows','macos','linux']){const link=v.launchUrl(scoped,os);assert.match(link,/^taohub-vlc:\/\/open\/[A-Za-z0-9_-]+$/);assert.equal(Buffer.from(link.split('/').at(-1),'base64url').toString(),scoped);}
assert.equal(v.launchUrl(url,'windows','cvlc'),'cvlc://'+url);assert.equal(v.launchUrl(url,'macos','cvlc'),'cvlc://'+url.slice(8));assert.throws(()=>v.launchUrl(url.replace('https:','http:'),'macos','cvlc'));assert.equal(v.launchUrl(url,'ios','cvlc'),v.launchUrl(url,'ios'));
assert.equal(v.playlist(url),'#EXTM3U\n#EXTINF:-1,TaoHub\n'+url+'\n');assert.throws(()=>v.playlist('file:///etc/passwd'));
console.log('VLC platform links / scoped bearer validation / playlist: passed');
// Execute the real application handoff and queued-error handlers, not copies.
(async()=>{
 const fs=require('node:fs'),vm=require('node:vm');const src=fs.readFileSync(require.resolve('../web/app.js'),'utf8');
 let rejected,stops=0,failures=0;const dom=new Map(),pending=new Promise((_,reject)=>rejected=reject);
 const context={session:'active-session',selected:{recording:{}},externalPlayback:false,recordingPaused:false,recordingPosition:0,recordingTime:()=>42,generation:7,heartbeat:1,watchdog:2,startupTimer:3,captionPlayer:{stop:()=>stops++},hls:{destroy:()=>{}},reconnectRecovery:{stop:()=>{},interrupt:()=>{throw Error('Unexpected reconnect');}},clearInterval:()=>{},clearTimeout:()=>{},taoText:x=>x,message:()=>{},fail:()=>failures++,video:{play:()=>pending,pause:()=>{},removeAttribute:()=>{},load:()=>{}},$:(id)=>{if(!dom.has(id))dom.set(id,{hidden:false});return dom.get(id);}};
 vm.createContext(context);
 vm.runInContext(src.slice(src.indexOf('function handoffToExternal()'),src.indexOf('async function release()')),context);
 vm.runInContext(src.slice(src.indexOf('function playbackInterrupted('),src.indexOf('async function fail(')),context);
 vm.runInContext(src.slice(src.indexOf('function requestPlay('),src.indexOf('async function play(')),context);
 context.requestPlay(7);context.handoffToExternal();rejected(new Error('AbortError'));await new Promise(resolve=>setImmediate(resolve));
 assert.equal(context.session,'active-session');assert.equal(context.externalPlayback,true);assert.equal(context.recordingPaused,true);assert.equal(context.recordingPosition,42);assert.equal(stops,1);assert.equal(failures,0);assert.equal(context.heartbeat,null);assert.equal(context.watchdog,null);assert.equal(context.$('#play-ready').hidden,true);
 context.playbackInterrupted(new Error('late HLS error'),7);assert.equal(failures,0);
 console.log('Real app external handoff / recording pause / queued media errors: passed');
})().catch(e=>{console.error(e);process.exitCode=1;});
