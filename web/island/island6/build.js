// 建筑拼装器：把盒子、圆柱、坡屋顶拼成一整块网格，附带颜色和材质编号
import*as T from'../three.module.min.js?v=r170';
import{rng}from'./world.js?v=fa7d689bd3';
export const K={plain:0,roof:1,stone:2,plaster:3,wood:4,cloth:5,glow:6};
export const P={ivory:'#f3ead6',plaster:'#f7efdd',stone:'#cfc6b4',dark:'#a99f90',wood:'#7a5236',woodD:'#573a28',tile:'#dd7146',tile2:'#cf5f3c',tile3:'#e58a55',red:'#c8313a',redD:'#a3242f',gold:'#e9b84a',glass:'#3f6383',teal:'#4c9c94',cream:'#fff6e2',iron:'#4b5058'};
const X=new T.Matrix4(),Q=new T.Quaternion(),E=new T.Euler(),V=new T.Vector3(),C=new T.Color(),NM=new T.Matrix3();
export class B{
 constructor(){this.p=[];this.n=[];this.c=[];this.u=[];this.k=[];this.m=new T.Matrix4();this.st=[];this.y0=0}
 at(x,y,z,ry=0,s=1){this.st.push([this.m.clone(),this.y0]);this.m.multiply(X.compose(V.set(x,y,z),Q.setFromEuler(E.set(0,ry,0)),new T.Vector3(s,s,s)));return this}
 end(){[this.m,this.y0]=this.st.pop();return this}
 geo(g,x,y,z,col,k=0,rx=0,ry=0,rz=0,flat=false){if(g.index)g=g.toNonIndexed();if(flat)g.computeVertexNormals();
  const mt=this.m.clone().multiply(X.compose(V.set(x,y,z),Q.setFromEuler(E.set(rx,ry,rz)),new T.Vector3(1,1,1)));NM.getNormalMatrix(mt);C.set(col);
  const a=g.attributes.position,b=g.attributes.normal,v=new T.Vector3(),n=new T.Vector3();
  for(let i=0;i<a.count;i++){v.fromBufferAttribute(a,i);n.fromBufferAttribute(b,i);const ax=Math.abs(n.x),ay=Math.abs(n.y),az=Math.abs(n.z);let u,w;
   if(g.round){u=Math.atan2(v.x,v.z)*g.round;w=v.y}else if(ay>=ax&&ay>=az){u=v.z;w=v.x}else if(ax>az){u=v.z;w=v.y}else{u=v.x;w=v.y}
   if(k===K.roof&&!g.round&&ay<.9&&ay>.1){u=ax>az?v.z:v.x;w=v.y*1.3}
   v.applyMatrix4(mt);n.applyMatrix3(NM).normalize();this.p.push(v.x,v.y,v.z);this.n.push(n.x,n.y,n.z);this.c.push(C.r,C.g,C.b);this.u.push(u,w);this.k.push(k)}return this}
 box(x,y,z,w,h,d,col,k=0,ry=0,rx=0,rz=0){return this.geo(new T.BoxGeometry(w,h,d),x,y+h/2,z,col,k,rx,ry,rz)}
 cyl(x,y,z,r0,r1,h,col,k=0,seg=18,open=false){const g=new T.CylinderGeometry(r1,r0,h,seg,1,open);g.round=0;const f=g.toNonIndexed();f.round=Math.max(r0,r1);return this.geo(f,x,y+h/2,z,col,k)}
 pyr(x,y,z,w,h,d,col,k=K.roof){const g=new T.ConeGeometry(Math.SQRT1_2,1,4,1);g.rotateY(Math.PI/4);g.scale(w,h,d);return this.geo(g,x,y+h/2,z,col,k,0,0,0,true)}
 ball(x,y,z,r,col,k=0,sy=1,half=false){const g=new T.SphereGeometry(r,20,12,0,6.2832,0,half?Math.PI/2:Math.PI);g.scale(1,sy,1);return this.geo(g,x,y,z,col,k)}
 tri(w,h,d,x,y,z,col,k){const s=new T.BufferGeometry(),a=w/2,b=d/2;s.setAttribute('position',new T.Float32BufferAttribute([-a,0,b,a,0,b,0,h,b,a,0,-b,-a,0,-b,0,h,-b],3));s.computeVertexNormals();return this.geo(s,x,y,z,col,k)}
 gable(x,y,z,w,h,d,o,col,wall=P.plaster,wk=K.plaster){const a=Math.atan2(h,w/2),L=(w/2+o)/Math.cos(a),t=.28;this.tri(w,h,d,x,y,z,wall,wk);
  for(const s of[-1,1]){const cx=s*(w/2+o)/2,cy=h-Math.abs(cx)*Math.tan(a)+t*.55;this.geo(new T.BoxGeometry(L,t,d+o*2),x+cx,y+cy,z,col,K.roof,0,0,-s*a);
   for(const e of[-1,1])this.geo(new T.BoxGeometry(L,.34,.2),x+cx,y+cy-.12,z+e*(d/2+o),P.woodD,K.wood,0,0,-s*a)}
  return this.box(x,y+h+t*.5,z,.42,.3,d+o*2+.1,'#b9573a',K.plain)}
 win(x,y,z,ry=0,w=.9,h=1.2,sh=P.teal){this.at(x,y,z,ry);this.box(0,0,0,w+.3,h+.3,.16,P.woodD,K.wood).box(0,.15,.05,w,h,.16,P.glass).box(0,.15+h/2-.04,.1,w,.08,.16,P.cream).box(0,.15,.1,.08,h,.16,P.cream).box(0,-.12,.1,w+.5,.14,.36,P.stone,K.stone);
  if(sh)for(const s of[-1,1])this.box(s*(w/2+.38),.1,.06,.42,h+.1,.12,sh,K.wood);return this.end()}
 merlon(r,y,n,col,x=0,z=0){for(let i=0;i<n;i++){const a=i/n*6.2832;this.box(x+Math.sin(a)*r,y,z+Math.cos(a)*r,r*2.9/n,.9,.5,col,K.stone,a)}return this}
 tower(x,y,z,r,h,rh,col=P.ivory,roof=P.red,slits=true){this.cyl(x,y-6,z,r*1.12,r*1.04,6.8,P.stone,K.stone).cyl(x,y,z,r*1.03,r*.94,h,col,K.stone).cyl(x,y+h-.9,z,r*.95,r*1.24,.9,P.stone,K.stone).cyl(x,y+h,z,r*1.24,r*1.24,1.1,col,K.stone);
  if(rh){this.cyl(x,y+h+1.1,z,r*1.42,r*.7,rh*.42,roof,K.roof,20,true).cyl(x,y+h+1.1+rh*.42,z,r*.7,.06,rh*.58,roof,K.roof,20,true).cyl(x,y+h+rh+.9,z,.09,.05,1.6,P.gold).ball(x,y+h+rh+1.3,z,.24,P.gold)}else this.merlon(r*1.12,y+h+1.1,10,col,x,z);
  if(slits)for(const a of[.2,1.9,-1.4])for(let q=h*.3;q<h-1.5;q+=3.4)this.box(x+Math.sin(a)*r*.96,y+q,z+Math.cos(a)*r*.96,.34,1.3,.3,P.glass,0,a);return this}
 mesh(){const g=new T.BufferGeometry(),f=(n,a,s)=>g.setAttribute(n,new T.Float32BufferAttribute(a,s));f('position',this.p,3);f('normal',this.n,3);f('col',this.c,3);f('uv',this.u,2);f('kind',this.k,1);g.computeBoundingSphere();return g}
}
export function house(b,R){const w=4.2+R()*1.8,d=5+R()*3,f=R()<.45?1:2,h=f*2.7+.3,roof=[P.tile,P.tile2,P.tile3,P.tile][R()*4|0],wall=[P.plaster,P.cream,'#f3e2c4',P.ivory][R()*4|0],sh=[P.teal,'#8a5a3a','#5b7f9c',P.teal][R()*4|0];
 b.box(0,-5,0,w+.4,5.9,d+.4,P.stone,K.stone).box(0,.8,0,w,h,d,wall,K.plaster);if(f>1){b.box(0,3.5,0,w+.5,.3,d+.5,P.wood,K.wood).box(0,3.7,0,w+.34,h-2.9,d+.34,wall,K.plaster)}
 for(const s of[-1,1])for(const e of[-1,1])b.box(s*(w/2+.04),.8,e*(d/2+.04),.3,h,.3,P.wood,K.wood);
 b.gable(0,h+.8,0,w+.3,w*.62,d+.3,.65,roof,wall);
 b.box(-w*.1,.8,d/2+.05,1.1,2,.2,P.woodD,K.wood).box(-w*.1,2.8,d/2+.4,1.7,.16,1,roof,K.roof,0,.35);b.win(w*.27,1.3,d/2+.06,0,.8,1,sh);
 if(f>1)for(const x of[-w*.25,w*.25])b.win(x,4.3,d/2+.2,0,.8,1.1,sh);b.win(0,h+1.3,d/2+.18,0,.7,.9,null);b.win(0,h+1.3,-d/2-.18,3.1416,.7,.9,null);for(let y=0;y<f;y++)for(const x of[-w*.25,w*.25])b.win(x,1.4+y*2.9,-d/2-(y?.2:.06),3.1416,.8,1.1,sh);b.box(0,f>1?6.2:2.9,-d/2-.12,w+.2,.2,.14,P.wood,K.wood);
 for(let y=0;y<f;y++)for(const z of[-d*.24,d*.24])for(const s of[-1,1])b.win(s*(w/2+(y?.2:.06)),1.4+y*2.9,z,s*1.5708,.8,1.1,sh);
 b.box(-w*.1,-.2,d/2+.6,1.7,.55,1,P.stone,K.stone).box(-w*.1,-.2,d/2+1.1,2.1,.3,.8,P.stone,K.stone);
 for(const[fx,fy]of f>1?[[w*.27,1.02],[-w*.25,4.02],[w*.25,4.02]]:[[w*.27,1.02]]){const fz=d/2+(fy>2?.42:.3);b.box(fx,fy,fz,1.15,.26,.34,P.wood,K.wood);for(let i=0;i<5;i++)b.ball(fx-.44+i*.22,fy+.34,fz+(i%2)*.06,.15,['#e8637a','#f3c14b','#fff0e0','#6da544'][(i+(R()*4|0))%4])}
 if(R()<.5)b.cyl(-w*.42,.2,d/2+.7,.36,.34,.95,P.wood,K.wood,10).cyl(-w*.42,.62,d/2+.7,.4,.4,.12,P.iron,0,10);if(R()<.45)for(let i=0;i<4;i++)b.box(w/2+.45,.3+(i>>1)*.36,-d*.3+(i%2)*.5,.5,.32,.46,P.wood,K.wood);
 const cx=w*.24,cz=(R()-.5)*d*.6;b.cyl(cx-.2,h+2.2+w*.62,cz,.16,.13,.5,P.tile2,0,8).cyl(cx+.22,h+2.2+w*.62,cz,.16,.13,.42,P.tile2,0,8);b.box(cx,h+1,cz,.9,w*.62+.9,.9,P.stone,K.stone).box(cx,h+1.9+w*.62,cz,1.15,.3,1.15,P.dark,K.stone);
 if(R()<.4){b.at(-w*.27,h+1.1,0,-1.5708);b.box(0,0,.3,1.7,1.5,1.6,wall,K.plaster).gable(0,1.5,.3,1.8,.9,1.6,.25,roof,wall).win(0,.25,1.12,0,.7,.8,null);b.end()}}
export function castle(b){
 const n=8,r=13.4,pt=i=>{const a=(i+.5)/n*6.2832;return[Math.sin(a)*r,Math.cos(a)*r]};
 for(let i=0;i<n;i++){const[a,c]=pt(i-1),[d,e]=pt(i),L=Math.hypot(d-a,e-c),ry=Math.atan2(-(e-c),d-a),mx=(a+d)/2,mz=(c+e)/2;b.at(mx,0,mz,ry);b.box(0,-9,0,L,15,1.5,P.ivory,K.stone).box(0,5.9,0,L,.5,2,P.stone,K.stone);for(let q=-L/2+.8;q<L/2;q+=1.55)b.box(q,6.4,.7,.85,1,.45,P.ivory,K.stone);b.end();b.tower(d,-3,e,1.9,i===7||i===0?13.5:11,i%2?5.4:6.4)}
 // 正门
 b.at(0,0,r*.93);b.box(0,-8,.4,7,17,4,P.ivory,K.stone).box(0,9,.4,7.6,.6,4.6,P.stone,K.stone);for(let q=-3.2;q<=3.3;q+=1.6)b.box(q,9.6,2.4,.9,1,.5,P.ivory,K.stone);
 b.box(0,0,2.35,3,3.6,.3,P.woodD,K.wood);b.geo(new T.CylinderGeometry(1.5,1.5,.3,20,1,false,0,Math.PI),0,3.6,2.35,P.woodD,K.wood,Math.PI/2,Math.PI/2,0);b.end();
 // 主楼
 b.box(0,-2,-2,11,15,8.4,P.plaster,K.stone).box(0,12.6,-2,11.8,.6,9.2,P.stone,K.stone).gable(0,13.2,-2,11.2,6.2,8.6,.6,P.red,P.plaster,K.stone);
 for(const x of[-3.7,0,3.7])for(const y of[5.8,9.4])b.win(x,y,2.3,0,1.1,2,null);b.at(0,0,0);for(const x of[-5.7,5.7])b.box(x,-2,2,1.2,12,1.2,P.stone,K.stone);b.end();
 b.box(-6.6,-2,-4.5,5,20,6,P.ivory,K.stone).box(-6.6,18,-4.5,5.6,.6,6.6,P.stone,K.stone).pyr(-6.6,18.6,-4.5,6.4,7.5,7.4,P.redD);for(const y of[9,13.4])b.win(-6.6,y,-1.4,0,1,1.8,null);
 b.tower(5.4,0,-6,2.7,25,10).tower(-2.2,0,-7.6,3.1,33,12.5).tower(7.4,0,1.2,1.7,16,6.6).tower(-6.8,0,2.2,1.6,13.5,6);
 return b}
export function person(b,x,z,ry,c,R,y=0){b.at(x,y,z,ry,.95+R()*.15);b.cyl(0,0,0,.3,.26,.6,'#4b3a30',0,7).cyl(0,.5,0,.42,.2,1,c,0,8).ball(0,1.72,0,.24,'#efc7a2').ball(0,1.8,-.03,.27,['#4a3022','#2d2622','#a8703a'][R()*3|0],0,.85,true);if(R()<.4)b.cyl(0,1.86,0,.5,.12,.22,'#e6c88a',0,10);return b.end()}
export function hull(L,w,h){const g=new T.BoxGeometry(w,h,L,2,3,14),p=g.attributes.position;for(let i=0;i<p.count;i++){const z=p.getZ(i)/(L/2),y=p.getY(i)/h+.5,t=1-Math.pow(Math.abs(z),z>0?2.2:4)*(z>0?1:.45);p.setX(i,p.getX(i)*t*(.45+.55*Math.sqrt(y)));p.setY(i,p.getY(i)+Math.pow(Math.abs(z),2.4)*h*(z>0?.65:.42)*y);if(z>.9)p.setZ(i,p.getZ(i)+y*h*.4)}g.computeVertexNormals();return g}
export function ship(b,sails=P.cream,mark=P.red){b.geo(hull(13,4.2,2.8),0,.7,0,'#8a5c3b',K.wood,0,0,0,true).geo(hull(13.2,4.4,.35),0,1.7,0,P.gold,0,0,0,0,true).box(0,1.7,-4.9,3.2,1.9,3,'#7a4d31',K.wood).box(0,3.6,-4.9,3.6,.25,3.4,P.wood,K.wood);
 for(const[z,h,w]of[[2.6,11,6],[-1.8,13.5,7.4]]){b.cyl(0,1.5,z,.2,.12,h,P.woodD,K.wood,8);for(const[y,s,hh]of[[h*.24,1,h*.4],[h*.68,.74,h*.27]]){const g=new T.PlaneGeometry(w*s,hh,8,6),p=g.attributes.position;for(let i=0;i<p.count;i++){const u=p.getX(i)/(w*s)*2,v=p.getY(i)/hh*2;p.setZ(i,(1-u*u*.7)*(1-v*v)*1.3);p.setX(i,p.getX(i)*(1-.1*v))}g.computeVertexNormals();b.geo(g,0,1.5+y+hh/2,z+.15,sails,K.cloth);b.box(0,1.5+y+hh,z,w*s+.5,.16,.16,P.woodD,K.wood);if(s===1)for(const e of[-1,1]){const q=g.clone(),p=q.attributes.position;for(let i=0;i<p.count;i++)p.setXYZ(i,p.getX(i)*.13+e*w*.24,p.getY(i),p.getZ(i)*.9+.12);b.geo(q,0,1.5+y+hh/2,z+.2,mark,K.cloth)}}}
 b.cyl(0,14.6,-1.8,.10,.06,2.7,P.woodD,K.wood,8).ball(0,17.4,-1.8,.15,P.gold);b.geo(new T.CylinderGeometry(.08,.14,5,6),0,3.6,8,P.woodD,K.wood,1.15);return b}

// 石桥：桥面、栏墙、拱洞是一整块连续曲面，两头压进路面里
export const DECKS=[];
export function bridge(b,p0,p1,{w=4,rise=2,arches=1,pier=.8,lamps=0}={}){
 const L=Math.hypot(p1[0]-p0[0],p1[1]-p0[1]),ry=Math.atan2(p1[0]-p0[0],p1[1]-p0[1]),Y=t=>p0[2]+(p1[2]-p0[2])*t+Math.sin(Math.PI*Math.min(1,Math.max(0,t)))**1.35*rise+.12;
 DECKS.push({p0,p1,w,L,Y});const E=1.6,pr=[[-E,-9]];const span=(L-pier*(arches+1))/arches;
 for(let i=0;i<arches;i++){const s=pier+i*(span+pier);pr.push([s,-9]);for(let k=0;k<=16;k++){const u=k/16,top=Y((s+span*u)/L)-.75,sp=Math.min(-.2+Math.min(p0[2],p1[2])*.35,top-2.2);pr.push([s+span*u,sp+(top-sp)*Math.sqrt(Math.max(0,1-(u*2-1)**2))])}pr.push([s+span,-9])}pr.push([L+E,-9]);
 // 补密桥面取样
 const q=[];for(let i=1;i<pr.length;i++){const[a,ya]=pr[i-1],[c,yc]=pr[i],n=Math.max(1,Math.ceil((c-a)/.8));for(let k=0;k<n;k++)q.push([a+(c-a)*k/n,ya+(yc-ya)*k/n])}q.push(pr.at(-1));
 const F=(pts,col,k=K.stone)=>{const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(pts,3));g.computeVertexNormals();b.geo(g,0,0,0,col,k)},quad=(o,A,B1,C1,D)=>o.push(...A,...B1,...C1,...A,...C1,...D);
 const out=[],inn=[],top=[],deck=[],und=[],h=w/2,i0=h-.42,cap=[];
 for(let i=1;i<q.length;i++){const[a,ua]=q[i-1],[c,uc]=q[i],ya=Y(a/L),yc=Y(c/L);
  quad(deck,[-i0,ya,a],[-i0,yc,c],[i0,yc,c],[i0,ya,a]);quad(und,[-h,ua,a],[h,ua,a],[h,uc,c],[-h,uc,c]);
  for(const s of[-1,1]){const O=(A,B1,C1,D,o)=>s>0?quad(o,A,B1,C1,D):quad(o,D,C1,B1,A);O([s*h,ua,a],[s*h,uc,c],[s*h,yc+.95,c],[s*h,ya+.95,a],out);O([s*i0,ya+.95,a],[s*i0,yc+.95,c],[s*i0,yc,c],[s*i0,ya,a],inn);
   const j=s*(h+.1),k=s*(i0-.08);O([j,ya+.95,a],[j,yc+.95,c],[j,yc+1.17,c],[j,ya+1.17,a],cap);O([j,ya+1.17,a],[j,yc+1.17,c],[k,yc+1.17,c],[k,ya+1.17,a],cap);O([k,ya+1.17,a],[k,yc+1.17,c],[k,yc+.95,c],[k,ya+.95,a],cap)}}
 b.at(p0[0],0,p0[1],ry);F(out,P.ivory);F(inn,P.ivory);F(und,P.stone);F(cap,P.stone);F(deck,'#d9c09a');
 // 桥墩分水尖、桥头柱、灯
 for(let i=1;i<arches;i++){const z=pier/2+i*(span+pier);for(const s of[-1,1])b.cyl(s*h,-9,z,pier*.95,pier*.8,Y(z/L)+7.2,P.stone,K.stone,10).cyl(s*h,Y(z/L)-1.8,z,pier*.8,.1,.8,P.dark,K.stone,10)}
 for(const e of[-.6,L+.6])for(const s of[-1,1])b.box(s*(h-.2),-2,e,.95,Y(e/L)+3.7,.95,P.ivory,K.stone).box(s*(h-.2),Y(e/L)+1.7,e,1.2,.22,1.2,P.stone,K.stone).pyr(s*(h-.2),Y(e/L)+1.92,e,.95,.6,.95,P.stone,K.stone);
 for(let i=1;i<=lamps;i++){const z=L*i/(lamps+1);for(const s of[-1,1])lamp(b,s*(h-.2),Y(z/L)+1.1,z,2)}
 b.end()}
export function lamp(b,x,y,z,h=3.4){b.cyl(x,y-.3,z,.13,.08,h+.3,P.iron,0,7).cyl(x,y-.1,z,.24,.15,.5,P.iron,0,8).box(x,y+h,z,.4,.52,.4,'#ffe2a0',K.glow).pyr(x,y+h+.52,z,.66,.36,.66,P.iron,0).box(x,y+h-.08,z,.5,.08,.5,P.iron);return b}
export function palm(b,x,y,z,s,R){b.at(x,y,z,R()*6.28,s);const ln=.9+R()*1.1;let px=0,py=-.4;for(let i=0;i<7;i++){const t=(i+1)/7,nx=ln*t*t,ny=t*6.4-.4,a=Math.atan2(nx-px,ny-py);b.geo(new T.CylinderGeometry(.2-.012*i,.25-.012*i,Math.hypot(nx-px,ny-py)+.12,8),(px+nx)/2,(py+ny)/2,0,i%2?'#9a7350':'#8a6544',K.wood,0,0,-a);px=nx;py=ny}
 for(let i=0;i<14;i++){const a=i/14*6.283+R()*.3,len=2.9+R()*.9,up=.5+R()*.7,p=[],n=6,at=(t,e)=>{const r=len*t,wd=Math.sin(Math.min(1,t*1.12+.06)*3.0)*.40,yy=up*Math.sin(t*2.2)-t*t*2.1-Math.abs(e)*.26;return[Math.cos(a)*r-Math.sin(a)*e*wd,yy,Math.sin(a)*r+Math.cos(a)*e*wd]};for(let k=0;k<n;k++)for(const e of[-1,1]){const A=at(k/n,0),B1=at((k+1)/n,0),C1=at((k+1)/n,e),D=at(k/n,e);p.push(...(e>0?[...A,...D,...C1,...A,...C1,...B1]:[...A,...C1,...D,...A,...B1,...C1]))}const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(p,3));g.computeVertexNormals();b.geo(g,px,py,0,['#5fa53c','#72b544','#4c9440'][i%3],K.cloth)}
 for(let i=0;i<3;i++)b.ball(px+Math.cos(i*2.1)*.28,py-.25,Math.sin(i*2.1)*.28,.2,'#6b4a2e');return b.end()}
