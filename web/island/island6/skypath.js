// 浮空水道的走线：从主峰瀑布口引水，绕岛一圈一路往下，最后落进东边的海。只放数据和几何，main.js 摆浮岛上的树、sky.js 造模型和玩法都用这一份
import*as T from'../three.module.min.js?v=r170';
import{ss,hAt,rng}from'./world.js?v=0ba7eeff51';
const PT=[[37.6,-68],[38,-57],[42.5,-45],[58,-37.5],[82,-44],[112,-62],[146,-84],[163,-116],[148,-152],[108,-180],[62,-192],[20,-182],[-18,-190],[-58,-206],[-102,-190],[-132,-158],[-166,-138],[-188,-104],[-180,-66],[-166,-34],[-182,2],[-190,40],[-168,78],[-150,112],[-112,130],[-86,160],[-44,172],[0,160],[40,160],[82,166],[116,150],[150,144],[180,116],[186,84],[196,56]];
// 里程比例 → 水面高度。平缓的漂流段和陡的滑道交替
const YS=[[0,52.6],[.03,51.6],[.12,49.6],[.19,48.8],[.235,43],[.31,42],[.40,41],[.435,35.6],[.50,34.6],[.585,33.6],[.625,27.2],[.70,26.2],[.79,25],[.825,19.4],[.90,18.2],[.945,17],[.98,10.6],[1,10.2]];
export const HW=6.4;
const c=new T.CatmullRomCurve3(PT.map(p=>new T.Vector3(p[0],0,p[1])),false,'centripetal');c.arcLengthDivisions=2400;
export const L=Math.floor(c.getLength()),n=L+1;
export const PX=new Float32Array(n+1),PY=new Float32Array(n+1),PZ=new Float32Array(n+1),YW=new Float32Array(n+1),KP=new Float32Array(n+1),BK=new Float32Array(n+1),SL=new Float32Array(n+1);
{const P=c.getSpacedPoints(L);const mono=u=>{let i=1;while(i<YS.length-1&&YS[i][0]<u)i++;const a=YS[i-1],b=YS[i],k=ss(0,1,(u-a[0])/(b[0]-a[0]));return a[1]+(b[1]-a[1])*((u-a[0])/(b[0]-a[0])*.35+k*.65)};
 for(let i=0;i<=L;i++){PX[i]=P[i].x;PZ[i]=P[i].z;PY[i]=mono(i/L)}
 const blur=(a,r,k)=>{for(let q=0;q<k;q++){const s=a.slice();for(let i=0;i<=L;i++){let v=0,m=0;for(let j=-r;j<=r;j++){const e=i+j;if(e<0||e>L)continue;v+=s[e];m++}a[i]=v/m}}};
 blur(PY,5,3);for(let i=0;i<=L;i++){const a=Math.max(0,i-1),b=Math.min(L,i+1);let y=Math.atan2(PX[b]-PX[a],PZ[b]-PZ[a]);if(i){while(y-YW[i-1]>Math.PI)y-=2*Math.PI;while(y-YW[i-1]<-Math.PI)y+=2*Math.PI}YW[i]=y;SL[i]=(PY[a]-PY[b])/(b-a)}
 for(let i=0;i<=L;i++){const a=Math.max(0,i-2),b=Math.min(L,i+2);KP[i]=(YW[b]-YW[a])/(b-a)}blur(KP,4,2);
 for(let i=0;i<=L;i++)BK[i]=Math.max(-.40,Math.min(.40,KP[i]*17));blur(BK,7,2);
 for(const a of[PX,PY,PZ,YW,KP,BK,SL])a[n]=a[L]}
// 断流处：船从上一段的水口飞到下一段
export const GAPS=[[.212,15],[.604,17]].map(([u,w])=>[Math.round(u*L),Math.round(u*L)+w]);
export const START=36,FIN=L-9,NR=14;
export const RINGS=Array.from({length:NR},(_,i)=>{let d=START+(FIN-START)*i/(NR-1);for(const g of GAPS)if(d>g[0]-7&&d<g[1]+9)d=g[0]-7;return d});
const lp=(a,d)=>{d=Math.max(0,Math.min(L,d));const i=Math.floor(d),f=d-i;return a[i]+(a[i+1]-a[i])*f};
export const val=lp;
// 水道半宽：引水口窄，断流后的接水口由窄变宽
export const hw=d=>{let k=.50+.50*ss(6,30,d);for(const g of GAPS)if(d>=g[1]-.01)k*=.80+.20*ss(g[1],g[1]+9,d);return HW*k};
export const inGap=d=>GAPS.find(g=>d>g[0]&&d<g[1]);
// 两边卷起来的水沿，船贴边会被托回来
export const lift=(o,h)=>{const e=Math.min(1.12,Math.abs(o)/h);return .34*e*e+1.05*ss(.70,1.08,e)};
// 局部坐标架：p 中心，f 前，l 左，u 上（带转弯倾斜）
export function frame(d,F){const x=lp(PX,d),y=lp(PY,d),z=lp(PZ,d),yw=lp(YW,d),s=lp(SL,d),b=lp(BK,d),q=Math.hypot(1,s),cx=Math.cos(yw),sx=Math.sin(yw),cb=Math.cos(b),sb=Math.sin(b);let ov=Math.max(0,d-L);if(d<0)ov=d;
 F.f.set(sx/q,-s/q,cx/q);const ux=sx*s/q,uy=1/q,uz=cx*s/q;F.l.set(cx*cb-ux*sb,-uy*sb,-sx*cb-uz*sb);F.u.set(ux*cb+cx*sb,uy*cb,uz*cb-sx*sb);F.p.set(x+F.f.x*ov,y+F.f.y*ov,z+F.f.z*ov);F.yw=yw;F.s=s;F.k=lp(KP,d);return F}
export const mkF=()=>({p:new T.Vector3(),f:new T.Vector3(),l:new T.Vector3(),u:new T.Vector3()});
export function pos(d,o,out,F){frame(d,F);const h=lift(o,hw(d));return out.copy(F.p).addScaledVector(F.l,o).addScaledVector(F.u,h)}
/* 加速包 [比例, 横向] 和礁石 [比例, 横向, 大小] */
export const PACK=[[.075,0],[.105,3],[.135,-3],[.20,0],[.30,-3.2],[.335,2.8],[.385,0],[.415,2.6],[.47,-3],[.505,3],[.555,-2.4],[.60,0],[.70,3.2],[.735,-2.8],[.775,2.6],[.81,0],[.87,-3],[.915,2.6],[.955,0]].map(([u,o],i)=>({d:u*L,o,i,t:0}));
export const ROCK=[[.155,2.6,1.1],[.285,1.8,1.2],[.355,-2.8,1.15],[.455,2.4,1.1],[.53,-.4,1.3],[.68,-2.2,1.2],[.755,1.2,1.25],[.855,1.6,1.1],[.89,-1.8,1.2]].map(([u,o,r])=>({d:u*L,o,r}));
/* 水道旁的浮岛：避开主航道，也避开岛上的山 */
export const ISLES=(()=>{const r=rng(23),o=[],F=mkF();for(const[u,s,k]of[[.13,1,6],[.225,-1,8.5],[.29,1,5.5],[.375,-1,7.5],[.44,1,6],[.515,-1,9],[.575,1,5.5],[.66,-1,7],[.725,-1,9],[.80,-1,6.5],[.865,1,6],[.925,-1,8]]){frame(u*L,F);const q=HW+5.5+k,x=F.p.x+Math.cos(F.yw)*q*s,z=F.p.z-Math.sin(F.yw)*q*s,y=F.p.y-1.5+(r()-.5)*7;let hi=0;for(let a=0;a<8;a++)hi=Math.max(hi,hAt(Math.max(-206,Math.min(206,x+Math.cos(a*.785)*k)),Math.max(-206,Math.min(206,z+Math.sin(a*.785)*k))));if(y-k*1.7<hi+3)continue;const tr=[];for(let i=0;i<k*1.1;i++){const a=r()*6.283,e=Math.sqrt(r())*k*.66;tr.push([x+Math.cos(a)*e,y-.05,z+Math.sin(a)*e,.55+r()*.5])}o.push({d:u*L,x,y,z,r:k,sd:r()*50,tr})}return o})();
/* 生成动画：g 是水流到哪一米，每个部件在水流到自己的 d 时开始长出来。和 sky.js 顶点着色器里的 gw() 是同一套公式 */
export const FULL=L+270,back=e=>1+2.70158*(e-1)**3+1.70158*(e-1)**2;
export const pop=(g,d,span)=>Math.max(0,Math.min(1,(g-d)/span));
