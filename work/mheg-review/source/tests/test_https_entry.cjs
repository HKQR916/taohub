'use strict';
const fs=require('fs'),vm=require('vm'),assert=require('assert');
const code=fs.readFileSync(require('path').join(__dirname,'../web/https-entry.js'),'utf8');
async function render(url,origin='http://100.80.1.1:8787',login=false){
 const links=[],target={id:login?'login-form':'sidebar-settings',after:a=>links.push(a),append:a=>links.push(a)};
 const context={URL,location:{origin},fetch:async(path,options)=>{assert.equal(path,'/api/https-entry');assert.equal(options.cache,'no-store');return{ok:true,json:async()=>({url})};},document:{createElement:()=>({}),querySelector:s=>(s==='#sidebar-settings'&&!login)||(s==='#login-form'&&login)?target:null}};
 vm.runInNewContext(code,context);await new Promise(r=>setImmediate(r));return links;
}
(async()=>{
 for(const login of [false,true]){const links=await render('https://tv.tail123.ts.net:8443',undefined,login);assert.equal(links.length,1);assert.equal(links[0].href,'https://tv.tail123.ts.net:8443/');assert.equal(links[0].textContent,'Tailscale HTTPS · PWA');}
 for(const bad of [null,'javascript:alert(1)','https://evil.example','https://u:p@tv.tail123.ts.net','https://tv.tail123.ts.net/path'])assert.equal((await render(bad)).length,0);
 assert.equal((await render('https://tv.tail123.ts.net','https://tv.tail123.ts.net')).length,0);
 console.log('HTTPS entry: sidebar/login, same origin, disabled and unsafe URL checks passed');
})().catch(e=>{console.error(e);process.exitCode=1;});
