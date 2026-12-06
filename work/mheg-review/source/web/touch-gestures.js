/* Disable iOS double-tap zoom in both the app and opaque BML document. */
'use strict';
(function(root){
 const installed=new WeakMap();
 function install(document,view=root){
  if(installed.has(document))return installed.get(document);
  const nav=view.navigator||{},ios=/iPhone|iPad|iPod/.test(nav.userAgent||'')||(/Mac/.test(nav.platform||nav.userAgent||'')&&nav.maxTouchPoints>1);
  if(!ios)return ()=>{};
  let previous=null,active=null;
  const now=()=>view.performance?.now()??Date.now();
  const distance=(a,b)=>Math.hypot(a.clientX-b.clientX,a.clientY-b.clientY);
  function start(event){
   if(event.touches.length!==1){active=null;previous=null;return;}
   const p=event.touches[0],time=now();
   active={x:p.clientX,y:p.clientY,identifier:p.identifier,target:event.target,time,blocked:false,moved:false};
   if(previous&&time-previous.time<400&&distance(p,previous)<40&&event.cancelable){
    // Cancel before WebKit recognizes a zoom; keep repeated remote activations.
    event.preventDefault();active.blocked=true;
   }
  }
  function move(event){
   if(event.touches.length!==1){active=null;previous=null;return;}
   if(active&&distance(event.touches[0],{clientX:active.x,clientY:active.y})>12)active.moved=true;
  }
  function end(event){
   const tap=active;active=null;
   const p=Array.from(event.changedTouches||[]).find(p=>p.identifier===tap?.identifier);
   if(!tap||!p||event.touches.length||tap.moved||now()-tap.time>500){previous=null;return;}
   previous={clientX:p.clientX,clientY:p.clientY,time:now()};
   if(!tap.blocked)return;
   if(event.cancelable)event.preventDefault();
   let target=tap.target;
   if(target?.nodeType===3)target=target.parentElement;
   if(!target||target.isConnected===false||target.closest?.('button:disabled,input:disabled,select:disabled,textarea:disabled'))return;
   // Cancelled touches have no compatibility mouse events. Replay activation
   // once in the touch handler, retaining native fullscreen's user gesture.
   for(const type of ['mousedown','mouseup','click']){
    if(target.isConnected===false)break;
    target.dispatchEvent(new view.MouseEvent(type,{bubbles:true,cancelable:true,view,detail:1,button:0,clientX:p.clientX,clientY:p.clientY}));
   }
  }
  function cancel(){active=null;previous=null;}
  function doubleClick(event){if(event.cancelable)event.preventDefault();}
  const listeners=[['touchstart',start,{capture:true,passive:false}],['touchmove',move,{capture:true,passive:true}],
   ['touchend',end,{capture:true,passive:false}],['touchcancel',cancel,{capture:true,passive:true}],['dblclick',doubleClick,{capture:true,passive:false}]];
  for(const args of listeners)document.addEventListener(...args);
  const stop=()=>{for(const [type,handler,options] of listeners)document.removeEventListener(type,handler,options);installed.delete(document);};
  installed.set(document,stop);return stop;
 }
 const api={install};
 if(typeof module==='object'&&module.exports)module.exports=api;
 else{root.TaoTouchGestures=api;if(root.document)install(root.document,root);}
})(typeof globalThis==='object'?globalThis:this);
