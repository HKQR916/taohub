const values=new Map();
let changed=()=>{};
const persisted=k=>k.startsWith('nvram_')&&!k.startsWith('nvram_prefix=receiverinfo%2F');
export function watchStorage(callback){changed=callback;}
export function hydrateStorage(data){for(const [k,v] of Object.entries(data||{}))if(persisted(k)&&k.length<=512&&typeof v==='string'&&v.length<=8192)values.set(k,v);}
// The opaque receiver sees only its own bounded memory, never app storage/cookies.
export const localStorage={get length(){return values.size;},key(i){return [...values.keys()][i]??null;},getItem(k){return values.get(String(k))??null;},setItem(k,v){k=String(k);v=String(v);if(k.length>512||v.length>8192||(!values.has(k)&&values.size>=1024))return;values.set(k,v);if(persisted(k))changed(k,v);},removeItem(k){k=String(k);values.delete(k);if(persisted(k))changed(k,null);},clear(){for(const k of [...values.keys()])this.removeItem(k);}};
