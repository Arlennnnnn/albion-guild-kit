// 把冲浪放进公会岛的海里：平时在岛的左前方外海一道道来浪；冲浪时岛、天空、大浪合成同一个画面
// 两个坐标系：冲浪里 +z 永远朝岸，人沿 x 走就是绕着岛走；这里负责和岛的坐标互换
import{engine,T,W,SUN}from'./engine.js?v=fa7d689bd3';import{game}from'./game.js?v=fa7d689bd3';import{audio}from'./audio.js?v=fa7d689bd3';
const D0=520,BE=.34,CB=Math.cos(BE),SB=Math.sin(BE),N0=[-.367,.930],PH0=Math.atan2(N0[1],N0[0]),PR=230,ez=x=>{x=Math.min(1,Math.max(0,x));return x*x*x*(x*(6*x-15)+10)};
export async function surfIsle(X){
 const{R,cam,U}=X,zz=()=>new Promise(r=>setTimeout(r,16));await W.bakeSlow(SUN.toArray());
 const bin=await fetch(new URL('./surfer.bin?v=fa7d689bd3',import.meta.url)).then(async r=>{if(!r.ok)throw Error('surfer '+r.status);const b=await r.arrayBuffer(),h=new Uint8Array(b,0,2);return h[0]===31&&h[1]===139?new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer():b});
 const hud={};
 const E=engine(null,{embed:{R,pa:U.uPa.value,sd:X.sd,fog:[0.2541,0.7509,2.3504],world(rt){R.setRenderTarget(rt);R.render(X.scene,cam)}}});await zz();
 const G=game(E,hud,bin),st=G.st,A=audio(),M=new T.Matrix4(),Mi=new T.Matrix4(),pa=U.uPa.value;let phi=PH0,D=D0,px=0,pz=0,on=false,fly=9,cut=true;
 st.mode='amb';st.x=0;st.z=0;px=0;pz=0;
 // 冲浪坐标 → 岛坐标：浪斜着打向岛，岛始终在前进方向的右前方；一路滑下去会慢慢绕岛转一点（转太多阳光方向就对不上了）
 const pos=[0,0];function frame(){const nx=Math.cos(phi),nz=Math.sin(phi),xc=st.x+D*CB,zc=st.z+D*SB;M.set(-nz,0,-nx,nz*xc+nx*zc, 0,1,0,0, nx,0,-nz,-nx*xc+nz*zc, 0,0,0,1);Mi.copy(M).invert();E.U.uF.value.set(-nz,-nx,nz*xc+nx*zc, nx,-nz,-nx*xc+nz*zc, 0,0,1);E.U.uSw.value=st.z;pos[0]=D*(nz*CB+nx*SB);pos[1]=D*(nz*SB-nx*CB);return pos}
 function track(dt){const dx=st.x-px,dz=st.z-pz;px=st.x;pz=st.z;if(Math.abs(dx)<30)phi+=dx/D*.22*Math.max(0,1-Math.abs(phi-PH0)/.42);D+=Math.abs(dz)<30?W.C*dt-dz:0;D+=(D0-D)*(1-Math.exp(-dt*.22));D=Math.max(490,Math.min(600,D))}
 {const c=frame();pa.set(c[0],c[1],PR,0)}
 // 先把着色器编译好，免得第一次出现时顿一下
 E.scene.updateMatrixWorld(true);try{await R.compileAsync(E.scene,E.cam)}catch(_){}
 let k=0;const P0=new T.Vector3(),Q0=new T.Vector3(),a=new T.Vector3(),b=new T.Vector3();let f0=33;
 const S={E,G,A,hud,st,get phi(){return phi},get D(){return D},pos,get flying(){return fly<1},
  // 平时：接着岛的画面往上画
  ambient(dt){k=Math.min(1,k+dt*.5);pa.w=ez(k);if(cut){pa.z=PR;cut=false}G.tick(Math.min(dt,.05));const c=frame();
   // 浪区不在画面里就不画，一点显卡都不占
   q4.multiplyMatrices(cam.projectionMatrix,cam.matrixWorldInverse.copy(cam.matrixWorld).invert());fr.setFromProjectionMatrix(q4);sp.center.set(c[0],0,c[1]);S.seen=fr.intersectsSphere(sp);if(!S.seen)return c;const cs=E.cam;cs.matrixAutoUpdate=false;cs.matrix.multiplyMatrices(Mi,cam.matrixWorld);cs.matrix.decompose(cs.position,cs.quaternion,cs.scale);cs.updateMatrixWorld(true);cs.projectionMatrix.copy(cam.projectionMatrix);cs.projectionMatrixInverse.copy(cam.projectionMatrixInverse);E.U.uLd.value=1;E.U.uRt.value.setFromMatrixColumn(cs.matrixWorld,0);E.U.uUp.value.setFromMatrixColumn(cs.matrixWorld,1);const ac=R.autoClear;R.autoClear=false;R.render(E.scene,cs);R.autoClear=ac;return c},
  start(){on=true;E.size();E.U.uLd.value=0;pa.w=1;k=1;if(st.mode==='amb'){fly=0;P0.copy(cam.position);a.set(0,0,-1).transformDirection(cam.matrixWorld);Q0.copy(cam.position).addScaledVector(a,300);f0=cam.fov}G.keys.clear();G.start();px=st.x;pz=st.z;A.on();S.resize=()=>E.size()},
  stop(){on=false;S.resize=null;st.mode='amb';st.over=null;st.wet=0;G.S.root.visible=G.S.skin.visible=false;E.trail.m.visible=false;E.sheet.clear();E.sheet.flush();E.U.uBoard.value.w=0;E.U.uIn.value=0;phi=PH0;D=D0;px=st.x;pz=st.z;cut=true;E.free();R.setRenderTarget(null);A.idle?.()},
  tick(dt){if(!on)return;st.auto=fly<1?'w':S.auto||null;E.cam.matrixAutoUpdate=true;G.tick(dt);track(dt);const c=frame();
   // 开场：镜头从岛上一路退到海面，落到冲浪手身后；海面范围同时铺开
   if(fly<1){fly=Math.min(1,fly+dt/3.4);const q=ez(fly),cs=E.cam;a.copy(P0).applyMatrix4(Mi);b.copy(Q0).applyMatrix4(Mi);cs.getWorldDirection(P1);const L=q<1?1:1;L1.copy(cs.position).addScaledVector(P1,60);cs.position.lerpVectors(a,cs.position,q);cs.position.y+=Math.sin(q*Math.PI)*14;b.lerp(L1,ez(Math.min(1,fly*1.15)));cs.up.set(0,1,0);cs.lookAt(b);cs.fov=f0+(cs.fov-f0)*q*L;cs.updateProjectionMatrix()}
   pa.x=c[0];pa.y=c[1];pa.z=PR+(5200-PR)*Math.pow(ez(fly/.8),2);if(fly>=1)pa.z=5200;A.tick(st)},
  render(dt){const cs=E.cam;cs.updateMatrixWorld();cam.matrixAutoUpdate=true;q4.multiplyMatrices(M,cs.matrixWorld).decompose(cam.position,cam.quaternion,cam.scale);cam.updateMatrixWorld();cam.projectionMatrix.copy(cs.projectionMatrix);cam.projectionMatrixInverse.copy(cs.projectionMatrixInverse);U.uC.value.set(cam.position.x,cam.position.z);E.render(dt,E.cut||fly<1)}};
 const fr=new T.Frustum(),sp=new T.Sphere(new T.Vector3(),PR),P1=new T.Vector3(),L1=new T.Vector3(),q4=new T.Matrix4();return S}
