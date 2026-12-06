(async()=>{
 const assert=require('node:assert/strict'),fs=require('node:fs');
 const m=await import('data:text/javascript;base64,'+Buffer.from(fs.readFileSync(require.resolve('../bml-build/memory-storage.js'))).toString('base64'));
 let changes=[];m.watchStorage((key,value)=>changes.push([key,value]));
 m.hydrateStorage({'nvram_original_network_id=1&prefix=local&block=2':'AA==','app-session':'secret'});
 assert.equal(m.localStorage.getItem('nvram_original_network_id=1&prefix=local&block=2'),'AA==');assert.equal(m.localStorage.getItem('app-session'),null);assert.equal(changes.length,0);
 m.localStorage.setItem('nvram_prefix=receiverinfo%2Fzipcode','MDAxMDAwMQ==');assert.equal(changes.length,0);
 m.localStorage.setItem('nvram_prefix=local&block=3','AQ==');assert.equal(changes.length,1);
 m.localStorage.removeItem('nvram_prefix=local&block=3');assert.deepEqual(changes[1],['nvram_prefix=local&block=3',null]);
 m.localStorage.setItem('nvram_prefix=local','x'.repeat(8193));assert.equal(m.localStorage.getItem('nvram_prefix=local'),null);
 console.log('BML hydration, application storage exclusion, cell changes, receiver location separation and bounds passed');
})().catch(e=>{console.error(e);process.exitCode=1;});
