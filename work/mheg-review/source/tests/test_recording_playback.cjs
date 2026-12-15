'use strict';
const assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs');
(async()=>{
 const source=fs.readFileSync(require.resolve('../web/app.js'),'utf8'),nodes=new Map(),requests=[],engines=[];
 const $=key=>{if(!nodes.has(key))nodes.set(key,{hidden:false,value:'default',disabled:false,replaceChildren(){}});return nodes.get(key);};
 class Hls{static isSupported(){return true;}static Events={ERROR:'error'};constructor(options){engines.push(options);}loadSource(){}attachMedia(){}on(){}}
 const no=()=>{},ghost={setState:no},gags={say:no,sayText:no,radio:no},row={id:'b'.repeat(32),title:'Fixture recording',duration:60};
 const context={$,Option:class{constructor(text,value){Object.assign(this,{text,value});}},console,selected:null,session:null,generation:0,recordingOffset:0,recordingPosition:0,recordingPreparing:false,recordingPaused:false,recordingEditing:false,sleepTimer:{check:()=>false,sync:async()=>{}},showWatch:no,watchHeading:no,renderChannels:no,loadEpg:no,sourceInfo:null,text:(node,value)=>node.textContent=value,taoText:x=>x,ghost,gags,release:async()=>{},recovery:{start:no},restorePreferences:async()=>{},subtitleRequest:()=>({}),isIOS:false,video:{currentTime:0,canPlayType:()=>''},window:{Hls},Hls,navigator:{userAgent:'Windows Chrome',vendor:'Google Inc.'},TaoPlayerLayout:{hlsEngine:()=> 'hlsjs'},message:no,requestPlay:no,fail:e=>{throw e;},recordingUI:{clock:x=>String(x)},vlcUI:{setStream:no},fpsLabel:String,deinterlacerNames:{bwdif:'BWDIF'},reconnectSettings:{enabled:true},reconnectRecovery:{sample:no},performance:{now:()=>0},clearTimeout:no,setTimeout:()=>1,setInterval:()=>1,api:async(path,body)=>{if(path==='/api/recordings/play'){requests.push(body);return {id:'session',recording:{...row,duration:120,reported_duration:60}};}return {ready:true,url:'/hls/fixture/master.m3u8',output:{codec:'h264',frame_rate:'50',bitrate_kbps:4000,mode:'cpu',deinterlacer:'bwdif',subtitle:null}};}};
 vm.createContext(context);
 vm.runInContext(source.slice(source.indexOf('function updateRecording('),source.indexOf('function playRecording(')),context);
 vm.runInContext(source.slice(source.indexOf('async function play('),source.indexOf("video.addEventListener('playing'")),context);
 await context.play({id:row.id,name:row.title,recording:row},'watch',10);
 assert.equal(context.selected.recording.duration,120);assert.equal(context.selected.recording.reported_duration,60);assert.equal($('#recording-position').max,'119');assert.equal(requests[0].offset,10);
 assert.equal(engines[0].startPosition,0);assert.equal(engines[0].maxLiveSyncPlaybackRate,1);
 await context.play(context.selected,'seek',90);assert.equal(requests[1].offset,90);assert.equal(context.recordingOffset,90);
 context.updateRecording({...row,id:'c'.repeat(32),duration:900});assert.equal(context.selected.recording.duration,120);
 console.log('Real recording player: file duration, late seek, stale response isolation and start-at-zero HLS passed');
})().catch(e=>{console.error(e);process.exitCode=1;});
