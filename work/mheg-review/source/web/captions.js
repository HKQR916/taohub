'use strict';
var taoText = value => globalThis.TaoI18n?.t(value) ?? value;
(function(root){
 function lines(event,layout,translated=true){
  const original=event.original??event.japanese;
  const values=layout==='zh-ja'?[event.chinese,original]:[original,event.chinese];
  // Translation mode: fold line breaks within each language, keeping the bilingual separator.
  return values.map(value=>translated?(value||'').replace(/\s*[\r\n\u2028\u2029]+\s*/g,' ').trim():(value||'').trim()).filter(Boolean);
 }
 function text(event,layout,translated=true){
  // Strip markup-like text: VTTCue parses a subset of HTML. Treat subtitles as text.
  return lines(event,layout,translated).join('\n').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
 }
 const palette={white:'#ffffff',black:'#000000',yellow:'#ffff00',green:'#00ff00',cyan:'#00ffff',blue:'#0000ff',magenta:'#ff00ff',red:'#ff0000'};
 function ccStyle(settings={}){
  const size=[75,100,125,150,200].includes(settings.size)?settings.size:100;
  const opacity=Number.isInteger(settings.opacity)&&settings.opacity>=0&&settings.opacity<=100?settings.opacity:100;
  const bg=palette[settings.background]||'#000000';
  return {size,font:['monospace','sans-serif','serif'].includes(settings.font)?settings.font:'monospace',foreground:palette[settings.foreground]||null,
   background:settings.background==='transparent'?'transparent':`rgba(${parseInt(bg.slice(1,3),16)},${parseInt(bg.slice(3,5),16)},${parseInt(bg.slice(5,7),16)},${opacity/100})`,
   shadow:settings.edge==='none'?'none':settings.edge==='outline'?'1px 0 #000,-1px 0 #000,0 1px #000,0 -1px #000':'0 2px 3px #000'};
 }
 const aribFonts={system:'sans-serif','noto-tc':'Tao-noto-tc-latin,Tao-noto-tc-cjk,Tao-noto-jp-kana,sans-serif','noto-jp':'Tao-noto-jp-latin,Tao-noto-jp-japanese,Tao-noto-jp-kana,sans-serif',wenkai:'Tao-wenkai-latin,Tao-wenkai-cjk,Tao-wenkai-kana,serif','sans-serif':'sans-serif',serif:'serif',monospace:'monospace'};
 function aribStyle(settings={}){
  const bounded=(key,fallback,max)=>Number.isInteger(settings[key])&&settings[key]>=0&&settings[key]<=max?settings[key]:fallback;
  const opacity=bounded('background_opacity',65,100);
  return {font:Object.hasOwn(aribFonts,settings.font)?aribFonts[settings.font]:aribFonts['noto-tc'],size:[50,75,100,125,150,200].includes(settings.size)?settings.size:100,
   background:`rgba(0,0,0,${opacity/100})`,opacity,x:bounded('position_x',50,100),y:bounded('position_y',5,80)};
 }
 function placeArib(element,style){
  Object.assign(element.style,{left:style.x+'%',right:'auto',transform:`translateX(-${style.x}%)`,bottom:style.y+'%'});
  const height=element.parentElement?.clientHeight,box=element.offsetHeight;
  if(height>0&&box>0)element.style.bottom=Math.max(0,Math.min(height*style.y/100,height-box))+'px';
 }
 function isSubtitle(track){return track.kind==='subtitles'||track.kind==='captions';}
 function translationY(event,settings={}){
  const bottom=(event.screen||[]).filter(row=>row.y>=70).map(row=>row.y);
  return bottom.length?Math.max(5,Math.min(...bottom)-8*ccStyle(settings).size/100):88;
 }
 function cueSpecs(event,data){
  if(data.translated!==true&&Array.isArray(event.screen)&&data.cc_settings?.position!=='bottom'){
   const cues=event.screen.map(row=>({text:row.text.replace(/ /g,'\u00a0'),x:row.x,y:row.y,width:row.width}));
   if(event.chinese)cues.push({text:event.chinese,x:5,y:translationY(event,data.cc_settings),width:90});
   return cues;
  }
  const appearance=data.translated===true?aribStyle(data.translation_style):null;
  return [{text:lines(event,data.layout,data.translated).join('\n'),x:appearance?.x??5,y:appearance?100-appearance.y:85,width:90,bottom:true,bilingual:!!appearance}];
 }
 function create({video,api,path,note,warning,overlay,mediaUrl,sourceLanguage='ja',translated=true}){
  const label=taoText(translated?'Bilingual':sourceLanguage==='en'?'English CC':'Original subtitles');
  const track=video._taoCaptionTrack?.label===label?video._taoCaptionTrack:(video._taoCaptionTrack=video.addTextTrack('subtitles',label,sourceLanguage));
  track.mode=overlay?'disabled':'showing';
  const entries=new Map();let stopped=false,busy=false,latest={events:[]},nativeSource=null,pendingSource=null,sourceVersion='',sourceRevision=0,renderVersion='';
  const mediaBase=mediaUrl?mediaUrl.slice(0,mediaUrl.lastIndexOf('/')+1):null;
  function nativeFile(data){
   if(!overlay||!mediaBase||!video.appendChild)return;
   const version=JSON.stringify([data.layout,data.events,data.cc_settings,data.translation_style]);if(version===sourceVersion)return;sourceVersion=version;
   pendingSource?.remove();const node=document.createElement('track');pendingSource=node;node.kind='subtitles';node.label=label+' (native)';node.srclang=sourceLanguage;
   node.onload=()=>{if(stopped||pendingSource!==node)return;nativeSource?.remove();nativeSource=node;pendingSource=null;mediaChanged();};
   node.onerror=()=>{if(pendingSource===node){pendingSource=null;node.remove();}};
   node.src=mediaBase+'captions.vtt?revision='+ ++sourceRevision;video.appendChild(node);node.track.mode='hidden';
  }
  function render(){
   if(!overlay)return;
   if(video._taoNativeFullscreen){overlay.hidden=true;renderVersion='';return;}
   let active=null;
   for(const event of latest.events||[])if(event.start<=video.currentTime&&video.currentTime<event.end)active=event;
   const bilingual=latest.translated??translated;
   const positioned=active&&!bilingual&&sourceLanguage==='en'&&Array.isArray(active.screen)&&latest.cc_settings?.position!=='bottom';
   const version=JSON.stringify([active,latest.cc_settings,latest.layout,latest.translated,latest.translation_style]);
   if(version===renderVersion)return;renderVersion=version;
   overlay.classList.toggle('cc-screen',!!positioned);
   overlay.classList.toggle('arib-stack',!!bilingual);
   if(bilingual)for(const key of ['font-family','font-size','color','background-color','text-shadow'])overlay.style.removeProperty?.(key);
   const style=ccStyle(latest.cc_settings);
   if(positioned){
    overlay.replaceChildren();
    for(const row of active.screen){
     const span=document.createElement('span');span.className='cc-run';for(const char of row.text){const glyph=document.createElement('span');glyph.textContent=char;span.appendChild(glyph);}
     Object.assign(span.style,{left:row.x+'%',top:row.y+'%',width:(row.width*style.size/100)+'%',gridTemplateColumns:`repeat(${Array.from(row.text).length},minmax(0,1fr))`,fontSize:(3.25*style.size/100)+'cqw',fontFamily:style.font,color:style.foreground||row.color,backgroundColor:style.background,textShadow:style.shadow,fontStyle:row.italic?'italic':'normal',textDecoration:row.underline?'underline':'none'});
     overlay.appendChild(span);
    }
    if(active.chinese){const line=document.createElement('span');line.className='cc-translation';line.textContent=active.chinese;Object.assign(line.style,{top:translationY(active,latest.cc_settings)+'%',bottom:'auto',backgroundColor:style.background,fontSize:(2.8*style.size/100)+'cqw',fontFamily:style.font,color:style.foreground||'#fff',textShadow:style.shadow});overlay.appendChild(line);}
    overlay.hidden=!active.screen.length&&!active.chinese;
   }else{
    const content=active?lines(active,latest.layout,latest.translated??translated).join('\n'):'';
    overlay.replaceChildren();overlay.hidden=!content;
    if(bilingual&&active){
     const original=active.original??active.japanese,appearance=aribStyle(latest.translation_style);
     const rows=[{value:original,translated:false},{value:active.chinese,translated:true}];if(latest.layout==='zh-ja')rows.reverse();
     for(const row of rows){const value=(row.value||'').replace(/\s*[\r\n\u2028\u2029]+\s*/g,' ').trim();if(!value)continue;
      const span=document.createElement('span');span.className=row.translated?'arib-translation':'arib-original';span.textContent=value;
      span.lang=row.translated?(latest.language||'zh-Hant'):sourceLanguage;
      if(!row.translated)span.style.fontFamily='Tao-noto-jp-latin,Tao-noto-jp-japanese,Tao-noto-jp-kana,sans-serif';
      span.style.backgroundColor=appearance.background;
      if(row.translated){span.style.fontFamily=appearance.font;span.style.fontSize=(appearance.size/100)+'em';}
      if(overlay.childNodes.length)overlay.appendChild(document.createTextNode('\n'));overlay.appendChild(span);
     }
     placeArib(overlay,appearance);
    }else overlay.textContent=content;
    if(sourceLanguage==='en'&&!bilingual)Object.assign(overlay.style,{fontFamily:style.font,color:style.foreground||'#fff',fontSize:(2.8*style.size/100)+'cqw',backgroundColor:style.background,textShadow:style.shadow});
   }

  }
  function mediaChanged(){
   const native=!!video._taoNativeFullscreen;
   let rendition=nativeSource?.track||null;
   for(const candidate of Array.from(video.textTracks||[]))if(!rendition&&candidate!==track&&isSubtitle(candidate)&&candidate.label===label)rendition=candidate;
   for(const candidate of Array.from(video.textTracks||[]))if(candidate!==track&&isSubtitle(candidate))candidate.mode=candidate===pendingSource?.track?'hidden':native&&candidate===rendition?'showing':'disabled';
   track.mode=native?(rendition?'disabled':'showing'):overlay?'disabled':'showing';
   render();
  }
  const mediaEvents=['loadedmetadata','playing','timeupdate','seeked','taofullscreenchange'];
  for(const event of mediaEvents)video.addEventListener?.(event,mediaChanged);
  video.textTracks?.addEventListener?.('addtrack',mediaChanged);
  const renderTimer=overlay?setInterval(render,100):null;
  const resizeObserver=overlay&&translated&&typeof ResizeObserver==='function'?new ResizeObserver(()=>placeArib(overlay,aribStyle(latest.translation_style))):null;
  if(resizeObserver){resizeObserver.observe(overlay);if(overlay.parentElement)resizeObserver.observe(overlay.parentElement);}
  function apply(data){
   latest=data;nativeFile(data);
   const now=video.currentTime;
   const expected=new Set();
   for(const event of data.events||[]){
    const specs=cueSpecs(event,{...data,translated:data.translated??translated});
    for(let i=0;i<specs.length;i++){
     const spec=specs[i],id=String(event.id)+':'+i,content=(spec.text||'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
     if(!content||event.end<=now-30||event.end<=event.start)continue;
     expected.add(id);const previous=entries.get(id),signature=JSON.stringify([content,event.start,event.end,spec]);
     if(previous?._signature===signature)continue;
     if(previous)track.removeCue(previous);
     const cue=new VTTCue(event.start,event.end,content);cue._signature=signature;
     cue.align=spec.bottom?'center':'start';cue.snapToLines=false;cue.line=spec.y;cue.position=spec.bilingual?spec.x:spec.bottom?50:spec.x;cue.positionAlign=spec.bilingual?'auto':spec.bottom?'center':'line-left';cue.lineAlign=spec.bilingual?'end':'start';cue.size=Math.max(1,Math.min(100-(spec.bilingual?0:spec.x),spec.width));cue.id=id;
     track.addCue(cue);entries.set(id,cue);
    }
   }
   for(const [id,cue] of entries)if(!expected.has(id)){track.removeCue(cue);entries.delete(id);}
   if(warning){warning.hidden=!data.error;warning.textContent=data.error||'';}
   if(note)note.textContent=data.error||taoText((data.translated??translated)?'Bilingual · Synchronized text captions · Source language detected from subtitle track':'Original subtitles · Translation off');
   mediaChanged();
  }
  async function poll(){
   if(stopped||busy)return;busy=true;
   try{const data=await api(path,undefined,5000);if(!stopped)apply(data);}
   catch{if(!stopped&&note)note.textContent=taoText('Caption connection interrupted. Reconnect playback if captions do not return.');}
   finally{busy=false;}
  }
  const timer=setInterval(poll,750);poll();
  return {apply,stop(){stopped=true;resizeObserver?.disconnect();nativeSource?.remove();pendingSource?.remove();clearInterval(timer);clearInterval(renderTimer);video.textTracks?.removeEventListener?.('addtrack',mediaChanged);for(const candidate of Array.from(video.textTracks||[]))if(isSubtitle(candidate))candidate.mode='disabled';for(const event of mediaEvents)video.removeEventListener?.(event,mediaChanged);if(overlay){overlay.hidden=true;overlay.textContent='';overlay.classList.remove('cc-screen','arib-stack');for(const key of ['font-family','color','font-size','background-color','text-shadow','left','right','bottom','transform'])overlay.style.removeProperty(key);}if(warning){warning.hidden=true;warning.textContent='';}track.mode='disabled';for(const cue of entries.values())track.removeCue(cue);entries.clear();}};
 }
 const api={text,create,ccStyle,cueSpecs,aribStyle,placeArib};if(typeof module==='object'&&module.exports)module.exports=api;else root.TaoCaptions=api;
})(typeof window==='object'?window:globalThis);
