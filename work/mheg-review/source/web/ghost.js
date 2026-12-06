/* User-provided ghost with a transparent background; all decoration is local, silent and optional. */
(function(root){
 'use strict';
 const STATES=['idle','preparing','buffering','ready','playing','paused','stalled','stopped','error'];
 function view(state,options={}){
  if(!STATES.includes(state))state='idle';
  const audio=!!options.audioOnly,frame=!!options.hasFrame;
  const rows={
   idle:{mood:'happy',title:'Your live television',description:'Choose a programme to start watching.'},
   preparing:{mood:'waiting',title:'Tuning in…',description:'Preparing your stream. This can take a few seconds.'},
   buffering:{mood:'waiting',title:audio?'Waiting for audio…':'Waiting for a picture…',description:'Your stream is buffering. Please wait a moment.'},
   ready:{mood:'happy',title:'Your stream is ready',description:'Press Play stream to allow playback with sound.'},
   playing:{mood:'happy',title:'Live',description:''},
   paused:{mood:'sleeping',title:'Paused',description:'Resume or press LIVE to catch up.'},
   stalled:{mood:'worried',title:'The stream is taking a break',description:'Playback has stopped moving. Try Play stream or Reconnect.'},
   stopped:{mood:'sleeping',title:'Taking a little break?',description:'Choose a programme or reconnect when you’re ready.'},
   error:{mood:'worried',title:'We couldn’t play this channel',description:options.detail||'Check the connection and try Reconnect.'}
  };
  const gags={idle:'今日宜睇電視，忌斷線。',preparing:'大丘丘病了，二丘丘瞧……',buffering:audio?'小幽靈正在調頻，等陣就有聲。':'小幽靈去找訊號了……',ready:'訊號回來了，就等你開台！',stalled:root.TaoGags?.line('buffering')||'串流歇一歇，堂主幫你睇睇。',stopped:'堂主歇一歇，等陣再開台。',error:options.status===429?(root.TaoGags?.line('full')||'本堂今日座無虛席，請先關閉另一個播放器。'):'直播流去往生堂了。'};
  const full=['idle','preparing','stopped','error'].includes(state)||(['buffering','ready','stalled'].includes(state)&&!frame);
  const mini=['buffering','ready','stalled'].includes(state)&&frame;
  return {...rows[state],gag:gags[state]||'',state,full,mini,retry:!!options.hasChannel&&['stalled','stopped','error'].includes(state),busy:['preparing','buffering'].includes(state)};
 }
 const ART='<img class="tao-ghost-art" src="/icons/tao-ghost.png" alt="" aria-hidden="true" draggable="false">';
 function create(context){
  const $=id=>document.getElementById(id),video=$('video'),placeholder=$('placeholder'),stage=document.querySelector('.player-stage');
  if(!placeholder||!$('tao-version'))return {setState(){}};
  const make=(tag,cls,value)=>{const el=document.createElement(tag);el.className=cls;if(value!==undefined)el.textContent=value;return el;};
  const art=()=>{const el=make('span','tao-ghost');el.innerHTML=ART;return el;};
  const copy=make('div','ghost-placeholder-copy'),title=make('h2','ghost-title'),description=make('p','ghost-description');
  const gag=make('p','ghost-gag');gag.lang='zh-Hant';
  const hint=make('p','ghost-patience'),actions=make('div','ghost-actions'),retry=make('button','subtle','Reconnect');retry.type='button';retry.onclick=context.retry;
  actions.append(retry);copy.append(title,gag,description,hint,actions);placeholder.replaceChildren(copy);placeholder.classList.add('ghost-placeholder');
  const mini=make('div','ghost-mini');mini.hidden=true;const miniCopy=make('span','ghost-mini-copy'),miniText=make('span','ghost-mini-label'),miniRetry=make('button','subtle','Reconnect');miniRetry.type='button';miniRetry.onclick=context.retry;const miniGag=make('span','ghost-mini-gag');miniGag.lang='zh-Hant';miniCopy.append(miniText,miniGag,miniRetry);mini.append(miniCopy);document.querySelector('.player-stage').append(mini);
  document.querySelector('.radio-icon')?.replaceChildren();
  const backgrounds=root.TaoBackgrounds?.create(document.querySelector('.player-stage'));
  let state='idle',detail='',errorStatus=0,slowTimer;
  function render(){
   backgrounds?.setState(state,context.audioOnly(),video.readyState>=2);
   const next=view(state,{detail,hasFrame:video.readyState>=2,audioOnly:context.audioOnly(),hasChannel:context.hasChannel(),status:errorStatus});
   stage.classList.toggle('status-overlay',next.full||next.mini);
   placeholder.hidden=!next.full;placeholder.dataset.state=next.state;
   title.textContent=next.title;gag.textContent=next.gag;description.textContent=next.description;hint.textContent='';retry.hidden=!next.retry;actions.hidden=!next.retry;
   mini.hidden=!next.mini;miniText.textContent=next.state==='buffering'?'Buffering…':next.state==='ready'?'Press Play stream':'Playback stalled';miniRetry.hidden=!next.retry;miniGag.textContent=next.state==='stalled'?next.gag:'';miniGag.hidden=!miniGag.textContent;
   placeholder.setAttribute('aria-busy',String(next.busy));
   // Reuse the existing status region below the player; avoid duplicate spoken announcements.
   const unavailable=['idle','preparing','stopped','error'].includes(next.state)||next.state==='buffering'&&video.readyState<1;
   $('live-toggle').disabled=unavailable;$('live-edge').disabled=unavailable;$('live-pip').disabled=unavailable;
   clearTimeout(slowTimer);
   if(next.busy)slowTimer=setTimeout(()=>{if(state===next.state){hint.textContent='Still connecting. If it does not start, TaoHub will show a retry option.';gag.textContent=root.TaoGags?.line('slow')||next.gag;}},12000);
  }
  const celebration=make('aside','tao-surprise');celebration.hidden=true;celebration.setAttribute('role','status');celebration.setAttribute('aria-live','polite');
  const visitor=art();visitor.dataset.mood='happy';const greeting=make('div','tao-surprise-copy');greeting.append(make('p','tao-surprise-kicker','A LITTLE VISITOR'),make('strong','','Hu Tao was here.'),make('p','tao-rhyme','大丘丘病了，二丘丘瞧……'));
  const close=make('button','icon-button','×');close.type='button';close.setAttribute('aria-label','Dismiss ghost');
  celebration.append(visitor,greeting,close);document.body.append(celebration);
  let taps=0,lastTap=0,dismissTimer;
  function dismiss(){clearTimeout(dismissTimer);celebration.hidden=true;}
  function schedule(){clearTimeout(dismissTimer);dismissTimer=setTimeout(dismiss,7000);}
  close.onclick=dismiss;celebration.addEventListener('pointerenter',()=>clearTimeout(dismissTimer));celebration.addEventListener('pointerleave',schedule);celebration.addEventListener('focusin',()=>clearTimeout(dismissTimer));celebration.addEventListener('focusout',schedule);
  $('tao-version').onclick=()=>{
   const now=Date.now();if(now-lastTap>8000)taps=0;lastTap=now;taps++;
   if(taps<7)return;taps=0;context.summon();celebration.hidden=false;schedule();
  };
  render();
  return {setState(value,reason='',status=0){state=STATES.includes(value)?value:'idle';detail=reason;errorStatus=status;render();}};
 }
 const api={view,create,artwork:ART};
 if(typeof module==='object'&&module.exports)module.exports=api;else root.TaoGhost=api;
})(typeof window==='undefined'?globalThis:window);
