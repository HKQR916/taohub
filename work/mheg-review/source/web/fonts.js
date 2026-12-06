/* Interface fonts only. No broadcast frame or caption styles are changed. */
'use strict';
window.TaoFonts=(()=>{
 const root=document.documentElement,key='taohub-interface-font-profile';
 const choices=['system','noto-tc','noto-jp','wenkai','macos','linux'];
 const latinChoices=[...choices,'arial','times-new-roman','liberation-sans','liberation-serif'];
 const base={mode:'unified',unified:'system',han:'system',japanese:'system',latin:'system'};
 function valid(p){return p&&typeof p==='object'&&Object.keys(p).length===5&&['unified','split'].includes(p.mode)&&['unified','han','japanese','latin'].every(k=>(k==='latin'?latinChoices:choices).includes(p[k]));}
 let state=null,device=null,effective=base,dialog,scope,mode,fields={},status,save,force,forceRow,copyDevice,policyNote,loaded=false;
 try{const p=JSON.parse(localStorage.getItem(key));if(valid(p))device=p;}catch{}
 function apply(p){
  if(!valid(p))return;
  effective={...p};const fonts=p.mode==='unified'?{latin:p.unified,han:p.unified,japanese:p.unified}:p;
  root.dataset.uiFont=p.mode==='unified'&&p.unified==='system'?'system':'custom';
  for(const [name,kind] of [['latin','latin'],['han','cjk'],['japanese','japanese']])root.style.setProperty('--tao-'+name,'Tao-'+fonts[name]+'-'+kind);
  root.style.setProperty('--tao-kana','Tao-'+fonts.japanese+'-kana');
 }
 // Display only: preserve upstream data, form values and broadcast typography.
 function normalizeLatin(node){
  const excluded='script,style,textarea,input,pre,code,svg,math,iframe,[contenteditable]:not([contenteditable="false"]),[data-preserve-text],.bilingual-captions';
  function update(text){
   const parent=text.parentElement;if(!parent||parent.closest(excluded))return;
   // An option without a value attribute derives its submitted value from text.
   if(parent.closest('option:not([value])'))return;
   const value=text.data.replace(/[\uFF10-\uFF19\uFF21-\uFF3A\uFF41-\uFF5A]/g,c=>String.fromCharCode(c.charCodeAt(0)-0xFEE0));
   if(value!==text.data)text.data=value;
  }
  if(node.nodeType===Node.TEXT_NODE){update(node);return;}
  const walker=document.createTreeWalker(node,NodeFilter.SHOW_TEXT);let text;
  while((text=walker.nextNode()))update(text);
 }
 function normalizePage(){
  normalizeLatin(document.body);
  new MutationObserver(records=>{
   const changed=new Set();for(const r of records){if(r.type==='characterData')changed.add(r.target);else for(const n of r.addedNodes)changed.add(n);}
   for(const node of changed)if(node.isConnected)normalizeLatin(node);
  }).observe(document.body,{subtree:true,childList:true,characterData:true});
 }
 const messages={
  en:{title:'Interface fonts',scope:'Apply to',inherit:'Follow site defaults',personal:'My account',device:'This device',global:'Site defaults · Administrator',mode:'Font selection',unified:'One font for all text',split:'Separate by language',all:'All text',han:'Chinese / Han characters',japanese:'Japanese',latin:'English / Latin',system:'System default',macos:'macOS fonts · Installed locally',linux:'Linux fonts · Installed locally',save:'Save',close:'Close',saved:'Saved.',loading:'Loading…',note:'Account choices sync across your devices. Guests save on this device. Site defaults apply when there is no personal override. Language-tagged Japanese uses the Japanese font, including kanji; untagged text follows the interface language. Captions and data broadcasts keep their own fonts.',failed:'Unable to load font settings. Reopen this dialog to try again.',storage:'This browser cannot save device preferences.'},
  'zh-Hant':{title:'介面字體',scope:'套用範圍',inherit:'跟隨全站預設',personal:'我的帳戶',device:'這部裝置',global:'全站預設 · 管理員',mode:'字體設定方式',unified:'所有文字統一字體',split:'按語言分別設定',all:'所有文字',han:'中文／漢字',japanese:'日文',latin:'英文／拉丁字母',system:'系統預設',macos:'macOS 字體 · 本機已安裝',linux:'Linux 字體 · 本機已安裝',save:'保存',close:'關閉',saved:'已保存。',loading:'載入中…',note:'帳戶選擇會跨裝置同步；訪客保存在本機。沒有個人覆寫時跟隨全站預設。標記為日文的文字（包括漢字）使用日文字體；未標記文字按介面語言處理。字幕與資料放送保持原本字體。',failed:'未能載入字體設定，請重新開啟此視窗再試。',storage:'這個瀏覽器無法保存裝置偏好。'},
  ja:{title:'画面のフォント',scope:'適用範囲',inherit:'サイトの既定値を使う',personal:'自分のアカウント',device:'この端末',global:'サイトの既定値 · 管理者',mode:'フォントの設定方法',unified:'全言語で同じフォント',split:'言語別に設定',all:'すべての文字',han:'中国語／漢字',japanese:'日本語',latin:'英語／ラテン文字',system:'システム標準',macos:'macOS フォント · 端末にインストール済み',linux:'Linux フォント · 端末にインストール済み',save:'保存',close:'閉じる',saved:'保存しました。',loading:'読み込み中…',note:'アカウント設定は端末間で同期します。ゲストは端末に保存します。個人設定がなければサイトの既定値を使います。日本語の言語指定がある漢字は日本語フォント、指定のない文字は画面の言語に従います。字幕・データ放送のフォントは変更しません。',failed:'設定を読み込めません。画面を開き直してください。',storage:'このブラウザーでは端末設定を保存できません。'}
 };
 const t=()=>messages[root.lang]||messages.en;
 async function request(path,body){
  const response=await fetch(path,body===undefined?{cache:'no-store'}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  const data=await response.json();if(!response.ok)throw new Error(data.error||t().failed);return data;
 }
 async function load(){
  const login=document.body?.classList.contains('login-body');
  state=await request(login?'/api/interface-fonts/public':'/api/interface-fonts');
  apply(state.enforced?state.defaults:state.account?(state.preference||state.defaults):(device||state.defaults));return state;
 }
 function read(){return {mode:mode.value,...Object.fromEntries(Object.entries(fields).map(([k,e])=>[k,e.value]))};}
 function refresh(forceWhenEditing=false){
  const inherit=scope.value==='inherit',p=(state.enforced||scope.value==='global')?state.defaults:state.account?(state.preference||state.defaults):(device||state.defaults);
  mode.value=p.mode;for(const k in fields)fields[k].value=p[k];
  const locked=state.enforced&&scope.value!=='global';
  mode.disabled=inherit||locked;for(const e of Object.values(fields))e.disabled=inherit||locked;
  save.disabled=locked;forceRow.hidden=scope.value!=='global';force.checked=!!state.enforced||(forceWhenEditing&&scope.value==='global');copyDevice.hidden=scope.value!=='global'||!(state.preference||device);
  policyNote.hidden=!state.enforced;
  layout();
 }
 function layout(){for(const k in fields)fields[k].parentElement.hidden=mode.value==='unified'?k!=='unified':k==='unified';}
 function build(){
  const a=document.getElementById('open-interface-language')||document.getElementById('open-about');if(!a)return;
  const words=t(),el=(tag,text)=>{const e=document.createElement(tag);if(text)e.textContent=text;return e;};
  const button=el('button');button.type='button';button.id='open-interface-font';button.className='nav-item';const icon=el('span','Aa');icon.setAttribute('aria-hidden','true');button.append(icon,el('span',words.title));a.before(button);
  dialog=el('dialog');dialog.id='font-dialog';dialog.setAttribute('aria-labelledby','font-title');const heading=el('h2',words.title);heading.id='font-title';dialog.append(heading);
  const picker=(id,label,options)=>{const row=el('label',label),s=el('select');s.id=id;for(const [value,text] of options){const o=el('option',text);o.value=value;s.append(o);}row.append(s);dialog.append(row);return s;};
  scope=picker('font-scope',words.scope,[]);mode=picker('font-mode',words.mode,[['unified',words.unified],['split',words.split]]);
  const names=[words.system,'Noto Sans TC · 繁體中文','Noto Sans JP · 日本語','霞鶩文楷 · LXGW WenKai',words.macos,words.linux];
  const fallbackNote=root.lang==='zh-Hant'?'本機優先；未安裝用 Liberation 後備':root.lang==='ja'?'端末のフォント優先・なければ Liberation':'Installed font first; Liberation fallback';
  const latinNames=[...names,'Arial · '+fallbackNote,'Times New Roman · '+fallbackNote,'Liberation Sans · Open font','Liberation Serif · Open font'];
  const localLabels={han:{macos:'PingFang TC · macOS',linux:'Noto Sans CJK TC · Linux'},japanese:{macos:'Hiragino Sans · macOS',linux:'Noto Sans CJK JP · Linux'},latin:{macos:'Helvetica Neue · macOS',linux:'Liberation Sans · Linux'}};
  const localNote=root.lang==='zh-Hant'?'本機字體':root.lang==='ja'?'端末のフォント':'Installed locally';
  for(const k of ['unified','han','japanese','latin'])fields[k]=picker('font-'+k,words[k==='unified'?'all':k],(k==='latin'?latinChoices:choices).map((id,i)=>[id,localLabels[k]?.[id]?localLabels[k][id]+' · '+localNote:(k==='latin'?latinNames:names)[i]]));
  const forceText=root.lang==='zh-Hant'?'強制所有使用者使用（包括訪客）':root.lang==='ja'?'ゲストを含む全ユーザーに適用':'Apply to every user, including guests';
  forceRow=el('label');forceRow.className='check-line';force=el('input');force.id='font-enforced';force.type='checkbox';forceRow.append(force,el('span',forceText));dialog.append(forceRow);
  policyNote=el('p',root.lang==='zh-Hant'?'管理員已強制全站使用這組字體。個人與裝置偏好會保留，取消強制後恢復。':root.lang==='ja'?'管理者が全員にこのフォントを適用しています。個人設定は保持され、強制解除後に復元されます。':'Your administrator has applied these fonts to everyone. Personal and device choices are preserved and resume when enforcement ends.');dialog.append(policyNote);
  copyDevice=el('button',root.lang==='zh-Hant'?'複製我已保存的字體選擇':root.lang==='ja'?'保存済みの個人設定をコピー':'Copy my saved font choices');copyDevice.id='font-copy-saved';copyDevice.type='button';copyDevice.className='subtle';dialog.append(copyDevice);
  const preview=el('div');preview.className='font-preview';for(const [lang,text] of [['zh-Hant','繁體中文：堂主陪你聽多陣。'],['ja','日本語：漢字・かな・カナでテレビを楽しもう。'],['en','TaoHub · Live television 0123456789']]){const line=el('p',text);line.lang=lang;preview.append(line);}
  status=el('p');status.id='font-status';status.setAttribute('role','status');save=el('button',words.save);save.id='save-fonts';save.type='button';save.className='primary';const close=el('button',words.close);close.type='button';close.className='subtle';close.onclick=()=>dialog.close();
  dialog.append(preview,el('p',words.note),status,save,close);document.body.append(dialog);
  // Preview is confined to the dialog until Save, so closing never silently changes preferences.
  function previewProfile(){layout();const p=read(),f=p.mode==='unified'?{han:p.unified,japanese:p.unified,latin:p.unified}:p;for(const [k,kind] of [['han','cjk'],['japanese','japanese'],['latin','latin']])preview.style.setProperty('--tao-'+k,'Tao-'+f[k]+'-'+kind);preview.style.setProperty('--tao-kana','Tao-'+f.japanese+'-kana');preview.dataset.fontPreview='';}
  copyDevice.onclick=()=>{const saved=state.preference||device;if(!saved)return;mode.value=saved.mode;for(const k in fields)fields[k].value=saved[k];previewProfile();};
  mode.onchange=previewProfile;for(const e of Object.values(fields))e.onchange=previewProfile;
  scope.onchange=()=>{refresh(true);previewProfile();};
  button.onclick=async()=>{
   window.closeNavigation?.();loaded=false;save.disabled=true;status.textContent=words.loading;dialog.showModal();
   try{
    await load();scope.replaceChildren();for(const [value,text] of [['inherit',words.inherit],[state.account?'personal':'device',state.account?words.personal:words.device],...(state.can_edit?[['global',words.global]]:[])]){const o=el('option',text);o.value=value;scope.append(o);}
    scope.value=state.enforced&&state.can_edit?'global':(state.account?state.preference:device)?(state.account?'personal':'device'):'inherit';refresh();previewProfile();status.textContent='';loaded=true;save.disabled=!!state.enforced&&scope.value!=='global';
   }catch{status.textContent=words.failed;}
  };
  save.onclick=async()=>{
   if(!loaded||(state.enforced&&scope.value!=='global'))return;save.disabled=true;
   try{
    const p=scope.value==='inherit'?null:read();
    if(scope.value==='global')await request('/api/interface-fonts/defaults',{revision:state.revision,settings:p,enforced:force.checked});
    else if(state.account)await request('/api/interface-fonts',{revision:state.revision,settings:p});
    else{try{if(p)localStorage.setItem(key,JSON.stringify(p));else localStorage.removeItem(key);}catch{throw new Error(words.storage);}device=p;}
    await load();refresh();previewProfile();status.textContent=words.saved;
   }catch(e){status.textContent=e.message;}finally{save.disabled=!!state?.enforced&&scope.value!=='global';}
  };
  dialog.addEventListener('close',()=>{loaded=false;});
 }
 async function init(){normalizePage();root.style.setProperty('--tao-broadcast-fallback',getComputedStyle(document.body).fontFamily);build();try{await load();}catch{/* Keep readable system fonts when the server is unreachable. */}
  const sync=async()=>{if(document.hidden||dialog?.open)return;try{await load();}catch{}};setInterval(sync,30000);window.addEventListener('focus',sync);}
 document.addEventListener('DOMContentLoaded',init,{once:true});
 return {apply,valid,get effective(){return {...effective};}};
})();
