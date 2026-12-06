// WebKit may pause animation frames in transparent / occluded child frames.
// BML awaits these callbacks before loading documents and after unlockScreen.
// Keep that interpreter work progressing even when Safari skips a paint.
const pending=new Map();
let sequence=0;
export function requestAnimationFrame(callback){
 const id=++sequence,entry={native:null,timer:null};pending.set(id,entry);
 const finish=time=>{if(!pending.has(id))return;pending.delete(id);globalThis.cancelAnimationFrame(entry.native);clearTimeout(entry.timer);callback(time);};
 entry.timer=setTimeout(()=>finish(performance.now()),100);
 entry.native=globalThis.requestAnimationFrame(finish);
 return id;
}
export function cancelAnimationFrame(id){
 const entry=pending.get(id);if(!entry)return;
 pending.delete(id);globalThis.cancelAnimationFrame(entry.native);clearTimeout(entry.timer);
}
