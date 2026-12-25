// 冲浪玩法：一片海、一道接一道的大浪，随便往哪冲。人贴着浪面走（和着色器同一张截面表），冲过浪顶就飞出去
import{T,W}from'./engine.js?v=fa7d689bd3';
import{V,surfer,shore,logoTex}from'./props.js?v=fa7d689bd3';
const cl=(v,a,b)=>Math.min(b,Math.max(a,v)),mix=(a,b,t)=>a+(b-a)*t,ss=(a,b,x)=>{const t=cl((x-a)/(b-a),0,1);return t*t*(3-2*t)},wrap=a=>Math.atan2(Math.sin(a),Math.cos(a)),{C,GAP,FL,BL,FR,BK}=W,TAU=Math.PI*2,rn=()=>Math.random()-.5;
export function game(E,hud,bin){E.U.uLg.value=logoTex();const S=surfer(E,bin),SH=E.embed?null:shore(E),EM=E.embed,U=E.U,cam=E.cam,WS=E.WS,keys=new Set(),LIVES=3;
 const st={mode:'menu',t:0,x:0,z:0,xp:0,w:WS[1],u:0,e:20,th:0,v:12,air:null,score:0,pend:0,mult:1,combo:-9,tube:0,tubeT:0,best:0,dead:0,wet:0,time:0,turn:0,lives:LIVES,p:0,side:1};
 try{st.best=+localStorage.getItem('guildkit-surf-best2')||0}catch(_){}
 const ph=(w,x)=>W.phi(w,x,st.t);
 WS.forEach((w,i)=>{Object.assign(w,{k:1.3+i*2.7,z:(1-i)*GAP,off:(i%2?1:-1)*(25+Math.random()*30),d:-75,amp:1,x0:0})});
 /* 浪的排班：最靠岸的浪走远后回到最外面，变成下一道 */
 function waves(dt,init){const px=st.x,pz=st.z;for(const w of WS)w.z+=C*dt;WS.sort((a,b)=>b.z-a.z);
  const fresh=w=>{w.k=Math.random()*20;w.amp=0;w.d=-75;w.off=(Math.random()<.5?-1:1)*(18+Math.random()*42);w.x0=px+w.off};
  if(WS[0].z-pz>1.62*GAP&&WS[0]!==st.w){const w=WS[0];w.z=WS.at(-1).z-GAP;fresh(w)}else if(WS[0].z-pz<.52*GAP&&WS.at(-1)!==st.w){const w=WS.at(-1);w.z=WS[0].z+GAP;fresh(w)}
  WS.sort((a,b)=>b.z-a.z);let nd=1e9,nw=WS[0];
  WS.forEach((w,i)=>{const dz=w.z-pz,tg=(EM?ss(.85*GAP,.35*GAP,dz):ss(1.6*GAP,.8*GAP,dz))*ss(-2.6*GAP,-1.3*GAP,dz);w.amp=init?tg:w.amp+(tg-w.amp)*(1-Math.exp(-dt*.7));if(dz>-150){w.d+=(w.d<-6?15:8.2)*dt}else w.x0=px+w.off;w.cap=6;w.ef=i?FL:EM?4200:Math.max(FL,U.uBz.value+30-(w.z+FR));w.eb=i<WS.length-1?BL:9000;const D=Math.abs(dz-(w===st.w?0:6));if(D<nd){nd=D;nw=w}});WS.forEach(w=>w.near=w===nw);U.uBz.value=EM?1e6:pz+330;U.uSw.value=pz}
 const idx=()=>WS.indexOf(st.w);
 // 当前位置的坐标架：T 沿截面往外海，X 沿浪，N 朝外
 function frame(w,x,u,e){const p=ph(w,x),a=W.walk(p,u,e,.35),b=W.walk(p,u,e,-.35),q=W.pos(w,x,u,e,st.t),A=W.pos(w,x,a[0],a[1],st.t),B=W.pos(w,x,b[0],b[1],st.t),c=W.pos(w,x+.3,u,e,st.t),d=W.pos(w,x-.3,u,e,st.t);const Tn=V(A[0]-B[0],A[1]-B[1],A[2]-B[2]).normalize(),X=V(c[0]-d[0],c[1]-d[1],c[2]-d[2]);X.addScaledVector(Tn,-X.dot(Tn)).normalize();return{p,pos:V(...q),T:Tn,X,N:X.clone().cross(Tn).normalize()}}
 // 任意 (x,z) 最高的水面
 function top(x,z){let w=WS[0];for(const q of WS){w=q;if(z>=q.z-BK-BL)break}const h=W.hits(w,x,z,st.t);let b=h[0]||{y:0,u:0,e:20};return{y:b.y,u:b.u,e:b.e,w}}
 const TR=[];let acc=0,spA=0;
 const say=(t,s)=>hud.trick?.(t,s),add=(n,t)=>{const v=Math.round(n*st.mult);st.score+=v;st.combo=st.t;st.mult=Math.min(10,st.mult+.5);if(t)say(t,v)};
 function place0(){const w=WS.reduce((a,b)=>Math.abs(b.z+30-st.z)<Math.abs(a.z+30-st.z)?b:a);st.w=w;S.board.position.set(0,0,0);S.board.rotation.set(0,0,0);st.u=0;st.e=14;w.x0=st.x-46;w.d=8;w.amp=1;st.th=-.35;st.v=14;st.air=null;st.turn=0;TR.length=0;snap()}
 function start(){Object.assign(st,{mode:'ride',score:0,mult:1,combo:-9,tube:0,tubeT:0,maxTube:0,maxAir:0,time:0,topV:0,lives:LIVES,wet:0,dead:0,cut:-9});waves(0,1);place0();cy=undefined;hud.mode?.('ride')}
 function snap(){const f=frame(st.w,st.x,st.u,st.e);st.z=f.pos.z}
 function wipe(why){if(st.mode!=='ride')return;const p=S.root.position;st.mode='wipe';st.dead=st.t;{const a=st.air;st.fall={p:p.clone(),v:a?V(a.vx*.55,Math.max(-2,a.vy*-.25)+2.5,a.vz*.55):V(FW.x*st.v*.5,4,FW.z*st.v*.5+C*.5),ax:V(rn(),rn()*.4,rn()).normalize(),w:9,b:V(rn()*2,4.5,1.5+rn())}}st.wet=1;st.why=why;st.air=null;st.tube=0;st.tubeT=0;st.mult=1;st.lives--;for(let i=0;i<340;i++)E.fan(p.x+rn()*2,p.y+Math.random(),p.z+rn()*2,rn()*12,2+Math.random()*8,rn()*12+C*.4,i%3?Math.random()*.45:.5+Math.random()*.5,st.t);hud.sound?.('wipe');say(why,st.lives>0?'还剩 '+st.lives+' 次':'');
  if(st.lives<=0){const nb=st.score>st.best;if(nb){st.best=st.score;try{localStorage.setItem('guildkit-surf-best2',Math.round(st.best))}catch(_){}}st.over={score:st.score,best:st.best,nb,tube:st.maxTube,air:st.maxAir,time:st.time,top:st.topV,why}}}
 const in_={x:0,y:0,g:0,j:0};let jp=0;
 function input(){const k=(...n)=>n.some(q=>keys.has(q))?1:0;in_.x=k('ArrowRight','KeyD')-k('ArrowLeft','KeyA');in_.y=k('ArrowUp','KeyW')-k('ArrowDown','KeyS');const s=k('Space');in_.j=s&&!jp;in_.g=s;jp=s;if(st.auto)auto()}
 // 自动演示：菜单背景、截图用。a=飞 w=贴浪 t=钻管
 function auto(){in_.x=in_.y=in_.g=in_.j=0;const m=st.auto;if(st.air){in_.x=st.air.vy>0||st.air.t<.9?(m==='a'?1:0):0;return}
  const go=a=>{const d=wrap(a-st.th);in_.x=d>.06?-1:d<-.06?1:0};const s=st.s,dir=st.side;in_.y=1;
  if(m==='a'){st.u<=0?go(st.e>40?1.2:Math.PI/2*.92):st.u>=1?go(-.5):go(1.35);return}
  const want=m==='t'?(s>1?.0:.0):0;const tu=m==="t"?.30+.20*Math.sin(st.t*1.7):.36+.10*Math.sin(st.t*1.3);let e=st.u<=0?.9:cl((tu-st.u)*7,-1,1);if(m==='t'){const vt=cl(8.6-(s+3.5+6*Math.sin(st.t*.9))*.55,5,14);in_.y=st.v>vt?-1:1}const a=dir>0?e+want:Math.PI-e;go(a)}
 function burst(f,n,k,dir=V()){for(let i=0;i<n;i++){const b=i%3,q=Math.random();E.fan(f.pos.x+rn()*.8,f.pos.y+.1,f.pos.z+rn()*.8,dir.x*q+rn()*9*k,(1+Math.random()*7)*k+dir.y*q*.4,dir.z*q+rn()*9*k,i%4?Math.random()*.48:.55+Math.random()*.40,st.t)}}
 function step(dt){st.t+=dt;if(st.mode==='amb'){waves(dt);WS.forEach(w=>w.near=false);return}
  if(st.mode!=='ride'){waves(dt);if(st.mode==='menu'){st.x+=7*dt;st.z+=C*dt;const w=WS.find(w=>w.z-st.z<20&&w.z-st.z>-GAP+20)||WS[1];st.w=w;st.mw=w}else{st.z+=C*.7*dt;if(st.t-st.dead>1.7){if(st.over){const o=st.over;st.over=null;st.mode='done';hud.over?.(o)}else if(st.mode==='wipe'){st.mode='ride';place0();cut=true}}}return}
  input();waves(dt);st.time+=dt;st.mult=st.t-st.combo>4?Math.max(1,st.mult-dt*1.5):st.mult;
  if(st.air){const a=st.air;if(a.ly===undefined){a.ly=in_.y;a.lx=st.auto?0:in_.x}if(in_.y!==a.ly)a.ly=9;if(in_.x!==a.lx)a.lx=9;const fy=a.ly===9?in_.y:0,fx=a.lx===9||st.auto?in_.x:0;a.t+=dt;a.vy-=10.5*dt;a.x+=a.vx*dt;a.y+=a.vy*dt;a.z+=a.vz*dt;const g=top(a.x,a.z),h=a.y-g.y;a.h=Math.max(a.h,h);const tl=a.vy<0?h/Math.max(1,-a.vy):9;
   a.ws+=(-fx*6.2-a.ws)*(1-Math.exp(-dt*5));a.wf+=(fy*6.4-a.wf)*(1-Math.exp(-dt*5));if(tl<.5&&!fy){const r=wrap(a.fl);a.wf-=r*dt*70*(1-tl)}if(tl<.5&&!fx){const r=Math.atan2(Math.sin(a.sp*2),Math.cos(a.sp*2))/2;a.ws-=r*dt*60}a.sp+=a.ws*dt;a.fl+=a.wf*dt;a.gr+=((in_.g?1:0)-a.gr)*(1-Math.exp(-dt*9));if(in_.g)a.gt+=dt;st.x=a.x;st.z=a.z;st.s=99;
   if(h<=.05&&a.vy<=1){const off=Math.abs(wrap(a.fl))*57.3;st.w=g.w;st.u=g.u;st.e=g.e;st.air=null;st.maxAir=Math.max(st.maxAir,a.h);const p=ph(g.w,a.x);if(off>95){wipe('没翻正，拍在水上了');return}
    st.v=cl(Math.hypot(a.vx,a.vz)*.96,9,19);st.th=Math.atan2(-a.vz,a.vx);const sd=Math.round(Math.abs(a.sp)/Math.PI)*180,fd=Math.round(Math.abs(a.fl)/TAU),nm=[];if(fd)nm.push((fd>1?fd+' 连':'')+(a.fl>0?'前空翻':'后空翻'));if(sd>=180)nm.push(sd+'°');if(a.gt>.35)nm.push('抓板');const f=frame(st.w,st.x,st.u,st.e);burst(f,150,1.25,V(a.vx*.5,0,a.vz*.5));hud.sound?.('land');if(a.h>4||nm.length>1||fd)st.cheer=1.5;if(a.h>1.2||nm.length)add(a.h*70+a.t*90+fd*600+sd*1.8+(a.gt>.35?250:0),nm.length?nm.join(' + '):'腾空 '+a.h.toFixed(1)+' 米')}
   return}
  const w=st.w,f=frame(w,st.x,st.u,st.e),p=f.p;st.p=p;const s=(Math.sqrt((st.x-w.x0)**2+16)-w.d)/W.LS;st.s=s;st.side=st.x>=w.x0?1:-1;st.xp=st.x-Math.abs(s)*1.5;
  const c=Math.cos(st.th),sn=Math.sin(st.th),onF=st.u>0&&st.u<.655,face=onF?ss(.10,.5,f.T.y):0;
  // 转向：键往哪边，镜头里就往哪边拐
  const want=-in_.x*mix(2.9,2.25,ss(9,20,st.v))*(in_.y<0?1.25:1);st.turn+=(want-st.turn)*(1-Math.exp(-dt*7));st.th=wrap(st.th+st.turn*dt);
  const slope=f.T.y*sn+f.X.y*c,push=in_.y>0?10.5:in_.y<0?-5:6.2;st.v+=(-9.8*.72*slope+push+face*ss(.25,.9,f.T.y)*3.2-.046*st.v*st.v-Math.abs(st.turn)*st.v*.045)*dt;st.v=cl(st.v,3,25);st.topV=Math.max(st.topV,st.v);
  // 平水面在浪的坐标里往后退；到了浪壁上，水往上爬，人被浪带着走
  const flow=C*mix(1,.10,face),vs=st.v*sn+flow;const[u,e]=W.walk(p,st.u,st.e,vs*dt);const ty0=f.T.y;st.x+=(st.v*c*f.X.x)*dt;st.u=u;st.e=e;
  if(u<=0&&e>FL){const i=idx();if(i>0){st.w=WS[i-1];st.u=1;st.e=Math.max(0,BL-(e-FL))}}else if(u>=1&&e>BL){const i=idx();if(i<WS.length-1){st.w=WS[i+1];st.u=0;st.e=Math.max(0,FL-(e-BL))}}
  const g=frame(st.w,st.x,st.u,st.e);st.z=g.pos.z;
  // 飞出去：往上的速度够大，而浪面开始放平
  const vy=vs*f.T.y+st.v*c*f.X.y,can=onF&&st.u>.36&&(g.T.y<ty0-.0002||p>1.25&&st.u>.50);
  const roof=p>2.2&&p<3.6&&onF;if(roof&&st.u>.40){st.u=.40;if(Math.sin(st.th)>0)st.th=Math.cos(st.th)>0?Math.max(-.15,st.th-dt*6):Math.min(Math.PI+.15,st.th+dt*6)}
  if(!roof&&(in_.j||can&&vy>5&&p<3.5)){const k=in_.j&&!can?0:1,vv=f.X.clone().multiplyScalar(st.v*c).addScaledVector(f.T,st.v*sn+(k?C*.5:0));st.air={x:g.pos.x,y:g.pos.y+.15,z:g.pos.z,vx:vv.x,vy:k?cl(vy*.92+1.6,6,13):6.2+Math.max(0,vv.y)*.5,vz:k?vv.z+C*.72:vv.z,t:0,h:0,sp:0,fl:0,ws:0,wf:0,gr:0,gt:0};if(k)st.air.vz=Math.min(st.air.vz,3.5);burst(g,k?230:70,k?1.5:.8,V(vv.x*.4,vv.y*.5,0));hud.sound?.('snap');return}
  if(p>1.35&&p<3.5&&st.u>.52&&st.u<.64){st.u=.52;if(p>2.35){wipe('冲太高，被浪唇拍下来了');return}if(st.th>0)st.th=st.th<Math.PI/2?Math.max(-.2,st.th-dt*7):Math.min(Math.PI+.2,st.th+dt*7)}
  const inW=g.p>3.55&&g.p<5.3&&st.u>.10&&st.u<.9;if(inW){if(st.v>12.5&&sn>.35&&st.u<.5){st.air={x:g.pos.x,y:top(st.x,st.z).y+.4,z:g.pos.z,vx:st.v*c,vy:8.6,vz:-st.v*sn*.8,t:0,h:0,sp:0,fl:0,ws:0,wf:0,gr:0,gt:0};burst(g,200,1.4);hud.sound?.('snap');return}if(st.u<.62){wipe('被白浪卷走了');return}st.v-=6*dt}
  const tb=g.p>2.15&&g.p<3.6&&st.u>.09&&st.u<.52&&st.e===0;if(tb){st.tubeT+=dt;st.score+=dt*380*st.mult*(1+st.tubeT*.35);st.combo=st.t;if(st.tubeT>.2&&!st.tube){st.tube=1;hud.sound?.('tubeIn')}}else{if(st.tube&&st.tubeT>.5){st.maxTube=Math.max(st.maxTube,st.tubeT);add(500*st.tubeT,'管浪 '+st.tubeT.toFixed(1)+' 秒');hud.sound?.('tubeOut')}st.tube=0;st.tubeT=0}
  if(Math.abs(st.turn)>2&&st.v>11&&st.t-(st.cut||-9)>1.6){st.cut=st.t;if(face>.3)add(140,'浪壁急转');hud.sound?.('snap')}
  if(face>.3)st.score+=dt*45*st.mult}
 const BN=V(0,1,0),FW=V(1,0,0),m4=new T.Matrix4(),q4=new T.Quaternion(),q5=new T.Quaternion();let shA=0,shO=1,was=false,ly=0,lvy=0,ld=0;let cut=true,side='',cy,cp=.25,CP=V(),LK=V(),fv=60;
 function place(dt){const ride=st.mode==='ride',tum=(st.mode==='wipe'||st.mode==='done')&&st.t-st.dead<1.5;S.root.visible=S.skin.visible=ride||tum;U.uBoard.value.w=0;if(tum){tumble(dt);return}if(!ride)return;const t=st.t,a=st.air;let N,F,pos,f=null;
  if(a){pos=V(a.x,a.y,a.z);F=V(a.vx,a.vy*.35,a.vz);if(F.lengthSq()<.1)F.set(1,0,0);F.normalize();N=V(0,1,0)}else{f=frame(st.w,st.x,st.u,st.e);pos=f.pos;N=f.N.clone().lerp(V(0,1,0),.12).normalize();F=f.X.clone().multiplyScalar(Math.cos(st.th)).addScaledVector(f.T,Math.sin(st.th))}
  const k=cut?1:1-Math.exp(-dt*(a?6:14));BN.lerp(N,k).normalize();FW.lerp(F,k);if(FW.lengthSq()<.02)FW.copy(F);FW.addScaledVector(BN,-FW.dot(BN)).normalize();const Rz=FW.clone().cross(BN);m4.makeBasis(FW,BN,Rz);q4.setFromRotationMatrix(m4);
  const turn=a?0:st.turn,lean=cl(turn*.24,-.72,.72);S.root.quaternion.copy(q4);q5.setFromAxisAngle(V(1,0,0),-lean);S.root.quaternion.multiply(q5);if(a){q5.setFromAxisAngle(V(0,1,0),a.sp);S.root.quaternion.multiply(q5);q5.setFromAxisAngle(V(0,0,1),-a.fl+.25*Math.max(0,a.vy*.06));S.root.quaternion.multiply(q5)}S.root.position.copy(pos).addScaledVector(BN,.05);S.board.rotation.z=a?.10:.05;
  S.board.rotation.x=-lean*.30;const up=V(0,1,0).applyQuaternion(S.root.quaternion.clone().invert());up.x*=.35;up.y=Math.max(up.y,.35);up.lerp(V(0,1,0),a?1:.55).normalize();S.body.quaternion.setFromUnitVectors(V(0,1,0),up);
  // 起伏带来的压力：腿会跟着吸收
  const vy=(pos.y-ly)/Math.max(dt,.004);ly=pos.y;const ac=cut?0:cl((vy-lvy)/Math.max(dt,.004)/26,-1,1.2);lvy=vy;ld+=(ac-ld)*Math.min(1,dt*12);
  const tb=st.tube?1:0,tn=Math.abs(turn);let tl=9;if(a&&a.vy<0)tl=Math.max(0,a.y-top(a.x,a.z).y)/Math.max(1,-a.vy);if(was&&!a){S.kick('cr',7.5);S.kick('h01',3.5);S.kick('h11',4)}was=!!a;st.cheer=Math.max(0,(st.cheer||0)-dt);
  S.pose({tn:cl(turn/2.3,-1,1),pump:in_.y>0,stall:in_.y<0?1:0,load:a?0:ld,slope:a?0:cl(-FW.y,-1,1),tube:tb,side:st.side,air:!!a,at:a?a.t:0,ws:a?a.ws:0,wf:a?a.wf:0,grab:a?a.gr:0,tl,cheer:a?0:ss(0,.25,st.cheer)*ss(1.5,1.2,st.cheer),wob:.6+st.v*.05},dt,t);U.uAir.value.copy(FW).multiplyScalar(-(a?Math.hypot(a.vx,a.vy,a.vz):st.v));
  U.uBoard.value.set(pos.x,pos.y,pos.z,1);U.uOc.value+=((st.tube?1:0)-U.uOc.value)*Math.min(1,dt*4);
  acc+=dt;if(!a&&acc>.03){acc=0;const arc=W.arcP(f.p,st.u)+(st.u<=0?-st.e:st.u>=1?st.e:0);const nk={x:st.x-FW.x*.7,m:arc-st.w.z-FR+(Math.abs(FW.x)<1?Math.sin(st.th)*-.7:0),t,w:.30+.10*tn,k:cl(.75+tn*.15,0,1)};nk.s=TR.length?TR[0].s+Math.min(2,Math.hypot(nk.x-TR[0].x,nk.m-TR[0].m)):0;if(TR.length&&TR[0].cut)TR.unshift({...nk,k:0,brk:1});TR.unshift(nk);while(TR.length>E.trail.N)TR.pop()}else if(a&&TR.length&&!TR[0].cut)TR.unshift({...TR[0],k:0,cut:1});
  // 板后的水雾：直线时一条细尾，急转时一大扇
  if(!a){const vw=f.X.clone().multiplyScalar(st.v*Math.cos(st.th)).addScaledVector(f.T,st.v*Math.sin(st.th)),flat=st.u>0&&st.u<.655?ss(.1,.5,f.T.y):0;shA+=dt;if(shA>.021){shA=0;const o=Math.sign(turn)||1,fp=o!==shO;shO=o;E.sheet.push(pos.clone().addScaledVector(FW,-.35).addScaledVector(BN,.02),vw.clone().multiplyScalar(.40).add(V(0,0,flat*C*.6)),Rz.clone().multiplyScalar(o*(1.2+tn*2.2)).addScaledVector(BN,1.4+tn*2.4),fp?0:ss(.35,1.3,tn)*ss(6,12,st.v)*(1-flat*.92)*(1-tv),t)}spA+=dt*(170+tn*820)*ss(6,13,st.v)*(1-tv*.55);while(spA>1){spA--;const r=-.3-Math.random()*.6,q=Math.random(),o=Math.sign(turn||rn()),big=Math.random()<.24*(1-tv*.92),sd=o*(tn*2.3+.6)*q,hh=((.8+tn*1.5)*Math.random()+.5)*(1-tv*.55);E.fan(pos.x+FW.x*r,pos.y+FW.y*r+.08,pos.z+FW.z*r,vw.x*(.28+.3*q)+Rz.x*sd+rn()*1.6,vw.y*.3+BN.y*hh*1.35+rn()*.5+Rz.y*sd,vw.z*(.28+.3*q)+Rz.z*sd+rn()*1.6+flat*C*.6,big?.5+.5*Math.min(1,.16+tn*.27)*(.4+.6*Math.random()):Math.random()*.49,t)}}}
 // 摔下去：人和板分开翻滚，掉进水里
 function tumble(dt){const k=st.t-st.dead,f=st.fall;f.v.y-=10*dt;f.p.addScaledVector(f.v,dt);const w=top(f.p.x,f.p.z).y;if(f.p.y<w-.4){f.v.multiplyScalar(1-Math.min(1,dt*5));f.v.y=Math.max(f.v.y,-1.4)}S.root.position.copy(f.p);q5.setFromAxisAngle(f.ax,dt*f.w*Math.exp(-k*1.1));S.root.quaternion.premultiply(q5);f.b.y-=9*dt;S.board.position.addScaledVector(f.b,dt);S.board.rotation.x+=dt*7;S.board.rotation.y+=dt*4;S.pose({tn:0,load:0,slope:0,stall:0,tube:0,side:1,air:true,at:1,ws:0,wf:3,grab:0,tl:9,free:1},dt,st.t);U.uBoard.value.set(f.p.x,f.p.y,f.p.z,1)}
 // 尾流：记住水上的位置（平水处就是世界坐标），跟着水一起动
 function ribbon(){E.sheet.flush();const{N,p,d,m}=E.trail,t=st.t;m.visible=TR.length>2&&st.mode==='ride';if(!m.visible)return;const LV=3.6,pt=(x,mm)=>{let w=WS[0];for(const q of WS){w=q;if(mm<=-(q.z-BK-BL))break}const P=ph(w,x),arc=mm+w.z+FR;let u,e=0;if(arc<=0){u=0;e=-arc}else if(arc>=W.SP0){u=1;e=arc-W.SP0}else{let lo=0,hi=1;for(let i=0;i<11;i++){const q=(lo+hi)/2;W.arcP(P,q)<arc?lo=q:hi=q}u=(lo+hi)/2}const o=W.pos(w,x,u,e,t);o[3]=P>1.2&&P<5&&u<.80?ss(.54,.40,u):1;return o};
  {let l=null,lr=null;for(const r of TR){const q=pt(r.x,r.m);r.gap=0;if(l&&Math.hypot(q[0]-l[0],q[1]-l[1],q[2]-l[2])>2.2)r.gap=lr.gap=1;l=q;lr=r}}for(let i=0;i<N;i++){const r=TR[Math.min(i,TR.length-1)],nx=TR[Math.min(i+1,TR.length-1)],age=(t-r.t)/LV,on=age<1&&i<TR.length,w=r.w*(1+age*4.2),dx=r.x-nx.x,dm=r.m-nx.m,l=Math.hypot(dx,dm)||1;for(let j=0;j<5;j++){const k=i*5+j;if(!on){p.setXYZ(k,r.x,-50,-r.m);d.setXYZW(k,0,1,0,0);continue}if(r.cut||r.brk){const a=r.cut?nx:TR[i-1]||r,q=pt(a.x,a.m);p.setXYZ(k,q[0],q[1]-6,q[2]);d.setXYZW(k,0,1,0,0);continue}const o=(j/2-1)*w,q=pt(r.x-dm/l*o,r.m+dx/l*o);p.setXYZ(k,q[0],q[1]+.05,q[2]);d.setXYZW(k,j/2-1,cl(age,0,1),r.s,r.gap?0:r.k*q[3])}}p.needsUpdate=d.needsUpdate=true}
 /* 镜头：在身后跟着拐弯，压低、广角；进水管贴近，飞起来拉远 */
 /* 贴着浪时，“身后”可能就是浪里面：只让镜头在靠岸的开阔一侧绕着人转，绝不穿浪、不翻到浪顶上 */
 function sideCam(dt,eye,look,h){const f0=!st.air&&st.e===0?ss(.055,.115,st.u)*ss(.74,.66,st.u)*ss(.6,1.3,st.p):0;sf=cut?f0:sf+(f0-sf)*(1-Math.exp(-dt*(f0>sf?5:2)));
  const ox=eye.x-h.x,oz=eye.z-h.z,Rr=Math.max(5,Math.hypot(ox,oz)),cv=a=>a<-Math.PI/2?a+TAU:a,ph1=cv(Math.atan2(oz,ox)),lo=.42,hi=Math.PI-.42;let tg=ph1;if(ph1<lo||ph1>hi){const mid=ph1<-.9||ph1>Math.PI+.9;tg=mid?(sgn>0?hi:lo):ph1<lo?lo:hi}sgn=tg>Math.PI/2?1:-1;
  if(sf<.01&&!cut){psi=ph1;pss=tg;return}pss=cut?tg:pss+(tg-pss)*(1-Math.exp(-dt*2.6));const want=ph1+(pss-ph1)*sf;psi=cut?want:psi+wrap(want-psi)*(1-Math.exp(-dt*8));
  const cx=Math.cos(psi),cz=Math.sin(psi);eye.x=h.x+cx*Rr;eye.z=h.z+cz*Rr;eye.y=mix(eye.y,Math.max(1.7,h.y*.5+1.),sf*ss(1.2,1.8,st.p));const lx=look.x-h.x,lz=look.z-h.z,l=Math.hypot(lx,lz)||1,k=mix(1,Math.max(0,-(lx*cx+lz*cz)/l),sf);look.x=h.x+lx*k;look.z=h.z+lz*k}
 let sf=0,psi=0,pss=1.5,sgn=1;
 /* 钻管镜头：不切换，从跟拍位置滑进水管、再滑出来。tw 是“在不在管里”的缓冲，边缘抖动不会来回换；tv 是滑动进度 */
 function tubeCam(dt,eye,look,h){const p=st.p,inn=st.free==='tube'||!st.air&&st.e===0&&st.u>.08&&st.u<.56&&p>1.8&&p<3.8;tw=cl(tw+dt*(inn?5:-1.3),0,1);if(cut)tw=tin=inn?1:0;if(tw>.55)tin=1;else if(tw<.12)tin=0;if(st.air||st.p<1.5)tin=0;
  const g=cut?1:Math.min(1,dt*60);tvv+=((tin-tv)*40-tvv*12.6)*dt*g;tv=cl(tv+tvv*dt,0,1);if(cut){tv=tin;tvv=0}if(tv<.002)return;
  // 身后多远：越往后浪越塌，只退到水管还张开的地方
  const w=st.w,q=st.side;let D=4.8;while(D>1.6&&ph(w,h.x-q*(D+.8))>3.42)D-=.2;tD+=(D-tD)*(cut?1:1-Math.exp(-dt*(D<tD?7:2)));
  const x=h.x-q*tD,P=ph(w,x),am=W.crH(w.k,x)*w.amp,a=W.at(P,.33),b=W.at(P,.60),c=W.at(P,.52),zz=W.crZ(w.k,x)*w.amp+w.z,lo=W.at(P,.19)[1]*am;
  const y=cl(h.y+.95,lo+1.1,Math.max(lo+1.1,c[1]*am*.62)),z=zz+mix(a[0],b[0],.40);te.set(x,y,z);tl_.set(h.x+q*6,mix(h.y+1.,y,.45),mix(h.z,z,.35)+.2);eye.lerp(te,tv);look.lerp(tl_,tv)}
 /* 某一点附近的水：wet=在水里；fl/ce=所在空腔的底和顶（没有顶就是露天） */
 function room(x,y,z){let w=WS[0];for(const q of WS){w=q;if(z>=q.z-BK-BL)break}const H=W.hits(w,x,z,st.t);let n=0;for(const k of H)if(k.y>y)n++;const wet=n%2===1;if(n===0||H.length<3||H[1].y-H[2].y<1.6||n===1&&tv<.3&&!tin)return{wet,fl:H[0]?H[0].y:0,ce:1e9};return{wet,fl:H[2].y,ce:H[1].y}}
 /* 弹簧臂：从人往镜头方向探，碰到水就停在水前面；收得快、放得慢，不闪 */
 function arm(dt,h){hv.set(0,1,0).applyQuaternion(S.root.quaternion);if(st.air)hv.set(0,1,0);up_.lerp(hv,cut?1:1-Math.exp(-dt*10));hv.copy(h).addScaledVector(up_,1.0);let k=1;const N=16;for(let i=2;i<=N;i++){const f=i/N,x=hv.x+(CP.x-hv.x)*f,y=hv.y+(CP.y-hv.y)*f,z=hv.z+(CP.z-hv.z)*f,r=room(x,y,z);if(r.ce<1e8&&(r.wet||y>r.ce-.30)||r.ce>1e8&&r.wet&&r.fl-y>2.2){k=(i-1.4)/N;blk=[f.toFixed(2),r.wet,r.fl.toFixed(1),r.ce>1e8?'天':r.ce.toFixed(1),y.toFixed(1),x.toFixed(0)].join(',');break}blk='-'}
  k=Math.max(.24,k);ak=cut?k:k<ak?ak+(k-ak)*(1-Math.exp(-dt*8)):ak+(k-ak)*(1-Math.exp(-dt*1.8));EP.lerpVectors(hv,CP,ak);
  // 离水面留一点高度；在水管里还要离顶远一点
  let need=-9,ce=1e9;for(const[a,b]of[[0,0],[.8,0],[-.8,0],[0,.8],[0,-.8]]){const r=room(EP.x+a,EP.y,EP.z+b);need=Math.max(need,r.fl);ce=Math.min(ce,r.ce)}need+=mix(.95,.6,tv);if(ce<1e8)need=Math.min(need,Math.max(ce-.7,need-1.5));fl=cut?need:Math.max(need-.25,fl+(need-fl)*(1-Math.exp(-dt*(need>fl?16:3))));if(EP.y<fl)EP.y=fl;if(ce<1e8&&EP.y>ce-.45)EP.y=ce-.45;
  // 不管什么原因，镜头相对人每秒最多挪 26 米：再急也是滑过去，不会蹦
  of_.copy(EP).sub(h);if(!cut){up2.copy(of_).sub(ofp);const l=up2.length(),mx=26*Math.max(dt,1e-4);if(l>mx){of_.copy(ofp).addScaledVector(up2,mx/l);EP.copy(h).add(of_)}}ofp.copy(of_)}
 let blk='';let tw=0,tin=0,tv=0,tvv=0,tD=4.8,ak=1;const te=V(),tl_=V(),hv=V(),EP=V(),up_=V(0,1,0),of_=V(),ofp=V(),up2=V();
 function camera(dt){const t=st.t,m=st.mode==='ride'?(st.free&&st.free!=='tube'?st.free:'chase'):st.mode==='menu'?'menu':'wipe';if((m==='menu')!==(side==='menu')||m==='wipe'&&side!=='wipe')cut=true;side=m;let fov=62,sm=9;const eye=V(),look=V(),h=S.root.position;
  if(m==='menu'){const w=st.w,d=Math.max(w.d,0),x=w.x0+d+26;cx0=cut?x:cx0+(x-cx0)*Math.min(1,dt*1.5);eye.set(cx0+6,2.2+Math.sin(t*.5)*.2,w.z+20);look.set(cx0-16,4.2,w.z-1);fov=58;if(cut||w!==mW){cut=true;mW=w}}
  else if(m==='wipe'){const k=t-st.dead;if(cut){wp.copy(CP);wl.copy(h)}wp.z+=dt*C*.8;wl.z+=dt*C*.6;wp.y+=(5.5-wp.y)*dt*.8;wl.y+=(5.8-wl.y)*dt*1.1;wl.x+=(wp.x+14-wl.x)*dt*.5;wl.z+=(wp.z-24-wl.z)*dt*.6;eye.copy(wp);look.copy(wl);fov=60;cut=false}
  else if(m==='near'){eye.copy(h).addScaledVector(V(FW.x,0,FW.z).normalize(),2.2).add(V(FW.z*2.2,.9,-FW.x*2.2));look.copy(h).y+=.7;fov=42;sm=30}
  else{const a=st.air,yaw=a?Math.atan2(a.vx,a.vz):Math.atan2(Math.cos(st.th),-Math.sin(st.th));if(cut||cy===undefined)cy=yaw;else cy+=wrap(yaw-cy)*(1-Math.exp(-dt*(a?1.1:2.3)));const far=(st.view==='far'?12.5:8.6)+(a?2.6:0)+cl((st.v-12)*.16,-.5,1.6),dx=Math.sin(cy),dz=Math.cos(cy);eye.set(h.x-dx*far,h.y+(a?1.4:3.0),h.z-dz*far);const cl0=st.air?0:cl(FW.y,-.7,.7);look.set(h.x+dx*7,h.y+(a?.6:.9)+cl0*5.5,h.z+dz*7);fov=64+cl((st.v-12)*1.2,-3,12);sm=a?7:10;if(!a){const f=frame(st.w,st.x,st.u,st.e),k=st.u>0&&st.u<.655?ss(.12,.6,f.T.y)*ss(.95,.45,Math.sin(st.th)*.6+.3):0;wk+=(k-wk)*(cut?1:1-Math.exp(-dt*3));const cu=k*ss(1.,1.8,f.p);ck+=(cu-ck)*(cut?1:1-Math.exp(-dt*4));eye.x+=dx*far*ck*.95+st.side*3.5*ck;eye.z+=wk*8.5+ck*4;look.x-=dx*7*ck*.9;eye.y+=wk*(1.2-h.y*.35);look.z-=wk*2;look.y+=wk*1.2}else wk*=1-Math.min(1,dt*2)
   sideCam(dt,eye,look,h);tubeCam(dt,eye,look,h);fov=mix(fov,76,tv);sm=mix(sm,12,tv)}
  if(m!=='wipe'){const vx=(h.x-ph0.x),vz=(h.z-ph0.z);if(!cut&&m!=='menu'){CP.x+=vx;CP.z+=vz;LK.x+=vx;LK.z+=vz}const k=cut?1:1-Math.exp(-dt*sm);CP.lerp(eye,k);LK.lerp(look,k)}else{CP.copy(eye);LK.copy(look)}ph0.copy(h);
  if(m==='chase'){arm(dt,h)}else if(m!=='wipe'||1){let y=-9;for(const[a,b]of[[0,0],[1.3,0],[-1.3,0],[0,1.3],[0,-1.3]])y=Math.max(y,top(CP.x+a,CP.z+b).y);const need=y+.95;fl=cut?need:Math.max(need,fl+(need-fl)*Math.min(1,dt*3));if(CP.y<fl)CP.y=fl;EP.copy(CP)}
  fv+=(fov-fv)*(cut?1:1-Math.exp(-dt*4));cam.fov=fv;const sh=.012*cl(st.v/12,.3,1.6);cam.position.set(EP.x+Math.sin(t*13.1)*sh,EP.y+Math.sin(t*17.3)*sh,EP.z);const rl=st.mode==='ride'&&!st.air?cl(-st.turn*.045,-.12,.12):0;roll+=(rl-roll)*Math.min(1,dt*4);cam.up.set(0,1,0);cam.lookAt(LK);cam.rotateZ(-roll);cam.updateProjectionMatrix();U.uIn.value=m==='chase'?tv:0;E.cut=cut;cut=false}
 let wk=0,ck=0,cx0=0,mW=null,fl=-9,roll=0;const ph0=V(),wp=V(),wl=V();
 function tick(dt){dt=cl(dt,0,.05);const n=Math.max(1,Math.ceil(dt/.0125));for(let i=0;i<n;i++)step(dt/n);U.uT.value=st.t;U.uV.value=8.2;place(dt);ribbon();if(st.mode==='amb'){U.uCx.value=st.x;return}camera(dt);U.uCx.value=st.mode==='menu'?cam.position.x-14:mix(st.x,cam.position.x,.35);if(SH){SH.hills.position.set(st.x*.94,0,U.uBz.value+46);SH.isl.position.set(st.x*.9,0,st.z)}st.wet=Math.max(0,st.wet-dt*.6);E.PU.wet.value=st.wet;hud.tick?.(st,dt)}
 waves(0,1);
 return{dbg:()=>ak.toFixed(2)+' tv '+tv.toFixed(2)+' 侧 '+sf.toFixed(2)+' 角 '+psi.toFixed(2)+' '+pss.toFixed(2)+' 臂末 '+blk,st,tick,start,keys,S,frame,top,put(s,u,th,v,e=0){start();st.mode='ride';st.w.d=120;st.w.x0=st.x-120-s*W.LS;st.u=u;st.e=e;st.th=th;st.v=v;snap();S.root.position.copy(frame(st.w,st.x,u,e).pos);cut=true},menu(){st.mode='menu';st.over=null;hud.mode?.('menu')}}}
