/* One receiver control tree is shared by the desktop sidebar and mobile popup. */
'use strict';
var taoText = value => globalThis.TaoI18n?.t(value) ?? value;
window.TaoDataRemote={create(){
 const $=id=>document.getElementById(id),popup=$('data-remote-popup'),controls=$('data-receiver-controls'),home=controls.parentElement,shell=document.querySelector('.player-shell');
 const mobile=matchMedia('(max-width:850px)'),watch=$('watch-view');
 let previousFocus=null,collapsed=false;
 function expanded(value){for(const id of ['show-data-remote','mobile-open-data'])$(id).setAttribute('aria-expanded',String(value));}
 function position(){
  if(popup.hidden)return;
  const viewport=window.visualViewport,height=viewport?.height||innerHeight,offset=viewport?.offsetTop||0;
  // The popup starts below the live player, including while it sticks beneath the header.
  const rect=shell.getBoundingClientRect(),landscape=innerWidth>innerHeight&&innerWidth>=600;
  const bottom=landscape?rect.top-8:rect.bottom;
  popup.style.top=Math.max(offset,Math.min(bottom+8,offset+height-80))+'px';
  popup.style.maxHeight=Math.max(72,offset+height-parseFloat(popup.style.top)-8)+'px';
 }
 function dismiss(focus=true){
  if(popup.hidden)return;
  popup.hidden=true;home.append(controls);expanded(false);document.body.classList.remove('data-remote-open');
  if(focus&&previousFocus?.isConnected)previousFocus.focus({preventScroll:true});
 }
 function show(){
  if(!mobile.matches||watch.hidden||shell.classList.contains('fullscreen-active'))return false;
  if(popup.hidden){
   previousFocus=document.activeElement;$('data-remote-slot').append(controls);
   if(!collapsed){const numbers=controls.querySelector('.remote-number-pad');if(numbers)numbers.open=false;collapsed=true;}
   popup.hidden=false;document.body.classList.add('data-remote-open');expanded(true);position();$('dismiss-data-remote').focus({preventScroll:true});
  }
  return true;
 }
 $('dismiss-data-remote').onclick=()=>dismiss();
 $('popup-landscape-data').onclick=()=>{const choice=$('fullscreen-mode');choice.value='page';choice.onchange?.();$('live-fullscreen').click();};
 $('popup-toggle-data').onclick=()=>$('open-data').click();
 $('popup-data-settings').onclick=()=>$('remote-data-settings').click();
 popup.addEventListener('keydown',event=>{if(event.key==='Escape'){event.preventDefault();event.stopPropagation();dismiss();}});
 // Restore sidebar controls on desktop, navigation, fullscreen or page teardown.
 mobile.addEventListener('change',()=>{if(!mobile.matches)dismiss(false);});
 new MutationObserver(()=>{if(watch.hidden)dismiss(false);else document.body.classList.add('watching-page');if(watch.hidden)document.body.classList.remove('watching-page');}).observe(watch,{attributes:true,attributeFilter:['hidden']});
 document.body.classList.toggle('watching-page',!watch.hidden);
 new MutationObserver(()=>{if(shell.classList.contains('fullscreen-active'))dismiss(false);}).observe(shell,{attributes:true,attributeFilter:['class']});
 addEventListener('scroll',position,{passive:true});addEventListener('resize',position);
 window.visualViewport?.addEventListener('resize',position);window.visualViewport?.addEventListener('scroll',position);
 addEventListener('pagehide',()=>dismiss(false));
 return {show,dismiss};
}};
