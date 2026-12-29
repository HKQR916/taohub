/* Time and layout rules shared by the full guide and the watching sidebar. */
(function(root){
 'use strict';
var taoText = value => globalThis.TaoI18n?.t(value) ?? value;
 const DAY=86400,ZONE=8*3600;
 const tzHelper=()=>root.TaoTimezone||null;
 const resolveTz=tz=>tz||tzHelper()?.current?.()||'Asia/Hong_Kong';
 const dateKey=(seconds,tz)=>{
  const helper=tzHelper(),zone=resolveTz(tz);
  if(helper?.dateKey&&zone)return helper.dateKey(seconds,zone);
  return new Date((seconds+ZONE)*1000).toISOString().slice(0,10);
 };
 const dayStart=(seconds,tz)=>{
  const helper=tzHelper(),zone=resolveTz(tz);
  if(helper?.dayStart&&zone)return helper.dayStart(seconds,zone);
  return Math.floor((seconds+ZONE)/DAY)*DAY-ZONE;
 };
 function epoch(date,clock,tz){
  if(!/^\d{4}-\d{2}-\d{2}$/.test(date)||!/^\d{2}:\d{2}(?::\d{2})?$/.test(clock))return NaN;
  const helper=tzHelper(),zone=resolveTz(tz);
  if(helper?.zonedEpoch&&zone)return helper.zonedEpoch(date,clock,zone);
  const full=clock.length===5?clock+':00':clock;
  const value=Date.parse(date+'T'+full+'+08:00')/1000;
  return Number.isFinite(value)&&dateKey(value)===date?value:NaN;
 }
 function nextDayStart(startEpoch,tz){
  const helper=tzHelper(),zone=resolveTz(tz);
  if(helper?.nextDayStart&&zone)return helper.nextDayStart(startEpoch,zone);
  return startEpoch+DAY;
 }
 function days(now=Date.now()/1000,tz){
  const helper=tzHelper(),zone=resolveTz(tz);
  const out=[];let start=dayStart(now,zone);
  for(let i=0;i<7;i++){
   out.push({value:dateKey(start,zone),start,label:(i===0?taoText('Today · '):'')+new Date(start*1000).toLocaleDateString(globalThis.TaoI18n?.language||'en-GB',{timeZone:zone,weekday:'short',day:'2-digit',month:'short'})});
   start=nextDayStart(start,zone);
  }
  return out;
 }
 function segments(events,start,stop){
  const result=[];let cursor=start;
  const sorted=events.filter(e=>Number.isFinite(e.start)&&Number.isFinite(e.stop)&&e.stop>e.start&&e.start<stop&&e.stop>start).sort((a,b)=>a.start-b.start||b.stop-a.stop);
  for(const e of sorted){
   const a=Math.max(cursor,start,e.start),b=Math.min(stop,e.stop);
   if(b<=a)continue;
   if(a>cursor)result.push({start:cursor,stop:a,event:null});
   result.push({start:a,stop:b,event:e});cursor=b;
  }
  if(cursor<stop)result.push({start:cursor,stop,event:null});
  return result;
 }
 function matches(event,query){return [event.title,event.summary,event.description].some(v=>String(v||'').toLocaleLowerCase().includes(query));}
 function rows(channels,events,options={}){
  const grouped=new Map(),query=(options.query||'').trim().toLocaleLowerCase();
  for(const e of events){if(!grouped.has(e.channelUuid))grouped.set(e.channelUuid,[]);grouped.get(e.channelUuid).push(e);}
  return channels.filter(c=>!options.hidden?.has(c.id))
   .filter(c=>!options.favouritesOnly||options.favourites?.has(c.id))
   .filter(c=>!options.channelId||c.id===options.channelId)
   .filter(c=>!options.tag||options.tag==='all'||(options.tag==='untagged'?!(c.tags||[]).length:(c.tags||[]).includes(options.tag)))
   .map(channel=>({channel,events:grouped.get(channel.id)||[]}))
   .filter(row=>!query||[row.channel.name,row.channel.number].some(v=>String(v||'').toLocaleLowerCase().includes(query))||row.events.some(e=>matches(e,query)));
 }
 function searchResults(channels,events,options={}){
  const allowed=new Map();
  for(const c of channels){
   if(options.hidden?.has(c.id))continue;
   if(options.favouritesOnly&&!options.favourites?.has(c.id))continue;
   if(options.channelId&&c.id!==options.channelId)continue;
   if(options.tag&&options.tag!=='all'){
    if(options.tag==='untagged'?(c.tags||[]).length:!(c.tags||[]).includes(options.tag))continue;
   }
   allowed.set(c.id,c);
  }
  return events.filter(e=>allowed.has(e.channelUuid))
   .map(event=>({channel:allowed.get(event.channelUuid),event}))
   .sort((a,b)=>(a.event.start-b.event.start)||(Number(a.channel.number||0)-Number(b.channel.number||0)));
 }
 const api={DAY,ZONE,dateKey,dayStart,nextDayStart,epoch,days,segments,matches,rows,searchResults};
 if(typeof module==='object'&&module.exports)module.exports=api;else root.TaoGuideModel=api;
})(typeof window==='undefined'?globalThis:window);
