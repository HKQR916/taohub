/* Each browser tab selects one source; upstream credentials stay server-side. */
'use strict';
window.TaoServers=(()=>{
 let active='default',identity=null,state=null,ready=false,hasTabSelection=false;
 try{const v=sessionStorage.getItem('taohub-tvh-current');if(/^(default|[a-f0-9]{32})$/.test(v||'')){active=v;hasTabSelection=true;}}catch{}
 const t=v=>window.TaoI18n?.t(v)??v;
 const url=path=>{const p=path.split('?')[0];const global=p==='/api/me'||p==='/api/login'||p==='/api/logout'||p==='/api/access'||p==='/api/tvh-servers'||p==='/api/subtitle-translation'||p.startsWith('/api/interface-');return active==='default'||global||path.startsWith('/tvh/')||!path.startsWith('/')?path:'/tvh/'+active+path;};
 const key=name=>active==='default'?name:name+':tvh:'+active;
 const picker=document.createElement('select');picker.id='tvh-server-picker';picker.setAttribute('aria-label','TVH server');picker.title='TVH server';
 const manage=document.createElement('button');manage.type='button';manage.id='manage-tvh-servers';manage.className='subtle';manage.textContent='TVH servers';manage.hidden=true;
 const rename=document.createElement('button');rename.type='button';rename.id='rename-tvh-server';rename.className='subtle';rename.textContent='Rename server';rename.hidden=true;
 const holder=document.createElement('div');holder.className='tvh-server-switch';const label=document.createElement('label');label.className='nav-label';label.htmlFor=picker.id;label.textContent='TVH SERVER';holder.append(label,picker,rename,manage);
 const renameDialog=document.createElement('dialog');renameDialog.id='tvh-rename-dialog';renameDialog.setAttribute('aria-labelledby','tvh-rename-title');
 const renameForm=document.createElement('form'),renameTitle=document.createElement('h2'),renameLabel=document.createElement('label'),renameInput=document.createElement('input'),renameSave=document.createElement('button'),renameCancel=document.createElement('button'),renameStatus=document.createElement('p');
 renameTitle.id='tvh-rename-title';renameTitle.textContent='Rename TVH server';renameInput.id='tvh-display-name';renameInput.maxLength=80;renameInput.required=true;renameLabel.htmlFor=renameInput.id;renameLabel.textContent='Display name';renameLabel.append(renameInput);renameSave.textContent='Save name';renameCancel.textContent='Cancel';renameCancel.type='button';renameCancel.onclick=()=>renameDialog.close();renameStatus.setAttribute('role','status');renameForm.append(renameTitle,renameLabel,renameStatus,renameSave,renameCancel);renameDialog.append(renameForm);
 const dialog=document.createElement('dialog');dialog.id='tvh-servers-dialog';dialog.setAttribute('aria-label','TVH servers');
 const heading=document.createElement('h2');heading.textContent='TVH servers';const close=document.createElement('button');close.textContent='Close';close.type='button';close.onclick=()=>{dialog.close();secret.value='';};
 const message=document.createElement('p'),list=document.createElement('div'),form=document.createElement('form'),name=document.createElement('input'),address=document.createElement('input'),username=document.createElement('input'),secret=document.createElement('input'),save=document.createElement('button'),fresh=document.createElement('button'),permissions=document.createElement('fieldset'),permissionSave=document.createElement('button');
 name.maxLength=80;address.type='url';address.maxLength=2048;username.maxLength=256;secret.type='password';secret.maxLength=1024;secret.autocomplete='new-password';let editing=null;
 for(const [text,input] of [['Name',name],['Tvheadend URL',address],['Username',username],['Password · Blank keeps saved password',secret]]){const l=document.createElement('label');l.textContent=text;l.append(input);form.append(l);}
 save.textContent='Add TVH server';fresh.textContent='New server';fresh.type='button';form.append(save,fresh);fresh.onclick=()=>edit();
 const note=document.createElement('p');note.textContent='Only the selected server’s channels are shown. Switching stops your current player. New servers are visible to administrators until access is assigned. Existing channel restrictions still apply.';
 permissionSave.textContent='Save server access';permissionSave.type='button';dialog.append(heading,note,list,form,permissions,permissionSave,message,close);
 async function request(body){const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),8000);try{const response=await fetch('/api/tvh-servers',{...(body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{cache:'no-store'}),signal:controller.signal});const raw=await response.text();if(response.status===401){location.href='/login';throw Error(t('Sign in to TaoHub.'));}let data=null;if(raw){try{data=JSON.parse(raw);}catch{data=null;}}if(!response.ok)throw Error(data?.error||t('Unable to load TVH servers.'));if(data===null||typeof data!=='object')throw Error(t('The server returned an unexpected non-JSON response. Please refresh and try again.'));return data;}finally{clearTimeout(timer);}}
 function selectionKey(){return 'taohub-tvh-selection:'+(identity?.username||'-guest');}
 function remember(id){try{sessionStorage.setItem('taohub-tvh-current',id);localStorage.setItem(selectionKey(),id);}catch{}}
 async function choose(id){if(!state?.servers.some(s=>s.id===id)||id===active)return;picker.disabled=true;try{await window.HarbourAccess?.beforeInterfaceReload?.();}catch{}remember(id);location.reload();}
 picker.onchange=()=>choose(picker.value);
 function renderPicker(){picker.replaceChildren();for(const s of state.servers)picker.add(new Option(s.name,s.id));picker.value=active;picker.disabled=!state.servers.length;manage.hidden=!state.can_edit;rename.hidden=!state.can_edit;rename.disabled=!state.servers.some(s=>s.id===active);}
 function edit(row=null){editing=row?.id||null;name.value=row?.name||'';address.value=row?.url||'';username.value=row?.username||'';secret.value='';save.textContent=editing?'Save server':'Add TVH server';}
 function draw(){
  renderPicker();list.replaceChildren();permissions.replaceChildren();
  for(const row of state.all_servers||[]){const box=document.createElement('div');box.className='tvh-profile-row';const button=document.createElement('button');button.textContent=row.name;button.type='button';button.onclick=()=>edit(row);box.append(button);
   if(row.id!=='default'){const remove=document.createElement('button');remove.type='button';remove.textContent='Remove';remove.onclick=async()=>{try{state=await request({revision:state.revision,action:'remove',id:row.id});edit();draw();if(!state.servers.some(s=>s.id===active))await ensureSelection();}catch(e){message.textContent=e.message;}};box.append(remove);}list.append(box);
  }
  const legend=document.createElement('legend');legend.textContent='TVH server access';permissions.append(legend);
  const rows=[{username:'',label:'Guests'},...(state.users||[]).map(u=>({...u,label:u.username+' · '+u.role}))];
  for(const user of rows){const group=document.createElement('fieldset');group.dataset.user=user.username;const title=document.createElement('legend');title.textContent=user.label;group.append(title);
   const allowed=user.username?(Object.hasOwn(state.grants,user.username)?state.grants[user.username]:user.role==='admin'?state.all_servers.map(s=>s.id):['default']):state.guest_servers;
   for(const server of state.all_servers){const label=document.createElement('label'),input=document.createElement('input');input.type='checkbox';input.value=server.id;input.checked=allowed.includes(server.id);label.append(input,document.createTextNode(server.name));group.append(label);}permissions.append(group);
  }
 }
 async function ensureSelection(){if(state.servers.some(s=>s.id===active))return true;const next=state.servers[0]?.id;if(!next){picker.disabled=true;message.textContent='No TVH servers are assigned to this account.';return false;}try{await window.HarbourAccess?.beforeInterfaceReload?.();}catch{}remember(next);location.reload();return false;}
 form.onsubmit=async event=>{event.preventDefault();save.disabled=true;try{state=await request({revision:state.revision,action:editing?'update':'add',...(editing?{id:editing}:{}),name:name.value,url:address.value,username:username.value,password:secret.value});secret.value='';edit();draw();message.textContent='Server saved. Choose it in the TVH selector to view its channels.';}catch(e){secret.value='';message.textContent=e.message;}finally{save.disabled=false;}};
 permissionSave.onclick=async()=>{permissionSave.disabled=true;try{const grants={};let guest_servers=[];for(const row of permissions.querySelectorAll('[data-user]')){const ids=[...row.querySelectorAll('input:checked')].map(i=>i.value);if(row.dataset.user)grants[row.dataset.user]=ids;else guest_servers=ids;}
  state=await request({revision:state.revision,action:'permissions',grants,guest_servers});draw();message.textContent='Server access saved. Revoked playback sessions are stopped.';await ensureSelection();
 }catch(e){message.textContent=e.message;}finally{permissionSave.disabled=false;}};
 rename.onclick=async()=>{window.closeNavigation?.();renameStatus.textContent='';renameSave.disabled=true;renameInput.value=state.servers.find(s=>s.id===active)?.name||'';renameDialog.showModal();try{state=await request();renderPicker();const row=state.servers.find(s=>s.id===active);if(!state.can_edit||!row)throw Error('This server can no longer be renamed.');renameInput.value=row.name;if(renameDialog.open){renameInput.focus();renameInput.select();}renameSave.disabled=false;}catch(e){renameStatus.textContent=e.message;}};
 renameForm.onsubmit=async event=>{event.preventDefault();if(renameSave.disabled)return;renameSave.disabled=true;try{state=await request({revision:state.revision,action:'rename',id:active,name:renameInput.value});renderPicker();renameDialog.close();}catch(e){renameStatus.textContent=e.message;}finally{renameSave.disabled=false;}};
 manage.onclick=async()=>{window.closeNavigation?.();try{state=await request();draw();edit();message.textContent='';dialog.showModal();}catch(e){message.textContent=e.message;}};
 dialog.addEventListener('close',()=>{secret.value='';});
 async function bootstrap(user){identity=user;try{state=await request();}catch(error){if(!ready){active='default';return true;}throw error;}
  if(!ready&&!hasTabSelection){let saved;try{saved=localStorage.getItem(selectionKey());}catch{}if(saved&&saved!==active&&state.servers.some(s=>s.id===saved)){remember(saved);location.reload();return false;}}
  ready=true;if(!holder.isConnected){const menu=document.getElementById('tvh-server-menu')||document.getElementById('sidebar');if(menu){menu.append(holder);menu.hidden=false;}document.body.append(dialog,renameDialog);}renderPicker();return ensureSelection();
 }
 setInterval(()=>{if(ready&&!document.hidden&&!dialog.open&&!renameDialog.open)request().then(async data=>{state=data;renderPicker();await ensureSelection();}).catch(()=>{});},30000);
 return {url,key,bootstrap,choose,get active(){return active;},get servers(){return state?.servers||[];}};
})();
