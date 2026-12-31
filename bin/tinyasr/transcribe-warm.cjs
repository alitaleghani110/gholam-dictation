// Thin local-only CLI wrapper around upstream TinyASR WebAssembly file API.
// Usage: node transcribe.cjs LANGUAGE_CODE path-to-16kHz-mono-PCM16.wav
const fs=require('node:fs');const path=require('node:path');const zlib=require('node:zlib');const crypto=require('node:crypto');
const {performance}=require('node:perf_hooks');const [mode,lang]=process.argv.slice(2);if(mode!=='--warm')throw Error('Use --warm LANGUAGE');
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
function recognizeFile(file){
let l=put(new TextEncoder().encode(lang+'\0'));err=x.tinyasr_alloc(512);mem()[err]=0;const f=x.tinyasr_file_new(M,l[0],4,err,512),fe=str(err);free(l);x.tinyasr_dealloc(err,512);if(!f)throw Error(fe||'File recognition failed');
const a=wav(file),words=[],start=performance.now();function drain(){for(let r;(r=x.tinyasr_file_next(f));){const w=JSON.parse(str(r));if(!Array.isArray(w))throw Error('unexpected words result');words.push(...w);}}
try{for(let off=0;off<a.length;off+=80000){let ch=a.subarray(off,Math.min(off+80000,a.length)),p=x.tinyasr_alloc(ch.length*4);try{new Float32Array(x.memory.buffer,p,ch.length).set(ch);x.tinyasr_file_push(f,p,ch.length);}finally{x.tinyasr_dealloc(p,ch.length*4)}drain();}x.tinyasr_file_finish(f);drain();}
finally{x.tinyasr_file_free(f)}
return {language:lang,text:words.map(w=>w.text).join(' ').replace(/\s+/g,' ').trim(),duration_s:a.length/16000,processing_s:(performance.now()-start)/1000};

}
const rl=require('node:readline').createInterface({input:process.stdin,crlfDelay:Infinity}); console.log(JSON.stringify({ready:true})); rl.once('line',line=>{try{const request=JSON.parse(line);if(typeof request.file!=='string')throw Error('Invalid input'); console.log(JSON.stringify(recognizeFile(request.file)));}catch(e){console.error(String(e.message||e));process.exitCode=1;}finally{rl.close();process.stdin.pause();}});
