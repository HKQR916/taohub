const assert=require('node:assert/strict');
const ui=require('../web/translation-ui.js');
const defaults=require('../web/playback-defaults.js');
let checks=0;function equal(a,b){assert.deepEqual(a,b);checks++;}function contains(a,b){assert.ok(a.includes(b));checks++;}
equal(ui.preview('ja-zh','zh-Hant').map(x=>x.kind),['Japanese','Traditional Chinese']);
equal(ui.preview('zh-ja','zh-Hans').map(x=>x.kind),['Simplified Chinese','Japanese']);
equal(ui.preview('ja-zh','zh-Hant')[1].text,'今晚一起看電視。');
equal(ui.preview('ja-zh','zh-Hans')[1].text,'今晚一起看电视。');
equal(ui.preview('ja-zh','yue')[1],{kind:'Cantonese',text:'今晚一齊睇電視啦。'});
const arib={subtitles:[{codec:'arib_caption'}]};
contains(ui.notice(arib,'default','bilingual'),'require enabled server translation settings');
contains(ui.notice(arib,'default','default'),'Japanese remains visible');
contains(ui.notice(arib,'off','bilingual'),'Subtitles are off');
contains(ui.notice(arib,'default','off'),'Translation is off');
contains(ui.notice({subtitles:[{codec:'dvb_subtitle'}]},'default','bilingual'),'no ARIB');
contains(ui.notice({audio_only:true},'default','bilingual'),'radio playback is unchanged');
const cc={subtitles:[{codec:'eia_608'},{codec:'cea_708'}]};
contains(ui.notice(cc,'default','bilingual'),'Bilingual');
contains(ui.notice(cc,'default','off'),'Original English');
contains(ui.notice(cc,'off','bilingual'),'Subtitles are off');
equal(defaults.channel({mode:'cpu',deinterlacer:'bwdif'}).subtitle_translation,'default');
equal(defaults.channel({mode:'cpu',deinterlacer:'bwdif'},{subtitle_translation:'off'}).subtitle_translation,'off');
equal(defaults.changed({}, {subtitle_translation:'bilingual',codec:'h265'},'subtitle_translation'),{subtitle_translation:'bilingual'});
console.log(checks+' translation setup assertions passed');

equal(ui.preview('ja-zh','yue','en')[0],{kind:'English',text:"Let's watch TV together tonight."});
equal(ui.preview('ja-zh','zh-Hant','auto')[0].kind,'Original subtitles');
