'use strict';
/* 新卡面：出勤里程碑 50/100/200/500/1000（每档一种画风）、S25 赛季纪念卡（限量 100）、Free Loot 特权卡（每赛季 5 张）、月度击杀王 / 出勤王（杂志封面）。
   放在 member-faces.js 之后加载：接管 attendance，以及 limited 里 face.type 为 s25 / free_loot 的卡；其余照旧。
   卡面带 data-nf；进入画面从头播一次动画（拆包里的卡等翻开时由 wxStart 触发），之后停在最终姿势并保留少量常驻动态。
   设计稿 _blindbox_design/里程碑与S25纪念卡新设计.html、FreeLoot风格稿.html */
(()=>{const F=window.GUILDKIT_FACES;if(!F)return;const esc=F.esc;
const C=(x,a=0,b=1)=>Math.min(b,Math.max(a,x)),seg=(t,a,b)=>C((t-a)/(b-a));
const eo=x=>1-Math.pow(1-x,3),ei2=x=>x*x,eio=x=>x<.5?4*x*x*x:1-Math.pow(-2*x+2,3)/2;
const back=(x,s=1.9)=>{if(x<=0)return 0;x-=1;return 1+(s+1)*x*x*x+s*x*x};
const damp=(t,f=3,k=7)=>t<0?0:Math.exp(-k*t)*Math.cos(2*Math.PI*f*t);
const kick=(t,f=6,k=9)=>t<0?0:Math.exp(-k*t)*Math.sin(2*Math.PI*f*t);
const rnd=s=>{let h=Math.imul(s^0x9e3779b9,2654435761);h^=h>>>15;h=Math.imul(h,2246822507);h^=h>>>13;return (h>>>0)/4294967296};
const $=(r,k)=>r._c[k]||(r._c[k]=[...r.querySelectorAll(`[data-k="${k}"]`)]);
const S2=n=>String(n).padStart(2,'0'),S3=n=>String(n).padStart(3,'0');
const ymd=v=>{const s=String(v||'').slice(0,10);return /^\d{4}-\d\d-\d\d$/.test(s)?s.replace(/-/g,'.'):'—'};
const RT=(txt,k='')=>`<div class="rt"${k?` data-k="${k}"`:''}><span class="z">${txt}</span><span class="s">${txt}</span><span class="h">${txt}</span><span class="f">${txt}</span></div>`;
const SKIN=`<div class="sw a"></div><div class="lit"></div>`;
if(!document.getElementById('nfdefs'))document.body.insertAdjacentHTML('beforeend',`<svg id="nfdefs" width="0" height="0" style="position:absolute" aria-hidden="true"><defs>
 <linearGradient id="nfgold" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff6d0"/><stop offset=".28" stop-color="#e0b04a"/><stop offset=".5" stop-color="#fff0b8"/><stop offset=".74" stop-color="#a87c26"/><stop offset="1" stop-color="#5a3a0a"/></linearGradient>
 <linearGradient id="nfgoldv" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff3c8"/><stop offset=".5" stop-color="#d8a640"/><stop offset="1" stop-color="#7a5212"/></linearGradient>
 <linearGradient id="nfray" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stop-color="#f2d690" stop-opacity=".55"/><stop offset="1" stop-color="#f2d690" stop-opacity="0"/></linearGradient>
 <linearGradient id="nfmist" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#f6f7f3" stop-opacity="0"/><stop offset="1" stop-color="#f4f5f1"/></linearGradient>
 <radialGradient id="nfsun" cx=".4" cy=".35" r=".7"><stop offset="0" stop-color="#f04a3a"/><stop offset="1" stop-color="#a8141c"/></radialGradient>
</defs></svg>`);

/* ═══ 出勤里程碑：共用版式（左上 MILESTONE、右上 BATTLE N、左下浮雕大数字、名字、达成日 / 击杀 / MASS），每档一种画风 ═══ */
const MSN=[50,100,200,500,1000];
const msShell=(n,cls,art,d)=>`<div class="cf nf ms ms${n}" data-nf="ms${n}"><div class="in">${art}
 <div class="ab tg"><span>MILESTONE</span><span>BATTLE ${S3(n)}</span></div>
 <div class="ab num" data-k="nm">${RT(n)}</div><div class="un">BATTLES</div>
 <div class="ab nm">${esc(d.name||d.origin_name||'')}</div>
 <div class="ab st"><span>REACHED <b>${ymd(d.reached)}</b></span><span>KILLS <b>${Number(d.kills||0)}</b></span><span>MASS <b>${Number(d.masses||0)}</b></span></div>
 </div>${SKIN}</div>`;
const numIn=(r,t,a,b,{dy=10,sc=.94}={})=>{const e=$(r,'nm')[0],q=seg(t,a,b);e.style.opacity=seg(t,a,a+.12);e.style.transform=`translateY(${(dy*(1-back(q,1.6))).toFixed(1)}px) scale(${(sc+(1-sc)*eo(q)).toFixed(3)})`};

/* 50 · 白瓷青花：青花山水，一条山路一笔画上山，脚印一步一步踩出来，最后数字从釉面里浮起 */
const M50=(()=>{const P=[];for(let i=0;i<=60;i++){const u=i/60;P.push([60+90*u+30*Math.sin(u*Math.PI*2.2),176-140*u])}
 const road='M'+P.map(p=>p[0].toFixed(1)+' '+p[1].toFixed(1)).join(' L');
 const steps=Array.from({length:12},(_,k)=>{const u=(k+1)/13,i=Math.round(u*60),[x,y]=P[i],[x2,y2]=P[Math.min(60,i+1)],a=Math.atan2(y2-y,x2-x),s=k%2?5:-5;
  return `<ellipse data-k="fp" data-u="${u.toFixed(3)}" cx="${(x-Math.sin(a)*s).toFixed(1)}" cy="${(y+Math.cos(a)*s).toFixed(1)}" rx="2.4" ry="1.5" transform="rotate(${(a*180/Math.PI).toFixed(0)} ${(x-Math.sin(a)*s).toFixed(1)} ${(y+Math.cos(a)*s).toFixed(1)})" fill="#1f3f8f"/>`}).join('');
 return `<div class="ab crk"></div><svg class="full" viewBox="0 0 204 302">
  <rect x="5" y="5" width="194" height="292" rx="4" fill="none" stroke="#1f3f8f" stroke-width="1.3"/><rect x="9" y="9" width="186" height="284" rx="2" fill="none" stroke="#1f3f8f" stroke-width=".5"/>
  <g data-k="mt"><path d="M9 128 L34 98 L52 110 L82 72 L108 100 L138 58 L168 90 L195 76 V196 H9Z" fill="#1f3f8f" opacity=".1"/>
  <path d="M9 160 L40 128 L66 146 L96 112 L124 140 L156 104 L195 136 V196 H9Z" fill="#1f3f8f" opacity=".16"/><rect x="9" y="150" width="186" height="48" fill="url(#nfmist)"/>
  <path d="M138 58 L146 66 M82 72 L88 80 M156 104 L162 112" stroke="#1f3f8f" stroke-width=".8" opacity=".5"/>
  <path d="M22 54 q10 -6 20 0 t20 0 M150 34 q8 -5 16 0 t16 0" fill="none" stroke="#1f3f8f" stroke-width=".9" opacity=".55"/></g>
  <path data-k="rd" d="${road}" pathLength="1" fill="none" stroke="#1f3f8f" stroke-width="2.2" stroke-linecap="round" stroke-dasharray="1 1"/>${steps}
  <g data-k="pk"><circle cx="150" cy="36" r="4" fill="none" stroke="#1f3f8f" stroke-width="1.2"/><circle cx="150" cy="36" r="1.6" fill="#1f3f8f"/></g></svg>`})();
function p50(r,t){const m=$(r,'mt')[0];m.style.opacity=seg(t,0,.4);m.style.transform=`translateY(${(6*(1-eo(seg(t,0,.5)))).toFixed(1)}px)`;
 const p=eio(seg(t,.2,1.3));$(r,'rd')[0].style.strokeDashoffset=(1-p).toFixed(3);
 $(r,'fp').forEach(e=>{const u=+e.dataset.u,s=.2+1.1*u;e.style.opacity=t<s?0:1;e.style.transformBox='fill-box';e.style.transformOrigin='50% 50%';e.style.scale=t<s?0:(1+.5*damp(t-s,3,10)).toFixed(3)});
 const pk=$(r,'pk')[0],q=seg(t,1.3,1.6);pk.style.opacity=q;pk.style.transformBox='fill-box';pk.style.transformOrigin='50% 50%';pk.style.scale=(t<1.3?0:1+.4*damp(t-1.45,2.5,6)).toFixed(3);
 numIn(r,t,1.3,1.8)}

/* 100 · 等高线铜版：金色等高线从山顶一圈圈荡开，虚线路线一段段爬上去，旗子从天上插进山顶、旗面被风带着飘 */
const M100=(()=>{const cx=132,cy=82;let rings='';for(let k=1;k<=8;k++){let d='';for(let i=0;i<=72;i++){const a=i/72*Math.PI*2,rr=k*12*(1+.13*Math.sin(3*a+k)+.07*Math.sin(5*a-k*.7));d+=(i?'L':'M')+(cx+Math.cos(a)*rr*1.15).toFixed(1)+' '+(cy+Math.sin(a)*rr*.78).toFixed(1)}
  rings+=`<path data-k="rg" data-i="${k}" d="${d}Z" fill="none" stroke="#d8b064" stroke-width="${k%4?.6:1.1}" opacity="${(.85-k*.07).toFixed(2)}"/>`}
 const P=[];for(let i=0;i<=40;i++){const u=i/40;P.push([18+(cx-18)*u+14*Math.sin(u*Math.PI*3),196-(196-cy)*u])}
 let dash='';for(let i=0;i<40;i+=2)dash+=`<path data-k="rt2" data-u="${(i/40).toFixed(3)}" d="M${P[i][0].toFixed(1)} ${P[i][1].toFixed(1)} L${P[i+1][0].toFixed(1)} ${P[i+1][1].toFixed(1)}" stroke="#fff3c8" stroke-width="1.6" stroke-linecap="round"/>`;
 return `<svg class="full" viewBox="0 0 204 302"><g opacity=".22" stroke="#b9a4d8" stroke-width=".4">${Array.from({length:9},(_,i)=>`<path d="M${i*24+6} 0V302"/>`).join('')}${Array.from({length:13},(_,i)=>`<path d="M0 ${i*24+6}H204"/>`).join('')}</g>
  ${rings}${dash}<circle data-k="st0" cx="18" cy="196" r="3" fill="#fff3c8"/>
  <g data-k="fg"><path d="M${cx} ${cy} V${cy-48}" stroke="url(#nfgold)" stroke-width="2"/><path data-k="fl" d="" fill="url(#nfgold)" stroke="#5a3a0a" stroke-width=".5"/><circle cx="${cx}" cy="${cy-49}" r="2.2" fill="#fff3c8"/></g>
  <g data-k="dust" fill="#f0dca8">${Array.from({length:6},(_,i)=>`<circle cx="${cx}" cy="${cy}" r="1.2" data-i="${i}"/>`).join('')}</g></svg>`})();
function p100(r,t){$(r,'rg').forEach(e=>{const i=+e.dataset.i,s=.05+i*.07,q=seg(t,s,s+.45);e.style.transformBox='view-box';e.style.transformOrigin='132px 82px';e.style.scale=(.7+.3*eo(q)).toFixed(3);e.style.visibility=q>0?'visible':'hidden'});
 $(r,'st0')[0].style.opacity=seg(t,.5,.6);
 $(r,'rt2').forEach(e=>{const u=+e.dataset.u;e.style.opacity=t>=.6+u*.8?1:0});
 const fg=$(r,'fg')[0],I=1.45,q=seg(t,1.2,I);fg.style.opacity=t<1.2?0:1;
 fg.style.transform=t<I?`translateY(${(-90*(1-ei2(q))).toFixed(1)}px)`:`translateY(${(2.5*damp(t-I,3,9)).toFixed(2)}px)`;
 const w=t<I?0:Math.min(1,(t-I)*2),ph=t*5,cx=132,y0=34;let d=`M${cx} ${y0}`;for(let x=0;x<=30;x+=3)d+=` L${cx+x} ${(y0+x*.12+Math.sin(x/7-ph)*2.4*w).toFixed(1)}`;for(let x=30;x>=0;x-=3)d+=` L${cx+x} ${(y0+18-x*.12+Math.sin(x/7-ph)*2.4*w).toFixed(1)}`;
 $(r,'fl')[0].setAttribute('d',d+'Z');
 $(r,'dust')[0].querySelectorAll('circle').forEach(c=>{const i=+c.dataset.i,q2=seg(t,I,I+.5),a=Math.PI*(.1+.8*i/5);c.setAttribute('cx',(132-Math.cos(a)*16*eo(q2)).toFixed(1));c.setAttribute('cy',(82-Math.sin(a)*8*eo(q2)+6*q2*q2).toFixed(1));c.style.opacity=t<I||q2>=1?0:(1-q2).toFixed(2)});
 numIn(r,t,1.55,2.05)}

/* 200 · 星图：满天星一颗颗点亮，九颗亮星连成一条路，星盘带着刻度转进来，最后一颗流星划过 */
const M200=(()=>{let st='';for(let i=0;i<64;i++)st+=`<circle data-k="sr" data-i="${i}" cx="${(rnd(i*3+5)*204).toFixed(1)}" cy="${(rnd(i*7+9)*230).toFixed(1)}" r="${(.4+rnd(i*11)*1).toFixed(2)}" fill="#fff"/>`;
 const K=[[28,170],[48,140],[44,112],[70,96],[96,104],[118,84],[142,90],[160,64],[176,40]];
 const ln=K.slice(1).map((p,i)=>`<line data-k="cl" data-i="${i}" x1="${K[i][0]}" y1="${K[i][1]}" x2="${K[i][0]}" y2="${K[i][1]}" stroke="#d8ccff" stroke-width=".8" opacity=".85"/>`).join('');
 const kp=K.map(([x,y],i)=>`<g data-k="ks" data-i="${i}" transform="translate(${x} ${y})"><circle r="${i===8?3.2:2}" fill="#fff"/><path d="M-5 0H5M0 -5V5" stroke="#fff" stroke-width=".5" opacity=".8"/></g>`).join('');
 let tk='';for(let i=0;i<72;i++){const a=i/72*Math.PI*2,r1=72,r2=i%6?68:64;tk+=`M${(Math.cos(a)*r1).toFixed(1)} ${(Math.sin(a)*r1).toFixed(1)}L${(Math.cos(a)*r2).toFixed(1)} ${(Math.sin(a)*r2).toFixed(1)}`}
 return `<svg class="full" viewBox="0 0 204 302">${st}
  <g data-k="as" transform="translate(102 104)"><g stroke="#c9b8ff" fill="none" opacity=".55"><circle r="74" stroke-width=".8"/><circle r="72" stroke-width=".4"/><path d="${tk}" stroke-width=".5"/>
   <g data-k="ri"><circle r="54" stroke-width=".6" stroke-dasharray="2 3"/><circle r="40" stroke-width=".5"/><path d="M-54 0H54M0 -54V54M-38 -38L38 38M-38 38L38 -38" stroke-width=".35"/><circle cx="40" cy="0" r="3" fill="#c9b8ff"/></g></g></g>
  ${ln}${kp}<line data-k="sh" x1="0" y1="0" x2="0" y2="0" stroke="#fff" stroke-width="1.2" stroke-linecap="round"/></svg>`})();
const K200=[[28,170],[48,140],[44,112],[70,96],[96,104],[118,84],[142,90],[160,64],[176,40]];
function p200(r,t){$(r,'sr').forEach(e=>{const i=+e.dataset.i,s=rnd(i*13)*.8;e.style.opacity=t<s?0:(.45+.55*Math.abs(Math.sin(t*1.3+i))*(t>2?1:seg(t,s,s+.2))).toFixed(2)});
 const as=$(r,'as')[0],q=seg(t,.2,1.1);as.style.opacity=eo(q);as.setAttribute('transform',`translate(102 104) rotate(${(-80*(1-back(q,1.3))).toFixed(1)}) scale(${(.82+.18*eo(q)).toFixed(3)})`);
 $(r,'ri')[0].setAttribute('transform',`rotate(${(t*8).toFixed(1)})`);
 $(r,'ks').forEach(e=>{const i=+e.dataset.i,s=.8+i*.1,qq=seg(t,s,s+.15);e.style.opacity=qq;e.setAttribute('transform',`translate(${K200[i][0]} ${K200[i][1]}) scale(${(t<s?0:1+.6*damp(t-s,3,9)).toFixed(3)})`)});
 $(r,'cl').forEach(e=>{const i=+e.dataset.i,s=.85+i*.1,qq=eo(seg(t,s,s+.12)),[x1,y1]=K200[i],[x2,y2]=K200[i+1];e.setAttribute('x2',(x1+(x2-x1)*qq).toFixed(1));e.setAttribute('y2',(y1+(y2-y1)*qq).toFixed(1))});
 const sh=$(r,'sh')[0],sp=t<1.9?-1:((t-1.9)%6)/.55;if(sp<0||sp>1){sh.style.opacity=0}else{const x=190-150*sp,y=14+60*sp;sh.style.opacity=Math.sin(Math.PI*sp).toFixed(2);sh.setAttribute('x1',x.toFixed(1));sh.setAttribute('y1',y.toFixed(1));sh.setAttribute('x2',(x+22).toFixed(1));sh.setAttribute('y2',(y-9).toFixed(1))}
 numIn(r,t,1.7,2.2,{dy:0,sc:.86})}

/* 500 · 构成主义海报：红日先胀出来，红楔往后一缩再砸进画面，十个小方块排成队往前走，数字最后斜着压下、整张一震 */
const M500=`<div class="ab grain"></div><svg class="full" viewBox="0 0 204 302">
 <circle data-k="sun" cx="146" cy="70" r="44" fill="#d8231f"/>
 <g data-k="bar"><path d="M-10 150 L214 64 L214 84 L-10 170Z" fill="#141414"/></g>
 <g data-k="wd"><path d="M-6 30 L120 120 L-6 136Z" fill="#d8231f"/><path d="M-6 30 L120 120" stroke="#141414" stroke-width="1.5"/></g>
 ${Array.from({length:10},(_,i)=>`<rect data-k="mr" data-i="${i}" x="${(18+i*16).toFixed(0)}" y="${(158-i*6.1).toFixed(1)}" width="8" height="14" fill="#141414" transform="skewX(-14)"/>`).join('')}
 <g font-family="Consolas,monospace" font-size="7" font-weight="700" letter-spacing="1.5" fill="#141414"><text x="14" y="26">FORWARD · FORWARD · FORWARD</text></g>
 <path d="M0 232 H204" stroke="#141414" stroke-width="1"/></svg>`;
function p500(r,t){const sun=$(r,'sun')[0],sq=seg(t,0,.45);sun.style.transformBox='fill-box';sun.style.transformOrigin='50% 50%';sun.style.scale=back(sq,2.2).toFixed(3);
 const wd=$(r,'wd')[0],A=.35,I=.6;wd.style.transform=t<A?`translateX(${(-160+(-8)*seg(t,.2,A)).toFixed(1)}px)`:t<I?`translateX(${(-168+168*ei2(seg(t,A,I))).toFixed(1)}px)`:`translateX(${(3*kick(t-I,5,10)).toFixed(2)}px)`;
 const bar=$(r,'bar')[0],bq=seg(t,.55,.85);bar.style.opacity=bq>0?1:0;bar.style.transformOrigin='0 160px';bar.style.transform=`rotate(${(-8*(1-eo(bq))).toFixed(2)}deg) scaleX(${eo(bq).toFixed(3)})`;
 $(r,'mr').forEach(e=>{const i=+e.dataset.i,s=.8+i*.06,q=seg(t,s,s+.16),step=t>2?Math.max(0,Math.sin((t*3-i*.6)))*1.5:0;e.style.opacity=q>0?1:0;e.style.transform=`translateY(${(-10*(1-eo(q))-step).toFixed(1)}px) skewX(-14deg)`});
 const n=$(r,'nm')[0],N=1.6,nq=seg(t,1.35,N);n.style.opacity=t<1.35?0:1;n.style.transform=t<N?`rotate(-8deg) scale(${(1.5-.5*ei2(nq)).toFixed(3)})`:`rotate(-8deg) scale(${(1-.05*damp(t-N,3,10)).toFixed(3)})`;
 r.querySelector('.in').style.transform=`translate(${(2*kick(t-I,7,14)+2.5*kick(t-N,7,14)).toFixed(2)}px,${(1.5*kick(t-N,6,14)).toFixed(2)}px)`}

/* 1000 · 金屏风：金箔沿对角线一片片翻着贴上，青海波从底下涌起来，红日从云带后面升起，数字最后像漆印一样压上去 */
const M1000=(()=>{let lf='';for(let y=0;y<9;y++)for(let x=0;x<6;x++){const v=rnd(y*7+x*13),l=58+v*14;lf+=`<i data-k="lf" data-i="${x+y}" style="left:${x*34}px;top:${y*34}px;background:linear-gradient(${(120+v*60).toFixed(0)}deg,hsl(42 70% ${l+12}%),hsl(40 62% ${l}%) 55%,hsl(36 60% ${l-10}%))"></i>`}
 let wv='';for(let row=0;row<6;row++){const y=150+row*9;for(let c=-1;c<10;c++){const x=c*22+(row%2?11:0);wv+=`<g transform="translate(${x} ${y})">${[11,7.5,4].map((rr,j)=>`<circle r="${rr}" fill="${j%2?'#2a4fa8':'#1b3a8a'}" stroke="#e9c77a" stroke-width=".7"/>`).join('')}</g>`}}
 return `<div class="ab leaf">${lf}</div><svg class="full" viewBox="0 0 204 302">
  <clipPath id="nfskyclip"><rect x="0" y="0" width="204" height="110"/></clipPath>
  <g clip-path="url(#nfskyclip)"><circle data-k="sun" cx="146" cy="64" r="28" fill="url(#nfsun)"/></g>
  <g data-k="cb" fill="#fff4d6" opacity=".9"><rect x="-10" y="100" width="150" height="12" rx="6"/><rect x="70" y="24" width="150" height="10" rx="5"/></g>
  <g data-k="wv"><clipPath id="nfwvclip"><rect x="0" y="140" width="204" height="40"/></clipPath><g clip-path="url(#nfwvclip)"><g data-k="wvi">${wv}</g></g></g>
  <path d="M0 140 H204 M0 180 H204" stroke="#8a6418" stroke-width=".6" opacity=".6"/></svg><div class="ab shine"></div>`})();
function p1000(r,t){$(r,'lf').forEach(e=>{const i=+e.dataset.i,s=i*.06,q=seg(t,s,s+.28);e.style.opacity=q>0?1:0;e.style.transform=`perspective(200px) rotateY(${(90*(1-eo(q))).toFixed(1)}deg)`});
 const w=$(r,'wv')[0],wq=seg(t,.6,1.2);w.style.transform=`translateY(${(40*(1-eo(wq))).toFixed(1)}px)`;$(r,'wvi')[0].setAttribute('transform',`translate(${((t*3)%22).toFixed(2)} 0)`);
 const sun=$(r,'sun')[0],sq=seg(t,1,1.6);sun.setAttribute('transform',`translate(0 ${(70*(1-back(sq,1.4))).toFixed(1)})`);
 const cb=$(r,'cb')[0];cb.style.opacity=(.9*seg(t,.7,1)).toFixed(2);cb.style.transform=`translateX(${(Math.sin(t*.5)*3).toFixed(2)}px)`;
 const n=$(r,'nm')[0],N=1.8,nq=seg(t,1.55,N);n.style.opacity=t<1.55?0:1;n.style.transform=t<N?`scale(${(1.35-.35*ei2(nq)).toFixed(3)})`:`scale(${(1-.04*damp(t-N,3,9)).toFixed(3)})`}

const MSART={50:M50,100:M100,200:M200,500:M500,1000:M1000},MSPLAY={50:p50,100:p100,200:p200,500:p500,1000:p1000};
function msFace(d){const need=Number(d.need)||0;let n=50;for(const x of MSN)if(need>=x)n=x;return {n,html:msShell(n,'',MSART[n],d)}}

/* ═══ S25 赛季纪念卡 · 黑金（限量 100）
   不用“第二名”的银色元素：黑底金字，正中一个巨大的金色浮雕 25，背后九芒星金环和一圈放射金光，满屏金粉闪。
   名次只在底部写一行事实 FINAL STANDING #2。 ═══ */
const S25=(()=>{const cx=102,cy=124;
 const rays=Array.from({length:24},(_,i)=>`<path data-k="ry" data-i="${i}" d="M-${i%2?2:4.5} 0 L0 -190 L${i%2?2:4.5} 0Z" fill="url(#nfray)" transform="rotate(${i*15})"/>`).join('');
 const star=(R,r)=>{let d='';for(let i=0;i<18;i++){const a=-Math.PI/2+i*Math.PI/9,rr=i%2?r:R;d+=(i?'L':'M')+(Math.cos(a)*rr).toFixed(2)+' '+(Math.sin(a)*rr).toFixed(2)}return d+'Z'};
 let tk='';for(let i=0;i<90;i++){const a=i/90*Math.PI*2,r2=i%10?84:80;tk+=`M${(Math.cos(a)*87).toFixed(1)} ${(Math.sin(a)*87).toFixed(1)}L${(Math.cos(a)*r2).toFixed(1)} ${(Math.sin(a)*r2).toFixed(1)}`}
 const dust=Array.from({length:14},(_,i)=>`<circle data-k="du" data-i="${i}" r="${(1+rnd(i*5)*1.4).toFixed(2)}" fill="#ffe9a0"/>`).join('');
 const glit=Array.from({length:22},(_,i)=>{const x=(14+rnd(i*17+3)*176).toFixed(1),y=(30+rnd(i*29+7)*240).toFixed(1),s=(1.5+rnd(i*3)*2.5).toFixed(1);return `<path data-k="gt" data-i="${i}" transform="translate(${x} ${y})" d="M0 -${s}L${s*.22} -${s*.22}L${s} 0L${s*.22} ${s*.22}L0 ${s}L-${s*.22} ${s*.22}L-${s} 0L-${s*.22} -${s*.22}Z" fill="#fff3c8"/>`}).join('');
 const corner=(t)=>`<g transform="${t}"><path d="M0 26 V0 H26" fill="none" stroke="url(#nfgold)" stroke-width="1.6"/><path d="M5 20 V5 H20" fill="none" stroke="url(#nfgold)" stroke-width=".6"/><path d="M0 0 L9 9" stroke="url(#nfgold)" stroke-width="1"/><circle cx="11" cy="11" r="1.6" fill="#ffe9a0"/></g>`;
 const frame=`<g data-k="fr">${corner('translate(8 8)')}${corner('translate(196 8) scale(-1 1)')}${corner('translate(8 294) scale(1 -1)')}${corner('translate(196 294) scale(-1 -1)')}
  <rect x="5" y="5" width="194" height="292" rx="3" fill="none" stroke="#c9a45a" stroke-width=".5" opacity=".6"/></g>`;
 return {art:`<svg class="full" viewBox="0 0 204 302"><g opacity=".07" stroke="#e0b04a" stroke-width=".5">${Array.from({length:14},(_,i)=>`<path d="M${-100+i*30} 302 L${i*30} 0"/><path d="M${i*30+100} 302 L${i*30} 0"/>`).join('')}</g>
  <g transform="translate(${cx} ${cy})"><g data-k="rays">${rays}</g>
   <g data-k="ring"><circle r="87" fill="none" stroke="url(#nfgold)" stroke-width="1"/><path d="${tk}" stroke="#d8b064" stroke-width=".6"/><path d="${star(78,58)}" fill="none" stroke="url(#nfgold)" stroke-width="1.1"/><circle r="56" fill="none" stroke="#c9a45a" stroke-width=".5" stroke-dasharray="1.5 3"/></g>
   <circle data-k="fl" r="20" fill="none" stroke="#fff3c8" stroke-width="2"/>${dust}</g>
  ${glit}${frame}
  <g data-k="rule"><path d="M44 214 H90 M114 214 H160" stroke="url(#nfgold)" stroke-width=".9"/><path d="M102 209 L107 214 L102 219 L97 214Z" fill="url(#nfgold)"/></g></svg>`}})();
function s25Face(f,serial,total){return `<div class="cf nf s25" data-nf="s25"><div class="in">${S25.art}
 <div class="ab t l">S25 · LEGACY</div><div class="ab t r">No.${S3(serial)}/${total}</div>
 <div class="ab se" data-k="se">SEASON</div>
 <div class="ab big" data-k="bg">${RT('25')}<span class="g" data-k="g25">25</span></div>
 <div class="ab jg" data-k="jg">${RT('⟦guild_en⟧')}</div><div class="ab sub" data-k="sb">WE BUILT THIS</div>
 <div class="ab ft"><span>FINAL STANDING<br><b>#2 · ALBION</b></span><span style="text-align:right">LIMITED<br><b>${S3(serial)} / ${total}</b></span></div></div>${SKIN}</div>`}
function pS25(r,t){
 const fr=$(r,'fr')[0];fr.style.opacity=seg(t,0,.35);fr.style.transformBox='view-box';fr.style.transformOrigin='50% 50%';fr.style.scale=(1.06-.06*eo(seg(t,0,.5))).toFixed(3);
 const A=.35,I=.62;$(r,'rays')[0].setAttribute('transform',`rotate(${(t*4).toFixed(1)}) scale(${(t<A?0:t<I?.15*seg(t,A,A+.1):back(seg(t,I-.1,I+.35),1.4)).toFixed(3)})`);
 $(r,'ry').forEach(e=>{const i=+e.dataset.i;e.style.opacity=t<2?1:(.55+.45*Math.sin(t*1.6+i*.9)).toFixed(2)});
 const rg=$(r,'ring')[0],rq=seg(t,.6,1.25);rg.style.opacity=eo(rq);rg.setAttribute('transform',`rotate(${(-150*(1-eo(rq))-t*3).toFixed(1)}) scale(${(.6+.4*back(rq,1.3)).toFixed(3)})`);
 const N=1.25,bg=$(r,'bg')[0],nq=seg(t,1.0,N);bg.style.opacity=t<1?0:1;bg.style.filter=t<N?`blur(${(3*(1-nq)).toFixed(1)}px)`:'none';
 bg.style.transform=t<N?`scale(${(1.7-.7*ei2(nq)).toFixed(3)})`:`scale(${(1-.06*damp(t-N,2.6,7)).toFixed(3)})`;
 r.querySelector('.in').style.transform=`translate(${(2.2*kick(t-N,7,13)).toFixed(2)}px,${(1.6*kick(t-N,6,13)).toFixed(2)}px)`;
 const fl=$(r,'fl')[0],fq=seg(t,N,N+.55);fl.setAttribute('r',(20+90*eo(fq)).toFixed(1));fl.style.opacity=t<N?0:(1-fq).toFixed(2);
 $(r,'du').forEach(e=>{const i=+e.dataset.i,q=seg(t,N,N+.9),a=i/14*Math.PI*2+rnd(i)*.4,d=(50+rnd(i*7)*50)*eo(q);e.setAttribute('cx',(Math.cos(a)*d).toFixed(1));e.setAttribute('cy',(Math.sin(a)*d+30*q*q).toFixed(1));e.style.opacity=t<N||q>=1?0:(1-q).toFixed(2)});
 const g=$(r,'g25')[0],gp=t<N?-1:((t-N)%4)/1.1;g.style.setProperty('--gx',(gp<0||gp>1?-60:-60+220*gp).toFixed(0)+'%');
 [['se',1.4],['jg',1.55],['sb',1.7]].forEach(([k,s])=>{const e=$(r,k)[0],q=seg(t,s,s+.35);e.style.opacity=q;e.style.letterSpacing=k==='jg'?'':`${(.42+.3*(1-eo(q))).toFixed(3)}em`;if(k==='jg')e.style.transform=`translateY(${(6*(1-eo(q))).toFixed(1)}px)`});
 const ru=$(r,'rule')[0];ru.style.opacity=seg(t,1.5,1.8);
 $(r,'gt').forEach(e=>{const i=+e.dataset.i,s=1.3+rnd(i*11)*.6;if(t<s){e.style.opacity=0;return}const ph=(t*.9+rnd(i*19)*5)%2.6,v=ph<.5?Math.sin(ph/.5*Math.PI):0;e.style.opacity=(t<s+.3?Math.sin(seg(t,s,s+.3)*Math.PI):v).toFixed(2)})}

/* ═══ Free Loot · 现代钛金极简（S35 定稿；S36 换孟菲斯拼贴，见 FreeLoot风格稿.html D） ═══ */
function faceC(d){return `<div class="cf nf fl fc${d.used?' used':''}" data-nf="flc"><div class="in">
 <div class="ab grd"></div><div class="ab dsc" data-k="ds"></div>
 <div class="ab ix">FL — ${S2(d.serial)}</div>
 <div class="ab ty a" data-k="ta">FREE</div><div class="ab ty b" data-k="tb">LOOT</div>
 <div class="ab rule" data-k="ru"></div>
 <div class="ab mo l" data-k="mo">SEASON 35<br><b>${esc(d.name)}</b></div><div class="ab mo r" data-k="mo">No.${S2(d.serial)}<br><b>/ 05</b></div>
 ${d.used?`<div class="ab hole" data-k="ho"></div>${Array.from({length:6},()=>'<i class="ab chip2" data-k="cp"></i>').join('')}<div class="ab vd" data-k="vd"><b>USED</b>${esc(d.used)} · MASS</div>`:''}</div>${SKIN}</div>`}
function playC(r,t){
 const ds=$(r,'ds')[0],L=.75,p=seg(t,0,L),x=t<L?190*(1-eo(p)):-6*damp(t-L,2.2,6);ds.style.transform=`translateX(${x.toFixed(1)}px) rotate(${(t<L?-220*(1-eo(p)):0).toFixed(1)}deg)`;
 [['ta',.8],['tb',.98]].forEach(([k,s])=>{const e=$(r,k)[0],q=seg(t,s,s+.35);e.style.opacity=seg(t,s,s+.1);e.style.transform=`translateY(${(-4*(1-eo(q))).toFixed(1)}px) scale(${(1.06-.06*eo(q)).toFixed(3)})`;e.style.filter=`contrast(${(.6+.4*q).toFixed(2)})`});
 $(r,'ru')[0].style.width=`${(150*eio(seg(t,1.15,1.6))).toFixed(1)}px`;
 $(r,'mo').forEach((e,i)=>{const q=seg(t,1.4+i*.12,1.7+i*.12);e.style.opacity=q;e.style.clipPath=`inset(0 ${(100*(1-q)).toFixed(0)}% 0 0)`});
 /* 已使用：像检票一样打孔——孔先“咔”地出现（一闪即压扁回弹），碎屑往下掉，然后刻字一格格打出来 */
 const ho=$(r,'ho')[0];if(ho){const P=1.95;ho.style.opacity=t<P?0:1;ho.style.transform=`scale(${t<P?1:(1+.18*damp(t-P,4,12)).toFixed(3)})`;
  r.querySelector('.in').style.transform=`translate(${(kick(t-P,8,14)*1.4).toFixed(2)}px,${(kick(t-P,6,14)*1).toFixed(2)}px)`;
  $(r,'cp').forEach((c,i)=>{const q=seg(t,P,P+.6);if(t<P||q>=1){c.style.opacity=0;return}const vx=(rnd(i*3)-.5)*40,vy=-20-rnd(i*7)*14;
   c.style.opacity=1-q;c.style.transform=`translate(${(167+vx*q).toFixed(1)}px,${(213+vy*q+120*q*q).toFixed(1)}px) rotate(${(q*400*(rnd(i)-.5)).toFixed(0)}deg)`});
  const vd=$(r,'vd')[0],vq=seg(t,P+.15,P+.55);vd.style.opacity=vq>0?1:0;vd.style.clipPath=`inset(0 ${(100*(1-vq)).toFixed(0)}% 0 0)`}}

/* ═══ 月度王者卡 · 现代杂志封面（定稿，见 _blindbox_design/月度王者卡风格稿.html A）═══
   一本叫 KING 的月刊封面：击杀王红、出勤王墨绿。封面“照片”是本月主武器官方方形图标；出勤王是一页月历，出勤的天打色块，最长连续标金。
   接管 limited 里 face.type 为 killking / attking 的卡（旧卡面 faces.js MK.kkFace / akFace 不再使用）。 */
const MON=['JANUARY','FEBRUARY','MARCH','APRIL','MAY','JUNE','JULY','AUGUST','SEPTEMBER','OCTOBER','NOVEMBER','DECEMBER'];
const MM=v=>{v=+v||0;return v>=1e6?(v/1e6).toFixed(v>=1e7?1:2).replace(/\.?0+$/,'')+'M':v>=1e3?Math.round(v/1e3)+'K':String(v)};
const RZ=s=>`<span class="rz"><i class="s">${s}</i><i class="h">${s}</i><i class="f">${s}</i></span>`;
function mzFace(f,att,serial,total){
 const [y,m]=String(f.month||'2026-01').split('-').map(Number),en=MON[(m||1)-1],enL=en[0]+en.slice(1).toLowerCase(),dim=new Date(y,m,0).getDate(),dow=new Date(y,m-1,1).getDay();
 const days=(f.days||[]).map(Number),st=Array.isArray(f.streak)&&f.streak.length===2?f.streak.map(Number):null,run=(f.runners||[])[0];
 const name=String(f.name||''),nfs=Math.max(11,Math.min(31,180/(Math.max(1,name.length)*.75)));
 const w=/^T\d_[A-Z0-9_@]+$/.test(String(f.weapon||''))?f.weapon:'';
 const ph=att?`<div class="cal">${'<b class="x"></b>'.repeat(dow)}${Array.from({length:dim},(_,i)=>{const n=i+1;return `<b class="${st&&n>=st[0]&&n<=st[1]?'st':days.includes(n)?'on':''}">${n}</b>`}).join('')}</div>`
  :w?`<img class="ico" src="icons/${esc(w)}.png" alt="">`:`<svg class="nw" viewBox="-50 -50 100 100"><g stroke="#f3ead8" stroke-width="3.2" stroke-linecap="round"><path d="M-30 30 L26 -26"/><path d="M30 30 L-26 -26"/><path d="M-36 18 L-18 36M36 18 L18 36"/></g><g fill="#f3ead8"><path d="M26 -26 l9 -12 l-12 9z"/><path d="M-26 -26 l-9 -12 l12 9z"/></g><text y="-30" text-anchor="middle" font-family="Georgia,serif" font-style="italic" font-size="11" fill="var(--c)">No.1</text></svg>`;
 const lines=att?[[`${+f.mass||0} MASS`,''],[`STREAK ${st?st[1]-st[0]+1:0}`,'days'],run?[`#2 ${esc(run[0])}`,esc(run[1])]:['⟦guild_en⟧','']]
  :[[`K/D ${esc(f.kd||'0')}`,`· ${+f.battles||0} btl`],[MM(f.fame),'fame'],run?[`#2 ${esc(run[0])}`,esc(run[1])]:['⟦guild_en⟧','']];
 return `<div class="cf nf mz${att?' att':''}" data-nf="mz"><div class="in"><div class="ab grain"></div>
 <div class="ab iss"><span>NO.${S2(m)} · ${en} ${y}</span><span>⟦guild_en⟧ EDITION</span></div>
 <div class="ab mh">${[...'KING'].map((c,i)=>`<span data-k="L" data-i="${i}">${RZ(c)}</span>`).join('')}</div>
 <div class="ab ph" data-k="ph">${ph}<div class="cap">${att?'on the field every day':'weapon of the month'}</div></div>
 <div class="ab cl big" data-k="cv" data-i="0" style="font-size:${[50,50,50,38,29,23][String(att?days.length:+f.kills||0).length]||23}px">${att?days.length:+f.kills||0}<small>${att?'DAYS':'KILLS'}</small></div>
 ${lines.map((l,i)=>`<div class="ab cl ln" data-k="cv" data-i="${i+1}" style="top:${164+i*14}px">${l[0]}${l[1]!==''?` <em>${l[1]}</em>`:''}</div>`).join('')}
 <div class="ab nm" data-k="nm" style="font-size:${nfs.toFixed(1)}px">${esc(name)}</div>
 <div class="ab tg" data-k="tg">${att?`On the field ${days.length} of ${dim} days in ${enL}.`:`The deadliest blade of ${enL}.`}</div>
 <div class="ab ft">${att?'ATTENDANCE KING':'KILL KING'}<br>LIMITED · ${S3(total)} COPIES</div>
 <div class="ab bc"><i data-k="bc"></i><span>${S3(serial)}/${S3(total)}</span></div></div>${SKIN}</div>`}
/* 封面落到桌上 → 刊名字母一个个砸下、过头回弹 → 照片斜着滑进来摆正到 -4° → 导语一条条擦出 → 人名打出 → 条码扫出 */
function playMZ(r,t){
 const inn=r.querySelector('.in'),q0=seg(t,0,.35);inn.style.transform=`scale(${(1.05-.05*eo(q0)).toFixed(3)})`;inn.style.opacity=q0>0?Math.min(1,q0*3):0;
 $(r,'L').forEach(e=>{const i=+e.dataset.i,s=.22+i*.08,q=seg(t,s,s+.28);e.style.opacity=t<s?0:1;e.style.transform=`translateY(${(-34*(1-back(q,2.2))).toFixed(1)}px)`});
 const ph=$(r,'ph')[0],pq=seg(t,.55,1.05);ph.style.opacity=t<.55?0:1;ph.style.transform=`translate(${(60*(1-eo(pq))).toFixed(1)}px,${(14*(1-eo(pq))).toFixed(1)}px) rotate(${(12*(1-eo(pq))-4+3*damp(t-1.05,2,6)).toFixed(2)}deg)`;
 $(r,'cv').forEach(e=>{const i=+e.dataset.i,s=.9+i*.12,q=seg(t,s,s+.3);e.style.opacity=q>0?1:0;e.style.clipPath=`inset(0 ${(100*(1-eo(q))).toFixed(0)}% 0 0)`});
 const nm=$(r,'nm')[0],nq=seg(t,1.35,1.75);nm.style.opacity=nq>0?1:0;nm.style.clipPath=`inset(0 ${(100*(1-eio(nq))).toFixed(0)}% 0 0)`;
 $(r,'tg')[0].style.opacity=seg(t,1.7,2);
 $(r,'bc')[0].style.transform=`scaleX(${eio(seg(t,1.8,2.2)).toFixed(3)})`}



const kkW=w=>{w=String(w||'');return /^T\d_[A-Z0-9_]+(@\d)?$/.test(w)?w.replace(/@\d$/,''):''};
function kkFace(f,serial,total){
 const [y,m]=String(f.month||'2026-01').split('-').map(Number),en=MON[(m||1)-1],kills=+f.kills||0,run=(f.runners||[])[0];
 const name=String(f.name||''),nfs=Math.max(15,Math.min(38,300/(Math.max(1,name.length)*.62)));
 const w=kkW(f.weapon),r=auRnd(auHash(name+f.month));
 const ico=w?`<img class="ico" src="icons/elder/${esc(w)}@4.png" onerror="this.onerror=null;this.src='icons/${esc(w)}.png'" alt="">`
  :`<svg class="ico nw" viewBox="-50 -50 100 100"><g stroke="#ffe1a0" stroke-width="5" stroke-linecap="round"><path d="M-30 30 L26 -26"/><path d="M30 30 L-26 -26"/></g></svg>`;
 const kfs=[64,64,64,64,52,42][String(kills).length]||42;
 const sp=Array.from({length:16},()=>`<i data-a="${(r()*360)|0}" style="left:${(14+r()*272)|0}px;top:${(14+r()*400)|0}px;--s:${(1.4+r()*2.4).toFixed(1)}px;--c:${['#fff2b8','#ff9a7a','#9af4ff','#fff'][r()*4|0]}"></i>`).join('');
 const em=Array.from({length:9},(_,i)=>`<i data-k="em" data-i="${i}" style="left:${(150+r()*110)|0}px;--d:${(r()*2.4).toFixed(2)}"></i>`).join('');
 const bars=[[esc(f.kd||'0'),'K/D'],[+f.battles||0,'BATTLES'],[MM(f.fame),'FAME'],run?[+run[1]||0,'#2 '+esc(String(run[0]).slice(0,8).toUpperCase())]:['—','#2']];
 return `<div class="cf nf kk" data-nf="kk"><div class="au">
 <div class="ly base" data-z="0" data-k="ly"><div class="bg"></div><div class="stripe"></div><div class="bigk">KING</div><div class="glow"></div><div class="lines"></div></div>
 <div class="ly" data-z="16" data-k="ly"><div class="mvp">MVP · KILL KING</div><div class="mo">${en} ${y}<br>⟦guild_en⟧ GUILD</div><div class="rank" data-k="rk">#1<small>★</small></div></div>
 <div class="ly" data-z="30" data-k="ly"><div class="bars">${bars.map((b,i)=>`<div data-k="bar" data-i="${i}"><b>${b[0]}</b><span>${b[1]}</span></div>`).join('')}</div>
  <div class="ft"><span>LIMITED · ${S3(total)} COPIES</span><span>${S3(serial)}/${S3(total)}</span></div></div>
 <div class="ly" data-z="46" data-k="ly"><div class="kn" data-k="kn" data-n="${kills}" style="font-size:${kfs}px"><span>${kills}</span> <i>KILLS</i></div></div>
 <div class="ly" data-z="58" data-k="ly"><div class="nm" data-k="nm"><b style="font-size:${nfs.toFixed(1)}px">${esc(name)}</b></div></div>
 <div class="ly" data-z="74" data-k="ly" data-r="icon"><div class="flare"></div><div class="emb">${em}</div>${ico}</div>
 <div class="ly gl" data-z="96" data-k="ly" data-r="glit">${sp}</div>
 <div class="holo"><div class="band"></div><div class="fine"></div></div></div>${SKIN}</div>`}
/* 开场：卡面落下 → 各层由后往前浮起 → #1 从大砸到原位（过头回弹）→ 武器先往下沉（预备）再弹出、晃一下 → 击杀数从 0 滚到总数 →
   名牌从左滑入 → 数据条依次亮起 → 镭射带从左扫过。之后各层随倾斜/待机摇摆错开，火星往上飘。 */
function playKK(r,t){
 const cs=getComputedStyle(r),mx=parseFloat(cs.getPropertyValue('--mx'))||50,my=parseFloat(cs.getPropertyValue('--my'))||50;
 const idle=C(t>99?1:(t-1.6)/1.2),e=eo(C(t/.6));
 const ry=(mx-50)/2.6+idle*7*Math.sin(t*.72),rx=(50-my)/3.2+idle*4*Math.sin(t*.57+1.1)+(1-e)*8;
 const sy=Math.sin(ry*Math.PI/180),sx=Math.sin(rx*Math.PI/180),sweep=t<2?C((t-.4)/1.6):1,lr=Math.atan2(-rx,ry);
 r.style.setProperty('--hx',(50+ry*4+(1-sweep)*-140).toFixed(1)+'%');r.style.setProperty('--hy',(50-rx*4).toFixed(1)+'%');
 const L=auLift(t+.05),lp=Math.max(0,L);
 $(r,'ly').forEach((el,i)=>{const z=+el.dataset.z,k=el.dataset.r,a=eo(C((t-.05-i*.06)/.45));
  let d=z*a,ty=(1-a)*16,sc=1,op=Math.min(1,a*1.3);
  if(k==='icon'){d=20+(z-20)*lp;sc=L<0?1+L*.5:1+.04*lp;ty=-10*lp+(L<0?-L*30:0);op=C((t-.3)/.3)}
  if(k==='glit'){op=1;if(!el._g)el._g=[...el.children].map(g=>({g,a:+g.dataset.a*Math.PI/180}));for(const o of el._g)o.g.style.opacity=(Math.pow(C(Math.cos(lr-o.a)),12)*C((t-.6)/.8)).toFixed(2)}
  el.style.transform=`translate(${(d*sy*.9).toFixed(2)}px,${(ty-d*sx*.9).toFixed(2)}px) scale(${(sc*(1+d/900)).toFixed(4)})`;el.style.opacity=op.toFixed(3)});
 const rk=$(r,'rk')[0],rq=seg(t,.45,.8);rk.style.opacity=rq>0?1:0;rk.style.transform=`scale(${(t<.45?2:1+.9*(1-back(rq,1.6))).toFixed(3)}) rotate(${(-6*(1-eo(rq))).toFixed(2)}deg)`;
 const kn=$(r,'kn')[0],kq=seg(t,.7,1.5),n=+kn.dataset.n;if(!kn._s)kn._s=kn.querySelector('span');kn._s.textContent=t>=1.5?n:Math.round(n*eo(kq));
 kn.style.opacity=kq>0?1:0;kn.style.transform=`translateX(${(-30*(1-eo(seg(t,.7,1)))).toFixed(1)}px)`;
 const nm=$(r,'nm')[0],nq=seg(t,1.05,1.45);nm.style.opacity=nq>0?1:0;nm.style.transform=`translateX(${(-260*(1-back(nq,1.4))).toFixed(1)}px) skewX(-10deg)`;
 $(r,'bar').forEach(b=>{const i=+b.dataset.i,q=seg(t,1.3+i*.09,1.55+i*.09);b.style.opacity=q;b.style.transform=`translateY(${(10*(1-eo(q))).toFixed(1)}px) skewX(-10deg)`});
 $(r,'em').forEach(e=>{const i=+e.dataset.i,d=parseFloat(e.style.getPropertyValue('--d'))||0,p=((t+d)%2.4)/2.4;e.style.opacity=(C((t-.9)/.5)*Math.sin(p*Math.PI)).toFixed(2);
  e.style.transform=`translate(${(10*Math.sin(t*2+i)).toFixed(1)}px,${(250-150*p).toFixed(1)}px)`})}


/* 2026-12-17 部分安卓 WebView 画不出带 mix-blend-mode / 大 blur 的图层（整层空白），S35 卡改成普通半透明 + 径向渐变色块 */
const auA=(h,a)=>{const n=parseInt(h.slice(1),16);return `rgba(${n>>16&255},${n>>8&255},${n&255},${a})`};
const AU_BLOB=[['-40px','-30px',220,'#7b5cff'],['140px','40px',200,'#ff6fb5'],['20px','220px',230,'#36d6ff'],['170px','280px',160,'#ffb36b']];
const auRnd=seed=>{let x=seed%2147483646+1;return()=>(x=x*16807%2147483647)/2147483647};
const auHash=s=>{let h=7;for(const c of String(s))h=(h*31+c.charCodeAt(0))%2147483647;return h};
function swFace(f,serial,total){
 const id=String(f.item||'').replace(/[^A-Z0-9_]/g,''),en=String(f.en||id).toUpperCase(),r=auRnd(auHash(id)),season=+f.season||35;
 const gl=Array.from({length:14},()=>{const sz=(1+r()*2.2).toFixed(1),c=['#ffe39a','#ff9ad8','#9af4ff','#fff'][r()*4|0];return `<i data-a="${(r()*360).toFixed(0)}" style="left:${(20+r()*260)|0}px;top:${(20+r()*380)|0}px;--s:${sz}px;--c:${c}"></i>`}).join('');
 return `<div class="cf nf swa" data-nf="swa"><div class="au">
 <div class="ly base" data-z="0" data-k="ly">${AU_BLOB.map((b,i)=>`<i class="blob" data-k="blob" data-b="${i}" style="left:calc(${b[0]} - 60px);top:calc(${b[1]} - 60px);width:${b[2]+120}px;height:${b[2]+120}px;background:radial-gradient(closest-side,${b[3]} 0,${b[3]} 34%,${auA(b[3],.45)} 62%,${auA(b[3],0)} 100%)"></i>`).join('')}
  <div class="foil" style="opacity:.1"></div>
  <div class="hd"><span>S${season} · TIER 8.4</span><span>No.${S2(serial)} / ${S2(total)}</span></div>
  <div class="nm">${esc(en)}</div><div class="sb">SEASON ${season} LIMITED</div></div>
 <div class="ly" data-z="22" data-k="ly"><i class="orb" style="left:226px;top:300px;width:34px;height:34px;--c1:#ffd0f0;--c2:#b15cff"><b class="foil"></b></i></div>
 <div class="ly" data-z="34" data-k="ly"><div class="glass"><div class="foil"></div><div class="sheen"></div></div></div>
 <div class="ly" data-z="64" data-k="ly" data-r="icon"><img class="ico" src="icons/elder_clean/${id}@4.png" alt=""></div>
 <div class="ly" data-z="88" data-k="ly"><i class="orb" style="left:30px;top:250px;width:46px;height:46px;--c1:#c6f6ff;--c2:#3a8cff"><b class="foil"></b></i><i class="orb" style="left:232px;top:70px;width:24px;height:24px;--c1:#fff0c8;--c2:#ff7a4a"><b class="foil"></b></i></div>
 <div class="ly gl" data-z="100" data-k="ly" data-r="glit">${gl}</div></div>${SKIN}</div>`}
/* 开场：各层由后往前依次浮起 → 图标先往里缩一下（预备）再弹出、过头回落 → 镭射从左扫到右；之后各层随倾斜/待机摇摆错开，色块慢慢漂 */
function auLift(t){if(t<.55)return 0;if(t<.72)return -.14*Math.sin(Math.PI*(t-.55)/.17);if(t<1.02)return 1.18*(1-Math.pow(1-(t-.72)/.30,3));
 if(t<1.55){const u=(t-1.02)/.53;return 1+.18*Math.cos(u*Math.PI*1.5)*Math.exp(-3*u)}return 1+.025*Math.sin((t-1.55)*2*Math.PI/3.8)}
function playAU(r,t){
 const cs=getComputedStyle(r),mx=parseFloat(cs.getPropertyValue('--mx'))||50,my=parseFloat(cs.getPropertyValue('--my'))||50;
 const idle=C(t>99?1:(t-1.3)/1.2),e=eo(C(t/.6));
 const ry=(mx-50)/2.6+idle*7*Math.sin(t*.72),rx=(50-my)/3.2+idle*4*Math.sin(t*.57+1.1)+(1-e)*8;
 const sy=Math.sin(ry*Math.PI/180),sx=Math.sin(rx*Math.PI/180),sweep=t<1.8?C((t-.2)/1.6):1,lr=Math.atan2(-rx,ry);
 r.style.setProperty('--hx',(50+ry*3.4+(1-sweep)*-120).toFixed(1)+'%');r.style.setProperty('--hy',(50-rx*3.6).toFixed(1)+'%');
 r.style.setProperty('--sx',(t<1.8?-80+180*sweep:ry*6).toFixed(1)+'%');
 const L=auLift(t),lp=Math.max(0,L);
 $(r,'ly').forEach((el,i)=>{const z=+el.dataset.z,k=el.dataset.r,a=eo(C((t-.05-i*.06)/.45));
  let d=z*a,ty=(1-a)*14,sc=1,op=Math.min(1,a*1.3);
  if(k==='icon'){d=20+(z-20)*lp;sc=L<0?1+L*.5:1+.04*lp;ty=-8*lp;op=C((t-.3)/.3)}
  if(k==='glit'){op=1;if(!el._g)el._g=[...el.children].map(g=>({g,a:+g.dataset.a*Math.PI/180}));for(const o of el._g)o.g.style.opacity=(Math.pow(C(Math.cos(lr-o.a)),14)*C((t-.5)/.8)).toFixed(2)}
  el.style.transform=`translate(${(d*sy*.9).toFixed(2)}px,${(ty-d*sx*.9).toFixed(2)}px) scale(${(sc*(1+d/900)).toFixed(4)})`;el.style.opacity=op.toFixed(3)});
 $(r,'blob').forEach(b=>{const k=+b.dataset.b;b.style.transform=`translate(${(18*Math.sin(t*.45+k*1.7)).toFixed(1)}px,${(14*Math.cos(t*.38+k*2.3)).toFixed(1)}px)`})}

/* ═══ 击杀里程碑 · 签名卡：100 石墨 / 200 古铜 / 300 纯银 / 500 黑金 / 700 珠光镭射 / 1000 赤金王座。
   大号浮雕击杀数砸下 → 本人手写签名一笔写出 → 落款下划线 → 第 N 杀的对手和日期 ═══ */
const KS=[100,200,300,500,700,1000];
const ksTier=n=>KS.reduce((a,x)=>n>=x?x:a,100);
/* 设计语言：球星卡“认证亲笔签名”——全幅折射底 + 贴在卡上的白色签名窗 + 底部名牌；六档是六种折射：
   100 BASE 红白斜带 / 200 BLUE 蓝折射 / 300 GREEN WAVE 绿波纹 / 500 GOLD 金折射 / 700 RED LAVA 熔岩红 / 1000 SUPERFRACTOR 金色漩涡（签名直接写在卡面上）。
   签名按字迹一笔一笔写：逐个字母描边写出、紧跟着填墨，笔尖跟着走。 */
const KS_INFO={100:['BASE','#d8262f'],200:['BLUE REFRACTOR','#2a7cff'],300:['GREEN WAVE','#22b573'],500:['GOLD REFRACTOR','#e6b13a'],700:['RED LAVA','#ff3b2f'],1000:['SUPERFRACTOR','#f4c64e']};
function ksFace(d){
 const n=+d.tier||0,k=ksTier(n),name=String(d.killer||d.origin_name||'').trim()||'—',len=[...name].length,num=String(n),[lab]=KS_INFO[k];
 const fs=Math.min(52,Math.max(28,280/Math.max(4,len))),fit='';
 const gl=Array.from({length:k>=500?20:10},(_,i)=>`<i data-a="${(rnd(i*17+k)*360)|0}" style="left:${(8+rnd(i*5+k)*202)|0}px;top:${(8+rnd(i*11+k)*300)|0}px;--s:${(1.2+rnd(i*3+k)*2).toFixed(1)}px"></i>`).join('');
 const onCard=k===1000;
 return `<div class="cf nf ks ks${k}" data-nf="ks"><div class="in" data-k="shake">
 <div class="ly" data-z="0" data-k="ly"><div class="rf"></div><div class="rf2"></div></div>
 <div class="ly" data-z="26" data-k="ly" data-r="num"><div class="num" data-k="num"><b>${num}</b><small>KILLS</small></div></div>
 <div class="ly" data-z="18" data-k="ly"><div class="tag"><span>KILL MILESTONE</span><i>${lab}</i></div></div>
 <div class="ly" data-z="44" data-k="ly" data-r="win"><div class="win${onCard?' oc':''}" data-k="win"><div class="ln"></div><div class="mt">AUTHENTIC · ⟦guild_en⟧ · S35 · AUTHENTIC · ⟦guild_en⟧ · S35 · AUTHENTIC</div>
  <svg class="sig" viewBox="0 0 184 74" data-k="sig"><text class="full" x="92" y="50" text-anchor="middle" font-size="${fs.toFixed(0)}"${fit}>${esc(name)}</text><g class="ws"></g><circle class="nib" r="2.4" cx="-9" cy="-9"/></svg></div></div>
 <div class="ly" data-z="34" data-k="ly"><div class="np" data-k="np"><b>${esc(name.toUpperCase())}</b><span>No. ${num} · ${esc(d.victim||'—')} · IP ${Math.floor(d.victim_ip||0)||'—'} · ${ymd(d.day||'')}</span></div></div>
 <div class="ly" data-z="60" data-k="ly"><div class="seal" data-k="seal"><svg viewBox="0 0 40 40"><circle cx="20" cy="20" r="18"/><path d="M12 20.5l5 5 11-11"/></svg><span>CERTIFIED<br>AUTOGRAPH</span></div></div>
 <div class="ly gl" data-z="80" data-k="ly" data-r="glit">${gl}</div>
 <div class="holo"></div><div class="edge"></div></div>${SKIN}</div>`}
/* 把签名拆成一个个字母（位置从整行量出来，连笔字形不变），每个字母按字宽分到一段时间：先描边写出，再填墨 */
function ksSplit(svg){
 const full=svg.querySelector('text.full'),g=svg.querySelector('.ws');if(!full||g.childElementCount)return true;
 if(document.fonts&&!document.fonts.check('40px "Mrs Saint Delafield"'))return false;
 let n;try{n=full.getNumberOfChars()}catch(e){return false}if(!n)return false;
 const chars=[...full.textContent],fsz=full.getAttribute('font-size'),xs=[];let tot=0;
 for(let i=0;i<n;i++){let p,w;try{p=full.getStartPositionOfChar(i);w=full.getExtentOfChar(i).width}catch(e){return false}xs.push([p.x,p.y,w]);tot+=Math.max(2,w)}
 if(!tot)return false;
 const L0=full.getComputedTextLength(),k=L0>168?168/L0:1;      // 名字太长：整行按比例压窄（逐字写的字母也一起压）
 if(k<1)[full,g].forEach(e=>e.setAttribute('transform',`translate(92 0) scale(${k.toFixed(4)} 1) translate(-92 0)`));
 let acc=0;svg._L=[];
 chars.forEach((c,i)=>{const [x,y,w]=xs[i]||[0,0,0],t=document.createElementNS('http://www.w3.org/2000/svg','text');
  t.setAttribute('x',x.toFixed(2));t.setAttribute('y',y.toFixed(2));t.setAttribute('font-size',fsz);t.textContent=c;g.appendChild(t);
  const a=acc/tot;acc+=Math.max(2,w);svg._L.push({t,a,b:acc/tot,x:92+(x-92)*k,w:w*k,y})});
 full.style.display='none';return true}
function ksWrite(svg,p){      // p：0→1 写字进度
 if(!svg._L){if(!ksSplit(svg)){const f=svg.querySelector('text.full');try{const L=f.getComputedTextLength();if(L>168)f.setAttribute('transform',`translate(92 0) scale(${(168/L).toFixed(4)} 1) translate(-92 0)`)}catch(e){}f.style.clipPath=`inset(-20% ${(100-100*p).toFixed(1)}% -20% -5%)`;return}}
 let nx=-9,ny=-9;
 for(const L of svg._L){const q=C((p-L.a)/Math.max(.001,L.b-L.a));L.t.style.strokeDashoffset=(260*(1-q)).toFixed(1);L.t.style.fillOpacity=C((q-.55)/.45).toFixed(3);
  if(q>0&&q<1){nx=L.x+L.w*q;ny=L.y-6+10*Math.sin(q*Math.PI*3)}}
 const nib=svg.querySelector('.nib');nib.setAttribute('cx',nx.toFixed(1));nib.setAttribute('cy',ny.toFixed(1));nib.style.opacity=p>0&&p<1?1:0}
function playKS(r,t){
 const cs=getComputedStyle(r),mx=parseFloat(cs.getPropertyValue('--mx'))||50,my=parseFloat(cs.getPropertyValue('--my'))||50;
 const big=r.classList.contains('ks1000'),idle=C(t>99?1:(t-1.3)/1.2),tt=t>99?0:t,e=eo(C(t/.6));
 const ry=(mx-50)/2.6+idle*6*Math.sin(tt*.72),rx=(50-my)/3.2+idle*3.5*Math.sin(tt*.57+1.1)+(1-e)*6;
 const sy=Math.sin(ry*Math.PI/180),sx=Math.sin(rx*Math.PI/180),lr=Math.atan2(-rx,ry);
 r.style.setProperty('--hx',(50+ry*3.6).toFixed(1)+'%');r.style.setProperty('--hy',(45-rx*3.6).toFixed(1)+'%');r.style.setProperty('--ra',(ry*4+rx*3+tt*4).toFixed(1)+'deg');
 // 节拍：底板 0–.4 → 大数字冲出 .25–.6 → 签名窗贴上 .55–.85 → 写字 .9–(2.6/3.2) → 认证章盖下 → 待机
 const nT=.25,wT=.55,w0=.95,wd=big?2.3:1.7,sT=w0+wd+.1;
 $(r,'ly').forEach((el,i)=>{const z=+el.dataset.z,k=el.dataset.r,b=eo(C((t-i*.03)/.4));let d=z*b,sc=1,op=Math.min(1,b*1.4),ty=(1-b)*8,rot=0;
  if(k==='num'){const a=seg(t,nT,nT+.32);sc=t<nT?1.6:1+.6*(1-eo(a))-(t>nT+.32?.05*damp(t-nT-.32,2.4,6):0);op=C((t-nT)/.1);ty=0}
  if(k==='win'){const a=seg(t,wT,wT+.3);ty=-26*(1-eo(a));rot=-6*(1-eo(a))+(t>wT+.3?1.2*damp(t-wT-.3,2,7):0);op=C((t-wT)/.08)}
  if(k==='glit'){op=1;if(!el._g)el._g=[...el.children].map(g=>({g,a:+g.dataset.a*Math.PI/180}));for(const o of el._g)o.g.style.opacity=(Math.pow(C(Math.cos(lr-o.a)),12)*C((t-sT)/.6)).toFixed(2)}
  el.style.transform=`translate(${(d*sy*.8).toFixed(2)}px,${(ty-d*sx*.8).toFixed(2)}px) rotate(${rot.toFixed(2)}deg) scale(${(sc*(1+d/1100)).toFixed(4)})`;el.style.opacity=op.toFixed(3)});
 const sh=$(r,'shake')[0];if(sh){const h=t-nT-.32;sh.style.transform=h>0&&t<99?`translate(${(2*kick(h,9,10)).toFixed(2)}px,${(2.6*kick(h,7,9)).toFixed(2)}px)`:''}
 const sig=$(r,'sig')[0];if(sig)ksWrite(sig,t>99?1:eio(seg(t,w0,w0+wd)));
 $(r,'seal').forEach(x=>{const a=seg(t,sT,sT+.28);x.style.transform=`scale(${(t<sT?2.2:1+1.2*(1-eo(a))).toFixed(3)}) rotate(${(-14+4*eo(a)).toFixed(1)}deg)`;x.style.opacity=C(a*2.5).toFixed(3)});
 $(r,'np').forEach(x=>{const a=seg(t,.35,.7);x.style.clipPath=`inset(0 ${(100-100*eo(a)).toFixed(1)}% 0 0)`})}

/* ═══ 动画驱动 ═══ */

const ROLE_ART={player008:'cards/role/player008.webp'};
function roleFace(f,serial,total){
 const art=ROLE_ART[String(f.art||'')]||'',sig=String(f.sig||'').replace(/[^A-Za-z0-9 ._-]/g,'').slice(0,16),r=auRnd(auHash(sig||'role'));
 const st=Array.from({length:26},()=>`<i style="left:${(r()*300)|0}px;top:${(r()*435)|0}px;--s:${(0.8+r()*1.8).toFixed(1)}px"></i>`).join('');
 const gl=Array.from({length:16},()=>{const c=['#ffe39a','#ff9ad8','#9af4ff','#fff'][r()*4|0];return `<i data-a="${(r()*360).toFixed(0)}" style="left:${(20+r()*260)|0}px;top:${(20+r()*395)|0}px;--s:${(1+r()*2.4).toFixed(1)}px;--c:${c}"></i>`}).join('');
 return `<div class="cf nf swa role" data-nf="swa"><div class="au">
 <div class="ly base" data-z="0" data-k="ly"><div class="neb"></div><div class="rays"></div><div class="stars">${st}</div><div class="foil" style="opacity:.22"></div></div>
 <div class="ly" data-z="14" data-k="ly"><div class="halo"></div></div>
 <div class="ly" data-z="52" data-k="ly"><div class="ch" style="background-image:url(${art})"></div><div class="chf" style="-webkit-mask-image:url(${art});mask-image:url(${art})"></div></div>
 <div class="rfr"><i class="o"></i><i class="n"></i></div>
 <div class="ly" data-z="70" data-k="ly"><div class="sn"><b>No.${S2(serial||1)}</b><i>/ ${S2(total||20)}</i></div></div>
 <div class="ly" data-z="86" data-k="ly"><div class="sg" style="font-size:${sig.length>9?48:60}px">${sig}</div></div>
 <div class="ly gl" data-z="100" data-k="ly" data-r="glit">${gl}</div></div>${SKIN}</div>`}
const SPEC={s25:pS25,flc:playC,mz:playMZ,kk:playKK,swa:playAU,ks:playKS};MSN.forEach(n=>SPEC['ms'+n]=MSPLAY[n]);
/* 杂志封面的人名：按字数估的字号放不下时（字体回退到更宽的 Impact 等）再往下缩 */
const fitNm=cf=>{const e=cf.querySelector(".mz .nm,.cf.mz>.in>.nm");if(!e||!e.clientWidth)return;let f=parseFloat(e.style.fontSize)||31,n=0;while(e.scrollWidth>e.clientWidth+1&&f>9&&n++<40){f-=.5;e.style.fontSize=f+"px"}};
const RUN=new Map(),RM=matchMedia('(prefers-reduced-motion: reduce)').matches;let going=false,hold=false;
const pose=(cf,t)=>{const p=SPEC[cf.dataset.nf];if(p)try{p(cf,t)}catch(e){}};
function tick(now){let any=false;if(!hold)for(const [cf,v] of RUN){if(!cf.isConnected){RUN.delete(cf);io.unobserve(cf);continue}if(v.t0!=null&&v.vis&&!v.done){const t=(now-v.t0)/1000;
  if(v.thumb==null)v.thumb=!!cf.closest('.cp-thumb');if(v.thumb&&(t>7||cf.closest('.cp-flat'))){pose(cf,7);v.done=true;continue}   // 卡册缩略图：开场动画播完就停在最后一帧，不再每帧重算（2026-12-17 性能）
  pose(cf,t);any=true}}
 going=any;if(any)requestAnimationFrame(tick)}
const go=()=>{if(!going){going=true;requestAnimationFrame(tick)}};
const io=new IntersectionObserver(es=>es.forEach(e=>{const v=RUN.get(e.target);if(!v)return;v.vis=e.isIntersecting;if(v.vis&&v.t0==null&&!v.pack&&!RM)v.t0=performance.now();if(v.vis&&v.t0!=null)go()}),{threshold:.3});
function add(cf){if(RUN.has(cf))return;cf._c={};pose(cf,99);fitNm(cf);RUN.set(cf,{t0:null,vis:false,pack:!!cf.closest('.jc')});io.observe(cf)}
const scan=el=>{if(el.nodeType!==1)return;if(el.matches('.cf[data-nf]'))add(el);el.querySelectorAll('.cf[data-nf]').forEach(add)};
new MutationObserver(ms=>ms.forEach(m=>m.addedNodes.forEach(scan))).observe(document.documentElement,{childList:true,subtree:true});
document.querySelectorAll('.cf[data-nf]').forEach(add);
const ws=F.wxStart;F.wxStart=el=>{ws&&ws(el);(el.matches?.('.cf[data-nf]')?[el]:[...el.querySelectorAll('.cf[data-nf]')]).forEach(cf=>{add(cf);const v=RUN.get(cf);if(RM)return;v.t0=performance.now();v.vis=true;go()})};
/* 所有卡面通用：单行文字放不下时先缩字号（最多缩到 45%），还放不下才交给省略号；签名不压住下面的字 */
const FIT_SKIP='.mz .nm,.mh,svg *';
function fitCard(cf){if(!cf.isConnected||!cf.offsetWidth)return;
 cf.querySelectorAll('*').forEach(e=>{if(e.matches(FIT_SKIP)||!e.clientWidth||e.children.length>2)return;const cs=getComputedStyle(e);
  if(cs.whiteSpace!=='nowrap'||e.scrollWidth<=e.clientWidth)return;if(cs.overflowX==='visible'&&(cs.position==='absolute'||cs.position==='fixed'||cs.display.startsWith('inline')))return;
  const f0=e._f0||(e._f0=parseFloat(cs.fontSize));let f=parseFloat(cs.fontSize),n=0;while(e.scrollWidth>e.clientWidth&&f>f0*.45&&n++<60){f-=.5;e.style.fontSize=f+'px'}});
 cf.querySelectorAll('.pn .sig').forEach(e=>{const p=e.parentElement,max=p.clientWidth*.62;if(!max)return;const f0=e._f0||(e._f0=parseFloat(getComputedStyle(e).fontSize));let f=parseFloat(getComputedStyle(e).fontSize),n=0;while(e.offsetWidth>max&&f>f0*.5&&n++<40){f-=.5;e.style.fontSize=f+'px'}})}
const fitLater=cf=>{requestAnimationFrame(()=>fitCard(cf));document.fonts&&document.fonts.ready.then(()=>fitCard(cf))};
new MutationObserver(ms=>ms.forEach(m=>m.addedNodes.forEach(el=>{if(el.nodeType!==1)return;(el.matches('.cf')?[el]:[...el.querySelectorAll('.cf')]).forEach(fitLater)}))).observe(document.documentElement,{childList:true,subtree:true});
document.querySelectorAll('.cf').forEach(fitLater);F.fitCard=fitCard;
F.nfReplay=cf=>{add(cf);const v=RUN.get(cf);v.t0=performance.now();v.vis=true;go()};
F.nfPose=t=>{hold=true;document.querySelectorAll('.cf[data-nf]').forEach(cf=>{cf._c=cf._c||{};pose(cf,t)})};

/* ═══ 接管 build ═══ */
const prior=F.build,T=F.T,MS_ON=window.GUILDKIT_NF_MS!==false;      // 成员站把 GUILDKIT_NF_MS 设为 false：出勤里程碑新卡面还没定稿，先不接管
F.build=c=>{const r=build0(c);if(r&&r.html&&r.html.includes('icons/elder/'))r.html=r.html.replace(/icons\/elder\//g,'icons/elder_clean/');return r};

const IDN={E:['EPIC','史诗款'],X:['LEGEND','传说款'],L:['LIMITED','限量款'],bubble:['BUBBLE','泡泡款'],glitch:['GLITCH','故障款'],blaze:['BLAZE','炎魂款'],d1:['PLATINUM','白金'],d5:['GOLDEN','黄金'],d10:['SOVEREIGN','至尊'],d20:['IMPERIAL','帝王']};
const IDT={E:[2,'E'],X:[3,'X'],L:[0,'L'],bubble:[2,'E'],glitch:[2,'E'],blaze:[3,'X'],d1:[2,'E'],d5:[3,'X'],d10:[1,'R'],d20:[1,'R']};      // 至尊不再用限量卡的彩虹框，自带金框（new-faces.css .s-d10）      // 新款套用现有档位的卡框：[档位 t, 稀有度/特效]
/* 至尊（d10）额外图层：顶光、旋转光芒、月桂环、十字星芒、上升金色火星 */
const ZLAUREL=(()=>{let l='';for(let i=0;i<9;i++){const t=i/8,a=200-t*150,r=78,x=100+r*Math.cos(a*Math.PI/180),y=78+r*Math.sin(a*Math.PI/180)*.92,rot=a+90+(i%2?28:-28);
 l+=`<ellipse cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" rx="9" ry="3.6" transform="rotate(${rot.toFixed(0)} ${x.toFixed(1)} ${y.toFixed(1)})"/>`}
 return `<svg viewBox="0 0 200 160" width="200" height="160"><defs><linearGradient id="zlg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff3c4"/><stop offset=".5" stop-color="#e9b949"/><stop offset="1" stop-color="#8a5a0e"/></linearGradient></defs>
 <g fill="url(#zlg)" stroke="#5a3a08" stroke-width=".6"><path d="M100 150 C 40 140, 18 96, 28 40" fill="none" stroke="url(#zlg)" stroke-width="2"/>${l}</g>
 <g fill="url(#zlg)" stroke="#5a3a08" stroke-width=".6" transform="translate(200 0) scale(-1 1)"><path d="M100 150 C 40 140, 18 96, 28 40" fill="none" stroke="url(#zlg)" stroke-width="2"/>${l}</g></svg>`})();
const ZEXTRA='<div class="ab zbeam"></div><div class="ab zrays"></div><div class="ab zlaur">'+ZLAUREL+'</div><i class="ab zfl f1"></i><i class="ab zfl f2"></i>'+'<i class="ab zemb"></i>'.repeat(10);
function idFace(d){const st=IDN[d.style]?d.style:'E',[en,zh]=IDN[st],nm=String(d.name||'⟦guild_en⟧'),L=nm.length,fs=L>15?12:L>13?14:L>11?16:L>9?18:21,ss=L>15?9:L>12?10:11;
 const day=d.at?new Date(d.at*1000+8*3600e3).toISOString().slice(5,10).replace('-','.'):'';
 return `<div class="cf nf idc s-${st}${st==='d20'?' s-d10':''}"><div class="in">
 <div class="ab iac"></div><div class="ab igr"></div><div class="ab ich">ID</div>
 <div class="ab ist s1"></div><div class="ab ist s2"></div><div class="ab ist s3"></div>${st==='d10'||st==='d20'?ZEXTRA:''}
 <div class="ab ipl">${st==='d10'||st==='d20'?`<i class="zrun"></i><i class="zrun r2"></i><i class="zcrn"></i><span class="zw"><b style="font-size:${Math.min(30,Math.round(fs*1.5))}px">${esc(nm)}</b><i class="zpen"></i></span>`:`<b style="font-size:${fs}px">${st==='bubble'&&window.GUILDKIT_BUB?window.GUILDKIT_BUB(nm):esc(nm)}</b>`}</div>
 <div class="ab ilb"><span>${en}!</span><span>${zh} · ${/^d\d/.test(st)?'DONOR':(d.source==='legacy'?'KEPT':'S35')+(day?' · '+day:'')}</span></div></div>${SKIN}</div>`}

const SVT={R:1,E:1,X:1,L:0};      // 紫/红档卡框自带彩虹镭射，会盖住金属质感：100K–1M 都用素框，只有 10M 大奖用限量幻彩框
function svFace(d,r){const amt=+d.amount||0,lab=d.label||(amt>=1e6?amt/1e6+'M':amt/1e3+'K'),day=d.at?new Date(d.at*1000+8*3600e3).toISOString().slice(5,10).replace('-','.'):'';
 return `<div class="cf nf svc v-${r}"><div class="in">
 <div class="ab sv-bg"></div><div class="ab sv-guil"></div><div class="ab sv-rays"></div>
 <div class="ab sv-top"><span>⟦guild_en⟧ MINT</span><span>${r==='L'?'JACKPOT':'SILVER'}</span></div>
 <div class="ab sv-coin"><div class="sv-rim"></div><div class="sv-face"><i>⟦coin⟧</i><b>${esc(lab)}</b><em>⟦guild_en⟧</em></div><div class="sv-shine"></div></div>
 <div class="ab sv-amt">+${amt.toLocaleString('en-US')}</div>
 <div class="ab sv-lb"><span>银币卡</span><span>已入账${day?' · '+day:''}</span></div></div>${SKIN}</div>`}
const build0=c=>{const k=c&&c.kind,d=(c&&c.data)||{},f=d.face||{};
 if(k==='silver'){const r=c.rarity in SVT?c.rarity:'R';return {t:SVT[r],r,fx:r==='L'?'L':'N',html:svFace(d,r),title:'银币卡 · '+(d.label||''),count:1,dup:false}}
 if(k==='idstyle'){const st=d.style||c.rarity,[t,r]=IDT[st]||IDT.E;return {t,r,fx:r,html:idFace(d),title:F.title(c),count:1,dup:false}}
 if(k==='veteran'&&d.since&&window.GUILDKIT_TAG&&window.GUILDKIT_TAG.usable()){window.GUILDKIT_TAG.fallback=x=>prior({kind:'veteran',rarity:'X',data:x}).html;      
  return {...prior(c),html:`<div class="cf nf vt3"><div class="in"><guildkit-tag d="${esc(JSON.stringify({name:String(d.name||''),since:d.since,at:d.at||0}))}"></guildkit-tag></div></div>`}}
 if(k==='kill_milestone'){const n=+d.tier||0,t=n>=500?3:n>=200?2:1;return {t,r:c.rarity,fx:c.rarity,html:ksFace(d),title:F.title(c),count:c.count||1,dup:false}}
 if(k==='attendance'&&MS_ON){const {n,html}=msFace(d),t=n>=500?3:n>=100?2:1;return {t,r:c.rarity,fx:c.rarity,html,title:F.title(c),count:c.count||1,dup:false}}
 if(k==='limited'&&f.type==='s25')return {t:0,r:'L',fx:'L',html:s25Face(f,d.serial||1,d.total||100),title:T('S25 赛季纪念','S25 賽季紀念','S25 Season Legacy','ที่ระลึกซีซัน S25','S25 시즌 기념','Kỷ niệm mùa S25'),count:c.count||1,dup:false};
 if(k==='limited'&&(f.type==='killking'||f.type==='attking')){const b=prior(c);return {...b,t:0,html:f.type==='killking'?kkFace(f,d.serial||1,d.total||20):mzFace(f,true,d.serial||1,d.total||20)}}
 if(k==='limited'&&f.type==='role')return {t:0,r:'L',fx:'L',html:roleFace(f,d.serial||1,d.total||20),title:String(f.sig||'Signature'),count:c.count||1,dup:false};
 if(k==='limited'&&f.type==='sweapon')return {t:0,r:'L',fx:'L',html:swFace(f,d.serial||1,d.total||10),title:`S${f.season||35} `+T('限定武器','限定武器','Limited Weapon','อาวุธลิมิเต็ด','한정 무기','Vũ khí giới hạn'),count:c.count||1,dup:false};
 if(k==='limited'&&f.type==='free_loot')return {t:0,r:'L',fx:'L',html:faceC({serial:d.serial||1,name:f.name||d.name||'',used:f.used||''}),title:'Free Loot · S35',count:c.count||1,dup:false};
 if(k==='war_mount'){const b=prior(c);let h=b.html.replace(/(<div class="wh"><span class="wtg">[^<]*<\/span><span)>/,'$1 class="wx-at"><em>REACHED</em> ');
  h=h.replace('<small>BATTLES</small>','<small>TOTAL BATTLES</small>').replace('<small>First</small>','<small>First battle</small>');return {...b,html:h}}
 if(k==='weapon_kill'||k==='weapon_rank'){      // 2026-12-17：写明是累计——右上角是达到这一档的日期，大数字是累计，First 是第一杀/第一场；图标换成补过右下角空槽的那套
  const b=prior(c),rank=k==='weapon_rank';let h=b.html.replace(/icons\/elder\//g,'icons/elder_clean/');
  h=h.replace(/(<div class="wh"><span class="wtg">[^<]*<\/span><span)>/,'$1 class="wx-at"><em>REACHED</em> ');
  h=h.replace(rank?'<small>BATTLES</small>':'<small>KILLS</small>',rank?'<small>TOTAL BATTLES</small>':'<small>TOTAL KILLS</small>');
  h=h.replace('<small>First</small>',rank?'<small>First battle</small>':'<small>First kill</small>');
  return {...b,html:h}}
 if(k==='first'&&d.what==='kill'){      // 首杀卡（2026-12-17 改）：大名字是击杀者（卡主），被杀者放到下面一行 SLAIN
  const b=prior(c),killer=String(d.origin_name||d.name||'').trim(),vic=esc(String(d.victim||''));let h=b.html;
  if(!killer)return b;
  h=h.replace(/<h4>[\s\S]*?<\/h4>/,`<h4 class="own-n${killer.length>15?' l3':killer.length>11?' l2':''}">${esc(killer)}</h4><div class="fkline"><span class="fkv">SLAIN</span><b>${vic||'—'}</b></div>`);
  h=h.replace(/<div><small>IP<\/small>/,'<div><small>Foe IP</small>').replace(/<div><small>Date<\/small><b>[^<]*<\/b><\/div>/,'')
   .replace('<div><small>Fame</small>',`<div><small>Guild</small><b class="fkg${String(d.victim_guild||'').length>15?' l3':String(d.victim_guild||'').length>13?' l2':String(d.victim_guild||'').length>9?' l1':''}">${esc(d.victim_guild||'—')}</b></div><div><small>Fame</small>`).replace('<div class="stats">','<div class="stats fk3">');
  return {...b,html:h}}
 if(k==='hunter'){      // 猎手卡（2026-12-17 改）：大名字是猎手（卡主），被追杀的人放到下面一行 TARGET，对方公会放进数据栏
  const b=prior(c),own=String(d.origin_name||d.name||'').trim();let h=b.html;
  h=h.replace(/<div class="cat">HUNTER · [^<]*<\/div>/,'<div class="cat">HUNTER</div>');
  if(own)h=h.replace(/<h4>([\s\S]*?)<\/h4>/,(m,x)=>`<h4 class="own-n${own.length>15?' l3':own.length>11?' l2':''}">${esc(own)}</h4><div class="fkline"><span class="fkv">TARGET</span><b>${x}</b></div>`);
  h=h.replace(/<div><small>Hunts<\/small><b>[^<]*<\/b><\/div>/,`<div><small>Guild</small><b>${esc(d.guild||'—')}</b></div>`);
  return {...b,html:h}}
 if(['battle','mass','season','best','streak'].includes(k)||(k==='first'&&d.what!=='kill')){   // 个人卡进了公共卡池，别人抽到要知道是谁的：分类行后面带上卡主
  const b=prior(c),own=String(d.origin_name||'').trim();if(!own)return b;
  // 2026-12-17：卡主名字做大标题；原标题（3 BATTLES / BEST NIGHT / DAY ONE…）并进分类行
  let h=b.html,sub='';
  if(k==='mass'){      // MASS 卡：场次名是“MASS · 12-12 23:30 · 第一场”这种长串，旗子和数据栏放不下。拆成时间和场次
   const raw=String(d.label||''),tm=(raw.match(/\b\d{1,2}:\d{2}\b/)||[''])[0];
   let rest=raw.replace(/^\s*MASS\s*[·•\-:]?\s*/i,'').replace(/\b\d{1,2}[-/.]\d{1,2}\b/,'').replace(tm,'').replace(/^[\s·•\-]+|[\s·•\-]+$/g,'').replace(/\s*[·•]\s*[·•]\s*/g,' · ');
   const flag=rest||tm;
   h=h.replace(/<em>[^<]*<\/em>/,`<em class="ms">${esc(flag)}</em>`);
   h=h.replace(/<div><small>Squad<\/small><b>[^<]*<\/b><\/div>/,`<div><small>${rest?'Squad':'Time'}</small><b>${esc(rest||tm||'—')}</b></div>`);
   if(rest&&tm)h=h.replace(/<div><small>Date<\/small><b>([^<]*)<\/b><\/div>/,(m,x)=>`<div><small>Date</small><b>${x} ${esc(tm)}</b></div>`)}
  h=h.replace(/<h4>([\s\S]*?)<\/h4>/,(m,x)=>{sub=x;return `<h4 class="own-n${own.length>15?' l3':own.length>11?' l2':''}">${esc(own)}</h4>`});
  h=h.replace(/<div class="cat">([^<]*)<\/div>/,(m,x)=>`<div class="cat own">${x.replace(' · ZVZ','')}${sub?' · <b>'+sub+'</b>':''}</div>`);
  return {...b,html:h}}
 return prior(c)};
})();
/* >>> 老兵军牌（_blindbox_design/vet2/tag3d.js 生成，勿手改） */
/* 2024 老兵卡 · 立体军牌。文字先烘成法线/高度/材质两张图，牌子本身（厚度、卷边、穿孔、吊环、珠链）在着色器里做光线步进，是真的 3D。
   GUILDKIT_TAG.make(data) → {ms, draw(canvas,{yaw,pitch,roll,yaw2,pitch2,roll2,lx,ly})}；GUILDKIT_TAG.swing() 是挂链摆动的弹簧，step(dt,x,y) 返回 draw 用的姿态 */
(function(){'use strict';
const W=654,H=948,TW=636,TH=960,N=TW*TH;
const rng=s=>{let a=2166136261;for(const c of String(s))a=Math.imul(a^c.charCodeAt(0),16777619);return()=>{a=a+0x6D2B79F5|0;let t=Math.imul(a^a>>>15,1|a);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296}};
const cvs=document.createElement('canvas');cvs.width=TW;cvs.height=TH;const X=cvs.getContext('2d',{willReadFrequently:true});
function mask(fn){X.setTransform(1,0,0,1,0,0);X.globalCompositeOperation='source-over';X.globalAlpha=1;X.clearRect(0,0,TW,TH);X.fillStyle=X.strokeStyle='#fff';X.lineJoin='round';fn(X);const d=X.getImageData(0,0,TW,TH).data,o=new Float32Array(N);for(let i=0,k=3;i<N;i++,k+=4)o[i]=d[k]/255;return o}
function blur(f,r){let a=f;const k=1/(2*r+1);for(let p=0;p<2;p++){const b=new Float32Array(N),c=new Float32Array(N);for(let y=0;y<TH;y++){const o=y*TW;let s=a[o]*(r+1);for(let i=0;i<r;i++)s+=a[o+i];for(let x=0;x<TW;x++){s+=a[o+(x+r<TW?x+r:TW-1)];b[o+x]=s*k;s-=a[o+(x>r?x-r:0)]}}
 for(let x=0;x<TW;x++){let s=b[x]*(r+1);for(let i=0;i<r;i++)s+=b[x+i*TW];for(let y=0;y<TH;y++){s+=b[x+(y+r<TH?y+r:TH-1)*TW];c[x+y*TW]=s*k;s-=b[x+(y>r?y-r:0)*TW]}}a=c}return a}
function text(x,s,cx,y,px,o={}){const F=v=>x.font=v+'px '+(window.GUILDKIT_TAG_FONT||'Barlow');F(px);x.letterSpacing=(o.ls||0)+'px';const w=x.measureText(s).width;if(o.max&&w>o.max){const k=o.max/w;px*=k;F(px);x.letterSpacing=(o.ls||0)*k+'px'}x.save();x.translate(cx,y);x.transform(1,0,o.it?0:.21,1,0,0);x.textAlign=o.al||'center';x.fillText(s,0,0);x.restore();x.letterSpacing='0px'}
/* 分段生成：每段之间可以让出主线程，手机上不会卡住页面 */
function*bake(d){const r=rng(d.name+'tag'),t0=Date.parse(d.since+'T00:00:00+08:00'),days=Math.max(1,Math.floor(((d.at||Date.now()/1000)*1000-t0)/864e5)),since=d.since.replace(/-/g,'.');
 const panel=x=>{x.beginPath();x.roundRect(66,146,TW-132,226,20)};
 const P=mask(x=>{panel(x);x.fill()}),PR=mask(x=>{panel(x);x.lineWidth=11;x.stroke()}),Y=mask(x=>text(x,'2024',TW/2-4,342,236,{max:456,it:1}));
 yield;const K=mask(x=>{text(x,d.name,TW/2,484,112,{max:486});text(x,'ENLISTED',82,566,31,{ls:6,al:'left'});text(x,since,82,622,60,{ls:3,al:'left'});text(x,'SERVED',82,692,31,{ls:6,al:'left'});text(x,days+' DAYS',82,748,60,{ls:3,al:'left',max:270});text(x,'OLD GUARD',TW/2,850,34,{ls:16})});
 const bx=x=>{x.beginPath();x.moveTo(398,676);x.lineTo(566,676);x.lineTo(548,752);x.lineTo(380,752);x.closePath()},G=mask(x=>text(x,'⟦guild_en⟧',470,738,70,{max:140,it:1})),BX=mask(x=>{bx(x);x.fill()}),BR=mask(x=>{bx(x);x.lineWidth=7;x.stroke()}),LN=mask(x=>{x.fillRect(82,511,TW-164,6)});
 yield;const S=mask(x=>{for(let k=0;k<120;k++){x.globalAlpha=.10+r()*r()*.8;x.lineWidth=.6+r()*1.1;const a=r()*TW,b=r()*TH,g=r()*7,l=14+r()*r()*200;x.beginPath();x.moveTo(a,b);x.quadraticCurveTo(a+Math.cos(g)*l*.5+r()*9,b+Math.sin(g)*l*.5,a+Math.cos(g)*l,b+Math.sin(g)*l);x.stroke()}});
 yield;const h=new Float32Array(N),g=new Float32Array(N),add=(r,f)=>{for(let i=0;i<N;i++)g[i]=f(i);const o=blur(g,r);for(let i=0;i<N;i++)h[i]+=o[i]};   // 模糊是线性的：半径相同的先加起来再模糊一次
 add(1,i=>G[i]*5-BX[i]*3-K[i]*4.2);yield;add(2,i=>Y[i]*9-P[i]*5+LN[i]*3+BR[i]*4);yield;add(3,i=>PR[i]*8);yield;add(5,i=>Y[i]*5);yield;for(let i=0;i<N;i++)h[i]-=S[i]*.55;
 const big=blur(h,7);yield;const A=new Uint8Array(N*4),B=new Uint8Array(N*4),b=v=>v<0?0:v>1?255:v*255+.5;
 for(let y=0,i=0;y<TH;y++)for(let x=0;x<TW;x++,i++){const gx=((x?h[i-1]:h[i])-(x<TW-1?h[i+1]:h[i]))*.42,gy=((y<TH-1?h[i+TW]:h[i])-(y?h[i-TW]:h[i]))*.42,q=1/Math.sqrt(1+gx*gx+gy*gy),k=i*4;
  A[k]=b(gx*q*.5+.5);A[k+1]=b(gy*q*.5+.5);A[k+2]=b(1-Math.max(0,big[i]-h[i])*.11);A[k+3]=b((h[i]+6)/24);
  B[k]=b(P[i]*(1-Y[i]));B[k+1]=b(Math.max(K[i],BX[i]*(1-G[i])*(1-BR[i])));B[k+2]=b(Math.max(Y[i],PR[i],LN[i]));B[k+3]=b(S[i])}
 return[A,B]}

const CH=[];{const C=(ax,ay,az,mx,my,mz,ex,ey,ez)=>{let L=0,px=ax,py=ay,pz=az,acc=0;for(let k=1;k<=400;k++){const t=k/400,u=1-t,x=u*u*ax+2*u*t*mx+t*t*ex,y=u*u*ay+2*u*t*my+t*t*ey,z=u*u*az+2*u*t*mz+t*t*ez;acc+=Math.hypot(x-px,y-py,z-pz);px=x;py=y;pz=z;if(acc>=.0365){acc-=.0365;L++;CH.push([x,y,z,L%2?.0095:.0275])}}};
 C(-.004,.822,.045,-.16,.83,.05,-.56,1.12,.03);C(-.002,.826,.045,.17,.83,.03,.62,1.10,.02)}
const NB=CH.length;
const FS=`precision highp float;varying vec2 v;uniform sampler2D A,B;uniform mat3 R1,R2;uniform vec2 lp;uniform vec4 C[${NB}];
const vec3 PV=vec3(0.,.655,.12),PW=vec3(.0,.655,-.03);const vec2 HS=vec2(.53,.80);
float hash(vec2 p){p=fract(p*vec2(123.34,456.21));p+=dot(p,p+45.32);return fract(p.x*p.y);}
float ns(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+vec2(1,1)),f.x),f.y);}
float rr(vec2 p){vec2 q=abs(p)-HS+.255;return length(max(q,0.))+min(max(q.x,q.y),0.)-.255;}
vec2 uvT(vec2 p){return vec2(p.x/HS.x*.5+.5,.5-p.y/HS.y*.5);}
float smin(float a,float b,float k){float h=max(k-abs(a-b),0.)/k;return min(a,b)-h*h*k*.25;}
float tag(vec3 q,float tx){float d=rr(q.xy),th=.017;float c=length(q.xy-vec2(0.,.70))-.050;
 float pl=max(max(d+.02,abs(q.z)-th),-c),rm=length(vec2(d+.031,q.z))-.031,gr=length(vec2(c-.012,q.z))-.021;return smin(smin(pl,rm,.016),gr,.012);}
float ring(vec3 p){p-=vec3(0.,.735,.045);float a=.62;p.xz=mat2(cos(a),-sin(a),sin(a),cos(a))*p.xz;return length(vec2(length(p.yz)-.088,p.x))-.0125;}
vec3 l1(vec3 p){vec3 q=R1*(p-PV);q.y+=.70;return q;}vec3 l2(vec3 p){vec3 q=R2*(p-PW);q.y+=.70;return q;}
vec2 map(vec3 p){float a=tag(l1(p),1.),b=tag(l2(p),0.),c=ring(p);return a<b?(a<c?vec2(a,1.):vec2(c,3.)):(b<c?vec2(b,2.):vec2(c,3.));}
float sb(float x,float a,float b,float s){return smoothstep(a-s,a+s,x)*(1.-smoothstep(b-s,b+s,x));}
/* 摄影棚：顶部大柔光箱（带分格）、左右灯条、下方红色反光 */
vec3 env(vec3 r,float ro){r.xy+=lp*vec2(.20,-.20);float s=.018+ro*.55;float up=r.y*.5+.5;vec3 e=mix(vec3(.018,.019,.024),vec3(.17,.18,.205),up*up);
 float g=mix(.80+.20*sb(fract(r.x*3.2+.5),.04,.96,.02),1.,min(1.,ro*4.));e+=vec3(2.1,2.08,2.05)*g*sb(r.y,.16,.60,s)*sb(r.x,-.62,.40,s)*(.62+.6*r.y);
 e+=vec3(1.7,1.85,2.1)*sb(r.x,.58,.78,s)*sb(r.y,-.7,.72,s);e+=vec3(1.25,1.22,1.2)*sb(r.x,-.93,-.80,s)*sb(r.y,-.6,.65,s);
 e+=vec3(.30,.31,.35)*sb(r.y,-.62,-.12,s+.12)+vec3(.42,.05,.045)*sb(r.y,-.97,-.80,s*.5+.03)*sb(r.x,-.65,.5,s+.1);return e;}
float shT(vec3 P,vec3 L,mat3 R,vec3 pv,float s){vec3 o=R*(P-pv),d=R*L;if(abs(d.z)<.05)return 1.;float t=-o.z/d.z;if(t<.012)return 1.;vec2 q=o.xy+d.xy*t;q.y+=.70;s*=min(1.,.25+t*3.);return smoothstep(-s,s,rr(q));}
vec3 shade(vec3 P,vec3 V,float id,vec3 bn){vec3 L=normalize(vec3(-.35+lp.x*.8,.75-lp.y*.7,1.15));vec3 N=bn,alb=vec3(.60,.605,.62);float ro=.16,ao=1.,me=1.,an=0.,cc=0.,shd=1.;vec3 bx=vec3(1,0,0);
 if(id<2.5){bool f=id<1.5;vec3 q=f?l1(P):l2(P);mat3 R=f?R1:R2;float d=rr(q.xy);vec3 Lw=L;vec2 u=uvT(q.xy);
  float br=ns(vec2(q.x*7.,q.y*330.))*.6+ns(vec2(q.x*19.+5.,q.y*760.))*.4,pt=ns(q.xy*5.+(f?0.:9.))*.6+ns(q.xy*17.)*.4;bx=vec3(0,1,0)*R;
  vec3 Ng=normalize(N+(br-.5)*.03);float bl=smoothstep(-.054,-.074,d);if(d<-.054&&q.z>0.){vec3 vl=R*V;vec2 pk=vl.xy/max(.3,vl.z)*.0016;if(f)for(int i=0;i<3;i++)u=uvT(q.xy+pk*(texture2D(A,u).a*24.-6.));vec4 a=texture2D(A,u),b=texture2D(B,u);if(!f){a=vec4(.5,.5,1.,.25);b=vec4(0.);}
   vec3 n=vec3(a.xy*2.-1.,0.);n.y+=(br-.5)*.10*(1.-b.b)*(1.-b.r);n.z=sqrt(max(.04,1.-dot(n.xy,n.xy)));float sl=(1.-n.z)*.42;N=normalize(mix(Ng,normalize(n)*R,bl));ao=a.b*(.62+.38*smoothstep(-.058,-.12,d));
   ro=mix(.20+pt*.13,.085+pt*.05,b.b);an=(1.-b.b)*.16;alb*=mix(.80+.16*br+.08*pt,1.12,b.b);alb*=1.-b.a*.25;ro+=b.a*.1+sl;
   float da=1.-smoothstep(.72,1.,a.b);alb*=1.-da*.55*(1.-b.r);
   if(b.r>.01){vec2 c=q.xy-vec2(0.,.37);float ray=.5+.5*sin(atan(c.y+.42,c.x)*150.);vec3 en=mix(vec3(.30,.004,.010),vec3(.62,.012,.018),ray*.55+.25*pt);alb=mix(alb,en,b.r);me=mix(1.,.62,b.r);ro=mix(ro,.24,b.r);an*=1.-b.r;cc=b.r;}
   if(b.g>.01){alb=mix(alb,vec3(.006,.006,.008),b.g);me=mix(me,0.,b.g);ro=mix(ro,.55,b.g);an*=1.-b.g;}}
  else{ro=.10+pt*.10;N=Ng;alb*=1.02;ao=.72+.28*smoothstep(.0,.03,q.z+.012);}
  if(!f){alb*=.80;shd=shT(P,L,R1,PV,.07);ao*=mix(.40,1.,smoothstep(-.06,.05,-0.+rr((l1(P)).xy)));}
 }else{ro=.09;ao=.9;}
 vec3 R=reflect(-V,N);float nv=max(.03,dot(N,V)),nl=max(0.,dot(N,L));vec3 F=mix(vec3(.045),alb,me);vec3 fr=F+(1.-F)*pow(1.-nv,5.)*.8;
 vec3 e;if(an>0.){e=env(R,ro)*.28+env(normalize(R+bx*an),ro)*.22+env(normalize(R-bx*an),ro)*.22+env(normalize(R+bx*an*2.),ro)*.14+env(normalize(R-bx*an*2.),ro)*.14;}else e=env(R,ro);
 vec3 h=normalize(L+V);float a2=ro*ro;a2*=a2;float nh=max(0.,dot(N,h)),dn=nh*nh*(a2-1.)+1.,D=min(a2/(3.14*dn*dn),18.);
 float oc=ao*mix(.42,1.,shd);vec3 o=alb*(1.-me)*(.16+nl*shd)*ao+fr*e*oc+fr*D*nl*shd*.20;
 if(cc>0.){float fc=.05+.95*pow(1.-nv,5.);vec3 G=normalize(N+vec3(0.,0.,1.)*R1*.9);o+=cc*(fc*env(reflect(-V,G),.03)*.9)*oc;}
 return o;}
void main(){vec2 p=(v-.5)*vec2(1.38,2.);p.y=-p.y;vec3 ro=vec3(0.,.02,4.4),rd=normalize(vec3(p,0.)-ro);
 float t=(ro.z-.62)/-rd.z,tm=(ro.z+.47)/-rd.z,id=0.;vec2 m;for(int i=0;i<64;i++){m=map(ro+rd*t);if(m.x<.0007){id=m.y;break;}t+=m.x*.82;if(t>tm)break;}
 vec3 o,P;float tb=1e9;vec4 bs;if(p.y>.62)for(int i=0;i<${NB};i++){vec4 s=C[i];vec3 oc=ro-s.xyz;float b=dot(oc,rd),c=dot(oc,oc)-s.w*s.w,h=b*b-c;if(h>0.){float q=-b-sqrt(h);if(q<tb){tb=q;bs=s;}}}
 if(id>0.&&t<tb){P=ro+rd*t;vec2 e=vec2(.0011,0.);float k=map(P).x;vec3 n=normalize(vec3(map(P+e.xyy).x-k,map(P+e.yxy).x-k,map(P+e.yyx).x-k));o=shade(P,-rd,id,n);}
 else if(tb<1e8){P=ro+rd*tb;o=shade(P,-rd,3.,normalize(P-bs.xyz));}
 else{float tt=(ro.z+.47)/-rd.z;P=ro+rd*tt;vec3 L=normalize(vec3(-.35+lp.x*.8,.75-lp.y*.7,1.15));vec2 g=P.xy*34.,c=floor(g),f=fract(g);float od=mod(c.x+c.y,2.);float w=od>.5?sin(3.1416*f.x):sin(3.1416*f.y),sl=od>.5?cos(3.1416*f.x):0.,sv=od>.5?0.:cos(3.1416*f.y);
  vec3 N=normalize(vec3(-sl*.55,-sv*.55,1.));float s=min(shT(P,L,R1,PV,.16),shT(P,L,R2,PW,.13));float cs=1.;if(p.y>.45)for(int i=0;i<${NB};i++){vec4 b=C[i];vec3 q=P-b.xyz;float k=-dot(q,L);cs=min(cs,smoothstep(b.w*.6,b.w*2.4,length(q+L*k)));}
  s*=mix(.5,1.,cs);float sp=exp(-1.5*dot(P.xy-vec2(-.15,.25),P.xy-vec2(-.15,.25)));vec3 h=normalize(L-rd);o=(vec3(.022,.022,.025)*(.35+.65*w)*(.35+max(0.,dot(N,L))*1.1)+vec3(.10)*pow(max(0.,dot(N,h)),26.)*w)*(.25+1.1*sp)*(.16+.84*s);}
 o*=1.-.22*dot(p*vec2(.7,.5),p*vec2(.7,.5));o=(o*(2.51*o+.03))/(o*(2.43*o+.59)+.14);o=pow(clamp(o,0.,1.),vec3(.4545));o+=(hash(v*731.)-.5)/200.;gl_FragColor=vec4(o,1.);}`;
let gl,cv,U={},prog=null,ready=false,bad=false,pext=null;
/* 着色器较大：begin 只提交编译，后台编好再 finish，页面不会卡住 */
function begin(){if(gl||bad)return !!gl;cv=document.createElement('canvas');cv.width=W;cv.height=H;gl=cv.getContext('webgl',{alpha:false,antialias:false,preserveDrawingBuffer:true});if(!gl){bad=true;return false}ready=false;prog=null;cv.addEventListener('webglcontextlost',()=>{gl=null;ready=false},{once:true});return true}
function compile(){if(prog)return;const p=prog=gl.createProgram();pext=gl.getExtension('KHR_parallel_shader_compile');for(const[k,t]of[[gl.VERTEX_SHADER,'attribute vec2 a;varying vec2 v;void main(){v=vec2(a.x*.5+.5,.5-a.y*.5);gl_Position=vec4(a,0.,1.);}'],[gl.FRAGMENT_SHADER,FS]]){const x=gl.createShader(k);gl.shaderSource(x,t);gl.compileShader(x);gl.attachShader(p,x)}gl.linkProgram(p)}
function finish(){if(ready)return true;const p=prog;if(!gl.getProgramParameter(p,gl.LINK_STATUS)){if(gl.isContextLost()){gl=null;return false}console.warn('⟦guild_en⟧ tag:',gl.getProgramInfoLog(p),gl.getAttachedShaders(p).map(x=>gl.getShaderInfoLog(x)).join(' '));bad=true;gl=null;return false}
 gl.useProgram(p);gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer());gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,3,-1,-1,3]),gl.STATIC_DRAW);const l=gl.getAttribLocation(p,'a');gl.enableVertexAttribArray(l);gl.vertexAttribPointer(l,2,gl.FLOAT,false,0,0);for(const k of['A','B','R1','R2','lp','C'])U[k]=gl.getUniformLocation(p,k);gl.uniform1i(U.A,0);gl.uniform1i(U.B,1);gl.uniform4fv(U.C,new Float32Array(CH.flat()));return ready=true}
const ok=()=>{if(!begin())return false;compile();return finish()};
async function okAsync(){if(!begin())return false;compile();for(let i=0;i<600&&gl&&pext&&!gl.getProgramParameter(prog,pext.COMPLETION_STATUS_KHR);i++)await new Promise(f=>setTimeout(f,16));return gl?finish():false}
function tex(a){const t=gl.createTexture();gl.bindTexture(gl.TEXTURE_2D,t);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,TW,TH,0,gl.RGBA,gl.UNSIGNED_BYTE,a);for(const[k,x]of[[10241,9729],[10240,9729],[10242,33071],[10243,33071]])gl.texParameteri(gl.TEXTURE_2D,k,x);return t}
/* 世界→牌子局部：Ry·Rx·Rz（先在牌面内转，再俯仰偏转，两块牌才始终平行） 的转置，按列存 */
function mat(yaw,pitch,roll){const a=Math.cos(yaw),b=Math.sin(yaw),c=Math.cos(pitch),d=Math.sin(pitch),e=Math.cos(roll),f=Math.sin(roll);
 const M=[[a*e+b*d*f,b*d*e-a*f,b*c],[c*f,c*e,-d],[a*d*f-b*e,b*f+a*d*e,a*c]];return new Float32Array([M[0][0],M[0][1],M[0][2],M[1][0],M[1][1],M[1][2],M[2][0],M[2][1],M[2][2]])}
let Q=1;function quality(q){Q=q;const w=Math.round(W*q),h=Math.round(H*q);if(!ok())return;if(cv.width!==w){cv.width=w;cv.height=h;gl.viewport(0,0,w,h)}}
function model(tx,ms){const T=tx.map(tex),own=gl;return{ms,get dead(){return own!==gl||gl.isContextLost()},draw(out,s={}){if(this.dead)return false;T.forEach((x,i)=>{gl.activeTexture(33984+i);gl.bindTexture(gl.TEXTURE_2D,x)});gl.uniformMatrix3fv(U.R1,false,mat(s.yaw??.20,s.pitch??-.05,s.roll??.055));{const y=s.yaw??.20,p=s.pitch??-.05,c=(v,m)=>Math.max(-m,Math.min(m,v));gl.uniformMatrix3fv(U.R2,false,mat(y+c((s.yaw2??y)-y,.07),p+c((s.pitch2??p)-p,.035),s.roll2??-.13))}gl.uniform2f(U.lp,s.lx||0,s.ly||0);gl.drawArrays(4,0,3);const o2=out.getContext('2d');o2.imageSmoothingQuality='high';o2.drawImage(cv,0,0,out.width,out.height);return true},free(){if(own===gl)T.forEach(x=>gl.deleteTexture(x))},gl:()=>gl}}
function make(data){if(!ok())return null;const t0=performance.now(),g=bake(data);let r;do r=g.next();while(!r.done);return model(r.value,Math.round(performance.now()-t0))}
let line=Promise.resolve();
function makeAsync(data){return line=line.catch(()=>{}).then(async()=>{if(begin())compile();const g=bake(data);let r,ms=0;for(;;){const t=performance.now();r=g.next();ms+=performance.now()-t;if(r.done)break;await new Promise(f=>setTimeout(f,0))}return await okAsync()?model(r.value,Math.round(ms)):null})}
/* 挂链摆动：前牌跟手，后牌慢半拍 */
function swing(){const s={yaw:.20,pitch:-.05,roll:.055,yaw2:.05,pitch2:0,roll2:-.13,lx:0,ly:0},V={},sp=(k,to,w,z,dt)=>{V[k]=(V[k]||0)+((to-s[k])*w*w-2*z*w*(V[k]||0))*dt;s[k]+=V[k]*dt};
 return{s,kick(v){V.yaw=(V.yaw||0)+v;V.roll=(V.roll||0)+v*.18;V.yaw2=(V.yaw2||0)+v*.6;V.roll2=(V.roll2||0)-v*.12},step(dt,x,y){for(let n=Math.max(1,Math.ceil(dt/.008)),d=Math.min(dt,.05)/n;n--;){sp('yaw',x*.62,7,.28,d);sp('pitch',y*.20,8,.4,d);sp('roll',.055-x*.05,5,.18,d);sp('yaw2',x*.40-.03,5.2,.22,d);sp('pitch2',Math.max(-.02,y*.12),6,.4,d);sp('roll2',-.13-x*.07,4.2,.16,d);sp('lx',x*.6,6,1,d);sp('ly',y*.6,6,1,d)}return s}}}
window.GUILDKIT_TAG={make,makeAsync,ok,usable:begin,fallback:null,swing,quality,W,H};
/* <guildkit-tag d='{"name","since","at"}'>：缩略图画一张静态图；点开的大卡才实时渲染、跟手转动，慢设备自动降清晰度，再慢就停成静态 */
const posters=new Map();let liveEl=null;
class Tag extends HTMLElement{
 connectedCallback(){if(!this.c){this.c=document.createElement('canvas');this.append(this.c);try{this.d=JSON.parse(this.getAttribute('d'))}catch(e){return}}
  const thumb=!!this.closest('.cp-thumb'),k=JSON.stringify(this.d),p=posters.get(k),c=this.c;if(!c.dataset.on||!thumb){c.width=thumb?436:W;c.height=thumb?632:H;if(p)c.getContext('2d').drawImage(p,0,0,c.width,c.height)}
  if(thumb&&(p||this.busy)){if(p)c.dataset.on='1';return}
  this.busy=true;(document.fonts?document.fonts.load('40px '+(window.GUILDKIT_TAG_FONT||'Barlow')).catch(()=>{}):Promise.resolve()).then(()=>this.isConnected?makeAsync(this.d):null).then(m=>{this.busy=false;if(!m){const f=GUILDKIT_TAG.fallback,b=this.closest('.vt3');if(bad&&f&&b)b.outerHTML=f(this.d);return}
   if(!posters.has(k)){const o=document.createElement('canvas');o.width=436;o.height=632;quality(1);m.draw(o);posters.set(k,o);if(posters.size>40)posters.delete(posters.keys().next().value)}
   if(!this.isConnected){m.free();return}if(thumb){c.getContext('2d').drawImage(posters.get(k),0,0,c.width,c.height);c.dataset.on='1';m.free();return}this.live(m)}).catch(e=>{this.busy=false;console.error(e)})}
 disconnectedCallback(){this.stop&&this.stop()}
 live(m){this.stop&&this.stop();if(liveEl&&liveEl!==this&&liveEl.stop)liveEl.stop();liveEl=this;const c=this.c,fine=matchMedia('(hover:hover)').matches,S=swing();let q=fine?1.5:1,x=.3,y=-.1,till=0,l=0,raf=0,slow=0,n=0,t0=0;
  if(matchMedia('(prefers-reduced-motion: reduce)').matches){quality(q);m.draw(c);m.free();return}
  const mv=e=>{const b=this.getBoundingClientRect();if(!b.width)return;const i=(e.clientX-b.left)/b.width*2-1,j=(e.clientY-b.top)/b.height*2-1;if(Math.abs(i)>1.6||Math.abs(j)>1.4)return;x=Math.max(-1,Math.min(1,i));y=Math.max(-1,Math.min(1,j));till=performance.now()+1500},ck=()=>S.kick(x<0?-4:4);
  addEventListener('pointermove',mv,{passive:true});this.addEventListener('click',ck);S.kick(3);
  this.stop=()=>{cancelAnimationFrame(raf);removeEventListener('pointermove',mv);this.removeEventListener('click',ck);m.free();this.stop=null;if(liveEl===this)liveEl=null};
  const f=now=>{raf=requestAnimationFrame(f);const gap=l?now-l:16;l=now;if(document.hidden)return;t0=t0||now;const t=(now-t0)/1000;if(now>till){x=Math.sin(t*.8+.6)*.55;y=Math.sin(t*.53)*.3}
   if(gap<400&&++n>12){slow=slow*.93+gap*.07;if(slow>30&&n>40){if(q>.6){q*=.72;n=13;slow=16}else if(slow>60){this.stop();return}}}
   quality(q);if(!m.draw(c,S.step(Math.min(.05,gap/1000),x,y))){this.stop();makeAsync(this.d).then(k=>k&&(this.isConnected?this.live(k):k.free()))}};raf=requestAnimationFrame(f)}}
if(window.customElements&&!customElements.get('guildkit-tag'))customElements.define('guildkit-tag',Tag);
})();
/* <<< 老兵军牌 */
