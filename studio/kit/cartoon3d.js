// Smooth 3D cartoon kit. Claude directs it with film.json, or imports its parts in a custom film.js.
import * as THREE from '/kit/three.module.js';
export {THREE};
const {PI,sin,cos,abs,min,max}=Math;
export const clamp=(x,a=0,b=1)=>min(b,max(a,x)),lerp=(a,b,k)=>a+(b-a)*k,ease=x=>{x=clamp(x);return x*x*(3-2*x)};
export const rng=s=>{let a=0;for(const c of String(s))a=(a*31+c.charCodeAt(0))|0;return()=>{a=(a+0x6D2B79F5)|0;let t=Math.imul(a^a>>>15,1|a);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296}};
const mats=new Map();
export function mat(color,o={}){const k=color+JSON.stringify(o);if(!mats.has(k))mats.set(k,new THREE.MeshStandardMaterial({color,roughness:.62,metalness:0,...o}));return mats.get(k)}
const G={box:()=>rounded(1,1,1,.08),sphere:()=>new THREE.SphereGeometry(.5,28,20),cylinder:()=>new THREE.CylinderGeometry(.5,.5,1,28),cone:()=>new THREE.ConeGeometry(.5,1,28),
 ring:()=>new THREE.TorusGeometry(.44,.045,12,36),torus:()=>new THREE.TorusGeometry(.4,.1,14,32),capsule:()=>new THREE.CapsuleGeometry(.25,.5,8,18),pyramid:()=>new THREE.ConeGeometry(.7,1,4).rotateY(PI/4),halfsphere:()=>new THREE.SphereGeometry(.5,28,14,0,PI*2,0,PI/2)};
const gc={};const geo=n=>gc[n]||(gc[n]=(G[n]||G.box)());
function rounded(w,h,d,r){const s=new THREE.Shape(),x=w/2-r,y=h/2-r;s.absarc(x,y,r,0,PI/2);s.absarc(-x,y,r,PI/2,PI);s.absarc(-x,-y,r,PI,1.5*PI);s.absarc(x,-y,r,1.5*PI,2*PI);
 const g=new THREE.ExtrudeGeometry(s,{depth:d-2*r,bevelEnabled:true,bevelThickness:r,bevelSize:0.001,bevelSegments:3,curveSegments:5});g.translate(0,0,-(d-2*r)/2);return g}
export function part(shape,color,pos=[0,0,0],size=[1,1,1],rot=[0,0,0],o={}){
 const m=new THREE.Mesh(geo(shape),mat(color,o));m.position.set(...pos);Array.isArray(size)?m.scale.set(...size):m.scale.setScalar(size);m.rotation.set(...rot);m.castShadow=m.receiveShadow=true;return m}
export const group=(...c)=>{const g=new THREE.Group();c.forEach(x=>g.add(x));return g};
export const custom=list=>group(...list.slice(0,80).map(p=>part(p.shape,p.color||'#ccc',p.pos,p.size,(p.rot||[0,0,0]).map(d=>d*PI/180),p.glow?{emissive:p.color,emissiveIntensity:p.glow}:{})));

// ---------- props (y=0 is the ground, about 1 unit = 1 m) ----------
export const PROPS={
 coconut_tree(r){const g=group();for(let i=0;i<9;i++)g.add(part('cylinder',i%2?'#9a7350':'#8a6545',[sin(i*.12)*.5*i*.12,.25+i*.5,0],[.3-i*.012,.53,.3-i*.012],[0,0,-.05]));
  const top=group();top.position.set(.5,4.6,0);for(let i=0;i<9;i++){const a=i/9*2*PI,l=group();for(let j=0;j<5;j++)l.add(part('sphere',j%2?'#3fa34d':'#349245',[.3+j*.38,.18-j*j*.075,0],[.55,.07,.34-j*.045],[0,0,-.18*j]));l.rotation.y=a;top.add(l)}
  for(let i=0;i<4;i++)top.add(part('sphere','#7cae3a',[cos(i*1.6)*.24,-.16,sin(i*1.6)*.24],.27));g.add(top);g.userData.sway=top;return g},
 tree(){return group(part('cylinder','#7b5236',[0,.7,0],[.35,1.4,.35]),part('sphere','#4caf50',[0,2.1,0],[2,1.7,2]),part('sphere','#5dbb5f',[.7,1.8,.3],1.2),part('sphere','#43a047',[-.7,1.9,-.1],1.25))},
 bush(){return group(part('sphere','#4caf50',[0,.3,0],[.9,.7,.8]),part('sphere','#5dbb5f',[.45,.22,.1],.55),part('sphere','#43a047',[-.42,.24,0],.6))},
 house(){return group(part('box','#fff1d6',[0,1,0],[2.6,2,2.2]),part('box','#c75b39',[0,.16,.02],[2.64,.32,2.24]),part('pyramid','#c8553d',[0,2.5,0],[2.6,1.1,2.3]),part('box','#7a4a2b',[0,.75,1.1],[.6,1.3,.08]),part('box','#5aa9d6',[-.82,1.15,1.1],[.5,.5,.06]),part('box','#5aa9d6',[.82,1.15,1.1],[.5,.5,.06]),part('cylinder','#a8643f',[-1.15,.9,1.5],[.12,1.8,.12]),part('cylinder','#a8643f',[1.15,.9,1.5],[.12,1.8,.12]),part('box','#b84d36',[0,1.85,1.45],[2.8,.1,.9],[.25,0,0]))},
 temple(){const g=group(part('box','#d9b382',[0,.2,0],[4.2,.4,3]),part('box','#e8c795',[0,1.2,0],[3.4,1.7,2.3]),part('box','#5b3a29',[0,1,1.16],[.8,1.35,.06]));
  for(let i=0;i<6;i++)g.add(part('box',i%2?'#e9c48c':'#d7a565',[0,2.25+i*.42,0],[2.9-i*.4,.42,2-i*.24]));for(let i=0;i<5;i++)for(let s of[-1,1])g.add(part('sphere','#c98645',[s*(1.25-i*.2),2.5+i*.42,.9-i*.12],.24));
  g.add(part('halfsphere','#d39b52',[0,4.7,0],[.9,.8,.9]));for(let i of[-1,0,1])g.add(part('cone','#ffc928',[i*.24,5.25,0],[.13,.42,.13],[0,0,0],{metalness:.4,roughness:.3}));
  for(let x of[-1.45,-.75,.75,1.45])g.add(part('cylinder','#c99a62',[x,1.15,1.35],[.2,1.6,.2]),part('box','#b98650',[x,1.95,1.35],[.34,.14,.34]));return g},
 pillar(){const g=group(part('box','#b9a58b',[0,.15,0],[.8,.3,.8]),part('cylinder','#cbb79b',[0,1.3,0],[.42,2.1,.42]),part('box','#b9a58b',[0,2.45,0],[.85,.24,.85]));for(let i=0;i<4;i++)g.add(part('torus','#b39e83',[0,.6+i*.48,0],[.62,.62,.5],[PI/2,0,0]));return g},
 lamp(){return group(part('cylinder','#e0a526',[0,.05,0],[.5,.1,.5],[0,0,0],{metalness:.25,roughness:.3}),part('cylinder','#e0a526',[0,.55,0],[.09,1,.09],[0,0,0],{metalness:.25,roughness:.3}),part('halfsphere','#e0a526',[0,1.15,0],[.55,.35,.55],[PI,0,0],{metalness:.25,roughness:.3}),part('sphere','#ffb020',[0,1.28,0],[.13,.28,.13],[0,0,0],{emissive:'#ff8c00',emissiveIntensity:1.6}))},
 table(){return group(part('box','#a56a3d',[0,.78,0],[1.8,.1,.95]),...[[-.75,-.35],[.75,-.35],[-.75,.35],[.75,.35]].map(([x,z])=>part('cylinder','#8a5530',[x,.38,z],[.1,.76,.1])))},
 coffee(){const m={metalness:.2,roughness:.22};return group(part('cylinder','#c9ced6',[0,.05,0],[.34,.1,.34],[0,0,0],m),part('cylinder','#d5dae2',[0,.2,0],[.2,.3,.2],[0,0,0],m),part('cylinder','#8b5a34',[0,.352,0],[.18,.01,.18]),part('sphere','#e9cfa8',[0,.36,0],[.16,.05,.16]))},
 idli(){return group(part('cylinder','#4c9a3f',[0,.02,0],[.95,.03,.95]),part('sphere','#fffdf6',[-.2,.1,.05],[.4,.17,.4]),part('sphere','#fffdf6',[.17,.1,-.1],[.4,.17,.4]),part('torus','#d18a2c',[.16,.12,.26],[.34,.34,.5],[PI/2,0,0]),part('cylinder','#dcdfe4',[-.24,.08,-.3],[.24,.13,.24]),part('cylinder','#f3f7e6',[-.24,.146,-.3],[.21,.01,.21]))},
 dosa(){return group(part('cylinder','#4c9a3f',[0,.02,0],[1.1,.03,1.1]),part('cylinder','#e0983a',[0,.14,0],[.24,1.05,.24],[0,0,PI/2]),part('cylinder','#dcdfe4',[.2,.08,.33],[.24,.13,.24]),part('cylinder','#e2662f',[.2,.146,.33],[.21,.01,.21]))},
 book(){return group(part('box','#b3273a',[0,.03,0],[.8,.05,1]),part('box','#fffaf0',[0,.1,0],[.74,.1,.94]),part('box','#b3273a',[0,.17,0],[.8,.05,1]))},
 flag(){const g=group(part('cylinder','#8d6e4a',[0,1.6,0],[.07,3.2,.07]));const f=group(part('box','#ffd21f',[.62,.2,0],[1.2,.4,.03]),part('box','#d9232e',[.62,-.2,0],[1.2,.4,.03]));f.position.y=2.75;g.add(f);g.userData.wave=f;return g},
 auto(){const g=group(part('box','#2e9e4f',[0,.55,0],[1.15,.55,1.9]),part('box','#ffd21f',[0,1.32,-.12],[1.12,.22,1.6]),part('box','#bfe4f5',[0,1.02,.72],[.95,.5,.05],[-.25,0,0],{roughness:.2}),part('sphere','#2e9e4f',[0,.55,.95],[.9,.6,.6]),part('sphere','#fff6c9',[0,.62,1.26],.19,[0,0,0],{emissive:'#fff0a0',emissiveIntensity:.6}));for(let[x,z]of[[0,.98],[-.55,-.6],[.55,-.6]])g.add(part('cylinder','#2b2b33',[x,.24,z],[.48,.16,.48],[0,0,PI/2]));for(let x of[-.5,.5])for(let z of[-.8,.5])g.add(part('cylinder','#333',[x,1,z],[.05,.6,.05]));return g},
 boat(){return group(part('halfsphere','#8a5530',[0,.45,0],[1.1,.9,2.8],[PI,0,0]),part('box','#a56a3d',[0,.42,0],[.95,.06,2]))},
 drum(){return group(part('cylinder','#b5472f',[0,.55,0],[.6,.95,.6],[0,0,PI/2]),part('cylinder','#fff3da',[.49,.55,0],[.62,.05,.62],[0,0,PI/2]),part('cylinder','#fff3da',[-.49,.55,0],[.62,.05,.62],[0,0,PI/2]),part('torus','#ffc928',[.2,.55,0],[.78,.78,.4],[0,PI/2,0]),part('torus','#ffc928',[-.2,.55,0],[.78,.78,.4],[0,PI/2,0]))},
 elephant(){const c='#8f96a8',g=group(part('sphere',c,[0,1.35,-.2],[1.7,1.55,2.2]),part('sphere',c,[0,1.75,1],[1.15,1.15,1.05]));for(let[x,z]of[[-.5,.45],[.5,.45],[-.5,-.8],[.5,-.8]])g.add(part('cylinder',c,[x,.45,z],[.48,.95,.48]));for(let s of[-1,1])g.add(part('sphere','#a3aabb',[s*.75,1.78,.85],[.9,1.05,.16],[0,s*-.5,0]),part('sphere','#20202a',[s*.3,1.88,1.46],.12),part('cone','#fffbe9',[s*.3,1.3,1.6],[.13,.6,.13],[1.9,0,0]));
  for(let i=0;i<7;i++)g.add(part('sphere',c,[0,1.62-i*.2,1.48+sin(i*.5)*.22],.42-i*.03));g.add(part('box','#c62839',[0,2.12,-.25],[1.2,.08,1.2]),part('box','#ffc928',[0,2.18,-.25],[.9,.05,.9]),part('sphere','#ffc928',[0,2.2,1.35],[.35,.3,.2]));return g},
 board(){return group(part('box','#7a4a2b',[0,1.5,0],[2.7,1.7,.1]),part('box','#215c43',[0,1.5,.05],[2.45,1.45,.06]),part('cylinder','#7a4a2b',[-1.1,.4,0],[.1,.8,.1]),part('cylinder','#7a4a2b',[1.1,.4,0],[.1,.8,.1]))},
 rock(r){return group(part('sphere','#9b8f85',[0,.3,0],[1.1,.8,.9],[0,r()*3,.1]),part('sphere','#8a7f76',[.5,.18,.2],[.6,.45,.55]))},
 rangoli(){const g=group();for(let i=0;i<8;i++){const a=i/8*2*PI;g.add(part('sphere',['#ff5fa2','#ffd23f','#5ad1c8','#fff'][i%4],[cos(a)*.6,.012,sin(a)*.6],[.45,.02,.2],[0,-a,0]))}g.add(part('cylinder','#ff8a3d',[0,.015,0],[.42,.02,.42]));return g},
};

// ---------- places ----------
const SKY={day:['#4fb3f6','#cdeeff'],morning:['#ffb27a','#ffe9c4'],evening:['#5b3f8c','#ff9a62'],night:['#0c1238','#37407e']};
function sky(time){const c=document.createElement('canvas');c.width=16;c.height=512;const g=c.getContext('2d'),q=g.createLinearGradient(0,0,0,512),[a,b]=SKY[time]||SKY.day;q.addColorStop(0,a);q.addColorStop(.72,b);g.fillStyle=q;g.fillRect(0,0,16,512);const t=new THREE.CanvasTexture(c);t.colorSpace=THREE.SRGBColorSpace;return t}
const ground=c=>{const m=new THREE.Mesh(new THREE.CircleGeometry(60,48),mat(c,{roughness:.95}));m.rotation.x=-PI/2;m.receiveShadow=true;return m};
const at=(o,x,z,s=1,ry=0)=>{o.position.set(x,o.position.y,z);o.scale.multiplyScalar(s);o.rotation.y=ry;return o};
const mk=(n,r)=>{const o=PROPS[n](r);o.userData.name=n;return o};
const hills=(g,r,cols)=>{for(let i=0;i<9;i++)g.add(part('sphere',cols[i%cols.length],[-24+i*6+r()*3,-1,-20-r()*10],[13+r()*5,7+r()*7,8]))};
const row=(g,r,n,list,z,dx)=>{for(let i=0;i<n;i++)for(const s of[-1,1])g.add(at(mk(list[Math.floor(r()*list.length)],r),s*(3.1+i*dx+r()*.8),z-r()*3-i*.6,.85+r()*.35,r()*.5-s*.35))};
export const PLACES={
 village(g,r){g.add(ground('#8ccf63'),part('box','#d9b27c',[0,.005,-2],[2.4,.02,30]));hills(g,r,['#6fbf63','#7fca6c','#5eae5a']);g.add(at(mk('house',r),-3.4,-5,1,.35),at(mk('house',r),3.7,-6.5,1,-.35));row(g,r,3,['coconut_tree','tree','coconut_tree'],-6,2);g.add(at(mk('bush',r),-2.4,-2.4),at(mk('bush',r),2.6,-2.9,1.1))},
 city(g,r){g.add(ground('#9aa3ad'),part('box','#565d68',[0,.005,-4],[40,.02,3]));for(let i=0;i<9;i++)g.add(part('box','#fff',[-12+i*3,.02,-4],[1.2,.02,.12]));
  const c=['#ff9f6e','#7cc6fe','#ffd66e','#b79cf2','#7ddcb5'];for(let i=0;i<9;i++){const h=5+r()*7,x=-12+i*3,b=group(part('box',c[i%5],[0,h/2,0],[2.7,h,2.6]));for(let y=1;y<h-.7;y+=1.1)for(let k=-1;k<2;k++)b.add(part('box','#fff6d8',[k*.78,y,1.31],[.44,.56,.05]));g.add(at(b,x,-8.5-r()))}g.add(at(mk('auto',r),2.5,-3.6,1,-PI/2),at(mk('tree',r),-3.4,-2.2,.8))},
 temple(g,r){g.add(ground('#e2c79b'));hills(g,r,['#c9a875','#b9986a','#d5b684']);g.add(at(mk('temple',r),0,-7.5,1.35));for(const s of[-1,1])g.add(at(mk('pillar',r),s*2.4,-3.2,1.1),at(mk('lamp',r),s*1.5,-3.4,.9),at(mk('coconut_tree',r),s*5.2,-7,1.1))},
 hills(g,r){g.add(ground('#6dbb59'));hills(g,r,['#4c9f5b','#5fb46a','#3f8d55']);for(let i=0;i<16;i++)g.add(part('sphere',i%2?'#3f9a4b':'#4cab55',[-7+(i%8)*2,.1,-4-Math.floor(i/8)*2],[1.9,.75,.9]));row(g,r,2,['tree'],-9,2.4)},
 beach(g,r){g.add(ground('#f3dca2'),part('box','#2fa9d6',[0,.02,-16],[80,.04,20],[0,0,0],{roughness:.25}),part('box','#fff',[0,.03,-6],[80,.04,.35]));g.add(at(mk('boat',r),2.6,-4.5,1,.9),at(mk('coconut_tree',r),-3.1,-4,1.1),at(mk('coconut_tree',r),-4.6,-5.5,1.3),at(mk('rock',r),4.4,-3.2))},
 forest(g,r){g.add(ground('#4c9a4a'));for(let i=0;i<26;i++)g.add(at(mk('tree',r),(r()<.5?-1:1)*(2.6+r()*8),-3-r()*13,1+r()*.9));for(let i=0;i<8;i++)g.add(at(mk('bush',r),(r()-.5)*12,-3-r()*3,.8))},
 fort(g,r){g.add(ground('#d3b98c'));hills(g,r,['#c4a472','#b59566']);for(let i=-5;i<=5;i++)if(i){g.add(part('box','#b48d62',[i*2,1.6,-8],[2,3.2,1]),part('box','#a57f57',[i*2-.5,3.45,-8],[.6,.6,1]),part('box','#a57f57',[i*2+.5,3.45,-8],[.6,.6,1]))}for(const x of[-1.5,1.5])g.add(part('cylinder','#a9835a',[x,2.4,-7.8],[1.3,4.8,1.3]),part('cone','#8d6a47',[x,5.3,-7.8],[1.7,1.2,1.7]));g.add(part('box','#5b3a29',[0,1.4,-8],[1.9,2.8,.4]),at(mk('flag',r),2.6,-5.5),at(mk('rock',r),-3.6,-4))},
 kitchen(g,r){g.add(ground('#d98f5c'),part('box','#ffe3b0',[0,3,-3.6],[14,6,.2]),part('box','#a5643c',[0,.5,-2.9],[7,1,1]),part('box','#f3efe8',[0,1.03,-2.9],[7.2,.08,1.1]),part('box','#a5643c',[0,3.1,-3.3],[5.6,.12,.5]));for(let i=0;i<7;i++)g.add(part('cylinder',['#d9dde4','#e08a3c','#5aa9d6','#d9dde4'][i%4],[-2.4+i*.8,3.4,-3.25],[.36,.5,.36]));g.add(part('cylinder','#cfd4dc',[-1.9,1.3,-2.9],[.7,.45,.7],[0,0,0],{metalness:.6,roughness:.3}),part('box','#8fd3f4',[2,2.3,-3.45],[1.5,1.1,.08],[0,0,0],{emissive:'#8fd3f4',emissiveIntensity:.35}))},
 classroom(g,r){g.add(ground('#c98f5e'),part('box','#ffeec9',[0,3,-4],[14,6,.2]),at(mk('board',r),0,-3.7,1.35),at(mk('table',r),-2.4,-2.6,.9),part('box','#8fd3f4',[3.6,2.7,-3.88],[1.4,1.6,.08],[0,0,0],{emissive:'#8fd3f4',emissiveIntensity:.35}));const b=mk('book',r);b.position.y=.76;g.add(at(b,-2.4,-2.6,.6))},
 stage(g,r){g.add(ground('#6b3f8f'),part('cylinder','#ffcf5c',[0,.05,-1],[7,.1,7]),part('box','#e8486a',[0,4,-6],[24,10,.3]));for(let i=0;i<14;i++)g.add(part('cylinder',i%2?'#d63a5c':'#f0597a',[-9+i*1.4,4,-5.8],[1.3,10,.6]));for(let i=0;i<9;i++)g.add(part('sphere','#fff0b0',[-4+i,.18,1.9-abs(i-4)*.18],.17,[0,0,0],{emissive:'#ffd76a',emissiveIntensity:1.2}))},
};

// ---------- people ----------
export function person(c={}){
 const o={skin:'#b9794f',hair:'short',hair_color:'#231815',top:'#f28c28',bottom:'#fff6e6',outfit:'shirt',accent:'#c62839',scale:1,...c},root=new THREE.Group(),body=group();root.add(body);
 const kid=o.age==='child',B={};
 // legs / skirt
 const skirt=o.outfit==='saree'||o.outfit==='panche';B.legs=[];
 if(skirt){body.add(part('cylinder',o.outfit==='saree'?o.top:o.bottom,[0,.42,0],[.62,.8,.5]),part('torus',o.accent,[0,.06,0],[.78,.64,.5],[PI/2,0,0]))}
 for(const s of[-1,1]){const l=group(part('capsule',skirt?o.skin:o.bottom,[0,-.3,0],[.44,.62,.44]),part('sphere',skirt?o.skin:'#4a332a',[0,-.68,.07],[.24,.16,.38]));l.position.set(s*.16,.74,0);body.add(l);B.legs.push(l)}
 // torso
 const torso=group(part('capsule',o.outfit==='saree'?o.blouse||o.accent:o.top,[0,.3,0],[1.16,.82,.92]));torso.position.y=.76;body.add(torso);
 if(o.outfit==='saree')torso.add(part('capsule',o.top,[.02,.3,.03],[.5,.98,.98],[0,0,-.55]),part('box',o.top,[-.2,.05,-.25],[.3,1,.06]));
 if(o.outfit==='panche')torso.add(part('capsule',o.accent,[.22,.3,.03],[.2,.92,1.02]));
 if(o.outfit==='shirt'||o.outfit==='kurta')for(let i=0;i<3;i++)torso.add(part('sphere','#fff',[0,.18+i*.16,.235],.045));
 // arms
 B.arms=[-1,1].map(s=>{const a=group(),f=group();a.position.set(s*.33,.54,0);const slv=o.outfit==='saree'?o.blouse||o.accent:o.top;a.add(part('capsule',slv,[0,-.13,0],[.38,.4,.38]),f);f.position.y=-.28;f.add(part('capsule',o.skin,[0,-.12,0],[.3,.36,.3]),part('sphere',o.skin,[0,-.3,0],.19));if(o.outfit==='saree')f.add(part('torus','#ffc928',[0,-.2,0],[.2,.2,.3],[PI/2,0,0]));torso.add(a);return{a,f,s}});
 // head
 const h=group();h.position.y=.79;torso.add(h);B.head=h;h.add(part('cylinder',o.skin,[0,-.04,0],[.2,.2,.2]),part('sphere',o.skin,[0,.38,0],[.84,.8,.78]),part('sphere',o.skin,[-.42,.36,0],[.14,.2,.12]),part('sphere',o.skin,[.42,.36,0],[.14,.2,.12]),part('sphere',o.skin,[0,.31,.4],[.13,.12,.13]));
 B.eyes=[-1,1].map(s=>{const e=group(part('sphere','#fff',[0,0,0],[.21,.25,.1]),part('sphere','#1b1420',[0,0,.045],[.115,.145,.05]),part('sphere','#fff',[.025,.035,.072],.035));e.position.set(s*.165,.43,.355);e.rotation.y=s*.28;h.add(e);return e});
 B.lids=[-1,1].map(s=>{const l=part('sphere',o.skin,[s*.165,.43,.362],[.23,.27,.14],[0,s*.28,0]);l.visible=false;h.add(l);return l});
 B.brows=[-1,1].map(s=>{const b=part('capsule',o.hair==='bald'?'#777':o.hair_color,[s*.17,.61,.375],[.09,.21,.09],[0,0,PI/2]);h.add(b);return b});
 const mouth=group(part('sphere','#5c1322',[0,0,0],[.25,.2,.06]),part('sphere','#ef6b7a',[0,-.045,.012],[.16,.08,.05]));mouth.position.set(0,.185,.362);mouth.rotation.x=.2;h.add(mouth);B.mouth=mouth;
 const smile=new THREE.Mesh(new THREE.TorusGeometry(.1,.016,8,20,PI),mat('#5c1322'));smile.rotation.z=PI;smile.position.set(0,.225,.385);h.add(smile);B.smile=smile;
 for(const s of[-1,1])h.add(part('sphere','#ff8f7a',[s*.27,.25,.295],[.13,.08,.05],[0,s*.6,0],{transparent:true,opacity:.35}));
 const hc=o.hair_color;
 if(o.hair!=='bald'&&!o.hat)h.add(part('halfsphere',hc,[0,.44,-.035],[.91,.8,.86],[-.22,0,0]));
 if(o.hat)h.add(part('sphere',hc,[0,.4,-.06],[.86,.72,.76]));
 if(o.hair==='short'&&!o.hat)for(let i=0;i<4;i++)h.add(part('sphere',hc,[-.21+i*.14,.72,.2],[.23,.17,.23]));
 if(o.hair==='bald')for(const s of[-1,1])h.add(part('sphere',hc,[s*.38,.36,-.08],[.15,.3,.42]));
 if(o.hair==='bun')h.add(part('sphere',hc,[0,.42,-.47],.36),part('torus','#fff8ee',[0,.42,-.44],[.46,.46,.55]));
 if(o.hair==='long')h.add(part('capsule',hc,[0,.05,-.3],[1.3,.95,.5]));
 if(o.hair==='plaits')for(const s of[-1,1])for(let i=0;i<4;i++)h.add(part('sphere',i===3?'#ff5f7e':hc,[s*.45,.2-i*.13,-.05],.17-i*.012));
 if(o.hat==='peta'){h.add(part('sphere',o.hat_color||'#fffaf0',[0,.74,-.02],[.98,.42,.92]));for(let i=0;i<3;i++)h.add(part('torus',i%2?'#ffc928':o.hat_color||'#fffaf0',[0,.67+i*.08,-.02],[1.06-i*.1,1-i*.1,.75],[PI/2+.12,0,0]));h.add(part('box','#ffc928',[.36,.94,.05],[.07,.3,.2],[0,0,-.35]))}
 if(o.hat==='cap')h.add(part('halfsphere',o.hat_color||'#2b6cb0',[0,.5,-.02],[.92,.72,.88]),part('cylinder',o.hat_color||'#2b6cb0',[0,.52,.36],[.62,.04,.5]));
 if(o.mustache)for(const s of[-1,1])h.add(part('sphere',hc,[s*.085,.25,.395],[.2,.075,.07],[0,s*.2,s*-.22]));
 if(o.beard)h.add(part('sphere',hc,[0,.1,.17],[.62,.34,.48]));
 if(o.glasses){for(const s of[-1,1])h.add(part('ring','#2a2a33',[s*.175,.43,.42],[.3,.3,.07],[0,s*.2,0]));h.add(part('cylinder','#2a2a33',[0,.44,.45],[.025,.1,.025],[0,0,PI/2]))}
 if(o.bindi)h.add(part('sphere','#d9232e',[0,.565,.365],.055));
 if(kid){h.scale.setScalar(1.18);root.scale.setScalar(.72*o.scale)}else root.scale.setScalar(o.scale);
 root.userData={rig:B,torso,body,spec:o};return root}

export function pose(p,{t,action='idle',emotion='happy',talk=0,seed=0}){
 const{rig:B,torso,body}=p.userData,w=t*2*PI,s=seed*1.7;
 body.position.y=0;body.rotation.set(0,0,0);torso.rotation.set(0,0,0);torso.scale.set(1,1+sin(w*.5+s)*.012,1);
 B.head.rotation.set(sin(w*.33+s)*.04+talk*.05,sin(w*.21+s)*.1,sin(w*.27+s)*.035);
 B.legs.forEach(l=>l.rotation.set(0,0,0));
 const arm=(i,x,z,f)=>{const q=B.arms[i];q.a.rotation.set(x,0,q.s*z);q.f.rotation.set(f,0,0)};
 arm(0,sin(w*.4+s)*.06,.16,-.2);arm(1,-sin(w*.4+s)*.06,.16,-.2);
 if(action==='talk'||(action==='idle'&&talk>.05)){arm(0,-.45+sin(w*.7+s)*.25,.25,-1.15+sin(w*.9)*.2);arm(1,-.5+sin(w*.6+1+s)*.28,.25,-1.1+cos(w*.8)*.22)}
 if(action==='wave'){const q=B.arms[1];q.a.rotation.set(0,0,2.5);q.f.rotation.set(0,0,sin(w*1.8)*.45+.2)}
 if(action==='point'){arm(1,-1.45+sin(w*.6)*.05,.55,-.08)}
 if(action==='cheer'){for(const q of B.arms){q.a.rotation.set(0,0,q.s*(2.65+sin(w*1.6)*.18));q.f.rotation.set(-.2,0,0)}body.position.y=abs(sin(w*.9))*.16}
 if(action==='jump'){const j=abs(sin(w*.75));body.position.y=j*.5;torso.scale.y=.94+j*.1;arm(0,-j,1.1,-.3);arm(1,-j,1.1,-.3)}
 if(action==='walk'){const k=sin(w*1.1);B.legs[0].rotation.x=k*.55;B.legs[1].rotation.x=-k*.55;arm(0,-k*.6,.14,-.35);arm(1,k*.6,.14,-.35);body.position.y=abs(cos(w*1.1))*.045}
 if(action==='think'){arm(1,-1.05,-.32,-1.85);B.head.rotation.x=-.1;B.head.rotation.z=.14}
 if(action==='namaste'){for(const q of B.arms){q.a.rotation.set(-.75,0,q.s*-.12);q.f.rotation.set(-1.25,0,q.s*-.62)}B.head.rotation.x=.12}
 if(action==='eat'){const k=(sin(w*.6)+1)/2;arm(1,-.7-k*.65,-.25*k,-1.2-k*.75)}
 if(action==='dance'){body.rotation.z=sin(w*.9)*.12;body.position.y=abs(sin(w*.9))*.1;arm(0,-.3,1.7+sin(w*.9)*.6,-.9);arm(1,-.3,1.7-sin(w*.9)*.6,-.9);B.legs[0].rotation.x=-max(0,sin(w*.9))*.5;B.legs[1].rotation.x=-max(0,-sin(w*.9))*.5}
 const E={happy:[0,0,1],surprised:[.1,0,1.22],sad:[.02,-.3,.92],angry:[-.045,.38,.92],excited:[.07,0,1.12]}[emotion]||[0,0,1];
 B.brows.forEach((b,i)=>{b.position.y=(p.userData.spec.hat?.585:.61)+E[0]+talk*.02;b.rotation.z=PI/2+(i?1:-1)*E[1]});
 const bl=(t*.31+seed*.37)%1<.035;B.eyes.forEach(e=>{e.scale.set(E[2],E[2],1);e.visible=!bl});B.lids.forEach(l=>l.visible=bl);
 const open=max(talk,emotion==='surprised'&&talk<.05?.55:0);B.mouth.visible=open>.07;B.mouth.scale.set(1-open*.2,.28+open*1.05,1);B.smile.visible=open<=.07;B.smile.rotation.z=(emotion==='sad'||emotion==='angry')?0:PI;B.smile.position.y=(emotion==='sad'||emotion==='angry')?.15:.225;
}

// ---------- one scene from film.json ----------
function particles(kind,r){const g=new THREE.Group(),n={petals:46,sparkle:40,rain:150,fireflies:34,confetti:80}[kind]||0,cols={petals:['#ff8fb8','#ffd23f','#ff9f43'],confetti:['#ff5f7e','#ffd23f','#4fc3f7','#7ddc6e'],sparkle:['#fff3b0'],fireflies:['#e8ff8a'],rain:['#cfe9ff']}[kind]||[];
 for(let i=0;i<n;i++){const c=cols[i%cols.length],glow=kind==='sparkle'||kind==='fireflies',m=part(kind==='confetti'?'box':'sphere',c,[0,0,0],kind==='rain'?[.018,.42,.018]:kind==='petals'?[.13,.03,.09]:kind==='confetti'?[.1,.1,.02]:.055,[0,0,0],glow?{emissive:c,emissiveIntensity:1.5}:{});m.castShadow=false;m.userData={x:(r()-.5)*7,y:r()*6,z:-4+r()*5.5,v:.4+r()*.5,p:r()*7};g.add(m)}
 g.userData.step=t=>g.children.forEach(m=>{const u=m.userData;if(kind==='rain')m.position.set(u.x,6-((u.y+t*11)%6),u.z);else if(kind==='sparkle'||kind==='fireflies'){m.position.set(u.x+sin(t+u.p)*.35,u.y*.7+sin(t*.8+u.p)*.25+.2,u.z);m.scale.setScalar(.03+.04*abs(sin(t*2+u.p)))}else{m.position.set(u.x+sin(t*1.4+u.p)*.4,6-((u.y+t*u.v*1.6)%6),u.z);m.rotation.set(t*2+u.p,t+u.p,t*1.5)}});return g}
export function buildScene(spec,cast,seed){
 const r=rng(seed),sc=new THREE.Scene(),time=spec.time||'day',night=time==='night',eve=time==='evening'||time==='morning',indoor=['kitchen','classroom','stage'].includes(spec.place);
 sc.background=sky(time);sc.fog=new THREE.Fog(SKY[time]?.[1]||'#cdeeff',indoor?40:14,indoor?90:46);
 sc.add(new THREE.HemisphereLight(night&&!indoor?'#8fa0ff':'#fff7ea',night&&!indoor?'#2c2f5e':'#c9a27a',night&&!indoor?1.25:1.75));
 const sun=new THREE.DirectionalLight(night&&!indoor?'#a9b8ff':eve&&!indoor?'#ffb070':'#fff1d8',night&&!indoor?1.3:2.5);sun.position.set(4,8,7);sun.castShadow=true;sun.shadow.mapSize.set(1024,1024);Object.assign(sun.shadow.camera,{left:-8,right:8,top:9,bottom:-5,near:.5,far:32});sun.shadow.bias=-.0006;sun.shadow.normalBias=.03;sun.shadow.radius=4;sc.add(sun);
 const place=new THREE.Group();(PLACES[spec.place]||PLACES.village)(place,r);sc.add(place);
 if(!indoor){if(night){sc.add(part('sphere','#fff7d6',[4,9.5,-24],2,[0,0,0],{emissive:'#fff2c0',emissiveIntensity:1}));for(let i=0;i<50;i++){const m=part('sphere','#fff',[(r()-.5)*40,6+r()*18,-30],.09,[0,0,0],{emissive:'#fff',emissiveIntensity:2});m.material.fog=false;m.castShadow=false;sc.add(m)}}
  else for(let i=0;i<6;i++){const c=group(part('sphere','#fff',[0,0,0],[2.4,1,1]),part('sphere','#fff',[1,.2,0],[1.6,1.2,1]),part('sphere','#fff',[-1,.1,0],[1.5,.8,1]));c.traverse(m=>m.castShadow=false);c.position.set(-13+i*5,8+r()*5,-21);c.userData.drift=.12+r()*.15;c.userData.x0=c.position.x;place.add(c)}}
 const props=(spec.props||[]).map(p=>{const o=p.custom?custom(p.custom):PROPS[p.name]?mk(p.name,r):null;if(!o)return null;o.position.set(p.x||0,p.y||0,p.z||0);o.scale.setScalar(p.scale||1);o.rotation.y=(p.turn||0)*PI/180;sc.add(o);return{o,p}}).filter(Boolean);
 const people=(spec.characters||[]).map((c,i)=>{const o=person({...(cast[c.id]||{}),...(c.look||{})});sc.add(o);return{o,c,i}});
 const fx=spec.effect?particles(spec.effect,r):null;if(fx)sc.add(fx);
 const sway=[];place.traverse(o=>{if(o.userData.sway||o.userData.wave||o.userData.drift)sway.push(o)});props.forEach(({o})=>{if(o.userData.sway||o.userData.wave)sway.push(o)});
 return{sc,props,people,fx,sway}}
// name: [from x,y,z], [to x,y,z], [look from], [look to]
const CAM={wide:[[0,2.1,8.2],[0,2,7.6],[0,1.45,0],[0,1.45,0]],medium:[[0,1.75,5.3],[.15,1.7,4.95],[0,1.2,0],[0,1.2,0]],close:[[.1,1.75,3.3],[0,1.72,3.05],[0,1.4,0],[0,1.4,0]],push_in:[[0,2.2,8],[0,1.75,4],[0,1.35,0],[0,1.35,0]],pull_out:[[0,1.75,3.6],[0,2.3,8.2],[0,1.4,0],[0,1.4,0]],pan_left:[[2.2,1.9,6.4],[-2.2,1.9,6.4],[1,1.3,0],[-1,1.3,0]],pan_right:[[-2.2,1.9,6.4],[2.2,1.9,6.4],[-1,1.3,0],[1,1.3,0]],low:[[.7,.45,5.4],[.2,.5,4.9],[0,1.7,0],[0,1.6,0]],top:[[0,5.6,5.8],[0,5,5],[0,.5,0],[0,.5,0]],orbit:null};
export function playScene(S,spec,cam,{t,u,talkOf}){
 for(const{o,c,i}of S.people){const walk=c.to_x!==undefined,k=walk?clamp(u/.7):0,x=walk?lerp(c.x||0,c.to_x,ease(k)):c.x||0,moving=walk&&k>0&&k<1;
  o.position.set(x,c.y||0,c.z||0);o.rotation.y=moving?Math.sign(c.to_x-(c.x||0))*1.2:(c.turn!==undefined?c.turn:clamp(-x*14,-30,30))*PI/180;
  pose(o,{t,action:moving?'walk':c.action||'idle',emotion:c.emotion||'happy',talk:talkOf(c.id),seed:i+1})}
 for(const{o,p}of S.props){if(p.motion==='spin')o.rotation.y=t*1.4;if(p.motion==='bob')o.position.y=(p.y||0)+sin(t*2.4)*.12;if(p.motion==='drive')o.position.x=lerp(p.x||0,p.to_x??-(p.x||0),u);if(p.motion==='pop')o.scale.setScalar((p.scale||1)*max(.001,1+2.2*Math.pow(clamp(t*2.6)-1,3)+1.2*Math.pow(clamp(t*2.6)-1,2)))}
 for(const o of S.sway){if(o.userData.sway)o.userData.sway.rotation.z=sin(t*1.3+o.position.x)*.05;if(o.userData.wave)o.userData.wave.rotation.y=sin(t*3)*.22;if(o.userData.drift)o.position.x=o.userData.x0+t*o.userData.drift}
 S.fx?.userData.step(t);
 const name=spec.camera||'medium',k=ease(u),who=S.people.find(q=>q.c.id===spec.speaker)||S.people[0],fx=spec.focus_x??(name==='close'&&who?who.o.position.x:0);
 if(name==='orbit'){const a=lerp(-.55,.55,k);cam.position.set(fx+sin(a)*6.2,2,cos(a)*6.2);cam.lookAt(fx,1.3,0)}
 else{const[a,b,c,d]=CAM[name]||CAM.medium,m=(p,q)=>p.map((v,i)=>lerp(v,q[i],k));const p=m(a,b),q=m(c,d);cam.position.set(p[0]+fx,p[1],p[2]);cam.lookAt(q[0]+fx,q[1],q[2])}
 // step back until the people in shot fit the tall frame ("crop":true switches this off)
 if(!spec.crop){const ps=(name==='close'&&who?[who]:S.people).filter(q=>abs(q.o.position.x-fx)<2.4);cam.updateMatrixWorld();cam.updateProjectionMatrix();
  for(let n=0;n<40;n++){const out=ps.some(({o})=>[-.5,.5].some(d=>abs(V.set(o.position.x+d,1.2,o.position.z).project(cam).x)>.97));if(!out)break;cam.translateZ(.15);cam.updateMatrixWorld()}}
}
const V=new THREE.Vector3();
export function makeRenderer(W,H){const r=new THREE.WebGLRenderer({antialias:true,preserveDrawingBuffer:true});r.setSize(W,H,false);r.shadowMap.enabled=true;r.shadowMap.type=THREE.PCFShadowMap;r.toneMapping=THREE.ACESFilmicToneMapping;r.toneMappingExposure=1.12;return r}
export async function create({job,film,W,H,loud}){
 if(!film)throw new Error('film.json is missing');
 if(film.scenes.length!==job.scenes.length)throw new Error(`film.json has ${film.scenes.length} scenes, job.json has ${job.scenes.length}`);
 film.scenes.forEach((s,i)=>{const bad=[];if(s.place&&!PLACES[s.place])bad.push('place '+s.place);if(s.camera&&!(s.camera in CAM))bad.push('camera '+s.camera);(s.props||[]).forEach(p=>{if(!p.custom&&!PROPS[p.name])bad.push('prop '+p.name)});if(bad.length)throw new Error(`scene ${i+1}: unknown ${bad.join(', ')}`)});
 const r=makeRenderer(W,H),cam=new THREE.PerspectiveCamera(42,W/H,.1,120),built=new Map(),cast={...(job.channel?.cast||{}),...(film.cast||{})};
 return{renderAt(t){
  let i=job.scenes.findIndex(s=>t<s.end);if(i<0)i=job.scenes.length-1;
  const s=job.scenes[i],spec=film.scenes[i];
  if(!built.has(i)){built.clear();built.set(i,buildScene(spec,cast,job.id+i))}
  const S=built.get(i),lt=t-s.start,who=spec.speaker||(spec.characters||[])[0]?.id;
  playScene(S,spec,cam,{t:lt,u:clamp(lt/(s.end-s.start)),talkOf:id=>id===who?loud(t):0});
  r.render(S.sc,cam);return r.domElement}}}
