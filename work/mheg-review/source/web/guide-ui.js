/* DOM controller for the TV timeline and the current channel's daily schedule. */
'use strict';
var taoText = value => globalThis.TaoI18n?.t(value) ?? value;
window.TaoGuide={create(context){
 const M=TaoGuideModel,$=s=>document.querySelector(s),make=(tag,cls,value)=>{const el=document.createElement(tag);if(cls)el.className=cls;if(value!==undefined)el.textContent=value;return el;};
 const tz=()=>window.TaoTimezone?.current?.()||'Asia/Hong_Kong';
 const tzAbbr=(s=Date.now()/1000)=>window.TaoTimezone?.abbr?window.TaoTimezone.abbr(s,tz()):'HKT';
 const tzOffset=(s=Date.now()/1000)=>window.TaoTimezone?.formatOffset&&window.TaoTimezone?.offsetMinutes?window.TaoTimezone.formatOffset(window.TaoTimezone.offsetMinutes(s,tz())):'UTC+08:00';
 const fmt=s=>new Date(s*1000).toLocaleTimeString(globalThis.TaoI18n?.language||'en-GB',{timeZone:tz(),hour:'2-digit',minute:'2-digit',hour12:false});
 const stamp=s=>new Date(s*1000).toLocaleString(globalThis.TaoI18n?.language||'en-GB',{timeZone:tz(),weekday:'short',day:'2-digit',month:'short',hour:'2-digit',minute:'2-digit',hour12:false});
 let selectedTime=Math.floor(Date.now()/1800000)*1800,page=0,events=[],loadedKey='',loadedAt=0,seq=0,watchSeq=0,side='channels',watchKey='',watchAt=0,watchData=null,detail=null,debounce;
 let searchEvents=[],searchKey='',searchAt=0,searchSeq=0,searchTruncated=false,searchPage=0,selectedChannel='';
 const size=30,span=3*3600,searchPageSize=50;
 const currentScope=()=>String(context.scope());
 const isFullSearch=()=>($('#guide-search-scope')?.value||'all')==='all'&&Boolean($('#guide-search').value.trim());
 const fmtSearch=(template,vars)=>taoText(template).replace(/\{(\w+)\}/g,(m,k)=>String(vars[k]??m));
 const recStatus=(channelId,ev)=>{
  if(window.TaoDvr?.statusForEvent)return window.TaoDvr.statusForEvent(channelId,ev);
  return ev?.dvrState==='recording'||ev?.dvrState==='scheduled'?ev.dvrState:null;
 };
 const makeRecBadge=(status,compact=false)=>{
  const badge=make('span','rec-badge rec-'+status+(compact?' rec-compact':''));
  const dot=make('span','rec-dot');dot.setAttribute('aria-hidden','true');
  const label=compact?(status==='recording'?taoText('REC'):taoText('Scheduled')):(status==='recording'?taoText('Recording now'):taoText('Scheduled to record'));
  badge.append(dot,document.createTextNode(label));
  return badge;
 };
 const applyDetailRecBanner=(channel,event)=>{
  const dialog=$('#programme-dialog');if(!dialog)return;
  for(const old of dialog.querySelectorAll('[data-dvr-status]'))old.remove();
  const rec=recStatus(channel.id,event);
  if(rec){
   const banner=make('p','programme-rec-status');banner.dataset.dvrStatus='1';
   banner.append(makeRecBadge(rec,false));
   const timeEl=$('#programme-detail-time');
   if(timeEl?.after)timeEl.after(banner);else dialog.append(banner);
  }
 };
 function updateTimezoneLabels(){
  const zone=tz(),off=tzOffset();
  const note=$('#guide-tz-note');
  if(note)note.textContent=fmtSearch('Your television schedule, at a glance. All times are in {tz} ({offset}).',{tz:zone,offset:off});
  const wLabel=$('#watch-guide-date-label');
  if(wLabel)wLabel.textContent=fmtSearch('Schedule date · {tz}',{tz:tzAbbr()});
 }
 function dates(select){const previous=select.value;select.replaceChildren(...M.days(Date.now()/1000,tz()).map(d=>new Option(d.label,d.value)));select.value=[...select.options].some(o=>o.value===previous)?previous:M.dateKey(Date.now()/1000,tz());}
 function controls(){updateTimezoneLabels();dates($('#guide-date'));$('#guide-date').value=M.dateKey(selectedTime,tz());$('#guide-time').value=fmt(selectedTime);dates($('#watch-guide-date'));}
 function validSelection(){const days=M.days(Date.now()/1000,tz());return selectedTime>=days[0].start&&selectedTime<M.nextDayStart(days[6].start,tz());}
 function tags(){
  for(const selector of ['#guide-tag']){const select=$(selector),previous=select.value;select.replaceChildren(new Option(taoText('All tags'),'all'));
   for(const t of context.tags())select.add(new Option(t.name,t.id));
   if(context.channels().some(c=>!(c.tags||[]).length))select.add(new Option('Untagged','untagged'));
   select.value=[...select.options].some(o=>o.value===previous)?previous:'all';}
 }
 const channelPicker=window.TaoChannelPicker?.createPicker($('#guide-channel-picker'),{
  id:'guide-channel',
  onChange(val){selectedChannel=val;page=0;searchPage=0;if(isFullSearch())loadSearch();else render();}
 });
 function populateChannelPicker(){
  if(!channelPicker||!window.TaoChannelPicker)return;
  const items=window.TaoChannelPicker.buildChannelItems(context.channels(),{
   hidden:context.hidden(),
   tag:$('#guide-tag')?.value||'all',
   favouritesOnly:Boolean($('#guide-favourites')?.checked),
   favourites:context.favourites(),
   includeAll:true,
   allLabel:taoText('All channels')
  });
  channelPicker.setItems(items);
  selectedChannel=channelPicker.getValue();
 }
 function clock(){
  const now=Date.now()/1000;$('#guide-current').textContent=stamp(now);$('#guide-current').dateTime=new Date(now*1000).toISOString();
  $('#guide-selected').textContent=stamp(selectedTime);$('#guide-selected').dateTime=new Date(selectedTime*1000).toISOString();
  $('#guide-grid').querySelectorAll('.epg-now-line').forEach(el=>{const x=100*(now-selectedTime)/span;el.hidden=x<0||x>100;el.style.left=x+'%';});
 }
 function render(){
  if($('#guide-view').hidden)return;
  const start=selectedTime,stop=start+span;
  const rows=M.rows(context.channels(),events,{hidden:context.hidden(),tag:$('#guide-tag').value,channelId:selectedChannel,query:$('#guide-search').value,favouritesOnly:$('#guide-favourites').checked,favourites:context.favourites()});
  const pages=Math.max(1,Math.ceil(rows.length/size));page=Math.min(page,pages-1);
  $('#guide-page-count').textContent=rows.length?`${page*size+1}–${Math.min(rows.length,(page+1)*size)} of ${rows.length} channels`:taoText('0 channels');
  $('#guide-prev-page').disabled=page===0;$('#guide-next-page').disabled=page>=pages-1;
  const days=M.days(Date.now()/1000,tz());
  $('#guide-earlier').disabled=start-1800<days[0].start;$('#guide-later').disabled=start+1800>=M.nextDayStart(days[6].start,tz());
  $('#guide-window').textContent=fmt(start)+' – '+fmt(stop)+(M.dateKey(start,tz())!==M.dateKey(stop,tz())?taoText(' (+1 day)'):'');clock();
  const grid=$('#guide-grid'),scroll=grid.scrollLeft;grid.replaceChildren();
  if(!rows.length){grid.append(make('p','empty-state',context.channels().length?taoText('No matching channels or programmes in this time window.'):taoText('No channels are available. Connect Tvheadend or check your channel access.')));return;}
  const table=make('div','epg-table');table.setAttribute('role','table');table.setAttribute('aria-label',taoText('Three-hour television guide'));
  const head=make('div','epg-row epg-header');head.setAttribute('role','row');const corner=make('div','epg-channel epg-corner',fmtSearch('CHANNEL / {tz}',{tz:tzAbbr(start)}));corner.setAttribute('role','columnheader');
  const ruler=make('div','epg-track epg-ruler');ruler.setAttribute('role','columnheader');
  for(let i=0;i<6;i++){const tick=make('time','epg-tick',fmt(start+i*1800));tick.style.left=(i/6*100)+'%';ruler.append(tick);}
  head.append(corner,ruler);table.append(head);
  const query=$('#guide-search').value.trim().toLocaleLowerCase();
  for(const {channel:c,events:items} of rows.slice(page*size,(page+1)*size)){
   const row=make('div','epg-row');row.setAttribute('role','row');const label=make('div','epg-channel');label.setAttribute('role','rowheader');
   const b=make('button','epg-channel-button');b.setAttribute('aria-label',taoText('Watch ')+c.name+taoText(' live'));b.append(make('span','epg-number',String(c.number||'TV')),make('span','',c.name));b.onclick=()=>context.watch(c);label.append(b);
   const track=make('div','epg-track');track.setAttribute('role','cell');
   for(const part of M.segments(items,start,stop)){
    const e=part.event,rec=e?recStatus(c.id,e):null;
    const cell=make(e?'button':'div','epg-event'+(!e?' epg-gap':'')+(e&&e.start<=Date.now()/1000&&e.stop>Date.now()/1000?' on-air':'')+(query&&e&&M.matches(e,query)?' search-match':'')+(rec?' rec-'+rec:''));
    cell.style.left=100*(part.start-start)/span+'%';cell.style.width=100*(part.stop-part.start)/span+'%';
    if(e){
     const recLabel=rec?(rec==='recording'?' · '+taoText('Recording now'):' · '+taoText('Scheduled to record')):'';
     cell.type='button';cell.title=e.title+' · '+fmt(e.start)+' – '+fmt(e.stop)+recLabel;
     cell.setAttribute('aria-label',`${c.name}: ${e.title}, ${fmt(e.start)} to ${fmt(e.stop)}${recLabel}`);
     const headRow=make('div','epg-event-head');
     headRow.append(make('strong','',e.title||taoText('Untitled programme')));
     if(rec)headRow.append(makeRecBadge(rec,true));
     cell.append(headRow,make('time','',fmt(e.start)+' – '+fmt(e.stop)),make('span','epg-summary',e.summary||e.description||''));
     cell.onclick=()=>showDetail(c,e);
    }
    else{cell.textContent=taoText('No program information');cell.title=taoText('No program information · ')+fmt(part.start)+' – '+fmt(part.stop);}
    track.append(cell);
   }
   const line=make('div','epg-now-line');line.setAttribute('aria-hidden','true');track.append(line);row.append(label,track);table.append(row);
  }
  grid.append(table);grid.scrollLeft=scroll;clock();
 }
 function renderSearch(){
  if($('#guide-view').hidden)return;
  const results=M.searchResults(context.channels(),searchEvents,{hidden:context.hidden(),tag:$('#guide-tag').value,channelId:selectedChannel,favouritesOnly:$('#guide-favourites').checked,favourites:context.favourites()});
  const pages=Math.max(1,Math.ceil(results.length/searchPageSize));searchPage=Math.min(searchPage,pages-1);
  $('#guide-page-count').textContent=results.length?fmtSearch('{start}–{end} of {total} programmes',{start:searchPage*searchPageSize+1,end:Math.min(results.length,(searchPage+1)*searchPageSize),total:results.length}):taoText('0 programmes');
  $('#guide-prev-page').disabled=searchPage===0;$('#guide-next-page').disabled=searchPage>=pages-1;
  $('#guide-status').textContent=searchTruncated?fmtSearch('Showing first {count} matching programmes. Refine your search for more specific results.',{count:searchEvents.length}):'';
  const grid=$('#guide-grid');grid.replaceChildren();
  if(!results.length){grid.append(make('p','empty-state',taoText('No matching upcoming programmes found.')));return;}
  const list=make('div','epg-search-list'),now=Date.now()/1000,days=M.days(now,tz()),minStart=days[0].start,maxStart=M.nextDayStart(days[6].start,tz());
  for(const {channel:c,event:e} of results.slice(searchPage*searchPageSize,(searchPage+1)*searchPageSize)){
   const rec=recStatus(c.id,e);
   const row=make('div','epg-search-row'+(rec?' rec-'+rec:'')),main=make('button','epg-search-main');main.type='button';
   const active=e.start<=now&&e.stop>now;
   const meta=make('div','epg-search-meta');
   meta.append(make('time','',stamp(e.start)+' – '+fmt(e.stop)),make('span','epg-search-channel',String(c.number||'TV')+' · '+c.name));
   meta.append(make('span','epg-search-badge'+(active?' on-air':''),taoText(active?'ON NOW':'UPCOMING')));
   if(rec)meta.append(makeRecBadge(rec,false));
   main.append(meta,make('strong','',e.title||taoText('Untitled programme')));
   const summary=e.summary||e.description||'';
   if(summary)main.append(make('span','epg-search-summary',summary));
   main.onclick=()=>showDetail(c,e);
   row.append(main);
   if(e.start>=minStart&&e.start<maxStart){
    const jump=make('button','subtle epg-jump-btn',taoText('Show in timeline'));jump.type='button';
    jump.onclick=()=>{selectedTime=Math.floor(e.start/1800)*1800;const scopeSel=$('#guide-search-scope');if(scopeSel)scopeSel.value='window';$('#guide-search').value='';page=0;searchPage=0;controls();load();};
    row.append(jump);
   }
   list.append(row);
  }
  grid.append(list);
 }
 async function loadSearch(force=false){
  if($('#guide-view').hidden)return;
  const q=$('#guide-search').value.trim();
  if(!q){searchEvents=[];searchKey='';searchTruncated=false;render();return;}
  const scope=currentScope(),ch=selectedChannel,key=scope+':'+ch+':'+q.toLocaleLowerCase();
  if(!force&&searchKey===key&&Date.now()-searchAt<30000){renderSearch();return;}
  const token=++searchSeq;searchKey='';searchTruncated=false;
  $('#guide-status').textContent=taoText('Searching all upcoming programmes…');
  $('#guide-grid').replaceChildren(make('p','empty-state',taoText('Searching all upcoming programmes…')));
  $('#guide-grid').setAttribute('aria-busy','true');
  $('#guide-prev-page').disabled=true;$('#guide-next-page').disabled=true;
  try{
   const params=new URLSearchParams({q,refresh:force?1:0});
   if(ch)params.set('channel',ch);
   const data=await context.api('/api/guide/search?'+params.toString());
   if(token!==searchSeq||scope!==currentScope()||ch!==selectedChannel||$('#guide-view').hidden||!isFullSearch()||$('#guide-search').value.trim()!==q)return;
   searchEvents=Array.isArray(data.events)?data.events:[];
   searchTruncated=Boolean(data.truncated);
   searchKey=key;searchAt=Date.now();
   renderSearch();
  }catch(e){
   if(token===searchSeq&&scope===currentScope()&&!$('#guide-view').hidden&&isFullSearch())unavailable(e);
  }finally{
   if(token===searchSeq)$('#guide-grid').setAttribute('aria-busy','false');
  }
 }
 function unavailable(error){$('#guide-grid').replaceChildren(make('p','empty-state',taoText('Programme information could not be loaded. Use Refresh to try again.')));$('#guide-status').textContent=error.message;$('#guide-page-count').textContent='';$('#guide-prev-page').disabled=true;$('#guide-next-page').disabled=true;}
 async function load(force=false){
  if($('#guide-view').hidden)return;
  if(!validSelection()){selectedTime=Math.floor(Date.now()/1800000)*1800;controls();}
  const scope=currentScope(),start=selectedTime,key=scope+':'+start;
  if(!force&&loadedKey===key&&Date.now()-loadedAt<60000){render();return;}
  const token=++seq;events=[];loadedKey='';$('#guide-status').textContent=taoText('Loading programme information…');$('#guide-grid').replaceChildren(make('p','empty-state',taoText('Loading your television schedule…')));$('#guide-grid').setAttribute('aria-busy','true');
  $('#guide-prev-page').disabled=true;$('#guide-next-page').disabled=true;
  try{const data=await context.api('/api/guide?'+new URLSearchParams({from:start,to:start+span,tz:tz(),refresh:force?1:0}));if(token!==seq||scope!==currentScope()||$('#guide-view').hidden)return;
   events=data.events;loadedKey=key;loadedAt=Date.now();$('#guide-status').textContent='';render();
  }catch(e){if(token===seq&&scope===currentScope()&&!$('#guide-view').hidden)unavailable(e);}
  finally{if(token===seq)$('#guide-grid').setAttribute('aria-busy','false');}
 }
 function showDetail(channel,event){
  if(!context.channels().some(c=>c.id===channel.id)||context.hidden().has(channel.id))return;
  const eventScope=currentScope();
  detail={channel,event};$('#programme-detail-channel').textContent=String(channel.number||'TV')+' · '+channel.name;
  $('#programme-detail-title').textContent=event.title||taoText('No program information');$('#programme-detail-time').textContent=stamp(event.start)+' – '+stamp(event.stop);
  $('#programme-detail-description').textContent=[event.summary,event.description].filter((v,i,a)=>v&&a.indexOf(v)===i).join('\n\n')||taoText('No further programme details.');
  applyDetailRecBanner(channel,event);
  for(const old of $('#programme-dialog').querySelectorAll('[data-dvr-action]'))old.remove();
  for(const [label,auto] of (window.TaoDvr?.canManage()?[['Record once',false],['Create Autorec…',true]]:[])){const b=document.createElement('button');b.type='button';b.dataset.dvrAction='1';b.textContent=taoText(label);b.onclick=()=>{if(currentScope()!==eventScope){closeDetail();return;}closeDetail();window.TaoDvr?.fromEpg(channel,event,auto).catch(e=>alert(e.message));};$('#programme-dialog').append(b);}
  $('#programme-dialog').showModal();
 }
 function closeDetail(){$('#programme-dialog').close();detail=null;}
 function renderWatchList(preserve=false){
  if(!watchData)return;
  const list=$('#watch-guide-events');if(!list)return;
  const scroll=list.scrollTop;list.replaceChildren();
  const {channel,start,dayStop,events:items}=watchData;
  if(!items.length&&window.TaoGags){const note=make('p','tao-inline-gag',TaoGags.line('no_programme'));note.lang='zh-Hant';list.append(note);}
  let current=null;const now=Date.now()/1000;
  for(const part of M.segments(items,start,dayStop)){
   const e=part.event,active=e&&e.start<=now&&e.stop>now,rec=e?recStatus(channel.id,e):null;
   const row=make(e?'button':'div','watch-guide-event'+(active?' on-air':'')+(!e?' no-programme':'')+(rec?' rec-'+rec:''));
   row.append(make('time','',fmt(part.start)+' – '+fmt(part.stop)+(part.stop===dayStop?taoText(' (+1 day)'):'')),make('strong','',e?.title||taoText('No program information')));
   if(e){
    row.type='button';row.onclick=()=>showDetail(channel,e);
    const badges=make('div','watch-guide-badges');
    if(active){badges.append(make('span','current',taoText('ON NOW')));current=row;}
    else if(e.start>now){badges.append(make('span','schedule-label',taoText('UPCOMING')));}
    if(rec)badges.append(makeRecBadge(rec,false));
    if(badges.childNodes.length)row.prepend(badges);
   }
   list.append(row);
  }
  if(preserve)list.scrollTop=scroll;
  else if(current)list.scrollTop=Math.max(0,current.offsetTop-list.offsetTop-12);
 }
 async function loadWatch(force=false){
  if(side!=='guide'||!context.selected()||$('#watch-view').hidden)return;
  const channel=context.selected(),scope=currentScope(),date=$('#watch-guide-date').value,zone=tz(),start=M.epoch(date,'00:00',zone),dayStop=M.nextDayStart(start,zone),key=scope+':'+channel.id+':'+date+':'+zone;
  if(!force&&watchKey===key&&Date.now()-watchAt<60000)return;
  const preserve=watchKey===key;
  const token=++watchSeq;watchKey='';watchData=null;$('#watch-guide-title').textContent=channel.name;$('#watch-guide-status').textContent=taoText('Loading schedule…');$('#watch-guide-events').replaceChildren();
  try{const data=await context.api('/api/guide?'+new URLSearchParams({channel:channel.id,from:start,to:dayStop,tz:zone,refresh:force?1:0}));
   if(token!==watchSeq||scope!==currentScope()||context.selected()?.id!==channel.id||side!=='guide'||$('#watch-view').hidden)return;
   $('#watch-guide-status').textContent=fmtSearch('Select a programme for details. All times are in {tz}.',{tz:zone});
   watchKey=key;watchAt=Date.now();watchData={channel,start,dayStop,events:data.events};
   renderWatchList(preserve);
  }catch(error){if(token===watchSeq&&scope===currentScope()&&context.selected()?.id===channel.id){$('#watch-guide-status').textContent=error.message;$('#watch-guide-events').replaceChildren(make('p','muted',taoText('Schedule unavailable. Switch tabs to retry.')));}}
 }
 function sidebar(value){
  side=value;++watchSeq;
  for(const id of ['channels','guide','remote']){const b=$('#watch-tab-'+id),active=id===value;b.setAttribute('aria-selected',String(active));b.tabIndex=active?0:-1;$('#watch-'+(id==='channels'?'channel':id)+'-panel').hidden=!active;}
  if(value==='guide'){dates($('#watch-guide-date'));loadWatch();}
  if(value==='remote')context.remote?.();
 }
 function choose(){const value=M.epoch($('#guide-date').value,$('#guide-time').value,tz());if(!Number.isFinite(value)){ $('#guide-status').textContent=taoText('Choose a valid date and time.');return;}selectedTime=value;page=0;load();}
 function move(amount){selectedTime+=amount;page=0;controls();load();}
 controls();tags();populateChannelPicker();clock();
 $('#guide-date').onchange=choose;$('#guide-time').onchange=choose;
 $('#guide-now').onclick=()=>{selectedTime=Math.floor(Date.now()/1800000)*1800;page=0;controls();load();};
 $('#guide-earlier').onclick=()=>move(-1800);$('#guide-later').onclick=()=>move(1800);
 $('#guide-refresh').onclick=()=>isFullSearch()?loadSearch(true):load(true);
 $('#guide-search').oninput=()=>{clearTimeout(debounce);debounce=setTimeout(()=>{page=0;searchPage=0;if(isFullSearch())loadSearch();else render();},isFullSearch()?250:150);};
 $('#guide-search').onkeydown=e=>{if(e.key==='Enter'){clearTimeout(debounce);page=0;searchPage=0;if(isFullSearch())loadSearch();else render();}};
 if($('#guide-search-scope'))$('#guide-search-scope').onchange=()=>{clearTimeout(debounce);page=0;searchPage=0;if(isFullSearch())loadSearch();else render();};
 $('#guide-tag').onchange=$('#guide-favourites').onchange=()=>{populateChannelPicker();page=0;searchPage=0;if(isFullSearch())loadSearch();else render();};
 $('#guide-prev-page').onclick=()=>{if(isFullSearch()){--searchPage;renderSearch();}else{--page;render();}$('#guide-grid').scrollTop=0;};
 $('#guide-next-page').onclick=()=>{if(isFullSearch()){++searchPage;renderSearch();}else{++page;render();}$('#guide-grid').scrollTop=0;};
 $('#watch-tab-remote').onclick=()=>sidebar('remote');
 $('#watch-tab-channels').onclick=()=>sidebar('channels');$('#watch-tab-guide').onclick=$('#show-channel-guide').onclick=()=>sidebar('guide');
 const sideTabs=['channels','guide','remote'];
 for(const id of sideTabs)$('#watch-tab-'+id).onkeydown=e=>{if(['ArrowLeft','ArrowRight',taoText('Home'),'End'].includes(e.key)){e.preventDefault();const target=e.key===taoText('Home')?'channels':e.key==='End'?'remote':sideTabs[(sideTabs.indexOf(side)+(e.key==='ArrowRight'?1:-1)+sideTabs.length)%sideTabs.length];sidebar(target);$('#watch-tab-'+target).focus();}};
 $('#watch-guide-date').onchange=()=>loadWatch();$('#watch-guide-full').onclick=()=>{closeDetail();context.fullGuide();};
 $('#close-programme').onclick=closeDetail;$('#programme-dialog').addEventListener('close',()=>{detail=null;});
 $('#programme-watch').onclick=()=>{const c=detail?.channel;closeDetail();if(c&&context.channels().some(item=>item.id===c.id)&&!context.hidden().has(c.id))context.watch(c);};
 window.TaoTimezone?.onChange?.(()=>{loadedKey='';watchKey='';controls();clock();if(!$('#guide-view').hidden){if(isFullSearch())renderSearch();else load();}if(side==='guide')loadWatch();});
 setInterval(()=>{clock();if(!document.hidden){if(!$('#guide-view').hidden&&!isFullSearch())load();if(side==='guide')loadWatch();}},30000);
 return {sidebar,detail:showDetail,renderDvr(){
  loadedAt=0;searchAt=0;watchAt=0;
  if(!$('#guide-view').hidden){if(isFullSearch())renderSearch();else render();}
  if(side==='guide'&&watchData&&!$('#watch-view').hidden)renderWatchList(true);
  if(detail&&$('#programme-dialog')?.open)applyDetailRecBanner(detail.channel,detail.event);
 },jumpTo(startEpoch){if(Number.isFinite(startEpoch)){selectedTime=Math.floor(startEpoch/1800)*1800;const scopeSel=$('#guide-search-scope');if(scopeSel)scopeSel.value='window';$('#guide-search').value='';page=0;searchPage=0;controls();load();}},open(){tags();populateChannelPicker();controls();if(isFullSearch())loadSearch();else load();},close(){++seq;++searchSeq;++watchSeq;channelPicker?.close();$('#guide-grid').setAttribute('aria-busy','false');},watch(){loadWatch();},refresh(){loadedKey='';searchKey='';watchKey='';watchData=null;if(isFullSearch())loadSearch(true);else load();loadWatch(true);},changed(){
  if(detail&&(!context.channels().some(c=>c.id===detail.channel.id)||context.hidden().has(detail.channel.id)))closeDetail();
  tags();populateChannelPicker();if(loadedKey&&loadedKey!==currentScope()+':'+selectedTime){events=[];loadedKey='';}
  if(searchKey&&!searchKey.startsWith(currentScope()+':')){searchEvents=[];searchKey='';searchTruncated=false;}
  if(!$('#guide-view').hidden){if(isFullSearch())loadSearch();else load();}
  if(loadedKey&&!isFullSearch())render();
  if(!context.selected()){++watchSeq;watchKey='';watchData=null;$('#watch-guide-events').replaceChildren();}else loadWatch();
 }};
}};
