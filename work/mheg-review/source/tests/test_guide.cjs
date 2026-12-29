'use strict';
const assert=require('node:assert/strict'),G=require('../web/guide.js');let checks=0;
const equal=(a,b)=>{assert.deepEqual(a,b);checks++;};
equal(G.dateKey(Date.parse('2026-10-20T16:01:00Z')/1000),'2026-10-21');
equal(G.epoch('2026-10-21','00:00'),Date.parse('2026-10-20T16:00:00Z')/1000);
equal(G.dateKey(G.dayStart(G.epoch('2026-10-21','23:59'))),'2026-10-21');
equal(Number.isNaN(G.epoch('2026-02-30','00:00')),true);
equal(Number.isNaN(G.epoch('2026-10-21','25:00')),true);
const days=G.days(G.epoch('2026-12-30','23:59'));equal(days.length,7);equal(days[2].value,'2027-01-01');
const first={title:'News',start:-30,stop:20},second={title:'Film',start:40,stop:120};
equal(G.segments([second,first],0,100).map(p=>[p.start,p.stop,p.event?.title||null]),[[0,20,'News'],[20,40,null],[40,100,'Film']]);
equal(G.segments([],0,100),[{start:0,stop:100,event:null}]);
equal(G.segments([{start:0,stop:30},{start:20,stop:50},{start:80,stop:60}],0,60).map(p=>[p.start,p.stop]),[[0,30],[30,50],[50,60]]);
const channels=[{id:'one',name:'Jade',number:81,tags:['hk']},{id:'two',name:'NHK',number:101,tags:['jp']},{id:'three',name:'Radio',number:1,tags:[]}];
const events=[{...first,channelUuid:'one'},{...second,channelUuid:'two'}];
equal(G.rows(channels,events,{query:'film'}).map(r=>r.channel.id),['two']);
equal(G.rows(channels,events,{query:'JADE'}).map(r=>r.channel.id),['one']);
equal(G.rows(channels,events,{query:'101'}).map(r=>r.channel.id),['two']);
equal(G.rows(channels,events,{tag:'hk'}).map(r=>r.channel.id),['one']);
equal(G.rows(channels,events,{tag:'untagged'}).map(r=>r.channel.id),['three']);
equal(G.rows(channels,events,{hidden:new Set(['one','two'])}).map(r=>r.channel.id),['three']);
equal(G.rows(channels,events,{favouritesOnly:true,favourites:new Set(['two'])}).map(r=>r.channel.id),['two']);
equal(G.rows(channels.slice(0,1),events,{query:'Film'}),[]);
const multi=[
 {channelUuid:'two',title:'Late NHK News',start:5000,stop:6000},
 {channelUuid:'one',title:'Morning News',start:1000,stop:2000},
 {channelUuid:'three',title:'Radio News',start:3000,stop:4000}
];
equal(G.searchResults(channels,multi).map(r=>r.event.title),['Morning News','Radio News','Late NHK News']);
equal(G.searchResults(channels,multi,{hidden:new Set(['one'])}).map(r=>r.channel.id),['three','two']);
equal(G.searchResults(channels,multi,{tag:'jp'}).map(r=>r.channel.id),['two']);
equal(G.searchResults(channels,multi,{tag:'untagged'}).map(r=>r.channel.id),['three']);
equal(G.searchResults(channels,multi,{favouritesOnly:true,favourites:new Set(['one','two'])}).map(r=>r.channel.id),['one','two']);
equal(G.rows(channels,events,{channelId:'two'}).map(r=>r.channel.id),['two']);
equal(G.searchResults(channels,multi,{channelId:'three'}).map(r=>r.channel.id),['three']);
equal(G.searchResults(channels,multi,{channelId:'one',tag:'jp'}).map(r=>r.channel.id),[]);
console.log(`${checks} guide assertions passed`);
