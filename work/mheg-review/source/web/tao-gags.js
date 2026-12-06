/* Original fan-written lines. Decoration never replaces a playback diagnostic. */
(function(root){
 'use strict';
 const lines={
  welcome:'歡迎光臨！今日睇咩？放心，今次真係電視服務。',
  slow:'堂主親自去拉訊號了，先別急著送走它。',
  buffering:'這串流一停一走的，比七七還難找。',
  reconnected:'哎呀，救返喇！張單先唔開住。',
  no_programme:'天機不可洩漏……其實係節目表未更新。',
  favourite:'記低你喇，下次記得再嚟幫襯！',
  hidden:'暫時封存，未到出場吉時。',
  switch:'送走上一位，迎接下一台！',
  hevc:'同樣精彩，精打細算。堂主識做生意㗎。',
  sixty:'每秒六十幀，堂主隻蝶都飛得順啲。',
  full:'本堂今日座無虛席，請先關閉另一個播放器。',
  goodbye:'慢走呀～下次再嚟！唔使急，真係唔使急。',
  bitrate:'流量有價，往生無……等等，呢句唔適合放喺設定頁。',
  radio_title:'往生堂之聲——陰晴圓缺，照常廣播。',
  radio_paused:'堂主飲啖茶，咪走開。',
  radio_muted:'噓——客卿又開始講古了。',
  radio_night:'夜深了，仲未瞓？堂主陪你聽多一首。'
 };
 const radioLines=['只收電波，不收靈魂。','這個頻道沒有畫面，請自行想像堂主正在搖頭晃腦。','聽眾朋友，收到請回應。敲三下棺……咳，敲三下桌子就好。'];
 function line(key){return lines[key]||'';}
 function hongKongHour(date=new Date()){
  return Number(new Intl.DateTimeFormat('en-GB',{timeZone:'Asia/Hong_Kong',hour:'2-digit',hourCycle:'h23'}).format(date));
 }
 function radioCue(){return '堂主陪你聽多陣';}
 function taps(required=7,gap=8000){
  let count=0,last=null;
  return now=>{if(last===null||now-last>gap||now<last)count=0;last=now;count++;if(count<required)return false;count=0;return true;};
 }
 function recovery(){
  let pending=null;
  return {start(token,reason){pending=reason==='reconnect'?token:null;},played(token){if(pending===null||token!==pending)return '';pending=null;return line('reconnected');},cancel(){pending=null;}};
 }
 function create(context){
  const $=id=>document.getElementById(id),stage=document.querySelector('.player-stage'),shell=document.querySelector('.player-shell'),video=$('video');
  const toast=document.createElement('aside');toast.id='tao-gag-toast';toast.className='tao-gag-toast';toast.hidden=true;toast.setAttribute('role','status');toast.setAttribute('aria-live','polite');
  const kicker=document.createElement('span');kicker.className='tao-gag-kicker';kicker.textContent='A WORD FROM THE DIRECTOR';
  const copy=document.createElement('p');copy.lang='zh-Hant';
  const close=document.createElement('button');close.className='icon-button';close.type='button';close.textContent='×';close.setAttribute('aria-label','Dismiss director message');
  toast.append(kicker,copy,close);document.body.append(toast);
  let timer;
  function place(){const target=shell.classList.contains('fullscreen-active')?stage:document.body;if(toast.parentElement!==target)target.append(toast);}
  function dismiss(){clearTimeout(timer);toast.hidden=true;}
  function schedule(){clearTimeout(timer);timer=setTimeout(dismiss,6500);}
  function sayText(value){if(!value)return;copy.textContent=value;place();toast.hidden=false;schedule();}
  function say(key){sayText(line(key));}
  close.onclick=dismiss;toast.addEventListener('pointerenter',()=>clearTimeout(timer));toast.addEventListener('pointerleave',schedule);toast.addEventListener('focusin',()=>clearTimeout(timer));toast.addEventListener('focusout',schedule);
  new MutationObserver(()=>{if(!toast.hidden)place();}).observe(shell,{attributes:true,attributeFilter:['class']});
  const secret=taps();$('bitrate-secret').onclick=()=>{if(secret(Date.now()))say('bitrate');};
  $('open-about').onclick=()=>{context.closeMenu();dismiss();$('about-dialog').showModal();};
  $('close-about').onclick=()=>{$('about-dialog').close();$('menu-toggle').focus({preventScroll:true});};
  $('about-ghost').innerHTML=root.TaoGhost?.artwork||'';
  function radio(){
   if(!context.audioOnly())return;
   document.getElementById('radio-title').textContent='廣播電台';
   document.querySelector('.radio-gag').textContent=radioCue();
   document.querySelector('.radio-whisper').textContent='';
  }
  for(const event of ['playing','pause','volumechange','loadedmetadata'])video.addEventListener(event,radio);
  return {say,sayText,dismiss,radio};
 }
 const api={line,hongKongHour,radioCue,taps,recovery,create};
 if(typeof module==='object'&&module.exports)module.exports=api;else root.TaoGags=api;
})(typeof window==='undefined'?globalThis:window);
