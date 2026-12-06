const assert=require('node:assert/strict');
const d=require('../web/playback-defaults.js');
let checks=0;function equal(a,b){assert.deepEqual(a,b);checks++;}
const cpu={...d.initial,mode:'cpu',deinterlacer:'bwdif'};
equal(d.initial.subtitle_mode,'auto');
equal(d.channel(cpu).compatibility,'standard');
equal(d.channel(cpu,{},true).compatibility,'ios');
equal(d.channel({...cpu,compatibility:'standard'},{},true).compatibility,'standard');
equal(d.channel({...cpu,compatibility:'ios'}).compatibility,'ios');
equal(d.channel(cpu).subtitle,'default');
equal(d.channel(cpu,{subtitle:null}).subtitle,null);
equal(d.channel(cpu,{subtitle:2}).subtitle,2);
equal(d.channel(cpu,{bitrate_kbps:3000}).bitrate_kbps,3000);
equal(d.channel({...cpu,bitrate_kbps:6000},{subtitle:null}).bitrate_kbps,6000);
equal(d.channel({...cpu,mode:'vaapi',deinterlacer:'vaapi_bob'},{mode:'cpu'}).deinterlacer,'bwdif');
equal(d.channel({...cpu,mode:'vaapi',deinterlacer:'vaapi_bob'},{deinterlacer:'yadif'}).mode,'vaapi');
const current={...d.channel(cpu),bitrate_kbps:1000,subtitle:null};
const saved=d.changed({},current,'subtitle');
equal(saved,{subtitle:null});
equal(d.changed(saved,current,'bitrate_kbps'),{subtitle:null,bitrate_kbps:1000});
equal(saved,{subtitle:null}); // No mutation; unrelated inherited values aren't frozen.
equal(d.changed({}, {...current,mode:'vaapi',deinterlacer:'vaapi_bob'},'deinterlacer'),{mode:'vaapi',deinterlacer:'vaapi_bob'});
equal(d.changed({deinterlacer:'vaapi_bob'}, {...current,mode:'cpu'},'mode'),{mode:'cpu',deinterlacer:'bwdif'});
equal(d.channel({...cpu,bitrate_kbps:6500},d.changed({},current,'subtitle')).bitrate_kbps,6500);
equal(d.channel({...cpu,subtitle_mode:'off'},{subtitle:'default'}).subtitle,'default');
equal(d.channel({...cpu,bitrate_kbps:5000},{}).bitrate_kbps,5000); // Reset follows fresh global values.
equal(d.channel(cpu,{mode:'vaapi'},false,d.initial).deinterlacer,'vaapi_bob');
equal(d.channel({...cpu,mode:'vaapi',deinterlacer:'vaapi_bob'},{mode:'cpu'},false,d.initial).deinterlacer,'bwdif');
equal(d.channel(cpu,{mode:'vaapi',deinterlacer:'yadif'},false,d.initial).deinterlacer,'yadif');
const bobFailed={available:true,selectable:true,bob_available:false};
equal(d.gpu(bobFailed).selectable,true);
equal(d.gpu({...bobFailed,available:false}).selectable,true);
equal(d.gpu({available:false,selectable:false}).selectable,false);
equal(d.gpu({available:true}).selectable,true); // Compatible with older status fixtures.
equal(d.channel({...cpu,mode:'vaapi'}, {},false,d.initial,bobFailed).deinterlacer,'bwdif');
equal(d.channel({...cpu,mode:'vaapi'}, {deinterlacer:'vaapi_bob'},false,d.initial,bobFailed).deinterlacer,'vaapi_bob');
equal(d.channel({...cpu,mode:'vaapi',deinterlacer:'vaapi_bob'}, {},false,{...d.initial,deinterlacer:'vaapi_bob'},bobFailed).deinterlacer,'bwdif');
console.log(checks+' playback defaults assertions passed');
