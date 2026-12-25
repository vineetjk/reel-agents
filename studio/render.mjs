#!/usr/bin/env node
// node studio/render.mjs <job dir> --sheet            contact sheet: 2 frames per scene -> out/sheet.jpg
// node studio/render.mjs <job dir> [--scene 2,3]      full film -> out/video.mp4 (or re-render only some scenes)
import {chromium} from 'playwright-core';
import http from 'node:http';import fs from 'node:fs';import path from 'node:path';import os from 'node:os';
import {spawn,execFileSync} from 'node:child_process';import {once} from 'node:events';
const args=process.argv.slice(2),dir=path.resolve(args[0]||'.'),opt=n=>{const i=args.indexOf('--'+n);return i<0?null:args[i+1]||''},has=n=>args.includes('--'+n);
const here=path.dirname(new URL(import.meta.url).pathname),out=path.join(dir,'out'),seg=path.join(dir,'segments');
fs.mkdirSync(out,{recursive:true});fs.mkdirSync(seg,{recursive:true});
const job=JSON.parse(fs.readFileSync(path.join(dir,'job.json'))),{width:W,height:H}=job.size,fps=job.fps;
const audio=path.join(dir,'audio.m4a');
// loudness per 1/24 s drives the mouths
if(fs.existsSync(path.join(dir,'voice.mp3'))||fs.existsSync(audio)){
  const src=fs.existsSync(path.join(dir,'voice.mp3'))?path.join(dir,'voice.mp3'):audio;
  const pcm=execFileSync('ffmpeg',['-v','error','-i',src,'-ac','1','-ar','12000','-f','s16le','-'],{maxBuffer:1<<28}),n=500,v=[];
  for(let i=0;i+n*2<=pcm.length;i+=n*2){let s=0;for(let j=0;j<n;j++){const x=pcm.readInt16LE(i+j*2)/32768;s+=x*x}v.push(Math.sqrt(s/n))}
  const top=[...v].sort((a,b)=>a-b)[Math.floor(v.length*.95)]||1;
  fs.writeFileSync(path.join(dir,'envelope.json'),JSON.stringify({rate:24,v:v.map(x=>+Math.min(1,Math.max(0,x/top-.08)*1.1).toFixed(3))}));
}
const TYPES={'.html':'text/html','.js':'text/javascript','.json':'application/json','.woff2':'font/woff2','.png':'image/png','.jpg':'image/jpeg','.svg':'image/svg+xml'};
const srv=http.createServer((q,r)=>{const u=decodeURIComponent(q.url.split('?')[0]),root=u.startsWith('/job/')?dir:path.join(here,'kit'),f=path.join(root,u.replace(/^\/(job|kit)\//,'/')||'/');
  if(!f.startsWith(root)||!fs.existsSync(f)||!fs.statSync(f).isFile()){r.writeHead(404);return r.end()}
  r.writeHead(200,{'content-type':TYPES[path.extname(f)]||'application/octet-stream'});q.method==='HEAD'?r.end():fs.createReadStream(f).pipe(r)}).listen(0,'127.0.0.1');
await once(srv,'listening');const base=`http://127.0.0.1:${srv.address().port}`;
const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||'/usr/bin/google-chrome',args:['--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist','--no-sandbox']});
async function open(){const p=await browser.newPage();const errs=[];p.on('pageerror',e=>errs.push(e.message));p.on('console',m=>{if(m.type()==='error'&&!/404/.test(m.text()))errs.push(m.text())});
  await p.goto(base+'/kit/index.html');await p.waitForFunction(()=>window.boot);try{await p.evaluate(()=>window.boot())}catch(e){throw new Error('Film failed to load: '+[e.message,...errs].join(' | '))}return p}
const x264=(o,extra=[])=>spawn('ffmpeg',['-y','-v','error','-f','image2pipe','-c:v','mjpeg','-framerate',String(fps),'-i','-',...extra,'-c:v','libx264','-preset','medium','-crf','19','-pix_fmt','yuv420p','-g',String(fps*2),'-flags','+cgop',o],{stdio:['pipe','inherit','inherit']});
const total=Math.round(job.duration*fps),F=job.scenes.map((s,i)=>[Math.round(s.start*fps),i===job.scenes.length-1?total:Math.round(s.end*fps)]);
const start=Date.now();
try{
 if(has('sheet')){
  const p=await open(),shots=[];for(const s of job.scenes)for(const k of[.2,.8])shots.push(s.start+(s.end-s.start)*k);
  const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'sheet-'));
  for(let i=0;i<shots.length;i++)fs.writeFileSync(path.join(tmp,`${String(i).padStart(3,'0')}.jpg`),Buffer.from(await p.evaluate(t=>window.frame(t,.85),shots[i]),'base64'));
  const cols=Math.min(6,shots.length);
  execFileSync('ffmpeg',['-y','-v','error','-i',path.join(tmp,'%03d.jpg'),'-vf',`scale=300:-2,tile=${cols}x${Math.ceil(shots.length/cols)}:padding=6`,'-frames:v','1','-update','1',path.join(out,'sheet.jpg')]);
  console.log(`sheet: ${path.join(out,'sheet.jpg')} (2 frames per scene, left to right), ${((Date.now()-start)/shots.length/1000).toFixed(2)} s per frame`);
 }else{
  const only=opt('scene')?opt('scene').split(',').map(n=>+n-1):null,todo=F.map((_,i)=>i).filter(i=>{const f=path.join(seg,`${i}.mp4`);return only?only.includes(i):has('fresh')||!fs.existsSync(f)});
  // split long scenes so every processor stays busy
  const CH=fps*2,parts=[];for(const i of todo)for(let a=F[i][0],n=0;a<F[i][1];a+=CH,n++)parts.push({i,n,a,b:Math.min(F[i][1],a+CH)});
  const list=[...parts];let done=0;const sum=parts.reduce((s,p)=>s+p.b-p.a,0);
  await Promise.all(Array.from({length:Math.min(parts.length,Math.max(1,os.cpus().length-1))},async()=>{const p=await open();for(let c;(c=list.shift());){
    c.f=path.join(seg,`${c.i}_${String(c.n).padStart(3,'0')}.part.mp4`);const ff=x264(c.f);
    for(let f=c.a;f<c.b;f++){const b=Buffer.from(await p.evaluate(t=>window.frame(t),(f+.5)/fps),'base64');if(!ff.stdin.write(b))await once(ff.stdin,'drain');done++}
    ff.stdin.end();const[code]=await once(ff,'close');if(code)throw new Error('encoding failed');console.log(`${Math.round(done/sum*100)}%  ${Math.round((Date.now()-start)/1000)}s`)}}));
  const join=(files,o,extra=[])=>{const l=path.join(seg,'list.txt');fs.writeFileSync(l,files.map(f=>`file '${f}'`).join('\n'));execFileSync('ffmpeg',['-y','-v','error','-f','concat','-safe','0','-i',l,...extra,'-movflags','+faststart',o])};
  for(const i of todo){const ps=parts.filter(p=>p.i===i);join(ps.map(p=>p.f),path.join(seg,`${i}.mp4`),['-c','copy']);ps.forEach(p=>fs.unlinkSync(p.f))}
  const o=path.join(out,'video.mp4'),snd=fs.existsSync(audio);
  join(F.map((_,i)=>path.join(seg,`${i}.mp4`)),o,[...(snd?['-i',audio,'-map','0:v','-map','1:a','-c:a','copy']:[]),'-c:v','copy','-t',String(total/fps)]);
  console.log(`done: ${o} ${(fs.statSync(o).size/1e6).toFixed(1)} MB in ${Math.round((Date.now()-start)/1000)}s`);
 }
}finally{await browser.close();srv.close()}
