'use strict';
const assert=require('node:assert/strict');
const {hlsEngine}=require('../web/player-layout.js');
const cases=[
 ['Chrome Windows native claim',true,true,false,'Mozilla/5.0 Windows Chrome/147.0 Safari/537.36','Google Inc.','hlsjs'],
 ['Chrome macOS native claim',true,true,false,'Mozilla/5.0 Macintosh Chrome/147.0 Safari/537.36','Google Inc.','hlsjs'],
 ['Chrome Android native claim',true,true,false,'Mozilla/5.0 Android Chrome/147.0 Mobile Safari/537.36','Google Inc.','hlsjs'],
 ['Edge',true,true,false,'Mozilla/5.0 Chrome/147.0 Safari/537.36 Edg/147.0','Google Inc.','hlsjs'],
 ['Firefox',false,true,false,'Mozilla/5.0 Firefox/145.0','','hlsjs'],
 ['Safari macOS',true,true,false,'Mozilla/5.0 Macintosh Version/26.0 Safari/605.1.15','Apple Computer, Inc.','native'],
 ['Safari iPhone',true,true,true,'Mozilla/5.0 iPhone Version/26.0 Mobile Safari/604.1','Apple Computer, Inc.','native'],
 ['Chrome iPhone WebKit',true,true,true,'Mozilla/5.0 iPhone CriOS/147.0 Mobile Safari/604.1','Apple Computer, Inc.','native'],
 ['iPad desktop UA',true,true,true,'Mozilla/5.0 Macintosh Version/26.0 Safari/605.1.15','Apple Computer, Inc.','native'],
 ['Native-only platform',true,false,false,'Other browser','','native'],
 ['MSE-only platform',false,true,false,'Other browser','','hlsjs'],
 ['Apple without native HLS',false,true,true,'Mozilla/5.0 iPhone','Apple Computer, Inc.','hlsjs'],
 ['Unsupported',false,false,false,'Other browser','',null],
];
for(const [name,native,mse,ios,userAgent,vendor,expected] of cases){
 assert.equal(hlsEngine({native,mse,ios,userAgent,vendor}),expected,name);
}
console.log(`${cases.length} playback engine compatibility cases passed`);
