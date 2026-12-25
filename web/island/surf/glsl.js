// 着色器公共部分
/* 调色曲线和它的反函数：岛是直接画好的颜色，进冲浪的后期前先反算回去，出来还是原样 */
export const TONE=`
vec3 acT(vec3 x){const mat3 a=mat3(.59719,.076,.0284,.35458,.90834,.13383,.04823,.01566,.83777),m=mat3(1.60475,-.10208,-.00327,-.53108,1.10813,-.07276,-.07367,-.00605,1.07602);x=a*x;x=(x*(x+.0245786)-.000090537)/(x*(.983729*x+.4329510)+.238081);return clamp(m*x,0.,1.);}
vec3 wrm(float l){return mix(vec3(1.),vec3(1.03,1.,.955),smoothstep(.45,.95,l));}
vec3 tm(vec3 c){c=acT(max(c,0.)*vec3(1.36,1.30,1.27));c=pow(c,vec3(1./2.2));float l=dot(c,vec3(.3,.6,.1));c=clamp(mix(vec3(l),c,1.20),0.,1.);c=mix(c,c*c*(3.-2.*c),.34);return c*wrm(l);}
vec3 itm(vec3 c){vec3 y=clamp(c,0.,.985),x=y;float l=dot(y,vec3(.3,.6,.1));for(int k=0;k<2;k++){vec3 g=min(y/wrm(l),vec3(.985));x=g;for(int i=0;i<3;i++)x-=(.66*x+.34*x*x*(3.-2.*x)-g)/(.66+2.04*x*(1.-x));l=dot(x,vec3(.3,.6,.1));x=vec3(l)+(x-l)/1.2;}
 x=pow(clamp(x,0.,.985),vec3(2.2));const mat3 a=mat3(.59719,.076,.0284,.35458,.90834,.13383,.04823,.01566,.83777),m=mat3(1.60475,-.10208,-.00327,-.53108,1.10813,-.07276,-.07367,-.00605,1.07602);x=clamp(inverse(m)*x,0.,.97);
 vec3 A=1.-.983729*x,B=.0245786-.4329510*x,C=-(.000090537+.238081*x);x=(-B+sqrt(max(B*B-4.*A*C,0.)))/(2.*A);return max(inverse(a)*x,0.)/vec3(1.36,1.30,1.27);}
`;
export const COMMON=`precision highp float;precision highp int;precision highp sampler2D;
uniform float uT,uCx,uQ,uBz,uSw,uEm,uLd;uniform mat3 uF;uniform vec4 uPa;uniform vec3 uFg;uniform sampler2D uIs;uniform vec4 uW;uniform vec2 uE;uniform float uCap;uniform vec3 uSun;uniform sampler2D uA,uB,uPh,uNm,uFo,uSky;uniform vec4 uWind;
const float NU=208.,NP=121.,PM=6.,CW=9.,KS=1.75,LS=1.9;
vec4 tb(sampler2D s,float u,float p){vec2 q=vec2(clamp(u,0.,1.)*(NU-1.),clamp(p/PM,0.,1.)*(NP-1.));ivec2 i=ivec2(min(floor(q),vec2(NU-2.,NP-2.)));vec2 f=q-vec2(i);
 return mix(mix(texelFetch(s,i,0),texelFetch(s,i+ivec2(1,0),0),f.x),mix(texelFetch(s,i+ivec2(0,1),0),texelFetch(s,i+ivec2(1,1),0),f.x),f.y);}
float ph0(float s){float q=clamp((s+160.)/320.,0.,1.)*1023.;float f=min(floor(q),1022.);int i=int(f);return mix(texelFetch(uPh,ivec2(i,0),0).r,texelFetch(uPh,ivec2(i+1,0),0).r,q-f);}
vec3 fbmT(vec2 p,float l){return textureLod(uFo,p,l).rgb;}
// 破碎进度：从 uW.x 往两边同时破；和 wave.js 里的算法完全一致
float sOf(float x){float s=sqrt((x-uW.x)*(x-uW.x)+16.)-uW.y,k=smoothstep(-70.,-8.,s)*smoothstep(80.,20.,s);return s+(sin(x*.043+uT*.11)*3.4+sin(x*.117-uT*.17)*1.7+sin(x*.31+1.3)*.6)*k;}
float phase(float x){return min(uCap,ph0(sOf(x)/LS));}
// 远处的涌浪线和近处的小波
float sand(float x,float z){float q=textureLod(uFo,vec2(x*.004,.2),3.).b;return(z-uBz-q*14.)*.05;}
float shoreW(float x,float z){float zz=z-uBz,n=textureLod(uFo,vec2(x*.006,uT*.008),3.).b*7.,p=zz*.17-uT*1.05+n;float s=.5+.5*sin(p);return pow(s,5.)*smoothstep(-95.,-55.,zz)*smoothstep(8.,-14.,zz);}
uniform float uK;
float crH(float x){return 1.+sin(x*.034+uK*1.7)*.19+sin(x*.079+uK*3.1+1.)*.135+sin(x*.173+uK*5.3)*.075+sin(x*.41+uK*2.3)*.034;}
float crZ(float x){return sin(x*.023+uK*2.9)*4.4+sin(x*.061+uK*4.7)*2.3+sin(x*.149+uK*1.3)*.85;}
float crW(float u){return smoothstep(0.,.24,u)*smoothstep(1.,.82,u);}
float swell(float x,float z){float b=smoothstep(-140.,-430.,z-uSw);return(sin(z*.043+x*.004+uT*.12)*1.3+sin(z*.027-x*.007+1.7+uT*.09)*1.1)*b;}
float chop(float x,float z){float q=z-CW*uT;return sin(x*.21+q*.13+uT*.5)*.20+sin(x*-.13+q*.29+uT*.8)*.15+sin(x*.47-q*.21+uT*1.2)*.08+sin(x*.71+q*.66+uT*1.7)*.045;}
vec2 skyUV(vec3 d){return vec2(atan(d.x,-d.z)/6.28318+.5,pow(asin(clamp(d.y,.0004,1.))/1.5708,.5));}
vec3 skyL(vec3 d,float l){return textureLod(uSky,skyUV(d),l).rgb;}
// 嵌进公会岛时：这片海盖住岛自己海面的范围（岛的海面着色器里有同一个函数）
vec4 isd(vec2 p){vec2 u=(uF*vec3(p,1.)).xy/960.+.5;float o=smoothstep(.46,.498,max(abs(u.x-.5),abs(u.y-.5)));return mix(textureLod(uIs,clamp(u,.002,.998),0.),vec4(15.5,600.,0.,600.),o);}
// 岛上的光更清亮：水沫用冷白，免得看着像沙子
vec3 fw(vec3 c){return uEm>.5?c*vec3(.50,.62,.76):c;}
float cov(vec2 p){if(uEm<.5)return 1.;vec2 w=(uF*vec3(p,1.)).xy;return smoothstep(uPa.z,uPa.z*.66,length(w-uPa.xy))*smoothstep(75.,125.,isd(p).g);}
vec3 haze(vec3 c,vec3 w){vec3 d=w-cameraPosition;float l=length(d);if(uEm>.5)return mix(c,uFg,(1.-exp(-pow(l/1150.,1.7)))*.92);d/=l;float f=1.-exp(-pow(l/3600.,1.3));float s=max(dot(d,uSun),0.);vec3 h=skyL(normalize(vec3(d.x,.05,d.z)),5.);h=mix(h,vec3(1.25,1.08,.86),.55*pow(s,3.));f=max(f,(1.-exp(-l/700.))*.50*pow(s,6.));return mix(c,h,f);}
`;
export const SHADOW=`uniform sampler2D uSm;uniform mat4 uSmM;uniform float uSmOn;
float sunSh(vec3 w,float soft){vec4 q=uSmM*vec4(w,1.);vec2 e=abs(q.xy-.5);if(uSmOn<.5||max(e.x,e.y)>.49)return 1.;float s=0.,r=soft,j=fract(52.98*fract(dot(gl_FragCoord.xy,vec2(.0671,.00584))))*6.283;for(int i=0;i<9;i++){float a=float(i)*2.399+j,l=sqrt((float(i)+.5)/9.)*r;s+=step(min(q.z,.999),textureLod(uSm,q.xy+vec2(cos(a),sin(a))*l,0.).r);}return s/9.;}
`;
/* 浪面顶点：k=截面 u，e=两端向外延伸的米数 */
export const SURF=`
vec4 gA;float gPh,gW,gF;
vec3 P(float x,float u,float e){float p=phase(x);vec4 a=tb(uA,u,p);float z=a.x+(u<.5?e:0.-e)+crZ(x)*uW.w*crW(u)+uW.z;gA=a;gPh=p;float Y=a.y/KS;
 float m=mix(1.,.35,smoothstep(.6,2.5,Y));vec3 o=vec3(x,a.y*uW.w*crH(x),z);
 // 浪唇前缘撕裂成一缕缕
 float lip=exp(-pow((u-.655)/.05,2.))*smoothstep(1.1,2.1,p)*smoothstep(4.4,2.9,p);
 // 取模糊过的噪声：细节比网格还细会变成锯齿
 vec3 f1=textureLod(uFo,vec2(x*.085,uT*.05),5.).rgb,f2=textureLod(uFo,vec2(x*.21+.3,uT*.09),6.).rgb,f3=vec3(.5);o.y+=lip*((f1.b-.5)*1.9+(f2.b-.5)*1.5);o.z+=lip*((f1.b-.45)*3.0+(f2.b-.5)*2.);
 {float rg=exp(-pow((u-.72)/.085,2.))*smoothstep(.7,1.5,p)*smoothstep(4.6,3.,p);o.y+=rg*((f2.b-.48)*.75+(f1.b-.48)*.8+(f3.b-.5)*.28);}
 // 白水：翻滚的水沫体积；破过的海面鼓起一片片泡沫
 float w=smoothstep(2.75,3.5,p)*smoothstep(.60,.67,u)*smoothstep(.965,.80,u),fl=0.;gW=w;
 vec2 mq=vec2(x,-z);
 if(w>.001){float v=u*9.;vec2 q=vec2(x*.062,v*.55-uT*.30);float a1=textureLod(uFo,q,2.).b,a2=textureLod(uFo,q*2.7+vec2(uT*.11,-uT*.5),1.).b,a3=textureLod(uFo,q*6.3+vec2(-uT*.2,-uT*.9),0.).b;float k=(a1-.42)*2.3+(.55-abs(a2-.48)*2.6)*.75-.25+(a3-.45)*.28;float g=w*mix(1.75,.7,smoothstep(4.6,6.,p));o.y+=max(k,-.35)*g*.95*smoothstep(-.4,.7,Y+.2);o.z+=k*g*1.05*smoothstep(.86,.68,u);}
 fl=smoothstep(3.2,4.4,p)*(u<.5?smoothstep(min(uE.x,45.),8.,e):smoothstep(.72,.90,u)*smoothstep(min(uE.y,58.),12.,e));gF=fl;
 if(fl>.001){float b1=textureLod(uFo,mq*.021,2.).b,b2=textureLod(uFo,mq*.075+.3,1.).b;o.y+=fl*(smoothstep(.40,.72,b1)*.85+(b2-.45)*.75);}
 o.y+=chop(x,z)*m*smoothstep(-.6,.2,Y+.45)+swell(x,z);
 if(u<.5){float zz=z-uBz;if(zz>-110.)o.y=mix(o.y,o.y*.3+shoreW(x,z)*3.2+smoothstep(-25.,0.,zz)*(.25+.35*sin(uT*.55+x*.02)),smoothstep(-105.,-60.,zz));}
 return o;}
`;
export const WATER_VS=COMMON+SURF+`
in float k,ex,gx;out vec3 vW,vN,vF;out vec4 vA;out vec4 vD;out float vU;out float vFl;
float el(float t){float L=t<0.?uE.x:uE.y;t=abs(t);return t*30.+max(L-30.,0.)*pow(t,L>600.?5.:2.2);}
void main(){float e=el(ex),x=uCx+gx,h=1./NU*1.5,hx=max(.18,abs(gx)*.012);vec3 p=P(x,k,e);vA=gA;float ph=gPh,wt=gW;vFl=gF;
 vec3 du;float q=max(1.,e*.05),oe=step(.0001,e),sd=1.-2.*step(.5,k);float ka=mix(min(1.,k+h),k,oe),kb=mix(max(0.,k-h),k,oe),ea=mix(step(1.,k+h),e-q*sd,oe),eb=mix(step(k,h),e+q*sd,oe);vec3 p1=P(x,ka,ea),p0=P(x,kb,eb);du=p1-p0;
 p.y*=cov(p.xz);vec3 dx=P(x+hx,k,e)-P(x-hx,k,e);vec3 n=cross(dx,du);vN=normalize(n);vF=normalize(du);vW=p;vD=vec4(ph,wt,e,0.);vU=k;gl_Position=projectionMatrix*viewMatrix*vec4(p,1.);}`;
export const WATER_FS=COMMON+TONE+SHADOW+`
in vec3 vW,vN,vF;in vec4 vA,vD;in float vU,vFl;out vec4 o;uniform vec4 uBoard;uniform vec3 uSunC,uB0,uB1,uBf;
vec3 foamN(vec2 q,float l){float e=.004;float a=textureLod(uFo,q,l).g,b=textureLod(uFo,q+vec2(e,0.),l).g,c=textureLod(uFo,q+vec2(0.,e),l).g;return vec3((a-b),(a-c),0.)/e*.02;}
// 人和板挡住的阳光：像素朝太阳的射线到身体线段、板线段的距离
float segD(vec3 p,vec3 a,vec3 b){vec3 u=b-a,w=a-p;float A=dot(u,u),B=dot(u,uSun),D=dot(u,w),E=dot(uSun,w),k=max(A-B*B,1e-4);float s=clamp((B*E-D)/k,0.,1.),t=max(dot(a+u*s-p,uSun),0.);return length(a+u*s-p-uSun*t);}
void main(){float cv=cov(vW.xz);if(cv<.01)discard;float ph=vD.x,u=vU,Y=vA.y/KS,Z=(vW.z-uW.z)/KS;vec3 N=normalize(vN),T=normalize(vF-N*dot(vF,N)),X=normalize(cross(N,T))*-1.;vec3 V=cameraPosition-vW;float dist=length(V);V/=dist;
 vec4 B=tb(uB,u,ph);float ao=B.x,wet=B.y/KS,th=vA.w/KS;
 float arc=vA.z+vD.z*(u<.5?-1.:1.);arc+=u*(66.5-tb(uA,1.,ph).z);vec2 m=vec2(vW.x,arc-uW.z-28.);                          // 跟着水走的坐标：水从浪脚被吸上浪壁
 float face=smoothstep(.3,1.6,Y)*smoothstep(.70,.62,u);
 float far=1./(1.+dist*.012);float loc=clamp(arc-28.,-20.,45.);vec2 ms=vec2(m.x,m.y-.45*face*loc);vec3 n0=texture(uNm,ms/31.+vec2(uT*.006,0.)).xyz,n1=texture(uNm,ms/11.3+vec2(uT*.018,0.)).xyz,n2=texture(uNm,ms.yx/4.7-vec2(uT*.04,uT*.02)).xyz,n3=texture(uNm,ms/1.7+vec2(-uT*.07,uT*.05)).xyz;
 vec2 nn=(n0.xy-.5)*.55+(n1.xy-.5)*.60+((n2.xy-.5)*.46+(n3.xy-.5)*.34*far)*mix(1.,smoothstep(330.,50.,dist),uEm);float nr=exp(-dist*.055);vec2 n4=texture(uNm,ms/.62+vec2(uT*.10,-uT*.08)).xy-.5,n5=texture(uNm,ms.yx/.27+vec2(-uT*.13,uT*.17)).xy-.5;nn+=(n4*.42+n5*.26*nr)*nr;nn*=mix(.44,.62,face)*mix(.40,1.,sqrt(far));vec3 Nw=normalize(N+X*nn.x+T*nn.y);
 float nv=max(dot(Nw,V),0.),F=.02+.98*pow(1.-nv,5.);F=min(F,mix(.56,.44,smoothstep(30.,700.,dist)));
 float shw=1.-uBoard.w*.88*(1.-sunSh(vW,.004+.0016*distance(vW,uBoard.xyz)));
 /* 水体颜色 */
 float sv=exp(-wet*2.2)*shw,tr=exp(-wet*.55)*shw,thin=exp(-th*.5);
 float back=pow(max(dot(-V,uSun),0.),2.);
 vec3 deep=vec3(.003,.036,.105),mid=vec3(.003,.150,.225),glow=vec3(.05,.80,.80);
 float up=clamp(Y/4.,0.,1.),lump=dot(nn,vec2(.8,1.))*1.1;
 vec3 body=mix(deep,mid,clamp(.34+.40*up*ao+.25*thin+lump*.55,0.,1.3))*(.45+.75*ao);
 body+=uSunC*mid*(.17+.34*max(dot(Nw,uSun),0.))*sv;
 vec3 tc=pow(glow,vec3(1.+min(wet,5.)*.6));
 float g0=smoothstep(.9,3.4,Y);body+=uSunC*tc*tr*(.15+.62*back)*(.10+.90*g0)*(1.+lump*1.5);
 {float s1=texture(uFo,m*vec2(.17,.022)).b,s2=texture(uFo,m*vec2(.55,.07)+.3).b;float s3=texture(uFo,m*vec2(1.9,.26)+.6).r,s4=texture(uFo,m*vec2(4.6,.7)+vec2(0.,uT*.12)).b;body*=1.+((s1-.5)*.7+(s2-.5)*.45+((s3-.35)*.50+(s4-.5)*.45)*nr)*face;}
 float dep=99.;if(u<.5&&vW.z>uBz-150.){float sy=sand(vW.x,vW.z);dep=max(vW.y-sy,0.);vec2 cq=vW.xz*.07;float ca=pow(texture(uFo,cq+uT*.012).r*texture(uFo,cq*1.31-uT*.010+.3).r,1.1)*1.6;
  vec3 sc=vec3(.70,.57,.40)*(.6+.7*ca*exp(-dep*.3))*mix(.62,1.,smoothstep(.0,.7,dep));vec3 ab=exp(-vec3(.80,.13,.10)*dep);vec3 sw=sc*ab*1.25+vec3(.01,.42,.52)*(1.-ab.r)*.78;body=mix(body,sw,smoothstep(-150.,-70.,vW.z-uBz)*.95);}
 if(uEm>.5){float d4=isd(vW.xz).r;body=mix(body,vec3(.004,.23,.33)*(.75+.35*ao)*(1.+lump*.5),smoothstep(15.,7.,d4)*.8);}
 /* 反射 */
 vec3 R=reflect(-V,Nw);R.y=abs(R.y)*.98+.012;float ln=4.3+1.5*smoothstep(10.,300.,dist);vec3 sky=skyL(normalize(R),ln),wall=mid*.9+uSunC*vec3(.01,.16,.18)*.35;vec3 rf=mix(wall,sky,smoothstep(.05,.75,ao));
 vec3 c=mix(body,rf,F);
 vec3 H=normalize(uSun+V);float ro=mix(.075,.24,smoothstep(6.,500.,dist)),a2=ro*ro,nh=max(dot(Nw,H),0.),dd=nh*nh*(a2*a2-1.)+1.;float sp=a2*a2/(3.1416*dd*dd)*.25*(.02+.98*pow(1.-max(dot(H,V),0.),5.));c+=uSunC*min(sp,14.)*sv*1.25;{vec2 gq=m*1.9+nn*1.6;float gk=texture(uFo,gq*.21+uT*.013).g*texture(uFo,gq*.57-uT*.021).g;c+=uSunC*sv*smoothstep(.30,.52,gk)*pow(nh,26.)*2.6*exp(-dist*.012);}
 /* 泡沫 */
 vec2 fq=vec2(m.x,m.y-.55*face*loc)*.72;float lo=texture(uFo,m*.019+.17).b,l2=texture(uFo,m*.0068+.4).b,l3=texture(uFo,m*.0029+.63).b;
 float tip=.655,amt=0.;
 amt+=smoothstep(.055,.0,abs(u-tip-.012))*smoothstep(.75,1.7,ph)*1.05;                                             // 浪唇边缘
 amt+=smoothstep(.62,.68,u)*smoothstep(.88,.70,u)*smoothstep(1.3,2.6,ph)*(.10+.62*smoothstep(.34,.66,texture(uFo,vec2(vW.x*.13,arc*.012-uT*.16)).b)+.75*smoothstep(.40,.62,texture(uFo,vec2(vW.x*.47,arc*.022-uT*.25)).b));   // 抛出去的水帘
 amt+=smoothstep(.10,.0,abs(u-.64))*smoothstep(.55,1.2,ph)*smoothstep(3.,1.6,ph)*(.25+.9*smoothstep(.40,.66,texture(uFo,vec2(vW.x*.09,arc*.05-uT*.12)).b));
 {float c1=texture(uFo,vec2(vW.x*.021+uK,uT*.013)).b,c2=texture(uFo,vec2(vW.x*.11+uK,arc*.05-uT*.10)).b;amt+=exp(-pow((u-.70)/mix(.035,.085,c2),2.))*smoothstep(.62,1.3,ph)*smoothstep(4.,2.6,ph)*smoothstep(.40,.60,c1)*(.25+1.5*smoothstep(.36,.62,c2));}   // 浪脊上一段一段被风吹碎的白沫
 amt+=vD.y*1.5;                                                                                                    // 白水
 float land=smoothstep(2.35,3.,ph)*step(u,.5);amt+=land*smoothstep(4.8,1.4,abs(Z-(5.8+smoothstep(3.,5.,ph)*3.6)))*1.35;            // 砸水处
 amt+=vFl*(.18+.95*smoothstep(.36,.66,texture(uFo,m*.021).b));                                                      // 破过之后一大片鼓鼓的沫
 float res=smoothstep(.50,.74,lo*.42+l2*.34+l3*.40);amt+=res*mix(.20,.40,face)*smoothstep(.62,.46,u)*smoothstep(40.,2.,Z);  // 残沫被吸上浪壁拉成丝
 amt+=smoothstep(.64,.84,l2*.5+l3*.55)*.34*smoothstep(12.,40.,abs(Z));
 amt+=step(u,.5)*step(uBz-120.,vW.z)*(smoothstep(.12,.6,shoreW(vW.x,vW.z))*1.3+smoothstep(-105.,-50.,vW.z-uBz)*(.35+1.1*smoothstep(.35,.62,lo*.6+l2*.4))+smoothstep(.7,.0,dep)*.9+.40*smoothstep(2.4,.4,dep)*lo);
 vec2 wq=fq+(texture(uFo,fq*.07).br-.5)*mix(1.8,.45,face);float w1=texture(uFo,wq*.16).r,w2=texture(uFo,wq*.43+.31).r,w3=texture(uFo,wq*1.17+.7).r,bb=texture(uFo,fq*.8).g;float web=w1*.46+w2*.34+w3*.26;
 float a=clamp(amt,0.,1.6);float mask=smoothstep(1.02-a*.92,1.24-a*.72,web+.10*bb);mask=max(mask,smoothstep(1.05,1.5,a));float thinF=smoothstep(.05,.5,a)*.18*bb*(.4+web);{float lc=texture(uFo,fq*2.9+(wq-fq)*.5+.13).r,lb=texture(uFo,fq*6.1+.4).g,k=smoothstep(.95,.40,a);float lace=smoothstep(.22,.62,lc*.62+lb*.30+w2*.28);mask=mix(mask,smoothstep(.94-a*.92,1.42-a*.60,web+.10*bb)*lace,k);thinF*=1.-.55*k;}mask*=mix(.86,1.,smoothstep(.4,.9,a));
 float fl=dist<50.?0.:2.;float ff=1./(1.+dist*.04);vec3 fb=foamN(fq*.10+.4,fl+1.)*1.7+foamN(fq*.34,fl)*.7*ff;vec3 Nf=normalize(N+(X*fb.x+T*fb.y)*.62);
 float ww=clamp(vD.y,0.,1.);float wb=0.;if(ww>.01){vec3 aN=abs(N)+.15;aN/=aN.x+aN.y+aN.z;vec3 q=vW*.34+vec3(0.,-uT*.5,-uT*1.2);vec2 qa=q.xz,qb=q.xy+.37,qc=q.zy+.71;
  #define T3(k,L) (textureLod(uFo,qa*k,L)*aN.y+textureLod(uFo,qb*k,L)*aN.z+textureLod(uFo,qc*k,L)*aN.x)
  float L0=clamp(log2(dist*.10),0.,4.);vec4 t1=T3(.45,L0),t2=T3(1.5,L0),t3=T3(4.3,L0+.5);wb=t1.b*.35+t2.g*.40+t3.g*.35;float e=.05;vec3 g3;for(int i=0;i<3;i++){vec3 d=vec3(i==0,i==1,i==2)*e;vec3 q2=q+d;g3[i]=(textureLod(uFo,q2.xz*1.5,L0+.5).g*aN.y+textureLod(uFo,(q2.xy+.37)*1.5,L0+.5).g*aN.z+textureLod(uFo,(q2.zy+.71)*1.5,L0+.5).g*aN.x-t2.g)/e;}Nf=normalize(mix(Nf,N-g3*.075,ww));bb=mix(bb,wb,ww);}
 float nl=dot(Nf,uSun),wr=max(0.,(nl+.35)/1.35);vec3 amb=mix(skyL(normalize(mix(N,vec3(0.,1.,0.),.6)+.001),6.),mix(vec3(.74,.78,.92),vec3(.84,.92,.97),clamp(vD.y,0.,1.)),.60);
 float cav=mix(.74,1.08,bb)*mix(1.,.80+.36*web,vFl*.85*(1.-ww))*mix(1.,.80+.42*wb,ww);
 vec3 fc=vec3(.99,.97,1.)*(amb*(.56+.44*ao)+uSunC*wr*mix(.30,1.,sv)*.44)*cav+uSunC*vec3(.22,.62,.62)*tr*.22*back*(1.-vD.y);
 if(uEm>.5)fc*=mix(vec3(.60,.74,.86),vec3(1.06),smoothstep(.25,.72,mix(web*.6+bb*.5,wb,ww)));
 c=mix(c,fw(fc),clamp(mask*.96+thinF,0.,1.));c*=mix(.62,1.,shw);
 if(dep<.012)discard;c=haze(c,vW);if(uLd>.5)c=tm(c);o=vec4(c,cv);}`;
export const SKY_FS=COMMON+`in vec2 v;out vec4 o;uniform vec3 uSunC;
float h3(vec3 p){p=fract(p*.1031);p+=dot(p,p.zyx+31.32);return fract((p.x+p.y)*p.z);}
float n3(vec3 p){vec3 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(mix(h3(i),h3(i+vec3(1,0,0)),f.x),mix(h3(i+vec3(0,1,0)),h3(i+vec3(1,1,0)),f.x),f.y),mix(mix(h3(i+vec3(0,0,1)),h3(i+vec3(1,0,1)),f.x),mix(h3(i+vec3(0,1,1)),h3(i+vec3(1,1,1)),f.x),f.y),f.z);}
float bl(vec3 p){float a=.5,s=0.;for(int i=0;i<4;i++){s+=a*(1.-abs(2.*n3(p)-1.));p=p*2.17+vec3(5.3,1.7,9.2);a*=.5;}return s;}
float fb(vec3 p){float a=.5,s=0.;for(int i=0;i<5;i++){s+=a*n3(p);p=p*2.03+7.1;a*=.5;}return s;}
const float C0=900.,C1=2050.;
float den(vec3 p,bool hi){float y=(p.y-C0)/(C1-C0);if(y<0.||y>1.)return 0.;vec2 q=p.xz*.00052+vec2(1.7,.6);float cv=n3(vec3(q*1.15+3.7,1.))*.74+n3(vec3(q*2.6+9.,4.))*.26;float top=smoothstep(.55,.98,cv);float sh=top*(1.-smoothstep(top*.72+.05,top*1.05+.16,y))*smoothstep(0.,.06,y);if(sh<.01)return 0.;
 float b=bl(p*.0032+vec3(0.,.2,0.));if(hi)b=b*.66+bl(p*.0125)*.34;return clamp((sh*1.25-(1.-b)*1.05)*5.,0.,1.);}
void main(){float az=(v.x-.5)*6.28318,el=v.y*v.y*1.5708;vec3 d=vec3(sin(az)*cos(el),sin(el),-cos(az)*cos(el));float y=max(d.y,0.),s=max(dot(d,uSun),0.);
 vec3 c=mix(vec3(.34,.68,.98),vec3(.016,.130,.50),pow(smoothstep(0.,.55,y),.55));c=mix(c,vec3(1.10,.98,.82),exp(-y*11.)*(.30+.60*pow(s,2.)));c+=vec3(1.,.86,.66)*(.34*pow(s,7.)+.80*pow(s,26.)+1.5*pow(s,180.));
 {vec2 q=d.xz/(y+.12);float ci=smoothstep(.50,.80,fb(vec3(q*vec2(.9,2.4)+4.,2.)))*smoothstep(.12,.40,y)*.34;c=mix(c,vec3(1.,.98,.97),ci);}
 // 积云
 if(d.y>.012){float t0=C0/d.y,t1=min(C1/d.y,24000.);if(t0<23000.){const int NS=60;float st=(t1-t0)/float(NS);st=min(st,260.);float t=t0+st*h3(vec3(v*3000.,1.)),T=1.;vec3 L=vec3(0.);float td=0.,tw=0.;float hg=.20+.75*pow(s,5.)+1.1*pow(s,40.);
  for(int i=0;i<NS*2;i++){if(t>t1||T<.02)break;vec3 p=d*t;float q=den(p,true);if(q>.002){float sd=0.,l=45.;vec3 r=p;for(int k=0;k<5;k++){r+=uSun*l;sd+=den(r,k<2)*l;l*=1.75;}float at=exp(-sd*.0095)*.80+exp(-sd*.0022)*.24,yy=(p.y-C0)/(C1-C0);vec3 am=mix(vec3(.50,.60,.82),vec3(.98,1.02,1.12),smoothstep(-.02,.55,yy))*mix(.72,1.12,smoothstep(.35,.85,bl(p*.0032)));vec3 li=am*.86+vec3(1.60,1.42,1.14)*at*(1.0+hg*.6);float dT=exp(-q*st*.012);L+=T*(1.-dT)*li;td+=t*T*(1.-dT);tw+=T*(1.-dT);T*=dT;}t+=st;}
  float fd=tw>0.?exp(-td/tw/15000.):1.;c=mix(c,L/max(1.-T,.001),(1.-T)*fd);}}
 o=vec4(c,1.);}`;
/* 可平铺的泡沫纹理：r 网状泡沫，g 细泡，b 柔和噪声 */
export const FOAM_FS=`precision highp float;in vec2 v;out vec4 o;
vec2 h2(vec2 p,float w){p=mod(p,w);vec3 a=fract(p.xyx*vec3(.1031,.1030,.0973));a+=dot(a,a.yzx+33.33);return fract((a.xx+a.yz)*a.zy);}
float vn(vec2 p,float w){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h2(i,w).x,h2(i+vec2(1,0),w).x,f.x),mix(h2(i+vec2(0,1),w).x,h2(i+1.,w).x,f.x),f.y);}
float fb(vec2 p,float w){float a=.5,s=0.;for(int i=0;i<6;i++){s+=a*vn(p,w);p=p*2.+7.;w*=2.;a*=.5;}return s;}
vec2 vo(vec2 p,float w){vec2 i=floor(p),f=fract(p);float a=9.,b=9.;for(int y=-1;y<=1;y++)for(int x=-1;x<=1;x++){vec2 g=vec2(x,y),r=g+h2(i+g,w)-f;float d=length(r);if(d<a){b=a;a=d;}else if(d<b)b=d;}return vec2(a,b-a);}
void main(){vec2 p=v;vec2 w=vec2(fb(p*6.,6.),fb(p*6.+3.,6.))-.5;vec2 a=vo((p+w*.075)*7.,7.),b=vo((p+w*.05)*17.,17.),c=vo((p+w*.02)*41.,41.),d=vo(p*83.,83.);
 float e=1.-smoothstep(.0,.30,a.y),f=1.-smoothstep(.0,.34,b.y),g=1.-smoothstep(0.,.42,c.y);float n=fb(p*5.+1.,5.),k=fb(p*13.+5.,13.);
 float web=max(e*.95,max(f*.74,g*.46))*(.55+.75*n)+.20*k;
 float bub=(1.-smoothstep(.0,.62,c.x))*.5+(1.-smoothstep(0.,.6,d.x))*.32+k*.35;
 o=vec4(clamp(web,0.,1.),clamp(bub,0.,1.),clamp(fb(p*4.+9.,4.)*1.15-.05,0.,1.),1.);}`;
/* 海面细波：一批整数频率的随机方向正弦叠加，天然可平铺 */
export const NORM_FS=`precision highp float;in vec2 v;out vec4 o;float h(float n){return fract(sin(n*91.17)*4373.13);}
void main(){vec2 g=vec2(0.);float H=0.;for(int i=0;i<72;i++){float f=float(i),a=(h(f)-.5)*2.5+1.57,k=mix(2.,46.,pow(h(f+40.),1.7));vec2 w=floor(vec2(cos(a),sin(a))*k+.5);float l=max(length(w),1.),am=1./pow(l,1.08);float q=6.28318*(dot(w,v)+h(f+80.));float s=sin(q),e=exp(s-1.);g+=am*w*cos(q)*e;H+=am*e;}
 o=vec4(clamp(g*.17+.5,0.,1.),clamp(H*.25,0.,1.),1.);}`;

export const SPRAY_VS=COMMON+SURF+`
in vec4 r;in float ty;out vec2 v;out vec4 q;out vec3 vW;uniform float uV,uIn;uniform vec3 uRt,uUp;
float hh(float n){return fract(sin(n)*43758.5453);}
void main(){float L=ty<.5?2.6:ty<1.5?2.0:ty<2.5?1.7:1.3,k=uT/L+r.x,ag=fract(k)*L,cy=floor(k);vec4 h=vec4(hh(cy*1.37+r.y*91.),hh(cy*2.11+r.z*57.),hh(cy*.73+r.w*131.),hh(cy*3.3+r.y*17.+r.z*7.));
 float a=ag/L,s0,u,sz,al,g=9.;vec3 ve;
 if(ty<.5){s0=mix(-14.,46.,h.x*h.x);u=.685+.02*h.y;ve=vec3((h.z-.5)*2.,1.6+3.4*h.w,-3.5-8.*h.y);g=1.5;sz=mix(.4,2.9,sqrt(a))*(.6+.8*h.z);al=.30*smoothstep(48.,10.,s0);}
 else if(ty<1.5){s0=mix(-24.,1.,h.x);u=.655;ve=vec3((h.z-.5)*5.,3.5+9.*h.w*h.w,.6+8.*h.y);sz=mix(.6,3.1,sqrt(a))*(.45+.8*h.z);al=.55;}
 else if(ty<2.5){s0=mix(-190.,-14.,pow(h.x,.55));u=mix(.66,.80,h.y);ve=vec3((h.z-.5)*3.,1.2+5.*h.w,-1.+5.*h.z);sz=mix(.8,3.0,sqrt(a))*(.6+.8*h.w);al=.52;}
 else{float b=step(.45,h.w);s0=b>.5?mix(-18.,2.,h.x):mix(-2.,26.,h.x);u=b>.5?.655:.665;ve=b>.5?vec3((h.z-.5)*8.,4.+11.*h.y*h.z,1.5+11.*h.y):vec3((h.z-.5)*3.,1.+4.*h.y,-5.+6.*h.z);sz=.016+.045*h.w*h.y*h.z;al=.9;}
 float sd=r.y<.5?-1.:1.,q0=s0+uW.y-uV*ag,xb=uW.x+sd*sqrt(max(q0*q0-16.,0.));al*=step(4.,q0);
 float pb=min(uCap,ph0((sOf(xb)+uV*ag)/LS));vec4 at=tb(uA,u,pb);vec3 p=vec3(xb,at.y*uW.w*crH(xb),at.x+crZ(xb)*uW.w*crW(u)+uW.z);
 if(ty>.5&&ty<1.5)al*=smoothstep(2.25,2.8,pb)*smoothstep(5.2,3.4,pb);if(ty<.5)al*=smoothstep(.7,1.5,pb);if(ty>2.5)al*=smoothstep(1.,1.9,pb);if(ty>1.5&&ty<2.5)al*=smoothstep(2.8,3.4,pb)*mix(1.,.35,smoothstep(4.7,5.8,pb));al*=smoothstep(.3,.8,uW.w);
 float dr=ty<2.5?1.1:.3;vec3 mv=ve*(1.-exp(-dr*ag))/dr;p+=mv;p.y-=.5*g*ag*ag*(ty<2.5?.42:1.);
 al*=smoothstep(0.,.10,a)*pow(1.-a,ty<2.5?1.1:.4)*smoothstep(-.9,-.1,p.y);
 float cd=length(p-cameraPosition);al*=smoothstep(1.,9.,cd-sz*.6);if(ty<2.5)al*=1.-uIn;if(ty>2.5)al*=smoothstep(3.,10.,cd)*(1.-uIn*.5);vec2 c=position.xy;float an=h.z*6.283+ag*(h.w-.5)*1.2;vec3 ex=uRt,ey=uUp;
 if(ty>2.5){vec3 vv=ve*exp(-dr*ag);vv.y-=g*ag;vec2 sv=vec2(dot(vv,uRt),dot(vv,uUp));float l=length(sv)+.001;sv/=l;ey=uRt*sv.x+uUp*sv.y;ex=uRt*sv.y-uUp*sv.x;c.y*=1.+min(l*.16,1.6);sz=max(sz,cd*.0009);}
 else c=mat2(cos(an),-sin(an),sin(an),cos(an))*c;
 v=position.xy;q=vec4(al,ty,h.x*7.+cy*.37,a);vW=p;p+=(ex*c.x+ey*c.y)*sz;gl_Position=al<.004?vec4(9.):projectionMatrix*viewMatrix*vec4(p,1.);}`;
export const SPRAY_FS=COMMON+TONE+`in vec2 v;in vec4 q;in vec3 vW;out vec4 o;uniform vec3 uSunC,uRt,uUp;
float dn(vec2 p){vec2 u=p*.17+vec2(q.z,q.z*1.7);float n=texture(uFo,u*vec2(1.7,.75)).b*.66+texture(uFo,u*vec2(5.2,1.9)).b*.30+texture(uFo,u*vec2(4.,2.),1.).g*.18;float r=dot(p,p);return smoothstep(.0,.55,n*1.95-.66-r*.86-q.w*.26);}
void main(){vec3 V=normalize(vW-cameraPosition);float b=pow(max(dot(V,uSun),0.),3.);
 if(q.y>2.5){float r=dot(v,v);float a=smoothstep(1.,.35,r)*q.x;if(a<.02)discard;vec3 c=vec3(.80,.90,.95)*.9+uSunC*(.25+1.0*b);c=haze(c,vW);if(uLd>.5)c=tm(c);o=vec4(c*a,a);return;}
 float d=dn(v);if(q.y>1.9&&q.y<2.1){float f=texture(uFo,v*vec2(.52,.17)+q.z*.7).r*.6+texture(uFo,v*vec2(1.3,.5)+q.z).r*.5;d*=smoothstep(.12+.30*q.w,.62+.25*q.w,f+.10);}if(d<.01)discard;vec2 l=normalize(vec2(dot(uSun,uRt),dot(uSun,uUp))+1e-4);float d2=dn(v+l*.34);float li=clamp(.55+(d-d2)*.95,.12,1.2);
 vec3 c=mix(vec3(.60,.74,.86),vec3(1.,.98,.95),li)*.80+uSunC*(li*.24+b*.42*(1.-d*.6));float a=d*q.x;c=haze(fw(c),vW);if(uLd>.5)c=tm(c);o=vec4(c*a,a);}`;
/* 岛的天空做成环境图，给水面反射用（真正看到的天空是岛自己画的） */
export const SKY_ISLE_FS=COMMON+TONE+`in vec2 v;out vec4 o;uniform vec3 uSunC;void main(){float az=(v.x-.5)*6.28318,el=v.y*v.y*1.5708;vec3 d=vec3(sin(az)*cos(el),sin(el),-cos(az)*cos(el));float y=max(d.y,0.),s=max(dot(d,uSun),0.);
 vec3 c=mix(vec3(.74,.89,.96),vec3(.40,.70,.93),smoothstep(0.,.20,y));c=mix(c,vec3(.17,.46,.82),smoothstep(.14,.62,y));float n=textureLod(uFo,vec2(v.x*2.,v.y*1.3),1.).b;c=mix(c,vec3(.95,.97,1.),smoothstep(.46,.66,n)*smoothstep(.85,.35,v.y)*smoothstep(.02,.2,v.y)*.8);
 c=itm(c);c+=vec3(1.,.86,.66)*(.25*pow(s,7.)+.7*pow(s,26.)+1.5*pow(s,180.));o=vec4(c,1.);}`;

/* 实体（冲浪手、椰树、石头）：太阳 + 天光 + 边缘透光 */
export const OBJ_VS=COMMON+`in vec3 color;in vec2 mt;out vec3 vP;
#ifdef SKIN
in vec3 jt,wt;uniform mat4 uBn[15];uniform vec3 uAir;
#endif
out vec3 vW,vN,vC;out vec2 vM,vU;
#ifdef INST
in vec4 ip;in vec2 iq;
#endif
void main(){vec3 p=position,n=normal;
#ifdef INST
 float c=cos(iq.x),s=sin(iq.x);p.xz=mat2(c,-s,s,c)*p.xz;n.xz=mat2(c,-s,s,c)*n.xz;p*=ip.w;float bend=max(0.,p.y)*.012;p.x+=sin(uT*1.1+ip.x)*bend*mt.y*3.;p.y+=sin(uT*2.3+ip.x+position.x*2.)*.05*mt.y;float L=900.;float bx=uCx+mod(ip.x-uCx+L*.5,L)-L*.5;p+=vec3(bx,ip.y,ip.z+uBz);p.y+=sand(bx,ip.z+uBz);
 vW=p;vN=n;
#else
#ifdef SKIN
 mat4 B=uBn[int(jt.x+.5)]*wt.x+uBn[int(jt.y+.5)]*wt.y+uBn[int(jt.z+.5)]*wt.z;B/=B[3][3];vW=(B*vec4(p,1.)).xyz;vN=normalize(mat3(B)*n);
 float fr=mt.y*mt.y;if(mt.x>7.5){float q=p.x*31.+p.z*17.;vW+=(uAir*.0045+vec3(sin(uT*17.+q),sin(uT*21.+q*1.7),cos(uT*19.+q))*.0055*min(length(uAir)*.09,1.4))*fr;}
 else if(mt.x>6.5){float q=p.y*26.-uT*24.+p.z*9.;vW+=vN*(sin(q)+.6*sin(q*1.9+p.x*20.))*.0060*mt.y*min(length(uAir)*.08,1.3)+uAir*.0011*fr;}
#else
 vec4 w=modelMatrix*vec4(p,1.);vW=w.xyz;vN=mat3(modelMatrix)*n;
#endif
#endif
 vP=position;vC=color;
#ifdef SKIN
 vC*=color;
#endif
vM=mt;vU=uv;gl_Position=projectionMatrix*viewMatrix*vec4(vW,1.);}`;
export const OBJ_FS=COMMON+SHADOW+`in vec3 vW,vN,vC,vP;in vec2 vM,vU;out vec4 o;uniform vec3 uSunC;uniform sampler2D uLg;uniform float uOc;
void main(){vec3 N=normalize(vN);if(!gl_FrontFacing)N=-N;vec3 V=normalize(cameraPosition-vW);vec3 a=vC;
#ifdef HERO
 N=normalize(N+V*max(0.,.10-dot(N,V)));
 if(vM.x>6.5&&vM.x<7.5){float an=abs(atan(vP.z,abs(vP.x)-.085)),e=.006,y=vP.y;float w=max(smoothstep(.983-e*.4,.983+e*.4,y),smoothstep(.27,.24,an)*step(.075,abs(vP.x))*step(y,.965));a=mix(vec3(.50,.012,.022),vec3(.80,.77,.70),w);a=mix(a,vec3(.03,.05,.12),smoothstep(.022,.018,abs(y-.615)));a*=.55+.45*smoothstep(.0,.012,abs(y-.962));}
#endif
 if(vM.x>2.5&&vM.x<3.5){vec4 t=texture(uLg,vU);
#ifdef HERO
 if(t.a<.5)discard;
#endif
 a=mix(a,t.rgb,t.a);}
 float vis=1.;if(vM.x>5.5){vis=vM.y;vec2 q=vec2(vW.x-uCx*.0,vW.y*.8+vW.z*.6);vec3 f1=texture(uFo,q*.011).rgb,f2=texture(uFo,q*.043+.3).rgb;float gr=smoothstep(.02,.14,a.g-a.r*.75);vec3 f3=texture(uFo,q*.13+.6).rgb;a*=mix(1.,(.30+1.15*smoothstep(.15,.65,f2.g))*(.40+.95*smoothstep(.12,.6,f3.g))*(.65+.8*f1.b),gr);N=normalize(N+vec3(f2.g-.45+(f3.g-.4)*.6,f1.b-.45,f2.b-.5)*1.25*gr);}
 float wetm=vM.x>.5&&vM.x<4.5?1.:0.;float nl=dot(N,uSun);vec3 sk=skyL(normalize(vec3(N.x,abs(N.y)*.5+.3,N.z)),6.);sk=mix(sk,vec3(dot(sk,vec3(.33)))*vec3(1.04,1.,.95),.62);vec3 am=mix(vec3(.20,.34,.34),sk*1.05+.16,smoothstep(-.8,.7,N.y));float oc=mix(1.,.42,uOc*wetm);
 vec3 c=a*(am*oc+uSunC*(vM.x>5.5?max(dot(N,uSun)*.62+.34,0.)*.72:max(dot(N,uSun),0.)*.62)*vis*mix(1.,.25,uOc*wetm));
 if(vM.y>.01)c+=a*uSunC*vec3(.9,1.,.35)*max(-nl,0.)*.40*step(vM.x,.5);
 float f=pow(1.-max(dot(N,V),0.),3.);vec3 R=reflect(-V,N);R.y=abs(R.y)+.01;c+=wetm*(mix(skyL(normalize(R),3.5),vec3(.6),.3)*(.035+.32*f)*oc);vec3 H=normalize(uSun+V);c+=uSunC*wetm*pow(max(dot(N,H),0.),90.)*.8*mix(1.,.2,uOc);
 c+=uSunC*f*.20*pow(max(dot(-V,uSun),0.),1.5)*mix(1.,.3,uOc*wetm);
#ifdef HERO
 {float sd=sunSh(vW+N*.012,.0035),n1=max(dot(N,uSun),0.),nh=max(dot(N,H),0.),nv=max(dot(N,V),0.);float occ=mix(1.,.45,uOc);vec3 S=uSunC*mix(1.,.35,uOc),am2=mix(vec3(.12,.30,.36),sk*1.08+.12,smoothstep(-.9,.6,N.y))*occ;
 if(vM.x>9.5){float hy=vP.y+.040,ax=abs(vP.x),px=fwidth(vP.x)+fwidth(vP.y)+fwidth(vP.z)+2e-4;   // 头盔：白壳、红黑拉花、镀膜镜片
  float yc=1.672+.10*clamp(vP.z+.09,0.,.2),hh=.040-.16*clamp(vP.z+.075,0.,.2),e=max(abs(hy-yc)-hh,vP.z+.012),vz=smoothstep(px,-px,e),rim=smoothstep(px,-px,e-.0055)*(1.-vz);
  float st=smoothstep(-px,px,.020-ax)*step(1.70,hy),s2=smoothstep(-px,px,.006-abs(ax-.029))*step(1.70,hy),lo=smoothstep(-px,px,1.632+.32*(vP.z+.02)-hy),l2=smoothstep(px,-px,abs(1.642+.32*(vP.z+.02)-hy)-.0035);
  vec3 k=vec3(.80,.79,.76);k=mix(k,vec3(.60,.014,.022),max(st,lo));k=mix(k,vec3(.02),max(s2,l2));k=mix(k,vec3(.012),rim);float ve=smoothstep(px,-px,max(max(abs(hy-1.590)-.006,abs(ax-.036)-.018),vP.z+.05));k=mix(k,vec3(.012),ve);
  k*=vC.r/.1;float fr=.045+.60*pow(1.-nv,5.);vec3 g=skyL(normalize(R),1.5);
  c=k*(am2+S*.62*n1*mix(.06,1.,sd))+g*fr*occ+S*sd*(pow(nh,420.)*3.+pow(nh,40.)*.05);
  vec3 lens=g*mix(vec3(.10,.44,.66),vec3(.92,.42,.30),smoothstep(-.25,.45,R.y+N.x*.35))*(.62+.5*pow(1.-nv,3.))*occ+S*sd*pow(nh,300.)*3.5;c=mix(c,lens,vz);}
 else if(vM.x>4.5&&vM.x<5.5){float ax=abs(vP.x),y=vP.y,px=fwidth(vP.x)+fwidth(vP.y)+2e-4,bk=step(0.,vP.z);   // 湿衣 + 背心，边线按绑定姿势的坐标画，贴图多近都不糊
  vec2 ar=vec2(ax-.178,y-1.35);float t=dot(ar,vec2(.70,-.714)),ot=length(ar-t*vec2(.70,-.714)),arm=smoothstep(.02,.05,t)*step(ot,.085)*step(.19,ax+t*.4);
  float v=smoothstep(1.003-px,1.003+px,y)*smoothstep(.090-px,.090+px,length(vec2(ax-.212,y-1.345)))*smoothstep(.093-px,.093+px,length(vec2(ax,y-1.5)))*step(ax,.198);
  float ed=v*(1.-smoothstep(.0,px*2.,min(min(y-1.013,length(vec2(ax-.212,y-1.345))-.100),length(vec2(ax,y-1.5))-.103)));
  vec3 red=vec3(.62,.016,.024),wh=vec3(.76,.75,.72),k=vec3(.026,.029,.036);
  #define BD(a,b,x) (smoothstep(a-px,a+px,x)*smoothstep(b+px,b-px,x))
  float sl=arm*BD(.130,.262,t);k=mix(k,red,sl);k=mix(k,wh,arm*(BD(.112,.122,t)+BD(.270,.280,t)));k=mix(k,red,arm*BD(.500,.512,t));
  float lg=step(y,.93)*(1.-arm)*step(ax,.25),of=ax-.088,sw=.034-.022*smoothstep(.85,.20,y);k=mix(k,red,lg*step(.175,y)*step(.012,of)*smoothstep(px,-px,abs(vP.z+.004)-sw));k=mix(k,wh,lg*step(.175,y)*step(.012,of)*smoothstep(px,-px,abs(abs(vP.z+.004)-sw-.007)-.0022));
  float kn=lg*step(vP.z,-.01)*smoothstep(1.+px*14.,1.-px*14.,length(vec2(of/.044,(y-.470)/.075)));vec2 hx=vec2(of,y)*95.;float dt=smoothstep(.30,.10,length(fract(hx+vec2(floor(hx.y)*.5,0.))-.5));k=mix(k,vec3(.055,.058,.066)+.05*dt,kn);
  k=mix(k,red,lg*BD(.160,.176,y));k=mix(k,vec3(.10),lg*smoothstep(.014+px,.014-px,y));
  vec3 vk=red;float sd2=smoothstep(.098-px,.098+px,ax);vk=mix(vk,vec3(.030,.033,.040),sd2);vk=mix(vk,wh,BD(.094,.0985,ax));vk=mix(vk,vec3(.02),(1.-bk)*BD(-.0035,.0035,vP.x));vk=mix(vk,vec3(.02),ed);
  {vec2 q=vec2(vP.x/.232+.5,(y-1.215)/.130+.5);vec2 q2=vec2(.5-(vP.x-.052)/.066,(y-1.290)/.033+.5);q=mix(q2,q,bk);vec4 lt=texture(uLg,clamp(q,0.,1.));float in1=step(abs(q.x-.5),.5)*step(abs(q.y-.5),.5);float w=smoothstep(.25,.8,lt.g)*lt.a*in1;vk=mix(vk,wh*1.05,w);}
  k=mix(k,vk,v);k*=vC.r/.026;
  float w1=texture(uFo,vec2(vP.x+vP.z,vP.y)*2.3).b,wr=texture(uFo,vec2(vP.x-vP.z,vP.y*1.6)*1.7+.2).g;k*=.88+.24*w1;float wt=.30+.9*smoothstep(.35,.7,w1);
  float wp=(dot(N,uSun)+.25)/1.25;c=k*(am2*1.05+S*.62*mix(max(wp,0.)*.25,n1,.8)*mix(.08,1.,sd));
  c+=S*sd*n1*(pow(nh,22.)*.075+pow(nh,150.)*.75*smoothstep(.42,.75,wr))*wt+skyL(normalize(R),4.5)*(.020+.13*pow(1.-nv,4.))*occ*wt;c+=S*vec3(1.,.93,.82)*pow(1.-nv,4.)*pow(max(dot(-V,uSun),0.),1.2)*.09;}
 else if(vM.x>6.5&&vM.x<7.5){float w=texture(uFo,vP.xy*vec2(9.,5.)).b;c=a*(.82+.3*w)*(am2+S*.60*n1*mix(.08,1.,sd))+S*sd*n1*pow(nh,14.)*.06+skyL(normalize(R),5.)*.05*pow(1.-nv,3.)*occ+a*S*.10*max(-dot(N,uSun),0.);}
 else if(vM.x>7.5){vec3 t3=normalize(cross(N,vec3(N.z,0.,-N.x)+1e-3));float th=dot(t3,H);c=a*(am2*1.1+S*.60*(n1*.7+.2)*mix(.2,1.,sd))+S*mix(.1,1.,sd)*(pow(max(1.-th*th,0.),40.)*.055+a*pow(max(1.-th*th,0.),10.)*.6)*step(0.,dot(N,uSun)+.3)+S*a*pow(max(dot(-V,uSun),0.),3.)*1.2;}
 else if(vM.x>8.5){vec3 g=skyL(normalize(R),2.);c=a*.4+g*mix(vec3(.10,.42,.62),vec3(.75,.40,.55),smoothstep(-.3,.5,R.y))*(.55+.5*pow(1.-nv,3.))*occ+S*sd*pow(nh,260.)*3.;}
 else{c=a*(am2+S*.62*n1*mix(.06,1.,sd))+skyL(normalize(R),3.)*(.04+.5*pow(1.-nv,5.))*occ+S*sd*n1*pow(nh,120.)*.7;}}
#endif
 float al=1.;
#ifdef HERO
 al=0.;
#endif
 o=vec4(haze(c,vW),al);}`;
export const SAND_FS=COMMON+`in vec3 vW;out vec4 o;uniform vec3 uSunC;
void main(){float h=sand(vW.x,vW.z);float g=texture(uFo,vW.xz*.31).g,b=texture(uFo,vW.xz*.021).b,r=texture(uFo,vec2(vW.x*.05,vW.z*.42)).b;float wl=.16+.20*sin(uT*.62+vW.x*.03);float wet=smoothstep(.62,.22,h+b*.25);
 vec3 a=mix(vec3(.80,.66,.45),vec3(.68,.53,.34),b);a*=.86+.20*g+.14*r;a=mix(a,a*vec3(.50,.47,.46),wet);float gr=smoothstep(52.,64.,vW.z-uBz+b*16.);a=mix(a,vec3(.18,.34,.07)*(.7+.8*g),gr);
 vec3 N=normalize(vec3((texture(uFo,vW.xz*.09+.01).b-b)*.10,1.,-.055+(r-.5)*.10));vec3 c=a*(vec3(.52,.62,.70)*.85+uSunC*max(dot(N,uSun),0.)*.62);vec3 V=normalize(cameraPosition-vW);vec3 R=reflect(-V,normalize(vec3(0.,1.,-.03)+vec3(g-.5,0.,b-.5)*.03));R.y=abs(R.y)+.01;c+=wet*skyL(normalize(R),2.5)*(.06+.75*pow(1.-max(V.y,0.),5.));o=vec4(haze(c,vW),1.);}`;
/* 板后的水痕（贴着浪面的带子）和甩出来的水花 */
export const TRAIL_VS=COMMON+`in vec4 d;out vec4 q;out vec3 vW;void main(){q=d;vW=position;gl_Position=projectionMatrix*viewMatrix*vec4(position,1.);gl_Position.z-=.0006*gl_Position.w;}`;
export const TRAIL_FS=COMMON+`in vec4 q;in vec3 vW;out vec4 o;uniform vec3 uSunC;
float f(vec2 p){return texture(uFo,p*.31).r*.44+texture(uFo,p*.83+.2).r*.34+texture(uFo,p*2.1+.6).r*.24;}
void main(){float ag=q.y,sx=q.x;vec2 p=vec2(q.z*.62,sx*(.45+ag*1.3));p+=(texture(uFo,p*.13+uT*.01).br-.5)*1.1;float w0=texture(uFo,vec2(q.z*.13,sx*.10)).b,x=abs(sx)+(w0-.5)*(.5+ag*.9);
 float w=f(p),b=texture(uFo,p*1.3).g,rim=exp(-pow((x-.62)/.17,2.))*smoothstep(.02,.16,ag),core=smoothstep(.85,.15,x)*pow(1.-ag,1.4);float den=max(core*1.05,rim*.80*(1.-ag))*smoothstep(1.,.80,x);
 float a=smoothstep(.98-den*.92,1.20-den*.62,w+.20*b)*smoothstep(1.,.75,ag)*q.w;float th=den*.30*(.35+b)*(1.-ag)*q.w;
 float e=.03;vec2 g=vec2(f(p+vec2(e,0.))-w,f(p+vec2(0.,e))-w)/e;float li=clamp(.62+dot(g,vec2(uSun.x,-uSun.z))*.16,.25,1.15);vec3 c=mix(vec3(.50,.66,.78),vec3(1.,.98,.95),li)*.78+uSunC*.20*li*(.6+.6*b);c=mix(vec3(.20,.62,.70),c,smoothstep(.0,.5,a));a=max(a*.94,th);if(a<.01)discard;o=vec4(haze(fw(c),vW),a);}`;
/* 板沿翻起来的那片水：一列一列抛出去，连成一张会破洞的水帘 */
export const SHEET_VS=COMMON+`in vec4 a,b;in vec3 c;in float h;out vec4 q;out vec3 vW;void main(){float ag=uT-a.w,k=ag/1.05,dr=.8,w=h*(.55+.45*h);vec3 p=a.xyz+(b.xyz+c*w)*(1.-exp(-dr*ag))/dr;p.y-=4.3*ag*ag;float n=textureLod(uFo,vec2(a.w*1.7,h*.35-ag*.3),1.).b-.5;p+=normalize(c+.001)*n*ag*2.4*h;q=vec4(a.w,h,k,b.w*step(0.,ag)*step(k,1.));vW=p;gl_Position=projectionMatrix*viewMatrix*vec4(p,1.);{vec4 z=projectionMatrix*viewMatrix*vec4(vW+normalize(cameraPosition-vW)*min(max(ag,0.)*3.,length(cameraPosition-vW)*.5),1.);gl_Position.z=z.z/z.w*gl_Position.w;}}`;
export const SHEET_FS=COMMON+`in vec4 q;in vec3 vW;out vec4 o;uniform vec3 uSunC;void main(){if(q.w<.01)discard;float h=q.y,k=q.z;vec2 p=vec2(q.x*2.6,h*.42-k*.30);p.x+=(texture(uFo,p*.6).b-.5)*.25;
 float f1=texture(uFo,p*vec2(1.,.8)).r,f2=texture(uFo,p*vec2(2.7,1.5)+.3).r,f3=texture(uFo,p*vec2(6.1,3.)+.7).r,fb=texture(uFo,p*vec2(4.,3.)).g,w=f1*.42+f2*.36+f3*.30;
 float tear=.10+.52*h+.46*k-.20*q.w;float a=smoothstep(tear,tear+.30,w+.10)*smoothstep(1.,.82,h+(f1-.4)*.3)*smoothstep(1.,.55,k)*smoothstep(.0,.10,h+k)*smoothstep(0.,.35,q.w);if(a<.01)discard;
 vec3 N=normalize(cross(dFdx(vW),dFdy(vW))),V=normalize(cameraPosition-vW);if(dot(N,V)<0.)N=-N;float nl=dot(N,uSun),bk=pow(max(dot(-V,uSun),0.),2.),wh=smoothstep(.30,.72,w*.8+fb*.35+h*.22+k*.25);
 vec3 gl=mix(vec3(.02,.30,.40),skyL(normalize(reflect(-V,N)*vec3(1.,sign(reflect(-V,N).y),1.)+vec3(0.,.02,0.)),3.),.22+.5*pow(1.-max(dot(N,V),0.),3.))+uSunC*vec3(.10,.55,.55)*(.12+.6*bk);
 vec3 fo=vec3(.66,.78,.88)*.72+uSunC*(max(nl,0.)*.34+max(-nl,0.)*.22+bk*.35)*(.75+.4*fb);vec3 c=mix(gl,fw(fo),wh);a*=mix(.62,.95,wh);o=vec4(haze(c,vW)*a,a);}`;
export const FAN_VS=COMMON+`in vec4 a,b;out vec2 v;out vec4 q;out vec3 vW;uniform vec3 uRt,uUp;void main(){float big=step(.5,b.w),r=fract(a.w*7.31+b.w*51.),ag=uT-a.w,L=big>.5?.9+r*.9:.5+r*.7,k=ag/L;v=position.xy;float dr=mix(.7,2.1,big);vec3 p=a.xyz+b.xyz*(1.-exp(-dr*ag))/dr;p.y-=mix(4.9,1.1,big)*ag*ag;float w=(b.w-.5)*2.;float sz=mix(.0032+.0075*r*r*r,(.10+sqrt(max(k,0.))*(.42+1.1*r))*(.35+1.0*w),big);vec3 vv=b.xyz*exp(-dr*ag);vv.y-=mix(9.8,2.2,big)*ag;vec2 s=vec2(dot(vv,uRt),dot(vv,uUp));float l=length(s)+.001;s/=l;vec2 c=position.xy;vec3 ey=uRt*s.x+uUp*s.y,ex=uRt*s.y-uUp*s.x;c.y*=1.+min(l*mix(.22,.16,big),mix(2.4,1.7,big));float cd=length(p-cameraPosition);sz=big>.5?sz:max(sz,cd*.00075);float al=ag<0.||k>1.?0.:(big>.5?.30:.95)*smoothstep(0.,.05,ag)*pow(1.-k,mix(1.,1.3,big))*smoothstep(.8,4.,cd-sz);q=vec4(al,big>.5?2.:3.,r*9.,k);vW=p;p+=(ex*c.x+ey*c.y)*sz;gl_Position=al<.004?vec4(9.):projectionMatrix*viewMatrix*vec4(p,1.);if(al>=.004){vec4 z=projectionMatrix*viewMatrix*vec4(vW+normalize(cameraPosition-vW)*min((ag*9.+.4)*big,length(cameraPosition-vW)*.5),1.);gl_Position.z=z.z/z.w*gl_Position.w;}}`;
