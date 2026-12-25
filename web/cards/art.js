/* 成员站用的副本：卡包上的张数改成参数。原稿 _blindbox_design/assets/guildkit-art.js */
/* ⟦guild⟧战绩卡：卡包和卡背的画法（Canvas 2D），设计稿和拆包动效共用。
   颜色：朱红 #D83A40（品牌色）、亮红 #FF4A52、黑 #0B0909、白 #F6F2EC。不用金色，不写中文。 */
(function(){
const PW=260,PH=365,CW=218,CH=316;
const RED='#D83A40',HOT='#FF4A52',DEEP='#A41C24',INK='#0B0909',PAPER='#F6F2EC';
const F='Barlow,"Arial Narrow",sans-serif';
function rr(c,x,y,w,h,r){c.beginPath();c.moveTo(x+r,y);c.arcTo(x+w,y,x+w,y+h,r);c.arcTo(x+w,y+h,x,y+h,r);c.arcTo(x,y+h,x,y,r);c.arcTo(x,y,x+w,y,r);c.closePath()}
function sp(c,v){try{c.letterSpacing=v+'px'}catch(e){}}
// 伪随机，保证每次画出来一样
function rng(seed){let s=seed>>>0;return()=>(s=Math.imul(s,1664525)+1013904223>>>0)/4294967296}

/* 赛季章：外圈刻度（36 格，每 9 格一根长刻度），中间是大号赛季数字。换赛季只改 SEASON */
const SEASON='35';
function emblem(c,x,y,r,fill,ink,ring){
 c.save();c.translate(x,y);
 c.fillStyle=fill;c.beginPath();c.arc(0,0,r,0,7);c.fill();
 c.strokeStyle=ring;c.lineWidth=Math.max(1,r*.035);c.beginPath();c.arc(0,0,r*.86,0,7);c.stroke();
 for(let i=0;i<36;i++){const a=i/36*Math.PI*2,l=i%9===0?r*.1:r*.05;c.beginPath();c.moveTo(Math.cos(a)*(r*.86),Math.sin(a)*(r*.86));c.lineTo(Math.cos(a)*(r*.86-l),Math.sin(a)*(r*.86-l));c.stroke()}
 const lab=fill===RED?INK:HOT;c.textAlign='center';c.textBaseline='alphabetic';
 // 上方小字 SEASON，两侧短线
 c.font=`${r*.16}px ${F}`;sp(c,r*.07);c.fillStyle=lab;c.fillText('SEASON',r*.035,-r*.38);
 c.fillRect(-r*.5,-r*.44,r*.1,r*.025);c.fillRect(r*.4,-r*.44,r*.1,r*.025);
 // 大号数字：斜体感，深红挤出投影 + 白到浅灰
 c.save();c.transform(1,0,-.12,1,0,0);c.font=`${r*1.02}px ${F}`;sp(c,-r*.01);const by=r*.42;
 for(let k=3;k>=1;k--){c.fillStyle=fill===RED?'rgba(11,9,9,.55)':DEEP;c.fillText(SEASON,r*.02*k,by+r*.022*k)}
 const g=c.createLinearGradient(0,-r*.32,0,by);g.addColorStop(0,'#ffffff');g.addColorStop(.6,ink);g.addColorStop(1,'#cfc8c1');c.fillStyle=g;c.fillText(SEASON,0,by);c.restore();
 // 下方小字 ALBION
 c.font=`${r*.13}px ${F}`;sp(c,r*.08);c.fillStyle=fill===RED?'rgba(246,242,236,.75)':'rgba(246,242,236,.55)';c.fillText('ALBION',r*.04,r*.66);
 c.restore()}

/* 卡包：上半朱红铝箔 + 放射纹 + 镀铬圈 IX 章；下半斜切黑底大字；同色压纹封口；鼓包明暗 */
function pack(R,n=5){
 const cv=document.createElement('canvas');cv.width=PW*R;cv.height=PH*R;const c=cv.getContext('2d');c.scale(R,R);const rand=rng(7);
 const T=34,B=PH-34,EX=PW/2,EY=124;
 // 齿边轮廓
 c.beginPath();const t=6.5;c.moveTo(0,4);for(let x=0;x<=PW;x+=t)c.lineTo(x,(x/t)%2?0:4);c.lineTo(PW,PH-4);for(let x=PW;x>=0;x-=t)c.lineTo(x,(x/t)%2?PH:PH-4);c.closePath();c.save();c.clip();
 // 朱红铝箔底
 let g=c.createLinearGradient(0,T,0,B);g.addColorStop(0,HOT);g.addColorStop(.45,RED);g.addColorStop(1,DEEP);c.fillStyle=g;c.fillRect(0,0,PW,PH);
 for(let y=0;y<PH;y+=1.3){c.fillStyle=`rgba(255,255,255,${rand()*.045})`;c.fillRect(0,y,PW,.6)}
 // 放射纹（以徽章为中心）
 c.save();c.translate(EX,EY);for(let i=0;i<64;i++){const a=i/64*Math.PI*2;c.fillStyle=i%2?'rgba(0,0,0,.07)':'rgba(255,255,255,.07)';c.beginPath();c.moveTo(0,0);c.arc(0,0,420,a,a+Math.PI*2/64);c.closePath();c.fill()}c.restore();
 g=c.createRadialGradient(EX,EY,30,EX,EY,150);g.addColorStop(0,'rgba(255,150,150,.55)');g.addColorStop(1,'rgba(255,150,150,0)');c.fillStyle=g;c.fillRect(0,0,PW,PH);
 c.textAlign='center';c.textBaseline='alphabetic';
 // 徽章：投影 + 镀铬圈 + 黑章
 c.save();c.shadowColor='rgba(60,0,4,.55)';c.shadowBlur=16;c.shadowOffsetY=6;c.fillStyle='#000';c.beginPath();c.arc(EX,EY,52,0,7);c.fill();c.restore();
 g=c.createLinearGradient(EX-52,EY-52,EX+52,EY+52);g.addColorStop(0,'#ffffff');g.addColorStop(.3,'#9aa1a8');g.addColorStop(.5,'#f2f4f6');g.addColorStop(.72,'#5c636b');g.addColorStop(1,'#d9dde1');c.fillStyle=g;c.beginPath();c.arc(EX,EY,52,0,7);c.fill();
 c.strokeStyle='rgba(0,0,0,.35)';c.lineWidth=1;c.beginPath();c.arc(EX,EY,46.5,0,7);c.stroke();
 emblem(c,EX,EY,46,INK,PAPER,'rgba(255,74,82,.85)');
 // 下半黑底：斜切，切边一道白线一道红线
 const y0=214,y1=186,yl=x=>y0+(y1-y0)*x/PW;
 c.save();c.beginPath();c.moveTo(0,yl(0));c.lineTo(PW,yl(PW));c.lineTo(PW,B);c.lineTo(0,B);c.closePath();
 g=c.createLinearGradient(0,y1,0,B);g.addColorStop(0,'#1d1416');g.addColorStop(1,INK);c.fillStyle=g;c.fill();c.clip();
 c.strokeStyle='rgba(255,255,255,.035)';c.lineWidth=1;for(let k=-PH;k<PW;k+=5){c.beginPath();c.moveTo(k,B);c.lineTo(k+PH,B-PH);c.stroke()}c.restore();
 c.lineWidth=2;c.strokeStyle=PAPER;c.beginPath();c.moveTo(0,yl(0)-1);c.lineTo(PW,yl(PW)-1);c.stroke();
 c.lineWidth=3;c.strokeStyle=HOT;c.beginPath();c.moveTo(0,yl(0)+6);c.lineTo(PW,yl(PW)+6);c.stroke();
 // ⟦guild_en⟧ 大字：白到浅灰，底部红色描影
 c.font=`80px ${F}`;sp(c,1);c.fillStyle=DEEP;c.fillText('⟦guild_en⟧',EX+1,276+3,PW-28);
 g=c.createLinearGradient(0,220,0,276);g.addColorStop(0,'#ffffff');g.addColorStop(.55,PAPER);g.addColorStop(1,'#c9c3bd');c.fillStyle=g;c.fillText('⟦guild_en⟧',EX,276,PW-28);
 c.font=`15px ${F}`;sp(c,7);c.fillStyle=HOT;c.fillText('BATTLE CARDS',EX+3,298);
 // 稀有度四点 + 季度
 const pip=['#8d949b','#e8ecef','#b86bff',HOT];pip.forEach((col,i)=>{const x=EX-21+i*14,y=314;c.fillStyle=col;c.beginPath();c.moveTo(x,y-4);c.lineTo(x+4,y);c.lineTo(x,y+4);c.lineTo(x-4,y);c.closePath();c.fill()});
 c.font=`8.5px ${F}`;sp(c,3);c.fillStyle='rgba(246,242,236,.55)';c.textAlign='left';c.fillText('S'+SEASON,EX+38,317);c.textAlign='right';c.fillText(n+(n>1?' CARDS':' CARD'),EX-36,317);c.textAlign='center';
 // 鼓包明暗：左右两侧压暗，靠封口处压暗，侧边折痕
 [[0,1],[PW,-1]].forEach(([x,s])=>{g=c.createLinearGradient(x,0,x+s*34,0);g.addColorStop(0,'rgba(0,0,0,.42)');g.addColorStop(1,'rgba(0,0,0,0)');c.fillStyle=g;c.fillRect(Math.min(x,x+s*34),T,34,B-T);
  c.fillStyle='rgba(255,255,255,.16)';c.fillRect(x+s*5-(s<0?1:0),T,1,B-T)});
 g=c.createLinearGradient(0,T,0,T+22);g.addColorStop(0,'rgba(0,0,0,.35)');g.addColorStop(1,'rgba(0,0,0,0)');c.fillStyle=g;c.fillRect(0,T,PW,22);
 g=c.createLinearGradient(0,B,0,B-22);g.addColorStop(0,'rgba(0,0,0,.45)');g.addColorStop(1,'rgba(0,0,0,0)');c.fillStyle=g;c.fillRect(0,B-22,PW,22);
 // 封口：同色深红，竖向压纹
 [[0,T],[B,PH]].forEach(([a,b])=>{g=c.createLinearGradient(0,a,0,b);g.addColorStop(0,'#6e1116');g.addColorStop(.5,'#c32b32');g.addColorStop(1,'#5e0e12');c.fillStyle=g;c.fillRect(0,a,PW,b-a);
  for(let x=1;x<PW;x+=3){c.fillStyle='rgba(255,255,255,.16)';c.fillRect(x,a+5,1,b-a-10);c.fillStyle='rgba(0,0,0,.28)';c.fillRect(x+1.2,a+5,1,b-a-10)}
  c.fillStyle='rgba(0,0,0,.55)';c.fillRect(0,a===0?b-1:a,PW,1);c.fillStyle='rgba(255,255,255,.22)';c.fillRect(0,a===0?b-2:a+1,PW,1)});
 c.font=`9px ${F}`;sp(c,5);c.fillStyle='rgba(246,242,236,.85)';c.fillText('‹  TEAR HERE  ›',EX+2,22);
 // 撕口三角
 c.fillStyle=PAPER;[[0,1],[PW,-1]].forEach(([x,s])=>{c.beginPath();c.moveTo(x,42);c.lineTo(x+s*7,48);c.lineTo(x,54);c.fill()});
 c.restore();return cv}

/* 卡背 */
function back(R){
 const cv=document.createElement('canvas');cv.width=CW*R;cv.height=CH*R;const c=cv.getContext('2d');c.scale(R,R);
 rr(c,0,0,CW,CH,12);c.clip();
 c.fillStyle=RED;c.fillRect(0,0,CW,CH);
 c.fillStyle=INK;rr(c,8,8,CW-16,CH-16,7);c.fill();
 c.strokeStyle='rgba(246,242,236,.8)';c.lineWidth=1;rr(c,13,13,CW-26,CH-26,4);c.stroke();
 // 扭索纹
 c.save();c.beginPath();c.rect(14,14,CW-28,CH-28);c.clip();c.translate(CW/2,CH/2);c.lineWidth=.7;
 for(let k=0;k<40;k++){c.strokeStyle=k%4===0?'rgba(255,74,82,.75)':'rgba(216,58,64,.38)';c.beginPath();for(let a=0;a<=Math.PI*2+.01;a+=.02){const r=82+20*Math.sin(8*a+k*.16)+9*Math.cos(3*a-k*.3);const x=Math.cos(a+k*.0785)*r,y=Math.sin(a+k*.0785)*r*1.22;a?c.lineTo(x,y):c.moveTo(x,y)}c.stroke()}
 c.restore();
 emblem(c,CW/2,CH/2,40,RED,PAPER,'rgba(246,242,236,.7)');
 c.textAlign='center';c.fillStyle=PAPER;c.font=`15px ${F}`;sp(c,5);c.fillText('⟦guild_en⟧',CW/2+2,36);
 c.font=`10px ${F}`;sp(c,4);c.fillStyle='rgba(246,242,236,.6)';c.fillText('BATTLE CARDS · S'+SEASON,CW/2+2,CH-26);
 return cv}

/* 全息光效：画在卡包上（调用方先设好裁切），光的位置 mx/my 取 0–1，hl 是倾斜强度 0–1，t 是秒 */
let ETCH=null;
function etch(){if(ETCH)return ETCH;const p=document.createElement('canvas');p.width=p.height=10;const x=p.getContext('2d');x.strokeStyle='#fff';x.lineWidth=.6;
 x.beginPath();x.moveTo(0,10);x.lineTo(10,0);x.moveTo(-5,5);x.lineTo(5,-5);x.moveTo(5,15);x.lineTo(15,5);x.moveTo(0,0);x.lineTo(10,10);x.stroke();return ETCH=p}
function band(c,x0,y0,x1,y1,pos,w,stops){const g=c.createLinearGradient(x0,y0,x1,y1);const n=stops.length;g.addColorStop(0,'rgba(0,0,0,0)');
 stops.forEach((col,i)=>{const k=pos-w/2+w*i/(n-1);if(k>0&&k<1)g.addColorStop(k,col)});g.addColorStop(1,'rgba(0,0,0,0)');
 const a=Math.max(.001,pos-w/2-.001),b=Math.min(.999,pos+w/2+.001);if(a>0&&a<1)g.addColorStop(a,'rgba(0,0,0,0)');if(b>0&&b<1)g.addColorStop(b,'rgba(0,0,0,0)');c.fillStyle=g;c.fillRect(0,0,PW,PH)}
function holo(c,o,art){const {mx=.5,my=.5,hl=0,t=0}=o;c.save();
 // 1 微蚀刻：交叉细线，光越斜越清楚
 c.globalCompositeOperation='overlay';c.globalAlpha=.05+.16*hl;c.fillStyle=c.createPattern(etch(),'repeat');c.fillRect(0,0,PW,PH);
 // 2 光斑
 c.globalAlpha=1;c.globalCompositeOperation='soft-light';let g=c.createRadialGradient(mx*PW,my*PH,4,mx*PW,my*PH,PW*.75);g.addColorStop(0,'rgba(255,255,255,.55)');g.addColorStop(1,'rgba(255,255,255,0)');c.fillStyle=g;c.fillRect(0,0,PW,PH);
 // 3 双层扫光：第一层斜向跟着左右，第二层反方向跟着上下；去掉黄色，免得偏金
 c.globalCompositeOperation='overlay';c.globalAlpha=.25+.45*hl;
 band(c,0,0,PW,PH*.45,mx*1.3-.15,.5,['#ff3d6e','#b86bff','#5ad8ff','#ffffff','#ff9aa8','#ff4a52']);
 c.globalCompositeOperation='screen';c.globalAlpha=.10+.28*hl;band(c,0,0,PW,PH*.7,mx*1.4-.2,.12,['rgba(255,255,255,0)','#ffffff','rgba(255,255,255,0)']);
 c.globalCompositeOperation='overlay';c.globalAlpha=.14+.2*hl;
 band(c,PW,0,0,PH,1.15-my*1.3,.34,['#9adfff','#ffffff','#ff8ac4','#c9a8ff']);
 // 4 星闪：IX 徽记右上方，2.18 秒一闪
 const tw=Math.max(0,Math.sin(t*Math.PI*2/2.18)),tw2=Math.max(0,Math.sin(t*Math.PI*2/2.18+2.4));
 c.globalAlpha=1;c.globalCompositeOperation='lighter';star(c,PW/2+36,84,16*tw,tw);star(c,PW-36,190,9*tw2,tw2*.9);star(c,40,150,7*tw,tw*.6);
 c.restore();
 // 只保留卡包本身的形状（齿边外面不画）
 if(art){c.save();c.globalCompositeOperation='destination-in';c.drawImage(art,0,0,PW,PH);c.restore()}}
function star(c,x,y,r,a){if(a<.02||r<.5)return;c.save();c.translate(x,y);c.rotate(a*.8);let g=c.createRadialGradient(0,0,0,0,0,r*.6);g.addColorStop(0,`rgba(255,255,255,${a})`);g.addColorStop(1,'rgba(255,255,255,0)');c.fillStyle=g;c.beginPath();c.arc(0,0,r*.6,0,7);c.fill();
 c.fillStyle=`rgba(255,255,255,${a*.9})`;c.beginPath();c.moveTo(-r,0);c.lineTo(0,-1);c.lineTo(r,0);c.lineTo(0,1);c.closePath();c.fill();c.beginPath();c.moveTo(0,-r);c.lineTo(1,0);c.lineTo(0,r);c.lineTo(-1,0);c.closePath();c.fill();c.restore()}

window.GUILDKIT_ART={pack,back,emblem,SEASON,holo,PW,PH,CW,CH,RED,HOT,DEEP,INK,PAPER};
})();
