'use strict';
(()=>{const F=window.GUILDKIT_FACES,esc=F.esc,DEPTH=14;
const signature=(()=>{function guil(){let d='';for(let k=0;k<6;k++){let p='';for(let x=0;x<=218;x+=3){const y=4+Math.sin(x/9+k)*2.2;p+=(x?'L':'M')+x+' '+y.toFixed(1)}d+=`<path d="${p}"/><path d="${p}" transform="translate(0 308)"/>`}
 for(let k=0;k<6;k++){let p='';for(let y=0;y<=316;y+=3){const x=4+Math.sin(y/9+k)*2.2;p+=(y?'L':'M')+x.toFixed(1)+' '+y}d+=`<path d="${p}"/><path d="${p}" transform="translate(210 0)"/>`}return `<svg viewBox="0 0 218 316">${d}</svg>`}
function card(n,since,bt,k,ms,cls){const sf=Math.max(42,Math.min(72,Math.floor(400/n.length))),wt=(1.1+n.length*.12).toFixed(2)+'s';
 const t=`<text x="109" y="62" text-anchor="middle">${n}</text>`;
 const lay=Array.from({length:DEPTH},(_,i)=>`<svg class="lay" viewBox="0 0 218 100" style="--z:${DEPTH-i};--l:${10+i*3}%">${t}</svg>`).join('');
 const sparks=Array.from({length:8},(_,i)=>`<i class="spark" style="left:${18+i*9}%;top:${120+(i*17)%40}px;--d:${2.2+(i%3)*.7}s;--dl:${-i*.4}s;--dx:${(i%2?1:-1)*(8+i*2)}px"></i>`).join('');
 const rim=cls==='A'?'<i class="corner a"></i><i class="corner b"></i><i class="corner c"></i><i class="corner d"></i>':guil()+'<i class="rivet a"></i><i class="rivet b"></i><i class="rivet c"></i><i class="rivet d"></i>';
 return `<div class="sc" style="--wt:${wt}"><div class="rim">${cls==='B'?rim:''}</div>${cls==='A'?rim:''}<div class="in">
  <div class="top"><span class="tag">SIGNATURE</span><span class="coin"><b>1<i>/1</i></b></span></div>
  <div class="stage"><div class="tun">${[1,2,3,4,5,6].map(k=>`<i style="--k:${k}"></i>`).join('')}<div class="glow"></div></div><div class="winb"></div>
   <div class="float"><div class="pop"><div class="w3" style="--sf:${sf}px">${lay}<svg class="front" viewBox="0 0 218 100"><text class="ink" x="109" y="62" text-anchor="middle">${n}</text><path class="flo" d="M40 80 C80 72,130 74,160 78 S196 84,186 72"/></svg></div></div></div>
   <div class="win"></div>${sparks}<i class="tip"></i></div>
  <div class="nm"><b>${n.toUpperCase()}</b> · ⟦guild_en⟧</div>
  <div class="st"><div><small>SINCE</small><b>${since}</b></div><div><small>BATTLES</small><b>${bt}</b></div><div><small>KILLS</small><b>${k}</b></div><div><small>MASS</small><b>${ms}</b></div></div>
  <div class="ft"><span>ONE OF ONE</span><b>S35 · SIGNED</b></div><div class="sheen"></div></div></div>`}
return d=>card(esc(d.name||d.origin_name||''),d.since?d.since.slice(5).replace('-','.'):'—',Number(d.battles||d.n||0),Number(d.kills||0),Number(d.masses||0),'B');})();
const achievement=(()=>{function num(t,fs,y){const lay=Array.from({length:DEPTH},(_,i)=>`<svg class="lay" viewBox="0 0 218 170" style="--z:${DEPTH-i};--l:${12+i*3.5}%"><text x="109" y="${y}" text-anchor="middle">${t}</text></svg>`).join('');
 return `<div class="stage"><div class="fl"><div class="ip"><div class="w3" style="--fs:${fs}px">${lay}<svg class="front" viewBox="0 0 218 170"><text x="109" y="${y}" text-anchor="middle">${t}</text></svg></div></div></div></div>`}
function msCard([n,cls,tag,at],d){const fs=n>=1000?84:n>=100?104:118;const stars=cls==='t1000'?Array.from({length:14},(_,i)=>`<i class="star" style="left:${(i*37)%96+2}%;top:${(i*53)%60+4}%;animation-delay:${-i*.3}s"></i>`).join(''):'';
 return `<div class="sc ${cls}"><div class="rim"></div><div class="in"><div class="dots"></div>${stars}<div class="top"><span class="tag">MILESTONE</span><span>${tag}</span></div>${num(n,fs,118)}
 <div class="lbl">${n} BATTLES</div><div class="sub">${esc(d.name||d.origin_name||'')} · ⟦guild_en⟧</div>
 <div class="st"><div><small>REACHED</small><b>${at}</b></div><div><small>KILLS</small><b>${Number(d.kills||0)}</b></div><div><small>MASS</small><b>${Number(d.masses||0)}</b></div></div>
 <div class="ft"><span>ATTENDANCE</span><span>${String(n).padStart(4,'0')}</span></div><div class="sheen"></div></div></div>`}
function vetCard(name,since,years,stamp){const t0=new Date(since.replace(/\./g,'-')+'T00:00:00+08:00'),now=new Date(new Date((stamp||Date.now()/1000)*1000+8*3600000).toISOString().slice(0,10)+'T00:00:00+08:00'),days=Math.round((now-t0)/864e5);
 const span=now-t0,marks=[];for(let y=t0.getFullYear()+1;y<=now.getFullYear();y++){const p=(new Date(y+'-01-01T00:00:00+08:00')-t0)/span*100;marks.push(`<i style="left:${p}%"></i>`+(p>28&&p<80?`<b style="left:${p}%">${y}</b>`:''))}
 return `<div class="sc vet"><div class="rim"></div><div class="in"><div class="ribbon"></div><div class="top"><span class="tag">VETERAN</span><span>LEGEND</span></div>${num('2024',78,96)}
 <div class="days" data-n="${days}">${days}<small>DAYS IN ⟦guild_en⟧</small></div>
 <div class="lbl">SINCE ${since}</div><div class="sub">${name.toUpperCase()}</div>
 <div class="chev">${Array.from({length:years},(_,i)=>`<i style="animation-delay:${1.6+i*.25}s"></i>`).join('')}</div>
 <div class="tl"><div class="bar"></div><div class="fill"></div><i style="left:0"></i><b class="l" style="left:0">${since.slice(2)}</b>${marks.join('')}<i class="now" style="left:100%"></i><b class="r" style="left:100%">NOW</b></div>
 <div class="ft"><span>OLD GUARD</span><b>EST. 2024</b></div><div class="sheen"></div></div></div>`}
return (kind,d)=>{if(kind==='attendance'){const n=Number(d.need),r=n>=500?'LEGEND':n>=100?'EPIC':'COMMON';return msCard([n,'t'+n,r,(d.reached||'').slice(0,10).replace(/-/g,'.')||'—'],d)}
 const since=d.since||'',stamp=Number(d.at||Date.now()/1000),now=new Date((stamp+8*3600)*1000),joined=new Date(since+'T00:00:00Z');let years=now.getUTCFullYear()-joined.getUTCFullYear();if((now.getUTCMonth()*31+now.getUTCDate())<(joined.getUTCMonth()*31+joined.getUTCDate()))years--;return vetCard(esc(d.name||''),since.replace(/-/g,'.'),Math.max(0,years),stamp)};})();
const names={signature:['个人签名','個人簽名','Personal signature','ลายเซ็นส่วนตัว','개인 서명','Chữ ký cá nhân'],attendance:['出勤里程碑','出勤里程碑','Attendance milestone','หลักไมล์การเข้าร่วม','출석 이정표','Cột mốc tham gia'],veteran:['2024老兵','2024老兵','2024 veteran','ทหารผ่านศึก 2024','2024 베테랑','Cựu binh 2024']};
const prior=F.build,priorTitle=F.title;
F.title=c=>names[c?.kind]?F.T(...names[c.kind])+(c.data?.need?' · '+c.data.need:'')+' · '+(c.data?.name||c.data?.origin_name||''):priorTitle(c);
F.build=c=>{if(!names[c.kind])return prior(c);const d=c.data||{},type=c.kind,cls=type==='signature'?'cp-signature':type==='attendance'?'cp-attendance':'cp-veteran';let html=type==='signature'?signature(d):achievement(type,d);html=html.replace('class="sc','class="cf '+cls);const t=c.rarity==='N'?1:c.rarity==='E'?2:3;return {t,r:c.rarity,fx:c.rarity,html,title:F.title(c),count:c.count||1,dup:false}};
})();
