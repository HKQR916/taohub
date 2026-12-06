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
 async function open(){const token=++epoch;$('recordings-status').textContent=taoText('Loading recordings from Tvheadend…');try{const data=await api('/api/recordings',undefined,30000);if(token!==epoch)return;rows=data.recordings;render();$('recordings-status').textContent=taoText('Completed recordings · Read-only');}catch(error){if(token===epoch)$('recordings-status').textContent=error.message;}}
 async function find(id){await open();return rows.find(r=>r.id===id);}
 function sidebar(){render();if(!rows.length)open();}
 $('recordings-search').oninput=$('watch-recordings-search').oninput=render;$('recordings-refresh').onclick=open;
 return {open,close(){++epoch;},sidebar,render,find,clock};
}};
