/* Device-only CRT styling. Never filters, rescales or modifies the encoded stream. */
'use strict';
(()=>{
 const defaults={mode:'off',bezel:true,lines:false,strength:10,color:'#78ff38',size:100,position:'right',seconds:10,name:false,epg:false};
 const key='taohub-retro-player';
 function normalize(raw={}){
  const out={...defaults};
  for(const k of ['bezel','lines','name','epg'])if(typeof raw[k]==='boolean')out[k]=raw[k];
  for(const [k,min,max] of [['strength',0,30],['size',60,150]])if(Number.isFinite(raw[k]))out[k]=Math.max(min,Math.min(max,raw[k]));
  if(raw.mode==='crt')out.mode='crt';if(raw.position==='left')out.position='left';
  if([0,5,10,15].includes(raw.seconds))out.seconds=raw.seconds;
  if(/^#[0-9a-f]{6}$/i.test(raw.color||''))out.color=raw.color;
  return out;
 }
 // Expose normalization for dependency-free behavioral tests.
 globalThis.TaoRetro={normalize};
 if(typeof document==='undefined')return;
 const stage=document.querySelector('.player-stage'),shell=document.querySelector('.player-shell'),video=document.querySelector('#video');
 if(!stage||!shell||!video)return;
 let prefs=normalize(),channel=null,shownUntil=0,volumeUntil=0;
 try{prefs=normalize(JSON.parse(localStorage.getItem(key)||'{}')||{});}catch{}
 const overlay=document.createElement('div');overlay.className='retro-osd';overlay.hidden=true;overlay.setAttribute('aria-hidden','true');
 const number=document.createElement('div'),name=document.createElement('div'),epg=document.createElement('div'),volume=document.createElement('div');
 number.className='retro-number';name.className='retro-name';epg.className='retro-epg';volume.className='retro-volume';overlay.append(number,name,epg,volume);stage.append(overlay);
 function reveal(){shownUntil=Date.now()+prefs.seconds*1000;render();}
 function render(){
  const on=prefs.mode==='crt';shell.classList.toggle('retro-crt',on);shell.classList.toggle('retro-bezel',on&&prefs.bezel);shell.classList.toggle('retro-lines',on&&prefs.lines);
  shell.style.setProperty('--retro-color',prefs.color);shell.style.setProperty('--retro-size',String(prefs.size/100));shell.style.setProperty('--retro-strength',String(prefs.strength/100));
  overlay.dataset.position=prefs.position;overlay.hidden=!on||!channel;
  const visible=prefs.seconds===0||Date.now()<shownUntil;
  number.hidden=!visible;name.hidden=!visible||!prefs.name;epg.hidden=!visible||!prefs.epg||!channel?.title;
  number.textContent=channel?(channel.recording?'REC':'DTV-'+String(channel.number??'').padStart(3,'0')):'';
  name.textContent=channel?.name||'';epg.textContent=(channel?.schedule?channel.schedule+' · ':'')+(channel?.title||'');
  volume.hidden=Date.now()>=volumeUntil;const level=video.muted?0:Math.round(video.volume*20);
  volume.textContent='VOLUME '+ '▮'.repeat(level)+'▯'.repeat(20-level);
 }
 function controls(){for(const k of Object.keys(defaults)){const e=document.querySelector('#retro-'+k);if(e){if(typeof defaults[k]==='boolean')e.checked=prefs[k];else e.value=String(prefs[k]);}}}
 for(const k of Object.keys(defaults)){const e=document.querySelector('#retro-'+k);if(e)e.addEventListener('input',()=>{const value=typeof defaults[k]==='boolean'?e.checked:typeof defaults[k]==='number'?Number(e.value):e.value;prefs=normalize({...prefs,[k]:value});try{localStorage.setItem(key,JSON.stringify(prefs));}catch{}reveal();});}
 document.querySelector('#retro-reset')?.addEventListener('click',()=>{prefs=normalize();try{localStorage.removeItem(key);}catch{}controls();reveal();});
 document.querySelector('#retro-info')?.addEventListener('click',reveal);
 video.addEventListener('volumechange',()=>{volumeUntil=Date.now()+2000;render();});
 stage.addEventListener('pointerdown',reveal);stage.addEventListener('keydown',reveal);
 globalThis.TaoRetro.update=data=>{const changed=channel?.id!==data.id;channel=data;if(changed)reveal();else render();};
 setInterval(render,500);controls();render();
})();
