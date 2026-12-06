/* Test-only harness using the real web index/scripts; no TVH or media requests. */
setTimeout(async()=>{
 let checks=0,errors=[];const ok=(v,m)=>{checks++;if(!v)errors.push(m);};
 const finish=()=>{const e=document.createElement('pre');e.id='result';e.textContent=JSON.stringify({checks,errors});document.body.append(e);};
 try{
  ok(typeof visibleChannels==='function'&&typeof play==='function','real application booted');
  const originalShell=document.querySelector('.player-shell'),originalVideo=document.getElementById('video');
  allChannels=[{id:'a'.repeat(32),name:'Fixture News',number:1,tags:[]},{id:'b'.repeat(32),name:'Fixture News',number:2,tags:[]},{id:'c'.repeat(32),name:'Hidden fixture',number:3,tags:[]}];
  allTags=[{id:'jp',name:'日本'},{id:'unused',name:'Unused tag'}];allChannels[0].tags=['jp'];hiddenChannels=new Set(['c'.repeat(32)]);favourites=new Set(['b'.repeat(32)]);nowEvents={};renderTags();renderChannels();
  const script=document.createElement('script');script.src='/tv-adapter.js';await new Promise((resolve,reject)=>{script.onload=resolve;script.onerror=reject;document.head.append(script);});
  let s=TaoTV.snapshot();ok(s.tags.length===1&&s.tags[0].name==='日本','only visible catalogue tag names exported');ok(s.channels[0].tags[0]==='jp'&&s.channels[1].tags.length===0,'channel memberships and untagged exported');ok(s.channels.length===2,'shared hidden-channel boundary');ok(s.channels[0].key==='a'.repeat(32)&&s.channels[1].key==='b'.repeat(32),'stable upstream IDs with duplicate names');ok(s.channels[1].favourite,'shared favourite');
  ok(originalShell===document.querySelector('#tao-tv-surface .player-shell'),'existing shell retained');ok(originalVideo===document.getElementById('video'),'existing video retained');
  const fit=()=>{const r=originalShell.getBoundingClientRect();return Math.abs(r.width-innerWidth)<2&&Math.abs(r.height-innerHeight)<2;};
  ok(fit(),'full viewport before watch');TaoTV.command('layout',{left:.5});ok(Math.abs(originalShell.getBoundingClientRect().width-innerWidth/2)<2,'browse player is an intact right-side preview');TaoTV.command('layout',{left:0});ok(fit(),'watch expands preview to full screen');showWatch(allChannels[0]);await new Promise(r=>setTimeout(r,30));ok(fit(),'source showWatch does not hide TV player');
  applyInterfaceTheme('hello');ok(fit(),'Hello theme does not shrink TV player');applyInterfaceTheme('classic');ok(fit(),'Classic theme does not shrink TV player');
  ok(getComputedStyle(document.querySelector('.topbar')).display==='none','ordinary navigation hidden');
  const originalPlay=play;let tuned=null;play=c=>{tuned=c.id;};ok(TaoTV.command('tune',{key:'b'.repeat(32)})&&tuned==='b'.repeat(32),'common play function receives exact ID');play=originalPlay;
  renderChannels();ok(TaoTV.snapshot().channels[1].key==='b'.repeat(32),'EPG render preserves native row key');
  hiddenChannels.add('b'.repeat(32));renderChannels();ok(!TaoTV.command('tune',{key:'b'.repeat(32)}),'newly hidden channel rejected');
  ok(!TaoTV.command('setting',{id:'server-password',value:'bad'}),'no private connection writes');
  ok(document.getElementById('sleep-minutes')&&TaoTV.snapshot().sleep,'existing sleep timer available');
  const attrs=()=>document.querySelector('iframe')?.getAttribute('sandbox');const before=attrs();TaoTV.snapshot();ok(attrs()===before,'adapter does not change iframe sandbox');
  ok(TaoTV.command('release'),'existing session cleanup accepted');await new Promise(r=>setTimeout(r,30));ok(TaoTV.snapshot().released,'cleanup completion observed');
 const sourceApi=window.TaoServers;window.TaoServers={url:path=>'/tvh/'+('f'.repeat(32))+path};
 const recorded={id:'d'.repeat(32),name:'Synthetic recording',recording:{id:'d'.repeat(32),title:'Synthetic recording',description:'Fixture'}};showWatch(recorded);ok(document.getElementById('recording-download').getAttribute('href')==='/tvh/'+('f'.repeat(32))+'/api/recordings/download?recording='+recorded.id,'Watch-page recording download stays on selected source');window.TaoServers=sourceApi;
 }catch(e){errors.push(String(e));}finish();
},200);
