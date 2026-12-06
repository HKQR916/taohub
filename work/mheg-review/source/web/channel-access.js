'use strict';
var taoText = value => globalThis.TaoI18n?.t(value) ?? value;
(function(root){
 const defaults=()=>({mode:'all',scope:null,tags:[],channels:[],excluded:[]});
 const restricted=rule=>rule.mode!=='all'||rule.excluded.length>0;
 const baseAllows=(rule,c)=>rule.mode==='all'||rule.channels.includes(c.id)||(c.tags||[]).some(id=>rule.tags.includes(id));
 const allows=(rule,c,scope)=>!restricted(rule)||(rule.scope===scope&&!rule.excluded.includes(c.id)&&baseAllows(rule,c));
 function setManual(rule,c,checked){
  rule.channels=rule.channels.filter(id=>id!==c.id);rule.excluded=rule.excluded.filter(id=>id!==c.id);
  const inherited=rule.mode==='all'||(c.tags||[]).some(id=>rule.tags.includes(id));
  if(checked&&!inherited)rule.channels.push(c.id);
  if(!checked&&inherited)rule.excluded.push(c.id);
 }
 function create(id,catalog,initial){
  const box=document.getElementById(id);box.replaceChildren();
  let rule=structuredClone(initial||defaults()),limit=80;
  rule={...defaults(),...rule};
  const mismatched=()=>restricted(rule)&&rule.scope!==catalog.scope;
  const startEdit=()=>{if(rule.scope&&rule.scope!==catalog.scope)rule={...defaults(),mode:rule.mode};rule.scope=catalog.scope;};
  const node=(tag,cls,value)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(value)e.textContent=value;return e;};
  const title=node('h4',null,taoText('Channel access'));
  const hint=node('p','field-hint',taoText('Allow a whole tag, add individual channels, or uncheck a channel to block it. Manual blocks override tags. New channels in an allowed tag are included automatically.'));
  const modeLabel=node('label',null,id.startsWith('guest')?taoText('Channels guests may watch'):taoText('Channels this account may watch')),mode=node('select');mode.setAttribute('aria-label',id+taoText(' mode'));mode.append(new Option(taoText('All channels'),'all'),new Option(taoText('Selected tags and channels only'),'selected'));mode.value=rule.mode;modeLabel.append(mode);
  const warning=node('p','channel-permission-warning');warning.setAttribute('role','status');
  const tagTitle=node('p','permission-label',taoText('Allowed Channel Tags')),tags=node('div','permission-tags');tags.setAttribute('aria-label',id+taoText(' allowed tags'));
  const toolbar=node('div','permission-toolbar'),search=node('input');search.type='search';search.placeholder=taoText('Find a channel or number');search.setAttribute('aria-label',id+taoText(' find channels'));
  const tagFilter=node('select');tagFilter.setAttribute('aria-label',id+taoText(' channel tag filter'));tagFilter.append(new Option(taoText('All tags'),'all'));
  for(const tag of catalog.tags)tagFilter.append(new Option(tag.name,tag.id));
  tagFilter.append(new Option('Untagged','untagged'));toolbar.append(search,tagFilter);
  const actions=node('div','permission-actions'),allow=node('button','subtle',taoText('Allow filtered')),block=node('button','subtle',taoText('Block filtered')),reset=node('button','subtle',taoText('Reset manual choices'));
  for(const b of [allow,block,reset])b.type='button';actions.append(allow,block,reset);
  const summary=node('p','field-hint'),list=node('div','permission-channels');list.setAttribute('aria-label',id+taoText(' channel permissions'));
  const more=node('button','subtle',taoText('Show more channels'));more.type='button';
  box.append(title,hint,modeLabel,warning,tagTitle,tags,toolbar,actions,summary,list,more);
  function filtered(){const term=search.value.trim().toLocaleLowerCase(),tag=tagFilter.value;return catalog.channels.filter(c=>(tag==='all'||(tag==='untagged'?!(c.tags||[]).length:(c.tags||[]).includes(tag)))&&(!term||[c.name,c.number].some(v=>String(v??'').toLocaleLowerCase().includes(term))));}
  function render(){
   const previousScroll=list.scrollTop,tagScroll=tags.scrollTop,focusedChannel=document.activeElement?.dataset.channel,focusedTag=document.activeElement?.dataset.tag;
   const mismatch=mismatched();mode.value=rule.mode;
   const known=new Set(catalog.channels.map(c=>c.id)),unknown=[...new Set([...rule.channels,...rule.excluded])].filter(id=>!known.has(id)).length;
   warning.textContent=mismatch?taoText('These restrictions belong to another Tvheadend connection and currently allow no channels. Changing this section replaces them for the current server.'):catalog.tag_error||'';
   warning.hidden=!warning.textContent;
   tagTitle.hidden=tags.hidden=rule.mode==='all';tags.replaceChildren();
   for(const tag of catalog.tags){const label=node('label','permission-tag'),input=node('input');input.type='checkbox';input.dataset.tag=tag.id;input.checked=!mismatch&&rule.tags.includes(tag.id);input.setAttribute('aria-label',taoText('Allow tag ')+tag.name);input.onchange=()=>{startEdit();rule.tags=rule.tags.filter(t=>t!==tag.id);if(input.checked)rule.tags.push(tag.id);render();};label.append(input,document.createTextNode(tag.name+' · '+catalog.channels.filter(c=>(c.tags||[]).includes(tag.id)).length));tags.append(label);}
   if(!catalog.tags.length)tags.textContent=taoText('No tags available. Select individual channels below.');
   const unavailable=rule.tags.filter(id=>!catalog.tags.some(t=>t.id===id));
   if(unavailable.length){const p=node('p','field-hint',taoText('Saved tags unavailable on this server:'));tags.append(p);for(const id of unavailable){const b=node('button','subtle',taoText('Remove unavailable tag ')+id);b.type='button';b.onclick=()=>{startEdit();rule.tags=rule.tags.filter(t=>t!==id);render();};tags.append(b);}}
   const rows=filtered(),count=catalog.channels.filter(c=>allows(rule,c,catalog.scope)).length;
   summary.textContent=count+' / '+catalog.channels.length+taoText(' channels allowed · ')+rows.length+taoText(' matching')+(rule.mode==='selected'&&!rule.tags.length&&!rule.channels.length?taoText(' · No channels selected: playback will be blocked.'):'')+(unknown?' · '+unknown+taoText(' unavailable manual choices retained'):'');
   list.replaceChildren();
   for(const c of rows.slice(0,limit)){const label=node('label','permission-channel'),input=node('input');input.type='checkbox';input.dataset.channel=c.id;input.checked=allows(rule,c,catalog.scope);input.setAttribute('aria-label',taoText('Allow channel ')+c.name);const copy=node('span','permission-channel-copy'),name=node('strong',null,String(c.number||'TV')+' · '+c.name);
    const source=rule.excluded.includes(c.id)?taoText('Manually blocked'):rule.channels.includes(c.id)?taoText('Manually allowed'):rule.mode==='all'?taoText('Allowed by default'):(c.tags||[]).some(t=>rule.tags.includes(t))?taoText('Allowed by tag'):taoText('Not allowed');
    const detail=node('small',null,source);copy.append(name,detail);input.onchange=()=>{startEdit();setManual(rule,c,input.checked);render();};label.append(input,copy);list.append(label);}
   if(!rows.length)list.textContent=catalog.channels.length?taoText('No matching channels.'):taoText('No channels available. Connect Tvheadend and reopen Access control.');
   more.hidden=rows.length<=limit;list.scrollTop=previousScroll;tags.scrollTop=tagScroll;
   if(focusedChannel||focusedTag){const target=[...box.querySelectorAll('input[type=checkbox]')].find(e=>focusedChannel?e.dataset.channel===focusedChannel:e.dataset.tag===focusedTag);target?.focus({preventScroll:true});}
  }
  mode.onchange=()=>{startEdit();rule.mode=mode.value;render();};search.oninput=tagFilter.onchange=()=>{limit=80;render();};
  allow.onclick=()=>{startEdit();for(const c of filtered())setManual(rule,c,true);render();};
  block.onclick=()=>{startEdit();for(const c of filtered())setManual(rule,c,false);render();};
  reset.onclick=()=>{startEdit();rule.channels=[];rule.excluded=[];render();};more.onclick=()=>{limit+=80;render();};render();
  return {get:()=>structuredClone(rule)};
 }
 const api={defaults,restricted,allows,setManual,create};
 if(typeof module!=='undefined'&&module.exports)module.exports=api;else root.HarbourChannelAccess=api;
})(typeof window!=='undefined'?window:globalThis);
