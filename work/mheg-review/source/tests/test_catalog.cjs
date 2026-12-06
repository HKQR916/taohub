'use strict';
const assert=require('node:assert/strict');
const {rows,current}=require('../web/catalog.js');
const channels=[{id:'a',name:'Jade',number:81,tags:['hk']},{id:'b',name:'NHK',number:1,tags:['jp']},{id:'c',name:'Radio',number:303,tags:[]}];
const events={a:{title:'Evening news',summary:'Hong Kong weather',start:90,stop:130},b:{title:'ドラマ',start:80,stop:110},c:{title:'Old programme',start:1,stop:20}};
const options={now:100};
assert.equal(current(events.c,100),null);
assert.equal(current({...events.a,start:'90'},100),null);
assert.deepEqual(rows(channels,events,options).map(x=>x.channel.id),['b','a','c']);
assert.deepEqual(rows(channels,events,{...options,hidden:new Set(['a']),page:'recent',recent:['a','c','b']}).map(x=>x.channel.id),['c','b']);
assert.deepEqual(rows(channels,events,{...options,query:'weather'}).map(x=>x.channel.id),['a']);
assert.deepEqual(rows(channels,events,{...options,query:'old programme'}),[]);
assert.deepEqual(rows(channels,events,{...options,query:'ドラマ',tag:'jp'}).map(x=>x.channel.id),['b']);
assert.deepEqual(rows(channels,events,{...options,page:'fav',favourites:new Set(['a']),hidden:new Set(['a'])}),[]);
assert.deepEqual(rows(channels,events,{...options,tag:'untagged'}).map(x=>x.channel.id),['c']);
assert.deepEqual(rows(channels,events,{...options,sort:'ending'}).map(x=>x.channel.id),['b','a','c']);
assert.equal(rows(channels,events,{...options,query:'303'})[0].event,null);
// Cached EPG, favourite and recent IDs cannot recreate a revoked channel.
const permitted=[channels[1]],cached={...events,a:{title:'Private show',summary:'Private keyword',start:90,stop:130}};
assert.deepEqual(rows(permitted,cached,{...options,page:'home'}).map(x=>x.channel.id),['b']);
assert.deepEqual(rows(permitted,cached,{...options,page:'channels'}).map(x=>x.channel.id),['b']);
assert.deepEqual(rows(permitted,cached,{...options,page:'fav',favourites:new Set(['a'])}),[]);
assert.deepEqual(rows(permitted,cached,{...options,page:'recent',recent:['a']}),[]);
assert.deepEqual(rows(permitted,cached,{...options,query:'Private keyword'}),[]);
assert.deepEqual(rows(permitted,cached,{...options,tag:'hk'}),[]);
console.log('Catalogue behaviour: 17 assertions passed');

const news=[{channelUuid:'a',title:'Old',start:0,stop:10},{channelUuid:'a',title:'News 7',start:10,stop:20},{channelUuid:'a',title:'Future',start:20,stop:30}];
const {nowMap}=require('../web/catalog.js');assert.equal(nowMap(news,15).a.title,'News 7');assert.equal(nowMap(news,20).a.title,'Future');assert.equal(nowMap(news,30).a,undefined);console.log('EPG programme-boundary and expired/future filtering: 3 passed');
