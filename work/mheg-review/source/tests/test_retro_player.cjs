'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const handlers={},nodes=new Map();
function node(){return {hidden:false,textContent:'',dataset:{},style:{setProperty(){}},classList:{toggle(){}},setAttribute(){},append(...children){this.children=children;},addEventListener(name,fn){this[name]=fn;}};}
const keys=['mode','bezel','lines','strength','color','size','position','seconds','name','epg','reset','info'];
for(const key of keys)nodes.set('#retro-'+key,node());
const stage=node(),shell=node(),video=node();video.volume=.5;video.muted=false;
nodes.set('.player-stage',stage);nodes.set('.player-shell',shell);nodes.set('#video',video);
let children,stored=null,interval,clock=1000;
const document={querySelector:key=>nodes.get(key),createElement:()=>node()};
stage.append=el=>{children=el;};
const context={document,Date:{now:()=>clock},localStorage:{getItem:()=>'{"mode":"crt","seconds":0,"name":true,"epg":true}',setItem:(k,v)=>{stored=v;},removeItem:()=>{stored=null;}},setInterval:fn=>{interval=fn;}};
vm.createContext(context);vm.runInContext(fs.readFileSync(require.resolve('../web/retro-player.js'),'utf8'),context);
const api=context.TaoRetro;
assert.equal(api.normalize({size:999,strength:-1,color:'url(evil)',mode:'oops'}).size,150);
assert.equal(api.normalize({size:NaN}).size,100);assert.equal(api.normalize({name:'yes'}).name,false);assert.equal(api.normalize({color:'url(evil)'}).color,'#78ff38');
api.update({id:'a',number:81,name:'<img src=x>',title:'News 7'});
assert.equal(children.hidden,false);assert.equal(children.dataset.position,'right');
// Dynamic metadata is written as text, never parsed as HTML.
assert.equal(children.children[0].textContent,'DTV-081');assert.equal(children.children[1].textContent,'<img src=x>');assert.equal(children.children[2].textContent,'News 7');
api.update({id:'a',number:81,name:'Channel',title:'Next program'});assert.equal(children.children[2].textContent,'Next program');
api.update({id:'r',recording:true,name:'Channel',title:'Recording'});assert.equal(children.children[0].textContent,'REC');
// Exercise actual mounted UI and persistence controls.
nodes.get('#retro-mode').value='off';nodes.get('#retro-mode').input();assert.equal(children.hidden,true);assert.equal(JSON.parse(stored).mode,'off');
nodes.get('#retro-mode').value='crt';nodes.get('#retro-mode').input();assert.equal(children.hidden,false);
nodes.get('#retro-seconds').value='5';nodes.get('#retro-seconds').input();assert.equal(children.children[0].hidden,false);clock+=6000;interval();assert.equal(children.children[0].hidden,true);
video.volumechange();interval();assert.equal(children.children[3].hidden,false);clock+=3000;interval();assert.equal(children.children[3].hidden,true);nodes.get('#retro-reset').click();assert.equal(children.hidden,true);assert.equal(stored,null);assert.equal(nodes.get('#retro-name').checked,false);
console.log('Retro settings: safe bounds, device persistence, metadata updates, volume and reset passed');
