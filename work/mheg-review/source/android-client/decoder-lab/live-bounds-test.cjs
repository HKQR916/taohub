'use strict';
const assert=require('node:assert/strict'),vm=require('node:vm'),{adapt}=require('./live-build.cjs');
const fflate=require('../../bml-build/node_modules/fflate');
const code=adapt('const blockSize = section.blockSize;\n(0, fflate_1.unzlibSync)(moduleData)');
const helper=code.slice(code.indexOf('function taoBoundedInflate'));
const context=vm.createContext({fflate_1:fflate,Uint8Array,Error});vm.runInContext(helper,context);
const original=new Uint8Array(262144).fill(42),compressed=fflate.zlibSync(original);
assert.deepEqual(Buffer.from(context.taoBoundedInflate(compressed)),Buffer.from(original));
assert.throws(()=>context.taoBoundedInflate(fflate.zlibSync(new Uint8Array(262145))),/Inflated module policy/);
const allocation=code.slice(0,code.indexOf('taoBoundedInflate(moduleData)'));
function check(section,downloadComponents=new Map()){
 return vm.runInNewContext(allocation,{section,downloadComponents,cachedComponents:new Map(),componentId:64,Error,Map,Set});
}
assert.throws(()=>check({blockSize:0,modules:[]}),/block policy/);
assert.throws(()=>check({blockSize:4066,modules:[{moduleSize:262145}]}),/module policy/);
assert.throws(()=>check({blockSize:4066,modules:Array.from({length:65},()=>({moduleSize:1}))}),/block policy/);
assert.throws(()=>check({blockSize:4066,modules:[{moduleSize:1}]},new Map([[1,{modules:new Map([[1,{moduleSize:17*1024*1024}]])}]])),/allocation policy/);
check({blockSize:4066,modules:[{moduleId:1,moduleSize:262144}]});
console.log('Live carousel allocation / inflate: 7 checks passed');
