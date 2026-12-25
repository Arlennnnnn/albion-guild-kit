/* 拆包动效：_blindbox_design/拆包动效.html 的原代码搬过来，改成成员站里的全屏层。
   GUILDKIT_PACK.open(list,{onClose}) —— list 是 GUILDKIT_FACES.build() 的结果（服务器已经定好、已经收进卡册的卡），1 张或 5 张。
   和原稿的区别：卡由服务器给，不再本地随机；张数可以是 1；多了“限量”翻卡档（同隐藏的蓄力，白红配色）；关掉时清理全部监听和循环。 */
(function(){
const snd={on:(()=>{try{return localStorage.getItem('guildkit-pack-sound')!=='0'}catch(_){return true}})()};
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let current=null;
function open(LIST,opts={}){
 if(current)current();
 const NC=LIST.length;let alive=true;const offs=[];
 const on=(t,ev,f,o)=>{t.addEventListener(ev,f,o);offs.push(()=>t.removeEventListener(ev,f,o))};
 const root=document.createElement('div');root.id='jpk';root.setAttribute('role','dialog');root.setAttribute('aria-modal','true');root.setAttribute('aria-label',T('拆卡','拆卡','Open pack','เปิดซอง','카드팩 열기','Mở gói'));
 root.innerHTML=HTML();document.body.appendChild(root);
 const prevOverflow=document.documentElement.style.overflow;document.documentElement.style.overflow='hidden';
 function close(){if(!alive)return;alive=false;S.run++;offs.forEach(f=>f());try{AC&&AC.close()}catch(_){}root.remove();document.documentElement.style.overflow=prevOverflow;current=null;opts.onClose&&opts.onClose()}
 current=close;
 on(document,'keydown',e=>{if(e.key!=='Escape')return;if(S.phase==='inspect')putBack();else if(S.phase==='spread'||S.phase==='idle'||!cards.some(c=>!c.rev))close()});
 root.querySelector('#snd').textContent=snd.on?T('音效 开','音效 開','Sound on','เสียง เปิด','효과음 켬','Âm thanh bật'):T('音效 关','音效 關','Sound off','เสียง ปิด','효과음 끔','Âm thanh tắt');root.querySelector('#snd').setAttribute('aria-pressed',snd.on);

const $=s=>root.querySelector(s);
const stage=$('#stage'),layer=$('#layer'),rail=$('#rail'),titleEl=$('#title');
const reduce=matchMedia('(prefers-reduced-motion: reduce)').matches;
const clamp=(v,a=0,b=1)=>Math.max(a,Math.min(b,v)),lerp=(a,b,t)=>a+(b-a)*t,sstep=(a,b,v)=>{const t=clamp((v-a)/(b-a));return t*t*(3-2*t)};
const PW=260,PH=365,CW=218,CH=316;
const S={W:0,H:0,u:1,dpr:1,phase:'',run:0,snd:snd.on,ptr:{x:-1e4,y:-1e4,inside:false,touch:false,t:0}};
const buzz=p=>{try{if(!reduce&&navigator.vibrate)navigator.vibrate(p)}catch(e){}};
const cap=(el,e)=>{try{el.setPointerCapture(e.pointerId)}catch(_){}};

/* ---------- 声音：Web Audio 现场合成 ---------- */
let AC=null;
const ac=()=>{if(!S.snd)return null;try{AC=AC||new (window.AudioContext||window.webkitAudioContext)();if(AC.state==='suspended')AC.resume()}catch(e){AC=null}return AC};
function noise(d,g,f1,f2,q=1){const a=ac();if(!a)return;const t=a.currentTime,n=a.createBuffer(1,Math.max(1,a.sampleRate*d|0),a.sampleRate),c=n.getChannelData(0);for(let i=0;i<c.length;i++)c[i]=(Math.random()*2-1)*(Math.random()<.3?1:.4);const s=a.createBufferSource(),bp=a.createBiquadFilter(),v=a.createGain();s.buffer=n;bp.type='bandpass';bp.Q.value=q;bp.frequency.setValueAtTime(f1,t);bp.frequency.exponentialRampToValueAtTime(f2,t+d);v.gain.setValueAtTime(g,t);v.gain.exponentialRampToValueAtTime(.0001,t+d);s.connect(bp).connect(v).connect(a.destination);s.start(t)}
function tone(f,d,g,f2,type='sine',dl=0){const a=ac();if(!a)return;const t=a.currentTime+dl,o=a.createOscillator(),v=a.createGain();o.type=type;o.frequency.setValueAtTime(f,t);if(f2)o.frequency.exponentialRampToValueAtTime(f2,t+d);v.gain.setValueAtTime(0,t);v.gain.linearRampToValueAtTime(g,t+.008);v.gain.exponentialRampToValueAtTime(.0001,t+d);o.connect(v).connect(a.destination);o.start(t);o.stop(t+d+.02)}
const sfx={crackle:v=>noise(.05+Math.random()*.04,.05+v*.12,2600+Math.random()*1800,1800,4),
 rip:()=>{noise(.32,.38,900,5200,.8);noise(.18,.2,4000,2000,2)},pop:()=>{tone(150,.35,.4,55);noise(.25,.25,300,1200,.7)},
 whoosh:()=>noise(.5,.14,260,2400,.6),land:i=>{noise(.06,.1,2200,1400,3);tone(600+i*80,.12,.03,0,'triangle')}};

/* ---------- 背景：暗红旋涡 + 冲击波（WebGL） ---------- */
const bg=$('#bg');let gl=null,U={},shock={x:0,y:0,t0:-1e5,a:0},glow=0;
try{gl=bg.getContext('webgl',{antialias:false})}catch(e){}
if(gl){const sh=(t,s)=>{const o=gl.createShader(t);gl.shaderSource(o,s);gl.compileShader(o);return o};const pr=gl.createProgram();
 gl.attachShader(pr,sh(gl.VERTEX_SHADER,'attribute vec2 a;void main(){gl_Position=vec4(a,0.,1.);}'));
 gl.attachShader(pr,sh(gl.FRAGMENT_SHADER,`precision highp float;uniform vec2 R;uniform float T;uniform vec3 K;uniform float A;uniform float G;uniform vec3 C;
 float h(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
 float n(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h(i),h(i+vec2(1.,0.)),f.x),mix(h(i+vec2(0.,1.)),h(i+1.),f.x),f.y);}
 float fbm(vec2 p){float v=0.,a=.5;for(int i=0;i<5;i++){v+=a*n(p);p=p*2.03+vec2(1.7,9.2);a*=.5;}return v;}
 void main(){vec2 uv=gl_FragCoord.xy/R.y;vec2 c=vec2(R.x/R.y*.5,.55);
  vec2 kp=K.xy/R.y;float age=K.z;vec2 dv=uv-kp;float d=length(dv);
  float wave=exp(-pow((d-age*1.1)*11.,2.))*A*(1.-clamp(age/1.2,0.,1.));
  uv+=normalize(dv+1e-4)*wave*.08;
  vec2 p=(uv-c)*2.1;float r=length(p);float an=r*1.4-T*.07;p=mat2(cos(an),-sin(an),sin(an),cos(an))*p;
  vec2 q=vec2(fbm(p+T*.025),fbm(p+vec2(5.2,1.3)-T*.02));float f=fbm(p*1.25+3.2*q+T*.015);
  float band=smoothstep(.42,.78,f)*(.55+.45*sin(f*20.+T*.25));
  vec3 col=mix(vec3(.05,.02,.02),vec3(.42,.07,.08),smoothstep(.28,.82,f));
  col=mix(col,vec3(.85,.23,.25),band*.55);col+=vec3(.95,.88,.84)*pow(max(0.,band-.5),3.)*.8;
  col+=vec3(1.,.85,.85)*wave*.9+C*G*exp(-r*1.3);col*=1.-.55*smoothstep(.55,1.75,r);
  gl_FragColor=vec4(col,1.);}`));
 gl.linkProgram(pr);gl.useProgram(pr);gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer());gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,3,-1,-1,3]),gl.STATIC_DRAW);
 const loc=gl.getAttribLocation(pr,'a');gl.enableVertexAttribArray(loc);gl.vertexAttribPointer(loc,2,gl.FLOAT,false,0,0);['R','T','K','A','G','C'].forEach(k=>U[k]=gl.getUniformLocation(pr,k))}
else bg.style.background='radial-gradient(circle at 50% 50%,#6b1418,#0b0909 70%)';

/* ---------- 粒子（撕开时的碎屑和光点） ---------- */
const fx=$('#fx'),fc=fx.getContext('2d');let P=[];
function spark(x,y,n,sp,col,kind='dot'){for(let i=0;i<n;i++){const a=-Math.PI/2+(Math.random()-.5)*Math.PI*1.4,v=(2+Math.random()*7)*sp*S.u;P.push({x,y,vx:Math.cos(a)*v,vy:Math.sin(a)*v,life:1,dec:.012+Math.random()*.02,s:(kind==='chip'?2+Math.random()*4:.8+Math.random()*2)*S.u,c:col,kind,r:Math.random()*6})}}

/* ---------- 卡包的美术（离屏画一次） ---------- */
let ART=null,BACK='';
function rr(c,x,y,w,h,r){c.beginPath();c.moveTo(x+r,y);c.arcTo(x+w,y,x+w,y+h,r);c.arcTo(x+w,y+h,x,y+h,r);c.arcTo(x,y+h,x,y,r);c.arcTo(x,y,x+w,y,r);c.closePath()}
const makeArt=R=>GUILDKIT_ART.pack(R,NC);
const makeBack=()=>GUILDKIT_ART.back(2).toDataURL();

/* ---------- 撕口路径：97 个采样点，随机锯齿，拖动时被手指带偏 ---------- */
function makePath(){const N=96,base=new Float32Array(N+1),jit=new Float32Array(N+1),bend=new Float32Array(N+1),y=new Float32Array(N+1);let w=0;const b0=44+Math.random()*6,tilt=(Math.random()-.5)*10,ph=Math.random()*6.3;
 for(let i=0;i<=N;i++){const t=i/N*2-1;w=clamp(w+(Math.random()-.5)*.5+(Math.random()<.05?(Math.random()-.5)*3:0),-3,3);base[i]=b0+tilt*t+3*Math.sin(t*2.4+ph)+w;jit[i]=(Math.random()-.5)*.9+(Math.random()<.14?(Math.random()-.5)*2.4:0)}
 const calc=()=>{for(let i=0;i<=N;i++)y[i]=clamp(base[i]+bend[i],30,84)+jit[i]};calc();
 return{y,N,steer(p,dir,slope){const i=Math.round((dir>0?p:1-p)*N);for(let j=i+dir;j>=0&&j<=N;j+=dir)bend[j]=bend[i]+slope*Math.abs(j-i)*PW/N;calc()},at(x){const f=clamp(x/PW)*N,i=Math.min(N-1,Math.floor(f));return y[i]+(y[i+1]-y[i])*(f-i)}}}

/* ---------- 弹簧 ---------- */
const KEYS=['x','y','z','rx','ry','rz','s'];
function springStep(cur,vel,tgt,dt){const w=2*Math.PI/.5,z=.78,n=Math.max(1,Math.ceil(dt*240)),h=dt/n;for(let k=0;k<n;k++)for(const key of KEYS){vel[key]+=(w*w*(tgt[key]-cur[key])-2*z*w*vel[key])*h;cur[key]+=vel[key]*h}}
const pose=o=>`translate3d(${o.x}px,${o.y}px,${o.z||0}px) rotateZ(${o.rz||0}deg) rotateX(${o.rx||0}deg) rotateY(${o.ry||0}deg) scale(${o.s})`;

/* ---------- 布局 ---------- */
let pk=null,cards=[];
function fit(){S.W=innerWidth;S.H=innerHeight;S.dpr=Math.min(2,devicePixelRatio||1);S.u=Math.min(1.45,S.H/760,S.W/400);
 fx.width=S.W*S.dpr;fx.height=S.H*S.dpr;bg.width=Math.round(S.W/2);bg.height=Math.round(S.H/2);
 const top=Math.max(72,S.H*.08);$('#eyebrow').style.top=top+'px';titleEl.style.top=(S.H*.48+PH*S.u*.5+26*S.u)+'px';
 rail.style.top=(S.H-Math.max(78,S.H*.1))+'px';$('#again').style.top=(S.H-Math.max(80,S.H*.1))+'px';$('#flipall').style.top=(S.H-Math.max(80,S.H*.1))+'px';
 if(pk)pk.R=0}
on(window,'resize',()=>{clearTimeout(fit.t);fit.t=setTimeout(()=>{fit();cards.forEach(c=>c.slotDirty=1)},80)});
const packCenter=()=>({x:S.W/2,y:S.H*.48});
function slot(i){const n=NC,c=i-(n-1)/2;
 if(n===1){const s=Math.min(1.25*S.u,(S.H*.55)/CH,(S.W-60)/CW);return{x:S.W/2,y:S.H*.5,z:0,rx:0,ry:0,rz:0,s}}
 if(S.W<S.H*.85&&n===5){ // 手机：二一二 X 形
  const w=Math.min((S.W-36)/2.08,(S.H*.62)/(2.72*1.45)),s=w/CW,[a,b,r]=[[-1,-1,-4],[1,-1,4],[0,0,0],[-1,1,3],[1,1,-3]][i];
  return{x:S.W/2+a*(w/2+6),y:S.H*.5+b*w*1.45*.82,z:a||b?0:50,rx:0,ry:0,rz:r,s}}
 const s=clamp((S.W-60)/(CW*(1+(n-1)*1.08)),.5,1)*Math.min(1.15,S.u),w=CW*s,d=Math.min(w*1.08,(S.W-48-w)/Math.max(1,n-1)),tight=d<w;
 return{x:S.W/2+c*d,y:S.H*.5+c*c*(tight?9:6)*s,z:tight?c*40:0,rx:0,ry:0,rz:c*(tight?7:2.5),s}}

/* ---------- 1. 卡包 ---------- */
function build(){
 S.run++;S.phase='idle';P=[];glow=0;layer.innerHTML='';cards=[];titleEl.style.opacity=1;titleEl.innerHTML='<b>SEASON 35</b><span>'+T('横向拖过卡包顶部，把它撕开','橫向拖過卡包頂部，把它撕開','Drag across the top of the pack to tear it open','ลากผ่านด้านบนของซองเพื่อฉีกเปิด','팩 윗부분을 가로로 끌어서 뜯으세요','Kéo ngang qua đầu gói để xé mở')+'</span>';
 rail.style.opacity=1;rail.style.pointerEvents='auto';rail.style.setProperty('--p',0);$('#again').classList.remove('on');$('#flipall').classList.remove('on');S.busy=false;
 const el=document.createElement('div');el.className='pack';el.tabIndex=0;el.setAttribute('role','button');el.setAttribute('aria-label',T('卡包：横向拖动顶部撕开，或按回车','卡包：橫向拖動頂部撕開，或按 Enter','Pack: drag across the top to tear it, or press Enter','ซอง: ลากด้านบนเพื่อฉีก หรือกด Enter','카드팩: 윗부분을 가로로 끌거나 Enter를 누르세요','Gói thẻ: kéo ngang đầu gói để xé, hoặc nhấn Enter'));
 el.innerHTML='<div class="pglow"></div><canvas id="beam"></canvas><canvas class="body"></canvas><canvas class="strip"></canvas><button class="hit" tabindex="-1" aria-hidden="true"></button><button class="hitb" tabindex="-1" aria-hidden="true"></button>';
 // 包里的 5 张卡背（被包身和封条挡住，只在撕口处露出来）
 const deal=LIST;
 for(let i=0;i<NC;i++){const c=document.createElement('div');const data=deal[i];c.className='jc tw t-'+(data.t??1);
  c.innerHTML='<div class="aura"></div>'+[1.6,.8,0,-.8,-1.6].map(z=>`<div class="ed" style="transform:translateZ(${z}px)"></div>`).join('')+'<div class="bk"></div><div class="face">'+data.html+'</div>';
  c.style.setProperty('--art',`url(${BACK})`);c.style.setProperty('--ac',RC[data.fx].css);c.style.setProperty('--ao',RC[data.fx].ao);c.style.zIndex=0;el.insertBefore(c,el.firstChild);
  const o={el:c,i,cur:null,vel:null,data,cf:c.querySelector('.cf'),rev:false};HOLO.fx(o.cf,{r:data.r,img:data.img});cards.push(o)}
 cards.forEach((c,k)=>{c.inPack={x:(PW-CW)/2+(k-(NC-1)/2)*.6,y:30-k*.8};c.el.style.transform=`translate(${c.inPack.x}px,${c.inPack.y}px)`});
 el.prepend(el.querySelector('.pglow'));const floor=document.createElement('div');floor.className='pfloor';layer.append(floor,el);
 pk={floor,glow:el.querySelector('.pglow'),el,body:el.querySelector('.body'),strip:el.querySelector('.strip'),beam:el.querySelector('#beam'),R:0,path:makePath(),p:0,dir:1,tug:0,tugV:0,tx:0,ty:0,itx:0,ity:0,
  x:0,y:0,rx:0,ry:0,rz:0,s:1,t0:performance.now(),stripT:null,bodyFall:null,dissolve:0,beamA:0,flash:0};
 bindPack();
}
function sizeCanvases(){const R=Math.min(3,S.dpr*S.u*1.05);if(pk.R===R)return;pk.R=R;ART=makeArt(R);[pk.body,pk.strip].forEach(c=>{c.width=PW*R;c.height=PH*R});pk.beam.width=360*S.dpr;pk.beam.height=235*S.dpr}
function pathPoly(c,upper){const {y,N}=pk.path;c.beginPath();if(upper){c.moveTo(0,-10);c.lineTo(PW,-10);for(let i=N;i>=0;i--)c.lineTo(i/N*PW,y[i])}else{c.moveTo(0,y[0]);for(let i=1;i<=N;i++)c.lineTo(i/N*PW,y[i]);c.lineTo(PW,PH+10);c.lineTo(0,PH+10)}c.closePath()}
const BLK=new Float32Array(Math.ceil(PW/6)*Math.ceil(PH/6)).map(()=>Math.random());
function drawPack(now){
 sizeCanvases();const R=pk.R,p=pk.p,dir=pk.dir,{y,N}=pk.path;
 const holoLight={mx:clamp(.5+pk.ry/36),my:clamp(.5-pk.rx/26),hl:Math.min(1,Math.hypot(pk.rx/14,pk.ry/22)),t:now/1000};
 for(const which of ['body','strip']){const cv=pk[which],c=cv.getContext('2d');c.setTransform(R,0,0,R,0,0);c.clearRect(-5,-5,PW+10,PH+10);
  c.save();pathPoly(c,which==='strip');c.clip();c.drawImage(ART,0,0,PW,PH);
  // 全息：蚀刻、光斑、双层扫光、星闪，光的位置跟着卡包倾斜走
  GUILDKIT_ART.holo(c,holoLight,ART);
  // 撕开的那一段：白色纤维毛边 + 开口阴影
  if(p>0){const a=dir>0?0:Math.round((1-p)*N),b=dir>0?Math.round(p*N):N;c.lineWidth=1.6;c.strokeStyle='rgba(243,239,232,.85)';c.beginPath();for(let i=a;i<=b;i++){const xx=i/N*PW,yy=y[i]+(which==='body'?1:-1)*(.6+((i*37)%5)*.25);i===a?c.moveTo(xx,yy):c.lineTo(xx,yy)}c.stroke();
   if(which==='body'){c.save();for(let i=a;i<b;i+=2){const xx=i/N*PW;const gg=c.createLinearGradient(0,y[i],0,y[i]+10);gg.addColorStop(0,'rgba(0,0,0,.4)');gg.addColorStop(1,'rgba(0,0,0,0)');c.fillStyle=gg;c.fillRect(xx,y[i],PW/N*2+.5,10)}
    const fl=.8+.2*Math.sin(now/45)*Math.sin(now/71),A=Math.min(1,p*3)*fl;c.globalCompositeOperation='lighter';c.lineCap='round';
    const line=(w,col,blur)=>{c.lineWidth=w;c.strokeStyle=col;c.shadowColor='rgba(255,74,82,.95)';c.shadowBlur=blur;c.beginPath();for(let i=a;i<=b;i++){const xx=i/N*PW,yy=y[i]+1.2;i===a?c.moveTo(xx,yy):c.lineTo(xx,yy)}c.stroke()};
    for(let i=a;i<b;i+=2){const xx=i/N*PW,gl=c.createLinearGradient(0,y[i],0,y[i]+22);gl.addColorStop(0,`rgba(255,190,196,${.7*A})`);gl.addColorStop(.3,`rgba(255,74,82,${.35*A})`);gl.addColorStop(1,'rgba(255,74,82,0)');c.fillStyle=gl;c.fillRect(xx,y[i],PW/N*2+.5,22)}
    line(9,`rgba(255,74,82,${.6*A})`,18);line(3.2,`rgba(255,244,245,${A})`,10);
    const ti=dir>0?b:a,tx=ti/N*PW,ty=y[ti]+1,tg=c.createRadialGradient(tx,ty,0,tx,ty,26);tg.addColorStop(0,`rgba(255,255,255,${.95*A})`);tg.addColorStop(.25,`rgba(255,150,158,${.55*A})`);tg.addColorStop(1,'rgba(255,74,82,0)');c.shadowBlur=0;c.fillStyle=tg;c.fillRect(tx-26,ty-26,52,52);
    c.restore()}
   else{const fl=.8+.2*Math.sin(now/45)*Math.sin(now/71),A=Math.min(1,p*3)*fl;c.save();c.globalCompositeOperation='lighter';
    for(let i=a;i<b;i+=2){const xx=i/N*PW,gl=c.createLinearGradient(0,y[i],0,y[i]-18);gl.addColorStop(0,`rgba(255,200,205,${.75*A})`);gl.addColorStop(.35,`rgba(255,74,82,${.35*A})`);gl.addColorStop(1,'rgba(255,74,82,0)');c.fillStyle=gl;c.fillRect(xx,y[i]-18,PW/N*2+.5,18)}
    c.lineWidth=2.6;c.strokeStyle=`rgba(255,246,247,${A})`;c.shadowColor='rgba(255,74,82,.95)';c.shadowBlur=10;c.beginPath();for(let i=a;i<=b;i++){const xx=i/N*PW,yy=y[i]-1;i===a?c.moveTo(xx,yy):c.lineTo(xx,yy)}c.stroke();c.restore()}}
  c.restore();
  // 包身碎散：按方块逐个消失
  if(which==='body'&&pk.dissolve>0){const bs=6,cols=Math.ceil(PW/bs);for(let k=0;k<BLK.length;k++){const bx=(k%cols)*bs,by=Math.floor(k/cols)*bs;const v=BLK[k]*.75+by/PH*.25;if(v<pk.dissolve*1.1)c.clearRect(bx,by,bs,bs)}}
 }
 // 封条：绕远端那一角往上翻
 const piv=dir>0?PW*.9:PW*.1,pivY=pk.path.at(piv);pk.strip.style.transformOrigin=`${piv}px ${pivY}px`;
 if(!pk.stripT)pk.strip.style.transform=`translateY(${-pk.tug*.15}px) rotate(${-dir*(p*15+p*p*8)}deg)`;
 // 开口里透出的白色波纹光
 drawBeam(now);
}
const RAYS=Array.from({length:11},(_,k)=>({u:(k+.5)/11+(Math.random()-.5)*.06,w:6+Math.random()*16,h:.55+Math.random()*.45,f:2+Math.random()*4,ph:Math.random()*6.3}));
function drawBeam(now){const c=pk.beam.getContext('2d'),R=S.dpr,W=360,H=235;c.setTransform(R,0,0,R,0,0);c.clearRect(0,0,W,H);
 let A=pk.beamA;if(pk.burst){const bt=(now-pk.burst)/1000;A=bt<.08?1+bt/.08*1.2:Math.max(0,2.2*Math.exp(-(bt-.08)*5))}if(A<.01)return;
 const p=pk.p,dir=pk.dir,{y,N}=pk.path;const a=dir>0?0:(1-p),b=dir>0?p:1;const x0=(a*PW)+50,x1=(b*PW)+50,ym=H-4+(pk.path.at((a+b)/2*PW)-46);
 const t=now/1000,lean=-dir*26*Math.min(1,A),cx=(x0+x1)/2;c.save();c.globalCompositeOperation='lighter';
 // 底光：贴着裂缝的一条红色光晕
 let g=c.createRadialGradient(cx,ym,2,cx,ym,(x1-x0)/2+40);g.addColorStop(0,`rgba(255,120,130,${.5*Math.min(1,A)})`);g.addColorStop(1,'rgba(255,74,82,0)');c.save();c.translate(cx,ym);c.scale(1,.35);c.translate(-cx,-ym);c.fillStyle=g;c.fillRect(0,0,W,H*3);c.restore();
 // 光束：沿裂缝分布，往上、往撕开的反方向斜，宽窄和亮度各自闪
 for(const r of RAYS){if(r.u>b+.02||r.u<a-.02)continue;const bx=50+r.u*PW,fl=.55+.45*Math.sin(t*r.f+r.ph),hh=(ym-8)*r.h*Math.min(1.25,.5+A*.6),w=r.w*(.6+.6*Math.min(1,A)),tx=bx+lean*r.h*1.6;
  g=c.createLinearGradient(0,ym,0,ym-hh);g.addColorStop(0,`rgba(255,238,240,${.55*A*fl})`);g.addColorStop(.35,`rgba(255,120,132,${.28*A*fl})`);g.addColorStop(1,'rgba(255,74,82,0)');c.fillStyle=g;
  c.beginPath();c.moveTo(bx-w*.25,ym);c.lineTo(bx+w*.25,ym);c.lineTo(tx+w,ym-hh);c.lineTo(tx-w,ym-hh);c.closePath();c.fill()}
 // 撕满那一下：横贯的一道白光
 if(pk.burst){const bt=(now-pk.burst)/1000,k=Math.max(0,1-bt/.35);if(k>0){g=c.createLinearGradient(0,0,W,0);g.addColorStop(0,'rgba(255,255,255,0)');g.addColorStop(.5,`rgba(255,255,255,${.9*k})`);g.addColorStop(1,'rgba(255,255,255,0)');c.fillStyle=g;c.fillRect(0,ym-3-10*(1-k),W,6+20*(1-k))}}
 c.restore()}

/* 拖动撕开 */
function bindPack(){
 const hit=pk.el.querySelector('.hit'),hitb=pk.el.querySelector('.hitb');let g=null;
 const width=()=>Math.max(1,Math.min(PW*S.u*.85,innerWidth*.48));
 const down=e=>{if(S.phase!=='idle'||g)return;e.preventDefault();cap(e.currentTarget,e);ac();g={id:e.pointerId,x:e.clientX,y:e.clientY,lx:e.clientX,started:pk.p>.001,p0:pk.p,ax:e.clientX,moved:false,el:e.currentTarget,top:e.currentTarget===hit};pk.hold=true};
 const move=e=>{if(!g||g.id!==e.pointerId)return;e.preventDefault();const dx=e.clientX-g.x,dy=e.clientY-g.y;if(Math.hypot(dx,dy)>6)g.moved=true;
  pk.tugT=Math.sign(dy)*45*(1-1/(1+Math.abs(dy)/85))*S.u;pk.itx=clamp(dx/width(),-1,1);pk.ity=clamp(dy/150,-1,1);
  if(!g.started){if(Math.abs(dx)<8||Math.abs(dx)<Math.abs(dy)*.5)return;if(pk.p<.001)pk.dir=Math.sign(dx);g.started=true;g.ax=e.clientX;g.p0=pk.p;buzz(6)}
  const np=clamp(g.p0+(e.clientX-g.ax)*pk.dir/width());
  if(np>pk.p){const sp=Math.abs(e.clientX-g.lx);if(Math.random()<.5)sfx.crackle(clamp(sp/30));if(Math.floor(np*10)>Math.floor(pk.p*10))buzz(4)}
  g.lx=e.clientX;const slope=clamp(dy/Math.max(60,Math.abs(dx)),-.7,.7)*.5;pk.path.steer(np,pk.dir,slope);setP(np);if(np>=.999){g=null;release(false)}};
 const up=e=>{if(!g||g.id!==e.pointerId)return;const was=g;g=null;pk.hold=false;pk.tugT=0;pk.itx=pk.ity=0;if(!was.moved){autoTear();return}if(pk.p>.55)autoTear(true);else restore()};
 [hit,hitb].forEach(h=>{h.addEventListener('pointerdown',down);h.addEventListener('pointermove',move);h.addEventListener('pointerup',up);h.addEventListener('pointercancel',e=>{if(g){g=null;restore()}})});
 pk.el.addEventListener('keydown',e=>{if(S.phase!=='idle')return;if(e.key==='Enter'||e.key===' '){e.preventDefault();ac();autoTear()}});
 // 底部滑轨：同一个撕开动作
 const th=rail.querySelector('button');let rg=null;
 rail.onpointerdown=e=>{if(S.phase!=='idle')return;e.preventDefault();cap(rail,e);ac();rg={x:e.clientX,p0:pk.p};if(pk.p<.001)pk.dir=1};
 rail.onpointermove=e=>{if(!rg)return;const np=clamp(rg.p0+(e.clientX-rg.x)/198);if(np>pk.p&&Math.random()<.5)sfx.crackle(.4);setP(np);if(np>=.999){rg=null;release(false)}};
 rail.onpointerup=rail.onpointercancel=()=>{if(!rg)return;rg=null;if(pk.p>.55)autoTear(true);else restore()};
 th.onkeydown=e=>{if(S.phase!=='idle')return;if(e.key==='Enter'||e.key===' '){e.preventDefault();ac();autoTear()}if(e.key==='ArrowRight'){e.preventDefault();setP(clamp(pk.p+.1));if(pk.p>=.999)release(false)}};
}
function setP(p){if(p>pk.p+.004&&pk.body&&!reduce){const r=pk.body.getBoundingClientRect(),N=pk.path.N,ti=Math.round((pk.dir>0?p:1-p)*N),x=r.left+r.width*ti/N,yy=r.top+r.height*(pk.path.y[ti]/PH);spark(x,yy,2,.55,Math.random()<.5?'255,236,238':'255,110,120');if(Math.random()<.35)spark(x,yy,1,.45,'243,239,232','chip')}pk.p=p;rail.style.setProperty('--p',p);pk.beamA=Math.pow(p,.7)}
let tw=null;
function anim(ms,fn,done){const run=S.run,t0=performance.now();if(reduce)ms=Math.min(ms,80);const f=now=>{if(run!==S.run)return;const t=clamp((now-t0)/ms);fn(t);t<1?requestAnimationFrame(f):done&&done()};requestAnimationFrame(f)}
function autoTear(fast){if(S.phase!=='idle')return;S.phase='tearing';const p0=pk.p,ms=fast?220:550;anim(ms,t=>{const e=t<.5?2*t*t:1-Math.pow(-2*t+2,2)/2;setP(lerp(p0,1,e));if(Math.random()<.5)sfx.crackle(.6)},()=>release(true))}
function restore(){S.phase='restoring';const p0=pk.p;anim(320,t=>setP(p0*(1-(1-Math.pow(1-t,3)))),()=>{S.phase='idle';pk.path=makePath()})}

/* ---------- 2. 撕满：冲击、封条飞走、包身碎散、卡牌飞出 ---------- */
function release(){
 S.phase='flight';setP(1);pk.burst=performance.now();rail.style.opacity=0;rail.style.pointerEvents='none';titleEl.style.opacity=0;
 sfx.rip();sfx.pop();buzz([12,30,18]);
 const r=pk.body.getBoundingClientRect();const topY=r.top+r.height*.14;shock={x:r.left+r.width/2,y:topY,t0:performance.now(),a:1};glow=1;
 spark(r.left+r.width*(pk.dir>0?.85:.15),topY,26,1,'243,239,232','chip');spark(r.left+r.width/2,topY,30,1.2,'255,210,214');
 const dir=pk.dir,u=S.u;
 // 封条：往撕的方向甩飞（单位 px/s，乘缩放）
 pk.stripT={x:0,y:0,vx:dir*640*u,vy:-2250*u,rot:-dir*(15+8),vr:-dir*170,a:1,t:0};
 // 包身：先挤一下，再往下掉、往撕的方向歪
 pk.bodyFall={y:0,v:320*u,rz:0,t:0,started:false};
 // 卡牌：转成舞台坐标，交给飞出动画
 const rr0=pk.el.getBoundingClientRect();
 cards.forEach((c,k)=>{const b=c.el.getBoundingClientRect();c.start={x:b.left+b.width/2,y:b.top+b.height/2,s:pk.s};c.el.remove();c.el.style.zIndex=10+k;c.el.style.transform='';layer.append(c.el);
  c.cur={x:c.start.x-CW/2,y:c.start.y-CH/2,z:0,rx:0,ry:0,rz:0,s:c.start.s};c.vel={x:0,y:0,z:0,rx:0,ry:0,rz:0,s:0};c.el.style.transform=pose(c.cur)});
 S.flightT0=performance.now();
}
// 飞出轨迹：先冒出包口，再绕中心转一圈半（带纵深），最后落到各自的位置
function flightPose(c,t){const n=NC,i=c.i,dly=(n-1-i)*.03,tt=Math.max(0,t-dly);
 const rise=Math.min(tt,.32),up=-260*S.u*(1-Math.exp(-6*rise));const pre={x:c.start.x,y:c.start.y+up,z:(2-i)*2,rx:0,ry:0,rz:0,s:c.start.s*(.95+.05*Math.min(1,rise/.32))};
 const T0=.32+i*.03;if(tt<T0)return pre;
 const k=clamp((tt-T0)/1.15),e=1-Math.pow(1-k,2),settle=sstep(.5,1,k),orbit=Math.sin(Math.min(1,k/.42)*Math.PI/2)*(1-settle);
 const dst=slot(i),home=-i*2*Math.PI/n,startA=Math.PI/2-(i-(n-1)/2)*.5,ang=startA+(1-e)*(home-startA+Math.PI*2.5);
 const R=Math.min(S.W*.33,430*S.u),cx=Math.cos(ang),sy=Math.sin(ang);
 return{x:pre.x*(1-settle)+dst.x*settle+cx*R*orbit,y:(pre.y+(S.H*.47-pre.y)*sstep(0,.42,k))*(1-settle)+dst.y*settle+sy*R*.2*orbit,z:dst.z*settle+sy*300*orbit,
  rz:pre.rz*(1-settle)+dst.rz*settle-cx*8*orbit,ry:-cx*26*orbit,rx:7*orbit,s:pre.s+(dst.s-pre.s)*sstep(0,.65,k)}}

/* ---------- 3. 摊牌：每张卡跟着弹簧走，悬停浮起并朝指针倾斜 ---------- */
function hitCard(px,py){let best=-1,bz=-1e9;cards.forEach((c,i)=>{const d=slot(i),k=1400/(1400-d.z),a=d.rz*Math.PI/180,lx=px-d.x*1,ly=py-d.y,w=CW*d.s*k,h=CH*d.s*k;const u=(lx*Math.cos(a)+ly*Math.sin(a))/w+.5,v=(ly*Math.cos(a)-lx*Math.sin(a))/h+.5;if(u>=0&&u<=1&&v>=0&&v<=1&&d.z>=bz){best=i;bz=d.z;c.lu=u;c.lv=v}});return best}
const bigS=()=>Math.min(1.3*S.u,(S.H*.6)/CH,(S.W-40)/CW);
function spreadTarget(c,now){const d=slot(c.i),t=now/1000,ph=c.i*1.9+t*.8,hov=S.hover===c.i,sel=S.sel,F=c.rev?180:0;
 if(sel!=null){if(sel===c.i){const sh=S.shake*(Math.sin(t*71)+Math.sin(t*53))*.5;return{x:S.W/2+sh*3*S.u,y:S.H*.46,z:180,rx:(.5-(c.lv??.5))*(c.rev?30:10),ry:F+((c.lu??.5)-.5)*(c.rev?36:14),rz:sh,s:bigS()}}return{...d,y:d.y+40*S.u,z:-120,rx:0,ry:F}}
 return{x:d.x,y:d.y+(hov?-16*S.u:Math.sin(ph*1.2)*5*S.u),z:d.z+(hov?110:0),rz:hov?d.rz*.3:d.rz,rx:hov?(.5-c.lv)*36:Math.cos(ph*.9)*4,ry:F+(hov?(c.lu-.5)*40:Math.sin(ph)*8),s:d.s}}
stage.addEventListener('pointermove',e=>{S.ptr.x=e.clientX;S.ptr.y=e.clientY;S.ptr.touch=e.pointerType!=='mouse';S.ptr.inside=true;
 if(pk&&S.phase==='idle'&&!pk.hold){pk.itx=clamp((e.clientX-S.W/2)/(S.W/2),-1,1)*.5;pk.ity=clamp((e.clientY-S.H*.48)/(S.H/2),-1,1)*.5}});
stage.addEventListener('pointerdown',()=>{S.ptr.held=true});on(window,'pointerup',()=>{S.ptr.held=false});
stage.addEventListener('pointerleave',()=>{S.ptr.inside=false;if(pk&&S.phase==='idle'){pk.itx=pk.ity=0}});
stage.addEventListener('pointerdown',e=>{if(S.phase!=='spread')return;S.ptr.x=e.clientX;S.ptr.y=e.clientY;const i=hitCard(e.clientX,e.clientY);if(i>=0){S.downCard={i,x:e.clientX,y:e.clientY};if(e.pointerType!=='mouse'){S.hover=i;S.touchHold=performance.now()+1100}}});
stage.addEventListener('pointerup',e=>{if(e.target.closest&&e.target.closest('button'))return;if(S.phase==='inspect'){if(Math.hypot(e.clientX-S.ptr.dx,e.clientY-S.ptr.dy)<12)putBack();return}
 const d=S.downCard;S.downCard=null;if(!d||S.phase!=='spread')return;if(Math.hypot(e.clientX-d.x,e.clientY-d.y)<12&&hitCard(e.clientX,e.clientY)===d.i)choose(d.i)});
stage.addEventListener('pointerdown',e=>{S.ptr.dx=e.clientX;S.ptr.dy=e.clientY;S.ptr.x=e.clientX;S.ptr.y=e.clientY});

/* ---------- 4. 翻卡：飞到中间 → 按稀有度蓄力 → 翻面 + 冲击波 → 可以拿在手里看 ---------- */
const HOLO=window.GUILDKIT_HOLO;
const RC={N:{name:'COMMON',css:'rgba(246,242,236,.35)',rgb:[.9,.88,.86],dot:'246,242,236',hold:220,shake:0,hit:.35,ao:0,bg:'#F6F2EC',fg:'#111'},
 R:{name:'RARE',css:'rgba(200,212,224,.6)',rgb:[.75,.8,.86],dot:'220,228,236',hold:420,shake:.5,hit:.55,ao:.3,bg:'#d6dade',fg:'#111'},
 E:{name:'EPIC',css:'rgba(255,61,110,.75)',rgb:[1,.24,.45],dot:'255,120,170',hold:700,shake:1.4,hit:.85,ao:.45,bg:'linear-gradient(90deg,#ff4a52,#fff,#ff9aa8,#c9b8ff)',fg:'#111'},
 L:{name:'LIMITED',css:'rgba(255,255,255,.9)',rgb:[1,.35,.4],dot:'255,236,238',hold:1100,shake:2.6,hit:1.15,ao:.7,bg:'#F6F2EC',fg:'#D83A40'},
 X:{name:'LEGEND',css:'rgba(255,74,82,.95)',rgb:[1,.2,.24],dot:'255,74,82',hold:1100,shake:2.6,hit:1.15,ao:.7,bg:'#0B0909',fg:'#FF4A52'}};
S.glowC=[.85,.23,.25];S.shake=0;S.force='';
function chime(r){const n={N:[880],R:[880,1320],E:[660,880,1320,1760],X:[523,784,1046,1568,2093],L:[523,784,1046,1568,2093]}[r];n.forEach((f,k)=>tone(f,.5+k*.08,.05,0,'triangle',k*.07));if(r==='X'||r==='L')tone(70,.9,.35,40);if(r==='E')noise(.6,.12,3000,9000,.5)}
function choose(i){if(S.busy)return;$('#flipall').classList.remove('on');const c=cards[i],run=S.run;S.sel=i;S.phase='chosen';S.hover=-1;sfx.whoosh();buzz(10);cards.forEach(o=>o.el.classList.toggle('dimmed',o.i!==i));c.el.style.zIndex=40;titleEl.style.opacity=0;
 if(c.rev){setTimeout(()=>{if(run!==S.run)return;S.phase='inspect';showTitle(c)},420);return}
 const rc=RC[c.data.fx];
 setTimeout(()=>{if(run!==S.run)return;c.el.classList.add('charge');S.shake=rc.shake;if((c.data.fx==='X'||c.data.fx==='L')){$('#dim').classList.add('on');tone(48,1.1,.3,36)}else if(c.data.fx==='E')tone(220,.7,.12,440,'sawtooth');
  setTimeout(()=>{if(run!==S.run)return;S.shake=0;c.el.classList.remove('charge');c.rev=true;sfx.whoosh();
   setTimeout(()=>{if(run!==S.run)return;const b=c.el.getBoundingClientRect(),cx=b.left+b.width/2,cy=b.top+b.height/2;
    shock={x:cx,y:cy,t0:performance.now(),a:rc.hit};S.glowC=rc.rgb;glow=rc.hit;spark(cx,cy,Math.round(16+rc.hit*40),.8+rc.hit*.8,rc.dot);if(c.data.fx!=='N')spark(cx,cy,14,.6,'255,255,255');
    window.GUILDKIT_FACES?.wxStart?.(c.el);chime(c.data.fx);buzz((c.data.fx==='X'||c.data.fx==='L')?[30,40,60]:c.data.fx==='E'?[20,30,20]:12);
    setTimeout(()=>{if(run!==S.run)return;$('#dim').classList.remove('on')},500);
    setTimeout(()=>{if(run!==S.run)return;S.phase='inspect';showTitle(c)},520)},190)},rc.hold)},430)}
/* 一键翻开：不飞到中间，原地依次翻面；按稀有度从低到高排，最稀有的压轴。每张一下小火花，最后一张按最高稀有度给冲击波和音效。 */
const RANK={N:0,R:1,E:2,X:3,L:4};
/* 手机竖屏时标题在按钮下面会被压住：两者重叠就把按钮挪到标题上方 */
// 底部按钮：标题下面放得下就放底部，放不下（手机上五张卡占满）就放到标题上方，免得压住标题
function placeBtn(f){const base=S.H-Math.max(80,S.H*.1),tt=parseFloat(titleEl.style.top)||S.H;f.style.top=(tt<base-50?base:tt-58)+'px'}
function showFlip(){const f=$('#flipall');placeBtn(f);f.classList.add('on')}
function flipAll(){if(S.phase!=='spread'||S.busy)return;const run=S.run,todo=cards.filter(o=>!o.rev).sort((a,b)=>RANK[a.data.fx]-RANK[b.data.fx]||a.i-b.i);if(!todo.length)return;
 S.busy=true;S.hover=-1;$('#flipall').classList.remove('on');titleEl.style.opacity=0;const gap=reduce?0:230;
 todo.forEach((c,k)=>setTimeout(()=>{if(run!==S.run)return;const last=k===todo.length-1,rc=RC[c.data.fx];c.rev=true;sfx.whoosh();
  setTimeout(()=>{if(run!==S.run)return;const b=c.el.getBoundingClientRect(),cx=b.left+b.width/2,cy=b.top+b.height/2;window.GUILDKIT_FACES?.wxStart?.(c.el);
   spark(cx,cy,Math.round(10+rc.hit*(last?40:14)),.6+rc.hit*(last?.8:.3),rc.dot);
   if(last){shock={x:cx,y:cy,t0:performance.now(),a:rc.hit};S.glowC=rc.rgb;glow=rc.hit;chime(c.data.fx);buzz((c.data.fx==='X'||c.data.fx==='L')?[30,40,60]:12);
    setTimeout(()=>{if(run!==S.run)return;S.busy=false;titleEl.innerHTML=`<b>${T('全部翻开','全部翻開','ALL FLIPPED','พลิกครบแล้ว','모두 공개','Đã lật hết')}</b><span>${T('点任意一张放大看','點任意一張放大看','Tap any card to look closer','แตะใบไหนก็ได้เพื่อดูใกล้ๆ','카드를 눌러 크게 보기','Chạm thẻ để xem gần')}</span>`;spreadTitlePos();titleEl.style.opacity=1;(placeBtn($('#again')),$('#again').classList.add('on'))},560)}
   else if(rc.hit>.5)buzz(10)},190)},k*gap))}
function showTitle(c){const rc=RC[c.data.fx],left=cards.filter(o=>!o.rev).length;
 titleEl.innerHTML=`<b><span class="rar" style="background:${rc.bg};color:${rc.fg}">${rc.name}</span>${esc(c.data.title)}</b>${c.data.dup?`<span class="dup">${T('重复','重複','Duplicate','ซ้ำ','중복','Trùng')}</span>`:''}<span>${T('点一下放回','點一下放回','Tap to put back','แตะเพื่อวางคืน','눌러서 내려놓기','Chạm để đặt lại')} · ${left?T(`还剩 ${left} 张没翻`,`還剩 ${left} 張沒翻`,`${left} left to flip`,`เหลือ ${left} ใบยังไม่พลิก`,`${left}장 남음`,`còn ${left} thẻ chưa lật`):T('这包翻完了','這包翻完了','pack finished','เปิดครบทั้งซองแล้ว','팩을 다 열었습니다','đã lật hết gói')}</span>`;
 titleEl.style.top=(S.H*.46+CH*bigS()/2+16)+'px';titleEl.style.opacity=1}
function putBack(){const run=S.run;S.sel=null;S.phase='spread';cards.forEach(o=>o.el.classList.remove('dimmed'));sfx.whoosh();setTimeout(()=>{if(run===S.run)cards.forEach(o=>o.el.style.zIndex=10+o.i)},350);
 const left=cards.filter(o=>!o.rev).length;titleEl.innerHTML=left?`<b>PICK ONE</b><span>${T(`还剩 ${left} 张 · 翻过的也可以再点开看`,`還剩 ${left} 張 · 翻過的也可以再點開看`,`${left} left · tap flipped cards to look again`,`เหลือ ${left} ใบ · ใบที่พลิกแล้วแตะดูอีกได้`,`${left}장 남음 · 뒤집은 카드도 다시 볼 수 있어요`,`còn ${left} thẻ · thẻ đã lật có thể chạm xem lại`)}</span>`:`<b>PACK COMPLETE</b><span>${T(NC>1?'都翻开了':'翻开了',NC>1?'都翻開了':'翻開了','All flipped','พลิกครบแล้ว','모두 뒤집었습니다','Đã lật hết')} · ${T('已经收进卡册','已經收進卡冊','added to your collection','เก็บเข้าสมุดการ์ดแล้ว','카드북에 저장됨','đã vào bộ sưu tập')}</span>`;spreadTitlePos();titleEl.style.opacity=1;
 if(!left)(placeBtn($('#again')),$('#again').classList.add('on'));else showFlip()}
function spreadTitlePos(){titleEl.style.top=(S.H*.5+(NC===1?CH*slot(0).s*.5:S.W<S.H*.85?CH*slot(0).s*1.45*1.25:CH*slot(2).s*.75)+24)+'px'}


/* ---------- 主循环 ---------- */
let last=performance.now();
function frame(now){if(!alive)return;const dt=Math.min(.04,(now-last)/1000);last=now;
 // 背景
 if(gl){gl.viewport(0,0,bg.width,bg.height);const t=(now-shock.t0)/1000;gl.uniform2f(U.R,bg.width,bg.height);gl.uniform1f(U.T,reduce?0:now/1000);gl.uniform3f(U.K,shock.x/2,(S.H-shock.y)/2,t);gl.uniform1f(U.A,t<1.3?shock.a:0);glow*=Math.pow(.2,dt);gl.uniform1f(U.G,glow);gl.uniform3f(U.C,...S.glowC);gl.drawArrays(gl.TRIANGLES,0,3)}
 // 卡包
 if(pk&&pk.el.isConnected){const c=packCenter(),t=(now-pk.t0)/1000,orb=reduce?{x:0,y:0,rx:0,ry:0,rz:0}:(()=>{const a=t*Math.PI*2/4.8;return{x:.8*Math.cos(a)*6,y:.65*Math.sin(a)*6,rx:5*Math.sin(a),ry:9*Math.cos(a),rz:1.4*Math.sin(a+.5)}})();
  pk.tx=lerp(pk.tx,pk.itx,1-Math.pow(.001,dt));pk.ty=lerp(pk.ty,pk.ity,1-Math.pow(.001,dt));
  const tugT=pk.tugT||0;pk.tugV+=(360*(tugT-pk.tug)-28*pk.tugV)*dt;pk.tug+=pk.tugV*dt;
  pk.s=S.u;pk.rx=orb.rx*(S.phase==='flight'?0:1)-pk.ty*14;pk.ry=orb.ry*(S.phase==='flight'?0:1)+pk.tx*18;pk.rz=orb.rz;
  let by=0,brz=0,sx=1,sy=1;
  if(pk.bodyFall){const f=pk.bodyFall;f.t+=dt;const st=f.t;sx=st<.18?1+.032*Math.sin(st/.18*Math.PI):1;sy=st<.18?1-.038*Math.sin(st/.18*Math.PI):1;if(st>.018){f.v+=2900*S.u*dt}else f.v=1520*S.u*.2;f.y+=f.v*dt;f.rz+=(pk.dir*9-f.rz)*Math.min(1,dt*14);by=f.y;brz=f.rz;pk.dissolve=clamp((st-.05)/.3);pk.beamA=Math.max(0,1-st/.35)*1.4}
  pk.el.style.transform=`translate3d(${c.x-PW/2+orb.x*S.u}px,${c.y-PH/2+orb.y*S.u+pk.tug}px,0) rotateZ(${pk.rz}deg) rotateX(${pk.rx}deg) rotateY(${pk.ry}deg) scale(${pk.s})`;
  pk.body.style.transform=`translateY(${by/S.u}px) rotate(${brz}deg) scale(${sx},${sy})`;
  if(pk.stripT){const s=pk.stripT;s.t+=dt;s.vy+=2200*S.u*dt;s.x+=s.vx*dt;s.y+=s.vy*dt;s.rot+=s.vr*dt;s.a=s.t<.1?1:Math.max(0,1-(s.t-.1)/.12);pk.strip.style.transform=`translate(${s.x/S.u}px,${s.y/S.u}px) rotate(${s.rot}deg)`;pk.strip.style.opacity=s.a}
  drawPack(now);
  {const fy=c.y+PH*S.u*.5+26*S.u+(pk.bodyFall?pk.bodyFall.y:0),lift=orb.y*S.u+pk.tug;pk.floor.style.transform=`translate(${c.x}px,${fy}px) scale(${S.u*(1-lift/400)},${S.u})`;pk.floor.style.opacity=(pk.bodyFall?Math.max(0,1-pk.bodyFall.t/.3):1)*(.85-lift/200);
   pk.glow.style.opacity=(pk.bodyFall?Math.max(0,1-pk.bodyFall.t/.25):1)*(.55+.2*Math.sin(now/700)+.35*pk.p);
   if(!pk.bodyFall&&!reduce&&Math.random()<dt*7){const a=Math.random()*Math.PI*2,rx=PW*S.u*(.5+Math.random()*.25),ry=PH*S.u*(.45+Math.random()*.2);P.push({x:c.x+Math.cos(a)*rx,y:c.y+Math.sin(a)*ry,vx:(Math.random()-.5)*.3,vy:-(.2+Math.random()*.5)*S.u,life:1,dec:.006+Math.random()*.008,s:(.7+Math.random()*1.3)*S.u,c:Math.random()<.5?'255,170,178':'255,255,255',kind:'mote',r:0})}}
  if(pk.bodyFall&&pk.bodyFall.t>.6){pk.el.remove();pk.floor.remove()}}
 // 卡牌
 if(['flight','spread','chosen','inspect'].includes(S.phase)){const ft=(now-S.flightT0)/1000;
  if(S.sel!=null){const c=cards[S.sel],k=CW*bigS();if(S.ptr.inside&&!(S.ptr.touch&&!S.ptr.held)){c.lu=clamp((S.ptr.x-S.W/2)/k+.5);c.lv=clamp((S.ptr.y-S.H*.46)/(k*1.45)+.5)}else{c.lu=lerp(c.lu??.5,.5,.06);c.lv=lerp(c.lv??.5,.5,.06)}}
  if(S.phase==='spread'&&S.ptr.inside&&!(S.ptr.touch&&now>S.touchHold))S.hover=hitCard(S.ptr.x,S.ptr.y);else if(S.phase==='spread'&&S.ptr.touch&&now>S.touchHold)S.hover=-1;
  cards.forEach(c=>{c.el.classList.toggle('hov',S.phase==='spread'&&S.hover===c.i);
   let p;if(S.phase==='flight'&&!c.landed){p=flightPose(c,ft);const T=.32+c.i*.03+(NC-1-c.i)*.03+1.15;if(ft>=T){c.landed=true;sfx.land(c.i);Object.assign(c.cur,{x:p.x-CW/2,y:p.y-CH/2,z:p.z,rx:p.rx,ry:p.ry,rz:p.rz,s:p.s})}else{Object.assign(c.cur,{x:p.x-CW/2,y:p.y-CH/2,z:p.z,rx:p.rx,ry:p.ry,rz:p.rz,s:p.s})}}
   else{const tg=spreadTarget(c,now);springStep(c.cur,c.vel,{...tg,x:tg.x-CW/2,y:tg.y-CH/2},dt)}
   // 惯性倾斜
   const show={...c.cur};if(S.phase!=='flight'){show.rx-=clamp(c.vel.y*.006,-8,8);show.ry+=clamp(c.vel.x*.008,-12,12)}
   c.el.style.transform=pose(show);c.el.style.setProperty('--mx',(50+show.ry*1.6)+'%');c.el.style.setProperty('--gl',S.hover===c.i?.6:.3);if(c.rev)HOLO.light(c.cf,show.rx,show.ry-180)});
  if(S.phase==='flight'&&cards.every(c=>c.landed)){S.phase='spread';S.hover=-1;titleEl.innerHTML=`<b>PICK ONE</b><span>${matchMedia('(hover:hover)').matches?T('移过去看看，点一下翻开','移過去看看，點一下翻開','Hover to peek, click to flip','วางเมาส์เพื่อดู คลิกเพื่อพลิก','마우스를 올려 보고, 클릭해서 뒤집기','Rê chuột để xem, nhấp để lật'):T('按住看看，点一下翻开','按住看看，點一下翻開','Hold to peek, tap to flip','กดค้างเพื่อดู แตะเพื่อพลิก','길게 눌러 보고, 탭해서 뒤집기','Giữ để xem, chạm để lật')}</span>`;spreadTitlePos();titleEl.style.opacity=1;if(cards.some(o=>!o.rev))showFlip()}}
 // 粒子
 fc.setTransform(S.dpr,0,0,S.dpr,0,0);fc.clearRect(0,0,S.W,S.H);P=P.filter(p=>{p.x+=p.vx;p.y+=p.vy;p.vy+=(p.kind==='mote'?-.003:.22)*S.u;p.vx*=.98;p.life-=p.dec;p.r+=.2;if(p.life<=0)return false;fc.fillStyle=`rgba(${p.c},${p.life})`;if(p.kind==='chip'){fc.save();fc.translate(p.x,p.y);fc.rotate(p.r);fc.fillRect(-p.s,-p.s*.4,p.s*2,p.s*.8);fc.restore()}else{fc.beginPath();fc.arc(p.x,p.y,p.s,0,7);fc.fill()}return true});
 requestAnimationFrame(frame)}

/* ---------- 启动 ---------- */
function start(){S.sel=null;S.hover=-1;S.shake=0;$('#dim').classList.remove('on');fit();build()}
$('#again').onclick=close;$('#flipall').onclick=flipAll;$('#close').onclick=()=>{if(S.phase==='inspect')putBack();else if(S.phase!=='chosen')close()};   // 2026-12-17：放大看卡时点 × 只放回这张，不关掉整个拆包
$('#snd').onclick=e=>{S.snd=snd.on=!S.snd;try{localStorage.setItem('guildkit-pack-sound',S.snd?'1':'0')}catch(_){}e.currentTarget.textContent=S.snd?T('音效 开','音效 開','Sound on','เสียง เปิด','효과음 켬','Âm thanh bật'):T('音效 关','音效 關','Sound off','เสียง ปิด','효과음 끔','Âm thanh tắt');e.currentTarget.setAttribute('aria-pressed',S.snd)};
Promise.all([document.fonts.load('34px Barlow','⟦guild_en⟧ IX')]).catch(()=>{}).finally(()=>{BACK=makeBack();start();requestAnimationFrame(frame)});


 return close;
}
const T=(...a)=>typeof tr==='function'?tr(...a):a[0];
const HTML=()=>'<div id="stage" aria-label="'+T('拆卡包','拆卡包','Card pack','ซองการ์ด','카드팩','Gói thẻ')+'">\n <canvas id="bg"></canvas><canvas id="fx"></canvas>\n <div class="top"><div class="jbrand"><i>35</i>⟦guild_en⟧ <span style="color:#FF4A52">BATTLE CARDS</span></div><button class="tb" id="snd" aria-pressed="true">'+T('音效 开','音效 開','Sound on','เสียง เปิด','효과음 켬','Âm thanh bật')+'</button><button class="tb x" id="close" aria-label="'+T('关闭','關閉','Close','ปิด','닫기','Đóng')+'">×</button></div>\n <div class="eyebrow" id="eyebrow">⟦guild_en⟧ CARDS · SEASON 35</div>\n <div class="title" id="title"><b>SEASON 35</b><span>'+T('横向拖过卡包顶部，把它撕开','橫向拖過卡包頂部，把它撕開','Drag across the top of the pack to tear it open','ลากผ่านด้านบนของซองเพื่อฉีกเปิด','팩 윗부분을 가로로 끌어서 뜯으세요','Kéo ngang qua đầu gói để xé mở')+'</span></div>\n <div class="dim" id="dim"></div><div id="layer"></div>\n <div class="rail" id="rail"><span>'+T('撕开卡包 →','撕開卡包 →','Tear open →','ฉีกซอง →','팩 뜯기 →','Xé gói →')+'</span><i></i><button aria-label="'+T('撕开卡包（回车直接撕开）','撕開卡包（Enter 直接撕開）','Tear open the pack (Enter)','ฉีกซอง (Enter)','팩 뜯기 (Enter)','Xé gói (Enter)')+'"></button></div>\n <button class="again" id="again">'+T('收进卡册','收進卡冊','Add to collection','เก็บเข้าสมุด','카드북에 넣기','Cất vào bộ sưu tập')+'</button><button class="again flipall" id="flipall">'+T('一键翻开','一鍵翻開','Flip all','พลิกทั้งหมด','모두 뒤집기','Lật tất cả')+'</button>\n</div>';
window.GUILDKIT_PACK={open};
})();
