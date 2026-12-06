(function(root){
 'use strict';
 const FILES=Object.freeze(Array.from({length:145},(_,i)=>i+1));
 function pick(previous,random=Math.random){const options=FILES.filter(n=>n!==previous);return options[Math.floor(random()*options.length)];}
 function create(stage){
  const layer=document.createElement('div');layer.className='player-background';layer.hidden=true;layer.setAttribute('aria-hidden','true');
  const images=[document.createElement('img'),document.createElement('img')];
  for(const image of images){image.alt='';image.draggable=false;layer.append(image);}
  stage.prepend(layer);
  let current=null,slot=0,serial=0,timer=null,lastState='',visible=false,rotating=false;
  function choose(){
   const next=pick(current),token=++serial,target=images[1-slot];
   target.onload=()=>{if(token!==serial||!visible)return;images[slot].classList.remove('visible');target.classList.add('visible');slot=1-slot;current=next;};
   target.src='/backgrounds/'+next+'.jpg';
  }
  function setState(state,audio,hasFrame){
   const show=audio&&state!=='idle'||['error','stopped'].includes(state)||!hasFrame&&['preparing','buffering','ready','stalled','paused'].includes(state);
   visible=show;layer.hidden=!show;stage.classList.toggle('has-player-background',show);
   if(show&&(current===null||state==='preparing'&&lastState!=='preparing'))choose();
   if(show&&!rotating)timer=setInterval(choose,30000);
   if(!show){clearInterval(timer);timer=null;}
   rotating=show;lastState=state;
  }
  root.addEventListener('pagehide',()=>{clearInterval(timer);serial++;});
  return {setState};
 }
 const api={pick,create,files:FILES};if(typeof module==='object'&&module.exports)module.exports=api;else root.TaoBackgrounds=api;
})(typeof window==='undefined'?globalThis:window);
