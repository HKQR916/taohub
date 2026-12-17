'use strict';
var taoText = value => globalThis.TaoI18n?.t(value) ?? value;
window.TaoRecordings={create({api,watch,selected}){
 const $=id=>document.getElementById(id);let rows=[],epoch=0;
 const clock=s=>{s=Math.max(0,Math.floor(s||0));return (s>=3600?Math.floor(s/3600)+':':'')+String(Math.floor(s/60)%60).padStart(2,'0')+':'+String(s%60).padStart(2,'0');};
 function list(target,query,compact=false){
  const filtered=rows.filter(r=>(r.title+' '+r.channel_name+' '+r.description).toLocaleLowerCase().includes(query.trim().toLocaleLowerCase()));
  const host=$(target);host.replaceChildren();
  for(const row of filtered){
   const item=document.createElement('button');item.type='button';item.className='recording-row'+(selected()?.recording?.id===row.id?' selected':'');item.setAttribute('aria-label',taoText('Watch recording ')+row.title);item.setAttribute('aria-pressed',String(selected()?.recording?.id===row.id));
   const badge=document.createElement('span');badge.className='recording-badge';badge.textContent='▶';
   const copy=document.createElement('span');copy.className='recording-row-copy';
   const title=document.createElement('strong');title.textContent=row.title;
   const meta=document.createElement('span');meta.className='muted';meta.textContent=row.channel_name+' · '+new Date(row.start*1000).toLocaleString(globalThis.TaoI18n?.language||'en-GB',{timeZone:'Asia/Hong_Kong'})+' · '+clock(row.duration);
   copy.append(title,meta);
   if(!compact){const description=document.createElement('span');description.className='recording-description';description.textContent=row.description;copy.append(description);}
   item.append(badge,copy);item.onclick=()=>watch(row);
   const entry=document.createElement('div');entry.className='recording-entry';const download=document.createElement('a');download.className='recording-download';download.href=window.TaoServers?.url('/api/recordings/download?recording='+row.id)||'/api/recordings/download?recording='+row.id;download.download='';download.textContent=compact?'↓':taoText('↓ Download');download.setAttribute('aria-label',taoText('Download original recording ')+row.title);download.title=taoText('Download original recording');entry.append(item,download);host.append(entry);
  }
  if(!filtered.length){const p=document.createElement('p');p.className='empty-state';p.textContent=rows.length?taoText('No matching recordings.'):taoText('No completed recordings are available for your account.');host.append(p);}
  return filtered.length;
 }
 function render(){
  const n=list('recordings-list',$('recordings-search').value);$('recordings-count').textContent=n+(n===1?taoText(' recording'):taoText(' recordings'));
  $('watch-recording-count').textContent=String(list('watch-recordings-list',$('watch-recordings-search').value,true));
 }
 async function open(){const token=++epoch;$('recordings-status').textContent=taoText('Loading recordings from Tvheadend…');try{const data=await api('/api/recordings',undefined,30000);if(token!==epoch)return;rows=data.recordings;render();$('recordings-status').textContent=taoText(window.TaoDvr?.canManage()?'Completed recordings · Manage schedules and rules':'Completed recordings · Read-only');}catch(error){if(token===epoch)$('recordings-status').textContent=error.message;}}
 async function find(id){await open();return rows.find(r=>r.id===id);}
 function sidebar(){render();if(!rows.length)open();}
 $('recordings-search').oninput=$('watch-recordings-search').oninput=render;$('recordings-refresh').onclick=open;
 return {open,close(){++epoch;},sidebar,render,find,clock};
}};

/* Administration stays bound to the selected source and signed-in account. */
window.TaoDvr=(()=>{
 const t=value=>window.TaoI18n?.t(value)??value;
 const kinds={entry:'Recordings',autorec:'Autorec',timerec:'Time Record'};
 const fields={enabled:'Enabled',title:'Title',channel:'Channel',config_name:'Recording Profile',comment:'Comment',name:'Rule name',start:'Start time',stop:'End time',start_window:'Latest start time',start_extra:'Start padding (minutes)',stop_extra:'End padding (minutes)',minduration:'Minimum duration (seconds)',maxduration:'Maximum duration (seconds)',fulltext:'Search title and description',pri:'Priority',record:'Duplicate handling',maxcount:'Maximum recordings to keep',maxsched:'Maximum scheduled recordings'};
 let api,getIdentity,button,dialog,status,state,kind='entry',source,serial=0;
 const active=()=>window.TaoServers?.key('dvr-management')||'default';
 const canManage=()=>{const user=getIdentity?.();return user?.role==='admin'&&!!user.username;};
 function el(tag,text,cls,raw=false){const n=document.createElement(tag);if(text!==undefined)n.textContent=raw?text:t(text);if(cls)n.className=cls;return n;}
 function notice(error){status.textContent=error.message||String(error);status.focus();}
 function control(text,fn,cls='subtle'){const b=el('button',text,cls);b.type='button';b.onclick=async()=>{b.disabled=true;try{await fn();}catch(e){notice(e);}finally{b.disabled=false;}};return b;}
 function assertSource(){if(!canManage()||active()!==source)throw Error(t('Account or TVH changed. Close and reopen recording management.'));}
 async function request(body){assertSource();const result=await api('/api/recordings/manage',body,30000);assertSource();return result;}
 function header(title){dialog.replaceChildren();const h=el('div',undefined,'section-heading');h.append(el('h2',title),control('Close',()=>dialog.close()));status=el('p','','form-message');status.setAttribute('role','status');status.tabIndex=-1;dialog.append(h,status);}
 async function reload(){const data=await request();state=data;return data;}
 async function open(){source=active();const token=++serial;header('Recording management');if(!dialog.open)dialog.showModal();status.textContent=t('Loading…');try{await reload();if(token===serial)list();}catch(e){if(token===serial)notice(e);}}
 function timeLabel(row){if(kind!=='entry')return '';return new Date(row.start*1000).toLocaleString()+' – '+new Date(row.stop*1000).toLocaleString();}
 function list(){assertSource();header('Recording management');const tabs=el('div',undefined,'dvr-tabs');
  for(const [key,label]of Object.entries(kinds)){const b=control(label,()=>{kind=key;list();});b.setAttribute('aria-pressed',String(kind===key));tabs.append(b);}
  tabs.append(control('Refresh',async()=>{await reload();list();}),control('Add',()=>edit(null), 'primary'));dialog.append(tabs);
  const filters=el('div',undefined,'dvr-filters'),search=el('input'),filter=el('select');search.type='search';search.placeholder=t('Search recordings or rules');search.setAttribute('aria-label',t('Search recordings or rules'));
  for(const [value,label]of [['all','All'],['scheduled','Scheduled'],['recording','Recording'],['completed','Completed'],['failed','Failed'],['enabled','Enabled'],['disabled','Disabled']]){const o=el('option',label);o.value=value;filter.append(o);}filter.setAttribute('aria-label',t('Status'));filters.append(search,filter);dialog.append(filters);
  const host=el('div',undefined,'dvr-list'),footer=el('div',undefined,'dvr-tabs');dialog.append(host,footer);let page=0;
  function draw(){host.replaceChildren();footer.replaceChildren();const query=search.value.toLocaleLowerCase();const rows=state[kind].filter(row=>[row.disp_title,row.name,typeof row.title==='string'?row.title:Object.values(row.title||{}).join(' '),row.channelname].join(' ').toLocaleLowerCase().includes(query)).filter(row=>filter.value==='all'||(filter.value==='failed'?row.failed:filter.value==='completed'?row.sched_status==='completed'&&!row.failed:filter.value===row.sched_status||filter.value===(row.enabled?'enabled':'disabled')));const pages=Math.max(1,Math.ceil(rows.length/30));page=Math.min(page,pages-1);
   for(const row of rows.slice(page*30,(page+1)*30)){const card=el('article',undefined,'dvr-row'),copy=el('div');copy.append(el('strong',row.disp_title||row.name||(typeof row.title==='string'?row.title:Object.values(row.title||{})[0])||'Untitled',undefined,true),el('p',[row.channelname||state.channels.find(c=>c.id===row.channel)?.name||t('All channels'),row.status||t(row.enabled?'Enabled':'Disabled'),timeLabel(row)].filter(Boolean).join(' · '),'muted',true));const actions=el('div',undefined,'dvr-actions');
    if(kind!=='entry'||['scheduled','nostate'].includes(row.sched_status))actions.append(control('Edit',()=>edit(row)),control(row.enabled?'Disable':'Enable',async()=>{await request({scope:state.scope,kind,action:'save',uuid:row.uuid,revision:row.revision,settings:{enabled:!row.enabled}});await reload();list();}));
    if(kind==='entry'&&row.sched_status==='recording')actions.append(control('Stop recording',()=>confirmAction(row,'stop','Stop this recording now?')));
    if(kind!=='entry'||row.sched_status!=='recording')actions.append(control(kind==='entry'?(['scheduled','nostate'].includes(row.sched_status)?'Cancel recording':'Delete entry and file'):'Delete rule',()=>confirmAction(row,'delete',kind==='entry'?(['scheduled','nostate'].includes(row.sched_status)?'Cancel this scheduled recording?':'Delete this recording entry and its file permanently? This cannot be undone.'):'Delete this rule and cancel its pending recordings? Existing recorded files will be kept.')));
    if(kind==='entry'&&!['scheduled','recording'].includes(row.sched_status))actions.append(control('Delete recorded file',()=>confirmAction(row,'remove','Permanently delete this recorded file? This cannot be undone.')));
    card.append(copy,actions);host.append(card);
   }
   if(!rows.length)host.append(el('p','No matching recordings or rules.','muted'));
   footer.append(control('Previous',()=>{page=Math.max(0,page-1);draw();}),el('span',(page+1)+' / '+pages+' · '+rows.length),control('Next',()=>{page=Math.min(pages-1,page+1);draw();}));
  }
  async function confirmAction(row,action,message){if(!confirm(t(message)))return;await request({scope:state.scope,kind,action,uuid:row.uuid,revision:row.revision});await reload();list();}
  search.oninput=filter.onchange=()=>{page=0;draw();};draw();
 }
 function localDate(epoch){const d=new Date(epoch*1000);return new Date(d-d.getTimezoneOffset()*60000).toISOString().slice(0,19);}
 function clock(minutes){return minutes<0?'':String(Math.floor(minutes/60)).padStart(2,'0')+':'+String(minutes%60).padStart(2,'0');}
 function edit(row,seed={}){assertSource();const now=Math.floor(Date.now()/1000);const values={enabled:true,title:kind==='entry'?{eng:''}:'',channel:state.channels[0]?.id||'',config_name:state.profiles[0]?.uuid||'',name:'',comment:'',start:kind==='entry'?now+300:kind==='autorec'?-1:1200,stop:kind==='entry'?now+3900:1260,start_window:-1,weekdays:[1,2,3,4,5,6,7],minduration:0,maxduration:0,fulltext:false,record:15,start_extra:-1,stop_extra:-1,pri:6,maxcount:0,maxsched:0,...row,...seed};
  header(kind==='autorec'?'Autorec settings':kind==='timerec'?'Time Record settings':'Recording settings');const form=el('form',undefined,'dvr-form');form.append(el('p',kind==='entry'?'Start and end use your device’s local time.':'Rule times use the Tvheadend server’s timezone. An end time earlier than the start runs overnight.','field-hint'));
  if(kind==='autorec')form.append(el('p','The title is a regular expression. EPG titles start as an exact match; you can edit the rule before saving. Leave time limits empty for any time.','field-hint'));
  const inputs={},keys=['enabled',...(kind!=='entry'?['name']:[]),'title','channel','config_name','start',...(kind==='autorec'?['start_window','minduration','maxduration','fulltext','record','maxcount','maxsched']:['stop']),...(kind==='timerec'?[]:['start_extra','stop_extra']),'pri','comment'];
  for(const key of keys){const label=el('label',fields[key]),input=['channel','config_name','pri','record'].includes(key)?el('select'):el('input');input.id='dvr-'+key;
   if(input.tagName==='SELECT'){let options=key==='channel'?state.channels.map(c=>[c.id,String(c.number||'')+' · '+c.name]):key==='config_name'?state.profiles.map(p=>[p.uuid,p.name]):key==='record'?[[15,'Use profile default'],[0,'Record all'],[1,'Different episode number'],[2,'Different subtitle'],[3,'Different description'],[12,'Once per month'],[4,'Once per week'],[5,'Once per day']]:[[6,'Use profile default'],[0,'Important'],[1,'High'],[2,'Normal'],[3,'Low'],[4,'Unimportant']];if(key==='channel'&&kind==='autorec'&&state.all_channels)options=[['','All channels'],...options];for(const [value,text]of options){const o=el('option',text,undefined,key!=='pri'&&key!=='record'&&value!=='');o.value=value;input.append(o);}if(!options.some(([value])=>String(value)===String(values[key]))){const o=el('option','Current setting');o.value=values[key];input.append(o);}input.value=String(values[key]);}
   else if(['enabled','fulltext'].includes(key)){input.type='checkbox';input.checked=!!values[key];}
   else if(['start','stop','start_window'].includes(key)){input.type=kind==='entry'?'datetime-local':'time';input.value=kind==='entry'?localDate(values[key]):clock(values[key]);input.required=kind!=='autorec';if(kind==='entry')input.step=1;}
   else{input.type=['minduration','maxduration','maxcount','maxsched','start_extra','stop_extra'].includes(key)?'number':'text';input.value=key==='title'&&kind==='entry'?(values.disp_title||Object.values(values.title||{})[0]||''):values[key];if(input.type==='number'){input.min=['start_extra','stop_extra'].includes(key)?-1:0;input.max=['start_extra','stop_extra'].includes(key)?1440:604800;}else input.maxLength=key==='title'?512:1024;}
   if(key==='title')input.required=!row;input.name=key;label.htmlFor=input.id;label.append(input);inputs[key]=input;form.append(label);
  }
  const days=[];if(kind!=='entry'){const group=el('fieldset',undefined,'dvr-weekdays');group.append(el('legend','Days of the week'));for(const [i,name]of ['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday'].entries()){const label=el('label',name),input=el('input');input.type='checkbox';input.value=i+1;input.checked=values.weekdays.includes(i+1);label.append(input);group.append(label);days.push(input);}form.append(group);}
  if(kind!=='timerec')form.append(el('p','Padding -1 uses the profile default. Zero duration/count limits use Tvheadend defaults.','field-hint'));
  const save=el('button','Save','primary');save.type='submit';const actions=el('div',undefined,'form-actions');actions.append(control('Cancel',list),save);form.append(actions);
  form.onsubmit=async event=>{event.preventDefault();save.disabled=true;status.textContent='';try{const settings={};for(const [key,input]of Object.entries(inputs)){let value=input.type==='checkbox'?input.checked:input.type==='number'||['pri','record'].includes(key)?Number(input.value):input.value;if(input.type==='datetime-local')value=Math.floor(new Date(value).getTime()/1000);if(input.type==='time'){const [h,m]=input.value.split(':').map(Number);value=input.value?h*60+m:-1;}if(key==='title'&&kind==='entry')value=Object.fromEntries([...new Set([...Object.keys(row?.title||{}),'eng'])].map(language=>[language,value]));settings[key]=value;}if(kind!=='entry')settings.weekdays=days.filter(i=>i.checked).map(i=>Number(i.value));await request({scope:state.scope,kind,action:'save',uuid:row?.uuid,revision:row?.revision,settings});await reload();list();document.getElementById('recordings-refresh').click();}catch(e){notice(e);}finally{save.disabled=false;}};
  dialog.append(form);inputs.title.focus();
 }
 function access(){if(button)button.hidden=!canManage();if(!canManage()&&dialog?.open)dialog.close();}
 function mount(options){api=options.api;getIdentity=options.identity;button=control('Manage recordings',open);button.id='manage-recordings';button.hidden=true;document.getElementById('recordings-refresh').after(button);dialog=el('dialog',undefined,'dvr-manager');dialog.id='dvr-manager';dialog.setAttribute('aria-label',t('Recording management'));dialog.addEventListener('close',()=>{++serial;state=null;});document.body.append(dialog);access();}
 async function fromEpg(channel,event,auto){if(!canManage())return;const expected=active();await open();if(!state||active()!==expected)return;if(!state.channels.some(c=>c.id===channel.id))throw Error(t('This channel is no longer available.'));kind=auto?'autorec':'entry';edit(null,{channel:channel.id,title:auto?'^'+String(event.title||'').replace(/[.*+?^${}()|[\]\\]/g,'\\$&')+'$':{eng:event.title||''},...(auto?{name:event.title||''}:{start:event.start,stop:event.stop})});}
 return {mount,access,canManage,fromEpg};
})();
