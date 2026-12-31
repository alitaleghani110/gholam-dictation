// Thin local-only CLI wrapper around upstream TinyASR WebAssembly file API.
// Usage: node transcribe.cjs LANGUAGE_CODE path-to-16kHz-mono-PCM16.wav
const fs=require('node:fs');const path=require('node:path');const zlib=require('node:zlib');const crypto=require('node:crypto');
const {performance}=require('node:perf_hooks');const [mode,lang]=process.argv.slice(2);if(mode!=='--stream')throw Error('Use --stream LANGUAGE');
const root=path.resolve(__dirname,'../..'); const manifest=JSON.parse(fs.readFileSync(path.join(root,'runtime-manifest.json'),'utf8'));
if(!Object.hasOwn(manifest.languages,lang))throw Error('Unsupported language or missing input WAV');
const items=new Map(manifest.files.map(x=>[x.path,x]));
function verified(rel){if(!/^(models\/tinyasr\/[a-z0-9_-]+\.(?:tzf|onnx)\.gz|bin\/tinyasr\/tinyasr\.wasm)$/.test(rel)||!items.has(rel))throw Error('Unapproved runtime artifact');const item=items.get(rel),buf=fs.readFileSync(path.join(root,rel));if(buf.length!==item.bytes||crypto.createHash('sha256').update(buf).digest('hex')!==item.sha256)throw Error('Runtime integrity check failed: '+rel);return buf;}
const mod=new WebAssembly.Module(verified('bin/tinyasr/tinyasr.wasm'));
const x=new WebAssembly.Instance(mod,{env:{now:()=>performance.now()/1000}}).exports;
const mem=()=>new Uint8Array(x.memory.buffer);function str(p){if(!p)return '';let m=mem(),e=p;while(e<m.length&&m[e])e++;return new TextDecoder().decode(m.slice(p,e));}
function put(b){const p=x.tinyasr_alloc(b.length);mem().set(b,p);return [p,b.length]};function free(v){x.tinyasr_dealloc(v[0],v[1])};
function wav(p){let b=fs.readFileSync(p);if(b.toString('ascii',0,4)!=='RIFF'||b.toString('ascii',8,12)!=='WAVE')throw Error('WAV required');let fmt,pcm;for(let i=12;i+8<=b.length;){const n=b.readUInt32LE(i+4),k=b.toString('ascii',i,i+4);if(i+8+n>b.length)throw Error('Truncated WAV');if(k==='fmt ')fmt=b.subarray(i+8,i+8+n);if(k==='data')pcm=b.subarray(i+8,i+8+n);i+=8+n+(n%2);}if(!fmt||!pcm||fmt.readUInt16LE(0)!==1||fmt.readUInt16LE(2)!==1||fmt.readUInt32LE(4)!==16000||fmt.readUInt16LE(14)!==16)throw Error('Use 16 kHz mono PCM16 WAV');let a=new Float32Array(pcm.length/2);for(let i=0;i<a.length;i++)a[i]=pcm.readInt16LE(i*2)/32768;return a;}
let model=put(zlib.gunzipSync(verified(manifest.languages[lang].path))),vad=put(zlib.gunzipSync(verified('models/tinyasr/silero_vad.onnx.gz'))),err=x.tinyasr_alloc(512);mem()[err]=0;
const M=x.tinyasr_load(model[0],model[1],vad[0],vad[1],err,512),e=str(err);free(model);free(vad);x.tinyasr_dealloc(err,512);if(!M)throw Error(e||'Model load error');

let l=put(new TextEncoder().encode(lang+'\0'));err=x.tinyasr_alloc(512);mem()[err]=0;const f=x.tinyasr_file_new(M,l[0],4,err,512),fe=str(err);free(l);x.tinyasr_dealloc(err,512);if(!f)throw Error(fe||'File recognition failed');
const words=[];let total=0,finished=false,start=performance.now();
function drain(){for(let r;(r=x.tinyasr_file_next(f));){const w=JSON.parse(str(r));if(!Array.isArray(w))throw Error('unexpected words result');words.push(...w);}}
function push(raw){
 if(raw.length%2!==0||raw.length>160000||total+raw.length/2>1920000)throw Error('Invalid audio chunk');
 total+=raw.length/2;if(!raw.length)return;
 const p=x.tinyasr_alloc(raw.length*2);
 try{const a=new Float32Array(x.memory.buffer,p,raw.length/2);for(let i=0;i<a.length;i++)a[i]=raw.readInt16LE(i*2)/32768;x.tinyasr_file_push(f,p,a.length);}finally{x.tinyasr_dealloc(p,raw.length*2);}
 drain();
}
const rl=require('node:readline').createInterface({input:process.stdin,crlfDelay:Infinity});
console.log(JSON.stringify({ready:true}));
function close(){if(!finished){finished=true;x.tinyasr_file_free(f);}rl.close();process.stdin.pause();}
rl.on('line',line=>{if(finished)return;try{
 const q=JSON.parse(line);
 if(q.finish===true){x.tinyasr_file_finish(f);drain();console.log(JSON.stringify({language:lang,text:words.map(w=>w.text).join(' ').replace(/\s+/g,' ').trim(),duration_s:total/16000,processing_s:(performance.now()-start)/1000}));close();}
 else if(typeof q.chunk==='string' && q.chunk.length<=214000){push(Buffer.from(q.chunk,'base64'));}
 else throw Error('Invalid local stream request');
}catch(e){console.error(String(e.message||e));process.exitCode=1;close();}});
rl.on('close',()=>{if(!finished){finished=true;x.tinyasr_file_free(f);}});
