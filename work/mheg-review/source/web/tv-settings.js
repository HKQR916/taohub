'use strict';
window.TaoTVSettings={init({api,closeNavigation}){
 const options={position:['broadcast','bottom'],font:['monospace','sans-serif','serif'],size:[75,100,125,150,200],foreground:['broadcast','white','black','yellow','green','cyan','blue','magenta','red'],background:['black','transparent','white','yellow','green','cyan','blue','magenta','red'],opacity:[0,25,50,75,100],edge:['none','shadow','outline']};
 const names={position:'Position',font:'Font',size:'Text size (%)',foreground:'Text colour',background:'Background colour',opacity:'Background opacity (%)',edge:'Text edge'};
 const dialog=document.createElement('dialog');dialog.id='cc-settings-dialog';
 const form=document.createElement('form'),title=document.createElement('h2'),scope=document.createElement('p'),fields=document.createElement('fieldset'),note=document.createElement('p'),message=document.createElement('p'),actions=document.createElement('div'),save=document.createElement('button'),close=document.createElement('button'),preview=document.createElement('div');
 title.textContent='Closed captions · CEA-608 / CEA-708';scope.className=note.className='muted';fields.className='tv-settings-fields';actions.className='form-actions';preview.className='cc-preview';
 note.textContent='Background opacity: 0% is transparent, 100% is solid; internal word spaces share the same background. Shared by every account and device. Broadcast position follows caption rows and anchors; Bottom centres the text. ARIB and DVB subtitles are unchanged. Native video full screen may use the device’s caption appearance preferences.';
 let state=null;const inputs={};
 for(const [key,values] of Object.entries(options)){
  const label=document.createElement('label'),select=document.createElement(key==='opacity'?'input':'select');label.textContent=names[key];
  select.id='cc-setting-'+key;
  if(key==='opacity'){select.type='range';select.min='0';select.max='100';select.step='1';select.setAttribute('aria-label','Background opacity (%)');}
  else for(const value of values)select.add(new Option(({broadcast:'Follow broadcast',bottom:'Bottom centre',monospace:'Monospaced', 'sans-serif':'Sans serif',serif:'Serif',transparent:'Off · Transparent',shadow:'Drop shadow',outline:'Outline',none:'None'})[value]||String(value),String(value)));
  inputs[key]=select;label.append(select);fields.append(label);select.onchange=draw;
 }
 const values=()=>Object.fromEntries(Object.entries(inputs).map(([k,el])=>[k,['size','opacity'].includes(k)?Number(el.value):el.value]));
 function draw(){const s=values();inputs.opacity.title=s.opacity+'%';inputs.opacity.setAttribute('aria-valuetext',s.opacity+'%');preview.textContent='CLOSED  CAPTIONS · 字幕 · '+s.opacity+'%';preview.style.fontFamily=s.font;preview.style.fontSize=18*s.size/100+'px';preview.style.color=s.foreground==='broadcast'?'white':s.foreground;preview.style.backgroundColor=window.TaoCaptions.ccStyle(s).background;preview.style.textShadow=s.edge==='none'?'none':s.edge==='outline'?'1px 0 #000,-1px 0 #000,0 1px #000,0 -1px #000':'0 2px 3px #000';}
 save.textContent='Save global CC settings';save.className='primary';close.textContent='Close';close.type='button';close.className='subtle';close.onclick=()=>dialog.close();actions.append(close,save);
 form.append(title,scope,fields,preview,note,message,actions);dialog.append(form);document.body.append(dialog);
 document.getElementById('open-cc-settings').onclick=async()=>{
  closeNavigation();dialog.showModal();fields.disabled=true;save.disabled=true;message.textContent='Loading…';
  try{state=await api('/api/cc-settings');for(const [key,el] of Object.entries(inputs))el.value=state.settings[key];scope.textContent='Server-wide · '+(state.can_edit?'Administrator settings':'Read-only');fields.disabled=!state.can_edit;save.disabled=!state.can_edit;draw();message.textContent='';}
  catch(error){message.textContent=error.message;}
 };
 form.onsubmit=async event=>{event.preventDefault();if(!state?.can_edit)return;fields.disabled=true;save.disabled=true;
  try{state=await api('/api/cc-settings',{revision:state.revision,settings:values()});message.textContent='Saved. Active captions update automatically.';}
  catch(error){message.textContent=error.message;}
  finally{fields.disabled=!state?.can_edit;save.disabled=!state?.can_edit;}
 };
}};
