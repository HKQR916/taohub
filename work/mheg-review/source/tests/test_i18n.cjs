'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
const web=path.join(__dirname,'../web');
function context(lang='en',account=false,preference='default',forced='default',device='default'){
 const document={documentElement:{lang,dataset:{languageAccount:account?'1':'0',languagePreference:preference,languageForced:forced}},addEventListener(){},querySelectorAll(){return [];}};
 const scope={window:{},document,localStorage:{getItem:()=>device},location:{pathname:'/'},console};
 vm.createContext(scope);vm.runInContext(fs.readFileSync(path.join(web,'locales.js'),'utf8'),scope);vm.runInContext(fs.readFileSync(path.join(web,'i18n.js'),'utf8'),scope);return scope;
}
let c=context();assert.equal(c.window.TaoI18n.language,'en');assert.equal(c.window.TaoI18n.t('Live channels'),'Live channels');
c=context('en',false,'default','default','zh-Hant');assert.equal(c.window.TaoI18n.t('Live channels'),'直播頻道');
c=context('en',false,'default','default','ja');assert.equal(c.window.TaoI18n.t('Live channels'),'ライブチャンネル');
c=context('ja',true,'ja','default','zh-Hant');assert.equal(c.window.TaoI18n.language,'ja');
c=context('en',true,'default','default','ja');assert.equal(c.window.TaoI18n.language,'en');
c=context('en',false,'default','ja','zh-Hant');assert.equal(c.window.TaoI18n.language,'ja');
const i=c.window.TaoI18n;
assert.equal(i.resolve({all_users:'default',global_default:'zh-Hant'},'ja'),'ja');
assert.equal(i.resolve({all_users:'default',global_default:'zh-Hant'},'default'),'zh-Hant');
assert.equal(i.resolve({all_users:'ja',global_default:'en'},'zh-Hant'),'ja');
assert.equal(i.resolve({all_users:'<script>',global_default:'bad'},'bad'),'en');
const original='NHK ニュース · Home';assert.equal(i.t(original),original);
assert.equal(context().window.TaoI18n.t('Thou art the Light of the World'),'Thou art the Light of the World');
assert.equal(context('en',false,'default','default','zh-Hant').window.TaoI18n.t('Thou art the Light of the World'),'爾乃世之光');
assert.equal(i.t('Thou art the Light of the World'),'汝は世の光なり');
assert.equal(i.t('Now running under a blue cheongsam'),'Now running under a blue cheongsam');
assert.equal(i.t('CPU'), 'CPU');
// Translate marked application UI only. No full-document text walking or innerHTML.
const title={dataset:{i18n:'Live channels'},textContent:'Live channels'},programme={textContent:'Home'},field={dataset:{i18nPlaceholder:'Username'},setAttribute(k,v){this[k]=v;}};
i.apply({querySelectorAll(s){return s==='[data-i18n]'?[title]:s==='[data-i18n-placeholder]'?[field]:[];}});
assert.equal(title.textContent,'ライブチャンネル');assert.equal(field.placeholder,'ユーザー名');assert.equal(programme.textContent,'Home');
for(const [key,value] of Object.entries(c.window.TaoMessages))for(const language of ['zh-Hant','ja'])assert.ok(typeof value[language]==='string'&&value[language].length,key+' '+language);
const s=fs.readFileSync(path.join(web,'sw.js'),'utf8');assert.ok(s.includes("'/i18n.js'"));assert.ok(s.includes("'/locales.js'"));
console.log('Language defaults, forced policy, account/device precedence, marked UI and broadcaster content checks passed.');
(async()=>{
 const elements={};let ready,focus,release=0,reloads=0,submitted=null;
 const select={value:'default',disabled:false,addEventListener(name,fn){this.change=fn;}};
 const ids=['language-enforced','language-dialog','open-interface-language','language-message','language-policy-fields','language-global','language-new','language-all','close-language','language-form','save-language-policy'];
 for(const id of ids)elements[id]={value:'',textContent:'',disabled:false,hidden:false,showModal(){this.open=true;},close(){this.open=false;}};
 const document={documentElement:{lang:'en',dataset:{languageAccount:'1',languagePreference:'default',languageForced:'default'}},body:{classList:{contains:()=>false}},hidden:false,
  addEventListener(name,fn){ready=fn;},getElementById:id=>elements[id],querySelectorAll:s=>s==='[data-language-picker]'?[select]:[]};
 let state={revision:3,global_default:'en',new_user_default:'default',all_users:'default',preference:'default',effective:'en',account:true,can_edit:true};
 const scope={window:{HarbourAccess:{beforeInterfaceReload:async()=>{release++;}}},document,localStorage:{getItem:()=>null},location:{pathname:'/',reload(){reloads++;}},setInterval(){},addEventListener(name,fn){focus=fn;},console,
  fetch:async(url,options)=>{
   if(options.method==='POST'){
    const body=JSON.parse(options.body);submitted={url,body};
    if(url.endsWith('/policy')&&body.revision!==state.revision)return {ok:false,json:async()=>({error:'Language settings changed. Reopen this dialog and review your changes.'})};
    return {ok:true,json:async()=>state};
   }
   return {ok:true,json:async()=>({...state})};
  }};
 vm.createContext(scope);for(const file of ['locales.js','i18n.js'])vm.runInContext(fs.readFileSync(path.join(web,file),'utf8'),scope);
 await ready();await elements['open-interface-language'].onclick();
 state={...state,revision:4};await focus();
 await elements['language-form'].onsubmit({preventDefault(){}});
 assert.equal(submitted.body.revision,3,'background refresh must not replace the revision being edited');
 assert.equal(reloads,0,'a conflicting policy save must not reload');
 assert.ok(elements['language-message'].textContent.includes('Language settings changed'));
 select.value='ja';await select.change();
 assert.equal(submitted.url,'/api/interface-language');assert.deepEqual(JSON.parse(JSON.stringify(submitted.body)),{language:'ja'});
 assert.equal(release,1,'release the current playback before a language reload');assert.equal(reloads,1);
 state={...state,all_users:'zh-Hant'};await focus();
 assert.equal(select.value,'zh-Hant');assert.equal(select.disabled,true);assert.equal(release,2);assert.equal(reloads,2);
 console.log('Language editor revision conflicts, own-account save, forced selector and playback-release checks passed.');
})().catch(error=>{console.error(error);process.exitCode=1;});
