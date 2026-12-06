'use strict';
var taoText = value => globalThis.TaoI18n?.t(value) ?? value;
window.TaoDataSettings=(()=>{
 const areas=[[1, "北海道（道東）", 363], [2, "北海道（道西）", 363], [3, "青森県", 1127], [4, "岩手県", 1492], [5, "宮城県", 1880], [6, "秋田県", 2758], [7, "山形県", 3660], [8, "福島県", 430], [9, "茨城県", 3177], [10, "栃木県", 3640], [11, "群馬県", 2443], [12, "埼玉県", 1611], [13, "千葉県", 455], [14, "東京都", 2732], [15, "神奈川県", 1388], [16, "新潟県", 1230], [17, "富山県", 1337], [18, "石川県", 1702], [19, "福井県", 2349], [20, "山梨県", 3402], [21, "長野県", 2514], [22, "岐阜県", 2661], [23, "静岡県", 2650], [24, "愛知県", 2406], [25, "三重県", 732], [26, "滋賀県", 3300], [27, "京都府", 1434], [28, "大阪府", 3250], [29, "兵庫県", 1652], [30, "奈良県", 2707], [31, "和歌山県", 918], [32, "鳥取県", 3363], [33, "島根県", 795], [34, "岡山県", 693], [35, "広島県", 2865], [36, "山口県", 2968], [37, "徳島県", 3682], [38, "香川県", 2484], [39, "愛媛県", 413], [40, "高知県", 739], [41, "福岡県", 1581], [42, "佐賀県", 2393], [43, "長崎県", 2603], [44, "熊本県", 2215], [45, "大分県", 3213], [46, "宮崎県", 3356], [47, "鹿児島県", 3397], [48, "沖縄県", 882], [49, "東京都（島部）", 2732], [50, "鹿児島県（島部）", 3397]];
 const key='taohub-data-receiver-v1';
 function normalize(value={}){
  const area=areas.find(a=>a[0]===Number(value.prefecture));
  const zipcode=String(value.zipcode||'').replace(/[-\s]/g,'');
  return {zipcode:/^\d{7}$/.test(zipcode)?zipcode:'',prefecture:area?area[0]:255,regioncode:area?area[2]:0};
 }
 let editor=null,profile=null,state=null,settings=normalize(),apiClient=null,changed=()=>{};
 function read(){return {...settings,network:!!state?.settings.network,always_allow:!!state?.settings.always_allow};}
 async function refresh(){
  if(!apiClient)return;
  const [data,personal]=await Promise.all([apiClient('/api/receiver-settings'),apiClient('/api/receiver-profile')]);
  const previous=state?String(state.revision)+':'+profile?.revision:undefined;state=data;profile=personal;settings=normalize(personal.scope==='account'?personal.settings:data.settings);
  if(previous!==undefined&&previous!==String(data.revision)+':'+personal.revision)changed();
  return data;
 }
 function init(onChange,closeMenu=()=>{},api){
  changed=onChange;apiClient=api;
  const $=id=>document.getElementById(id),dialog=$('data-settings-dialog'),form=$('data-settings-form');
  let legacy=null;try{legacy=JSON.parse(localStorage.getItem(key)||'null');}catch{}
  if(legacy){
   const use=document.createElement('button');use.type='button';use.className='subtle';use.textContent=taoText('Use previous location from this device');
   use.onclick=()=>{const value=normalize(legacy);$('data-zipcode').value=value.zipcode;$('data-prefecture').value=String(value.prefecture);};
   $('data-prefecture').after(use);
  }
  for(const [value,label] of areas)$('data-prefecture').add(new Option(label,String(value)));
  const policyFields=()=>{const automatic=$('data-always-allow').checked;for(const id of ['data-read-origins','data-submit-origins'])$(id).disabled=!state?.can_edit||automatic;};
  const editable=value=>{for(const el of form.querySelectorAll('input,select,textarea,button[type="submit"]'))el.disabled=!value;for(const id of ['data-network','data-always-allow','data-read-origins','data-submit-origins'])$(id).disabled=!value||!state?.can_edit;if(value)policyFields();};
  $('data-always-allow').onchange=()=>{if($('data-always-allow').checked)$('data-network').checked=true;policyFields();};
  $('data-network').onchange=()=>{if(!$('data-network').checked)$('data-always-allow').checked=false;policyFields();};
  const open=async()=>{
   closeMenu();editable(false);dialog.showModal();$('data-settings-message').textContent=taoText('Loading saved setup…');
   try{
    const data=await refresh(),value=read();
    editor={server:state.revision,personal:profile.revision,shared:structuredClone(state.settings)};
    $('data-zipcode').value=value.zipcode;$('data-prefecture').value=String(value.prefecture);
    $('data-network').checked=data.settings.network;
    $('data-always-allow').checked=!!data.settings.always_allow;
    $('data-read-origins').value=data.settings.read_origins.join('\n');
    $('data-submit-origins').value=data.settings.submit_origins.join('\n');
    $('data-settings-scope').textContent=taoText(profile.scope==='account'?'Account · Shared across your devices':'Server-wide · Shared across devices');
    editable(data.can_edit||profile.scope==='account');$('data-settings-message').textContent='';
   }catch(error){$('data-settings-message').textContent=error.message;}
  };
  $('open-data-settings').onclick=$('remote-data-settings').onclick=open;
  $('close-data-settings').onclick=$('cancel-data-settings').onclick=()=>dialog.close();
  form.onsubmit=async event=>{
   event.preventDefault();if(!state?.can_edit&&profile?.scope!=='account')return;
   const raw=$('data-zipcode').value.trim(),value=normalize({zipcode:raw,prefecture:$('data-prefecture').value});
   if(raw&&!value.zipcode){$('data-settings-message').textContent=taoText('Enter a seven-digit Japanese postal code, for example 100-0001.');return;}
   const origins=id=>$(id).value.split(/\s+/).filter(Boolean);
   editable(false);
   try{
    if(profile.scope==='account')profile=await api('/api/receiver-profile',{revision:editor.personal,settings:value});
    const policy={...(profile.scope==='account'?editor.shared:value),network:$('data-network').checked,always_allow:$('data-always-allow').checked,read_origins:origins('data-read-origins'),submit_origins:origins('data-submit-origins')};
    if(state.can_edit&&JSON.stringify(policy)!==JSON.stringify(editor.shared))state=await api('/api/receiver-settings',{revision:editor.server,settings:policy});
    settings=normalize(profile.scope==='account'?profile.settings:state.settings);onChange();dialog.close();
   }catch(error){$('data-settings-message').textContent=error.message;}
   finally{editable(state?.can_edit||profile?.scope==='account');}
  };
  refresh().catch(()=>{});
  setInterval(()=>refresh().catch(()=>{}),30000);
 }
 return {read,refresh,init,normalize,areas};
})();
