'use strict';
(function(root){
 const current=(event,now=Date.now()/1000)=>event&&typeof event.title==='string'&&Number.isFinite(event.start)&&Number.isFinite(event.stop)&&event.start<=now&&event.stop>now?event:null;
 function rows(channels,events,options={}){
  const {hidden=new Set(),favourites=new Set(),recent=[],page='home',tag='all',query='',sort='number',now=Date.now()/1000}=options;
  const rank=new Map(recent.map((id,index)=>[id,index])),term=query.trim().toLocaleLowerCase();
  const result=channels.filter(c=>!hidden.has(c.id)).map(c=>({channel:c,event:current(events[c.id],now)})).filter(({channel:c,event:e})=>
   (page!=='fav'||favourites.has(c.id))&&(page!=='recent'||rank.has(c.id))&&
   (tag==='all'||(tag==='untagged'?!(c.tags||[]).length:(c.tags||[]).includes(tag)))&&
   (!term||[c.name,c.number,e?.title,e?.summary,e?.description].some(x=>String(x??'').toLocaleLowerCase().includes(term))));
  return result.sort((a,b)=>page==='recent'?rank.get(a.channel.id)-rank.get(b.channel.id):
   (sort==='epg'?Number(!!b.event)-Number(!!a.event):sort==='ending'?(a.event?.stop??Infinity)-(b.event?.stop??Infinity):0)||
   (Number(a.channel.number)||0)-(Number(b.channel.number)||0)||a.channel.name.localeCompare(b.channel.name));
 }
 function nowMap(events,now=Date.now()/1000){
  const found={};for(const event of events||[]){if(!current(event,now)||typeof event.channelUuid!=='string')continue;const old=found[event.channelUuid];if(!old||event.start>old.start)found[event.channelUuid]=event;}return found;
 }
 const api={current,rows,nowMap};
 if(typeof module!=='undefined'&&module.exports)module.exports=api;else root.HarbourCatalog=api;
})(typeof window!=='undefined'?window:globalThis);
