// Only injected into the isolated BML bundle; UTC epochs and main-page Date stay unchanged.
const NativeDate=globalThis.Date, OFFSET=9*60*60*1000;
export class Date extends NativeDate {
 constructor(...args){
  if(args.length>=2)super(NativeDate.UTC(...args)-OFFSET);
  else if(typeof args[0]==='string')super(Date.parse(args[0]));
  else super(...args);
 }
 static parse(value){
  const text=String(value).trim();
  // BML local calendar strings are Japan time, including date-only values.
  const m=/^([+-]?\d{4,6})[-/](\d{1,2})[-/](\d{1,2})(?:[T ](\d{1,2}):(\d{2})(?::(\d{2})(?:\.(\d{1,3}))?)?)?$/.exec(text);
  if(m)return NativeDate.UTC(+m[1],+m[2]-1,+m[3],+(m[4]||0),+(m[5]||0),+(m[6]||0),+(m[7]||'').padEnd(3,'0'))-OFFSET;
  return NativeDate.parse(text);
 }
 getTimezoneOffset(){return -540;}
 toDateString(){return new NativeDate(this.getTime()+OFFSET).toUTCString().slice(0,16);}
 toTimeString(){if(!Number.isFinite(this.getTime()))return 'Invalid Date';return new NativeDate(this.getTime()+OFFSET).toISOString().slice(11,19)+' GMT+0900 (Japan Standard Time)';}
 toString(){if(!Number.isFinite(this.getTime()))return 'Invalid Date';return this.toDateString()+' '+this.toTimeString();}
 toLocaleString(locales,options){return super.toLocaleString(locales,{...options,timeZone:'Asia/Tokyo'});}
 toLocaleDateString(locales,options){return super.toLocaleDateString(locales,{...options,timeZone:'Asia/Tokyo'});}
 toLocaleTimeString(locales,options){return super.toLocaleTimeString(locales,{...options,timeZone:'Asia/Tokyo'});}
}
for(const part of ['FullYear','Month','Date','Day','Hours','Minutes','Seconds','Milliseconds']){
 Object.defineProperty(Date.prototype,'get'+part,{value(){return new NativeDate(this.getTime()+OFFSET)['getUTC'+part]();}});
 if(part!=='Day')Object.defineProperty(Date.prototype,'set'+part,{value(...args){const local=new NativeDate(this.getTime()+OFFSET);return this.setTime(local['setUTC'+part](...args)-OFFSET);}});
}
Date.prototype.getYear=function(){return this.getFullYear()-1900;};
Date.prototype.setYear=function(year){year=Number(year);return this.setFullYear(year>=0&&year<=99?1900+year:year);};
