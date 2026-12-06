/* Live controls have no elapsed-time counter or VOD seek bar. */
'use strict';
var taoText = value => globalThis.TaoI18n?.t(value) ?? value;
(()=>{
 const video=document.querySelector('#video'),shell=document.querySelector('.player-shell'),$=id=>document.getElementById(id);
 const stage=shell.querySelector('.player-stage'),orientation=window.TaoPlayerLayout?.orientationLock(screen.orientation);
 const controls=$('live-controls');
 let idle,wasFullscreen=false,portraitRotation=true,keyboardNavigation=false,adjusting=false;
 const choice=$('fullscreen-mode');
 try{choice.value=localStorage.getItem('taohub-fullscreen')||'auto';}catch{}
 if(!['auto','native','page'].includes(choice.value))choice.value='auto';
 choice.onchange=()=>{try{localStorage.setItem('taohub-fullscreen',choice.value);}catch{}};
 function nativeState(value){video._taoNativeFullscreen=value;video.dispatchEvent(new Event('taofullscreenchange'));}
 video.addEventListener('webkitbeginfullscreen',()=>nativeState(true));
 video.addEventListener('webkitendfullscreen',()=>nativeState(false));
 video.addEventListener('webkitpresentationmodechanged',()=>nativeState(video.webkitPresentationMode==='fullscreen'));
 video.controls=false;
 function hideControls(){
  if(video.paused||video.ended||adjusting||(keyboardNavigation&&controls.contains(document.activeElement)))return;
  shell.classList.remove('controls-awake');shell.classList.add('controls-asleep');
  // Keep pointer focus in place: blurring a focused fullscreen button can
  // dismiss fullscreen in WebKit. Keyboard activity will reveal it again.
  const focused=controls.contains(document.activeElement);
  controls.inert=!focused;controls.setAttribute('aria-hidden',String(!focused));
 }
 function wake(){
  clearTimeout(idle);shell.classList.add('controls-awake');shell.classList.remove('controls-asleep');
  controls.inert=false;controls.setAttribute('aria-hidden','false');
  if(!video.paused&&!video.ended)idle=setTimeout(hideControls,3500);
 }
 function update(){
  const playing=!video.paused&&!video.ended,recording=shell.dataset.recording==='true';
  $('live-controls').setAttribute('aria-label',recording?taoText('Recording playback controls'):taoText('Live playback controls'));
  $('live-toggle').textContent=playing?'❚❚':'▶';$('live-toggle').setAttribute('aria-label',playing?(recording?taoText('Pause recording'):taoText('Pause live stream')):(recording?taoText('Play recording'):taoText('Play live stream')));
  $('live-mute').innerHTML='<svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true"><path fill="currentColor" d="M3 9v6h4l5 4V5L7 9z"/>'+(video.muted||video.volume===0?'<path d="m16 9 6 6m0-6-6 6" fill="none" stroke="currentColor" stroke-width="2"/>':'<path d="M15 8q5 4 0 8m3-11q8 7 0 14" fill="none" stroke="currentColor" stroke-width="1.5"/>')+'</svg>';$('live-mute').setAttribute('aria-label',video.muted||video.volume===0?'Unmute':taoText('Mute'));
  $('live-volume').value=String(video.muted?0:video.volume);
  const ranges=video.seekable,end=ranges.length?ranges.end(ranges.length-1):null;
  const behind=end!==null&&end-video.currentTime>9;
  $('live-edge').hidden=recording;
  $('live-edge').textContent=behind?taoText('● GO LIVE'):taoText('● LIVE');$('live-edge').classList.toggle('behind-live',behind);
  if(video.paused||video.ended)wake();
 }
 async function toggle(){try{if(video.paused)await video.play();else video.pause();}catch{document.querySelector('#play-ready').hidden=false;}wake();update();}
 $('live-toggle').onclick=toggle;
 $('live-edge').onclick=async()=>{const ranges=video.seekable;if(ranges.length)video.currentTime=Math.max(ranges.start(ranges.length-1),ranges.end(ranges.length-1)-Math.min(6,(ranges.end(ranges.length-1)-ranges.start(ranges.length-1))/2));if(video.paused)await toggle();wake();};
 $('live-mute').onclick=()=>{video.muted=!video.muted;update();wake();};
 $('live-volume').oninput=()=>{video.volume=Number($('live-volume').value);video.muted=video.volume===0;wake();};
 function isFullscreen(){return document.fullscreenElement===shell||shell.classList.contains('theater-fullscreen');}
 function layout(){
  const full=isFullscreen(),width=shell.clientWidth,height=shell.clientHeight,portrait=height>width;
  if(full&&!wasFullscreen){portraitRotation=true;orientation?.acquire();}
  if(!full&&wasFullscreen){orientation?.release();portraitRotation=true;}
  wasFullscreen=full;
  shell.classList.toggle('fullscreen-active',full);
  const rotate=full&&portrait&&portraitRotation&&!!window.TaoPlayerLayout,fit=window.TaoPlayerLayout?.fit(width,height,rotate);
  stage.classList.toggle('landscape-rotated',rotate);
  if(full&&fit){stage.style.width=fit.width+'px';stage.style.height=fit.height+'px';}
  else{stage.style.removeProperty('width');stage.style.removeProperty('height');}
  $('live-rotate').hidden=!(full&&portrait&&window.TaoPlayerLayout);
  $('live-rotate').setAttribute('aria-label',rotate?taoText('Use portrait view'):taoText('Use landscape view'));
  $('live-rotate').setAttribute('aria-pressed',String(rotate));
  $('live-fullscreen').setAttribute('aria-label',full?taoText('Exit full screen'):taoText('Full screen'));
  $('live-fullscreen').title=full?taoText('Exit full screen'):taoText('Full screen');
 }
 function theater(value){shell.classList.toggle('theater-fullscreen',value);document.body.classList.toggle('theater-active',value);layout();}
 $('live-fullscreen').onclick=async()=>{
  if(video._taoNativeFullscreen){try{video.webkitExitFullscreen?.();}catch{}return;}
  if(document.fullscreenElement===shell||document.fullscreenElement===video){try{await document.exitFullscreen();}catch{}}
  else if(shell.classList.contains('theater-fullscreen'))theater(false);
  else {
   const native=choice.value==='native'||(choice.value==='auto'&&/iPhone|iPod/.test(navigator.userAgent));
   if(native){
    if(stage.classList.contains('data-active'))$('message').textContent=taoText('Native full screen shows video and subtitles. Return to the page to use data broadcast, or choose TaoHub page full screen.');
    if(video.readyState<1){$('message').textContent=taoText('Wait for the stream to load before opening full screen.');return;}
    try{
     // Must run directly in the tap handler. CSS rotation cannot turn the iPhone UI.
     if(typeof video.webkitEnterFullscreen==='function'){video.webkitEnterFullscreen();wake();return;}
     if(video.requestFullscreen){await video.requestFullscreen();nativeState(true);wake();return;}
    }catch{ $('message').textContent=taoText('Native full screen was unavailable. Using TaoHub page mode.'); }
   }
   if(shell.requestFullscreen){try{await shell.requestFullscreen();}catch{theater(true);}}
   else theater(true);
  }
  layout();wake();
 };
 $('live-rotate').onclick=()=>{portraitRotation=!portraitRotation;layout();wake();};
 document.addEventListener('keydown',event=>{if(event.key==='Tab')keyboardNavigation=true;if(event.key==='Escape'&&shell.classList.contains('theater-fullscreen')){theater(false);wake();}});
 $('live-pip').hidden=!(document.pictureInPictureEnabled&&video.requestPictureInPicture);
 $('live-pip').onclick=async()=>{try{if(document.pictureInPictureElement)await document.exitPictureInPicture();else await video.requestPictureInPicture();}catch{document.querySelector('#message').textContent=taoText('Picture in picture is unavailable for this stream.');}wake();};
 document.addEventListener('fullscreenchange',()=>{if(!document.fullscreenElement&&video._taoNativeFullscreen)nativeState(false);layout();wake();});
 window.addEventListener('resize',layout);
 window.visualViewport?.addEventListener('resize',layout);
 screen.orientation?.addEventListener('change',layout);
 if(window.ResizeObserver)new ResizeObserver(layout).observe(shell);
 new MutationObserver(()=>{
  if(!$('watch-view').hidden)return;
  theater(false);orientation?.release();
  if(document.fullscreenElement===shell)document.exitFullscreen().catch(()=>{});
 }).observe($('watch-view'),{attributes:true,attributeFilter:['hidden']});
 window.addEventListener('pagehide',()=>{orientation?.release();theater(false);});
 for(const event of ['play','pause','playing','ended','volumechange','loadedmetadata','emptied'])video.addEventListener(event,update);
 video.addEventListener('timeupdate',update);
 for(const event of ['play','playing'])video.addEventListener(event,wake);
 shell.addEventListener('pointerdown',event=>{keyboardNavigation=false;adjusting=controls.contains(event.target);wake();});
 for(const event of ['pointerup','pointercancel'])window.addEventListener(event,()=>{if(adjusting){adjusting=false;wake();}});
 for(const event of ['pointermove','focusin','keydown'])shell.addEventListener(event,wake);
 shell.addEventListener('focusout',wake);
 video.addEventListener('keydown',e=>{if(e.key===' '||e.key==='k'){e.preventDefault();toggle();}else if(e.key==='m')$('live-mute').click();else if(e.key==='f')$('live-fullscreen').click();});
 layout();wake();update();
})();
