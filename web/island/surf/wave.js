// 冲浪用的大浪：截面随“破碎进度 φ”连续变化（0 涌浪 → 1 变陡 → 2 抛出浪唇 → 3 砸水成管 → 4 塌 → 5 白水 → 6 平息）
// JS（冲浪手的物理）和着色器读同一张截面表，人永远贴在浪面上。坐标：x 沿浪、z 朝岸为正、y 向上，浪在 z 方向静止（跟着浪走的坐标系）
export const NU=208,NP=121,PM=6,C=9,KS=1.75,LS=1.9,GAP=170;                  // 截面采样数、进度采样数、最大进度、浪往岸边走的速度
// 每个进度一行：从岸侧平水 → 浪底 → 浪壁 → 顶 → 唇内 → 唇尖 → 唇外 → 浪脊 → 浪背 → 外海
const KEY=[
 [0,  [16,0],[9.6,0],[6,.02],[3.9,.34],[2.5,.82],[1.4,1.30],[.55,1.68],[.05,1.88],[-.35,1.99],[-.7,2.06],[-1.0,2.10],[-2.0,2.05],[-5.6,1.36],[-11,.42],[-22,0]],
 [1,  [16,0],[8.8,-.06],[4.7,-.26],[2.3,.10],[1.05,.92],[.42,1.92],[.18,2.86],[.24,3.34],[.34,3.60],[.42,3.76],[.16,3.90],[-1.0,3.84],[-4.4,2.62],[-9.8,.84],[-22,0]],
 [1.6,[16,0],[8.4,-.10],[4.3,-.36],[1.75,-.04],[.35,.92],[-.20,2.06],[-.05,3.12],[.55,3.66],[1.15,3.80],[1.72,3.66],[1.40,4.04],[-.35,4.18],[-4.0,2.96],[-9.4,1.0],[-22,0]],
 [2,  [16,0],[8.2,-.12],[4.1,-.40],[1.45,-.14],[-.15,.92],[-.72,2.16],[-.25,3.30],[.95,3.82],[2.15,3.62],[3.05,2.95],[2.72,3.66],[.35,4.30],[-3.7,3.10],[-9.2,1.08],[-22,0]],
 [2.5,[16,0],[8.2,-.12],[4.0,-.42],[1.25,-.18],[-.55,.92],[-1.12,2.20],[-.50,3.34],[1.05,3.76],[2.85,3.14],[4.15,1.55],[4.05,2.55],[1.05,4.22],[-3.4,3.12],[-9.0,1.10],[-22,0]],
 [3,  [16,0],[8.4,-.10],[3.9,-.40],[1.15,-.18],[-.75,.90],[-1.28,2.10],[-.62,3.14],[1.10,3.48],[3.25,2.50],[4.95,-.10],[5.35,1.05],[1.70,3.98],[-3.0,3.06],[-8.8,1.12],[-22,0]],
 [3.6,[16,0],[9.2,-.05],[4.2,-.36],[1.55,-.24],[-.25,.55],[-.72,1.45],[-.10,2.28],[1.55,2.56],[3.70,1.80],[5.75,-.20],[6.25,.95],[2.40,3.40],[-2.6,2.74],[-8.6,1.06],[-22,0]],
 [4.2,[16,0],[10.5,0],[5.4,-.30],[3.0,-.40],[1.6,-.20],[1.2,.15],[1.7,.55],[3.0,.72],[4.9,.45],[6.95,-.25],[7.35,.80],[3.40,2.55],[-2.0,2.10],[-8.4,.90],[-22,0]],
 [5,  [16,0],[12,0],[8,-.35],[6,-.5],[5,-.5],[4.8,-.45],[5.2,-.4],[6,-.4],[7.2,-.4],[8.5,-.25],[8.5,.62],[4.8,1.50],[-1.0,1.16],[-8.0,.56],[-22,0]],
 [6,  [16,0],[13,0],[11,-.2],[10.4,-.3],[10,-.3],[10,-.3],[10,-.3],[10.2,-.3],[10.4,-.25],[10.8,-.12],[10.6,.16],[7.0,.50],[0,.42],[-8,.22],[-22,0]]];
const M=KEY[0].length-1,TIPJ=9;
// 控制点在 u 上的分布：浪壁和浪唇采样密
const UJ=[0,.055,.115,.19,.28,.37,.455,.535,.60,.655,.70,.79,.88,.945,1];
export const TIPU=UJ[TIPJ];
const cr=(a,b,c,d,t)=>.5*(2*b+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(3*b-a-3*c+d)*t*t*t);
// 单调不均匀节点的三次插值
function herm(X,Y,x){let i=0;while(i<X.length-2&&x>X[i+1])i++;const h=X[i+1]-X[i],t=(x-X[i])/h,m=k=>k<=0?(Y[1]-Y[0])/(X[1]-X[0]):k>=X.length-1?(Y[k]-Y[k-1])/(X[k]-X[k-1]):((Y[k]-Y[k-1])/(X[k]-X[k-1])*(X[k+1]-X[k])+(Y[k+1]-Y[k])/(X[k+1]-X[k])*(X[k]-X[k-1]))/(X[k+1]-X[k-1]);
 const t2=t*t,t3=t2*t;return(2*t3-3*t2+1)*Y[i]+(t3-2*t2+t)*h*m(i)+(3*t2-2*t3)*Y[i+1]+(t3-t2)*h*m(i+1)}
/* A：z,y,弧长,水厚；B：天光遮蔽,阳光穿过的水厚(0=直射),法线 z,y */
export const A=new Float32Array(NU*NP*4),B=new Float32Array(NU*NP*4);
export function bake(sun){for(let j=0;j<NP;j++)bakeRow(sun,j)}
// 分批算，每次最多占几毫秒，岛不会卡一下
export async function bakeSlow(sun){let t=performance.now();for(let j=0;j<NP;j++){bakeRow(sun,j);if(performance.now()-t>5){await new Promise(r=>setTimeout(r,12));t=performance.now()}}}
function bakeRow(sun,j){const KP=KEY.map(k=>k[0]);
 {const p=j/(NP-1)*PM,cz=[],cy=[];for(let m=0;m<M;m++){cz.push(KS*herm(KP,KEY.map(k=>k[m+1][0]),p));cy.push(KS*herm(KP,KEY.map(k=>k[m+1][1]),p))}
  let s=0;const Z=[],Y=[];for(let i=0;i<NU;i++){const u=i/(NU-1);Z.push(herm(UJ,cz,u));Y.push(herm(UJ,cy,u));if(i)s+=Math.hypot(Z[i]-Z[i-1],Y[i]-Y[i-1]);A.set([Z[i],Y[i],s,0],(j*NU+i)*4)}
  // 二维光线：求天光、阳光路径和水厚
  const hit=(z,y,dz,dy,skip)=>{const h=[];for(let k=0;k<NU-1;k+=1){if(Math.abs(k-skip)<2)continue;const az=Z[k]-z,ay=Y[k]-y,ez=Z[k+1]-Z[k],ey=Y[k+1]-Y[k],D=dz*ey-dy*ez;if(Math.abs(D)<1e-7)continue;const t=(az*ey-ay*ez)/D,q=(az*dy-ay*dz)/D;if(t>.015&&q>=0&&q<1)h.push(t)}return h.sort((a,b)=>a-b)};
  const sl=Math.hypot(sun[2],sun[1]),sz=sun[2]/sl,sy=sun[1]/sl;
  for(let i=0;i<NU;i++){const a=Math.max(0,i-1),b=Math.min(NU-1,i+1);let tz=Z[b]-Z[a],ty=Y[b]-Y[a];const l=Math.hypot(tz,ty)||1;tz/=l;ty/=l;const nz=ty,ny=-tz,z=Z[i]+nz*.01,y=Y[i]+ny*.01;
   let o=0,w=0;for(let r=0;r<13;r++){const an=-1.4+r*2.8/12,c=Math.cos(an),dz=nz*c-ny*Math.sin(an),dy=ny*c+nz*Math.sin(an),g=c*(.35+.65*Math.max(0,dy));w+=c*.68;if(dy>-.15&&!hit(z,y,dz,dy,i).length)o+=g*1.35}
   // 朝太阳走，水里的总路程
   const f=hit(Z[i]+nz*.004,Y[i]+ny*.004,sz,sy,i);let wet=0;if(nz*sz+ny*sy<0){let q=0;for(let k=0;k<f.length;k+=2)wet+=f[k]-q,q=f[k+1]??f[k];if(!f.length)wet=Y[i]>KS*.8?.15:14}else for(let k=0;k+1<f.length;k+=2)wet+=f[k+1]-f[k];
   const th=hit(Z[i]-nz*.004,Y[i]-ny*.004,-nz,-ny,i)[0]??14,g=(j*NU+i)*4;A[g+3]=Math.min(14,th);B.set([Math.min(1,o/w),Math.min(14,wet),nz,ny],g)}
  // 抹平硬跳变
  for(let q=0;q<2;q++)for(const[R,c]of[[A,3],[B,0],[B,1]]){const t=[];for(let i=0;i<NU;i++)t.push(R[(j*NU+i)*4+c]);for(let i=1;i<NU-1;i++)R[(j*NU+i)*4+c]=t[i]*.5+(t[i-1]+t[i+1])*.25}}}
/* 沿浪方向离破碎点 s 米处的进度；s>0 是还没破的前方 */
const SP=[[-420,6],[-150,5.9],[-70,5.3],[-38,4.7],[-25,4.1],[-17,3.5],[-9,3.02],[-3,2.72],[1.5,2.2],[5,1.72],[10,1.2],[17,.8],[30,.42],[60,.12],[140,0],[900,0]];
const SX=SP.map(p=>p[0]),SY=SP.map(p=>p[1]);
const phase0=s=>s<=SX[0]?6:s>=140?0:Math.min(6,Math.max(0,herm(SX,SY,s)));
export const PHN=1024;export const PH=new Float32Array(PHN);for(let i=0;i<PHN;i++)PH[i]=phase0(-160+320*i/(PHN-1));
const ss=(a,b,x)=>{const t=Math.min(1,Math.max(0,(x-a)/(b-a)));return t*t*(3-2*t)};
/* 一道浪：x0 最先破的位置，d 已经破开的半宽（负数=还没破），amp 高矮。从 x0 往两边同时破 */
export const sOf=(w,x,t)=>{const s=Math.sqrt((x-w.x0)**2+16)-w.d,k=ss(-70,-8,s)*ss(80,20,s);return s+(Math.sin(x*.043+t*.11)*3.4+Math.sin(x*.117-t*.17)*1.7+Math.sin(x*.31+1.3)*.6)*k};
export const phi=(w,x,t)=>Math.min(w.cap,phase0(sOf(w,x,t)/LS));
export const chop=(x,z,t)=>{const q=z-C*t;return Math.sin(x*.21+q*.13+t*.5)*.20+Math.sin(x*-.13+q*.29+t*.8)*.15+Math.sin(x*.47-q*.21+t*1.2)*.08+Math.sin(x*.71+q*.66+t*1.7)*.045};
/* 浪峰不是一条直线：沿浪方向有高有低、有前有后，每道浪的种子 k 不同（和着色器里 crH / crZ 一致） */
export const crH=(k,x)=>1+Math.sin(x*.034+k*1.7)*.19+Math.sin(x*.079+k*3.1+1.)*.135+Math.sin(x*.173+k*5.3)*.075+Math.sin(x*.41+k*2.3)*.034;
export const crZ=(k,x)=>Math.sin(x*.023+k*2.9)*4.4+Math.sin(x*.061+k*4.7)*2.3+Math.sin(x*.149+k*1.3)*.85;
export const crW=u=>ss(0,.24,u)*ss(1,.82,u);
// 取浪面一点：[z,y,弧长,水厚]
export function at(phi,u,R=A){const x=Math.min(NU-1.001,Math.max(0,u*(NU-1))),y=Math.min(NP-1.001,Math.max(0,phi/PM*(NP-1))),i=Math.floor(x),j=Math.floor(y),a=x-i,b=y-j,k=(j*NU+i)*4,o=[0,0,0,0];for(let c=0;c<4;c++)o[c]=(R[k+c]*(1-a)+R[k+4+c]*a)*(1-b)+(R[k+NU*4+c]*(1-a)+R[k+NU*4+4+c]*a)*b;return o}
// 浪面上的世界坐标；e 是截面两端再往外的米数
export function pos(w,x,u,e,t){const p=phi(w,x,t),a=at(p,u),z=a[0]+(u<.5?e:-e)+crZ(w.k||0,x)*w.amp*crW(u),y=a[1]*w.amp*crH(w.k||0,x),m=1+(.35-1)*ss(.6*KS,2.5*KS,a[1]);return[x,y+chop(x,z+w.z,t)*m*ss(-.6,.2,a[1]/KS+.45),z+w.z,p]}
// 某个 (x,z) 上方所有的浪面高度：[{y,u,e,up}]，从高到低
export function hits(w,x,z,t){const o=[],p=phi(w,x,t),q=z-w.z,a0=at(p,0),a1=at(p,1),m=y=>1+(.35-1)*ss(.6*KS,2.5*KS,y),c=chop(x,z,t),am=w.amp*crH(w.k||0,x),dz=crZ(w.k||0,x)*w.amp;if(q>=a0[0]){o.push({y:a0[1]*am+c,u:0,e:q-a0[0],up:1});return o}if(q<=a1[0]){o.push({y:a1[1]*am+c,u:1,e:a1[0]-q,up:1});return o}let l=a0;const n=140;for(let i=1;i<=n;i++){const b=at(p,i/n);b[0]+=dz*crW(i/n);if((l[0]-q)*(b[0]-q)<=0&&l[0]!==b[0]){const f=(q-l[0])/(b[0]-l[0]),y=l[1]+(b[1]-l[1])*f;o.push({y:y*am+c*m(y),u:(i-1+f)/n,e:0,up:b[0]<l[0]})}l=b}return o.sort((a,b)=>b.y-a.y)}

/* 相邻两道浪之间的平水面怎么分：浪前 FL 米归后一道，浪后 BL 米归前一道 */
export const FR=16*KS,BK=22*KS,FL=45,BL=GAP-FR-BK-FL,SP0=FR+BK;
export const arcP=(p,u)=>at(p,u)[2]+u*(SP0-at(p,1)[2]);            // 拉匀后的弧长：平水处正好等于 -z，和着色器一致
// 沿截面走 ds 米（正=往外海），返回 [u,e]
export function walk(p,u,e,ds){const S=at(p,1)[2];let a=(u<=0?-e:u>=1?S+e:at(p,u)[2])+ds;if(a<=0)return[0,-a];if(a>=S)return[1,a-S];let lo=0,hi=1;for(let i=0;i<15;i++){const m=(lo+hi)/2;at(p,m)[2]<a?lo=m:hi=m}return[(lo+hi)/2,0]}
