/* 成员站用的副本：图标改走站内 icons/，.hero 改名 .cfh，卡号和铭牌由调用方给。原稿 _blindbox_design/assets/holo-card.js
   ⟦guild⟧全息战绩卡：卡面数据、卡面 HTML、图标分析（Sobel 线稿 / 亮部保护 / 主色）
   卡面设计稿和拆包动效共用。用法：GUILDKIT_HOLO.face(card) 得到 .cf 的 HTML，GUILDKIT_HOLO.fx(cfEl, card) 填线稿和遮罩，返回主色。 */
(function(){
// 站内图标（同源才能算线稿）；@1–@3 附魔没有本地图，用基础图
const I=n=>'icons/'+String(n).replace(/@[123]$/,'')+'.png';
const REMOTE=n=>'https://render.albiononline.com/v1/item/'+encodeURIComponent(n)+'.png?size=217';
const img=n=>`<img src="${I(n)}" data-t="${String(n).replace(/[^A-Z0-9_@]/g,'')}" alt="" crossorigin="anonymous" onerror="this.onerror=null;this.removeAttribute('crossorigin');this.src='https://render.albiononline.com/v1/item/'+this.dataset.t+'.png?size=217'"><canvas width="116" height="116"></canvas>`;
const TIERS=[
 {k:'N',name:'COMMON',zh:'普通 · 白钢框',odds:'55%',desc:'白钢边框、象牙白纸面；只有细交叉蚀刻和一道淡白扫光。'},
 {k:'R',name:'RARE',zh:'稀有 · 镀铬框',odds:'28%',desc:'镜面铬框、黑色内面；拉丝蚀刻、银白扫光，图标线稿开始浮出，有一颗星闪。'},
 {k:'E',name:'EPIC',zh:'史诗 · 黑铬框',odds:'14%',desc:'黑铬框、朱红内线；三角网蚀刻、双层彩虹扫光（去掉了黄色，不偏金）、线稿浮雕、星闪和粒子全开。'},
 {k:'X',name:'SECRET',zh:'隐藏 · 红铬框',odds:'3%',desc:'红铬框、整张朱红；同心圆蚀刻、红白扫光、白色粒子往上飘。'}];
const CARDS=[
 {r:'N',no:'017',cat:'MEMBERSHIP',title:'JOINED ⟦guild_en⟧',num:['214','DAYS IN'],stats:[['Since','2026.05.10'],['Roster','#212']]},
 {r:'N',no:'042',cat:'BATTLE REPORT',title:'ZVZ · 11.28',img:'T8_2H_CLAYMORE',stats:[['Kills','12'],['Deaths','3'],['Fame','486K']]},
 {r:'N',no:'063',cat:'MASS LOG',title:'MASS #037',img:'T8_2H_CROSSBOW',stats:[['Role','DPS'],['Date','2026.11.28']]},
 {r:'R',no:'008',cat:'MAIN WEAPON',title:'GRANDMASTER',img:'T8_2H_CLAYMORE_AVALON_4',stats:[['Weapon','Claymore'],['Masses','148']]},
 {r:'R',no:'021',cat:'PERSONAL BEST',title:'BEST NIGHT',num:['1.84M','KILL FAME'],stats:[['Kills','19'],['Date','2026.10.02']]},
 {r:'R',no:'034',cat:'ATTENDANCE',title:'ON THE LINE',num:['12','DAY STREAK'],stats:[['This season','41 / 52'],['Rate','79%']]},
 {r:'E',no:'005',cat:'MILESTONE',title:'KILL No.100',num:['100','KILLS'],stats:[['Weapon','Fire Staff'],['Date','2026.09.14']]},
 {r:'E',no:'011',cat:'GUCCI KILL',title:'BIG GAME',img:'T8_2H_HALBERD_MORGANA_4',stats:[['Gear value','2.6M'],['Weapon','Halberd']]},
 {r:'E',no:'019',cat:'HONOR BADGE',title:'NIGHT WATCH',img:'T8_2H_BOW_KEEPER',stats:[['Earned','2026.08.21'],['Holders','6']]},
 {r:'X',no:'001',cat:'SEASON TITLE',title:'GUCCI KING',img:'T7_MOUNT_SWAMPDRAGON_BATTLE',stats:[['Gucci kills','9'],['Total','14.2M']]},
 {r:'X',no:'002',cat:'FOUNDING',title:'VETERAN #023',img:'T8_MOUNT_MAMMOTH_BATTLE',stats:[['Since','2024.03'],['Masses','412']]}];
const NAME={N:'COMMON',R:'RARE',E:'EPIC',X:'SECRET'},DOT={N:'#F6F2EC',R:'#c9d0d6',E:'#ff6a8a',X:'#FF4A52'};
function face(c){
 const hero=c.img?img(c.img):`<div class="num"><b>${c.num[0]}</b><span>${c.num[1]}</span></div>`;
 const parts=Array.from({length:9},(_,k)=>`<b style="left:${8+k*10.5}%;--d:${3+((k*7)%5)*.5}s;--dl:${-k*.47}s;--dx:${(k%2?1:-1)*(6+k*2)}px"></b>`).join('');
 return `<div class="cf c-${c.r}" style="--n:${c.stats.length}">
  <div class="pn"><div class="top"><span class="tag">${NAME[c.r]}</span><span>${c.no}</span></div>
   <div class="cfh">${hero}</div><div class="cat">${c.cat}</div><h4>${c.title}</h4>
   <div class="stats">${c.stats.map(([a,b])=>`<div><small>${a}</small><b>${b}</b></div>`).join('')}</div></div>
  <div class="etch"></div><div class="sw a"></div><div class="sw b"></div><div class="rim"></div>
  <i class="gd tl"></i><i class="gd tr"></i><i class="gd bl"></i><i class="gd br"></i>
  <div class="plate"><span>${c.plate||'⟦guild_en⟧'}</span><i>35</i><span>ALBION</span></div>
  <div class="star"></div><div class="star s2"></div><div class="pt">${parts}</div>
 </div>`}
/* 图标分析：Sobel 线稿、亮部保护遮罩、主色 —— 每个图标只算一次 */
const cache={};
function analyze(src){if(cache[src])return cache[src];return cache[src]=new Promise(res=>{const im=new Image();im.crossOrigin='anonymous';im.onload=()=>{
 const S=116,cv=document.createElement('canvas');cv.width=cv.height=S;const x=cv.getContext('2d',{willReadFrequently:true});x.drawImage(im,0,0,S,S);
 let d;try{d=x.getImageData(0,0,S,S).data}catch(e){res(null);return}
 const L=new Float32Array(S*S),A=new Float32Array(S*S);let tr=0,tg=0,tb=0,tw=0;
 for(let i=0;i<S*S;i++){const r=d[i*4]/255,g=d[i*4+1]/255,b=d[i*4+2]/255,a=d[i*4+3]/255;L[i]=.299*r+.587*g+.114*b;A[i]=a;const mx=Math.max(r,g,b),mn=Math.min(r,g,b),sat=mx?(mx-mn)/mx:0;if(a>.5&&sat>.3){const w=sat*sat;tr+=r*w;tg+=g*w;tb+=b*w;tw+=w}}
 // Sobel 线稿：白线，透明度 = 边缘强度
 const sob=x.createImageData(S,S);
 for(let y=1;y<S-1;y++)for(let xx=1;xx<S-1;xx++){const i=y*S+xx,p=(k)=>L[k]*A[k];
  const gx=-p(i-S-1)-2*p(i-1)-p(i+S-1)+p(i-S+1)+2*p(i+1)+p(i+S+1),gy=-p(i-S-1)-2*p(i-S)-p(i-S+1)+p(i+S-1)+2*p(i+S)+p(i+S+1);
  const m=Math.min(1,Math.max(0,(Math.hypot(gx,gy)-.12)*1.6));sob.data[i*4]=255;sob.data[i*4+1]=255;sob.data[i*4+2]=255;sob.data[i*4+3]=m*235}
 // 亮部保护：整张卡的遮罩，图标亮处透明度降低
 const mk=document.createElement('canvas');mk.width=218;mk.height=316;const mc=mk.getContext('2d');const md=mc.createImageData(218,316);for(let i=0;i<md.data.length;i+=4)md.data[i+3]=255;
 const ox=51,oy=39;for(let y=0;y<S;y++)for(let xx=0;xx<S;xx++){const i=y*S+xx,v=L[i],t=Math.min(1,Math.max(0,(v-.55)/.38));const k=((oy+y)*218+ox+xx)*4;md.data[k+3]=255*(1-.85*t*t*(3-2*t)*A[i])}
 mc.putImageData(md,0,0);
 let tint='#D83A40';if(tw){const r=tr/tw,g=tg/tw,b=tb/tw,mx=Math.max(r,g,b),mn=Math.min(r,g,b);let h=0;if(mx>mn){h=mx===r?((g-b)/(mx-mn))%6:mx===g?(b-r)/(mx-mn)+2:(r-g)/(mx-mn)+4;h=(h*60+360)%360}
  // 黄、橙、棕这一段会显得像金色，换成品牌朱红
  tint=(h>18&&h<80)?'#D83A40':`rgb(${r*255|0},${g*255|0},${b*255|0})`}
 res({sob,mask:mk.toDataURL(),tint})};im.onerror=()=>res(null);im.src=src})}
// 数字卡：大号白字区域整体压一半
const numMask=(()=>{const mk=document.createElement('canvas');mk.width=218;mk.height=316;const c=mk.getContext('2d');c.fillStyle='#000';c.fillRect(0,0,218,316);c.globalCompositeOperation='destination-out';c.fillStyle='rgba(0,0,0,.5)';c.fillRect(30,46,158,92);return mk.toDataURL()})();
const TINT={N:'#D83A40',R:'#9aa4ae',E:'#ff3d6e',X:'#FF4A52'};
function fx(cf,c){const setMask=m=>cf.querySelectorAll('.sw').forEach(s=>{s.style.webkitMaskImage=s.style.maskImage=`url(${m})`});
 if(!c.img){setMask(numMask);return Promise.resolve(TINT[c.r])}
 return analyze(I(c.img)).then(r=>{if(!r)return TINT[c.r];const cv=cf.querySelector('.cfh canvas');if(cv)cv.getContext('2d').putImageData(r.sob,0,0);setMask(r.mask);return r.tint})}
// 按卡的倾斜角设置光的位置（rx/ry 单位：度）
function light(cf,rx,ry){const hl=Math.min(1,Math.hypot(rx/16,ry/22)*1.3);cf.style.setProperty('--mx',(50+ry*2.6)+'%');cf.style.setProperty('--my',(50-rx*3.2)+'%');cf.style.setProperty('--hl',hl.toFixed(3))}
window.GUILDKIT_HOLO={CARDS,TIERS,NAME,DOT,TINT,face,fx,light,I,img,REMOTE};
})();
