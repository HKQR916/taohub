'use strict';
window.TaoI18n=(()=>{
 const supported=['en','zh-Hant','ja'],root=document.documentElement;
 const stored=()=>{try{return localStorage.getItem('taohub-interface-language')||'default';}catch{return 'default';}};
 function resolve(policy,preference='default'){
  return supported.includes(policy.all_users)?policy.all_users:supported.includes(preference)?preference:supported.includes(policy.global_default)?policy.global_default:'en';
 }
 let policy={global_default:root.lang||'en',all_users:root.dataset.languageForced||'default'},account=root.dataset.languageAccount==='1';
 let preference=account?(root.dataset.languagePreference||'default'):stored();
 let language=resolve(policy,preference),state=null,editRevision=null;
 root.lang=language;
 function t(source){return window.TaoMessages?.[source]?.[language]??source;}
 function apply(scope=document){
  for(const el of scope.querySelectorAll('[data-i18n]'))el.textContent=t(el.dataset.i18n);
  for(const [attribute,key] of [['placeholder','i18nPlaceholder'],['aria-label','i18nAriaLabel'],['title','i18nTitle']])
   for(const el of scope.querySelectorAll('[data-'+key.replace(/[A-Z]/g,c=>'-'+c.toLowerCase())+']'))el.setAttribute(attribute,t(el.dataset[key]));
 }
 async function request(path,body){
  const r=await fetch(path,body===undefined?{cache:'no-store'}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  const data=await r.json();if(!r.ok)throw new Error(t(data.error||'Request failed.'));return data;
 }
 function refreshControls(){
  for(const el of document.querySelectorAll('[data-language-picker]')){el.value=supported.includes(policy.all_users)?policy.all_users:preference;el.disabled=supported.includes(policy.all_users);}
  const message=document.getElementById('language-enforced');if(message)message.textContent=supported.includes(policy.all_users)?t('Your administrator has set the language for all users.'):'';
 }
 async function load(){
  const login=document.body?.classList.contains('login-body');
  const data=await request(login?'/api/interface-language/public':'/api/interface-language');
  state=data;policy=data;account=!!data.account;
  preference=account?data.preference:stored();refreshControls();
  return data;
 }
 async function reload(){
  try{await window.HarbourAccess?.beforeInterfaceReload?.();}finally{location.reload();}
 }
 async function choose(value){
  if(!['default',...supported].includes(value)||supported.includes(policy.all_users))return;
  try{
   if(account)await request('/api/interface-language',{language:value});
   else localStorage.setItem('taohub-interface-language',value);
   await reload();
  }catch(error){const el=document.getElementById('language-message')||document.getElementById('login-message');if(el)el.textContent=error.message;refreshControls();}
 }
 async function init(){
  apply();refreshControls();
  document.querySelectorAll('[data-language-picker]').forEach(el=>el.addEventListener('change',()=>choose(el.value)));
  if(location.pathname==='/offline.html')return;
  try{await load();const current=resolve(policy,preference);if(current!==language){await reload();return;}}catch{/* Static UI remains usable when policy cannot be refreshed. */}
  const dialog=document.getElementById('language-dialog'),open=document.getElementById('open-interface-language');
  if(open)open.onclick=async()=>{
   window.closeNavigation?.();document.getElementById('language-message').textContent='';
   try{
    await load();editRevision=state.revision;document.getElementById('language-policy-fields').hidden=!state.can_edit;
    for(const [id,key] of [['language-global','global_default'],['language-new','new_user_default'],['language-all','all_users']])document.getElementById(id).value=state[key];
    dialog.showModal();
   }catch(error){document.getElementById('language-message').textContent=error.message;dialog.showModal();}
  };
  const close=document.getElementById('close-language');if(close)close.onclick=()=>dialog.close();
  const form=document.getElementById('language-form');if(form)form.onsubmit=async event=>{
   event.preventDefault();if(!state?.can_edit)return;
   const button=document.getElementById('save-language-policy');button.disabled=true;
   try{
    await request('/api/interface-language/policy',{revision:editRevision,global_default:document.getElementById('language-global').value,new_user_default:document.getElementById('language-new').value,all_users:document.getElementById('language-all').value});
    await reload();
   }catch(error){document.getElementById('language-message').textContent=error.message;}
   finally{button.disabled=false;}
  };
  async function sync(){if(document.hidden)return;try{await load();if(resolve(policy,preference)!==language)await reload();}catch{}}
  setInterval(sync,30000);addEventListener('focus',sync);
 }
 document.addEventListener('DOMContentLoaded',init,{once:true});
 return {t,apply,resolve,get language(){return language;}};
})();
