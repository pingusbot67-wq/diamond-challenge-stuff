import * as T from './lib/three.module.min.js';
import {OrbitControls} from './lib/orbit.js';
const $=i=>document.getElementById(i),calm=matchMedia('(prefers-reduced-motion:reduce)').matches;
const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));

// ---------- The three prototypes
const side=p=>Math.sign(p.x)||1;
const D={
 'clip-on':{file:'clip',name:'Clip-On',line:'Two small pods that stick onto headphones you already own.',
  text:['Each pod holds a tiny microphone. Together they hear the room the way two ears do.','The easiest one to build: two printed parts and no soldering.'],
  facts:['3D printer needed (a school or library one works)','About 16 g of plastic','Uses your own headphones and laptop'],
  files:[['earmark-clip-on.step','Full 3D model','STEP file, opens in any CAD app'],['earmark-clip-on-print.3mf','3D print file','Both pods, ready for a printer app']],
  cam:[-.75,-1,.45],ex:{cushion:p=>[-side(p)*34,0,0],pad:p=>[side(p)*24,0,0],mic:p=>[side(p)*50,0,0],pod:p=>[side(p)*82,0,0],band:()=>[0,0,38],head:()=>[0,0,8]}},
 'sound-deck':{file:'deck',name:'Sound Deck',line:'A desk box with big buttons for picking which sounds to keep.',
  text:['Press a button to keep a sound. Press “Quiet now” to hush everything.','Try it: the buttons on the 3D model control the sound demo.'],
  facts:['No 3D printer and no soldering','Wood, 1/8 inch board and arcade buttons','Needs a saw and drill, with an adult'],play:true,
  files:[['earmark-sound-deck.step','Full 3D model','STEP file, opens in any CAD app'],['earmark-sound-deck-templates.pdf','Cutting templates','PDF, print at 100% size'],['sound-deck-label-sheet.pdf','Label sheet','PDF for the top, print at 100% size']],
  cam:[.35,-1,.95],ex:{base_screws:()=>[0,0,-120],feet:()=>[0,0,-92],bottom:()=>[0,0,-64],left_side:()=>[-55,0,0],right_side:()=>[55,0,0],front:()=>[0,-50,0],back:()=>[0,50,0],strip:()=>[0,28,14],board:()=>[0,-14,0],panel:()=>[0,-12,52],face:()=>[0,-22,92],quiet_nut:()=>[0,-6,24],sound_bodies:()=>[0,-34,140],mode_bodies:()=>[0,-34,140],quiet_body:()=>[0,-34,140],sound_keys:()=>[0,-44,178],mode_keys:()=>[0,-44,178],quiet:()=>[0,-44,178]}},
 'headset':{file:'headset',name:'Headset',line:'Low-cost earmuffs turned into a full Earmark headset.',
  text:['Soft foam covers small speakers inside each cup. Microphones sit outside, under printed caps.','It looks the most like a finished product.'],
  facts:['3D printer needed (a school or library one works)','About 65 g of plastic','Cables pull apart if they get caught'],
  files:[['earmark-headset.step','Full 3D model','STEP file, opens in any CAD app'],['earmark-headset-print.3mf','3D print file','Caps, hub box and lid']],
  cam:[-.75,-1,.45],ex:{shells:p=>[side(p)*62,0,0],liners:p=>[side(p)*30,0,0],speakers:p=>[side(p)*16,0,0],covers:p=>[side(p)*4,0,0],cushions:p=>[-side(p)*12,0,0],pads:p=>[side(p)*88,0,0],mics:p=>[side(p)*108,0,0],cap:p=>[side(p)*134,0,0],band:()=>[0,0,40],head_pad:()=>[0,0,8],adapter:()=>[0,-10,34],lid:()=>[0,-10,66],screws:()=>[0,-10,90]}}};
const offset=(d,id,p)=>{const k=Object.keys(d.ex).filter(k=>id.startsWith(k)).sort((a,b)=>b.length-a.length)[0];return new T.Vector3(...(k?d.ex[k](p):[0,0,0]))};

// ---------- 3D viewer
const cv=$('gl');let R=null;try{R=new T.WebGLRenderer({canvas:cv,antialias:true,alpha:true})}catch{}
const scene=new T.Scene(),cam=new T.PerspectiveCamera(30,1,1,8000);cam.up.set(0,0,1);
scene.add(new T.HemisphereLight(0xffffff,0xb9c4c4,2.1));const sun=new T.DirectionalLight(0xffffff,2);cam.add(sun);sun.position.set(-300,500,400);scene.add(cam);
const orb=new OrbitControls(cam,cv);orb.enableDamping=!calm;orb.enableZoom=false;orb.enablePan=false;orb.addEventListener('change',()=>wake());
let cur=null,key='',ex=0,exTo=0,step=-1,tab='about',hot=null,dirty=true;const wake=()=>{dirty=true};
const f32=s=>new Float32Array(Uint8Array.from(atob(s),c=>c.charCodeAt(0)).buffer),u32=s=>new Uint32Array(Uint8Array.from(atob(s),c=>c.charCodeAt(0)).buffer);
const cache={};
async function load(k){
  if(cache[k])return cache[k];
  const r=await fetch(`data/${D[k].file}.json`);if(!r.ok)throw 0;const j=await r.json(),g=new T.Group(),geo={},parts=[];
  for(const h in j.shapes){const s=j.shapes[h],b=new T.BufferGeometry();b.setAttribute('position',new T.BufferAttribute(f32(s.p),3));b.setAttribute('normal',new T.BufferAttribute(f32(s.n),3));b.setIndex(new T.BufferAttribute(u32(s.i),1));
    let at=0;const total=b.index.count,fc=[...s.fc].sort((a,c)=>a[0]-c[0]),cols=[null];for(const[f,n,c]of fc){if(f*3>at)b.addGroup(at,f*3-at,0);let m=cols.indexOf(c);if(m<0)m=cols.push(c)-1;b.addGroup(f*3,n*3,m);at=(f+n)*3}if(fc.length&&at<total)b.addGroup(at,total-at,0);
    b.computeBoundingBox();geo[h]={b,cols,e:fc.length?null:new T.EdgesGeometry(b,32)}}
  for(const x of j.bodies){const q=geo[x.shape],mat=c=>new T.MeshStandardMaterial({color:c,roughness:.72,polygonOffset:true,polygonOffsetFactor:1,polygonOffsetUnits:1});
    const ms=q.cols.map(c=>mat(c||x.c)),m=new T.Mesh(q.b,q.b.groups.length?ms:ms[0]),n=new T.Group();m.applyMatrix4(new T.Matrix4().fromArray(x.m));n.add(m);
    if(q.e){const l=new T.LineSegments(q.e,new T.LineBasicMaterial({color:0x22323a,transparent:true,opacity:.28}));l.applyMatrix4(m.matrix);n.add(l)}
    const c=q.b.boundingBox.getCenter(new T.Vector3()).applyMatrix4(m.matrix);m.userData.p=n;
    Object.assign(n.userData,{id:x.id,label:x.label,mat:x.mat,ms,off:offset(D[k],x.id,c),axis:new T.Vector3(0,0,1).transformDirection(m.matrix),push:0,pushTo:0,enter:0});parts.push(n);g.add(n)}
  return cache[k]={j,g,parts};
}
function fit(reset){
  if(!cur)return;const w=cv.clientWidth,h=cv.clientHeight,b=new T.Box3();
  for(const n of cur.parts)if(n.visible){const p=n.position.clone();n.position.copy(n.userData.off).multiplyScalar(exTo);n.updateMatrixWorld(true);b.expandByObject(n);n.position.copy(p)}
  if(b.isEmpty())return;const c=b.getCenter(new T.Vector3()),r=b.getSize(new T.Vector3()).length()/2,v=T.MathUtils.degToRad(cam.fov/2),d=r/Math.sin(Math.min(v,Math.atan(Math.tan(v)*w/h)))*.93;
  const dir=reset?new T.Vector3(...D[key].cam).normalize():cam.position.clone().sub(orb.target).normalize();
  cam.near=d/12;cam.far=d*5;cam.updateProjectionMatrix();orb.target.copy(c);cam.position.copy(c).addScaledVector(dir,d);orb.update();wake();
}
function size(){if(!R)return;const w=cv.clientWidth,h=cv.clientHeight;if(!w||!h)return;R.setPixelRatio(Math.min(devicePixelRatio,2));R.setSize(w,h,false);cam.aspect=w/h;cam.updateProjectionMatrix();fit(false)}
function visible(){
  const s=tab==='build'&&cur?cur.j.steps[step]:null;
  for(const n of cur.parts){const u=n.userData;n.visible=!s||s.show.includes(u.id);const isNew=!!s&&s.new.includes(u.id);u.enter=isNew&&!calm?1:0;
    u.ms.forEach(m=>m.emissive.set(isNew?0x1f8577:0).multiplyScalar(isNew?.35:0))}
}
function frame(){
  requestAnimationFrame(frame);if(!R||!cur)return;orb.update();let go=dirty;dirty=false;
  const near=(a,b,s)=>calm||Math.abs(a-b)<.002?b:a+(b-a)*s;
  if(ex!==exTo){ex=near(ex,exTo,.16);go=true}
  for(const n of cur.parts){const u=n.userData;if(u.enter){u.enter=near(u.enter,0,.07);go=true}if(u.push!==u.pushTo){u.push=near(u.push,u.pushTo,.35);go=true}
    n.position.copy(u.off).multiplyScalar(ex+u.enter*.8).addScaledVector(u.axis,u.push)}
  if(go)R.render(scene,cam);
}
const BTN={'sound_keys[0]':'k1','sound_keys[1]':'k4','sound_keys[2]':'music','mode_keys[0]':['k1','k4'],'mode_keys[1]':[],'mode_keys[2]':['k1'],quiet:[]};
const NAMES={'sound_keys[0]':'Voices','sound_keys[1]':'Door knock','sound_keys[2]':'Music','mode_keys[0]':'Class','mode_keys[1]':'Study','mode_keys[2]':'Lunch',quiet:'Quiet now'};
const ray=new T.Raycaster();
function hit(e){const b=cv.getBoundingClientRect();ray.setFromCamera(new T.Vector2((e.clientX-b.left)/b.width*2-1,1-(e.clientY-b.top)/b.height*2),cam);return ray.intersectObjects(cur.parts.filter(n=>n.visible).map(n=>n.children[0]),false)[0]?.object.userData.p}
let down=null;cv.addEventListener('pointerdown',e=>{down=[e.clientX,e.clientY]});
cv.addEventListener('pointermove',e=>{if(!cur||e.buttons||e.pointerType==='touch')return;const n=hit(e);cv.style.cursor=n&&key==='sound-deck'&&BTN[n.userData.id]?'pointer':'grab';if(n!==hot){hot=n;tip()}});
cv.addEventListener('pointerleave',()=>{hot=null;tip()});
cv.addEventListener('click',e=>{if(!cur||!down||Math.hypot(e.clientX-down[0],e.clientY-down[1])>6)return;const n=hit(e);hot=n;tip();if(n&&key==='sound-deck'&&BTN[n.userData.id])press(n)});
function press(n){const u=n.userData;u.pushTo=u.id==='quiet'?-2.4:-4;wake();setTimeout(()=>{u.pushTo=0;wake()},170);
  const a=BTN[u.id];if(a==='music'){$('tip').textContent='Music: there is no music in this recording';return}
  const l=typeof a==='string'?L.map(x=>x.id===a?{id:x.id,k:on?!x.keep:true}:{id:x.id,k:on&&x.keep}):L.map(x=>({id:x.id,k:a.includes(x.id)}));
  l.forEach(q=>{L.find(x=>x.id===q.id).keep=q.k});on=true;ui();$('tip').textContent=NAMES[u.id]+': '+$('say').textContent}
function tip(){if(!cur)return;$('tip').textContent=hot?(key==='sound-deck'&&NAMES[hot.userData.id]&&tab!=='build'?NAMES[hot.userData.id]+' button. Press it':`${hot.userData.label} (${hot.userData.mat})`):key==='sound-deck'?'Drag to turn it. Press the buttons':'Drag to turn it. Point at a part to name it'}

// ---------- Side panel
const TABS=[['about','About'],['build','Build it'],['files','Files']];
$('pick').innerHTML=Object.entries(D).map(([k,d])=>`<button role="tab" data-k="${k}">${d.name}</button>`).join('');
$('tabs').innerHTML=TABS.map(([k,n])=>`<button role="tab" data-t="${k}">${n}</button>`).join('');
function panel(focus){
  const d=D[key],P=$('panel');document.querySelectorAll('[data-k]').forEach(b=>b.setAttribute('aria-selected',b.dataset.k===key));document.querySelectorAll('[data-t]').forEach(b=>b.setAttribute('aria-selected',b.dataset.t===tab));
  if(tab==='about')P.innerHTML=`<h2>${d.name}</h2><p><strong>${d.line}</strong></p>${d.text.map(t=>`<p>${t}</p>`).join('')}<ul>${d.facts.map(t=>`<li>${t}</li>`).join('')}</ul>${d.play?'<button class="go" id="go2"></button>':''}`;
  if(tab==='files')P.innerHTML=`<h2>Files</h2>${d.files.map(f=>`<a class="dl" href="files/${f[0]}" download>${f[1]}<small>${f[2]}</small></a>`).join('')}<p>Nothing here has been built or tested yet. Have someone qualified check the design before anyone uses it.</p>`;
  if(tab==='build'){if(!cur){P.innerHTML='<p>Loading</p>';return}const S=cur.j.steps;
    if(step<0)P.innerHTML=`<h2>What you need</h2><ul>${cur.j.buy.map(b=>`<li>${b[1]>1?b[1]+' × ':''}${esc(b[0])}${b[2]?`<br><small>${esc(b[2])}</small>`:''}</li>`).join('')}<li>A laptop</li></ul><h3>Tools</h3><ul>${cur.j.tools.map(t=>`<li>${esc(t)}</li>`).join('')}</ul><div class="step"><button class="go" id="next">Start building</button></div>`;
    else{const s=S[step];P.innerHTML=`<p class="count">Step ${step+1} of ${S.length}</p><h2>${esc(s.t)}</h2><div class="note">${s.n.split('\n').filter(Boolean).map(t=>`<p>${esc(t)}</p>`).join('')}</div><div class="step"><button id="prev">Back</button><button class="go" id="next" ${step===S.length-1?'disabled':''}>Next step</button></div><ol class="all">${S.map((x,i)=>`<li><button data-s="${i}" aria-current="${i===step}">${esc(x.t)}</button></li>`).join('')}</ol>`}
    P.scrollTop=0;if(focus)$(step===S.length-1?'prev':'next')?.focus({preventScroll:true})}
  if($('go2'))$('go2').textContent=playing?'Pause the sound':'Play the sound';
}
function goStep(i){step=i;visible();ex=exTo=0;$('ex').value=0;panel(true);fit(false);
  if(innerWidth<=860)$('gl').scrollIntoView({block:'start'})}
$('panel').addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;if(b.id==='next')goStep(step+1);if(b.id==='prev')goStep(step-1);if(b.dataset.s)goStep(+b.dataset.s);if(b.id==='go2')toggle()});
$('tabs').addEventListener('click',e=>{const t=e.target.dataset.t;if(!t)return;tab=t;step=-1;panel();if(cur){visible();fit(false);tip()}});
$('pick').addEventListener('click',e=>{const k=e.target.dataset.k;if(k){history.replaceState(null,'','#'+k);show(k)}});
$('ex').oninput=e=>{exTo=+e.target.value;fit(false)};$('reset').onclick=()=>{exTo=0;$('ex').value=0;fit(true)};
async function show(k){
  if(k===key)return;key=k;step=-1;tab='about';if(cur)scene.remove(cur.g);cur=null;hot=null;ex=exTo=0;$('ex').value=0;panel();if(R)R.clear();
  $('tip').textContent='Loading the 3D model';
  try{const c=await load(k);if(key!==k)return;cur=c;scene.add(c.g);visible();size();fit(true);if(R)tip();else $('tip').textContent='Your browser can’t show 3D. The guide and files still work.';panel()}
  catch{if(key===k)$('tip').textContent='The 3D model didn’t load. Refresh to try again.'}
}
const fromHash=()=>{const h=location.hash.slice(1);if(D[h]){show(h);$('prototypes').scrollIntoView()}else if(!key)show('headset')};
addEventListener('hashchange',fromHash);

// ---------- Sound demo
const L=[{id:'k1',name:'Voice',keep:true,color:'#1f8577'},{id:'k4',name:'Door knock',keep:false,color:'#d9643a'},{id:'k2',name:'Typing',keep:false,color:'#586870'}];
let ctx,buf={},gain={},src=[],on=false,playing=false,t0=0,at=0,peaks={},dur=1,ready=false;
$('lanes').innerHTML=L.map((l,i)=>`<div class="lane"><button class="k" role="switch" id="b${i}"><i></i><span>${l.name}</span></button><canvas id="c${i}"></canvas></div>`).join('');
const pos=()=>playing?Math.max(0,ctx.currentTime-t0)%dur:at;
function ui(){
  $('on').setAttribute('aria-checked',on);$('on').lastChild.textContent=on?'Earmark is on':'Earmark is off';L.forEach((l,i)=>$('b'+i).setAttribute('aria-checked',l.keep));
  const k=L.filter(l=>l.keep).map(l=>l.name.toLowerCase());$('say').textContent=(playing?'You are hearing ':'You will hear ')+(!on?'everything in the room.':k.length?k.join(' and ')+'.':'nothing. Everything is quiet.');
  if(ready){const set=(q,v)=>gain[q].gain.setTargetAtTime(v,ctx.currentTime,.02);set('mix',on?0:1);for(const l of L)set(l.id,on&&l.keep?1:0)}
  $('play').textContent=!ready?'Loading':playing?'Pause':'Play';if($('go2'))$('go2').textContent=playing?'Pause the sound':'Play the sound';draw();
}
function draw(){L.forEach((l,i)=>{const c=$('c'+i),w=c.clientWidth,h=c.clientHeight,r=devicePixelRatio||1;if(c.width!==Math.round(w*r)||c.height!==Math.round(h*r)){c.width=Math.round(w*r);c.height=Math.round(h*r)}
  const g=c.getContext('2d');g.setTransform(r,0,0,r,0,0);g.clearRect(0,0,w,h);const p=peaks[l.id];if(!p)return;const n=Math.floor(w/4),x=pos()/dur*w;
  for(let j=0;j<n;j++){let m=0;for(let q=Math.floor(j/n*p.length);q<(j+1)/n*p.length;q++)m=Math.max(m,p[q]);const b=Math.max(2,m*h*.94);g.globalAlpha=!on||l.keep?(j*4<x?1:.5):.18;g.fillStyle=l.color;g.fillRect(j*4,(h-b)/2,2.6,b)}
  g.globalAlpha=1;g.fillStyle='#22323a';g.fillRect(Math.min(x,w-2),0,2,h)})}
function stop(){src.forEach(s=>s.stop());src=[];at=pos();playing=false}
function start(p){t0=ctx.currentTime+.03-p;src=Object.keys(buf).map(k=>{const s=ctx.createBufferSource();s.buffer=buf[k];s.loop=true;s.loopEnd=dur;s.connect(gain[k]);s.start(ctx.currentTime+.03,p);return s});playing=true;tick()}
function tick(){if(playing){draw();requestAnimationFrame(tick)}}
async function toggle(){if(!ready)return;await ctx.resume();playing?stop():start(at);ui()}
$('play').onclick=toggle;$('on').onclick=()=>{on=!on;ui()};$('quiet').onclick=()=>{on=true;L.forEach(l=>l.keep=false);ui()};
L.forEach((l,i)=>{$('b'+i).onclick=()=>{l.keep=!l.keep;on=true;ui()};$('c'+i).onclick=e=>{if(!ready)return;const p=e.offsetX/e.target.clientWidth*dur;if(playing){stop();start(p)}else{at=p;draw()}}});
async function sound(){
  ctx=new (window.AudioContext||window.webkitAudioContext)();
  await Promise.all(['mix','k1','k2','k4'].map(async k=>{const r=await fetch(`audio/${k}.mp3`);if(!r.ok)throw 0;buf[k]=await ctx.decodeAudioData(await r.arrayBuffer());const g=gain[k]=ctx.createGain();g.gain.value=k==='mix'?1:0;g.connect(ctx.destination)}));
  dur=Math.min(...Object.values(buf).map(b=>b.duration));let top=0;
  for(const l of L){const a=buf[l.id].getChannelData(0),b=buf[l.id].getChannelData(1),n=600,s=Math.floor(a.length/n);peaks[l.id]=Array.from({length:n},(_,i)=>{let m=0;for(let j=i*s;j<(i+1)*s;j+=3)m=Math.max(m,Math.abs(a[j]),Math.abs(b[j]));top=Math.max(top,m);return m})}
  for(const k in peaks)peaks[k]=peaks[k].map(x=>Math.sqrt(x/top));ready=true;$('play').disabled=false;ui();
}
ui();new ResizeObserver(()=>{size();draw()}).observe($('gl'));new ResizeObserver(draw).observe($('lanes'));frame();fromHash();
sound().catch(()=>{$('play').textContent='Sound didn’t load'});
window.__t={get s(){return{key,tab,step,ex,on,playing,ready,parts:cur?.parts.filter(n=>n.visible).length,keep:L.filter(l=>l.keep).map(l=>l.id),gain:Object.fromEntries(Object.entries(gain).map(([k,g])=>[k,+g.gain.value.toFixed(2)]))}},at:id=>{const n=cur.parts.find(p=>p.userData.id===id),c=new T.Box3().setFromObject(n).getCenter(new T.Vector3()).addScaledVector(n.userData.axis,3).project(cam),b=cv.getBoundingClientRect();return[b.left+(c.x+1)/2*b.width,b.top+(1-c.y)/2*b.height]}};
