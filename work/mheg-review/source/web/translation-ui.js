'use strict';
var taoText = value => globalThis.TaoI18n?.t(value) ?? value;
(function(root){
 function preview(layout,language,source='ja'){
  const japanese=source==='en'?{kind:taoText('English'),text:"Let's watch TV together tonight."}:source==='auto'?{kind:taoText('Original subtitles'),text:'Original captions · Auto detect'}:{kind:taoText('Japanese'),text:'今夜も一緒にテレビを見ましょう。'};
  const chinese={kind:language==='yue'?taoText('Cantonese'):language==='zh-Hans'?taoText('Simplified Chinese'):taoText('Traditional Chinese'),text:language==='yue'?'今晚一齊睇電視啦。':language==='zh-Hans'?'今晚一起看电视。':'今晚一起看電視。'};
  return layout==='zh-ja'?[chinese,japanese]:[japanese,chinese];
 }
 function notice(info,subtitle,choice){
  const cc=info?.subtitles?.some(t=>['eia_608','cea_708'].includes(t.codec));
  if(cc){
   if(subtitle==='off')return taoText('Subtitles are off. Translation does not enable them.');
   if(choice==='off')return taoText('ATSC translation is off. Original English closed captions remain available.');
   return taoText('Bilingual uses the enabled server translation settings; the source language is detected from the subtitle track. Original captions remain visible if translation is late or unavailable.');
  }
  if(info?.audio_only)return taoText('Translation is for ARIB captions; radio playback is unchanged.');
  if(!info?.subtitles?.some(t=>t.codec==='arib_caption'))return taoText('ARIB translation: no ARIB caption track detected on this channel.');
  if(subtitle==='off')return taoText('Subtitles are off. Translation does not enable them.');
  if(choice==='off')return taoText('Translation is off for this channel. Original Japanese captions remain available.');
  return taoText('Bilingual ARIB captions require enabled server translation settings. Japanese remains visible when translation is late or unavailable. Changing this option reconnects playback.');
 }
 function create({api,closeNavigation,sourceLanguage=()=> 'auto'}){
  const $=id=>document.getElementById(id),dialog=$('translation-dialog');
  let state=null;
  const fields={provider:'translation-provider',endpoint:'translation-endpoint',model:'translation-model',target_language:'translation-language',layout:'translation-layout',default_mode:'translation-default-mode',font:'translation-font',size:'translation-size',background_opacity:'translation-background-opacity',position_x:'translation-position-x',position_y:'translation-position-y'};
  function drawPreview(){
   const sample=$('translation-preview-lines');sample.replaceChildren();
   const style=window.TaoCaptions.aribStyle({font:$('translation-font').value,size:Number($('translation-size').value),background_opacity:Number($('translation-background-opacity').value),position_x:Number($('translation-position-x').value),position_y:Number($('translation-position-y').value)});
   for(const key of ['background-opacity','position-x','position-y'])$('translation-'+key+'-value').textContent=$('translation-'+key).value+'%';
   for(const line of preview($('translation-layout').value,$('translation-language').value,sourceLanguage())){
    const row=document.createElement('p');row.textContent=line.text;row.lang=line.kind===taoText('Japanese')?'ja':line.kind===taoText('English')?'en':line.kind===taoText('Original subtitles')?'und':$('translation-language').value;row.setAttribute('aria-label',line.kind+': '+line.text);row.style.backgroundColor=style.background;row.className=[taoText('Japanese'),taoText('English'),taoText('Original subtitles')].includes(line.kind)?'preview-original':'preview-translation';if(![taoText('Japanese'),taoText('English'),taoText('Original subtitles')].includes(line.kind)){row.style.fontFamily=style.font;row.style.fontSize=(18*style.size/100)+'px';}sample.append(row);
   }
   window.TaoCaptions.placeArib(sample,style);
  }
  function render(data){
   state=data;
   for(const [key,id] of Object.entries(fields))$(id).value=data.settings[key]??'';
   $('translation-api-key').value='';$('translation-api-key').disabled=false;$('translation-clear-key').checked=false;
   $('translation-api-key').placeholder=data.has_api_key?taoText('Saved key · Leave blank to keep'):taoText('Optional · Saved only');
   $('translation-clear-key').disabled=!data.has_api_key;
   $('translation-access-id').value='';
   $('translation-access-id').placeholder=data.has_access_key_id?taoText('Saved ID · Leave blank to keep'):taoText('Alibaba AccessKey ID');
   $('translation-enabled').checked=!!data.settings.enabled;
   $('translation-limit').value=data.settings.monthly_limit??900000;
   $('translation-timeout').value=data.settings.timeout_seconds??3;
   serviceFields();
   $('translation-private-fields').hidden=!data.can_edit;
   $('translation-fields').disabled=!data.can_edit;
   $('save-translation').hidden=!data.can_edit;$('save-translation').disabled=!data.can_edit;
   $('translation-scope').textContent=taoText('Server-wide · Shared across devices · ')+(data.can_edit?taoText('Administrator settings'):'Read-only');
   $('translation-status').textContent=data.message+(data.usage?taoText(' Usage reserved this month: ')+data.usage.characters.toLocaleString()+taoText(' characters / ')+data.usage.requests.toLocaleString()+taoText(' requests.'):'')+(data.diagnostics?.last_error?taoText(' Last error: ')+data.diagnostics.last_error:'')+(data.diagnostics?.last_latency_ms!=null?taoText(' Last successful response: ')+data.diagnostics.last_latency_ms+' ms.':'');
   drawPreview();
  }
  function serviceFields(changed=false){
   const provider=$('translation-provider').value,ali=provider==='aliyun',qwen=provider==='qwen_mt';
   $('translation-aliyun-fields').hidden=!ali;$('translation-generic-fields').hidden=ali;$('translation-qwen-help').hidden=!qwen;
   const label=qwen?'Qwen-MT endpoint · China (Beijing)':'Service endpoint · Saved for later';$('translation-endpoint-label').setAttribute('data-i18n',label);$('translation-endpoint-label').textContent=taoText(label);
   if(changed){
    $('translation-api-key').value='';$('translation-access-id').value='';$('translation-clear-key').checked=false;$('translation-api-key').disabled=false;
    if(qwen){$('translation-endpoint').value=state?.settings.provider==='qwen_mt'?state.settings.endpoint:'https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions';$('translation-model').value=state?.settings.provider==='qwen_mt'?state.settings.model:'qwen-mt-flash';}
   }
   const same=state?.settings.provider===provider,keyPlaceholder=same&&state?.has_api_key?'Saved key · Leave blank to keep':qwen?'China DashScope API key':'Optional · Saved only';$('translation-api-key').setAttribute('data-i18n-placeholder',keyPlaceholder);$('translation-api-key').placeholder=taoText(keyPlaceholder);
  }
  $('translation-provider').onchange=()=>serviceFields(true);
  async function open(){
   closeNavigation();dialog.showModal();
   $('translation-fields').disabled=true;$('save-translation').disabled=true;
   $('save-translation').hidden=true;$('translation-private-fields').hidden=true;
   $('translation-api-key').value='';$('translation-message').textContent=taoText('Loading saved setup…');
   try{render(await api('/api/subtitle-translation'));$('translation-message').textContent=taoText('Saving does not call the translation API. Enable translation, save and reconnect a captioned channel to start.');}
   catch(e){$('translation-message').textContent=taoText('Could not load translation setup: ')+e.message;}
  }
  $('open-subtitle-translation').onclick=$('watch-subtitle-translation').onclick=open;
  $('close-translation').onclick=$('cancel-translation').onclick=()=>dialog.close();
  dialog.addEventListener('close',()=>{$('translation-api-key').value='';$('translation-access-id').value='';});
  $('translation-layout').onchange=$('translation-language').onchange=$('translation-font').onchange=$('translation-size').onchange=drawPreview;
  for(const key of ['background-opacity','position-x','position-y'])$('translation-'+key).oninput=drawPreview;
  $('translation-reset-position').onclick=async()=>{
   if(!state?.can_edit)return;const previous=state;
   $('translation-fields').disabled=true;$('save-translation').disabled=true;
   try{state=await api('/api/subtitle-translation',{revision:state.revision,settings:{...state.settings,position_x:50,position_y:5,api_key:'',access_key_id:''}});
    $('translation-position-x').value='50';$('translation-position-y').value='5';drawPreview();$('translation-message').textContent=taoText('Default subtitle position restored.');
   }catch(error){state=previous;$('translation-message').textContent=error.message;}
   finally{$('translation-fields').disabled=!state?.can_edit;$('save-translation').disabled=!state?.can_edit;}
  };
  $('translation-clear-key').onchange=()=>{$('translation-api-key').disabled=$('translation-clear-key').checked;};
  $('translation-form').onsubmit=async event=>{
   event.preventDefault();if(!state?.can_edit)return;
   const settings={};for(const [key,id] of Object.entries(fields))settings[key]=$(id).value;
   for(const key of ['size','background_opacity','position_x','position_y'])settings[key]=Number(settings[key]);
   settings.api_key=$('translation-clear-key').checked?'':$('translation-api-key').value;
   settings.clear_api_key=$('translation-clear-key').checked;
   settings.access_key_id=$('translation-access-id').value;
   settings.enabled=$('translation-enabled').checked;
   settings.monthly_limit=Number($('translation-limit').value);
   settings.timeout_seconds=Number($('translation-timeout').value);
   $('translation-fields').disabled=true;$('save-translation').disabled=true;
   $('translation-message').textContent=taoText('Saving setup…');
   try{render(await api('/api/subtitle-translation',{revision:state.revision,settings}));$('translation-message').textContent=taoText('Settings saved across devices. Reconnect playback to apply.');}
   catch(e){$('translation-message').textContent=e.message;}
   finally{$('translation-fields').disabled=!state?.can_edit;$('save-translation').disabled=!state?.can_edit;$('translation-api-key').disabled=$('translation-clear-key').checked;}
  };
  drawPreview();
  return {open};
 }
 const api={preview,notice,create};
 if(typeof module==='object'&&module.exports)module.exports=api;
 else root.TaoTranslation=api;
})(typeof window==='object'?window:globalThis);
