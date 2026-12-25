// 地形、道路、遮罩：全部在这里算好，着色器和摆件共用
import*as T from'../three.module.min.js?v=r170';
// 岛面积 ×1.5：平面整体放大 √1.5，建筑尺寸不变，所以是真的多出地方
export const G=Math.sqrt(1.5),W=416,N=640;
const hsh=(x,y)=>{let h=Math.imul(x,374761393)+Math.imul(y,668265263)|0;h=Math.imul(h^h>>>13,1274126177);return((h^h>>>16)>>>0)/4294967296};
export const vn=(x,y)=>{const i=Math.floor(x),j=Math.floor(y);let u=x-i,v=y-j;u=u*u*(3-2*u);v=v*v*(3-2*v);return(hsh(i,j)*(1-u)+hsh(i+1,j)*u)*(1-v)+(hsh(i,j+1)*(1-u)+hsh(i+1,j+1)*u)*v};
export const fbm=(x,y,o=4)=>{let a=.5,s=0,t=0;for(let k=0;k<o;k++){s+=a*vn(x,y);t+=a;a*=.5;x=x*2.03+17.1;y=y*2.03+9.2}return s/t*2-1};
export const rng=s=>()=>{s|=0;s=s+0x6D2B79F5|0;let t=Math.imul(s^s>>>15,1|s);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296};
export const ss=(a,b,x)=>{x=Math.min(1,Math.max(0,(x-a)/(b-a)));return x*x*(3-2*x)};
export const SITES=[
 {id:'me',n:'我的',sub:'主堡 · 账目与名牌',x:-8,z:-46,y:60,r:20,top:27,lx:22},
 {id:'mass',n:'MASS营地',sub:'今晚 22:00 · 53/100',x:-46,z:46,y:8,r:17,top:20,hot:1},
 {id:'battles',n:'战报',sub:'昨晚 击杀 128 · 死亡 41',x:62,z:-14,y:22,r:15,top:13},
 {id:'regear',n:'补装',sub:'2 件待审核',x:-58,z:-6,y:20,r:10,top:19},
 {id:'review',n:'复盘大厅',sub:'新视频 3 · 点评 5',x:18,z:12.5,y:7,r:11,top:15},
 {id:'cards',n:'战卡',sub:'抽卡券 3',x:33,z:84,y:3.4,r:10,top:17},
 {id:'auction',n:'拍卖',sub:'竞拍中 4 件',x:-6,z:36,y:2.6,r:9,top:11},
 {id:'focus',n:'捐精',sub:'本周 12.4 万专注',x:-94,z:14,y:20,r:9,top:21},
 {id:'reward',n:'风球',sub:'风球奖励',x:98,z:22,y:22,r:9,top:27}];
export const S=Object.fromEntries(SITES.map(s=>[s.id,s]));
for(const s of SITES){s.x*=G;s.z*=G}
const SQ=[-4,10,12.5];
export const PLAZA=[SQ[0]*G,SQ[1]*G,11];
// 道路骨架（原始坐标，生成时放大）。同名端点必须完全一致，路才接得上；BR 标出由桥跨过去的两头
const RW=[
 [[-6,36,2.6],[-5.6,29,3.4],[-5,20,7.6],SQ],
 [SQ,[5,1,15],[14,-6,17]],
 [[14,-6,17],[24,-17,23],[20,-22,26.5],[8,-23,30],[-16,-21,37],[-35,-27,44],[-41,-40,50],[-35,-45.5,53.5],[-29,-38,57],[-19,-32,59.6],[-6.5,-31.5,60]],
 [SQ,[-22,18,11],[-34,32,9],[-46,46,8]],
 [SQ,[-26,2,16],[-44,-2,19],[-58,-6,20],[-74,2,18],[-86,10,19],[-94,14,20]],
 [SQ,[5,13,10.2],[11.5,14.5,7.6],[18,14.5,7]],
 [[14,-6,17],[22,-6,18.2],[29.5,-6.6,18.9],[43.6,-8.2,19.4],[52,-11,21],[62,-14,22],[78,0,20],[90,14,21],[98,22,22]],
 [[-46,46,8],[-24,42,4],[-6,36,2.6]],
 [[-6,36,2.6],[-1.5,39,2.6]],
 [[-6,36,2.6],[-9.5,41.5,2],[-10,45,1.35]],
 [[26,74.8,3.2],[33,84,3.4]]];
export const BR={river:[[29.5,-6.6,18.9],[43.6,-8.2,19.4]],bay:[[-1.5,39,2.6],[26,74.8,3.2]],pier:[-10*G,45*G]};
for(const k of['river','bay'])BR[k]=BR[k].map(p=>[p[0]*G,p[1]*G,p[2]]);
// 圆滑插值：平面走曲线，高度逐段线性
const curve=(w,stp)=>{const c=new T.CatmullRomCurve3(w.map(p=>new T.Vector3(p[0]*G,0,p[1]*G)),false,'centripetal'),o=[],n=w.length-1;for(let i=0;i<n;i++){const L=Math.hypot(w[i+1][0]-w[i][0],w[i+1][1]-w[i][1])*G,m=Math.max(1,Math.ceil(L/stp));for(let k=0;k<m+(i===n-1);k++){const p=c.getPoint((i+k/m)/n);o.push([p.x,p.z,w[i][2]+(w[i+1][2]-w[i][2])*k/m])}}return o};
export const ROADS=RW.map(r=>curve(r,1.2));
export const RIVER=curve([[31,-44.5,24],[31.2,-36,23.8],[33,-30,23.4],[33.9,-28,20],[36,-21,19.4],[36.8,-17,19],[37,-15.2,14.6],[36.4,-7,14.2],[38,0,13.8],[38.8,2,10.4],[40,8,10],[39.3,12,9.7],[38.7,13.8,6],[36.6,21,5.6],[35.4,25,5.3],[34.9,26.8,1.5],[34.4,29.5,.6],[33.8,32.5,-.06],[33,40,-.3]],.8);
// 把“离路多远、路面多高”印到网格上，查询很快
const stamp=(lines,R)=>{const D=new Float32Array(N*N).fill(99),Y=new Float32Array(N*N),e=W/(N-1);for(const r of lines)for(let i=1;i<r.length;i++){const a=r[i-1],b=r[i],dx=b[0]-a[0],dz=b[1]-a[1],q=dx*dx+dz*dz||1,f=v=>(v/W+.5)*(N-1);for(let j=Math.max(0,Math.floor(f(Math.min(a[1],b[1])-R)));j<=Math.min(N-1,f(Math.max(a[1],b[1])+R));j++)for(let k=Math.max(0,Math.floor(f(Math.min(a[0],b[0])-R)));k<=Math.min(N-1,f(Math.max(a[0],b[0])+R));k++){const x=k*e-W/2,z=j*e-W/2,t=Math.min(1,Math.max(0,((x-a[0])*dx+(z-a[1])*dz)/q)),d=Math.hypot(x-a[0]-dx*t,z-a[1]-dz*t),g=j*N+k;if(d<D[g]){D[g]=d;Y[g]=a[2]+(b[2]-a[2])*t}}}return(x,z)=>{const u=Math.min(N-1.001,Math.max(0,(x/W+.5)*(N-1))),v=Math.min(N-1.001,Math.max(0,(z/W+.5)*(N-1))),i=Math.floor(u),j=Math.floor(v),a=u-i,b=v-j,g=j*N+i,m=(A)=>(A[g]*(1-a)+A[g+1]*a)*(1-b)+(A[g+N]*(1-a)+A[g+N+1]*a)*b,n=Math.round(v)*N+Math.round(u);return[m(D),Y[n]]}};
export const road=stamp(ROADS,19),river=stamp([RIVER],14);
const cliff=(x,z,cx,cz,r,h,w,k)=>h*ss(r+w*.5,r-w*.5,Math.hypot(x-cx,z-cz)+k);
const peak=(x,z,cx,cz,r,h,k)=>{const dx=x-cx,dz=z-cz,d=Math.hypot(dx,dz)/r;if(d>1.3)return 0;const a=Math.atan2(dz,dx),rid=.86+.14*Math.abs(Math.sin(a*2.5+d*3))+k*.035;return h*Math.pow(Math.max(0,1-d*rid),1.25)};
const coast=(x,z)=>{const a=Math.atan2(z+4,x);return 112+9*Math.sin(2*a+.9)+8*Math.sin(3*a+.4)+fbm(x*.022,z*.022,5)*16-Math.hypot(x*.88,z+4)};
const TIPS=(()=>{const o=[];for(const sd of[-1,1]){let b=[0,0],m=1e9;for(let a=0;a<1.57;a+=.01){const x=24+sd*Math.sin(a)*43,z=80+Math.cos(a)*52,s=Math.abs(coast(x,z));if(z>60&&s<m){m=s;b=[x,z]}}o.push(b)}return o})();
function raw(x,z){
 const a=Math.atan2(z+4,x),d=Math.hypot(x*.88,z+4),n1=fbm(x*.022,z*.022,5),n2=fbm(x*.07+40,z*.07,4);
 const s=112+9*Math.sin(2*a+.9)+8*Math.sin(3*a+.4)+n1*16-d;
 let h=s>0?Math.min(s*.11,1.7)+4.6*ss(13,32,s):Math.max(s*.12-10*ss(-26,-58,s),-15);
 const e=Math.hypot((x-24)/43,(z-80)/52)+n1*.06,inl=ss(1.04,1.75,e)*ss(6,42,s);
 h+=inl*(9*ss(46,-24,z)+n1*4+2*n2);
 h+=ss(1.05,1.4,e)*(cliff(x,z,-10,-50,52,14,16,n1*13+n2*6)+cliff(x,z,-9,-48,35,16,7,n1*8+n2*6)+cliff(x,z,-8,-47,22.5,14,5,n1*4+n2*5));
 h+=peak(x,z,31,-67,30,66,n2*2+n1)+peak(x,z,-52,-66,29,46,n2*2)+peak(x,z,55,-52,24,30,n2*2);
 h+=cliff(x,z,-94,12,21,13,6,n1*8+n2*6)+cliff(x,z,98,20,21,15,6,n1*8+n2*6)+cliff(x,z,62,-14,25,8,8,n1*8+n2*5);
 {const g=Math.max((e-1)*46*.13+.2,-8)+90*ss(1.10,1.60,e),k=4*ss(.98,1.12,e)+.01,q=Math.max(0,1-Math.abs(h-g)/k);h=Math.min(h,g)-q*q*k*.25}
 // 海湾两个角磨圆，不留尖刺
 for(const t of TIPS){const q=Math.hypot(x-t[0],z-t[1]);if(q<26)h-=7*ss(24,4,q)*ss(3.5,-.5,h-1.2)}
 const pd=Math.hypot(x-31,(z+34)*.9);if(pd<20&&z<-24)h=Math.min(h,23+Math.max(0,pd+n2*1.5-7.5)*(6+2*n1));
 // 瀑布口的石槽
 {const w=Math.abs(x-31-(z+46)*.12);if(z<-44&&z>-62&&w<5)h=Math.min(h,46.2+Math.max(0,-47-z)*.25+Math.max(0,w-1.7+n2*.8)*6)}
 h=h<0?Math.max(-15,h-15*ss(134,164,Math.hypot(x,z))):h;
 const di=Math.hypot(x-33,z-85);h=Math.max(h,Math.min(3.4,(15-di+n2*2.4)*.62));
 return h}
function height(x,z){
 let h=raw(x/G,z/G);const[rd,ry]=road(x,z);
 for(const s of SITES){const d=Math.hypot(x-s.x,z-s.z);if(d<s.r*1.5)h+=(s.y-h)*ss(s.r*1.42,s.r*.92,d)}
 {const d=Math.hypot(x-PLAZA[0],z-PLAZA[1]);if(d<20)h+=(12.5-h)*ss(18,11.5,d)}
 if(rd<9)h+=(ry-h)*ss(7.6,3.1,rd);
 const[vd,vy]=river(x,z);if(vd<12){const w=fbm(x*.16+3,z*.16,3)*1.1;if(vy>1)h=Math.max(h,h+(vy+.9-h)*ss(11,6.2,vd));h=Math.min(h,h+(vy-1.4-h)*ss(6.3+w,2.4+w*.6,vd))}
 return h}
export const H=new Float32Array(N*N),NX=new Float32Array(N*N*3),M=new Uint8Array(N*N*4);
const c=i=>(i/(N-1)-.5)*W;
for(let j=0;j<N;j++)for(let i=0;i<N;i++)H[j*N+i]=height(c(i),c(j));
// 轻轻抹一遍，崖边不出锯齿
for(const o of[1,N]){const s=H.slice();for(let k=N;k<N*N-N;k++)H[k]=s[k]*.5+(s[k-o]+s[k+o])*.25}
const st=W/(N-1),at=(i,j)=>H[Math.min(N-1,Math.max(0,j))*N+Math.min(N-1,Math.max(0,i))];
for(let j=0;j<N;j++)for(let i=0;i<N;i++){const k=j*N+i,gx=(at(i+1,j)-at(i-1,j))/(2*st),gz=(at(i,j+1)-at(i,j-1))/(2*st),l=1/Math.hypot(gx,1,gz);NX.set([-gx*l,l,-gz*l],k*3);
 const x=c(i),z=c(j),rd=road(x,z)[0],wob=fbm(x*.25,z*.25,3)*.7;let p=ss(3.0,2.0,rd+wob*.45);
 for(const s of SITES)if(s.id!=='focus'&&s.id!=='cards')p=Math.max(p,ss(s.r*.8,s.r*.62,Math.hypot(x-s.x,z-s.z)+wob*2.4));
 p=Math.max(p,ss(12,10.4,Math.hypot(x-PLAZA[0],z-PLAZA[1])+wob));
 M[k*4]=p*255;M[k*4+1]=0;M[k*4+2]=0;M[k*4+3]=255}
export function hAt(x,z){const u=(x/W+.5)*(N-1),v=(z/W+.5)*(N-1),i=Math.floor(u),j=Math.floor(v),a=u-i,b=v-j;return(at(i,j)*(1-a)+at(i+1,j)*a)*(1-b)+(at(i,j+1)*(1-a)+at(i+1,j+1)*a)*b}
export function nyAt(x,z){const i=Math.min(N-1,Math.max(0,Math.round((x/W+.5)*(N-1)))),j=Math.min(N-1,Math.max(0,Math.round((z/W+.5)*(N-1))));return NX[(j*N+i)*3+1]}
// 在遮罩上点一团（树冠投在地上的柔和暗部、田地等）
export function dab(x,z,r,ch,v){const u=(x/W+.5)*(N-1),w=(z/W+.5)*(N-1),R=r/st;for(let j=Math.floor(w-R);j<=w+R;j++)for(let i=Math.floor(u-R);i<=u+R;i++){if(i<0||j<0||i>=N||j>=N)continue;const d=Math.hypot(i-u,j-w)/R;if(d<1){const k=(j*N+i)*4+ch;M[k]=Math.max(M[k],v*255*(1-d*d))}}}

export const mAt=(x,z,ch)=>M[(Math.min(N-1,Math.max(0,Math.round((z/W+.5)*(N-1))))*N+Math.min(N-1,Math.max(0,Math.round((x/W+.5)*(N-1)))))*4+ch];

/* ---------- 近海：礁石、沙洲、石拱门的位置，赛道，水深图（海面着色、船的碰撞、小地图共用） ---------- */
// t：stack 海蚀柱 / leg 拱门脚 / islet 沙洲 / wreck 沉船；r 是水线处半径
export const ARCH=[150,-140,-.757,-.652,14.5];           // 中心、行进方向、脚到中心的距离
export const SEA=[{t:'stack',x:226,z:18,r:6,h:19},{t:'stack',x:184.5,z:-21,r:4,h:10},{t:'stack',x:233,z:-54,r:8,h:27},{t:'stack',x:238,z:-34,r:4,h:12},{t:'stack',x:212,z:-104,r:5,h:15},
 {t:'stack',x:120,z:-210,r:8,h:24},{t:'stack',x:134,z:-214,r:4.5,h:12},{t:'stack',x:-112,z:-196,r:6,h:18},{t:'stack',x:-206,z:-112,r:7,h:22},{t:'stack',x:-192,z:-122,r:3.6,h:9},{t:'stack',x:262,z:60,r:7,h:17},
 {t:'islet',x:-228,z:-10,r:11},{t:'islet',x:-216,z:70,r:8},{t:'islet',x:-142,z:164,r:9},{t:'islet',x:128,z:176,r:10},{t:'wreck',x:-34,z:-224,r:8},
 ...[-1,1].map(s=>({t:'leg',x:ARCH[0]-ARCH[3]*ARCH[4]*s,z:ARCH[1]+ARCH[2]*ARCH[4]*s,r:4.6,h:15}))];
export const ROUTE=(()=>{const c=new T.CatmullRomCurve3([[6,130],[46,144],[94,160],[142,144],[182,104],[205,52],[205,0],[210,-48],[190,-98],[150,-140],[104,-174],[52,-192],[0,-198],[-52,-192],[-104,-170],[-146,-138],[-178,-92],[-196,-40],[-200,14],[-189,64],[-162,108],[-118,142],[-72,163],[-30,152]].map(p=>new T.Vector3(p[0],0,p[1])),true,'centripetal');c.arcLengthDivisions=1200;const L=c.getLength(),n=Math.round(L/2),P=c.getSpacedPoints(n).slice(0,n).map(p=>[p.x,p.z]);
 // at(d)：沿赛道 d 米处的位置和朝向；near(x,z,d)：在 d 附近找最近点，返回 [里程, 横向偏移]
 const at=d=>{const u=((d/L%1)+1)%1*n,i=Math.floor(u)%n,f=u-Math.floor(u),a=P[i],b=P[(i+1)%n];return[a[0]+(b[0]-a[0])*f,a[1]+(b[1]-a[1])*f,Math.atan2(b[0]-a[0],b[1]-a[1])]};
 const near=(x,z,d,w=40)=>{let m=1e9,k=0;for(let q=-w;q<=w;q+=2){const p=at(d+q),e=(p[0]-x)**2+(p[1]-z)**2;if(e<m){m=e;k=d+q}}const p=at(k),fx=Math.sin(p[2]),fz=Math.cos(p[2]),dx=x-p[0],dz=z-p[1];return[k+dx*fx+dz*fz,dx*fz-dz*fx]};
 return{L,P,at,near}})();
export const SW=960,SN=320,SD=new Float32Array(SN*SN*4);
{const e=SW/(SN-1),X=i=>i*e-SW/2,D=new Float32Array(SN*SN).fill(1e4);
 for(let j=0;j<SN;j++)for(let i=0;i<SN;i++){const x=X(i),z=X(j);if(Math.abs(x)<W/2-1&&Math.abs(z)<W/2-1&&hAt(x,z)>-.05)D[j*SN+i]=0}
 const S2=Math.SQRT2;for(let j=1;j<SN-1;j++)for(let i=1;i<SN-1;i++){const k=j*SN+i;D[k]=Math.min(D[k],D[k-1]+1,D[k-SN]+1,D[k-SN-1]+S2,D[k-SN+1]+S2)}
 for(let j=SN-2;j>0;j--)for(let i=SN-2;i>0;i--){const k=j*SN+i;D[k]=Math.min(D[k],D[k+1]+1,D[k+SN]+1,D[k+SN+1]+S2,D[k+SN-1]+S2)}
 for(let j=0;j<SN;j++)for(let i=0;i<SN;i++){const k=j*SN+i,x=X(i),z=X(j),a=fbm(x*.011+7,z*.011,4),b=fbm(x*.035+3,z*.035+9,3);let t=Math.min(D[k]*e,600),q=1e4;for(const s of SEA)q=Math.min(q,Math.hypot(x-s.x,z-s.z)-s.r);
  // 浅海宽 55～110 米，边缘弯弯曲曲；里面有沙洲（更浅）和水道（略深）
  let d=2.5*(1-Math.exp(-t/17))+2.2*ss(-.05,.4,a)*ss(14,40,t)-1.3*ss(.12,.42,b)*ss(12,34,t)+13*ss(58+a*46,150+a*60,t);
  d=Math.min(d,Math.max(0,q)*.13+(q<34?.2:0)+Math.max(0,q-16)*.5);SD.set([Math.max(d,0),Math.min(t,Math.max(0,q)),ss(.16,.40,fbm(x*.06+31,z*.06,3))*ss(10,24,Math.min(t,q+8))*ss(9,4.5,d),Math.max(0,q)],k*4)}}
export function sdAt(x,z,c){const u=Math.min(SN-1.001,Math.max(0,(x/SW+.5)*(SN-1))),v=Math.min(SN-1.001,Math.max(0,(z/SW+.5)*(SN-1))),i=Math.floor(u),j=Math.floor(v),a=u-i,b=v-j,g=(j*SN+i)*4+c;return(SD[g]*(1-a)+SD[g+4]*a)*(1-b)+(SD[g+SN*4]*(1-a)+SD[g+SN*4+4]*a)*b}
// 浪：三组正弦，JS 和着色器用同一套参数，船才会跟着浪起伏
export const WV=[[.11,.05,.9,.20],[-.05,.13,1.15,.14],[.19,-.12,1.7,.07]];
export const seaY=(x,z,t)=>{const k=ss(2,46,sdAt(x,z,1));let y=0;for(const w of WV)y+=Math.sin(x*w[0]+z*w[1]+t*w[2])*w[3];return y*k*1.5};
