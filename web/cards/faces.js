/* ⟦guild⟧卡牌：把成员站 /api/cards 的每张卡变成全息卡面（设计稿 _blindbox_design/卡面设计.html、击杀卡面设计.html）。
   GUILDKIT_FACES.build(card) → {r:卡框档(N/R/E/X), fx:翻卡特效档(N/R/E/X/L), img, html, title}
   GUILDKIT_FACES.mount(host, built) 卡册里的 3D 卡（跟指针倾斜反光）；killDetail / battleDetail 是点开后的详情。 */
(function(){
const H=window.GUILDKIT_HOLO;
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const M=n=>(n=Number(n)||0)>=1e6?(n/1e6).toFixed(n>=1e8?0:n>=1e7?1:2)+'M':n>=1e3?Math.round(n/1e3)+'K':String(n);
const p2=n=>String(n).padStart(2,'0');
const md=v=>{if(!v)return '—';const t=typeof v==='number'?new Date(v*1000+8*3600e3):new Date(Date.parse(String(v).length<=10?v+'T00:00:00Z':v)+(String(v).length<=10?0:8*3600e3));return isNaN(t)?'—':`${p2(t.getUTCMonth()+1)}.${p2(t.getUTCDate())}`};
const bjt=at=>{const d=new Date(at*1000+8*3600e3);return `${d.getUTCFullYear()}-${p2(d.getUTCMonth()+1)}-${p2(d.getUTCDate())} ${p2(d.getUTCHours())}:${p2(d.getUTCMinutes())}`};
const RN={N:'COMMON',R:'RARE',E:'EPIC',X:'SECRET'};
const remote=(t,s=64)=>t?`https://render.albiononline.com/v1/item/${encodeURIComponent(t)}.png?size=${s}`:'';
const wname=t=>(t||'').replace(/^T\d_/,'').replace(/@\d$/,'').replace(/^(2H|MAIN|OFF)_/,'').replace(/(GLACIAL|ARCANE|FIRE|FROST|HOLY|NATURE|CURSED|SHAPESHIFTER)(STAFF)/,'$1_$2').split('_').filter(Boolean).map(w=>w[0]+w.slice(1).toLowerCase()).join(' ');

/* 卡框：holo-card 的金属、蚀刻、扫光、护角、铭牌、星闪 */
function frame(r,inner,{neg=false,plate='⟦guild_en⟧'}={}){
 const parts=Array.from({length:9},(_,k)=>`<b style="left:${8+k*10.5}%;--d:${3+((k*7)%5)*.5}s;--dl:${-k*.47}s;--dx:${(k%2?1:-1)*(6+k*2)}px"></b>`).join('');
 return `<div class="cf kc c-${r}${neg?' neg':''}" style="--n:3"><div class="pn">${inner}</div>
  <div class="etch"></div><div class="sw a"></div><div class="sw b"></div><div class="rim"></div>
  <i class="gd tl"></i><i class="gd tr"></i><i class="gd bl"></i><i class="gd br"></i>
  <div class="plate"><span>${esc(plate)}</span><i>35</i><span>ALBION</span></div>
  <div class="star"></div><div class="star s2"></div><div class="pt">${parts}</div></div>`}
const top=(r,right)=>`<div class="top"><span class="tag">${RN[r]}</span><span class="r">${right}</span></div>`;
const stats=a=>`<div class="stats">${a.map(([k,v])=>`<div><small>${k}</small><b>${v}</b></div>`).join('')}</div>`;
const heroImg=t=>`<div class="cfh">${H.img(t)}`;
const KT=[10,15,20,30,50],MS=[100,200,500,1000];

/* ═══ 定稿卡面（_blindbox_design/卡面三档方案.html）：三档 普通银 t-1 / 紫 t-2 / 红镭射 t-3，限量 t-0 ═══ */
const TIER={1:['COMMON','R','N'],2:['EPIC','E','E'],3:['LEGEND','X','X']};
const ymd=v=>{const x=md(v);if(x==='—')return x;const t=typeof v==='number'?new Date(v*1000+8*3600e3):new Date(Date.parse(String(v).length<=10?v+'T00:00:00Z':v)+(String(v).length<=10?0:8*3600e3));return t.getUTCFullYear()+'.'+x};
const hm=v=>{const t=Date.parse(v||'');if(isNaN(t))return '—';const d=new Date(t+8*3600e3);return p2(d.getUTCHours())+':'+p2(d.getUTCMinutes())};
const IC=(t,s=64)=>t?`https://render.albiononline.com/v1/item/${encodeURIComponent(t)}.png?size=${s}`:'';
const wimg=t=>t?`<img src="${IC(t)}" alt="" loading="lazy">`:'';
const WN=t=>wname(t).toUpperCase();
const FX=`<div class="etch"></div><div class="sw a"></div><div class="sw b"></div><div class="rim"></div><i class="gd tl"></i><i class="gd tr"></i><i class="gd bl"></i><i class="gd br"></i>`;
const PARTS=Array.from({length:9},(_,k)=>`<b style="left:${8+k*10.5}%;--d:${3+((k*7)%5)*.5}s;--dl:${-k*.47}s;--dx:${(k%2?1:-1)*(6+k*2)}px"></b>`).join('');
const deco=(plate='⟦guild_en⟧')=>`${FX}<div class="plate"><span>${plate}</span><i>35</i><span>ALBION</span></div><div class="star"></div><div class="star s2"></div><div class="pt">${PARTS}</div>`;
const stl=a=>`<div class="stats">${a.map(([k,v])=>`<div><small>${k}</small><b>${v}</b></div>`).join('')}</div>`;
const shell=(t,cls,right,inner,cat,title,st)=>`<div class="cf rc ${cls} c-${TIER[t][1]}" style="--n:${st.length}"><div class="pn">
 <div class="top"><span class="tag">${TIER[t][0]}</span><span>${right}</span></div>${inner}<div class="cat">${cat}</div><h4>${title}</h4>${stl(st)}</div>${deco()}</div>`;
const RT={N:1,R:2,E:2,X:3};

/* 战绩卡 */
const REC={
 battle(t,d){const k=d.kills??0,dd=d.deaths??0,day=md(d.day||d.started);     /* 按天的战报卡（有 day）：当天所有战斗合计；老卡（单场）照旧 */
  if(d.day)return shell(t,'rb',day,`<div class="cfh"><div class="sb"><div class="k"><b>${k}</b><small>KILLS</small></div><i>:</i><div class="d"><b>${dd}</b><small>DEATHS</small></div></div><div class="kd"><span style="width:${(k/Math.max(1,k+dd)*100).toFixed(0)}%"></span></div></div>`,
   'DAILY REPORT · ZVZ',(d.battles||1)+((d.battles||1)>1?' BATTLES':' BATTLE'),[['Fame',M(d.fame)],['K/D',(k/Math.max(1,dd)).toFixed(1)],['Avg K',(k/Math.max(1,d.battles||1)).toFixed(1)]]);
  return shell(t,'rb',day,`<div class="cfh"><div class="sb"><div class="k"><b>${k}</b><small>KILLS</small></div><i>:</i><div class="d"><b>${dd}</b><small>DEATHS</small></div></div><div class="kd"><span style="width:${(k/Math.max(1,k+dd)*100).toFixed(0)}%"></span></div></div>`,
   'BATTLE REPORT','ZVZ · '+day,[['Fame',M(d.fame)],['K/D',(k/Math.max(1,dd)).toFixed(1)],['Start',hm(d.started)]])},
 mass(t,d){const day=md(d.day),n=d.n||0,no=n?'#'+String(n).padStart(3,'0'):'—';
  return shell(t,'mb',n?'No.'+n:day,`<div class="cfh"><div class="sp a"></div><div class="sp b"></div><div class="pole"></div><div class="tassel" style="left:46px"></div><div class="tassel" style="right:46px"></div><div class="flag"><small>MASS</small><b>${day}</b><em>${esc(d.label||'')}</em><i>${'✦'.repeat(t)}</i></div><div class="stitch"></div></div>`,
   'MASS LOG',n?'RALLY · No.'+n:'RALLY · '+day,[['Date',day],['Squad',esc(d.label||'—')],['Rally',no]])},
 season(t,d){return shell(t,'ss','S35',`<div class="cfh"><div class="rays"></div><div class="badge"><small class="a">SEASON</small><b>35</b><small class="b">${'★'.repeat(t)}</small></div></div>`,
   'SEASON CARD','SEASON 35',[['Battles',d.battles??'—'],['Masses',d.masses??'—']])},
 best(t,d){const night=(d.night&&d.night.length?d.night:[d.fame||0]),mx=Math.max(1,...night),top=night.indexOf(Math.max(...night));
  return shell(t,'pb',md(d.started),`<div class="cfh"><div class="big"><b>${M(d.fame)}</b><small>KILL FAME · ONE BATTLE</small></div><div class="bars">${night.map((v,i)=>`<i class="${i===top?'hi':''}" style="height:${Math.max(8,v/mx*98).toFixed(0)}%"></i>`).join('')}</div></div>`,
   'PERSONAL BEST','BEST NIGHT',[['Kills',d.kills??0],['Deaths',d.deaths??0],['Date',md(d.started)]])},
 streak(t,d){const end=new Date(Date.parse((d.until||'')+'T00:00:00Z'));let cal='';
  if(!isNaN(end)){const on=new Set(d.on||[]),rest=new Set(d.rest||[]),sun=new Date(end.getTime()+((7-end.getUTCDay())%7)*864e5);
   for(let i=20;i>=0;i--){const x=new Date(sun.getTime()-i*864e5).toISOString().slice(0,10);cal+=`<i class="${on.has(x)?'on':''}${rest.has(x)?' rest':''}${x===d.until?' now':''}"></i>`}}
  return shell(t,'at',md(d.until),`<div class="cfh"><div class="big"><b>${d.days}</b><small>DAYS</small></div><div class="cal">${['M','T','W','T','F','S','S'].map(x=>`<small>${x}</small>`).join('')}${cal}</div><div class="leg"><span><i></i>${T('出勤','出勤','Fought','ออกศึก','출전','Ra trận')}</span><span><i class="r"></i>${T('休息','休息','Rest','พัก','휴식','Nghỉ')}</span></div></div>`,
   'ATTENDANCE','ON THE LINE',[['Streak',d.days+' days'],['Until',md(d.until)]])},
 hunter(t,d){const need=d.need||2,marks=Array.from({length:need},(_,i)=>`<i class="${(i+1)%5===0?'x':''}"></i>`).join('');
  return shell(t,'hn','×'+need,`<div class="cfh"><div class="ret"><div class="ring"></div><div class="cross"></div>${d.victim_weapon?`<img src="${IC(d.victim_weapon)}" alt="" loading="lazy">`:''}</div>
   <div class="big"><b>${need}</b><small>KILLS ON TARGET</small></div><div class="tally">${marks}</div></div>`,
   'HUNTER · '+(en(d.guild)||'NO GUILD'),en(d.victim)||'TARGET',[['Hunts',d.times??need],['First',md(d.first)],['Last',md(d.last)]])},
 first(t,d){
  if(d.what==='kill')return shell(t,'fs fk',md(d.at),`<div class="cfh"><div class="duel"><span>${wimg(d.killer_weapon)}</span><b>VS</b><span class="v">${wimg(d.victim_weapon)}</span></div><div class="stamp">FIRST BLOOD</div></div>`,
   'FIRST KILL',en(d.victim)||'FIRST KILL',[['IP',Math.floor(d.victim_ip||0)||'—'],['Fame',M(d.fame)],['Date',md(d.at)]]);
  const k=d.kills??0,dd=d.deaths??0;
  return shell(t,'fs fb',md(d.started),`<div class="cfh"><div class="no"><small>No.</small><b>001</b></div><div class="stamp">FIRST BATTLE</div></div>`,
   'FIRST BATTLE','DAY ONE',[['Kills',k],['Deaths',dd],['Fame',M(d.fame)]])},
};

/* 击杀卡 */
function killBoard(t,d){const day=md(d.day||d.at);
 return `<div class="cf kb c-${TIER[t][1]}" style="--n:2"><div class="pn">
 <div class="top"><span class="tag">${TIER[t][0]}</span><span>${day}</span></div>
 <div class="who"><div><small>KILLER</small><b>${esc(d.killer||'')}</b><em>IP ${Math.floor(d.killer_ip||0)}</em></div><i>▶</i><div class="r"><small>VICTIM</small><b>${esc(d.victim||'')}</b><em>${esc(d.victim_guild||'—')}</em></div></div>
 <div class="board"><div class="wp l">${wimg(d.killer_weapon)}</div><div class="vs">KILL</div><div class="wp r">${wimg(d.victim_weapon)}</div>
  <div class="wn l">${WN(d.killer_weapon)}</div><div class="wn r">${WN(d.victim_weapon)}</div></div>
 <div class="cat">HIGH-IP KILL</div>
 <div class="ipb"><b>${Math.floor(d.victim_ip||d.tier||0)}</b><small>VICTIM IP</small></div>
 <div class="tier">${[1,2,3].map(n=>`<i class="${n<=t?'on':''}"></i>`).join('')}</div>
 ${stl([['Fame',M(d.fame)],['Killer',Math.floor(d.killer_ip||0)]])}</div>${deco()}</div>`}
/* 击杀王 / 里程碑：签名成就卡 */
function achv(t,o){return `<div class="cf ac${o.holo?' hid':''} c-${TIER[t][1]}" style="--n:1"><div class="pn">
 <div class="top"><span class="tag">${TIER[t][0]}</span><span>${o.day}</span></div>
 <div class="hd"><div class="n">${o.n}</div><div class="u"><b>KILLS</b>${o.unit2}</div></div>
 <div class="nmz"><small>${o.cat}</small><b data-t="${esc(o.name)}">${esc(o.name)}</b></div>
 <div class="sig">${esc(o.name)}</div>
 ${stl([['Date',o.date]])}</div>${deco()}</div>`}
function killFace(c){const d=c.data||{},at=d.at||0,day=md(d.day||at);
 if(c.kind==='kill_high_ip'){const ip=Math.floor(d.victim_ip||d.tier||0),t=ip>=1900?3:ip>=1800?2:1;return {t,img:d.victim_weapon,html:killBoard(t,d)}}
 if(c.kind==='kill_king'){const n=+((c.title.match(/(\d+) 杀/)||[])[1]||d.tier||0),t=n>=50?3:n>=20?2:1;
  return {t,html:achv(t,{n,day,name:d.killer||'',unit2:'IN ONE DAY',cat:'KILL KING',date:ymd(d.day||at)})}}
 if(c.kind==='kill_milestone'){const n=+(d.tier||0),t=n>=500?3:n>=200?2:1;
  return {t,html:achv(t,{n,day,name:d.killer||'',unit2:'SINCE S35',cat:'MILESTONE',date:ymd(d.day||at),holo:n>=200})}}
 /* 名人击杀：红铬框 + 黑色负片（定稿里没改） */
 return {t:3,html:frame('X',top('X',day)+`<div class="cfh"><div class="who"><small>NOTABLE TARGET</small><b>${esc(d.victim||'')}</b><i>[${esc(d.victim_guild||'—')}] · IP ${Math.floor(d.victim_ip||0)}</i></div></div>
  <div class="cat">NOTABLE KILL</div><h4>${esc(d.killer||'')}</h4>
  <div class="kl"><span class="x">✕</span><span>${esc(wname(d.killer_weapon))}</span></div>`+stats([['Fame',M(d.fame)],['My IP',Math.floor(d.killer_ip||0)],['Date',day]]),{neg:true})}}

/* 限量系列：珍珠框 c-L + LIMITED + 编号；卡上除春节外不放中文 */
const lxShell=(cls,tag,serial,inner)=>`<div class="cf lx ${cls} c-L"><div class="pn"><div class="top"><span class="tag">${tag}</span><span class="serial">${serial}</span></div>${inner}</div>${deco('S35 LTD')}</div>`;
const ft=a=>`<div class="ft">${a.map(([k,v,c])=>`<div><small>${k}</small><b class="${c||''}">${v}</b></div>`).join('')}</div>`;
const en=v=>esc(String(v??'').replace(/[^\x20-\x7e]/g,'').trim());
const LXF={
 victory(f,sr){const u=f.us||{},uk=u.kills??0,ud=u.deaths??0,name=en(f.them?.name)||'ENEMY',at=f.start?Date.parse(f.start)/1000:0,fs=Math.max(11,Math.min(26,Math.floor(26*8/Math.max(1,name.length))));
  return lxShell('lx-vt','LIMITED · VICTORY',sr,`<div class="up"></div><div class="slash"></div>
   <div class="me"><div class="g">⟦guild_en⟧</div><div class="n">${uk}</div><small>KILLS</small></div>
   <div class="win">WIN</div><div class="rk"><b>${(uk/Math.max(1,ud)).toFixed(1)}</b><small>K/D RATIO</small></div>
   <div class="op"><div class="d"><b>${ud}</b><small>LOST</small></div><div class="vs">VS</div><b class="nm" style="font-size:${fs}px">${name}</b></div>
   <div class="dt">${at?ymd(at)+' · '+hm(f.start):''}</div>${ft([['⟦guild_en⟧',u.players??'—'],['Fame',M(u.fame)],['Time',(f.minutes??'—')+'m']])}`)},
 commander(f,sr){return lxShell('lx-cmd kb','LIMITED · LEGEND',sr,`<div class="who"><div><small>KILLER</small><b>${en(f.killer)}</b><em>IP ${Math.floor(f.killer_ip||0)}</em></div><i>▶</i><div class="r"><small>COMMANDER</small><b>${en(f.victim)}</b><em>${en(f.victim_guild)}</em></div></div>
   <div class="board"><div class="wp l">${wimg(f.killer_weapon)}</div><div class="vs">KILL</div><div class="wp r">${wimg(f.victim_weapon)}</div><div class="wn l">${WN(f.killer_weapon)}</div><div class="wn r">${WN(f.victim_weapon)}</div></div>
   <div class="cd"><b>COMMANDER DOWN</b></div><div class="sc2">SHOTCALLER OF <b>[${en(f.victim_guild)}]</b> · ${Math.floor(f.victim_ip||0)} IP</div>${ft([['Date',md(f.day)],['Fame',M(f.fame)],['⟦guild_en⟧',f.players??'—']])}`)},
 xmas(f,sr){return lxShell('lx-fest lx-xmas','LIMITED · XMAS',sr,`<div class="cane"></div><div class="snow"></div><div class="emb"><span>❄</span></div>
   <div class="ttl en">CHRISTMAS MASS</div><div class="sub">MERRY MASS · ${ymd(f.day)}</div><div class="ft"><span>DATE<b>${md(f.day)}</b></span><span>⟦guild_en⟧<b>${f.players??'—'}</b></span><span>KILLS<b>${f.kills??'—'}</b></span></div>`)},
 cny(f,sr){return lxShell('lx-fest lx-cny','LIMITED · 新春',sr,`<i class="lan a"></i><i class="lan b"></i><div class="emb"><span class="zh">春</span></div>
   <div class="ttl zh">${esc(f.title||'新春第一战')}</div><div class="sub">HAPPY NEW YEAR · ${ymd(f.day)}</div><div class="ft"><span>DATE<b>${md(f.day)}</b></span><span>⟦guild_en⟧<b>${f.players??'—'}</b></span><span>KILLS<b>${f.kills??'—'}</b></span></div>`)},
 count(f,sr){const n=Number(f.count)||0,digs=n.toLocaleString('en-US').split('').map(ch=>ch===','?'<i>,</i>':`<b>${ch}</b>`).join(''),goal=Number(f.goal)||n||1;
  return lxShell('lx-num','LIMITED · COUNT',sr,`<div class="lbl">${en(f.label)||'GUILD KILLS'}</div><div class="flap">${digs}</div>
   <div class="unit">${en(f.unit)||'KILLS · SEASON 35'}</div><div class="prog"><i style="width:${Math.min(100,n/goal*100).toFixed(0)}%"></i></div><div class="ticks">${[0,.25,.5,.75,1].map(k=>`<span>${M(goal*k)}</span>`).join('')}</div>
   <div class="ttl en">${en(f.title)||'THE '+M(n)+' MARK'}</div><div class="sub">${en(f.sub)}</div>${ft([['Date',md(f.day)],['By',en(f.by)||'—'],['Days',f.days??'—']])}`)},
 wipe(f,sr){return lxShell('lx-fail','LIMITED · OOPS',sr,`<div class="crack"></div><div class="sk">☠</div><div class="stamp en">WIPED<small>TEAM WIPE</small></div>
   <div class="ttl en">WIPE NIGHT · ${md(f.day)}</div><div class="sub">${en(f.quote)?'"'+en(f.quote)+'"':''}</div>${ft([['Kills',f.kills??'—'],['Deaths',f.deaths??'—','r'],['Time',(f.minutes??'—')+'m']])}`)},
 loot(f,sr){return lxShell('lx-loot','LIMITED · LOOT',sr,`<div class="rays"></div><div class="sq"><img src="${IC(f.item,217)}" alt=""></div><div class="rib">LOOT</div>
   <div class="cat2">${en(f.cat)||'LOOT'}</div>${lootTitle(f)}<div class="vic">FROM ${en(f.victim)}${f.guild?' ['+en(f.guild)+']':''}</div>${ft([['Date',md(f.day)],['Value',f.value?M(f.value):'—'],['⟦guild_en⟧',f.players??'—']])}`)},
 voice:voiceFace,
};

const VXTAG={spot:'SEARCHING',crack:'ALL IN',mono:'SURRENDER',heal:'HEAL ME',sand:'RESONANCE',siren:'PURSUIT',curtain:'LEGEND'};
const VXPLAY='<svg viewBox="0 0 12 12"><path d="M2 1l9 5-9 5z" fill="currentColor"/></svg>',VXPAUSE='<svg viewBox="0 0 12 12"><path d="M2 1h3v10H2zM7 1h3v10H7z" fill="currentColor"/></svg>';
const VXDECO={
 spot:()=>`<div style="position:absolute;inset:0;overflow:hidden"><i class="vx-beam"></i></div><i class="vx-lamp"></i>`,
 crack:()=>`<svg class="vx-cracks" viewBox="0 0 218 316"><path d="M0 40 L9 52 L5 66 L12 80"/><path d="M218 22 L208 30 L212 44 L203 58 L209 70"/><path d="M30 316 L38 307 L52 311 L60 302 L74 308"/><path d="M218 250 L209 262 L213 276 L206 290"/><path d="M140 0 L146 8 L160 4 L168 10"/><path d="M0 210 L8 218 L4 232"/></svg>`,
 mono:()=>`<div class="vx-flag"><i></i><b></b></div>`,
 heal:()=>`<svg class="vx-ecg" viewBox="0 0 218 316"><path d="M14 6 H70 L75 2 L80 10 L85 0 L90 11 L95 6 H204"/><path class="b" d="M14 310 H120 L125 306 L130 314 L135 304 L140 315 L145 310 H204"/></svg>`+[18,52,160,196].map((x,i)=>`<i class="vx-cross" style="left:${x}px;top:${i%2?250:286}px;--dl:${-i*.75}s"></i>`).join(''),
 sand:()=>'',siren:()=>`<i class="vx-bk l"></i><i class="vx-bk r"></i><i class="vx-tape"></i>`,curtain:()=>''};
function voiceFace(f,sr){const st=VXTAG[f.style]?f.style:'curtain',w=String(f.word||''),ascii=/^[\x20-\x7e]+$/.test(w);
 const lines=ascii&&w.length>8?[w.slice(0,Math.ceil(w.length/2)),w.slice(Math.ceil(w.length/2))]:[w];
 const fs=ascii?(lines.length>1?34:Math.max(28,Math.min(60,Math.floor(300/w.length)))):(w.length<=2?62:w.length===3?50:Math.max(30,Math.floor(170/w.length)));
 const txt=lines.map(esc).join('<br>'),layers=Array.from({length:12},(_,i)=>`<span style="--z:${12-i};--l:${8+i*2.6}%">${txt}</span>`).join('');
 const [a,b]=String(sr).split('/'),n=String(Number(f.serial||0)%10);
 return `<div class="cf vx s-${st}" data-vx="${esc(f.audio||'')}">${st==='sand'||st==='curtain'?'<canvas class="vx-fx" width="436" height="632"></canvas>':''}${st==='mono'?'<i class="vx-paint"></i>':''}
  <div class="vx-pn"><div class="vx-top"><span class="vx-tag">${VXTAG[st]}</span>${st==='heal'?'<span class="vx-hp"><i></i></span>':`<span class="vx-who">${en(f.speaker)||'Player003'} BIBLE</span>`}</div>
  <div class="vx-stage"><div class="vx-frame"></div>${st==='siren'?`<span class="vx-rec">● REC</span><div class="vx-lock"><i></i><i></i><i></i><i></i><b>TARGET LOCKED</b></div>`:''}<div class="vx-shadow"></div>
   <div class="vx-float"><div class="vx-w3" style="--fs:${fs}px"><span class="vx-sizer">${txt}</span>${layers}<span class="vx-face">${txt}</span><span class="vx-shine">${txt}</span></div></div><div class="vx-frame vx-front"></div></div>
  <div class="vx-low"><div class="vx-pl"><button type="button" class="vx-play" aria-label="Play">${VXPLAY}</button><div class="vx-bars">${'<i></i>'.repeat(34)}</div><span class="vx-dur"></span></div>
   <div class="vx-ft"><span>LIMITED EDITION</span><span class="vx-sn">No.${a}<i> / ${Number(b)||b}</i></span></div></div></div>
  <div class="vx-deco">${VXDECO[st]()}</div></div>`}
/* 战利品卡物品名：管理员填的英文名，没填用游戏英文名；名字长就缩小字号，保持一行 */
function lootTitle(f){const n=en(f.name)||en(window.ITEM_NAMES?.[String(f.item||'').replace(/^T\d_/,'').split('@')[0]]?.[2]).toUpperCase()||WN(f.item);
 return `<div class="ttl en" style="white-space:nowrap;font-size:${n.length<=11?25:Math.max(12,Math.floor(25*11/n.length))}px">${n}</div>`}
/* ═══ 月度击杀王 / 月度出勤王（限量，每期 20 张；定稿 _blindbox_design/月度王者卡设计.html）。动画由下面的 WXRUN 驱动（data-wx="kk"/"ak"） ═══ */
const MK=(function(){
const C=(x,a=0,b=1)=>Math.min(b,Math.max(a,x)),seg=(t,a,b)=>C((t-a)/(b-a));
const eo=x=>1-Math.pow(1-x,3),ei2=x=>x*x;
const back=(x,s=1.9)=>{if(x<=0)return 0;x-=1;return 1+(s+1)*x*x*x+s*x*x};
const damp=(t,f=3,k=7)=>t<0?0:Math.exp(-k*t)*Math.cos(2*Math.PI*f*t);
const rnd=s=>{let h=Math.imul(s^0x9e3779b9,2654435761);h^=h>>>15;h=Math.imul(h,2246822507);h^=h>>>13;return (h>>>0)/4294967296};
const MON=['JANUARY','FEBRUARY','MARCH','APRIL','MAY','JUNE','JULY','AUGUST','SEPTEMBER','OCTOBER','NOVEMBER','DECEMBER'];
const _P=Array.from({length:9},(_,k)=>`<b style="left:${8+k*10.5}%;--d:${3+((k*7)%5)*.5}s;--dl:${-k*.47}s;--dx:${(k%2?1:-1)*(6+k*2)}px"></b>`).join('');
const _D=`<div class="etch"></div><div class="sw a"></div><div class="sw b"></div><div class="rim"></div><i class="gd tl"></i><i class="gd tr"></i><i class="gd bl"></i><i class="gd br"></i><div class="plate"><span>S35 LTD</span><i>35</i><span>ALBION</span></div><div class="star"></div><div class="star s2"></div><div class="pt">${PARTS}</div>`;
const CROWN=(g='kg')=>`<svg viewBox="0 0 64 40"><defs><linearGradient id="${g}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff3c0"/><stop offset=".5" stop-color="#e9c46a"/><stop offset="1" stop-color="#9a6a14"/></linearGradient></defs>
 <path d="M4 34 L2 8 L18 20 L32 2 L46 20 L62 8 L60 34 Z" fill="url(#${g})" stroke="#5a3d10" stroke-width="1.4" stroke-linejoin="round"/><rect x="4" y="32" width="56" height="6" rx="2" fill="url(#${g})" stroke="#5a3d10" stroke-width="1.2"/>
 <circle cx="32" cy="24" r="3.6" fill="#d8212f" stroke="#fff" stroke-width=".8"/><circle cx="16" cy="27" r="2.2" fill="#4fb3ff"/><circle cx="48" cy="27" r="2.2" fill="#4fb3ff"/><circle cx="2" cy="8" r="2.4" fill="#fff3c0"/><circle cx="32" cy="2" r="2.6" fill="#fff3c0"/><circle cx="62" cy="8" r="2.4" fill="#fff3c0"/></svg>`;
const fs=(n,base=23,fit=10)=>Math.max(13,Math.min(base,Math.floor(base*fit/Math.max(1,n.length))));
const pod=r=>`<div class="pod">${r.map(([n,v],i)=>`<div data-k="pr"><i>#${i+1}</i><span>${esc(n)}</span><b>${v}</b></div>`).join('')}</div>`;
const mft=a=>`<div class="mft">${a.map(([k,v])=>`<span><small>${k}</small>${v}</span>`).join('')}</div>`;
const pp=n=>Array.from({length:n},()=>'<i class="pp" data-k="sp"></i>').join('');
const $=(r,k)=>r._c[k]||(r._c[k]=[...r.querySelectorAll(`[data-k="${k}"]`)]);

/* ── 击杀王 ── */
function kkFace(f,sr){const [y,m]=String(f.month||'2026-01').split('-').map(Number);f={...f,name:String(f.name||''),runners:f.runners||[]};const wpn=/^T8_[A-Z0-9_]+$/.test(String(f.weapon||''))?f.weapon:'';
 return `<div class="cf lx lx-mk lx-kk c-L" data-wx="kk"><div class="pn"><div class="top"><span class="tag">LIMITED · KILL KING</span><span class="serial">${sr}</span></div>
 <div class="mo">${MON[m-1]} ${y}</div><div class="rays" data-k="ry"></div>
 <svg class="sk" viewBox="-70 -70 140 140" data-k="sw"><g stroke="#e9c46a" stroke-width="3" stroke-linecap="round"><path d="M-52 52 L40 -40"/><path d="M52 52 L-40 -40"/></g><g fill="#e9c46a"><path d="M40 -40 l12 -16 l-16 12z"/><path d="M-40 -40 l-12 -16 l16 12z"/><rect x="-58" y="44" width="16" height="5" transform="rotate(-45 -50 46)"/><rect x="42" y="44" width="16" height="5" transform="rotate(45 50 46)"/></g></svg>
 <div class="ring" data-k="rg"></div><div class="emb" data-k="em">${wpn?`<img src="icons/elder/${wpn}@4.png" alt="">`:'<b style="font:24px Barlow,sans-serif;letter-spacing:.04em;color:#e9c46a">JG</b>'}</div>
 <div class="crown" data-k="cr">${CROWN()}</div>${pp(14)}
 <div class="nm" style="font-size:${fs(f.name)}px">${esc(f.name)}</div>
 <div class="big"><b data-k="n" data-to="${+f.kills||0}">${+f.kills||0}</b><small>KILLS</small></div>
 ${pod([[f.name,f.kills],...f.runners])}
 ${mft([['Fame',M(f.fame)],['K/D',f.kd],['Battles',f.battles]])}</div>${deco('S35 LTD')}</div>`}
function kkPlay(r,t,f){
 const ry=$(r,'ry')[0];ry.style.opacity=seg(t,0,.5)*.9;ry.style.transform=`rotate(${t*6}deg) scale(${.7+.3*eo(seg(t,0,.6))})`;
 const sw=$(r,'sw')[0],sp=back(seg(t,.12,.5),1.4);sw.style.opacity=seg(t,.12,.25);sw.style.transform=`scale(${.4+.6*sp}) rotate(${(1-sp)*-40}deg)`;
 const em=$(r,'em')[0],ep=back(seg(t,.2,.5),2.2);em.style.opacity=seg(t,.2,.3);
 const T=.78,hit=damp(t-T,2.8,6.5);   // 王冠落下的冲击也让徽章往下一沉
 em.style.transform=`scale(${ep*(1-(t>T?.06*hit:0))})`;
 const cr=$(r,'cr')[0];let y,sx=1,sy=1;
 if(t<.5)y=-90;else if(t<.6)y=-90+(-12+90)*eo(seg(t,.5,.6));else if(t<T)y=-12+12*ei2(seg(t,.62,T))-(t<.62?0:0);else{y=0;sx=1+.2*hit;sy=1-.26*hit}
 if(t>=.6&&t<.62)y=-12;
 cr.style.opacity=seg(t,.5,.56);cr.style.transform=`translateY(${y}px) scale(${sx},${sy}) rotate(${t>T?Math.sin((t-T)*1.6)*1.5*Math.exp(-(t-T)*.4):0}deg)`;
 const rg=$(r,'rg')[0],rp=seg(t,T,T+.55);rg.style.opacity=t<T||rp>=1?0:.9*(1-rp);rg.style.transform=`scale(${1+1.4*eo(rp)})`;
 $(r,'sp').forEach((e,i)=>{const p=seg(t,T,T+.55+.25*rnd(i*7));if(t<T||p>=1){e.style.opacity=0;return}const a=-Math.PI*(.05+.9*rnd(i)),d=(40+40*rnd(i*3))*eo(p);e.style.opacity=(1-p)*(1-p);e.style.transform=`translate(${Math.cos(a)*d}px,${-48+Math.sin(a)*d+30*p*p}px)`});
 const nb=$(r,'n')[0],np=eo(seg(t,.55,1.35));nb.textContent=Math.round(+nb.dataset.to*np);const nd=damp(t-1.35,2.6,6);nb.style.transform=t<1.35?'':`scale(${1+.2*nd},${1-.12*nd})`;
 $(r,'pr').forEach((e,i)=>{const p=back(seg(t,1.3+i*.12,1.62+i*.12),1.5);e.style.opacity=seg(t,1.3+i*.12,1.42+i*.12);e.style.transform=`translateX(${(1-p)*(i%2?24:-24)}px)`});
}
/* ── 出勤王 ── */
function akFace(f,sr){f={...f,name:String(f.name||''),days:(f.days||[]).map(Number),runners:f.runners||[]};const [y,m]=String(f.month||'2026-01').split('-').map(Number),n=new Date(Date.UTC(y,m,0)).getUTCDate(),lead=(new Date(Date.UTC(y,m-1,1)).getUTCDay()+6)%7,on=new Set(f.days);
 const sk=new Set(f.streak?Array.from({length:f.streak[1]-f.streak[0]+1},(_,i)=>f.streak[0]+i):[]);
 let cells='';for(let i=0;i<lead;i++)cells+='<div class="c e"></div>';
 for(let d=1;d<=n;d++)cells+=`<div class="c${sk.has(d)?' st':''}">${d}${on.has(d)?`<s data-k="dc" data-d="${d}">${d}</s>`:''}</div>`;
 return `<div class="cf lx lx-mk lx-ak c-L" data-wx="ak"><div class="pn"><div class="top"><span class="tag">LIMITED · IRON WILL</span><span class="serial">${sr}</span></div>
 <div class="mo">${MON[m-1]} ${y}</div>
 <div class="cal"><div class="hd">${'MTWTFSS'.split('').map(c=>`<span>${c}</span>`).join('')}</div><div class="cg">${cells}</div></div>
 <svg class="seal" data-k="se" viewBox="-30 -30 60 60"><circle r="27" fill="none" stroke="#b8323a" stroke-width="2.4"/><circle r="22" fill="none" stroke="#b8323a" stroke-width=".8"/><text y="-6" text-anchor="middle" font-family="Barlow,sans-serif" font-size="8" letter-spacing="1.5" fill="#b8323a">ALWAYS</text><text y="9" text-anchor="middle" font-family="Barlow,sans-serif" font-size="12" fill="#b8323a">THERE</text></svg>
 <div class="nm" style="font-size:${fs(f.name)}px">${esc(f.name)}</div>
 <div class="big"><b data-k="n">${f.days.length}</b><small>/ ${n} DAYS</small></div>
 ${pod([[f.name,f.days.length+'d'],...f.runners.map(([a,b])=>[a,b+'d'])])}
 ${mft([['MASS',f.mass],['Streak',(f.streak?f.streak[1]-f.streak[0]+1:0)+'d'],['Rate',Math.round(f.days.length/n*100)+'%']])}</div>${deco('S35 LTD')}</div>`}
function akPlay(r,t,f){
 const dc=$(r,'dc'),N=dc.length,t0=.15,span=1.25;let lit=0;
 dc.forEach((e,i)=>{const s=t0+span*Math.pow(i/Math.max(1,N-1),.8),p=seg(t,s,s+.16);if(t>=s)lit++;   // 越盖越快
  const sq=t<s+.08?0:damp(t-s-.08,3,9);e.style.opacity=t<s?0:1;e.style.transform=t<s?'scale(1.7)':p<.5?`scale(${1.7-1.4*eo(p*2)})`:`scale(${1+.18*sq},${1-.18*sq})`});
 const nb=$(r,'n')[0];nb.textContent=lit;
 const se=$(r,'se')[0],T=1.62,sp=seg(t,1.5,T),hit=damp(t-T,3,8);se.style.opacity=t<1.5?0:.92;
 se.style.transform=t<T?`scale(${2.2-1.2*ei2(sp)}) rotate(${-30+12*sp}deg)`:`scale(${1+.12*hit}) rotate(-18deg)`;
 const cal=r.querySelector('.cal');cal.style.transform=t>T&&t<T+.4?`translateY(${1.5*hit}px)`:'';
 $(r,'pr').forEach((e,i)=>{const p=back(seg(t,1.55+i*.12,1.87+i*.12),1.5);e.style.opacity=seg(t,1.55+i*.12,1.67+i*.12);e.style.transform=`translateX(${(1-p)*(i%2?24:-24)}px)`});
}
return {kkFace,akFace,kkPlay,akPlay}})();
LXF.killking=(f,sr)=>MK.kkFace(f,sr);
LXF.attking=(f,sr)=>MK.akFace(f,sr);

function limitedFace(c){const d=c.data||{},f=d.face||{},sr=`${String(d.serial).padStart(3,'0')}/${String(d.total).padStart(3,'0')}`;
 return {t:0,html:(LXF[f.type]||LXF.victory)(f,sr)}}

/* 武器禅师卡：某把武器出勤满 100 次（禅师）才进卡池。主图是游戏原生 8.4 杰作品质金边图标（icons/elder/），放在钻石切面里；ID 3D 镭射 + 签名 */
const ELF={arcanestaff:'ARCANE',cursestaff:'CURSED',firestaff:'FIRE',froststaff:'FROST',holystaff:'HOLY',naturestaff:'NATURE',shapeshifterstaff:'SHIFTER',quarterstaff:'QSTAFF'};
function elderInfo(id){const w=(window.WEAPON_CATALOG?.weapons||[]).find(x=>x.id===id);const fam=w?.family||'';
 return {en:en(w?.names?.[2]||wname(id)).toUpperCase(),fam:ELF[fam]||fam.toUpperCase()||'WEAPON'}}
/* 武器禅师卡 · 白金钻石版（定稿 _blindbox_design/禅师卡设计.html）：data-wx="elp"，由下面的 WXRUN 播放。
   动作：白金圈蓄力弹开 → 小钻顺时针镶上 → 武器落进圈里压一下 + 十字星 → 签名从左往右写出（笔尖带光）→ 白光扫过；之后星光轮流闪、签名彩光随指针流动，6 层挤出层按指针方向排开成 3D 厚度。 */
const ELP=(()=>{
 const C=(x,a=0,b=1)=>Math.min(b,Math.max(a,x)),seg=(t,a,b)=>C((t-a)/(b-a)),eo=x=>1-Math.pow(1-x,3),eio=x=>x<.5?4*x*x*x:1-Math.pow(-2*x+2,3)/2;
 const back=(x,s=1.9)=>{if(x<=0)return 0;x-=1;return 1+(s+1)*x*x*x+s*x*x},damp=(t,f=3,k=7)=>t<0?0:Math.exp(-k*t)*Math.cos(2*Math.PI*f*t);
 const rnd=s=>{let h=Math.imul(s^0x9e3779b9,2654435761);h^=h>>>15;h=Math.imul(h,2246822507);h^=h>>>13;return (h>>>0)/4294967296};
 const $=(r,k)=>r._c[k]||(r._c[k]=[...r.querySelectorAll(`[data-k="${k}"]`)]);
 const GEM=`<svg viewBox="-10 -10 20 20"><circle r="9.4" fill="#eef1f5" stroke="#8f949c" stroke-width="1"/><polygon points="0,-7.5 5.3,-5.3 7.5,0 5.3,5.3 0,7.5 -5.3,5.3 -7.5,0 -5.3,-5.3" fill="#dfe9ff"/><polygon points="0,-7.5 5.3,-5.3 0,0" fill="#ffffff"/><polygon points="5.3,-5.3 7.5,0 0,0" fill="#a9d0ff"/><polygon points="7.5,0 5.3,5.3 0,0" fill="#ffc2e6"/><polygon points="5.3,5.3 0,7.5 0,0" fill="#b9c8e8"/><polygon points="0,7.5 -5.3,5.3 0,0" fill="#ffe89a"/><polygon points="-5.3,5.3 -7.5,0 0,0" fill="#bff5d6"/><polygon points="-7.5,0 -5.3,-5.3 0,0" fill="#ffffff"/><polygon points="-5.3,-5.3 0,-7.5 0,0" fill="#c6dcff"/><polygon points="0,-3 2.1,-2.1 3,0 2.1,2.1 0,3 -2.1,2.1 -3,0 -2.1,-2.1" fill="#fff" stroke="#a9bad6" stroke-width=".4"/></svg>`;
 const STAR=`<svg viewBox="-10 -10 20 20"><path d="M0 -10 L1.4 -1.4 L10 0 L1.4 1.4 L0 10 L-1.4 1.4 L-10 0 L-1.4 -1.4Z" fill="#fff"/><circle r="2.2" fill="#fff"/></svg>`;
 const BIG=`<svg viewBox="-40 -40 80 80"><path d="M0 -40 L3 -3 L40 0 L3 3 L0 40 L-3 3 L-40 0 L-3 -3Z" fill="#fff"/><path d="M-20 -20 L1.5 -1.5 L20 20 L-1.5 1.5Z M20 -20 L1.5 1.5 L-20 20 L-1.5 -1.5Z" fill="rgba(220,240,255,.8)"/><circle r="6" fill="#fff"/></svg>`;
 const PEN=`<svg viewBox="-6 -6 12 12"><circle r="2.4" fill="#fff"/><path d="M0 -6 L.8 -.8 L6 0 L.8 .8 L0 6 L-.8 .8 L-6 0 L-.8 -.8Z" fill="#fff"/></svg>`;
 const NG=14,R=54,GLINTS=[[-62,-58],[66,-40],[-70,18],[60,30],[0,-64],[-30,96],[46,104]];
 function face(d){const id=String(d.weapon||''),i=elderInfo(id),name=String(d.name||''),safe=/^T8_[A-Z0-9_]+$/.test(id),L=Math.max(1,name.length);
  const fs=Math.max(14,Math.min(24,Math.floor(240/L))),ss=Math.max(18,Math.min(46,Math.floor(368/L)));
  const dms=Array.from({length:NG},(_,k)=>{const a=k/NG*Math.PI*2-Math.PI/2;return `<i class="dm" data-k="dm" style="left:${(Math.cos(a)*R-5).toFixed(1)}px;top:${(Math.sin(a)*R-5).toFixed(1)}px">${GEM}</i>`}).join('');
  const gls=GLINTS.map(([x,y])=>`<i class="gl" data-k="gl" style="left:${x-11}px;top:${y-11}px">${STAR}</i>`).join('');
  const ext=Array.from({length:6},()=>`<span class="x" data-k="sx">${esc(name)}</span>`).join('');
  return `<div class="cf elp c-X" data-wx="elp" style="--n:3"><div class="pn">
 <div class="eh"><span class="etg">ELDER</span><span>${md(d.at)}</span></div>
 <div class="fam">${esc(i.fam)}</div><div class="q">8.4<small>MASTERPIECE</small></div>
 <div class="set" data-k="set"><i class="glow" data-k="gw"></i><i class="bez" data-k="bz"></i>${dms}${safe?`<img class="ic" data-k="ic" src="icons/${id}.png" alt="" loading="lazy">`:'<i class="ic" data-k="ic"></i>'}<i class="big" data-k="bg">${BIG}</i>${gls}</div>
 <div class="wn">${esc(i.en)}</div>
 <div class="nm" style="font-size:${fs}px">${esc(name)}</div>
 <div class="sgw"><div class="sg" data-k="sg" style="font-size:${ss}px">${ext}<span class="f" data-k="sf">${esc(name)}</span></div><i class="pen" data-k="pn">${PEN}</i></div>
 <div class="st"><div><small>Battles</small><b>${+d.n||100}</b></div><div><small>Rank</small><b>ELDER</b></div><div><small>Achieved</small><b>${ymd(d.at)}</b></div></div>
 <i class="sh" data-k="shn"></i></div>${deco()}</div>`}
 function play(r,t){
  const bz=$(r,'bz')[0],p0=seg(t,0,.18),p1=seg(t,.18,.55);
  const bs=t<.18?1-.12*eo(p0):(.88+.12*back(p1,2.2));bz.style.opacity=seg(t,0,.08);bz.style.transform=`scale(${t<.02?.6:bs}) rotate(${(1-eo(seg(t,0,.6)))*-60}deg)`;
  $(r,'dm').forEach((e,i)=>{const s=.38+i*.045,p=back(seg(t,s,s+.22),2.4);e.style.opacity=seg(t,s,s+.05);e.style.transform=`scale(${p}) rotate(${i/NG*360}deg)`});
  const ic=$(r,'ic')[0],T=1.05,hit=damp(t-T,3,7),y=t<.8?-60:t<T?-60+60*(seg(t,.8,T)**2):0;
  ic.style.opacity=seg(t,.8,.86);ic.style.transform=`translateY(${y}px) scale(${t<T?1:1+.12*hit},${t<T?1:1-.15*hit})`;
  if(t>T)bz.style.transform+=` translateY(${2*hit}px)`;
  $(r,'gw')[0].style.opacity=t<T?0:Math.max(.25+.15*Math.sin(t*1.7),(1-seg(t,T,T+.6))*.95);
  const bg=$(r,'bg')[0],bp=seg(t,T+.02,T+.5);bg.style.opacity=t<T||bp>=1?0:Math.sin(Math.PI*bp);bg.style.transform=`scale(${.3+1.1*eo(bp)}) rotate(${bp*45}deg)`;
  const sg=$(r,'sg')[0],sp=eio(seg(t,1.35,2.35)),pn=$(r,'pn')[0],w=sg.parentElement.clientWidth||200;
  sg.style.clipPath=`inset(-20% ${(100-sp*100).toFixed(1)}% -20% -5%)`;
  pn.style.opacity=t<1.35||sp>=1?0:1;pn.style.transform=`translate(${w*(.12+.76*sp)}px,${34-14*Math.sin(sp*Math.PI*5)+6*sp}px) scale(${.8+.4*Math.sin(t*30)})`;
  sg.style.transform=`rotate(-8deg) scale(${t<2.38?1:1+.06*damp(t-2.38,2.5,6)})`;
  const mx=parseFloat(r.style.getPropertyValue('--mx'))||50,my=parseFloat(r.style.getPropertyValue('--my'))||50,dx=(mx-50)/50,dy=(my-50)/50;
  $(r,'sx').forEach((e,i)=>{const k=i+1;e.style.transform=`translate(${(-dx*k*.9-k*.35).toFixed(2)}px,${(dy*k*.7+k*.55).toFixed(2)}px)`;e.style.opacity=.9-i*.1;e.style.color=`hsl(220 8% ${62-i*5}%)`});
  $(r,'sf')[0].style.backgroundPosition=`${(t*12+mx*1.4)%300}% 0`;
  const sh=$(r,'shn')[0],hp=seg(t,2.45,3.05);sh.style.opacity=hp>0&&hp<1?Math.sin(Math.PI*hp):0;sh.style.transform=`translateX(${hp*360}%) skewX(-12deg)`;
  $(r,'gl').forEach((e,i)=>{if(t<1.1){e.style.opacity=0;return}const per=2.6+rnd(i*5)*1.6,ph=((t-1.1)/per+rnd(i*11))%1,v=ph<.18?Math.sin(Math.PI*ph/.18):0;e.style.opacity=v;e.style.transform=`scale(${.4+.9*v}) rotate(${ph*90}deg)`});
  $(r,'dm').forEach((e,i)=>{if(t<1.2)return;const v=Math.max(0,Math.sin(t*2.2-i*.7));e.style.filter=`brightness(${1+.6*v*v}) drop-shadow(0 0 ${(3*v*v).toFixed(1)}px #fff)`});
 }
 return {face,play}})();
REC.elder=(t,d)=>ELP.face(d);

/* 武器击杀卡 / 武器段位卡（2026-12-14 定稿）：黑底，武器图标外一圈 50 格刻度，亮几格 = 门槛数；击杀卡 100/200/300/500/1000 杀在外面多 1~5 道细环；段位卡左上印段位名 */
/* ═══ 武器击杀卡 8 档 / 武器段位卡 3 档：每档独立卡面 + 解锁动画（定稿 _blindbox_design/武器卡分档设计.html）
   卡面带 data-wx；下面的 WXRUN 看到卡进入画面就从头播一次（拆包里的卡等翻开时由 pack.js 调 wxStart），其余时间停在最终姿势。 */
const WX=(function(){
const C=(x,a=0,b=1)=>Math.min(b,Math.max(a,x)),seg=(t,a,b)=>C((t-a)/(b-a));
const eo=x=>1-Math.pow(1-x,3),ei=x=>x*x*x,ei2=x=>x*x,eio=x=>x<.5?4*x*x*x:1-Math.pow(-2*x+2,3)/2;
const back=(x,s=1.9)=>{if(x<=0)return 0;x-=1;return 1+(s+1)*x*x*x+s*x*x};
const damp=(t,f=3,k=7)=>t<0?0:Math.exp(-k*t)*Math.cos(2*Math.PI*f*t);
const kick=(t,f=6,k=9)=>t<0?0:Math.exp(-k*t)*Math.sin(2*Math.PI*f*t);
const rnd=s=>{let h=Math.imul(s^0x9e3779b9,2654435761);h^=h>>>15;h=Math.imul(h,2246822507);h^=h>>>13;return (h>>>0)/4294967296};
const I=w=>`<img class="ic" src="icons/elder/${w}@4.png" alt="">`;
const NM=w=>w.replace(/^T8_/,'').replace(/^(2H|MAIN)_/,'').replace(/(GLACIAL|ARCANE|FIRE|FROST|HOLY|NATURE|CURSED)(STAFF)/,'$1 $2').replace(/_/g,' ');
const PT=(r,a)=>[Math.cos(a)*r,Math.sin(a)*r];
const pp=(n,k='sp')=>Array.from({length:n},()=>`<i class="pp" data-k="${k}"></i>`).join('');
const $=(root,k)=>root._c[k]||(root._c[k]=[...root.querySelectorAll(`[data-k="${k}"]`)]);
function num(root,v){const b=$(root,'n')[0];const s=String(Math.round(v));if(b.textContent!==s)b.textContent=s}
function pop(root,t0,t,amp=.22){const b=$(root,'n')[0];const d=t<t0?0:damp(t-t0,2.6,6);b.style.transform=`scale(${1+amp*d},${1-amp*.6*d})`}
function burst(els,t,t0,{x=0,y=0,a0=-Math.PI/2,spread=Math.PI*2,dist=50,life=.6,seed=1,size=1}={}){
 els.forEach((e,i)=>{const p=seg(t,t0,t0+life*(.7+.3*rnd(seed+i*7)));if(t<t0||p>=1){e.style.opacity=0;return}
  const a=a0+(rnd(seed+i)-.5)*spread,d=dist*(.45+.55*rnd(seed+i*3))*eo(p),[dx,dy]=PT(d,a);
  e.style.opacity=(1-p)*(1-p);e.style.transform=`translate(${x+dx}px,${y+dy+18*p*p}px) scale(${size*(1-.6*p)})`})}
function ringFx(el,t,t0,dur,s0,s1,o0=.9){const p=seg(t,t0,t0+dur);el.style.opacity=t<t0||p>=1?0:o0*(1-p);el.style.transform=`scale(${s0+(s1-s0)*eo(p)})`}
/* ═════════ 各档：结构 + 动作 ═════════ */
const K={};
/* 10 · 铁 */
K[10]={tag:'IRON',txt:'<b>10 杀 · 铁</b>：铁牌从上方砸下、越落越快，落地压扁回弹；凿子一下一下刻出 10 道划痕（第 5、10 道斜划先停顿再重击），每下溅火花、卡面一震，数字跟着划痕数涨。',
 art:w=>{const st=[];let x=4;for(let g=0;g<2;g++){for(let i=0;i<4;i++){st.push(`<path data-k="tl" pathLength="1" d="M${x+i*9} 4V20"/>`)}st.push(`<path data-k="tl" pathLength="1" d="M${x-4} 18L${x+31} 6"/>`);x+=52}
  return `<div class="iplate" data-k="plate">${I(w)}<i class="rv" style="left:6px;top:6px"></i><i class="rv" style="right:6px;top:6px"></i><i class="rv" style="left:6px;bottom:6px"></i><i class="rv" style="right:6px;bottom:6px"></i></div><svg class="tally" viewBox="0 0 100 24">${st.join('')}</svg>${pp(8)}`},
 times:(()=>{const a=[];let t=.62;for(let i=0;i<10;i++){if(i===4||i===9)t+=.1;a.push(t);t+=i===4||i===9?.16:.085}return a})(),
 play(r,t){const T=this.times,p=seg(t,0,.34),plate=$(r,'plate')[0];
  const sq=damp(t-.34,3.2,8);plate.style.opacity=seg(t,0,.1);
  plate.style.transform=t<.34?`translateY(${-56+56*ei2(p)}px) scale(.96,1.05)`:`translateY(0) scale(${1+.11*sq},${1-.15*sq})`;
  let shake=kick(t-.34,7,10)*2,n=0;
  $(r,'tl').forEach((e,i)=>{const big=i===4||i===9,d=big?.07:.045,q=seg(t,T[i],T[i]+d);e.style.strokeDasharray=1;e.style.strokeDashoffset=1-q;if(q>=1)n++;
   shake+=kick(t-T[i]-d,8,14)*(big?3.2:1.1)});
  r.querySelector('.art').style.transform=`translateX(${shake}px)`;
  let last=-1;T.forEach((x,i)=>{if(t>=x)last=i});
  if(last>=0){const big=last===4||last===9,xs=[4,13,22,31,18,56,65,74,83,70][last]-50;burst($(r,'sp'),t,T[last]+(big?.07:.045),{x:xs,y:64,dist:big?36:22,life:.45,seed:last*13+1,spread:Math.PI*1.2})}
  else burst($(r,'sp'),t,99);
  num(r,n);pop(r,T[9]+.07,t,.25)}};
/* 25 · 青铜 */
K[25]={tag:'BRONZE',txt:'<b>25 杀 · 青铜</b>：铸币先在右上角一缩，再沿弧线旋转飞来、越转越慢，落下像盖章一样压扁并扬起铜尘，外圈刻字顺着圆环滑到位；之后轻轻摆动、时不时闪一道反光。',
 art:w=>`<div class="ring dust" data-k="dust"></div><div class="coin" data-k="coin"><svg width="150" height="150" viewBox="0 0 150 150"><defs><path id="ring25" d="M75 75m-58 0a58 58 0 1 1 116 0a58 58 0 1 1-116 0"/></defs>
  <circle cx="75" cy="75" r="69" fill="url(#bz)" stroke="#f6cf9c" stroke-width="1.6"/><circle cx="75" cy="75" r="64" fill="none" stroke="rgba(60,30,10,.5)" stroke-dasharray="1.5 3"/><circle cx="75" cy="75" r="48" fill="#3b2512" stroke="#f6cf9c"/>
  <text data-k="rt"><textPath href="#ring25" data-k="tp">TWENTY-FIVE KILLS ✦ TWENTY-FIVE KILLS ✦</textPath></text></svg>${I(w)}</div><div class="glint"><i data-k="gl"></i></div>${pp(10)}`,
 play(r,t){const coin=$(r,'coin')[0],p=seg(t,.12,.78),e=eo(p),pre=seg(t,0,.12);
  const x=70*(1-e),y=-70*(1-e)-28*Math.sin(Math.PI*e),ry=1080*(1-e),sq=damp(t-.78,3,7);
  const idle=seg(t,1.7,2.4)*Math.sin((t-1.7)*1.3)*12;
  const sc=t<.12?.55-.08*eo(pre):t<.78?.47+.53*e:1;
  coin.style.opacity=seg(t,0,.08);
  coin.style.transform=`translate(${x}px,${y}px) rotateY(${ry+idle}deg) scale(${sc}) scale(${1+.09*sq},${1-.13*sq})`;
  ringFx($(r,'dust')[0],t,.78,.55,.7,1.55,.7);
  burst($(r,'sp'),t,.78,{y:40,a0:-Math.PI/2,spread:Math.PI*1.6,dist:60,life:.6,seed:25});
  $(r,'tp')[0].setAttribute('startOffset',(50*(1-eo(seg(t,.85,1.55))))+'%');$(r,'rt')[0].style.opacity=seg(t,.85,1);
  const g=t<1.6?-1:(t-1.6)%3.6,gp=seg(g,0,.7);$(r,'gl')[0].style.transform=`translateX(${g<0?-200:-120+520*eio(gp)}%) skewX(-18deg)`;
  num(r,25*eo(seg(t,.85,1.5)));pop(r,1.5,t)}};
/* 50 · 冷钢 */
K[50]={tag:'STEEL',txt:'<b>50 杀 · 冷钢</b>：刻度盘先往里一收蓄力，刻度由慢到快逐格点亮，亮满 50 格“咔”地锁定：闪光圈外扩、武器一弹，然后扫光开始绕圈。',
 art:w=>{let s='';for(let i=0;i<50;i++){const a=i/50*Math.PI*2-Math.PI/2,f=i%5===4,[x1,y1]=PT(f?53:56.5,a),[x2,y2]=PT(64,a);s+=`<line data-k="tk" class="tk${f?' five':''}" x1="${x1+68}" y1="${y1+68}" x2="${x2+68}" y2="${y2+68}"/>`}
  return `<div class="sweep" data-k="sw"></div><svg class="dial" data-k="dial" viewBox="0 0 136 136">${s}<circle cx="68" cy="68" r="48" fill="none" stroke="#7fd0ff" stroke-opacity=".35"/></svg><div class="ring flash" data-k="fl"></div><div data-k="ic" style="width:0;height:0">${I(w)}</div>`},
 play(r,t){const dial=$(r,'dial')[0];const a=seg(t,0,.26),b=seg(t,1.12,1.4);
  dial.style.transform=`scale(${t<1.12?1-.07*eo(a):.93+.07*back(b,2.4)})`;
  const lit=t<.3?0:Math.floor(50*ei2(seg(t,.3,1.12))+1e-9);
  $(r,'tk').forEach((e,i)=>{const on=i<lit;e.classList.toggle('on',on);e.classList.toggle('hd',on&&i>=lit-2&&lit<50)});
  ringFx($(r,'fl')[0],t,1.12,.45,1,1.45);
  $(r,'ic')[0].style.transform=`scale(${1+.14*(t<1.12?0:damp(t-1.12,2.5,6))})`;
  const sw=$(r,'sw')[0];sw.style.opacity=seg(t,1.25,1.7);sw.style.transform=`rotate(${Math.max(0,t-1.25)*70}deg)`;
  num(r,lit);pop(r,1.12,t)}};
/* 100 · 黄金 */
K[100]={tag:'GOLD',txt:'<b>100 杀 · 黄金</b>：罗马数字 C 从大到小沉进背景，武器缓缓升起，月桂叶从下往上一片片长出（每片略冲过头再回位、左右错开），数字数到 100 时金光扫过、金屑溅开；之后叶子随风轻摆。',
 art:w=>{let l='';for(const side of [1,-1])for(let i=0;i<9;i++)l+=`<g data-k="lf" data-i="${i}" data-s="${side}"><ellipse class="lf" cx="10" cy="0" rx="10" ry="3.8"/></g>`;
  return `<div class="rom" data-k="rom">C</div><svg width="150" height="150" viewBox="-75 -75 150 150" style="margin:-75px">${l}<path data-k="rb" pathLength="1" d="M-16 66 Q0 58 16 66" stroke="#ecc96e" stroke-width="2.4" fill="none"/></svg><div data-k="ic" style="width:0;height:0">${I(w)}</div>${pp(10)}`},
 extra:'<div class="gsh"><i data-k="gs"></i></div>',
 play(r,t){const rom=$(r,'rom')[0],rp=eo(seg(t,0,.7));rom.style.opacity=.09*rp;rom.style.transform=`scale(${1.35-.35*rp})`;
  const ic=$(r,'ic')[0],ip=eo(seg(t,.05,.5));ic.style.opacity=ip;ic.style.transform=`translateY(${12*(1-ip)}px)`;
  const sway=seg(t,1.6,2.4);
  $(r,'lf').forEach(g=>{const i=+g.dataset.i,s=+g.dataset.s,st=.28+i*.075+(s<0?.035:0),k=back(seg(t,st,st+.3),2.2);
   const deg=118+i*14.5,[x,y]=PT(62,deg*Math.PI/180),rot=deg+90-38+sway*2.4*Math.sin(t*1.6+i*.5);
   g.setAttribute('transform',`scale(${s} 1) translate(${x} ${y}) rotate(${rot}) scale(${k} ${k})`);g.style.opacity=seg(t,st,st+.06)});
  const rb=$(r,'rb')[0];rb.style.strokeDasharray=1;rb.style.strokeDashoffset=1-eo(seg(t,.2,.5));
  num(r,100*eo(seg(t,.35,1.1)));pop(r,1.1,t);
  const gt=t<1.1?-1:(t-1.1)%4,gp=seg(gt,0,.6);$(r,'gs')[0].style.transform=`translateX(${gt<0?-150:-150+420*eio(gp)}%)`;
  burst($(r,'sp'),t,1.1,{y:60,a0:-Math.PI/2,spread:Math.PI*1.4,dist:60,life:.8,seed:100})}};
/* 200 · 血月 */
K[200]={tag:'BLOOD MOON',txt:'<b>200 杀 · 血月</b>：苍白月亮沿弧线升起，一道暗影横扫过去（月食），扫过的地方变成血红，裂纹从四角向外爬；之后像心跳一样“咚-咚”两下一组地鼓动。',
 art:w=>`<div class="glow" data-k="glow"></div><div class="moonw" data-k="mw"><div class="moon"><div class="red" data-k="red"></div><div class="cr"></div><div class="sh" data-k="sh"></div></div></div>
  <svg class="crk" viewBox="0 0 220 150">${['M8 22 L42 36 L54 30 L74 48','M212 122 L176 108 L164 116 L146 100','M200 14 L172 32 L178 46','M14 132 L40 114 L34 100'].map(d=>`<path data-k="ck" pathLength="1" d="${d}"/>`).join('')}</svg><div data-k="ic" style="width:0;height:0">${I(w)}</div>`,
 play(r,t){const e=eo(seg(t,0,.85)),mw=$(r,'mw')[0];
  const u=t<1.35?-1:(t-1.35)%1.5,beat=u<0?0:Math.exp(-14*u)+(u>.22?.65*Math.exp(-14*(u-.22)):0);
  mw.style.opacity=seg(t,0,.25);mw.style.transform=`translate(${-16*Math.sin(Math.PI*e)}px,${76*(1-e)}px) scale(${1+.045*beat})`;
  $(r,'sh')[0].style.transform=`translateX(${-125+250*eio(seg(t,.45,1.25))}%)`;
  $(r,'red')[0].style.clipPath=`inset(0 ${100-100*eio(seg(t,.55,1.3))}% 0 0)`;
  const gl=$(r,'glow')[0];gl.style.opacity=seg(t,.9,1.3)*(.55+.45*beat);gl.style.transform=mw.style.transform;
  $(r,'ck').forEach((c,i)=>{c.style.strokeDasharray=1;c.style.strokeDashoffset=1-eo(seg(t,1.2+i*.07,1.55+i*.07))});
  const ic=$(r,'ic')[0],ip=eo(seg(t,.7,1.05));ic.style.opacity=ip;ic.style.transform=`translateY(${8*(1-ip)}px) scale(${1+.04*beat})`;
  num(r,200*eo(seg(t,.9,1.45)));pop(r,1.45,t)}};
/* 300 · 战神 */
K[300]={tag:'WARLORD',txt:'<b>300 杀 · 战神</b>：两支长矛先往后拉蓄力，再猛地刺向中心（越来越快、带拖影，第二支晚半拍），撞上圆盾的一刻盾牌压扁回弹、卡面一震、尘土飞溅，盾上铆钉顺时针一颗颗亮起。',
 art:w=>`<svg class="spears" viewBox="-100 -75 200 150">${[1,-1].map(s=>`<g data-k="sp${s>0?'a':'b'}"><g transform="scale(${s} 1)"><g class="smear" data-k="sm"><line x1="-70" y1="66" x2="-40" y2="41"/><line x1="-62" y1="74" x2="-32" y2="49"/></g><line x1="-82" y1="70" x2="72" y2="-60" stroke="#f0ad66" stroke-width="3.2" stroke-linecap="round"/><path d="M72 -60 l-16 3 l9 9z" fill="#ffd29a"/></g></g>`).join('')}</svg>
  <div class="shield" data-k="sd"></div><svg class="studs" viewBox="-57 -57 114 114" data-k="sdv">${Array.from({length:12},(_,i)=>{const[x,y]=PT(49,i/12*Math.PI*2-Math.PI/2);return `<circle data-k="stud" cx="${x}" cy="${y}" r="2.2" fill="#7a3a18"/>`}).join('')}</svg><div data-k="ic" style="width:0;height:0">${I(w)}</div>${pp(12)}`,
 play(r,t){const dx=.766,dy=-.643,T=.42;
  ['a','b'].forEach((k,j)=>{const o=j*.045,a=seg(t,o,.26+o),b=seg(t,.26+o,T+o);
   const s=t<.26+o?-52-22*eo(a):t<T+o?-74+78*ei(b):4*damp(t-T-o,3,8);
   const g=$(r,'sp'+k)[0];g.setAttribute('transform',`translate(${(j?-1:1)*dx*s} ${dy*s})`);g.style.opacity=seg(t,o,.12+o);
   g.querySelectorAll('[data-k="sm"]').forEach(m=>m.style.opacity=t>.26+o&&t<.48+o?Math.sin(Math.PI*seg(t,.26+o,.48+o)):0)});
  const sq=damp(t-T,3,7),sd=$(r,'sd')[0];sd.style.transform=`scale(${t<T?.97:1+.07*sq},${t<T?.97:1-.1*sq})`;$(r,'sdv')[0].style.transform=sd.style.transform;
  r.querySelector('.art').style.transform=`translate(${kick(t-T,7,9)*3.5}px,${kick(t-T,5,9)*2}px)`;
  $(r,'stud').forEach((c,i)=>{const p=seg(t,.58+i*.045,.7+i*.045),sh=t>1.4?.5+.5*Math.sin(t*3-i*.6):1;c.setAttribute('r',(2+1.6*(back(p,3)-p)+.2).toFixed(2));c.setAttribute('fill',p>0?`rgba(255,${200+40*sh|0},150,${.5+.5*p})`:'#7a3a18');c.style.filter=p>0?'drop-shadow(0 0 3px #ffb066)':''});
  burst($(r,'sp'),t,T,{spread:Math.PI*2,dist:70,life:.55,seed:300,size:1.3});
  $(r,'ic')[0].style.transform=`scale(${t<T?.96:1+.08*sq})`;
  num(r,300*eo(seg(t,T,1.05)));pop(r,1.05,t)}};
/* 500 · 秘法 */
K[500]={tag:'ARCANE',txt:'<b>500 杀 · 秘法</b>：武器先往下一沉，符文一个接一个点亮绕成一圈，六芒阵一笔画出，武器向上浮起、能量环炸开；之后符文环慢转、六芒阵反向转、武器在空中漂浮。',
 art:w=>{const R='ᚠᚢᚦᚨᚱᚲᚷᚹᚺᚾᛁᛃᛇᛈᛉᛊᛏᛒᛖᛗᛚᛜᛞᛟ';let s='';[...R].forEach((c,i)=>{const a=i/24*Math.PI*2-Math.PI/2,[x,y]=PT(64,a);s+=`<text data-k="ru" x="${x.toFixed(1)}" y="${y.toFixed(1)}" transform="rotate(${i/24*360} ${x.toFixed(1)} ${y.toFixed(1)})">${c}</text>`});
  return `<svg class="circ" viewBox="-80 -80 160 160"><g data-k="rg"><circle class="rg" data-k="rc" pathLength="1" r="74" stroke-opacity=".7"/><circle class="rg" data-k="rc" pathLength="1" r="54" stroke-opacity=".45"/>${s}</g>
   <g data-k="hx" fill="none" stroke="#c8d0ff" stroke-opacity=".6"><path data-k="hp" pathLength="1" d="M0 -48 L41.6 24 L-41.6 24Z"/><path data-k="hp" pathLength="1" d="M0 48 L-41.6 -24 L41.6 -24Z"/></g></svg><div class="ring burst" data-k="bs"></div><div data-k="ic" style="width:0;height:0">${I(w)}</div>`},
 play(r,t){const rot=Math.max(0,t-1.5)*9*seg(t,1.5,2.3);$(r,'rg')[0].setAttribute('transform',`rotate(${rot})`);$(r,'hx')[0].setAttribute('transform',`rotate(${-rot*1.6})`);
  $(r,'rc').forEach((c,i)=>{c.style.strokeDasharray=1;c.style.strokeDashoffset=1-eo(seg(t,.2+i*.1,.9+i*.1))});
  $(r,'ru').forEach((e,i)=>{const p=seg(t,.32+i*.034,.44+i*.034),hot=p>0&&p<1;e.style.opacity=p;e.style.fill=hot?'#ffffff':'#c8d0ff';e.style.filter=hot?'drop-shadow(0 0 4px #fff)':''});
  $(r,'hp').forEach((c,i)=>{c.style.strokeDasharray=1;c.style.strokeDashoffset=1-eio(seg(t,.95+i*.12,1.35+i*.12))});
  const ic=$(r,'ic')[0],dip=eo(seg(t,0,.3)),up=back(seg(t,1.4,1.85),2);
  const y=t<1.4?6*dip:6-12*up,fl=seg(t,1.9,2.6)*Math.sin((t-1.9)*2)*3;
  ic.style.transform=`translateY(${y+fl}px) scale(${t<1.4?1-.05*dip:.95+.05*up})`;
  ringFx($(r,'bs')[0],t,1.45,.6,.5,1.7);
  num(r,500*eo(seg(t,1,1.6)));pop(r,1.6,t)}};
/* 1000 · 传说 */
K[1000]={tag:'LEGEND',txt:'<b>1000 杀 · 传说</b>：宝石底座弹出，王冠从上方飘下、在空中先往上一提，再重重砸到宝石上：王冠和宝石先后压扁、冲击波外扩、光芒爆开、火花四溅，数字七彩流光；之后王冠轻浮、星星闪烁。',
 art:w=>`<div class="rays" data-k="ry"></div><div class="ring shock" data-k="sk"></div><div class="gem" data-k="gem"></div><div data-k="ic" style="width:0;height:0">${I(w)}</div>
  <svg class="crown" data-k="cw" viewBox="0 0 72 32"><path d="M5 28 L10 7 L22 19 L36 2 L50 19 L62 7 L67 28Z" fill="#ffd76a" stroke="#fff4c8" stroke-width="1.3"/><rect x="5" y="26" width="62" height="4" rx="1" fill="#e8b84a"/><circle cx="36" cy="3" r="2.8" fill="#ff7ad9"/><circle cx="10" cy="7" r="2.1" fill="#7ae8ff"/><circle cx="62" cy="7" r="2.1" fill="#7ae8ff"/></svg>${pp(14)}`,
 extra:[[16,40],[200,56],[26,170],[196,156],[112,22],[54,128],[176,104]].map(([x,y])=>`<i class="twk" data-k="tw" style="left:${x}px;top:${y}px"></i>`).join(''),
 play(r,t){const gem=$(r,'gem')[0],gs=back(seg(t,0,.4),2.2),T=.9,sq=damp(t-T,3,7),sq2=damp(t-T-.05,3,7);
  gem.style.transform=`rotate(45deg) scale(${t<T?gs:1+.06*sq2},${t<T?gs:1-.09*sq2})`;
  const ic=$(r,'ic')[0];ic.style.opacity=seg(t,.15,.4);ic.style.transform=`scale(${t<T+.05?1:1-.06*sq2})`;
  const cw=$(r,'cw')[0];let y;
  if(t<.62)y=-125+97*eo(seg(t,.3,.62));else if(t<.76)y=-28-8*eo(seg(t,.62,.76));else if(t<T)y=-36+36*ei2(seg(t,.76,T));else y=-1.6*seg(t,1.8,2.4)*Math.sin((t-1.8)*2);
  cw.style.opacity=seg(t,.3,.36);cw.style.transform=`translateY(${y}px) scale(${t<T?(t>.76?.94:1):1+.14*sq},${t<T?(t>.76?1.08:1):1-.2*sq})`;
  ringFx($(r,'sk')[0],t,T,.6,.4,2,1);
  const ry=$(r,'ry')[0];ry.style.opacity=t<T?0:.55+.45*Math.exp(-4*(t-T));ry.style.transform=`rotate(${t*14}deg) scale(${t<T?.6:1+.25*Math.exp(-5*(t-T))})`;
  burst($(r,'sp'),t,T,{y:-26,spread:Math.PI*2,dist:90,life:.8,seed:1000,size:1.2});
  $(r,'tw').forEach((e,i)=>{const v=t<1.2?0:Math.max(0,Math.sin(t*2.2+i*1.7));e.style.opacity=v;e.style.transform=`scale(${.5+v})`});
  $(r,'n')[0].style.backgroundPosition=`${-((t*50)%200)}% 0`;
  num(r,1000*eo(seg(t,.95,1.8)));pop(r,1.8,t,.18)}};

/* 段位：盾徽落下（专家/大师）或升起（宗师），军衔一道道弹上来 */
const CHEV=(n,c)=>Array.from({length:n},(_,i)=>`<g data-k="cv"><path d="M-17 ${37+i*9} L0 ${46+i*9} L17 ${37+i*9}" stroke="${c}" stroke-width="4.6" fill="none" stroke-linecap="round" stroke-linejoin="round"/></g>`).join('');
const SHIELD=(f,l)=>`<path d="M0 -69 L53 -53 L53 -5 Q53 37 0 65 Q-53 37 -53 -5 L-53 -53Z" fill="${f}" stroke="${l}" stroke-width="2.2"/><path d="M0 -62 L46 -48 L46 -6 Q46 31 0 57 Q-46 31 -46 -6 L-46 -48Z" fill="none" stroke="${l}" stroke-opacity=".35"/>`;
function rankPlay(r,t,o){const bd=$(r,'bd')[0],sq=damp(t-o.land,3,7);let tr,op;
 if(o.rise){const e=eo(seg(t,0,.55));tr=`translateY(${34*(1-e)}px) scale(${.9+.1*back(seg(t,0,.55),1.6)})`;op=seg(t,0,.25)}
 else{const p=seg(t,0,o.land);tr=t<o.land?`translateY(${-50+50*ei2(p)}px)`:`translateY(0) scale(${1+.08*sq},${1-.11*sq})`;op=seg(t,0,.08)}
 for(const k of ['bd','icw','ma']){const el=$(r,k)[0];el.style.transform=tr;el.style.transformOrigin='50% 100%'}
 bd.style.opacity=op;$(r,'icw')[0].style.opacity=op;
 $(r,'cv').forEach((g,i)=>{const st=o.cv+i*.12,p=seg(t,st,st+.3);g.setAttribute('transform',`translate(0 ${16*(1-back(p,2.4))})`);g.style.opacity=seg(t,st,st+.08)});
 num(r,o.n*eo(seg(t,.2,o.cv+.4)));pop(r,o.cv+.4,t)}
const RK={
 5:{tag:'EXPERT',txt:'<b>专家 · 5 场</b>：盾徽落下砸出一下压扁回弹，一道军衔从下面弹上来。皮革底加缝线边。',
  art:w=>`<svg class="badge" data-k="bd" viewBox="-75 -75 150 150">${SHIELD('rgba(30,16,6,.65)','#e6b880')}</svg><svg class="badge" data-k="ma" viewBox="-75 -75 150 150">${CHEV(1,'#e6b880')}</svg><div class="icw" data-k="icw">${I(w)}</div>`,
  play(r,t){rankPlay(r,t,{land:.34,cv:.55,n:10})}},
 20:{tag:'MASTER',txt:'<b>大师 · 20 场</b>：盾徽落下，两侧绶带像布一样先后展开（右边晚一点，展开后轻轻飘），两道军衔依次弹上来。',
  art:w=>`<svg class="badge" data-k="bd" viewBox="-75 -75 150 150"><g data-k="rbL"><path d="M-47 18 L-73 10 L-73 26 L-99 34 L-91 24 L-99 14 L-73 6" fill="#355a80" stroke="#8fc6ff" stroke-width="1.2"/></g><g data-k="rbR"><path d="M47 18 L73 10 L73 26 L99 34 L91 24 L99 14 L73 6" fill="#355a80" stroke="#8fc6ff" stroke-width="1.2"/></g>${SHIELD('rgba(10,22,38,.75)','#8fc6ff')}</svg><svg class="badge" data-k="ma" viewBox="-75 -75 150 150">${CHEV(2,'#8fc6ff')}</svg><div class="icw" data-k="icw">${I(w)}</div>`,
  play(r,t){rankPlay(r,t,{land:.34,cv:.62,n:30});
   [['rbL',.42,-47],['rbR',.5,47]].forEach(([k,st,ox],j)=>{const p=back(seg(t,st,st+.38),1.6),wv=seg(t,1.2,1.8)*Math.sin(t*2.4+j)*.05;$(r,k)[0].setAttribute('transform',`translate(${ox} 0) scale(${Math.max(0,p)+wv} 1) translate(${-ox} 0)`)})}},
 50:{tag:'GRANDMASTER',txt:'<b>宗师 · 50 场</b>：盾徽带着金色光晕从下方升起，三道金军衔依次弹上来，小王冠落到盾顶一压一弹，四颗星轮流闪烁。',
  art:w=>`<div class="aura" data-k="au"></div><svg class="badge" data-k="bd" viewBox="-75 -75 150 150">${SHIELD('rgba(38,10,58,.8)','#f3cf74')}${[[-45,-45],[45,-45],[-61,-1],[61,-1]].map(([x,y])=>`<path data-k="star" d="M${x} ${y-6} L${x+1.8} ${y-1.8} L${x+6} ${y} L${x+1.8} ${y+1.8} L${x} ${y+6} L${x-1.8} ${y+1.8} L${x-6} ${y} L${x-1.8} ${y-1.8}Z" fill="#f3cf74" style="transform-box:fill-box;transform-origin:center"/>`).join('')}</svg>
   <svg class="badge" data-k="ma" viewBox="-75 -75 150 150">${CHEV(3,'#f3cf74')}<g data-k="cr"><path d="M-11 -62 L-9 -73 L0 -67 L9 -73 L11 -62Z" fill="#f3cf74" stroke="#fff3c8" stroke-width=".8"/></g></svg><div class="icw" data-k="icw">${I(w)}</div>`,
  play(r,t){rankPlay(r,t,{rise:1,land:.55,cv:.55,n:70});
   $(r,'au')[0].style.opacity=seg(t,0,.5)*(.7+.3*Math.sin(t*2));
   const c=$(r,'cr')[0],T=1.12,sq=damp(t-T,3,7),y=t<.95?-30:t<T?-30+30*ei2(seg(t,.95,T)):0;
   c.style.opacity=seg(t,.95,1.02);c.setAttribute('transform',`translate(0 ${y}) translate(0 -62) scale(${t<T?1:1+.15*sq} ${t<T?1:1-.22*sq}) translate(0 62)`);
   $(r,'star').forEach((s,i)=>{const v=t<1.25?0:Math.max(0,Math.sin(t*2.4-i*1.57));s.style.opacity=.35+.65*v;s.style.transform=`scale(${.7+.5*v})`})}},
};


return {K,RK,I,NM}})();
const WXDEFS='<svg width="0" height="0" style="position:absolute"><defs><linearGradient id="lfg" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#a87c26"/><stop offset=".5" stop-color="#ffe9a0"/><stop offset="1" stop-color="#d9a945"/></linearGradient><radialGradient id="bz" cx="40%" cy="35%"><stop offset="0" stop-color="#f0c58a"/><stop offset=".6" stop-color="#9a6230"/><stop offset="1" stop-color="#5b3616"/></radialGradient></defs></svg><script src="cards/holo.js"></script><script src="cards/faces.js"></script><script>';
const WXKILL=[10,25,50,100,200,300,500,1000],WXRANK=[10,30,70],WXRKEY={10:5,30:20,70:50};   // 段位卡门槛 专家10/大师30/宗师70；RK 和样式类仍按 5/20/50 编号
const wxStep=(a,n)=>a.filter(x=>x<=n).pop()||a[0];
function wxFace(kind,d){const rank=kind==='weapon_rank',n=wxStep(rank?WXRANK:WXKILL,+d.need||0),s=rank?WX.RK[WXRKEY[n]]:WX.K[n],cls=(rank?'r'+WXRKEY[n]:'k'+n);
 const w=/^T8_[A-Z0-9_]+$/.test(String(d.weapon||''))?d.weapon:'',st=rank?[['Kills',d.kills||0],['Battles',d.battles||0],['First',md(d.first)]]
  :[d.top_ip?['Top IP',Math.floor(d.top_ip)]:['Kills',d.kills||0],d.fame?['Fame',M(d.fame)]:['Battles',d.battles||0],['First',md(d.first)]];
 if(!document.getElementById('wxdefs'))document.body.insertAdjacentHTML('beforeend',`<svg id="wxdefs" width="0" height="0" style="position:absolute" aria-hidden="true">${WXDEFS}</svg>`);
 return `<div class="cf wx ${cls}${rank?' rk':''}" data-wx="${cls}" style="--n:3"><div class="pn"><div class="tex"></div>${cls==='r5'?'<div class="stitch"></div>':''}${s.extra||''}
 <div class="wh"><span class="wtg">${s.tag}</span><span>${md(d.at)}</span></div>
 <div class="art">${w?s.art(w):''}</div><div class="num"><b data-k="n">${n}</b><small>${rank?'BATTLES':'KILLS'}</small></div>
 <div class="wp">${esc(w?WX.NM(w):String(d.weapon||''))}</div><div class="pl">${esc(d.name||'')}</div>
 <div class="st">${st.map(([k,v])=>`<div><small>${k}</small><b>${esc(v)}</b></div>`).join('')}</div></div>${deco()}</div>`}
REC.weapon_kill=(t,d)=>wxFace('weapon_kill',d);
REC.weapon_rank=(t,d)=>wxFace('weapon_rank',d);
/* ═══ 战坐卡（战争坐骑出勤 5/20/50/100；定稿 _blindbox_design/战坐奶妈卡设计.html）：data-wx="wm5…wm100"，由下面的 WXRUN 播放。坐骑图标是官方方形图标，套本档金属方框 ═══ */
const WMT=(()=>{
const DEFS='<linearGradient id="v3iron" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#d8d2ca"/><stop offset=".35" stop-color="#6a625a"/><stop offset=".55" stop-color="#b4aba0"/><stop offset="1" stop-color="#2a2420"/></linearGradient> <radialGradient id="v3skin" cx="45%" cy="40%"><stop offset="0" stop-color="#f4e2c0"/><stop offset=".7" stop-color="#c8a274"/><stop offset="1" stop-color="#8a6236"/></radialGradient> <linearGradient id="v3bronze" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#ffd8a8"/><stop offset=".4" stop-color="#a8622a"/><stop offset=".6" stop-color="#e9a86a"/><stop offset="1" stop-color="#4e2410"/></linearGradient> <linearGradient id="v3stone" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#6a5e58"/><stop offset="1" stop-color="#2a2220"/></linearGradient> <linearGradient id="v3gold" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff6c8"/><stop offset=".3" stop-color="#e0b04a"/><stop offset=".5" stop-color="#fff0b0"/><stop offset=".72" stop-color="#a87c26"/><stop offset="1" stop-color="#5a3a0a"/></linearGradient> <radialGradient id="v3medal" cx="40%" cy="35%"><stop offset="0" stop-color="#fff3c0"/><stop offset=".55" stop-color="#c8962a"/><stop offset="1" stop-color="#5a3a0a"/></radialGradient> <linearGradient id="v3crim" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#5a0606"/><stop offset=".5" stop-color="#c8202a"/><stop offset="1" stop-color="#5a0606"/></linearGradient> <linearGradient id="v3ivory" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fffaf0"/><stop offset="1" stop-color="#c8b48a"/></linearGradient> <linearGradient id="v3linen" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fffaf2"/><stop offset="1" stop-color="#d6c8b4"/></linearGradient> <linearGradient id="v3glass" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#fff" stop-opacity=".35"/><stop offset=".25" stop-color="#fff" stop-opacity=".06"/><stop offset=".8" stop-color="#fff" stop-opacity=".04"/><stop offset="1" stop-color="#fff" stop-opacity=".3"/></linearGradient> <linearGradient id="v3liq" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#9affd8"/><stop offset=".5" stop-color="#20c88a"/><stop offset="1" stop-color="#0a5a40"/></linearGradient> <linearGradient id="v3petal" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stop-color="#5ab8d8"/><stop offset=".6" stop-color="#d8f6ff"/><stop offset="1" stop-color="#ffffff"/></linearGradient> <linearGradient id="v3petal2" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stop-color="#ff9ad6" stop-opacity=".9"/><stop offset=".55" stop-color="#ffe8f6"/><stop offset="1" stop-color="#ffffff"/></linearGradient> <linearGradient id="v3feather" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#fffdf4"/><stop offset=".7" stop-color="#fff0c0"/><stop offset="1" stop-color="#e6c870"/></linearGradient> <clipPath id="v3fc"><rect x="18" y="54" width="84" height="84" rx="12"/><rect x="50" y="30" width="20" height="28"/></clipPath>';
const C=(x,a=0,b=1)=>Math.min(b,Math.max(a,x)),seg=(t,a,b)=>C((t-a)/(b-a));
const eo=x=>1-Math.pow(1-x,3),ei=x=>x*x*x,ei2=x=>x*x,eio=x=>x<.5?4*x*x*x:1-Math.pow(-2*x+2,3)/2;
const back=(x,s=1.9)=>{if(x<=0)return 0;x-=1;return 1+(s+1)*x*x*x+s*x*x};
const damp=(t,f=3,k=7)=>t<0?0:Math.exp(-k*t)*Math.cos(2*Math.PI*f*t);
const kick=(t,f=6,k=9)=>t<0?0:Math.exp(-k*t)*Math.sin(2*Math.PI*f*t);
const rnd=s=>{let h=Math.imul(s^0x9e3779b9,2654435761);h^=h>>>15;h=Math.imul(h,2246822507);h^=h>>>13;return (h>>>0)/4294967296};
const PT=(r,a)=>[Math.cos(a)*r,Math.sin(a)*r];
const $=(r,k)=>r._c[k]||(r._c[k]=[...r.querySelectorAll(`[data-k="${k}"]`)]);
const pp=(n,k='sp')=>Array.from({length:n},()=>`<i class="pp" data-k="${k}"></i>`).join('');
function num(r,v){const b=$(r,'n')[0],s=String(Math.round(v));if(b.textContent!==s)b.textContent=s}
function pop(r,t0,t,amp=.22){const b=$(r,'n')[0],d=t<t0?0:damp(t-t0,2.6,6);b.style.transform=`scale(${1+amp*d},${1-amp*.6*d})`}
function burst(els,t,t0,{x=0,y=0,a0=-Math.PI/2,spread=Math.PI*2,dist=50,life=.6,seed=1,size=1,grav=18}={}){
 els.forEach((e,i)=>{const p=seg(t,t0,t0+life*(.7+.3*rnd(seed+i*7)));if(t<t0||p>=1){e.style.opacity=0;return}
  const a=a0+(rnd(seed+i)-.5)*spread,d=dist*(.45+.55*rnd(seed+i*3))*eo(p),[dx,dy]=PT(d,a);
  e.style.opacity=(1-p)*(1-p);e.style.transform=`translate(${x+dx}px,${y+dy+grav*p*p}px) scale(${size*(1-.6*p)})`})}
function ringFx(el,t,t0,dur,s0,s1,o0=.9){const p=seg(t,t0,t0+dur);el.style.opacity=t<t0||p>=1?0:o0*(1-p);el.style.transform=`scale(${s0+(s1-s0)*eo(p)})`}
const art=r=>r.querySelector('.art');
function shell(cls,tag,date,artHtml,n,unit,line1,line2,st,extra=''){
 return `<div class="cf wx v3 ${cls}" data-wx="${cls}" style="--n:3"><div class="pn"><div class="tex"></div>${extra}
 <div class="wh"><span class="wtg">${tag}</span><span>${date}</span></div>
 <div class="art">${artHtml}</div><div class="num"><b data-k="n">${n}</b><small>${unit}</small></div>
 <div class="wp">${line1}</div><div class="pl">${esc(line2)}</div>
 <div class="st">${st.map(([k,v])=>`<div><small>${k}</small><b>${esc(v)}</b></div>`).join('')}</div></div>${deco()}</div>`}
const WIN=(src,sz,{dy=0,k='',ix=0,iy=0,c=''}={})=>`<div class="win ${c}"${k?` data-k="${k}"`:''} style="--s:${sz}px;--dy:${dy}px;--ix:${ix}%;--iy:${iy}%"><img src="${src}" alt=""></div>`;
const MIC=(m,sz=62,o)=>WIN(`icons/${m}.png`,sz,o),SIC=(w,sz=68,o)=>WIN(`icons/elder/${w}@4.png`,sz,o);

/* ═════════ 战坐卡 ═════════ */
const WM={};
/* 5 · 铁蹄：铁蹄铁从高处砸进土里（越落越快，落地压扁、扬尘），五颗钉一颗颗钉进去，每钉一下火花一溅、卡一震 */
WM[5]={tag:'IRON SHOE',zh:'铁蹄',
 art:m=>{const holes=[[-37,-6],[-35,18],[37,-6],[35,18],[0,-46]];
  return `<div class="ring dust fx" data-k="dust"></div><div class="shoe" data-k="shoe"><svg viewBox="-68 -68 136 136">
   <path d="M-46 46 L-48 -4 C-48 -42 -24 -58 0 -58 C24 -58 48 -42 48 -4 L46 46 L28 46 L30 -4 C30 -28 16 -39 0 -39 C-16 -39 -30 -28 -30 -4 L-28 46Z" fill="url(#v3iron)" stroke="#1a1512" stroke-width="2"/>
   <path d="M-39 40 L-40 -4 C-40 -34 -20 -49 0 -49 C20 -49 40 -34 40 -4 L39 40" fill="none" stroke="rgba(0,0,0,.45)" stroke-width="2.4" stroke-dasharray="2 3"/>
   <path d="M-46 46 L-48 -4 C-48 -42 -24 -58 0 -58" fill="none" stroke="rgba(255,255,255,.45)" stroke-width="1.2"/>
   ${holes.map(([x,y],i)=>`<g data-k="nl" data-i="${i}" transform="translate(${x} ${y})"><rect x="-4.5" y="-4.5" width="9" height="9" rx="1.5" fill="#e8e2da" stroke="#2a221c" stroke-width="1.2"/><rect x="-2" y="-2" width="4" height="4" fill="#8a8076"/></g>`).join('')}
  </svg><div style="position:absolute;left:50%;top:57%;width:0;height:0">${MIC(m,58)}</div></div>${pp(10)}`},
 times:[.62,.8,.98,1.16,1.42],
 play(r,t){const T=this.times,sh=$(r,'shoe')[0],p=seg(t,0,.36),sq=damp(t-.36,3.2,8);
  sh.style.opacity=seg(t,0,.08);sh.style.transform=t<.36?`translateY(${-70+70*ei2(p)}px) rotate(${-8*(1-p)}deg) scale(.95,1.06)`:`scale(${1+.1*sq},${1-.14*sq})`;
  ringFx($(r,'dust')[0],t,.36,.6,.6,1.5,.8);let shake=kick(t-.36,7,10)*2.6,n=0;
  $(r,'nl').forEach((g,i)=>{const big=i===4,q=seg(t,T[i]-.12,T[i]);const raise=t<T[i]-.12?0:t<T[i]?(1-ei(q)):0;
   g.style.opacity=t<T[i]-.12?0:1;g.setAttribute('transform',g.getAttribute('transform').replace(/ scale\([^)]*\)/,'')+` scale(${1+1.6*raise+(t>=T[i]?.25*damp(t-T[i],4,12):0)})`);
   if(t>=T[i])n++;shake+=kick(t-T[i],8,14)*(big?3.4:1.4)});
  art(r).style.transform=`translateX(${shake}px)`;let last=-1;T.forEach((x,i)=>{if(t>=x)last=i});
  const H=[[-37,-6],[-35,18],[37,-6],[35,18],[0,-46]];
  if(last>=0)burst($(r,'sp'),t,T[last],{x:H[last][0],y:H[last][1],dist:last===4?40:24,life:.45,seed:last*17+3});else burst($(r,'sp'),t,99);
  num(r,n);pop(r,T[4],t,.25)}};
/* 20 · 战鼓：两根鼓槌先往后抡（预备），左右交替砸下四下，第四下双槌齐落最重；每下鼓面一凹、声波一圈、数字跳 5 */
WM[20]={tag:'WAR DRUM',zh:'战鼓',
 art:m=>{const st=Array.from({length:14},(_,i)=>{const [x,y]=PT(57,i/14*Math.PI*2);return `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="2.6" fill="url(#v3gold)" stroke="#3a1a08" stroke-width=".6"/>`}).join('');
  const lace=Array.from({length:14},(_,i)=>{const a=i/14*Math.PI*2,b=(i+.5)/14*Math.PI*2,[x1,y1]=PT(61,a),[x2,y2]=PT(72,b),[x3,y3]=PT(61,a+Math.PI*2/14);return `M${x1.toFixed(1)} ${y1.toFixed(1)}L${x2.toFixed(1)} ${y2.toFixed(1)}L${x3.toFixed(1)} ${y3.toFixed(1)}`}).join('');
  const stick=`<svg viewBox="-8 -8 90 16"><rect x="0" y="-3" width="72" height="6" rx="3" fill="url(#v3bronze)" stroke="#2a1004" stroke-width=".8"/><circle cx="76" cy="0" r="7" fill="#f2e0c4" stroke="#6a4a2a" stroke-width="1"/><rect x="0" y="-4" width="16" height="8" rx="2" fill="#3a1a0c"/></svg>`;
  return `<div class="ring wave fx" data-k="wv"></div><div class="ring wave fx" data-k="wv"></div><div class="ring wave fx" data-k="wv"></div><div class="ring wave fx" data-k="wv"></div>
   <div class="drum" data-k="drum"><svg viewBox="-75 -75 150 150"><path d="${lace}" fill="none" stroke="#d8b48a" stroke-width="1.6"/><circle r="72" fill="none" stroke="#6a3416" stroke-width="3"/>
    <circle r="64" fill="url(#v3bronze)" stroke="#2a1004" stroke-width="1.5"/><circle r="54" fill="url(#v3skin)" data-k="skin"/><circle r="54" fill="none" stroke="rgba(60,30,10,.4)" stroke-width="5"/><path d="M-31 -31 L-47 -47 M31 -31 L47 -47 M-31 31 L-47 47 M31 31 L47 47" stroke="#e9cfa6" stroke-width="2.6" stroke-linecap="round"/><path d="M-31 -31 L-47 -47 M31 -31 L47 -47 M-31 31 L-47 47 M31 31 L47 47" stroke="#6a4a2a" stroke-width=".8" stroke-dasharray="2 2"/>${st}</svg>${MIC(m,64)}</div>
   <div class="stk" data-k="sa" style="left:${50}%;top:50%">${stick}</div><div class="stk" data-k="sb" style="left:50%;top:50%">${stick}</div>${pp(12)}`},
 hits:[.5,.78,1.06,1.4],
 play(r,t){const H=this.hits,drum=$(r,'drum')[0];drum.style.opacity=seg(t,0,.15);
  let sq=0,shake=0;H.forEach((h,i)=>{const big=i===3;sq+=damp(t-h,4,10)*(big?1.6:1);shake+=kick(t-h,7,12)*(big?3:1.3)});
  drum.style.transform=`scale(${(t<.15?.8+.2*eo(seg(t,0,.15)):1)*(1-.05*Math.max(0,sq))})`;
  /* 鼓槌：从右上（a）和左上（b）抡下；每根有自己的节奏 */
  const ang=(t,hs,up)=>{for(const h of hs){if(t>=h-.2&&t<h)return up*(1-ei(seg(t,h-.2,h)));if(t>=h&&t<h+.28)return up*eo(seg(t,h,h+.28))}return up};
  const sa=$(r,'sa')[0],sb=$(r,'sb')[0];
  const A=ang(t,[H[0],H[2],H[3]],-70),B=ang(t,[H[1],H[3]],-70);
  sa.style.transform=`translate(58px,-62px) rotate(${118+A}deg)`;sb.style.transform=`translate(-58px,-62px) scale(-1,1) rotate(${118+B}deg)`;
  sa.style.opacity=sb.style.opacity=seg(t,.05,.2);
  $(r,'wv').forEach((w,i)=>ringFx(w,t,H[i],.6,.7,i===3?1.9:1.45,i===3?1:.75));
  art(r).style.transform=`translate(${shake}px,${Math.abs(shake)*.4}px)`;
  let last=-1;H.forEach((x,i)=>{if(t>=x)last=i});
  if(last>=0)burst($(r,'sp'),t,H[last],{dist:last===3?70:40,life:.55,seed:last*11+20,spread:Math.PI*2,size:last===3?1.3:1});else burst($(r,'sp'),t,99);
  num(r,Math.min(20,(last+1)*5));pop(r,H[3],t,.28)}};
/* 50 · 破城：城门落下铁栅，攻城槌撞三下（前两下撞出裂纹、栅栏变形，第三下前停一拍），第三下城门崩开：铁条四散、门后的光喷出来，坐骑徽章从光里冲出 */
WM[50]={tag:'SIEGE',zh:'破城',
 art:m=>{const bars=[];for(let i=0;i<7;i++)bars.push(`<rect data-k="bv" data-i="${i}" x="${-42+i*14-2.5}" y="-36" width="5" height="96" rx="1" fill="#4a4440" stroke="#1a1614" stroke-width=".8"/>`);
  for(let j=0;j<4;j++)bars.push(`<rect data-k="bh" data-i="${j}" x="-46" y="${-24+j*22-2}" width="92" height="4" rx="1" fill="#3a3430" stroke="#1a1614" stroke-width=".8"/>`);
  const blocks=Array.from({length:9},(_,i)=>{const a=Math.PI+i/8*Math.PI,[x1,y1]=PT(52,a),[x2,y2]=PT(66,a);return `<line x1="${x1.toFixed(1)}" y1="${(y1-8).toFixed(1)}" x2="${x2.toFixed(1)}" y2="${(y2-8).toFixed(1)}" stroke="#1a1412" stroke-width="1.4"/>`}).join('');
  return `<div class="rays" data-k="ry"></div><div class="lite" data-k="lt"></div><div style="width:0;height:0" data-k="mw">${MIC(m,68)}</div>
   <div class="gate" data-k="gate"><svg viewBox="-70 -73 140 146">
    <path d="M-66 70 L-66 -8 A66 66 0 0 1 66 -8 L66 70 L52 70 L52 -8 A52 52 0 0 0 -52 -8 L-52 70Z" fill="url(#v3stone)" stroke="#120e0c" stroke-width="2"/>${blocks}
    <line x1="-66" y1="20" x2="-52" y2="20" stroke="#120e0c" stroke-width="1.4"/><line x1="66" y1="20" x2="52" y2="20" stroke="#120e0c" stroke-width="1.4"/><line x1="-66" y1="46" x2="-52" y2="46" stroke="#120e0c" stroke-width="1.4"/><line x1="66" y1="46" x2="52" y2="46" stroke="#120e0c" stroke-width="1.4"/>
    <g data-k="port">${bars.join('')}</g>
    ${['M-8 -10 L-2 4 L-12 14 L-6 26','M10 2 L4 14 L16 24','M-30 -20 L-18 -6 L-26 6'].map(d=>`<path data-k="ck" pathLength="1" d="${d}" fill="none" stroke="#ffb27a" stroke-width="2" stroke-linecap="round" style="filter:drop-shadow(0 0 3px #ff7a3a)"/>`).join('')}
   </svg></div>${pp(16)}`},
 hits:[.55,.92,1.42],
 play(r,t){const H=this.hits,gate=$(r,'gate')[0];gate.style.opacity=seg(t,0,.12);
  /* 镜头：每下撞击前往后收一点（预备），撞上猛推 */
  let push=0,shake=0;H.forEach((h,i)=>{const pre=seg(t,h-.16,h);push+=t<h&&t>h-.16?-.03*Math.sin(Math.PI*pre/1):0;push+=damp(t-h,3,9)*(i===2?0:.04);shake+=kick(t-h,7,11)*(i===2?4.5:2)});
  gate.style.transform=`scale(${1+push})`;
  $(r,'ck').forEach((c,i)=>{c.style.strokeDasharray=1;c.style.strokeDashoffset=1-eo(seg(t,H[Math.min(i,1)],H[Math.min(i,1)]+.2))});
  const BR=t>=H[2];
  $(r,'bv').concat($(r,'bh')).forEach((b,i)=>{const p=seg(t,H[2],H[2]+.7);
   if(!BR){const bend=(t>H[1]?1:0)*Math.sin(i*1.7)*1.5;b.setAttribute('transform',`rotate(${bend})`);b.style.opacity=1;return}
   const a=rnd(i*13+5)*Math.PI*2,d=110*eo(p),rot=(rnd(i*7)-.5)*240*p;b.setAttribute('transform',`translate(${(Math.cos(a)*d).toFixed(1)} ${(Math.sin(a)*d+60*p*p).toFixed(1)}) rotate(${rot.toFixed(1)})`);b.style.opacity=1-p});
  $(r,'ck').forEach(c=>c.style.opacity=BR?1-seg(t,H[2],H[2]+.3):1);
  const lt=$(r,'lt')[0],lp=seg(t,H[2]-.02,H[2]+.25);lt.style.opacity=BR?Math.min(1,lp*1.4)*(.75+.25*Math.sin(t*4)):(t>H[0]?.15+.15*seg(t,H[0],H[2]):0);lt.style.transform=`scale(${BR?.6+.6*eo(lp):.5})`;
  const ry=$(r,'ry')[0];ry.style.opacity=BR?seg(t,H[2],H[2]+.4):0;ry.style.transform=`rotate(${(t*14).toFixed(1)}deg)`;
  const mw=$(r,'mw')[0],mp=seg(t,H[2]+.05,H[2]+.45);mw.style.opacity=BR?1:0;mw.style.transform=`translateY(-6px) scale(${BR?.4+.75*back(mp,2.4)-.15*seg(t,H[2]+.45,H[2]+.7):.4})`;mw.style.zIndex=3;
  art(r).style.transform=`translate(${shake}px,${shake*.5}px)`;
  burst($(r,'sp'),t,H[2],{y:-6,dist:90,life:.8,seed:50,size:1.4,spread:Math.PI*2});
  num(r,BR?50*eo(seg(t,H[2],H[2]+.5)):(t>H[1]?30:t>H[0]?15:0));pop(r,H[2]+.5,t,.25)}};
/* 100 · 号令猛犸：先暗下来，号角三声（三圈金光从中心推出去）；巨大的猛犸金章从“镜头前”砸进画面（越来越快），落定一压、金屑炸开；
   两面红色战旗左右落下展开，外圈 24 颗金珠顺时针点亮，王冠最后落到章顶弹一下；之后背后放射光慢转、象牙上的高光隔几秒扫一次 */
const MAMHEAD=`<g>
 <path d="M-24 -16 C-44 -24 -52 -2 -42 12 C-36 20 -27 14 -23 6Z" fill="url(#v3gold)" stroke="#4a2a06" stroke-width="1.2"/>
 <path d="M24 -16 C44 -24 52 -2 42 12 C36 20 27 14 23 6Z" fill="url(#v3gold)" stroke="#4a2a06" stroke-width="1.2"/>
 <path d="M-26 -8 C-30 -32 -14 -42 0 -42 C14 -42 30 -32 26 -8 C24 6 14 14 8 18 L-8 18 C-14 14 -24 6 -26 -8Z" fill="url(#v3gold)" stroke="#4a2a06" stroke-width="1.4"/>
 <path d="M-14 -30 C-6 -36 6 -36 14 -30" fill="none" stroke="rgba(255,255,255,.6)" stroke-width="1.4"/>
 <path d="M-7 16 C-8 30 -6 40 -2 47 C0 51 6 49 5 45 C2 37 2 27 7 16Z" fill="url(#v3gold)" stroke="#4a2a06" stroke-width="1.2"/>
 <path d="M-2 22 h5 M-2 28 h5 M-1 34 h5 M0 40 h4" stroke="#7a5212" stroke-width=".9"/>
 <path data-k="tusk" d="M-10 12 C-24 22 -32 38 -22 48 C-21 40 -15 30 -5 19Z" fill="url(#v3ivory)" stroke="#6a5226" stroke-width="1"/>
 <path data-k="tusk" d="M10 12 C24 22 32 38 22 48 C21 40 15 30 5 19Z" fill="url(#v3ivory)" stroke="#6a5226" stroke-width="1"/>
 <circle cx="-11" cy="-6" r="2.4" fill="#3a0a0a"/><circle cx="11" cy="-6" r="2.4" fill="#3a0a0a"/>
</g>`;
WM[100]={tag:'COMMAND',zh:'号令猛犸',
 art:m=>{const beads=Array.from({length:24},(_,i)=>{const h=57,q=(i/24*8+1)%8,[x,y]=q<2?[-h+q*h,-h]:q<4?[h,-h+(q-2)*h]:q<6?[h-(q-4)*h,h]:[-h,h-(q-6)*h];return `<circle data-k="bd" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="2.6"/>`}).join('');
  const flag=s=>`<svg viewBox="0 0 44 120" style="left:${s<0?-92:48}px"><path d="M0 0H44V96L22 118L0 96Z" fill="url(#v3crim)" stroke="#ffd36a" stroke-width="1.6"/><path d="M5 5H39V93L22 110L5 93Z" fill="none" stroke="#ffd36a" stroke-width=".8" stroke-dasharray="2 2"/><path d="M22 40 L28 52 L22 64 L16 52Z" fill="#ffd36a"/><circle cx="22" cy="24" r="5" fill="none" stroke="#ffd36a" stroke-width="1.4"/></svg>`;
  return `<div class="rays" data-k="ry"></div><div class="bnr" data-k="fl" data-s="-1">${flag(-1)}</div><div class="bnr" data-k="fl" data-s="1">${flag(1)}</div>
   <div class="ring flash fx" data-k="hr"></div><div class="ring flash fx" data-k="hr"></div><div class="ring flash fx" data-k="hr"></div><div class="ring flash fx" data-k="fls"></div>
   <div class="med" data-k="med"><svg viewBox="-66 -66 132 132"><path d="M-50 -64 H50 L64 -50 V50 L50 64 H-50 L-64 50 V-50Z" fill="url(#v3medal)" stroke="#3a1a04" stroke-width="2"/><path d="M-48 -60 H48 L60 -48 V48 L48 60 H-48 L-60 48 V-48Z" fill="none" stroke="#fff3c0" stroke-width="1" opacity=".7"/>
    <rect x="-50" y="-50" width="100" height="100" rx="6" fill="#5a0a0a" stroke="url(#v3gold)" stroke-width="2.5"/><rect x="-50" y="-50" width="100" height="100" rx="6" fill="url(#v3crim)" opacity=".55"/>
    <g class="bds" fill="#6a4a12">${beads}</g></svg>${MIC(m,86)}<div class="tglint fx" style="opacity:1"><i data-k="tg"></i></div></div>
   <div class="crown" data-k="cr"><svg viewBox="0 0 56 30"><path d="M3 28 L6 8 L16 18 L28 2 L40 18 L50 8 L53 28Z" fill="url(#v3gold)" stroke="#4a2a06" stroke-width="1.3"/><circle cx="28" cy="16" r="3.2" fill="#c8202a" stroke="#ffe9a0" stroke-width=".8"/><circle cx="6" cy="7" r="2.4" fill="#fff0b0"/><circle cx="28" cy="2.4" r="2.4" fill="#fff0b0"/><circle cx="50" cy="7" r="2.4" fill="#fff0b0"/><rect x="3" y="24" width="50" height="4" fill="#a87c26"/></svg></div>${pp(18)}`},
 extra:'<div class="gsh"><i data-k="gs"></i></div>',
 play(r,t){const L=.95;/* 金章落定时刻 */
  $(r,'hr').forEach((h,i)=>ringFx(h,t,.08+i*.2,.55,.3,1.6,.65));
  const med=$(r,'med')[0],p=seg(t,.62,L),sq=damp(t-L,3,7);
  med.style.opacity=t<.62?0:Math.min(1,seg(t,.62,.72)*1.2);
  med.style.transform=t<L?`scale(${3.2-2.2*ei(p)}) rotate(${-24*(1-p)}deg)`:`scale(${1+.1*sq},${1-.12*sq})`;
  ringFx($(r,'fls')[0],t,L,.5,1,1.7,1);
  art(r).style.transform=`translate(${kick(t-L,7,8)*4}px,${kick(t-L,5,8)*3}px)`;
  burst($(r,'sp'),t,L,{dist:84,life:.85,seed:100,size:1.4});
  $(r,'fl').forEach((f,i)=>{const s=+f.dataset.s,st=L+.12+i*.12,fp=back(seg(t,st,st+.45),1.8),sway=t>st+.45?Math.sin(t*1.8+i*1.4)*2.2:0;const sv=f.firstChild;sv.style.transform=`scaleY(${Math.max(.01,fp)}) rotate(${(sway+(1-seg(t,st,st+.6))*s*6).toFixed(2)}deg)`;sv.style.opacity=t<st?0:1});
  $(r,'bd').forEach((b,i)=>{const s=L+.3+i*.03,on=t>=s,hot=on&&t<s+.12;b.setAttribute('fill',hot?'#ffffff':on?'#ffd36a':'#6a4a12');b.style.filter=on?`drop-shadow(0 0 ${hot?5:2}px #ffd36a)`:''});
  const cr=$(r,'cr')[0],cs=L+1.05,cp=seg(t,cs-.25,cs);cr.style.opacity=t<cs-.25?0:1;cr.style.transform=t<cs?`translateY(${-40*(1-ei2(cp))}px)`:`translateY(0) scale(${1+.12*damp(t-cs,3,9)},${1-.16*damp(t-cs,3,9)})`;
  const ry=$(r,'ry')[0];ry.style.opacity=seg(t,L,L+.6);ry.style.transform=`rotate(${(t*7).toFixed(1)}deg) scale(${.7+.3*eo(seg(t,L,L+.8))})`;
  const g=t<L+1.4?-1:(t-L-1.4)%3.8,gp=seg(g,0,.6);$(r,'tg')[0].style.transform=`translateX(${g<0?-200:-120+520*eio(gp)}%) skewX(-18deg)`;
  const gt=t<L+.5?-1:(t-L-.5)%4,gq=seg(gt,0,.6);$(r,'gs')[0].style.transform=`translateX(${gt<0?-150:-150+420*eio(gq)}%)`;
  num(r,100*eo(seg(t,L,L+.7)));pop(r,L+.7,t,.25)}};

const MNAME={MAMMOTH:'COMMAND MAMMOTH',SWAMPDRAGON:'FLAME BASILISK',ARMORED_SWAMPDRAGON:'VENOM BASILISK',SIEGE_BALLISTA:'SIEGE BALLISTA',RHINO_SEASON:'BATTLE RHINO',TOWER_CHARIOT:'TOWER CHARIOT',ARMORED_EAGLE:'WAR EAGLE',BEETLE:'COLOSSUS BEETLE',BEHEMOTH:'BEHEMOTH',ENT:'ANCIENT ENT',BATTLESPIDER:'HORSEEATER',BASTION:'BASTION',JUGGERNAUT:'JUGGERNAUT',TANKBEETLE:'PHALANX BEETLE'};
const mkey=m=>String(m||'').replace(/^UNIQUE_MOUNT_|^T\d_MOUNT_/,'').replace(/_BATTLE$/,'').replace(/_(GOLD|SILVER|CRYSTAL|BRONZE)$/,'');
const mshort=m=>MNAME[mkey(m)]||'BATTLE MOUNT';
const mlong=m=>{const t=(/_(GOLD|SILVER|CRYSTAL|BRONZE)$/.exec(String(m||''))||[])[1];return (t?t+' ':'')+mshort(m)};
const STEP=[5,20,50,100];
function face(d){const n=STEP.filter(x=>x<=(+d.need||0)).pop()||5,s=WM[n],m=n===100?'T8_MOUNT_MAMMOTH_BATTLE':(/^[A-Z0-9_]*MOUNT[A-Z0-9_]*$/.test(String(d.mount||''))?d.mount:'T8_MOUNT_MAMMOTH_BATTLE');
 if(!document.getElementById('wmdefs'))document.body.insertAdjacentHTML('beforeend',`<svg id="wmdefs" width="0" height="0" style="position:absolute" aria-hidden="true"><defs>${DEFS}</defs></svg>`);
 return shell('wm'+n,s.tag,md(d.at),s.art(m),n,'BATTLES',n===100?'COMMAND MAMMOTH':mlong(m),d.name||'',[['Mount',mshort(m).split(' ').pop()],['Battles',d.battles||0],['First',md(d.first)]],s.extra||'')}
return {W:WM,face}})();
REC.war_mount=(t,d)=>WMT.face(d);
const WXRUN=new Map(),WXRM=matchMedia('(prefers-reduced-motion: reduce)').matches;let wxOn=false;
const wxSpec=cf=>{const w=cf.dataset.wx||'';if(w==='elp')return {play:ELP.play};if(/^wm\d+$/.test(w))return WMT.W[w.slice(2)];if(w==='kk')return {play:MK.kkPlay};if(w==='ak')return {play:MK.akPlay};const m=/^([kr])(\d+)$/.exec(w);return m?(m[1]==='k'?WX.K:WX.RK)[m[2]]:null};
function wxPose(cf,t){const s=wxSpec(cf);if(!s||!cf.querySelector('[data-k]'))return;cf._c=cf._c||{};try{s.play(cf,t)}catch(e){}}
function wxTick(now){let any=false;for(const [cf,v] of WXRUN){if(!cf.isConnected){WXRUN.delete(cf);wxIO.unobserve(cf);continue}
  if(v.vis&&v.t0!=null){any=true;wxPose(cf,(now-v.t0)/1000)}}
 if(any)requestAnimationFrame(wxTick);else wxOn=false}
const wxGo=()=>{if(!wxOn){wxOn=true;requestAnimationFrame(wxTick)}};
const wxIO=new IntersectionObserver(es=>es.forEach(e=>{const v=WXRUN.get(e.target);if(!v)return;v.vis=e.isIntersecting;
 if(e.isIntersecting&&v.t0==null&&!v.pack&&!WXRM)v.t0=performance.now();if(v.vis&&v.t0!=null)wxGo()}),{threshold:.35});
function wxAdd(cf){if(WXRUN.has(cf))return;cf._c={};wxPose(cf,99);WXRUN.set(cf,{t0:null,vis:false,pack:!!cf.closest('.jc')});wxIO.observe(cf)}
function wxStart(el){(el.matches?.('.cf[data-wx]')?[el]:[...el.querySelectorAll('.cf[data-wx]')]).forEach(cf=>{wxAdd(cf);const v=WXRUN.get(cf);if(WXRM)return;v.t0=performance.now();v.vis=true;wxGo()})}
new MutationObserver(ms=>{for(const m of ms)for(const n of m.addedNodes)if(n.nodeType===1){if(n.matches('.cf[data-wx]'))wxAdd(n);n.querySelectorAll('.cf[data-wx]').forEach(wxAdd)}}).observe(document.documentElement,{childList:true,subtree:true});
document.querySelectorAll('.cf[data-wx]').forEach(wxAdd);

function recordFace(c){const d=c.data||{},t=RT[c.rarity]||1,k=REC[c.kind]?c.kind:'season';return {t,html:REC[k](t,d)}}

/* 多语言：跟着成员站的语言（简/繁/英/泰/韩/越）。T(简,繁,英,泰,韩,越) */
const T=(...a)=>typeof tr==='function'?tr(...a):a[0];
const pl=(n,w)=>`${n} ${w}${n==1?'':'s'}`;     // 英文单复数
const LANG=()=>typeof lang==='string'?lang:'zh-CN';
const itemNm=t=>{const r=window.ITEM_NAMES?.[String(t||'').replace(/^T\d_/,'').split('@')[0]];return r?T(r[0],r[1],r[2],r[2],r[3],r[2]):String(t||'')};
/* 卡名：简体用服务器给的原标题；其它语言按卡的数据重新拼（服务器标题只有简体） */
function cardTitle(c){
 if(!c)return '';if(LANG()==='zh-CN')return c.title||'';
 const d=c.data||{},k=c.kind,n=v=>Number(v||0).toLocaleString();
 if(k==='battle'&&d.day){const a=md(d.day),b=d.battles||1;return T(c.title,`${a} 戰報 · ${b} 場 ${d.kills} 殺 ${d.deaths} 死`,`Battles ${a} · ${pl(b,'battle')} · ${pl(d.kills,'kill')} ${pl(d.deaths,'death')}`,`รายงานศึก ${a} · ${b} ศึก ฆ่า ${d.kills} ตาย ${d.deaths}`,`${a} 전투 · ${b}회 ${d.kills}킬 ${d.deaths}데스`,`Trận ${a} · ${b} trận ${d.kills} hạ ${d.deaths} chết`)}
 if(k==='battle'){const a=md(d.started);return T(c.title,`${a} 戰報 · ${d.kills} 殺 ${d.deaths} 死`,`Battle ${a} · ${pl(d.kills,'kill')} ${pl(d.deaths,'death')}`,`รายงานศึก ${a} · ฆ่า ${d.kills} ตาย ${d.deaths}`,`${a} 전투 · ${d.kills}킬 ${d.deaths}데스`,`Trận ${a} · ${d.kills} hạ ${d.deaths} chết`)}
 if(k==='best')return T(c.title,`單場最佳 · 擊殺聲望 ${M(d.fame)}`,`Best battle · ${M(d.fame)} kill fame`,`ศึกยอดเยี่ยม · ชื่อเสียงสังหาร ${M(d.fame)}`,`최고의 전투 · 처치 명성 ${M(d.fame)}`,`Trận xuất sắc · ${M(d.fame)} danh vọng hạ gục`);
 if(k==='streak')return T(c.title,`連續 ${d.days} 天出現在戰場`,`${d.days}-day battle streak`,`ออกศึกติดต่อกัน ${d.days} วัน`,`${d.days}일 연속 전장 출전`,`${d.days} ngày liên tiếp ra trận`);
 if(k==='mass'){const t=`${d.day||''} ${d.label||''}`.trim();return T(c.title,`MASS 紀念 · ${t}`,`MASS memento · ${t}`,`ที่ระลึก MASS · ${t}`,`MASS 기념 · ${t}`,`Kỷ niệm MASS · ${t}`)}
 if(k==='season'){const m=(c.title||'').match(/(\d+)\s*场/);return m?T(c.title,`S35 賽季卡 · 出勤 ${m[1]} 場`,`S35 season card · ${m[1]} battles`,`การ์ดซีซัน S35 · ออกศึก ${m[1]} ครั้ง`,`S35 시즌 카드 · 출전 ${m[1]}회`,`Thẻ mùa S35 · ${m[1]} trận`):T(c.title,'S35 ⟦guild⟧戰績卡','S35 ⟦game⟧ card','การ์ด ⟦game⟧ S35','S35 ⟦game⟧ 카드','Thẻ ⟦game⟧ S35')}
 if(k==='hunter'){const v=d.victim||'',x=d.need||2;return T(c.title,`獵手 · ${v} ×${x}`,`Hunter · ${v} ×${x}`,`นักล่า · ${v} ×${x}`,`사냥꾼 · ${v} ×${x}`,`Thợ săn · ${v} ×${x}`)}
 if(k==='first'){if(d.what==='kill'){const v=d.victim||'';return T(c.title,`首殺 · ${v}`,`First kill · ${v}`,`การสังหารแรก · ${v}`,`첫 처치 · ${v}`,`Hạ gục đầu tiên · ${v}`)}
  const a=ymd(d.started);return T(c.title,`首戰 · ${a}`,`First battle · ${a}`,`ศึกแรก · ${a}`,`첫 전투 · ${a}`,`Trận đầu · ${a}`)}
 if(k==='elder'){const w=itemNm(d.weapon);return T(c.title,`武器禪師 · ${w}`,`Weapon Elder · ${w}`,`ปรมาจารย์อาวุธ · ${w}`,`무기 선사 · ${w}`,`Bậc thầy vũ khí · ${w}`)}
 if(k==='weapon_kill'){const w=itemNm(d.weapon),x=d.need;return T(c.title,`武器擊殺 · ${w} ${x} 殺`,`Weapon kills · ${w} · ${pl(x,'kill')}`,`สังหารด้วยอาวุธ · ${w} · ${x} ครั้ง`,`무기 처치 · ${w} · ${x}킬`,`Hạ gục bằng vũ khí · ${w} · ${x}`)}
 if(k==='war_mount'){const x=d.need;return x>=100?T(c.title,`戰坐 · ${x} 場 · 號令猛獁`,`War mount · ${pl(x,'battle')} · Command Mammoth`,`พาหนะศึก · ${x} ศึก · แมมมอธบัญชาการ`,`전투 탈것 · ${x}회 · 지휘 매머드`,`Thú cưỡi chiến · ${x} trận · Voi ma mút chỉ huy`):T(c.title,`戰坐 · ${x} 場`,`War mount · ${pl(x,'battle')}`,`พาหนะศึก · ${x} ศึก`,`전투 탈것 · ${x}회`,`Thú cưỡi chiến · ${x} trận`)}
 if(k==='weapon_rank'){const w=itemNm(d.weapon),x=d.need;return T(c.title,`武器段位 · ${w} ${x} 場`,`Weapon rank · ${w} · ${pl(x,'battle')}`,`ระดับอาวุธ · ${w} · ${x} ศึก`,`무기 등급 · ${w} · ${x}회`,`Cấp vũ khí · ${w} · ${x} trận`)}
 if(k==='kill_high_ip'){const v=(d.victim||'')+(d.victim_guild?' ['+d.victim_guild+']':''),ip=Math.floor(d.victim_ip||0);return T(c.title,`擊殺 ${v} · 裝等 ${ip}`,`Killed ${v} · IP ${ip}`,`สังหาร ${v} · IP ${ip}`,`${v} 처치 · IP ${ip}`,`Hạ ${v} · IP ${ip}`)}
 if(k==='kill_king'){const x=+(((c.title||'').match(/(\d+) 杀/)||[])[1]||d.tier||0),a=d.day||'';return T(c.title,`${a} 單日 ${x} 殺`,`${pl(x,'kill')} in one day · ${a}`,`ฆ่า ${x} ครั้งในวันเดียว · ${a}`,`하루 ${x}킬 · ${a}`,`${x} hạ gục trong một ngày · ${a}`)}
 if(k==='kill_milestone'){const x=n(d.tier);return T(c.title,`累計第 ${x} 殺`,`Kill No. ${x}`,`การสังหารครั้งที่ ${x}`,`누적 ${x}번째 처치`,`Hạ gục thứ ${x}`)}
 if(k==='kill_notable'){const v=d.victim||'';return T(c.title,`擊殺名人 ${v}`,`Notable kill · ${v}`,`สังหารคนดัง · ${v}`,`유명 플레이어 처치 · ${v}`,`Hạ người nổi tiếng · ${v}`)}
 if(k==='limited'){const f=d.face||{},ty=f.type;
  if(ty==='victory'){const o=f.them?.name||'',a=md(f.start);return T(c.title,`${a} 力克 ${o}`,`Victory over ${o} · ${a}`,`ชนะ ${o} · ${a}`,`${o} 상대 승리 · ${a}`,`Thắng ${o} · ${a}`)}
  if(ty==='wipe'){const a=md(f.day||f.start);return T(c.title,`${a} 翻車夜`,`Wipe night · ${a}`,`คืนที่โดนกวาด · ${a}`,`전멸의 밤 · ${a}`,`Đêm bị quét sạch · ${a}`)}
  if(ty==='commander')return T(c.title,`斬首 ${f.victim||''}`,`Commander down · ${f.victim||''}`,`โค่นผู้นำทัพ · ${f.victim||''}`,`지휘관 처치 · ${f.victim||''}`,`Hạ chỉ huy · ${f.victim||''}`);
  if(ty==='xmas')return T(c.title,`聖誕 MASS · ${ymd(f.day)}`,`Christmas MASS · ${ymd(f.day)}`,`MASS คริสต์มาส · ${ymd(f.day)}`,`크리스마스 MASS · ${ymd(f.day)}`,`MASS Giáng sinh · ${ymd(f.day)}`);
  if(ty==='cny')return T(c.title,`新春 MASS · ${ymd(f.day)}`,`Lunar New Year MASS · ${ymd(f.day)}`,`MASS ตรุษจีน · ${ymd(f.day)}`,`설날 MASS · ${ymd(f.day)}`,`MASS Tết · ${ymd(f.day)}`);
  if(ty==='count'){const x=n(f.count);return T(c.title,`公會里程碑 · ${x}`,`Guild milestone · ${x}`,`หมุดหมายกิลด์ · ${x}`,`길드 이정표 · ${x}`,`Cột mốc bang hội · ${x}`)}
  if(ty==='voice'){const w=f.word||'';return T(c.title,`聖經 · ${w}`,`Bible · ${w}`,`ไบเบิล · ${w}`,`바이블 · ${w}`,`Kinh thánh · ${w}`)}
  if(ty==='loot'){const w=f.name||itemNm(f.item);return T(c.title,`戰利品 · ${w}`,`Loot · ${w}`,`ของที่ยึดได้ · ${w}`,`전리품 · ${w}`,`Chiến lợi phẩm · ${w}`)}}
 return c.title||'';
}
function build(c){
 const b=c.kind==='limited'?limitedFace(c):c.kind.startsWith('kill_')?killFace(c):recordFace(c);
 const r=b.t?TIER[b.t][1]:'L';
 return {...b,r,fx:b.t?TIER[b.t][2]:'L',title:cardTitle(c),count:c.count||1,dup:!!c.dup}}

/* 卡册里的一张 3D 卡：投影 + 背光 + 8 层厚边 + 卡面；鼠标/手指在上面时跟着倾斜，平时轻轻晃 */
const live=new Set();const reduce=matchMedia('(prefers-reduced-motion: reduce)').matches;
function mount(host,b){
 const edges=Array.from({length:8},(_,k)=>`<div class="jed" style="transform:translateZ(${-(k+1)*.85}px);filter:brightness(${1-k*.07})"></div>`).join('');
 host.classList.remove('tw','t-0','t-1','t-2','t-3');host.classList.add('tw','t-'+(b.t??1));host.innerHTML=`<div class="jsc"><div class="jfl"></div><div class="jc3 c-${b.r}"><div class="jgl"></div>${edges}${b.html}</div></div>`;
 const cf=host.querySelector('.cf'),o={cell:host,c3d:host.querySelector('.jc3'),cf,floor:host.querySelector('.jfl'),ph:Math.random()*6.28,hover:false,tx:0,ty:0,rx:0,ry:0,y:0};
 H.fx(cf,{r:b.r,img:b.img}).then(t=>host.style.setProperty('--tint',t));
 host.addEventListener('pointermove',e=>{const r=o.c3d.getBoundingClientRect();o.hover=true;o.tx=Math.max(-1,Math.min(1,(e.clientX-(r.left+r.width/2))/(r.width/2)));o.ty=Math.max(-1,Math.min(1,(e.clientY-(r.top+r.height/2))/(r.height/2)))});
 const off=()=>o.hover=false;host.addEventListener('pointerleave',off);host.addEventListener('pointercancel',off);host.addEventListener('pointerup',e=>{if(e.pointerType!=='mouse')off()});
 live.add(o);if(!tick.on){tick.on=true;last=performance.now();requestAnimationFrame(tick)}return o}
let last=0;
function tick(now){const dt=Math.min(.05,(now-last)/1000);last=now;const T=4.36,t=now/1000,vh=innerHeight;
 for(const o of live){if(!o.cell.isConnected){live.delete(o);continue}
  const b=o.cell.getBoundingClientRect();if(b.bottom<0||b.top>vh)continue;
  let trx=0,try_=0,ty=0;if(o.hover){trx=-o.ty*16;try_=o.tx*22;ty=-6}else if(!reduce){const p=2*Math.PI*t/T+o.ph;trx=4*Math.cos(p);try_=11*Math.sin(p);ty=-5+5*Math.sin(2*p)}
  const k=1-Math.pow(.0005,dt);o.rx+=(trx-o.rx)*k;o.ry+=(try_-o.ry)*k;o.y+=(ty-o.y)*k;
  o.c3d.style.transform=`translateY(${o.y}px) rotateX(${o.rx}deg) rotateY(${o.ry}deg)`;H.light(o.cf,o.rx,o.ry);
  o.floor.style.setProperty('--fs',(1+o.y/40).toFixed(3));o.floor.style.setProperty('--fo',(.8+o.y/30).toFixed(3))}
 if(live.size)requestAnimationFrame(tick);else tick.on=false}

/* 详情：击杀（双方 9 格装备、背包、伤害/治疗）和经典战报 */
const SLOTS=['Bag','Head','Cape','MainHand','Armor','OffHand','Potion','Shoes','Food'];
const gear=g=>{g=g||{};return `<div class="gear">${SLOTS.map(s=>{const it=g[s];return it?`<div class="slot" title="${esc(it.type)}"><img src="${remote(it.type)}" alt="${esc(wname(it.type))}" loading="lazy"><span class="q">${'★'.repeat(Math.max(0,(it.quality||1)-1))}</span></div>`:`<div class="slot empty" title="${s}"></div>`}).join('')}${g.Mount?`<div class="slot mount" title="${esc(g.Mount.type)}"><img src="${remote(g.Mount.type)}" alt="" loading="lazy"></div>`:''}</div>`};
const side=(p,cls,label)=>`<div class="side ${cls}"><div class="who2"><div><small>${label}</small><b>${esc(p.name)}</b><small>${esc(p.guild||T('无公会','無公會','No guild','ไม่มีกิลด์','길드 없음','Không bang hội'))}${p.alliance?' · '+esc(p.alliance):''}</small></div><div class="ip"><small>IP</small>${Math.floor(p.ip||0)}</div></div>${gear(p.gear)}</div>`;
function killDetail(x){const e=x.event;if(!e)return `<p class="note">${T('这一杀的详情还没取到。','這一殺的詳情還沒取到。','Details for this kill are not available yet.','ยังไม่มีรายละเอียดของการสังหารนี้','이 처치의 상세 정보가 아직 없습니다.','Chưa có chi tiết của lượt hạ gục này.')}</p>`;
 const ps=[...(e.participants||[])].sort((a,b)=>b.damage-a.damage),mx=Math.max(1,...ps.map(p=>p.damage||0),...ps.map(p=>p.heal||0)),inv=e.victim_inventory||[];
 return `<div class="dhead"><h3>${esc(x.title||'')}</h3><span>${bjt(x.at||e.at||0)}${T('（北京时间）','（北京時間）',' (Beijing time)',' (เวลาปักกิ่ง)',' (베이징 시간)',' (giờ Bắc Kinh)')}${e.kill_area?' · '+esc(e.kill_area):''}${e.group?' · '+T('小队 '+e.group+' 人','小隊 '+e.group+' 人','party of '+e.group,'ปาร์ตี้ '+e.group+' คน','파티 '+e.group+'명','tổ đội '+e.group+' người'):''}</span><span class="fame">${M(x.fame||e.fame)} ${T('击杀声望','擊殺聲望','kill fame','ชื่อเสียงสังหาร','처치 명성','danh vọng hạ gục')}</span></div>
  <div class="sides">${side(e.killer,'k',T('击杀者 · ⟦guild⟧','擊殺者 · ⟦guild⟧','Killer · ⟦game⟧','ผู้สังหาร · ⟦game⟧','처치자 · ⟦game⟧','Người hạ · ⟦game⟧'))}<div class="vsx"><b>✕</b>KILL</div>${side(e.victim,'',T('被击杀','被擊殺','Victim','ผู้ถูกสังหาร','피처치자','Nạn nhân'))}</div>
  ${inv.length?`<div class="bag">${T('被杀者背包 '+inv.length+' 件','被擊殺者背包 '+inv.length+' 件','Victim inventory · '+inv.length+' items','กระเป๋าผู้ถูกสังหาร '+inv.length+' ชิ้น','피처치자 가방 '+inv.length+'개','Túi đồ nạn nhân · '+inv.length+' món')}<div class="items">${inv.slice(0,24).map(i=>`<span title="${esc(i.type)}"><img src="${remote(i.type,40)}" alt="" loading="lazy">${i.count>1?`<i>${i.count}</i>`:''}</span>`).join('')}</div></div>`:''}
  ${ps.length?`<div class="assist"><h4>${T('参与者 · 伤害 / 治疗','參與者 · 傷害 / 治療','Participants · damage / healing','ผู้ร่วม · ดาเมจ / ฮีล','참여자 · 피해 / 치유','Người tham gia · sát thương / hồi máu')}</h4>${ps.map(p=>`<div class="arow"><img src="${remote(p.weapon,32)}" alt="" loading="lazy"><div class="nm">${esc(p.name)} <small>${esc(p.guild||'')}${p.id===e.killer.id?' · '+T('最后一击','最後一擊','final blow','ปิดท้าย','마무리 일격','đòn kết liễu'):''}</small></div><div class="b"><i style="width:${(Math.max(p.damage||0,p.heal||0)/mx*100).toFixed(1)}%" class="${p.heal>p.damage?'h':''}"></i></div><div class="v">${p.heal>p.damage?T('治疗','治療','Heal','ฮีล','치유','Hồi')+' '+M(p.heal):M(p.damage)}</div></div>`).join('')}</div>`:''}
  <p class="note">${ps.length&&ps.every(p=>!p.damage)?T('大战里官方记录只列出出力最多的几个人，所以这里可能有盟友公会的人。','大戰裡官方紀錄只列出出力最多的幾個人，所以這裡可能有盟友公會的人。','In big fights the official record only lists the top contributors, so allied guild players may appear here. ','ในศึกใหญ่ บันทึกทางการแสดงเฉพาะคนที่ทำผลงานมากที่สุด จึงอาจมีผู้เล่นกิลด์พันธมิตรอยู่ด้วย ','대규모 전투에서는 공식 기록이 기여도가 높은 몇 명만 보여 주므로 동맹 길드원이 포함될 수 있습니다. ','Trong trận lớn, dữ liệu chính thức chỉ liệt kê vài người đóng góp nhiều nhất, nên có thể có người của bang đồng minh. '):''}${T('卡算给官方记录的最后一击。装备图标来自阿尔比恩官方图标服务。','卡算給官方紀錄的最後一擊。裝備圖示來自阿爾比恩官方圖示服務。','The card goes to the final blow in the official record. Item icons come from the official Albion icon service.','การ์ดนับให้ผู้ปิดท้ายตามบันทึกทางการ ไอคอนไอเทมมาจากบริการไอคอนทางการของ Albion','카드는 공식 기록의 마무리 일격에게 지급됩니다. 장비 아이콘은 알비온 공식 아이콘 서비스에서 가져옵니다.','Thẻ tính cho người kết liễu theo dữ liệu chính thức. Biểu tượng trang bị lấy từ dịch vụ biểu tượng chính thức của Albion.')}</p>`}
function voiceDetail(x){const f=x.face||{},who=en(f.speaker)||'Player003';
 return `<div class="dhead"><h3>${esc(x.title||'')}</h3><span>${T('语录卡 · '+who+' 原声','語錄卡 · '+who+' 原聲','Voice card · '+who+"'s own voice",'การ์ดคำคม · เสียงจริงของ '+who,'어록 카드 · '+who+' 원본 음성','Thẻ câu nói · giọng thật của '+who)}</span><span class="fame">No. ${String(x.serial).padStart(3,'0')} / ${x.total}</span></div>
  ${x.note?`<p>${esc(x.note)}</p>`:''}<p><button type="button" class="primary vx-dplay">▶ ${T('播放原声','播放原聲','Play the voice line','เล่นเสียง','음성 재생','Phát giọng nói')}</button></p>
  <p class="note">${T('限量卡：每段语音一期，每期 100 张，所有编号都在拆卡时抽出。点卡面上的播放键也能听。','限量卡：每段語音一期，每期 100 張，所有編號都在拆卡時抽出。點卡面上的播放鍵也能聽。','Limited card: one edition per voice clip, 100 copies each; every numbered copy drops from packs. You can also tap play on the card.','การ์ดลิมิเต็ด: หนึ่งรุ่นต่อหนึ่งคลิปเสียง รุ่นละ 100 ใบ ทุกหมายเลขสุ่มออกจากซอง กดปุ่มเล่นบนการ์ดก็ฟังได้','한정 카드: 음성 하나당 한 회차, 회차당 100장이며 모든 번호는 카드팩에서 나옵니다. 카드의 재생 버튼으로도 들을 수 있습니다.','Thẻ giới hạn: mỗi đoạn giọng một đợt, mỗi đợt 100 thẻ, mọi số đều rơi từ gói thẻ. Bấm nút phát trên thẻ cũng nghe được.')}</p>`}
function battleDetail(x){if(x.face?.type==='voice')return voiceDetail(x);const f=x.face||{},rows=[f.us&&{...f.us,name:'⟦game⟧',us:1},f.them&&{...f.them,name:f.them.name+(f.them.alliance?' · '+f.them.alliance:'')},...(f.others||[])].filter(Boolean);
 if(!rows.length&&f.kills!=null)rows.push({name:'⟦game⟧',us:1,players:f.players??'—',kills:f.kills,deaths:f.deaths??'—'});     // 团灭卡只存了⟦guild⟧自己的击杀/死亡
 return `<div class="dhead"><h3>${esc(x.title||T('经典战报','經典戰報','Classic battle','ศึกในตำนาน','명승부 전투','Trận kinh điển'))}</h3><span>${f.start?bjt(Date.parse(f.start)/1000):''}${T('（北京时间）','（北京時間）',' (Beijing time)',' (เวลาปักกิ่ง)',' (베이징 시간)',' (giờ Bắc Kinh)')} · ${T((f.minutes??'—')+' 分钟',(f.minutes??'—')+' 分鐘',(f.minutes??'—')+' min',(f.minutes??'—')+' นาที',(f.minutes??'—')+'분',(f.minutes??'—')+' phút')}${f.total_kills?' · '+T('全场 '+(f.total_kills||0)+' 杀','全場 '+(f.total_kills||0)+' 殺',(f.total_kills||0)+' kills in total','รวม '+(f.total_kills||0)+' การสังหาร','전체 '+(f.total_kills||0)+'킬','Tổng '+(f.total_kills||0)+' hạ gục'):''}</span><span class="fame">No. ${String(x.serial).padStart(3,'0')} / ${x.total}</span></div>
  ${x.note?`<p>${esc(x.note)}</p>`:''}
  <div class="battle"><table><thead><tr><th>${T('公会','公會','Guild','กิลด์','길드','Bang')}</th><th>${T('人数','人數','Players','ผู้เล่น','인원','Người')}</th><th>${T('击杀','擊殺','Kills','สังหาร','처치','Hạ')}</th><th>${T('死亡','死亡','Deaths','ตาย','사망','Chết')}</th></tr></thead><tbody>${rows.map(r=>`<tr class="${r.us?'us':''}"><td>${esc(r.name)}</td><td>${r.players}</td><td>${r.kills}</td><td>${r.deaths}</td></tr>`).join('')}</tbody></table></div>
  <p class="note">${T('限量卡：管理员从战报里挑一场发行，所有编号都在拆卡时抽出。战斗编号 ','限量卡：管理員從戰報裡挑一場發行，所有編號都在拆卡時抽出。戰鬥編號 ','Limited card: admins pick a battle to issue; every numbered copy drops from packs. Battle ID ','การ์ดลิมิเต็ด: แอดมินเลือกศึกมาออก ทุกหมายเลขสุ่มออกจากซอง รหัสศึก ','한정 카드: 관리자가 전투 하나를 골라 발행하며, 모든 번호는 카드팩에서 나옵니다. 전투 번호 ','Thẻ giới hạn: quản trị chọn một trận để phát hành, mọi số đều rơi từ gói thẻ. Mã trận ')}${esc(f.battle||'')}</p>`}
/* 语录卡运行时：画面上出现语录卡就补上波形和画布动画；点播放键（不触发点卡片打开详情）放原声，同一时间只放一段 */
const VX={ac:null,peaks:{},cur:null};
function vxCtx(){if(!VX.ac)VX.ac=new (window.AudioContext||window.webkitAudioContext)();return VX.ac}
function vxPeaks(url){return VX.peaks[url]||(VX.peaks[url]=fetch(url).then(r=>r.arrayBuffer()).then(b=>vxCtx().decodeAudioData(b)).then(buf=>{const d=buf.getChannelData(0),n=34,step=Math.floor(d.length/n),pk=[];let mx=0;
 for(let i=0;i<n;i++){let m=0;for(let j=i*step;j<(i+1)*step;j+=32)m=Math.max(m,Math.abs(d[j]));pk.push(m);mx=Math.max(mx,m)}return {pk:pk.map(v=>Math.max(8,v/(mx||1)*100)),dur:buf.duration}}).catch(()=>null))}
function vxLevel(cf){const p=VX.cur;if(!p||p.cf!==cf||p.a.paused){cf._lv=(cf._lv||0)*.9;return cf._lv}
 const b=new Uint8Array(p.an.fftSize);p.an.getByteTimeDomainData(b);let s=0;for(const v of b)s=Math.max(s,Math.abs(v-128));const t=Math.min(1,s/70);
 cf._lv=t>(cf._lv||0)?t:cf._lv*.9+t*.1;return cf._lv}
function vxRng(seed){return()=>{seed=(seed*1664525+1013904223)>>>0;return seed/4294967296}}
function vxSand(cf,g){const R=vxRng(7),P=[];while(P.length<2600){const x=R(),y=R();if(x*218>15&&x*218<203&&y*316>15&&y*316<301)continue;P.push([x,y,R()])}
 const M=[[1,4],[3,5],[2,7],[5,6],[3,8]];let ph=0,last=performance.now();
 (function f(now){if(!cf.isConnected)return;const dt=Math.max(0,(now-last)/1000);last=now;const lv=vxLevel(cf);ph+=dt*(.12+lv*1.6);
  const k=Math.floor(ph)%M.length,u=ph%1,s=u<.6?0:(1-Math.cos((u-.6)/.4*Math.PI))/2,[n1,m1]=M[k],[n2,m2]=M[(k+1)%M.length],eps=.05+lv*.07,PI=Math.PI;
  g.clearRect(0,0,218,316);
  for(const [x,y,r] of P){const c=(n,m)=>Math.cos(n*PI*x)*Math.cos(m*PI*y)-Math.cos(m*PI*x)*Math.cos(n*PI*y),v=Math.abs(c(n1,m1)*(1-s)+c(n2,m2)*s);
   if(v<eps){g.fillStyle=r<.15?'#fff':r<.6?'#c9a6ff':'#8a5cf0';g.globalAlpha=1-v/eps*.6;g.fillRect(x*218,y*316,1.4+lv,1.4+lv)}}
  g.globalAlpha=1;requestAnimationFrame(f)})(last)}
function vxCurtain(cf,g){const R=vxRng(3),S=[];for(let x=3;x<12;x+=1.8)S.push([x,R()]);for(let x=207;x<216;x+=1.8)S.push([x,R()]);
 (function f(now){if(!cf.isConnected)return;const t=now/1000,lv=vxLevel(cf);g.clearRect(0,0,218,316);g.lineWidth=1;
  for(const [x0,r] of S){g.beginPath();for(let y=0;y<=316;y+=6){const k=y/316,a=(1.2+lv*5)*k*k,x=x0+Math.sin(t*1.7-k*3.2+r*6)*a+Math.sin(t*3.1+r*9-k*5)*a*.35;y?g.lineTo(x,y):g.moveTo(x,y)}
   g.strokeStyle=r<.33?'rgba(255,255,255,.85)':r<.66?'rgba(255,90,100,.9)':'rgba(120,0,16,.9)';g.stroke()}
  for(let x=14;x<204;x+=3){const r=(x*37%17)/17;g.beginPath();g.moveTo(x,0);g.lineTo(x+Math.sin(t*2+x*.3)*(1+lv*3),6+r*6);g.strokeStyle=r<.5?'rgba(255,255,255,.8)':'rgba(255,90,100,.85)';g.stroke()}
  requestAnimationFrame(f)})(performance.now())}
function vxInit(cf){if(cf._vx)return;cf._vx=1;const url=cf.dataset.vx;
 if(url)vxPeaks(url).then(r=>{if(!r)return;cf.querySelectorAll('.vx-bars i').forEach((b,i)=>b.style.height=r.pk[i]+'%');const d=cf.querySelector('.vx-dur');if(d)d.textContent=r.dur.toFixed(1)+'s'});
 const cv=cf.querySelector('.vx-fx');if(cv&&!reduce){const g=cv.getContext('2d');g.scale(2,2);(cf.classList.contains('s-sand')?vxSand:vxCurtain)(cf,g)}}
function vxStop(){const p=VX.cur;if(!p)return;p.a.pause();p.cf.classList.remove('vx-on');p.cf.querySelector('.vx-play').innerHTML=VXPLAY;p.cf.querySelectorAll('.vx-bars i.on').forEach(i=>i.classList.remove('on'));VX.cur=null}
document.addEventListener('click',e=>{const dp=e.target.closest?.('.vx-dplay');if(dp){const v=dp.closest('.cp-detail,dialog,[role=dialog]')?.querySelector('.vx-play');if(v){e.stopPropagation();v.click()}return}
 const btn=e.target.closest?.('.vx-play');if(!btn)return;e.stopPropagation();e.preventDefault();
 const cf=btn.closest('.vx'),url=cf?.dataset.vx;if(!url)return;
 if(VX.cur&&VX.cur.cf===cf){vxStop();return}vxStop();
 const ac=vxCtx();ac.resume();const a=new Audio(url),an=ac.createAnalyser();an.fftSize=256;ac.createMediaElementSource(a).connect(an);an.connect(ac.destination);
 const bars=[...cf.querySelectorAll('.vx-bars i')];VX.cur={cf,a,an};cf.classList.add('vx-on');btn.innerHTML=VXPAUSE;
 a.addEventListener('timeupdate',()=>{const q=a.currentTime/(a.duration||1)*bars.length;bars.forEach((b,i)=>b.classList.toggle('on',i<q))});
 a.addEventListener('ended',()=>{if(VX.cur?.a===a)vxStop()});a.play().catch(()=>vxStop())},true);
new MutationObserver(()=>document.querySelectorAll('.cf.vx').forEach(vxInit)).observe(document.documentElement,{childList:true,subtree:true});

window.GUILDKIT_FACES={build,mount,wxStart,killDetail,battleDetail,esc,M,md,bjt,title:cardTitle,T};
})();
