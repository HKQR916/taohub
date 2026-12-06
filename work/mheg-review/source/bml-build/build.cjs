const fs=require('node:fs'),path=require('node:path'),esbuild=require('esbuild');
const root=path.resolve(__dirname,'..');
async function build(){
 const tvhPSI={name:'tvheadend-psi-reserved-bits',setup(build){build.onLoad({filter:/arib-mmt-tlv-ts.*\/section-reader\.js$/},args=>{
  let contents=fs.readFileSync(args.path,'utf8');
  // Tvheadend remuxes PAT/PMT with reserved header bits cleared and a valid CRC.
  contents=contents.replace('if (((buffer.payloads[0][1] >> 4) & 3) !== 3)', 'if (((buffer.payloads[0][1] >> 4) & 3) !== 3 && tableId !== 0 && tableId !== 2)')
   .replace('if (((payload[1] >> 4) & 3) !== 3)', 'if (((payload[1] >> 4) & 3) !== 3 && tableId !== 0 && tableId !== 2)');
  return {contents,loader:'js'};
 });}};
 await esbuild.build({entryPoints:[path.join(__dirname,'decoder.ts')],bundle:true,platform:'node',target:'node22',format:'cjs',minify:true,legalComments:'inline',plugins:[tvhPSI],outfile:path.join(root,'bml-decoder.cjs')});
 const frame=await esbuild.build({entryPoints:[path.join(__dirname,'frame.ts')],bundle:true,platform:'browser',target:['safari16','chrome110'],format:'iife',minify:true,legalComments:'inline',write:false,inject:[path.join(__dirname,'memory-storage.js'),path.join(__dirname,'tokyo-date.js'),path.join(__dirname,'frame-clock.js')]});
 const font=name=>'url(data:font/woff2;base64,'+fs.readFileSync(path.join(__dirname,'fonts',name)).toString('base64')+')';
 const fonts={roundGothic:{source:font('KosugiMaru-Regular.woff2')},squareGothic:{source:font('Kosugi-Regular.woff2')}};
 const bootstrap="addEventListener('error',e=>parent.postMessage({taohubBML:true,type:'engine-error',text:String(e.message||'Script error').slice(0,220)},'*'));addEventListener('unhandledrejection',e=>parent.postMessage({taohubBML:true,type:'engine-error',text:String(e.reason?.message||e.reason||'Initialization error').slice(0,220)},'*'));";
 const script=(bootstrap+'const TaoBMLFonts='+JSON.stringify(fonts)+';'+frame.outputFiles[0].text).replace(/<\/script/gi,'<\\/script');
 const html='<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; script-src \'unsafe-inline\'; style-src \'unsafe-inline\' blob:; img-src data: blob:; font-src data: blob:; media-src data: blob:; connect-src \'none\'; form-action \'none\'; base-uri \'none\'"><style>html,body,*{touch-action:manipulation}html,body{color-scheme:dark;margin:0;width:100%;height:100%;overflow:hidden;background:transparent}#root{position:absolute;left:50%;top:50%;transform-origin:center}#content{width:100%;height:100%}#media{background:transparent}#input{position:absolute;inset:0;pointer-events:none}#input>*{pointer-events:auto}</style><div id="root"><div id="content"></div><div id="media"></div><div id="input" style="display:none"><input aria-label="Data broadcast input"><button class="submit">OK</button><button class="cancel">Cancel</button></div></div><script>'+script+'</script>';
 fs.writeFileSync(path.join(root,'web/bml-frame.html'),html);
 const licenses=[];
 const lock=JSON.parse(fs.readFileSync(path.join(__dirname,'package-lock.json'),'utf8'));
 for(const [location,pkg] of Object.entries(lock.packages)){
  if(!location||pkg.dev)continue;const name=location.replace(/^node_modules\//,'');
  const folder=path.join(__dirname,'node_modules',name);if(!fs.existsSync(folder))continue;
  for(const file of fs.readdirSync(folder).filter(n=>/^licen[sc]e(?:\.|$)/i.test(n)))licenses.push('\n=== '+name+' / '+file+' ===\n'+fs.readFileSync(path.join(folder,file),'utf8'));
 }
 fs.mkdirSync(path.join(root,'licenses'),{recursive:true});
 fs.writeFileSync(path.join(root,'licenses/BML-THIRD-PARTY.txt'),licenses.join('\n'));
 console.log('BML decoder and isolated browser built.');
}
build().catch(error=>{console.error(error.message);process.exitCode=1;});
