/** No fetch in the opaque broadcast frame. The parent brokers a bounded request. */
export function networkBridge(send){
 let sequence=0,enabled=false,received=0,active=null;
 const pending=new Map(),queue=[];
 function next(){
  if(active!==null)return;
  while(queue.length){
   const entry=queue.shift();if(!pending.has(entry.id))continue;
   if(!enabled||received>=8*1048576){finish(entry.id)?.resolve(null);continue;}
   active=entry.id;
   send('network',entry.message);return;
  }
 }
 function finish(id){
  const entry=pending.get(id);if(!entry)return null;
  pending.delete(id);clearTimeout(entry.timer);
  if(active===id)active=null;
  return entry;
 }
 function request(method,url,body,timeoutMillis){
  if(!enabled||pending.size>=64||sequence>=128||received>=8*1048576||url.length>2048||(body?.length||0)>4096)return Promise.resolve(null);
  const id=++sequence;
  return new Promise(resolve=>{
   const timer=setTimeout(()=>{finish(id);resolve(null);next();},60000);
   const entry={id,resolve,timer,method,message:{request:id,method,url,body:body?btoa(String.fromCharCode(...body)):'',...(method==='CHECK'?{timeout_ms:timeoutMillis}:{})}};
   pending.set(id,entry);queue.push(entry);next();
  });
 }
 function receive(data){
  if(data.type!=='network-result'||!Number.isSafeInteger(data.request))return;
  if(data.request!==active)return;
  const entry=finish(data.request);if(!entry)return;
  try{
   const value=data.result;
   if(entry.method==='CHECK'){
    const c=value?.connection;
    if(!c||typeof c.success!=='boolean'||(c.success&&(typeof c.ipAddress!=='string'||c.ipAddress.length>64||!Number.isInteger(c.responseTimeMillis)||c.responseTimeMillis<0||c.responseTimeMillis>6000)))throw Error();
    entry.resolve({success:c.success,ipAddress:c.success?c.ipAddress:null,responseTimeMillis:c.success?c.responseTimeMillis:null});return;
   }
   if(!value||typeof value.body!=='string'||value.body.length>1398104||!Number.isInteger(value.status)||value.status<100||value.status>599)throw Error();
   const raw=atob(value.body);if(raw.length>1048576)throw Error();
   received+=raw.length;if(received>8*1048576)throw Error();
   // This header controls only web-bml's bounded, in-frame memory cache. The
   // application HTTP response remains no-store. Shared images/scripts should
   // not be downloaded again for each object in the same data page.
   entry.resolve({statusCode:value.status,response:Uint8Array.from(raw,c=>c.charCodeAt(0)),headers:new Headers({'content-type':String(value.headers?.['content-type']||'application/octet-stream').slice(0,256),'cache-control':'private, max-age=60'})});
  }catch{entry.resolve(null);}
  finally{next();}
 }
 return {receive,setEnabled(value){enabled=value;if(!value){for(const id of [...pending.keys()]){if(id===active)pending.get(id).resolve(null);else finish(id)?.resolve(null);}queue.length=0;}},ip:{
  isIPConnected:()=>enabled?1:0,getConnectionType:()=>403,
  async confirmIPNetwork(destination,isICMP,timeoutMillis=4000){
   if(!enabled||isICMP||typeof destination!=='string'||destination.length>253||!/^[-a-zA-Z0-9.]+$/.test(destination))return null;
   const n=Number(timeoutMillis);if(!Number.isFinite(n))return null;
   return request('CHECK','http://'+destination+'/',undefined,Math.max(100,Math.min(5000,Math.round(n))));
  },
  async get(url){const r=await request('GET',url);return r?.statusCode===200?r:{};},
  async transmitTextDataOverIP(url,body){const r=await request('POST',url,body);return {resultCode:r?1:-1,statusCode:r?String(r.statusCode):'',response:r?.response||new Uint8Array()};}
 }};
}
