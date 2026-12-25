// Captions (current word highlighted) and scene titles. Chrome shapes Kannada correctly.
const clamp=(x,a=0,b=1)=>Math.min(b,Math.max(a,x));
const pop=x=>{x=clamp(x);return 1+2.2*Math.pow(x-1,3)+1.2*Math.pow(x-1,2)};
export function groups(words,max=20){
  const out=[];let cur=[],n=0;
  for(const w of words){
    if(cur.length&&(n+w.w.length>max||w.t0-cur[cur.length-1].t1>.6||/[.!?।]$/.test(cur[cur.length-1].w))){out.push(cur);cur=[];n=0}
    cur.push(w);n+=w.w.length+1;
  }
  if(cur.length)out.push(cur);return out;
}
const cache=new WeakMap();
function text(g,s,x,y,fill,line){g.lineJoin='round';g.lineWidth=line;g.strokeStyle='#1d1230';g.strokeText(s,x,y);g.fillStyle=fill;g.fillText(s,x,y)}
function fit(g,s,size,max){g.font=`800 ${size}px Baloo`;const w=g.measureText(s).width;if(w>max){size*=max/w;g.font=`800 ${size}px Baloo`}return size}
export function drawOverlay(g,{t,job,film,W,H}){
  const S=W/1080,accent=(film&&film.accent)||job.channel?.accent||'#ffd23f';
  g.textBaseline='middle';g.textAlign='left';
  if(!cache.has(job))cache.set(job,job.scenes.map(s=>groups(s.words||[])));
  job.scenes.forEach((s,i)=>{
    if(t<s.start||t>=s.end)return;
    const title=film?.scenes?.[i]?.title;
    if(title){ // top safe area, clear of the app's own buttons
      const k=pop((t-s.start)/.35);g.save();g.translate(W/2,H*.165);g.scale(k,k);g.textAlign='center';
      const z=fit(g,title,104*S,W*.84);text(g,title,0,0,accent,z*.2);g.restore();
    }
    if(film?.captions===false)return;
    const gs=cache.get(job)[i];
    let cur=gs.findIndex((q,j)=>t>=q[0].t0-.05&&t<(gs[j+1]?.[0].t0-.05||s.end));
    if(cur<0)return;
    const q=gs[cur],line=q.map(w=>w.w).join(' '),z=fit(g,line,76*S,W*.86),sp=g.measureText(' ').width;
    let x=(W-g.measureText(line).width)/2;const y=H*.735+(1-pop((t-q[0].t0+.05)/.18))*20*S;
    let hot=-1;q.forEach((w,j)=>{if(t>=w.t0-.03)hot=j});
    for(const[j,w]of q.entries()){const on=j===hot;text(g,w.w,x,y,on?accent:'#fff',z*.22);x+=g.measureText(w.w).width+sp}
  });
}
