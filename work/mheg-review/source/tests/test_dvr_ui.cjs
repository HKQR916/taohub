'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
(async()=>{
 class Node{constructor(tag){this.tagName=tag.toUpperCase();this.children=[];this.type=tag==='input'?'text':'';this.value='';this.dataset={};this.checked=false;this.hidden=false;}append(...nodes){this.children.push(...nodes);}replaceChildren(...nodes){this.children=[...nodes];}after(node){document.body.append(node);}setAttribute(){}focus(){}addEventListener(name,fn){this[name+'Listener']=fn;}showModal(){this.open=true;}close(){this.open=false;this.closeListener?.();}click(){return this.onclick?.();}}
 const refresh=new Node('button'),document={body:new Node('body'),createElement:tag=>new Node(tag),getElementById(id){if(id==='recordings-refresh')return refresh;return find(this.body,n=>n.id===id);}};
 function find(node,predicate){if(predicate(node))return node;for(const n of node.children)if(n&&typeof n==='object'){const match=find(n,predicate);if(match)return match;}return null;}
 const channel={id:'a'.repeat(32),name:'<img onerror=evil>',number:81};let active='default',user={role:'admin',username:'fixture'},writes=[];
 const state={scope:'fixture-scope',profiles:[{uuid:'c'.repeat(32),name:'Profile'}],channels:[channel],all_channels:true,entry:[],autorec:[],timerec:[]};
 const window={TaoServers:{key:name=>name+':'+active}},context={window,document,console,Date,Set,Error,confirm:()=>true};vm.createContext(context);vm.runInContext(fs.readFileSync(require.resolve('../web/recordings.js'),'utf8'),context);
 const api=async(path,body)=>{if(body)writes.push(JSON.parse(JSON.stringify(body)));return body?{saved:true}:JSON.parse(JSON.stringify(state));};
 const dvr=window.TaoDvr;dvr.mount({api,identity:()=>user});assert.equal(document.getElementById('manage-recordings').hidden,false);
 await dvr.fromEpg(channel,{title:'News [HD] (1)',start:2000000000,stop:2000003600},true);
 assert.equal(document.getElementById('dvr-title').value,'^News \\[HD\\] \\(1\\)$');assert.equal(writes.length,0,'EPG Autorec opens an editor without creating a rule');
 document.getElementById('dvr-title').value='Custom.*';document.getElementById('dvr-name').value='Custom rule';
 let form=find(document.body,n=>n.tagName==='FORM');await form.onsubmit({preventDefault(){}});assert.equal(writes[0].kind,'autorec');assert.equal(writes[0].settings.title,'Custom.*');assert.equal(writes[0].settings.config_name,'c'.repeat(32));assert.equal(writes[0].settings.start,-1);assert.equal(writes[0].settings.record,15);assert.equal(writes[0].scope,'fixture-scope');
 await dvr.fromEpg(channel,{title:'Single',start:2000000000,stop:2000003600},false);form=find(document.body,n=>n.tagName==='FORM');await form.onsubmit({preventDefault(){}});assert.equal(writes[1].kind,'entry');assert.deepEqual(writes[1].settings.title,{eng:'Single'});assert.equal(writes[1].settings.start,2000000000);
 await dvr.fromEpg(channel,{title:'Blocked',start:2000000000,stop:2000003600},true);active='other';form=find(document.body,n=>n.tagName==='FORM');await form.onsubmit({preventDefault(){}});assert.equal(writes.length,2,'Source switches must not write');
 user={role:'viewer',username:'fixture'};dvr.access();assert.equal(document.getElementById('manage-recordings').hidden,true);assert.equal(document.getElementById('dvr-manager').open,false);
 console.log('DVR UI: editable EPG seed, regex escaping, profile/time payload, no pre-save write, source switch and viewer isolation passed');
})().catch(e=>{console.error(e);process.exitCode=1;});
