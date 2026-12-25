"use strict";
(()=>{
 if(!window.GUILDKIT_CLOUD_MODE)return;
 const L=(...a)=>tr(...a),role={tank:()=>L('坦克','坦克','Tank','แทงค์','탱커','Tank'),support:()=>L('辅助','輔助','Support','ซัพพอร์ต','지원','Support'),dps:()=>L('输出','輸出','DPS','DPS','딜러','DPS'),healer:()=>L('治疗','治療','Healer','ฮีล러','힐러','Healer'),battle_mount:()=>t('battle_mount'),looter:()=> 'Looter'};
 const localMass=mass,localAccounts=accounts;
 let actor='',changing=false,notice='',accountLoaded=0;
 let bothSlots=false,errorAt=0,data=null,error='',busy=false,selected='',pending='',cancel=false,accountData=null,accountLoading=false,accountError='';
 const accountPage={coin:1,siphon:1};
 const me=()=>window.__viewer?.name||'',route=()=>location.hash.slice(1)||'home';
 const time=value=>value?String(value).replace('T',' '):'—';
 const equipment=r=>{const i=weaponIndex(r.equipment);return `<span class="cloud-equipment">${i>=0?`<img src="${wi(i)}" alt="">`:''}<span>${esc(r.equipment==='ROLE_LOOTER'?'Looter':weaponName(r.equipment))}</span></span>`};
 function apply(value){const before=(data?.active?.mates?.length?data.active.mates:[data?.active]).filter(Boolean).map(x=>x.id).join('|'),after=(value.active?.mates?.length?value.active.mates:[value.active]).filter(Boolean).map(x=>x.id).join('|');if(before!==after)sheet=null;data=value;const a=value.active;if(a){const ids=[...new Set(a.rows.filter(r=>r.team!=='special'&&!r.bomb).map(r=>r.team))],config={teams:ids.map(id=>({id,slots:a.rows.filter(r=>r.team===id).map(r=>({equipment:r.equipment,role:r.role}))})),special:a.rows.filter(r=>r.team==='special').map(r=>({equipment:r.equipment,role:r.role})),bombs:(a.bombs||[]).map(b=>({id:b.id,name:b.name,slots:a.rows.filter(r=>r.team===b.id).map(r=>({equipment:r.equipment,role:r.role}))}))};s.massActivities=(a.mates&&a.mates.length?a.mates:[null]).map(m=>m?{id:m.id,name:m.name,start:m.start,location:(m.location!==undefined?m.location:a.location),group:a.group,slot:m.slot,templateId:a.templateId,state:{massConfig:config,rowEdits:{...Object.fromEntries(a.rows.map(r=>[r.key,''])),...m.members},rowWeaponEdits:{},sealed:!m.open,reg:null}}:{...a,state:{massConfig:config,rowEdits:Object.fromEntries(a.rows.map(r=>[r.key,r.member||''])),rowWeaponEdits:{},sealed:a.sealed,reg:null}});s.activeMassId=a.id;s.sharedDefaultMass=a.id;s.massConfig=config;s.rowEdits=Object.fromEntries(a.rows.map(r=>[r.key,r.member||'']));s.rowWeaponEdits={};s.reg=null;s.sealed=a.sealed;s.sealedAt=null;s.selectedTeam=ids.includes(s.selectedTeam)?s.selectedTeam:ids[0];syncMassTeams();const mine=a.rows.find(r=>r.key===a.me);s.reg=mine?{team:mine.team,weapon:weaponIndex(mine.pick||mine.equipment),slot:mine.key}:null;window.__weaponFallback=mine?(mine.equipment==='ROLE_LOOTER'?'Looter':weaponName(mine.pick||mine.equipment)):'';if(!ids.includes(s.draftTeam))s.draftTeam=s.selectedTeam;}else{s.massActivities=[];s.activeMassId='';s.reg=null;s.sealed=true}s.admin=false;shared.ready=true;shared.status='synced';shared.pending=false;shared.conflict=false;shared.revision=value.revision;}
 async function refresh(force=false){if(!window.__viewer||busy||changing)return;busy=true;let changed=false;const identity=window.__viewer.id;try{const result=await siteApi('mass'+(selected?'?id='+encodeURIComponent(selected):''));if(identity===window.__viewer?.id){changed=force||!!error||shared.status!=='synced'||stable(data)!==stable(result);if(changed)apply(result);if(Date.now()-errorAt>8000)error=''}}catch(e){changed=error!==e.message||shared.status!=='offline';error=e.message;shared.status='offline'}finally{busy=false;if(changed)render()}}
 startShared=()=>refresh(true);pollShared=()=>{const r=route(),gap=Date.now()-(window.__massPollAt||0);if(gap>=((r==='mass'||r==='home')?2500:30000)){window.__massPollAt=Date.now();refresh()}};      // 2026-12-18 审查：visual-ui 每 3 秒调一次；只有 MASS 页和首页保持 3 秒，其他页 30 秒
 flushShared=async()=>{};
 const priorSave=save;save=()=>{if(window.GUILDKIT_CLOUD_MODE){saveLocalOnly();return}priorSave()};
 // Reuse the approved local page and its card, row, team-switch and confirmation components.
 // The cloud response is the only source of rows and registrations.
 templateRows=team=>(data?.active?.rows||[]).filter(r=>r.team===team).map(r=>({key:r.key,team:r.team,weapon:weaponIndex(r.equipment),role:r.role,name:r.member||'',locked:r.locked}));
 // ---- 同晚多场（或单场）的报名页：一张报名表同时显示各场报名人（按开组时间排序、颜色区分第1/2场）。
 // 点“报名”后：单场直接报名；两场则出现 第一场 / 第二场 / 同时报名 三个按钮，点了就报，没有“确认报名”这一步。
 // 取消：点自己的 ID，按场次选择取消（单场/全部）。 ----
 let sheet=null;
 // 几选一：点武器图标弹出小窗口，左右滑动选具体武器（居中的那把放大，两边缩小淡出）
 // 几选一：没报名时只显示所有武器的缩略图（不能选）；报名成功后，轻触某把或在缩略图上左右拖，松手就选中并锁定（随即保存）
 let stripDrag=null;
 const strTarget={};   // 报了两场时，下一次选武器是给哪一场
 function targetSlot(key,mine){return mine.find(s=>s.id===strTarget[key])||mine.find(s=>!(s.picks||{})[key])||mine[0]}
 function stripChip(e){const chips=[...stripDrag.strip.querySelectorAll('.weapon-chip')];if(!chips.length)return null;const x=e.clientX;let best=chips[0],bd=1e9;for(const c of chips){const r=c.getBoundingClientRect(),d=x<r.left?r.left-x:x>r.right?x-r.right:0;if(d<bd){bd=d;best=c}}return best}
 // Dock 式连续放大：余弦衰减 + 邻居被推开（不重叠）+ 弹簧插值 + 名称气泡 + 轻触觉；松手后弹回
 const stripAnim=new WeakMap();
 function stripEnsure(strip){let st=stripAnim.get(strip);if(!st){st={x:0,active:false,raf:0,last:0,best:null,chips:[...strip.querySelectorAll('.weapon-chip')].map(c=>({c,s:1.12,ty:0,tx:0,o:1}))};st.tip=strip.querySelector('.weapon-tip');if(!st.tip){st.tip=document.createElement('span');st.tip.className='weapon-tip';strip.appendChild(st.tip)}stripAnim.set(strip,st)}return st}
 function stripStep(strip,now){
  const st=stripAnim.get(strip);if(!st||!strip.isConnected)return;
  const dt=Math.min(.05,(now-(st.last||now))/1000||.016);st.last=now;const f=1-Math.exp(-dt/.05),R=64,gap=7,rest=1,n=st.chips.length;
  const tg=st.chips.map(o=>{const cx=o.c.offsetLeft+o.c.offsetWidth/2,d=Math.abs(st.x-cx),k=st.active&&d<R?(1+Math.cos(Math.PI*d/R))/2:0;return{cx,w:o.c.offsetWidth,k,s:rest+.9*k,ty:-26*k,o:st.active?.55+.45*k:1}});
  const baseW=tg.reduce((a,g)=>a+g.w,0)+gap*(n-1),newW=tg.reduce((a,g)=>a+g.w*g.s,0)+gap*(n-1);let left=st.chips[0].c.offsetLeft-(newW-baseW)/2,settled=true,bi=0;
  tg.forEach((g,i)=>{const sw=g.w*g.s,mid=left+sw/2;g.tx=mid-g.cx;left+=sw+gap;if(g.k>tg[bi].k)bi=i});
  st.chips.forEach((o,i)=>{const g=tg[i];for(const key of['s','ty','tx','o']){const dv=g[key]-o[key];o[key]+=dv*f;if(Math.abs(dv)>.004)settled=false}
   o.c.style.transform=`translate(${o.tx.toFixed(2)}px,${o.ty.toFixed(2)}px) scale(${o.s.toFixed(3)})`;o.c.style.zIndex=String(Math.round(tg[i].k*100));o.c.style.opacity=o.o.toFixed(2)});
  if(st.active){const o=st.chips[bi];st.tip.textContent=o.c.getAttribute('aria-label')||'';st.tip.style.left=(tg[bi].cx+tg[bi].tx)+'px';st.tip.classList.add('is-on');
   if(st.best!==o.c){if(st.best&&navigator.vibrate)try{navigator.vibrate(6)}catch{}st.best=o.c;st.chips.forEach(q=>q.c.classList.toggle('is-hover',q.c===o.c))}}
  else st.tip.classList.remove('is-on');
  if(st.active||!settled)st.raf=requestAnimationFrame(t=>stripStep(strip,t));else{st.raf=0;st.chips.forEach(o=>{o.c.style.transform='';o.c.style.zIndex='';o.c.style.opacity=''});strip.classList.remove('is-drag')}
 }
 function stripKick(strip){const st=stripEnsure(strip);if(!st.raf){st.last=0;st.raf=requestAnimationFrame(t=>stripStep(strip,t))}}
 function stripHover(e){
  const strip=stripDrag.strip,st=stripEnsure(strip);st.x=e.clientX-strip.getBoundingClientRect().left;st.active=true;strip.classList.add('is-drag');
  let best=null,bd=1e9;for(const o of st.chips){const d=Math.abs(st.x-(o.c.offsetLeft+o.c.offsetWidth/2));if(d<bd){bd=d;best=o.c}}
  stripDrag.id=best?.dataset.weaponId||null;stripKick(strip);
 }
 function stripReset(strip){const st=stripAnim.get(strip);if(st){st.active=false;st.best=null;st.chips.forEach(o=>o.c.classList.remove('is-hover'));stripKick(strip)}}
 function stripCommit(d){
  stripReset(d.strip);
  if(!d.id||!data?.active)return;
  const key=d.strip.dataset.cloudStrip,mine=slotsOf(data.active).filter(sl=>sl.mine===key&&sl.open&&!rosterBlocked(sl,key));if(!mine.length)return;
  const tgt=targetSlot(key,mine);if((tgt.picks||{})[key]===d.id)return;   // 这一场已经是这把了
  if(mine.length>1){const next=mine.find(s=>s!==tgt&&!(s.picks||{})[key]);strTarget[key]=(next||tgt).id}   // 选完一场，自动切到还没选的那一场
  mutate('mass-signup',{id:tgt.id,key,weapon:d.id});   // 每一场单独记自己的武器，不会互相覆盖
 }
 document.addEventListener('pointerdown',e=>{const strip=e.target.closest?.('.weapon-strip.is-live');if(!strip||changing)return;stripDrag={strip,id:null,pointer:e.pointerId};try{strip.setPointerCapture(e.pointerId)}catch{}stripHover(e)},true);
 document.addEventListener('pointermove',e=>{if(stripDrag&&e.pointerId===stripDrag.pointer)stripHover(e)},true);
 document.addEventListener('pointerup',e=>{if(!stripDrag||e.pointerId!==stripDrag.pointer)return;const d=stripDrag;stripDrag=null;stripCommit(d)},true);
 document.addEventListener('pointercancel',()=>{if(stripDrag){stripReset(stripDrag.strip);stripDrag=null}},true);
 const hhmm=v=>String(v||'').slice(11,16),mmdd=v=>String(v||'').slice(5,10);
 const slotLabel=n=>L('第'+n+'场','第'+n+'場','Slot '+n,'รอบที่ '+n,n+'회차','Lượt '+n);
 // 有炸弹队的场次：人数分开写主团 / 炸弹队（和后台一样）
 const mainL=()=>L('主团','主團','Main','ทีมหลัก','본대','Đội chính'),bombL=()=>L('炸弹队','炸彈隊','Bomb','ทีมระเบิด','폭탄조','Đội bom');
 const splitHtml=(sl,tag='b')=>sl.bombTotal?`<span class="mc-split"><span>${mainL()} <${tag}>${sl.filled-sl.bombFilled}</${tag}>/${sl.total-sl.bombTotal}</span><span>${bombL()} <${tag}>${sl.bombFilled}</${tag}>/${sl.bombTotal}</span></span>`:'';
 function slotsOf(a){
  if(a.mates&&a.mates.length)return a.mates.map(m=>({id:m.id,signupTeams:m.signupTeams,slot:m.slot,start:m.start,filled:m.filled,total:m.total,bombFilled:m.bombFilled||0,bombTotal:m.bombTotal||0,open:m.open,mine:m.mine||'',members:m.members||{},picks:m.picks||{},location:m.location||'',lock:m.commander?.slot||''}));
  return [{id:a.id,signupTeams:a.signupTeams,slot:a.slot||0,location:a.location||'',start:a.start,filled:a.filled,total:a.total,bombFilled:a.bombFilled||0,bombTotal:a.bombTotal||0,open:a.open!==false,mine:a.me||'',members:Object.fromEntries(a.rows.filter(r=>r.member).map(r=>[r.key,r.member])),picks:Object.fromEntries(a.rows.filter(r=>r.pick&&r.member).map(r=>[r.key,r.pick])),lock:a.rows.find(r=>r.locked)?.key||''}];
 }
 const slotNo=sl=>sl.slot||1;
 function canTake(sl,key,viewer){const holder=sl.members[key];return sl.open&&!holder&&sl.lock!==key&&!(sl.lock&&sl.members[sl.lock]&&sl.members[sl.lock].toLowerCase()===viewer)&&!rosterBlocked(sl,key)&&!isCaptainKey(key)&&!viewerCaptain(viewer)}
 // ---- 炸弹队与 Looter：报名页多出“Looter”（各队 Looter 岗位集中列出）和“炸弹队·队名”两种标签 ----
 let extraTab='',bombPart=0,pcBombPart={};   // pcBombPart：电脑端每支炸弹队当前看的小队；bombPart：炸弹队超过 20 人时手机端当前看的小队（0=1队）      // ''=普通队伍；'__looter'=Looter 汇总；其余=炸弹队编号
 const bombsOf=a=>a?.bombs||[],bombFor=key=>bombsOf(data?.active).find(b=>String(key).startsWith(b.id+':'));
 const isCaptainKey=key=>bombsOf(data?.active).some(b=>b.captainSlot===key);
 const viewerCaptain=viewer=>bombsOf(data?.active).some(b=>b.captain&&b.captain.toLowerCase()===viewer);
 function rosterBlocked(sl,key){
  if(Array.isArray(sl.signupTeams))return !sl.signupTeams.includes(key.split(':')[0]);
  const b=bombFor(key);
  return b?!b.inRoster:bombsOf(data?.active).some(x=>x.inRoster);
 }
 const rosterReason=key=>bombFor(key)?L('仅限名单','僅限名單','Roster only','เฉพาะในรายชื่อ','명단 전용','Chỉ danh sách'):L('请报炸弹队','請報炸彈隊','Bomb only','ทีมบอมบ์เท่านั้น','폭탄 분대 전용','Đội Bomb');
 function rosterNote(a,slots){
  const names=bombsOf(a).filter(b=>slots.some(sl=>!rosterBlocked(sl,b.id+':0'))).map(b=>b.name);
  if(!names.length||slots.some(sl=>teams.some(t=>!rosterBlocked(sl,t.id+':0'))))return '';
  return '<p class="mass-registration-state" role="status">'+esc(L('本场请报名炸弹队','本場請報名炸彈隊','Sign up with your bomb squad','รอบนี้กรุณาลงชื่อกับทีมบอมบ์','이번 회차는 소속 폭탄 분대로 신청하세요','Vui lòng đăng ký đội Bomb của bạn')+' · '+names.join(' / '))+'</p>';
 }
 const bombLabel=b=>L('炸弹队','炸彈隊','Bomb squad','ทีมบอมบ์','폭탄 분대','Đội Bomb')+' · '+b.name;
 const looterRows=a=>a.rows.filter(r=>r.role==='looter'&&r.team!=='special');
 function teamName(a,team){const b=bombsOf(a).find(x=>x.id===team);if(b)return bombLabel(b);if(team==='special')return t('looter');return teamTag(teams.findIndex(x=>x.id===team)+1)}
 function bombBanner(b){
  const state=L('仅本队名单内成员可报名','僅本隊名單內成員可報名','Squad roster only','เฉพาะสมาชิกในรายชื่อทีมนี้','이 분대 명단에 있는 멤버만 신청 가능','Chỉ người trong danh sách đội được đăng ký');
  const cap=b.captain?L('队长：','隊長：','Captain: ','หัวหน้าทีม: ','대장: ','Đội trưởng: ')+b.captain:'';
  const out=b.captain?L('你不在这支炸弹队的名单里，请联系队长 '+b.captain,'你不在這支炸彈隊的名單中，請聯繫隊長 '+b.captain,"You're not on this squad's roster. Please contact captain "+b.captain+'.','คุณไม่อยู่ในรายชื่อของทีมนี้ โปรดติดต่อหัวหน้าทีม '+b.captain,'이 분대 명단에 없습니다. 대장 '+b.captain+'에게 문의하세요.','Bạn không có trong danh sách. Hãy liên hệ đội trưởng '+b.captain+'.'):L('你不在这支炸弹队的名单里','你不在這支炸彈隊的名單中',"You're not on this squad's roster.",'คุณไม่อยู่ในรายชื่อของทีมนี้','이 분대 명단에 없습니다.',"Bạn không có trong danh sách đội này.");
  const mine=b.inRoster?L('你在名单内','你在名單內',"You're on the roster",'คุณอยู่ในรายชื่อ','명단에 포함되어 있습니다',"Bạn có trong danh sách"):out;
  return `<div class="cloud-bomb-banner ${b.locked?'is-locked':''} ${!b.inRoster?'is-out':''}"><b class="cbb-name">${esc(bombLabel(b))}</b><span class="cbb-state">${esc(state)}</span>${cap?`<small>${esc(cap)}</small>`:''}${mine?`<em>${esc(mine)}</em>`:''}</div>`;
 }
 function extraTabButtons(a,slots,where){
  const btn=(id,label,rows,cls)=>{const counts=slots.map(sl=>rows.filter(r=>sl.members[r.key]).length),pct=rows.length?Math.min(100,Math.round(Math.max(...counts)/rows.length*100)):0;return `<button type="button" class="cloud-extra-tab ${cls}" data-cloud-tab="${esc(id)}" aria-pressed="${extraTab===id}"><span class="team-letter">${esc(label)}</span><b>${slots.length>1?counts.map((c,j)=>`<span class="c c${slotNo(slots[j])}">${c}</span>`).join(''):counts[0]}<small>/${rows.length}</small></b><span class="team-prog" aria-hidden="true"><i style="width:${pct}%"></i></span></button>`};
  if(where==='before'){const rows=looterRows(a);return rows.length?btn('__looter','Looter',rows,'is-looter'):''}
  return bombsOf(a).map(b=>btn(b.id,b.name,a.rows.filter(r=>r.team===b.id),'is-bomb'+(b.locked?' is-locked':''))).join('');
 }
 function looterBlock(a,slots,viewer){
  const rows=looterRows(a),groups=[...new Set(rows.map(r=>r.team))];
  return `<p class="cloud-looter-note">${esc(L('各队的 Looter 岗位都在这里，报名后算在那一队。','各隊的 Looter 崗位都在這裡，報名後算在那一隊。','All Looter slots from every team. Signing up puts you in that team.','ตำแหน่ง Looter ของทุกทีมอยู่ที่นี่ ลงชื่อแล้วจะอยู่ในทีมนั้น','모든 팀의 Looter 자리가 여기 있습니다. 신청하면 해당 팀에 들어갑니다.','Tất cả ô Looter của mọi đội. Đăng ký sẽ đưa bạn vào đội đó.'))}</p>`+groups.map(team=>`<h3 class="special-heading cloud-looter-team">${esc(teamName(a,team))}</h3><section class="signup-sheet cloud-sheet-rows">${rows.filter(r=>r.team===team).map(r=>signupRow(r,r.index,slots,viewer)).join('')}</section>`).join('');
 }
 function tabBody(a,slots,viewer){
  if(extraTab==='__looter'&&!looterRows(a).length||extraTab&&extraTab!=='__looter'&&!bombsOf(a).some(b=>b.id===extraTab))extraTab='';
  if(extraTab==='__looter')return looterBlock(a,slots,viewer);
  const b=bombsOf(a).find(x=>x.id===extraTab),rows=a.rows.filter(r=>r.team===(b?b.id:s.selectedTeam));
  // 炸弹队超过 20 人：和主团一样用状态栏切换 1队/2队…，每次只显示一个小队
  if(b&&rows.length>20){const parts=Math.ceil(rows.length/20);if(bombPart>=parts)bombPart=0;
   const bar=`<div class="team-switch many-teams bomb-parts" role="group" aria-label="Bomb squad teams">${Array.from({length:parts},(_,p)=>{const part=rows.slice(p*20,p*20+20),counts=slots.map(sl=>part.filter(r=>sl.members[r.key]).length),pct=part.length?Math.min(100,Math.round(Math.max(...counts)/part.length*100)):0;return `<button type="button" data-bomb-part="${p}" aria-pressed="${bombPart===p}"><span class="team-letter">${esc(teamTag(p+1))}</span><b>${slots.length>1?counts.map((c,j)=>`<span class="c c${slotNo(slots[j])}">${c}</span>`).join(''):counts[0]}<small>/${part.length}</small></b><span class="team-prog" aria-hidden="true"><i style="width:${pct}%"></i></span></button>`}).join('')}</div>`;
   return bombBanner(b)+bar+`<section class="signup-sheet cloud-sheet-rows is-bomb">${rows.slice(bombPart*20,bombPart*20+20).map((r,j)=>signupRow(r,bombPart*20+j,slots,viewer)).join('')}</section>`}
  return (b?bombBanner(b):'')+`<section class="signup-sheet cloud-sheet-rows ${b?'is-bomb':''}">${rows.map((r,i)=>signupRow(r,i,slots,viewer)).join('')}</section>`;
 }
 document.addEventListener('click',e=>{const pcp=e.target.closest?.('[data-pc-bomb-part]');if(pcp&&window.GUILDKIT_CLOUD_MODE){e.preventDefault();const [id,k]=pcp.dataset.pcBombPart.split(':');pcBombPart[id]=Number(k)||0;sheet=null;render();return}
  const part=e.target.closest?.('[data-bomb-part]');if(part&&window.GUILDKIT_CLOUD_MODE){e.preventDefault();bombPart=Number(part.dataset.bombPart)||0;sheet=null;render();return}
  const tab=e.target.closest?.('[data-cloud-tab]');if(tab&&window.GUILDKIT_CLOUD_MODE){e.preventDefault();if(extraTab!==tab.dataset.cloudTab)bombPart=0;extraTab=tab.dataset.cloudTab;sheet=null;render();const sw=document.querySelector('.team-switch.has-extra'),on=sw?.querySelector('[aria-pressed="true"]');if(sw&&on)sw.scrollLeft=Math.max(0,on.offsetLeft-(sw.clientWidth-on.offsetWidth)/2);return}
  if(e.target.closest?.('[data-team-select]')&&extraTab){extraTab=''}},true);
 function dayCards(a){
  const groups=[],seen=new Set();
  for(const x of data.activities){const k=x.group||x.id;if(seen.has(k))continue;seen.add(k);groups.push(data.activities.filter(y=>(y.group||y.id)===k).sort((p,q)=>(p.slot||0)-(q.slot||0)))}
  if(groups.length<2)return '';   // 只有一晚时，下面的大卡片已经有同样信息，不再重复；多晚时这里用来切换日期
  return `<div class="cloud-activity-cards cloud-day-cards">${groups.map(g=>`<button type="button" class="cloud-day-card" data-cloud-activity="${esc(g[0].id)}" aria-pressed="${g.some(x=>x.id===a.id)}"><span class="cloud-day-head"><b>${esc(mmdd(g[0].start))}</b><small>${g.length>1?L('同晚 '+g.length+' 场','同晚 '+g.length+' 場','Tonight · '+g.length+' slots','คืนนี้ '+g.length+' รอบ','오늘 밤 '+g.length+'회','Tối nay '+g.length+' lượt'):esc(hhmm(g[0].start))}</small></span><span class="cloud-day-slots">${g.map(x=>`<i class="slot-chip s${x.slot||1}"><em>${esc(hhmm(x.start))}</em><b>${x.filled}</b><small>/${x.total}</small>${x.mine?'<u>✓</u>':''}</i>`).join('')}</span></button>`).join('')}</div>`;
 }
 function mdLong(start){try{return new Intl.DateTimeFormat(lang,{timeZone:'Asia/Shanghai',month:'long',day:'numeric'}).format(new Date(start+':00+08:00'))}catch{return mmdd(start)}}
 const mxPinC='<svg class="mx-pin" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 22s7-6.2 7-12a7 7 0 1 0-14 0c0 5.8 7 12 7 12z" fill="currentColor"/><circle cx="12" cy="10" r="2.6" fill="#0b0b0d"/></svg>';
 function infoCard(a,slots){
  const multi=slots.length>1,rowOf=k=>a.rows.find(r=>r.key===k);
  const status=sl=>{const r=sl.mine&&rowOf(sl.mine);if(!r)return `<p class="mx-state">${L('尚未报名','尚未報名','Not registered','ยังไม่สมัคร','미신청','Chưa đăng ký')}</p>`;const idx=teams.findIndex(x=>x.id===r.team);return `<p class="mx-state registered">${L('已报名','已報名','Registered','สมัครแล้ว','신청 완료','Đã đăng ký')} · ${esc(teamName(a,r.team))} · ${esc(r.equipment==='ROLE_LOOTER'?'Looter':weaponName((sl.picks||{})[sl.mine]||r.equipment))}</p>`};
  const closed=slots.every(x=>!x.open),tba=L('地点待公布','地點待公布','Location TBA','รอประกาศ','장소 미정','Địa điểm chưa công bố'),locs=slots.map(x=>(x.location||'').trim()),common=locs.every(v=>v===locs[0]);
  const tag=closed?L('管理员已组队完成','管理員已組隊完成','Teams finalized','จัดทีมเสร็จแล้ว','편성 완료','Đã chốt đội hình'):multi?L('同晚 '+slots.length+' 场','同晚 '+slots.length+' 場','Tonight · '+slots.length+' slots','คืนนี้ '+slots.length+' รอบ','오늘 밤 '+slots.length+'회','Tối nay '+slots.length+' lượt'):t('available');
  return `<section class="mx-card mx-info"><header class="mx-head"><div class="mx-date"><small>MASS</small><h2>${esc(mdLong(a.start))}</h2></div><span class="mx-tag ${closed?'is-closed':''}">${tag}</span></header>${common?`<p class="mx-place">${mxPinC}<span>${esc(locs[0]||tba)}</span></p>`:''}<div class="mx-slots n${slots.length}">${slots.map((sl,i)=>`<div class="mx-slot s${slotNo(sl)}"><div class="mx-time"><i>${sl.slot?esc(slotLabel(sl.slot)):L('开组','開組','Start','เริ่ม','집결','Bắt đầu')}</i><b>${esc(hhmm(sl.start))}</b></div><div class="mx-body"><span class="mx-count">${splitHtml(sl)||`<b>${sl.filled}</b> / ${sl.total}`}</span>${common?'':`<p class="mx-place">${mxPinC}<span>${esc(locs[i]||tba)}</span></p>`}${status(sl)}${sl.open?'':`<small>${L('已组队完成','已組隊完成','Finalized','เสร็จแล้ว','편성 완료','Đã chốt')}</small>`}</div></div>`).join('')}</div></section>`;
 }

 function teamTabs(slots){
  // 手机报名页队伍栏：不再单列 Looter（Looter 岗位就在各队名单里）；有炸弹队时左边放 1/2/3 队，右边单独列炸弹队，点了切到炸弹队名单
  const a=data?.active,bombs=a?bombsOf(a):[];
  const main=`<div class="team-switch many-teams" role="group" aria-label="MASS teams">${teams.map((tm,i)=>{const counts=slots.map(sl=>Object.keys(sl.members).filter(k=>k.startsWith(tm.id+':')).length),pct=Math.min(100,Math.round(Math.max(...counts)/20*100));return `<button data-team-select="${esc(tm.id)}" aria-pressed="${!extraTab&&s.selectedTeam===tm.id}"><span class="team-letter">${teamTag(i+1)}</span><b>${slots.length>1?counts.map((c,j)=>`<span class="c c${slotNo(slots[j])}">${c}</span>`).join(''):counts[0]}<small>/20</small></b><span class="team-prog" aria-hidden="true"><i style="width:${pct}%"></i></span></button>`}).join('')}</div>`;
  if(!bombs.length)return main;
  return `<div class="team-split">${main}<div class="team-bombs"><small>${esc(L('炸弹队','炸彈隊','Bomb squad','ทีมบอมบ์','폭탄 분대','Đội Bomb'))}</small><div class="team-switch many-teams" role="group" aria-label="Bomb squads">${extraTabButtons(a,slots,'after')}</div></div></div>`;
 }

 // ---- 自由位：管理员只限定岗位（坦克/奶妈/辅助/输出），成员报名后在这个岗位的武器里自己选一把 ----
 const freeRoleOf=id=>{const m=/^FREE_(TANK|HEALER|SUPPORT|DPS)$/.exec(String(id||''));return m?m[1].toLowerCase():''};
 const freeLabel=()=>L('自由位','自由位','Free slot','ตำแหน่งอิสระ','자유 자리','Ô trống');
 const catalogWeapon=id=>(window.WEAPON_CATALOG?.weapons||[]).find(w=>w.id===id);
 const catIcon=id=>{const w=catalogWeapon(id);return w?.icon?`<img src="${esc(w.icon)}" alt="">`:''};
 {const base=typeof weaponName==='function'?weaponName:null;if(base)weaponName=id=>freeRoleOf(id)?freeLabel()+' · '+t(freeRoleOf(id)):base(id)}
 function freeWeaponHtml(r,slots,live,mineHere,chosenId){
  chosenId=mineHere.map(sl=>(sl.picks||{})[r.key]).find(Boolean)||'';      // 同晚两场时另一场这个位置不一定是自由位，取已选的那一场
  const fr=freeRoleOf(r.equipment),shown=live?chosenId:(slots.map(sl=>sl.members[r.key]&&(sl.picks||{})[r.key]).find(Boolean)||'');
  const icon=shown&&catIcon(shown)||`<span class="free-icon role-${esc(fr)}" aria-hidden="true">${esc(L('自由','自由','Free','อิสระ','자유','Miễn phí'))}</span>`;
  const name=shown?weaponName(shown):freeLabel()+' · '+t(fr);
  const need=live&&!chosenId;
  const btn=live?`<button type="button" class="free-choose ${need?'is-need':''}" data-cloud-free="${esc(r.key)}" ${changing?'disabled':''}>${esc(chosenId?L('换武器','換武器','Change','เปลี่ยนอาวุธ','무기 변경','Đổi'):L('选武器','選武器','Choose weapon','เลือกอาวุธ','무기 선택','Chọn vũ khí'))}</button>`:'';
  const note=need?L('请选一把'+t(fr)+'武器','請選一把'+t(fr)+'武器','Choose a '+t(fr)+' weapon','โปรดเลือกอาวุธ '+t(fr),t(fr)+' 무기를 선택하세요','Chọn một vũ khí '+t(fr)):shown?freeLabel()+' · '+t(fr):t(fr)+' · '+L('报名后自己选武器','報名後自己選武器','choose your weapon after signing up','ลงชื่อแล้วเลือกอาวุธเอง','신청 후 무기 직접 선택','chọn vũ khí sau khi đăng ký');
  return `<div class="signup-weapon is-free ${need?'is-need':''}">${icon}<div><b>${esc(name)}</b><small>${esc(note)}</small>${btn}</div></div>`;
 }
 let freePick=null;   // 正在给哪个自由位选武器：{key, role, q}
 function freeGrid(){
  const q=(freePick.q||'').trim().toLowerCase(),cur=freePick.current;
  const list=(window.WEAPON_CATALOG?.weapons||[]).filter(w=>(w.roles||[]).includes(freePick.role)&&(!q||[w.id,...(w.names||[]),...(w.aliases||[])].some(x=>String(x).toLowerCase().includes(q))));
  if(!list.length)return `<p class="mw-hint">${esc(L('没有匹配的武器','沒有符合的武器','No matching weapons','ไม่พบอาวุธที่ตรงกัน','일치하는 무기가 없습니다','Không có vũ khí phù hợp'))}</p>`;
  const fams=Object.fromEntries((window.WEAPON_CATALOG?.families||[]).map(f=>[f.id,f.names[languages.indexOf(lang)]||f.names[2]]));
  return `<div class="mw-pick-grid">${list.map(w=>`<button type="button" class="mw-pick ${w.id===cur?'is-current':''}" data-free-choose="${esc(w.id)}">${catIcon(w.id)}<span><b>${esc(weaponName(w.id))}</b><small>${esc(w.id===cur?L('当前选择','目前選擇','Current','ที่เลือกอยู่','현재 선택','Hiện tại'):fams[w.family]||'')}</small></span></button>`).join('')}</div>`;
 }
 function openFreePicker(key){
  const a=data?.active;if(!a)return;const r=a.rows.find(x=>x.key===key),role=freeRoleOf(r?.equipment);if(!role)return;
  const mine=slotsOf(a).filter(sl=>sl.mine===key&&sl.open&&!rosterBlocked(sl,key));if(!mine.length)return;
  freePick={key,role,q:'',current:(mine[0].picks||{})[key]||''};
  modal(`<div class="mw-picker free-picker"><h2>${esc(L('选择你的'+t(role)+'武器','選擇你的'+t(role)+'武器','Choose your '+t(role)+' weapon','เลือกอาวุธ '+t(role)+' ของคุณ','내 '+t(role)+' 무기 선택','Chọn vũ khí '+t(role)+' của bạn'))}</h2><p class="mw-hint">${esc(L('开组前都可以再换。','開組前都可以再換。','You can change it until the session starts.','เปลี่ยนได้จนกว่าจะเริ่ม','시작 전까지 바꿀 수 있습니다.','Bạn có thể đổi cho đến khi phiên bắt đầu.'))}</p><div class="mw-tools"><input type="search" data-free-q autocomplete="off" placeholder="${esc(L('搜索武器或俗称','搜尋武器或俗稱','Search weapons','ค้นหาอาวุธ','무기 검색','Tìm vũ khí'))}" aria-label="${esc(L('搜索武器或俗称','搜尋武器或俗稱','Search weapons','ค้นหาอาวุธ','무기 검색','Tìm vũ khí'))}"></div><div data-free-grid>${freeGrid()}</div></div>`);
 }
 document.getElementById('dialog')?.addEventListener('close',()=>{freePick=null});
 document.addEventListener('input',e=>{const q=e.target.closest?.('[data-free-q]');if(q&&freePick){freePick.q=q.value;const g=document.querySelector('[data-free-grid]');if(g)g.innerHTML=freeGrid()}});
 document.addEventListener('click',e=>{
  const open=e.target.closest?.('[data-cloud-free]');if(open&&window.GUILDKIT_CLOUD_MODE){e.preventDefault();e.stopPropagation();if(!changing)openFreePicker(open.dataset.cloudFree);return}
  const pick=e.target.closest?.('[data-free-choose]');if(!pick||!freePick)return;e.preventDefault();
  const key=freePick.key,weapon=pick.dataset.freeChoose,mine=slotsOf(data.active).filter(sl=>sl.mine===key&&sl.open&&!rosterBlocked(sl,key));
  document.getElementById('dialog')?.close();freePick=null;if(!mine.length)return;
  const main=mine.find(sl=>sl.id===data.active.id)||mine[0],others=mine.filter(sl=>sl!==main);
  (async()=>{for(const sl of others){try{await siteApi('mass-signup',{id:sl.id,key,weapon})}catch{}}      // 另一场这个位置不一定也是自由位：选不了就跳过
   mutate('mass-signup',{id:main.id,key,weapon})})();
 },true);
 function signupRow(r,i,slots,viewer){
  const wi_=weaponIndex(r.equipment),multi=slots.length>1,altIdx=(r.alts||[]).map(weaponIndex).filter(a=>a>=0);
  const mineHere=slots.filter(sl=>sl.mine===r.key&&sl.open&&!rosterBlocked(sl,r.key)),live=mineHere.length>0,tgt=live?targetSlot(r.key,mineHere):null,chosenId=live?((tgt.picks||{})[r.key]||''):'';
  const optionIds=[r.equipment,...(r.alts||[])].filter(id=>weaponIndex(id)>=0);
  const picksHere=slots.map(sl=>({sl,who:sl.members[r.key],pk:(sl.picks||{})[r.key]})).filter(x=>x.who&&x.pk&&optionIds.includes(x.pk)),anyPick=picksHere.length>0;
  const optionCells=optionIds.flatMap(id=>{const ps=picksHere.filter(x=>x.pk===id),people=[...new Set(ps.map(x=>String(x.who).toLowerCase()))];   // 同一个人两场选了同一把：合成一个图标（角标 1 2）；不同的人：各一个图标
   return people.length?people.map(n=>{const mine=ps.filter(x=>String(x.who).toLowerCase()===n);return {id,sls:mine.map(x=>x.sl),mineHere:mine.some(x=>x.sl.mine===r.key)}}):[{id,sls:[],mineHere:false}]});
  const fr=freeRoleOf(r.equipment);
  const weaponHtml=fr?freeWeaponHtml(r,slots,live,mineHere,chosenId):altIdx.length
   ?`<div class="signup-weapon has-alts ${optionCells.length>3?'is-wide':''}"><div class="weapon-strip ${live?'is-live':''}" style="--n:${optionCells.length}" data-cloud-strip="${esc(r.key)}" data-chosen="${esc(chosenId)}" role="${live?'listbox':'group'}" aria-label="${L('可选武器','可選武器','Weapon options','อาวุธที่เลือกได้','선택 가능한 무기','Tùy chọn vũ khí')}">${optionCells.map(({id,sls,mineHere:isMine})=>{const i=weaponIndex(id),sl=sls[0];const cls=['weapon-chip',sl?'is-pick':'',sl&&multi?'s'+slotNo(sl):'',sls.length>1?'is-both':'',sl&&isMine?'is-chosen':'',(anyPick&&!sl)?'is-dim':''].join(' ');return `<button type="button" class="${cls}" data-weapon-id="${esc(id)}" tabindex="${live?0:-1}" aria-label="${esc(wn(i))}" aria-selected="${!!sl}" title="${esc(wn(i))}"><img src="${weapons[i]?.icon||''}" alt="">${sl&&multi?`<span class="wb">${sls.map(x=>`<i class="s${slotNo(x)}">${slotNo(x)}</i>`).join('')}</span>`:''}</button>`}).join('')}</div>${live&&mineHere.length>1?`<span class="wt" role="group" aria-label="${L('为哪一场选武器','為哪一場選武器','Which session','เลือกให้รอบไหน','어느 회차','Phiên nào')}">${mineHere.map(sl=>`<button type="button" class="s${slotNo(sl)} ${sl===tgt?'on':''}" data-cloud-target="${esc(r.key)}" data-slot-id="${esc(sl.id)}" aria-pressed="${sl===tgt}">${slotNo(sl)}</button>`).join('')}</span>`:''}<div><small>${live&&mineHere.length>1?`<b>${slotLabel(slotNo(tgt))}</b><br>${L('左右拖选','左右拖選','Drag','ลากเลือก','밀어 선택','Kéo')}`:live?(chosenId?`<b>${L('已锁定','已鎖定','Locked','ล็อกแล้ว','확정','Đã khóa')}</b>`:L('左右拖<br>选武器','左右拖<br>選武器','Drag to<br>choose','ลากเพื่อ<br>เลือก','밀어서<br>선택','Kéo để<br>chọn')):`<b>${optionIds.length}${L('选1','選1',' pick 1','เลือก 1','택1',' chọn 1')}</b><br>${L('报名后选择','報名後選擇','choose after signing up','เลือกหลังลงชื่อ','신청 후 선택','chọn sau khi đăng ký')}`}</small></div></div>`
   :`<div class="signup-weapon">${wi_>=0&&weapons[wi_]?.icon?`<img src="${weapons[wi_].icon}" alt="">`:'<span class="no-icon">?</span>'}<div><b>${esc(r.equipment==='ROLE_LOOTER'?'Looter':(wi_>=0?wn(wi_):String(r.equipment||'').replace(/^T\d_/,'')))}</b><small>${t(r.role)}</small></div></div>`;
  const chips=slots.map(sl=>{const who=sl.members[r.key];if(!who)return '';const me=who.toLowerCase()===viewer;return `<b class="slot-id s${slotNo(sl)} ${me?'my-id':''}" title="${esc(who)}" ${me?`data-cloud-chip="${esc(sl.id)}" role="button" tabindex="0"`:''}>${multi?`<em>${slotNo(sl)}</em>`:''}<span class="slot-name">${esc(who)}</span></b>`}).join('');
  const free=slots.some(sl=>canTake(sl,r.key,viewer)),picked=sheet?.type==='pick'&&sheet.key===r.key;
  const button=free?`<button type="button" class="choose-slot" data-cloud-pick="${esc(r.key)}" aria-pressed="${picked}" ${changing?'disabled':''}>${picked?'✓ ':''}${t('slot_open')}</button>`:'';
  const lock=!free&&!slots.some(sl=>sl.members[r.key])&&slots.every(sl=>rosterBlocked(sl,r.key))?`<span class="cloud-roster-lock">${esc(rosterReason(r.key))}</span>`:'',cap=isCaptainKey(r.key)?`<em class="cloud-captain">${esc(L('队长','隊長','Captain','หัวหน้าทีม','대장','Đội trưởng'))}</em>`:'';
  return `<div class="signup-row role-${esc(r.role)} ${picked?'picked':''}"><span class="row-index">${String(i+1).padStart(2,'0')}</span>${weaponHtml}<div class="signup-person cloud-person">${chips}${cap}${button}${lock}</div></div>`;
 }
 function sheetView(a,slots,viewer){
  if(!sheet)return '';
  const close=`<button type="button" class="cloud-sheet-x" data-cloud-sheet-close aria-label="${L('关闭','關閉','Close','ปิด','닫기','Đóng')}">×</button>`;
  if(sheet.type==='pick'){
   const r=a.rows.find(x=>x.key===sheet.key);if(!r)return '';const idx=teams.findIndex(x=>x.id===r.team),ok=slots.map(sl=>canTake(sl,r.key,viewer)),all=ok.every(Boolean);
   return `<div class="cloud-sheet" role="dialog"><div class="cloud-sheet-info"><b>${esc(teamName(a,r.team))} · ${esc(r.equipment==='ROLE_LOOTER'?'Looter':weaponName(r.equipment))}</b><small>${L('选择报名的场次','選擇報名的場次','Choose slot(s)','เลือกรอบ','회차 선택','Chọn ô')}</small></div><div class="cloud-sheet-buttons">${slots.map((sl,i)=>`<button type="button" class="s${slotNo(sl)}" data-cloud-sheet="${i}" ${ok[i]&&!changing?'':'disabled'}>${esc(slotLabel(sl.slot))}<small>${esc(hhmm(sl.start))}${ok[i]?'':' · '+(rosterBlocked(sl,r.key)?rosterReason(r.key):L('已占用','已占用','Taken','ไม่ว่าง','마감','Đã có người'))}</small></button>`).join('')}<button type="button" class="both" data-cloud-sheet="both" ${all&&!changing?'':'disabled'}>${L('同时报名','同時報名','Both','ทั้งสองรอบ','모두 신청','Cả hai')}<small>${slots.map(sl=>esc(hhmm(sl.start))).join(' + ')}</small></button></div>${close}</div>`;
  }
  const mine=slots.filter(sl=>sl.mine&&sl.open);
  if(!mine.length)return '';
  const r=a.rows.find(x=>x.key===mine[0].mine);
  return `<div class="cloud-sheet is-cancel" role="dialog"><div class="cloud-sheet-info"><b>${L('取消报名','取消報名','Cancel sign-up','ยกเลิกการสมัคร','신청 취소','Hủy đăng ký')}</b><small>${r?esc(wn(weaponIndex(r.equipment))):''}</small></div><div class="cloud-sheet-buttons">${mine.map(sl=>`<button type="button" class="s${slotNo(sl)} danger" data-cloud-cancel-do="${esc(sl.id)}" ${changing?'disabled':''}>${slots.length>1?esc(slotLabel(sl.slot))+' · '+esc(hhmm(sl.start)):L('取消报名','取消報名','Cancel','ยกเลิก','취소','Hủy')}</button>`).join('')}${mine.length>1?`<button type="button" class="both danger" data-cloud-cancel-do="all" ${changing?'disabled':''}>${L('全部取消','全部取消','Cancel all','ยกเลิกทั้งหมด','모두 취소','Hủy tất cả')}</button>`:''}<button type="button" data-cloud-sheet-close>${L('保留','保留','Keep','เก็บไว้','유지','Giữ')}</button></div></div>`;
 }
 mass=()=>{
  if(!data)return `<section class="card"><h2>${t('mass_signup')}</h2><p role="status">${esc(error||L('正在读取MASS…','正在讀取MASS…','Loading MASS…','กำลังโหลด MASS…','MASS 불러오는 중…','Đang tải MASS…'))}</p><button data-cloud-reload>${t('retry')}</button></section>`;
  // 还没有管理员发布的 MASS：页面留白，只显示一行“尚未发布MASS”；管理员发布后自动出现组队情况
  if(!data.active)return `<p class="mass-none" role="status" style="padding:30vh 0;text-align:center;color:#75757b;font-size:17px;font-weight:700">${L('当前暂无开放的MASS','目前暫無開放的MASS','No open MASS','ยังไม่มี MASS ที่เปิดรับ','신청 가능한 MASS가 없습니다','Không có MASS đang mở')}</p>`;
  const a=data.active,slots=slotsOf(a),viewer=String(me()).toLowerCase();
  if(!teams.some(x=>x.id===s.selectedTeam)&&teams.length)s.selectedTeam=teams[0].id;
  const special=a.rows.filter(r=>r.team==='special');      // 只有旧场次还有独立 Looter 位
  return dayCards(a)+infoCard(a,slots)+(error?`<p class="cloud-error" role="alert">${esc(error)}</p>`:'')+(notice?`<p class="mass-registration-state is-registered" role="status">${esc(notice)}</p>`:'')+rosterNote(a,slots)+teamTabs(slots)+tabBody(a,slots,viewer)+(special.length?`<h3 class="special-heading">${tt('special')}</h3><section class="signup-sheet special-slots">${special.map((r,i)=>signupRow(r,i,slots,viewer)).join('')}</section>`:'')+sheetView(a,slots,viewer);
 };
 // 电脑新版（html[data-pc]）：所有队伍同时铺开成卡片；手机版仍是“选队伍 → 一列位置”
 const massMobile=mass;
 mass=()=>{
  if(!document.documentElement.hasAttribute('data-pc')||!data||!data.active)return massMobile();
  const a=data.active,slots=slotsOf(a),viewer=String(me()).toLowerCase(),special=a.rows.filter(r=>r.team==='special');
  const cards=teams.map((tm,i)=>{const rows=a.rows.filter(r=>r.team===tm.id),filled=rows.filter(r=>slots.some(sl=>sl.members[r.key])).length;
   return `<section class="pc-team card"><header class="pc-team-head"><b>${esc(teamTag(i+1))}</b><small>${filled} / ${rows.length}</small><span class="pc-team-bar"><i style="width:${rows.length?Math.round(filled/rows.length*100):0}%"></i></span></header><div class="signup-sheet cloud-sheet-rows">${rows.map((r,j)=>signupRow(r,j,slots,viewer)).join('')}</div></section>`}).join('');
  // 炸弹队超过 20 人：电脑也只占一列（最右边），卡头放 1队/2队 小切换，和主团一样一屏放下；队名、队长、名单仍是同一支
  const bombCards=bombsOf(a).map(b=>{const all=a.rows.filter(r=>r.team===b.id),parts=Math.max(1,Math.ceil(all.length/20));let p=pcBombPart[b.id]||0;if(p>=parts)p=0;
   const rows=all.slice(p*20,p*20+20),filled=rows.filter(r=>slots.some(sl=>sl.members[r.key])).length;
   const sw=parts>1?`<span class="pc-bomb-parts" role="group" aria-label="Bomb squad teams">${Array.from({length:parts},(_,k)=>{const part=all.slice(k*20,k*20+20),f=part.filter(r=>slots.some(sl=>sl.members[r.key])).length;return `<button type="button" data-pc-bomb-part="${esc(b.id)}:${k}" aria-pressed="${k===p}">${esc(teamTag(k+1))} <small>${f}/${part.length}</small></button>`}).join('')}</span>`:'';
   const hint=[bombLabel(b),b.captain?L('队长','隊長','Captain','หัวหน้าทีม','대장','Đội trưởng')+' · '+b.captain:'',b.inRoster?L('你在名单内','你在名單內',"You're on the roster",'คุณอยู่ในรายชื่อ','명단에 포함되어 있습니다',"Bạn có trong danh sách"):rosterReason(b.id+':0')].filter(Boolean).join(' / ');
   return `<section class="pc-team card pc-bomb ${b.locked?'is-locked':''}"><header class="pc-team-head"><b title="${esc(hint)}"><span class="pc-bomb-prefix">${esc(bombLabel({...b,name:''}))}</span>${esc(b.name)}</b>${parts>1?sw:`<small>${filled} / ${rows.length}</small><span class="pc-team-bar"><i style="width:${rows.length?Math.round(filled/rows.length*100):0}%"></i></span>`}</header><div class="signup-sheet cloud-sheet-rows">${rows.map((r,j)=>signupRow(r,p*20+j,slots,viewer)).join('')}</div></section>`}).join('');
  const looters=looterRows(a),looterFilled=looters.filter(r=>slots.some(sl=>sl.members[r.key])).length;
  // 电脑版 Looter：和“开组时间”同款的深色小卡，各队 Looter 一行一个（队名 + 报名/已报名的人），高度跟时间卡对齐，多了在卡内滚动
  const specialHtml=(looters.length?`<section class="pc-looter-card" aria-label="Looter"><header><b>Looter</b><small>${looterFilled} / ${looters.length}</small></header><div class="pc-looter-list">${looters.map((r,j)=>`<div class="pc-looter-item"><span class="pc-looter-team">${esc(teamName(a,r.team))}</span>${signupRow(r,j,slots,viewer)}</div>`).join('')}</div></section>`:'')+(special.length?`<section class="pc-team card pc-special"><header class="pc-team-head"><b>${esc(tt('special'))}</b></header><div class="signup-sheet special-slots">${special.map((r,j)=>signupRow(r,j,slots,viewer)).join('')}</div></section>`:'');
  return dayCards(a)+`<div class="pc-top">${infoCard(a,slots)}${specialHtml}</div>`+(error?`<p class="cloud-error" role="alert">${esc(error)}</p>`:'')+(notice?`<p class="mass-registration-state is-registered" role="status">${esc(notice)}</p>`:'')+`<div class="pc-teams" style="--tn:${teams.length+bombsOf(a).length}">${cards}${bombCards}</div>`+sheetView(a,slots,viewer);
 };
 // 电脑新版首页：排行榜下方的“⟦coin⟧ / 虹吸库存”卡（点开进账目）。数据用账目页同一个 account-summary，30 秒内不重复请求
 let wallet=null,walletBusy=false,walletAt=0;
 async function loadWallet(){
  if(walletBusy||!window.__viewer||(wallet&&Date.now()-walletAt<30000))return;
  walletBusy=true;const identity=window.__viewer.id;
   try{const [r,c]=await Promise.all([siteApi('account-summary'),siteApi('coin?page=1')]);if(identity===window.__viewer?.id){const rows=(c?.rows||[]).slice(0,10),sig=x=>x?[x.coin,x.siphon?.balance,x.rows[0]?.at,x.rows[0]?.amount].join('|'):'';const next={...r,rows},changed=!wallet||sig(wallet)!==sig(next);wallet=next;walletAt=Date.now();if(changed&&route()==='home')render()}}
  catch{}finally{walletBusy=false}
 }
 // 电脑新版首页 MASS 英雄卡：时间 / 已报名人数 / 我的武器放大；单场带各队进度，同晚两场并排两个时间块；右上角倒计时
 const cdParts=start=>{const ms=Date.parse(String(start)+':00+08:00')-Date.now(),m=Math.floor(Math.abs(ms)/60000),h=Math.floor(m/60),mm=m%60,pre=ms>=0;
  return {label:pre?L('距开组','距開組','Until start','ก่อนเริ่ม','시작까지','Đến khi bắt đầu'):L('已开组','已開組','Started','เริ่มแล้ว','시작 후','Đã bắt đầu'),text:h?L(h+' 小时 '+mm+' 分',h+' 小時 '+mm+' 分',h+' h '+mm+' m',h+' ชม. '+mm+' น.',h+'시간 '+mm+'분',h+' giờ '+mm+' phút'):L(mm+' 分钟',mm+' 分鐘',mm+' min',mm+' นาที',mm+'분',mm+' phút')}};
 const updateCd=()=>document.querySelectorAll('[data-pc-cd]').forEach(e=>{const p=cdParts(e.dataset.pcCd);e.querySelector('small').textContent=p.label;e.querySelector('b').textContent=p.text});
 setInterval(updateCd,20000);
 function pcHero(){
  const a=data?.active;if(!a)return '';
  const slots=slotsOf(a),total=slots.reduce((n,sl)=>n+(sl.filled||0),0),hh=v=>String(v||'').slice(11,16);
  const first=[...slots].sort((p,q)=>String(p.start).localeCompare(String(q.start)))[0],cd=cdParts(first.start);
  const mineOf=sl=>{if(!sl.mine)return null;const r=a.rows.find(x=>x.key===sl.mine);if(!r)return null;const id=(sl.picks||{})[sl.mine]||r.equipment,ti=teams.findIndex(x=>x.id===r.team),wi_=weaponIndex(id);return {team:teamName(a,r.team),name:id==='ROLE_LOOTER'?'Looter':weaponName(id),icon:wi_>=0?wi(wi_):''}};
  const reg=L('已报名','已報名','Registered','สมัครแล้ว','신청 완료','Đã đăng ký'),not=L('未报名','未報名','Not registered','ยังไม่สมัคร','미신청','Chưa đăng ký'),people=L('人已报名','人已報名','registered','คนสมัครแล้ว','명 신청','đã đăng ký');
  const place=(slots.map(x=>(x.location||'').trim()).find(Boolean))||'';
  const top=`<header class="pcm-top"><div class="pcm-date"><small>MASS${slots.length>1?' · '+L('同晚 '+slots.length+' 场','同晚 '+slots.length+' 場','Tonight · '+slots.length+' slots','คืนนี้ '+slots.length+' รอบ','오늘 밤 '+slots.length+'회','Tối nay '+slots.length+' lượt'):''}${place?' · '+esc(place):''}</small><h2>${esc(mdLong(a.start))}</h2></div><div class="pcm-right"><span class="pcm-tag">${total} ${people}</span><div class="pcm-cd" data-pc-cd="${esc(first.start)}"><small>${cd.label}</small><b>${cd.text}</b></div></div></header>`;
  let body;
  if(slots.length===1){
   const sl=slots[0],mine=mineOf(sl);
   const bars=teams.map((tm,i)=>{const cap=a.rows.filter(r=>r.team===tm.id).length,n=Object.keys(sl.members).filter(k=>k.startsWith(tm.id+':')).length;return `<div><span><i>${esc(teamTag(i+1))}</i><i>${n} / ${cap}</i></span><em class="pcm-bar"><u style="width:${cap?Math.round(n/cap*100):0}%"></u></em></div>`}).join('');
   body=`<div class="pcm-panel"><div class="pcm-main"><div class="pcm-time"><small>${L('开组','開組','Start','เริ่ม','시작','Bắt đầu')}</small><b>${hh(sl.start)}</b></div><div class="pcm-mine">${mine?`<small>${esc(mine.team)} · ${reg}</small><div class="w">${mine.icon?`<img src="${mine.icon}" alt="">`:''}<b>${esc(mine.name)}</b></div>`:`<small>${not}</small><b class="none">—</b>`}</div><div class="pcm-count"><small>${people}</small><b>${sl.filled}<u> / ${teams.reduce((n,tm)=>n+a.rows.filter(r=>r.team===tm.id).length,0)+(sl.bombTotal||0)}</u></b>${splitHtml(sl)}</div></div><div class="pcm-teams">${bars}</div></div>`;
  }else{
   body=`<div class="pcm-slots">${slots.map((sl,i)=>{const mine=mineOf(sl);return `<div class="pcm-slot s${slotNo(sl)}${mine?'':' is-open'}"><div class="hd"><small>${esc(slotLabel(sl.slot))}</small><span class="st">${mine?esc(mine.team)+' · '+reg:not}</span></div><b class="t">${hh(sl.start)}</b><div class="ft">${mine?`<span class="w">${mine.icon?`<img src="${mine.icon}" alt="">`:''}${esc(mine.name)}</span>`:`<span class="w">${L('可报名','可報名','Open','เปิดรับ','신청 가능','Mở')}</span>`}<span class="n">${splitHtml(sl,'strong')||`<strong>${sl.filled}</strong> ${people}`}</span></div></div>`}).join('')}</div>`;
  }
  return `<section class="mx-card mx-home pc-mass">${top}${body}<a class="mx-cta" href="#mass">${L('查看我的报名','查看我的報名','View my sign-up','ดูการสมัครของฉัน','내 신청 보기','Xem đăng ký của tôi')} ↗</a></section>`;
 }
 const homeMobile=home;
 home=()=>{
  const h=homeMobile();
  if(!document.documentElement.hasAttribute('data-pc'))return h;
  loadWallet();
  const exempt=wallet?.siphon?.exempt?` <em>${L('豁免','豁免','Exempt','ยกเว้น','면제','Miễn')}</em>`:'';
  const day=at=>{try{return new Intl.DateTimeFormat('sv-SE',{timeZone:'Asia/Shanghai',month:'2-digit',day:'2-digit'}).format(new Date(at*1000))}catch{return ''}};
  const lines=(wallet?.rows||[]).map(r=>`<div class="pc-wallet-line${r.state&&r.state!=='active'?' is-void':''}"><span>${esc(mtr(r.reason))}</span><b class="${r.amount<0?'neg':'pos'}">${r.amount<0?'−':'+'}${coin(Math.abs(r.amount))}</b><i>${day(r.at)}</i></div>`).join('');
  const card=`<a class="pc-wallet" href="#accounts"><div class="pc-wallet-top"><small>${L('⟦coin⟧','⟦coin⟧','⟦coin_en⟧','⟦coin_en⟧','⟦coin_en⟧','⟦coin_en⟧')}</small><strong>${wallet?coin(wallet.coin):'—'}</strong></div><div class="pc-wallet-list">${lines}</div><div class="pc-wallet-foot"><small>${L('虹吸库存','虹吸庫存','Siphon stock','สต็อกไซฟอน','사이펀 재고','Kho Siphon')}${exempt}</small><strong>${wallet?String(wallet.siphon?.balance??0):'—'}</strong></div></a>`;
  const hero=pcHero();
  let out=hero?h.replace(/<section class="mx-card mx-home[\s\S]*?<\/section>/,()=>hero):h;
  return out.replace(/(<div class="home-ranks">[\s\S]*?<\/section>)/,'$1'+card);
 };
 const originalBind=bind;
 bind=()=>{originalBind()};
 async function mutate(operation,payload,more=[]){
  if(changing)return;const identity=window.__viewer?.id,activity=payload.id;
  if(!identity||!activity)return;changing=true;error='';notice='';sheet=null;render();
  try{
   await siteApi(operation,payload);
   for(const extra of more)await siteApi(operation,extra);
   if(identity!==window.__viewer?.id)return;
   s.draftSlot='';
   const result=await siteApi('mass?id='+encodeURIComponent(activity));
   if(identity!==window.__viewer?.id)return;
   if(data?.active?.id===activity||data?.active?.mates?.some(m=>m.id===activity))apply(result);
   notice=t(operation==='mass-signup'?'signup_ok':'cancel_ok');toast(operation==='mass-signup'?'signup_ok':'cancel_ok');
  }catch(e){if(identity===window.__viewer?.id){error=e.message;errorAt=Date.now()}}
  finally{changing=false;render()}
 }
 // 点“报名”/自己的 ID/浮层按钮：放在捕获阶段，先于老的“选位置→确认报名”逻辑，避免它再弹确认栏。
 document.addEventListener('click',e=>{
  if(!window.GUILDKIT_CLOUD_MODE||!data?.active)return;
  const pick=e.target.closest('[data-cloud-pick]'),chip=e.target.closest('[data-cloud-chip]'),opt=e.target.closest('[data-cloud-sheet]'),del=e.target.closest('[data-cloud-cancel-do]'),x=e.target.closest('[data-cloud-sheet-close]'),tg=e.target.closest('[data-cloud-target]');
  if(!pick&&!chip&&!opt&&!del&&!x&&!tg)return;
  e.preventDefault();e.stopImmediatePropagation();
  const a=data.active,slots=slotsOf(a);
  if(tg){strTarget[tg.dataset.cloudTarget]=tg.dataset.slotId;return render()}
  if(x){sheet=null;return render()}
  if(pick){const key=pick.dataset.cloudPick;if(!slots.some(sl=>canTake(sl,key,me().toLowerCase())))return render();if(slots.length>1){sheet={type:'pick',key};return render()}return mutate('mass-signup',{id:a.id,key})}
  if(chip){sheet={type:'cancel'};return render()}
  if(opt){const key=sheet?.key;if(!key)return;const which=opt.dataset.cloudSheet;const targets=which==='both'?slots:[slots[Number(which)]];if(!targets.every(sl=>sl&&canTake(sl,key,me().toLowerCase()))){sheet=null;return render()}if(which==='both')return mutate('mass-signup',{id:slots[0].id,ids:slots.map(sl=>sl.id),key});return mutate('mass-signup',{id:slots[Number(which)].id,key})}
  if(del){const id=del.dataset.cloudCancelDo;if(id==='all'){const ids=slots.filter(sl=>sl.mine&&sl.open).map(sl=>sl.id);return mutate('mass-cancel',{id:ids[0]},ids.slice(1).map(i=>({id:i})))}return mutate('mass-cancel',{id})}
 },true); async function loadAccounts(force=false){
  if(!window.__viewer||accountLoading||accountData&&!force||accountError&&!force)return;
  accountLoading=true;const identity=window.__viewer.id,page=accountPage.coin;
  try{
   const [summary,coinRows,siphonRows,balances,energy,months]=await Promise.all(['account-summary','coin?page='+page,'siphon?page='+accountPage.siphon,'balances','siphon-balances','siphon-months'].map(x=>siteApi(x)));
   if(identity===window.__viewer?.id){accountData={summary,coinRows,siphonRows,balances,energy,months};accountLoaded=Date.now();accountError=''}
  }catch(e){if(identity===window.__viewer?.id)accountError=e.message}
  finally{accountLoading=false;if(route()==='accounts')render()}
 }
 function accountView(){
  const a=accountData,norm=n=>String(n||'').toLowerCase(),mine=norm(me()),byName=new Map();
  for(const row of a.balances)byName.set(norm(row.name),{id:norm(row.name),name:row.name,coin:row.balance,inv:0,left:!row.active,me:norm(row.name)===mine,exempt:false});
  for(const row of a.energy){const item=byName.get(norm(row.name))||{id:norm(row.name),name:row.name,coin:0,left:!row.active,me:norm(row.name)===mine,exempt:false};item.inv=row.balance;item.exempt=!!row.exempt;byName.set(norm(row.name),item)}
  const own=byName.get(mine)||{id:mine,name:me(),left:false,me:true,exempt:false};own.coin=a.summary.coin;own.inv=a.summary.siphon.balance;own.exempt=!!a.summary.siphon.exempt;byName.set(mine,own);
  const date=at=>typeof at==='number'?new Intl.DateTimeFormat(lang,{timeZone:'Asia/Shanghai',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date(at*1000)):at;
  const records=rows=>rows.map(r=>({reason:r.reason+(r.state&&r.state!=='active'?' · '+L('已撤销','已撤銷','Voided','ยกเลิก','취소','Đã hủy'):''),amount:r.amount,date:date(r.at)}));
  return {members:[...byName.values()],coinRecords:records(a.coinRows.rows),coinTotal:a.coinRows.total,siphonRecords:records(a.siphonRows.rows),siphonTotal:a.siphonRows.total,
   totals:{coin:a.summary.coin_totals,siphon:{in:a.summary.siphon.deposit,out:a.summary.siphon.withdrawal}},
   months:{current:a.months.current_month,previous:a.months.previous_month,currentTotal:a.months.current,previousTotal:a.months.previous}};
 }
 accounts=()=>{
  if(!accountData){queueMicrotask(()=>loadAccounts());return `<section class="card"><h1>${t('accounts')}</h1><p role="status">${esc(accountError||L('正在读取云端账目…','正在讀取雲端帳目…','Loading accounts…','กำลังโหลดบัญชี','계정 불러오는 중','Đang tải tài khoản…'))}</p>${accountError?`<button data-cloud-accounts-reload>${t('retry')}</button>`:''}</section>`}
  window.GUILDKIT_ACCOUNTS=accountView();const template=document.createElement('template');template.innerHTML=localAccounts();
  // Exemption tags come only from the cloud siphon account; preview toggles are never applied.
  template.content.querySelector('.acct-only-ex')?.remove();template.content.querySelector('.acct-ex-count')?.remove();
  if(s.account!=='siphon'&&accountData.coinRows.total>50){const pages=Math.max(1,Math.ceil(accountData.coinRows.total/50));template.content.querySelector('.acct-details')?.insertAdjacentHTML('beforeend',`<div class="cloud-ledger-pagination"><button data-cloud-ledger-page="-1" ${accountPage.coin<=1?'disabled':''}>${L('上一页','上一頁','Previous','ก่อนหน้า','이전','Trước')}</button><span>${accountPage.coin}/${pages}</span><button data-cloud-ledger-page="1" ${accountPage.coin>=pages?'disabled':''}>${L('下一页','下一頁','Next','ถัดไป','다음','Tiếp')}</button></div>`)}
  if(s.account==='siphon'&&accountData.siphonRows.total>100){const pages=Math.max(1,Math.ceil(accountData.siphonRows.total/100));template.content.querySelector('.acct-siphon-history')?.insertAdjacentHTML('beforeend',`<div class="cloud-ledger-pagination"><button data-cloud-ledger-page="-1" ${accountPage.siphon<=1?'disabled':''}>${L('上一页','上一頁','Previous','ก่อนหน้า','이전','Trước')}</button><span>${accountPage.siphon}/${pages}</span><button data-cloud-ledger-page="1" ${accountPage.siphon>=pages?'disabled':''}>${L('下一页','下一頁','Next','ถัดไป','다음','Tiếp')}</button></div>`)}
  return (accountError?`<p class="cloud-error" role="alert">${esc(accountError)} <button data-cloud-accounts-reload>${t('retry')}</button></p>`:'')+template.innerHTML;
 };
 document.addEventListener('click',e=>{const b=e.target.closest('[data-cloud-ledger-page],[data-cloud-both],[data-cloud-slot],[data-cloud-activity],[data-cloud-confirm],[data-cloud-cancel],[data-cloud-cancel-open],[data-cloud-dismiss],[data-cloud-reload],[data-cloud-accounts-reload]');if(!b||b.disabled)return;if(b.dataset.cloudLedgerPage){const k=s.account==='siphon'?'siphon':'coin';accountPage[k]=Math.max(1,accountPage[k]+Number(b.dataset.cloudLedgerPage));return loadAccounts(true)}if(b.dataset.cloudBoth!==undefined){bothSlots=b.dataset.cloudBoth==='1';return render()}if(b.hasAttribute('data-cloud-reload'))return refresh(true);if(b.hasAttribute('data-cloud-accounts-reload'))return loadAccounts(true);if(b.dataset.cloudActivity){selected=b.dataset.cloudActivity;pending='';s.draftSlot='';notice='';error='';return refresh(true)}if(b.dataset.cloudSlot){pending=b.dataset.cloudSlot;cancel=false;render();document.querySelector('.cloud-confirm')?.scrollIntoView({block:'nearest',behavior:'smooth'});return}if(b.hasAttribute('data-cloud-confirm'))return mutate('mass-signup',{id:data.active.id,key:pending});if(b.hasAttribute('data-cloud-cancel'))return mutate('mass-cancel',{id:data.active.id});if(b.hasAttribute('data-cloud-cancel-open'))cancel=true;if(b.hasAttribute('data-cloud-dismiss')){pending='';cancel=false}render()});
 const base=render;render=()=>{const identity=window.__viewer?.id||'';if(identity!==actor){actor=identity;notice='';s.draftSlot='';data=null;accountData=null;accountLoaded=0;window.GUILDKIT_ACCOUNTS=null;selected='';pending='';cancel=false;error='';accountError='';accountPage.coin=accountPage.siphon=1;if(typeof guildBattleView!=='undefined'){guildBattleView.data=null;guildBattleView.key='';guildBattleView.serial++}}base();if(!window.__viewer)return;$('#demoBanner').textContent='⟦guild⟧公会';if(!data&&!busy)queueMicrotask(()=>refresh());if(route()==='accounts')loadAccounts(accountLoaded>0&&Date.now()-accountLoaded>30000)};
 // 2026-12-18 审查：以前不管在哪页都每 3 秒请求一次报名接口，是服务器压力最大的地方。只有 MASS 报名页和首页保持 3 秒，其他页 30 秒一次。
 setInterval(()=>{if(!window.__viewer||document.hidden)return;const r=route(),gap=Date.now()-(window.__massPollAt||0);if(gap>=((r==='mass'||r==='home')?2500:30000)){window.__massPollAt=Date.now();refresh()}if(r==='accounts'&&accountLoaded&&Date.now()-accountLoaded>30000)loadAccounts(true)},3000);
 addEventListener('hashchange',()=>{const r=route();if(window.__viewer&&(r==='mass'||r==='home')&&Date.now()-(window.__massPollAt||0)>3000){window.__massPollAt=Date.now();refresh()}});
 render();if(window.__viewer)refresh();
})();


/* 补装板块(真数据) */
// 补装板块（真数据）：电脑版侧栏“补装”入口。死亡记录/击杀详情/申请状态全部来自 /api/regear，提交走 /api/regear-submit。
// 虹吸碎装（截图+装备库）后端尚未开放，这里只放“即将开放”提示。
(()=>{
 if(!window.GUILDKIT_CLOUD_MODE)return;
 const mq=matchMedia('(min-width:1024px)');
 const view=()=>document.getElementById('view');
 const route=()=>location.hash.slice(1).split('?')[0]||'home';
 const esc=v=>String(v??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
 const icon=type=>'https://render.albiononline.com/v1/item/'+encodeURIComponent(type)+'.png?size=64';
 const posName={dps:'输出',tank:'坦克',support:'辅助',healer:'治疗',t10:'T10'};
 const stateLabel={'':'可申请',pending:'待核验',approved:'已核验，等待补装',done:'补装完成',rejected:'已拒绝',withdrawn:'已撤回',old:'不在补装范围'};
 const LIB={"cats":[{"id":"main","name":"主手 / 双手","subs":[{"id":"froststaff","name":"冰霜法杖","items":[{"id":"MAIN_FROSTSTAFF_AVALON","name":"冰嚎法杖","tiers":[4,5,6,7,8]},{"id":"2H_GLACIALSTAFF","name":"冰封法杖","tiers":[4,5,6,7,8]},{"id":"2H_ICEGAUNTLETS_HELL","name":"冰针法杖","tiers":[4,5,6,7,8]},{"id":"MAIN_FROSTSTAFF","name":"天霜法杖","tiers":[4,5,6,7,8]},{"id":"2H_FROSTSTAFF","name":"杰出天霜法杖","tiers":[4,5,6,7,8]},{"id":"2H_FROSTSTAFF_CRYSTAL","name":"极地法杖","tiers":[4,5,6,7,8]},{"id":"2H_ICECRYSTAL_UNDEAD","name":"永霜冰棱","tiers":[4,5,6,7,8]},{"id":"MAIN_FROSTSTAFF_KEEPER","name":"霜雪法杖","tiers":[4,5,6,7,8]}]},{"id":"sword","name":"剑","items":[{"id":"2H_DUALSCIMITAR_UNDEAD","name":"双刀","tiers":[4,5,6,7,8]},{"id":"2H_DUALSWORD","name":"双剑","tiers":[4,5,6,7,8]},{"id":"2H_CLAYMORE_AVALON","name":"拥王阔刃大剑","tiers":[4,5,6,7,8]},{"id":"2H_CLEAVER_HELL","name":"断水剑","tiers":[4,5,6,7,8]},{"id":"MAIN_SWORD_CRYSTAL","name":"无尽之剑","tiers":[4,5,6,7,8]},{"id":"MAIN_SCIMITAR_MORGANA","name":"王者之剑","tiers":[4,5,6,7,8]},{"id":"2H_CLAYMORE","name":"阔刃大剑","tiers":[4,5,6,7,8]},{"id":"MAIN_SWORD","name":"阔剑","tiers":[4,5,6,7,8]}]},{"id":"dagger","name":"匕首","items":[{"id":"2H_DUALSICKLE_UNDEAD","name":"冥使匕首","tiers":[4,5,6,7,8]},{"id":"MAIN_DAGGER","name":"匕首","tiers":[4,5,6,7,8]},{"id":"2H_DAGGERPAIR","name":"双匕首","tiers":[4,5,6,7,8]},{"id":"2H_DAGGERPAIR_CRYSTAL","name":"双子杀手","tiers":[4,5,6,7,8]},{"id":"MAIN_DAGGER_HELL","name":"恶魔之牙","tiers":[4,5,6,7,8]},{"id":"MAIN_RAPIER_MORGANA","name":"血刃","tiers":[4,5,6,7,8]},{"id":"2H_DAGGER_KATAR_AVALON","name":"遏怒拳刃","tiers":[4,5,6,7,8]},{"id":"2H_CLAWPAIR","name":"钩爪","tiers":[4,5,6,7,8]}]},{"id":"crossbow","name":"十字弩","items":[{"id":"2H_CROSSBOW","name":"十字弓","tiers":[4,5,6,7,8]},{"id":"2H_CROSSBOWLARGE_MORGANA","name":"围城弓","tiers":[4,5,6,7,8]},{"id":"2H_CROSSBOW_CANNON_AVALON","name":"塑能炮","tiers":[4,5,6,7,8]},{"id":"2H_DUALCROSSBOW_CRYSTAL","name":"弧光爆破者","tiers":[4,5,6,7,8]},{"id":"2H_REPEATINGCROSSBOW_UNDEAD","name":"愁怨连弩","tiers":[4,5,6,7,8]},{"id":"MAIN_1HCROSSBOW","name":"轻便十字弓","tiers":[4,5,6,7,8]},{"id":"2H_CROSSBOWLARGE","name":"重型十字弓","tiers":[4,5,6,7,8]},{"id":"2H_DUALCROSSBOW_HELL","name":"霹雳连弩","tiers":[4,5,6,7,8]}]},{"id":"arcanestaff","name":"奥术法杖","items":[{"id":"2H_ARCANE_RINGPAIR_AVALON","name":"夜祷之戒","tiers":[4,5,6,7,8]},{"id":"MAIN_ARCANESTAFF","name":"奥术法杖","tiers":[4,5,6,7,8]},{"id":"MAIN_ARCANESTAFF_UNDEAD","name":"巫师法杖","tiers":[4,5,6,7,8]},{"id":"2H_ARCANESTAFF_CRYSTAL","name":"星界法杖","tiers":[4,5,6,7,8]},{"id":"2H_ARCANESTAFF","name":"杰出奥术法杖","tiers":[4,5,6,7,8]},{"id":"2H_ENIGMATICSTAFF","name":"玄秘法杖","tiers":[4,5,6,7,8]},{"id":"2H_ARCANESTAFF_HELL","name":"秘术法杖","tiers":[4,5,6,7,8]},{"id":"2H_ENIGMATICORB_MORGANA","name":"虚无轨迹","tiers":[4,5,6,7,8]}]},{"id":"bow","name":"弓","items":[{"id":"2H_LONGBOW_UNDEAD","name":"低语之弓","tiers":[4,5,6,7,8]},{"id":"2H_BOW_HELL","name":"哀啸之弓","tiers":[4,5,6,7,8]},{"id":"2H_BOW_CRYSTAL","name":"天行者之弓","tiers":[4,5,6,7,8]},{"id":"2H_BOW_KEEPER","name":"巴顿弓","tiers":[4,5,6,7,8]},{"id":"2H_BOW","name":"弓箭","tiers":[4,5,6,7,8]},{"id":"2H_WARBOW","name":"战弓","tiers":[4,5,6,7,8]},{"id":"2H_BOW_AVALON","name":"破雾之弓","tiers":[4,5,6,7,8]},{"id":"2H_LONGBOW","name":"长弓","tiers":[4,5,6,7,8]}]},{"id":"knuckles","name":"拳套","items":[{"id":"2H_KNUCKLES_MORGANA","name":"乌鸦之爪","tiers":[4,5,6,7,8]},{"id":"2H_KNUCKLES_CRYSTAL","name":"力量脉冲护腕","tiers":[4,5,6,7,8]},{"id":"2H_KNUCKLES_SET3","name":"尖刺护手","tiers":[4,5,6,7,8]},{"id":"2H_KNUCKLES_SET2","name":"战斗护腕","tiers":[4,5,6,7,8]},{"id":"2H_KNUCKLES_SET1","name":"格斗手套","tiers":[4,5,6,7,8]},{"id":"2H_KNUCKLES_HELL","name":"炼狱火之手","tiers":[4,5,6,7,8]},{"id":"2H_KNUCKLES_KEEPER","name":"熊卫士之击","tiers":[4,5,6,7,8]},{"id":"2H_KNUCKLES_AVALON","name":"阿瓦隆之拳","tiers":[4,5,6,7,8]},{"id":"2H_IRONGAUNTLETS_HELL","name":"黑掌拳套","tiers":[4,5,6,7,8]}]},{"id":"axe","name":"斧","items":[{"id":"2H_AXE","name":"Khor之手","tiers":[4,5,6,7,8]},{"id":"2H_HALBERD","name":"战戟","tiers":[4,5,6,7,8]},{"id":"MAIN_AXE","name":"战斧","tiers":[4,5,6,7,8]},{"id":"2H_SCYTHE_CRYSTAL","name":"水晶收割者","tiers":[4,5,6,7,8]},{"id":"2H_DUALAXE_KEEPER","name":"熊爪神斧","tiers":[4,5,6,7,8]},{"id":"2H_HALBERD_MORGANA","name":"腐蚀召唤神斧","tiers":[4,5,6,7,8]},{"id":"2H_AXE_AVALON","name":"裂域斧","tiers":[4,5,6,7,8]},{"id":"2H_SCYTHE_HELL","name":"赤炎镰刀","tiers":[4,5,6,7,8]}]},{"id":"firestaff","name":"火焰法杖","items":[{"id":"2H_FIRESTAFF","name":"Vendetta之怒","tiers":[4,5,6,7,8]},{"id":"2H_FIRE_RINGPAIR_AVALON","name":"暮歌之戒","tiers":[4,5,6,7,8]},{"id":"MAIN_FIRESTAFF","name":"火焰法杖","tiers":[4,5,6,7,8]},{"id":"2H_FIRESTAFF_HELL","name":"炎狱法杖","tiers":[4,5,6,7,8]},{"id":"2H_INFERNOSTAFF_MORGANA","name":"炙天法杖","tiers":[4,5,6,7,8]},{"id":"MAIN_FIRESTAFF_CRYSTAL","name":"焰行者法杖","tiers":[4,5,6,7,8]},{"id":"2H_INFERNOSTAFF","name":"赤炎法杖","tiers":[4,5,6,7,8]},{"id":"MAIN_FIRESTAFF_KEEPER","name":"野火法杖","tiers":[4,5,6,7,8]}]},{"id":"holystaff","name":"神圣法杖","items":[{"id":"MAIN_HOLYSTAFF_AVALON","name":"堕神法杖","tiers":[4,5,6,7,8]},{"id":"2H_HOLYSTAFF_HELL","name":"堕落法杖","tiers":[4,5,6,7,8]},{"id":"2H_DIVINESTAFF","name":"崇高法杖","tiers":[4,5,6,7,8]},{"id":"2H_HOLYSTAFF_UNDEAD","name":"救赎法杖","tiers":[4,5,6,7,8]},{"id":"2H_HOLYSTAFF","name":"杰出神圣法杖","tiers":[4,5,6,7,8]},{"id":"MAIN_HOLYSTAFF_MORGANA","name":"注魂法杖","tiers":[4,5,6,7,8]},{"id":"MAIN_HOLYSTAFF","name":"神圣法杖","tiers":[4,5,6,7,8]},{"id":"2H_HOLYSTAFF_CRYSTAL","name":"荣光法杖","tiers":[4,5,6,7,8]}]},{"id":"naturestaff","name":"自然法杖","items":[{"id":"MAIN_NATURESTAFF_KEEPER","name":"德鲁伊法杖","tiers":[4,5,6,7,8]},{"id":"2H_NATURESTAFF","name":"杰出自然法杖","tiers":[4,5,6,7,8]},{"id":"2H_NATURESTAFF_KEEPER","name":"灾荒法杖","tiers":[4,5,6,7,8]},{"id":"2H_WILDSTAFF","name":"狂野法杖","tiers":[4,5,6,7,8]},{"id":"2H_NATURESTAFF_HELL","name":"瘟病法杖","tiers":[4,5,6,7,8]},{"id":"MAIN_NATURESTAFF","name":"自然法杖","tiers":[4,5,6,7,8]},{"id":"MAIN_NATURESTAFF_AVALON","name":"铁须法杖","tiers":[4,5,6,7,8]},{"id":"MAIN_NATURESTAFF_CRYSTAL","name":"锻木法杖","tiers":[4,5,6,7,8]}]},{"id":"cursestaff","name":"诅咒法杖","items":[{"id":"MAIN_CURSEDSTAFF_AVALON","name":"召影法杖","tiers":[4,5,6,7,8]},{"id":"2H_CURSEDSTAFF_MORGANA","name":"天谴法杖","tiers":[4,5,6,7,8]},{"id":"2H_DEMONICSTAFF","name":"恶魔法杖","tiers":[4,5,6,7,8]},{"id":"2H_CURSEDSTAFF","name":"杰出诅咒法杖","tiers":[4,5,6,7,8]},{"id":"MAIN_CURSEDSTAFF_UNDEAD","name":"生咒法杖","tiers":[4,5,6,7,8]},{"id":"MAIN_CURSEDSTAFF_CRYSTAL","name":"腐败呼唤法杖","tiers":[4,5,6,7,8]},{"id":"2H_SKULLORB_HELL","name":"诅咒头颅","tiers":[4,5,6,7,8]},{"id":"MAIN_CURSEDSTAFF","name":"诅咒法杖","tiers":[4,5,6,7,8]}]},{"id":"hammer","name":"锤","items":[{"id":"2H_RAM_KEEPER","name":"守林木桩","tiers":[4,5,6,7,8]},{"id":"2H_HAMMER","name":"巨锤","tiers":[4,5,6,7,8]},{"id":"2H_HAMMER_UNDEAD","name":"撼墓之锤","tiers":[4,5,6,7,8]},{"id":"2H_HAMMER_AVALON","name":"正义之手大锤","tiers":[4,5,6,7,8]},{"id":"MAIN_HAMMER","name":"锤子","tiers":[4,5,6,7,8]},{"id":"2H_DUALHAMMER_HELL","name":"锻造之锤","tiers":[4,5,6,7,8]},{"id":"2H_POLEHAMMER","name":"长锤","tiers":[4,5,6,7,8]},{"id":"2H_HAMMER_CRYSTAL","name":"霆威战锤","tiers":[4,5,6,7,8]}]},{"id":"mace","name":"锤杖","items":[{"id":"2H_MACE_MORGANA","name":"卡姆兰锤杖","tiers":[4,5,6,7,8]},{"id":"MAIN_ROCKMACE_KEEPER","name":"基石锤杖","tiers":[4,5,6,7,8]},{"id":"2H_DUALMACE_AVALON","name":"守誓双锤","tiers":[4,5,6,7,8]},{"id":"MAIN_MACE_CRYSTAL","name":"恐惧风暴君主","tiers":[4,5,6,7,8]},{"id":"2H_FLAIL","name":"晨星","tiers":[4,5,6,7,8]},{"id":"MAIN_MACE_HELL","name":"梦魇锤杖","tiers":[4,5,6,7,8]},{"id":"2H_MACE","name":"重型锤杖","tiers":[4,5,6,7,8]},{"id":"MAIN_MACE","name":"锤杖","tiers":[4,5,6,7,8]}]},{"id":"quarterstaff","name":"长棍","items":[{"id":"2H_DOUBLEBLADEDSTAFF","name":"双刃棍","tiers":[4,5,6,7,8]},{"id":"2H_ROCKSTAFF_KEEPER","name":"平衡铁棍","tiers":[4,5,6,7,8]},{"id":"2H_DOUBLEBLADEDSTAFF_CRYSTAL","name":"幻影双刃","tiers":[4,5,6,7,8]},{"id":"2H_TWINSCYTHE_HELL","name":"灵魂之镰","tiers":[4,5,6,7,8]},{"id":"2H_QUARTERSTAFF_AVALON","name":"觅圣铁头棒","tiers":[4,5,6,7,8]},{"id":"2H_QUARTERSTAFF","name":"铁头棒","tiers":[4,5,6,7,8]},{"id":"2H_IRONCLADEDSTAFF","name":"铁棍","tiers":[4,5,6,7,8]},{"id":"2H_COMBATSTAFF_MORGANA","name":"黑僧棍","tiers":[4,5,6,7,8]}]},{"id":"spear","name":"长矛","items":[{"id":"2H_TRIDENT_UNDEAD","name":"三叉戟","tiers":[4,5,6,7,8]},{"id":"MAIN_SPEAR_LANCE_AVALON","name":"破晓尖枪","tiers":[4,5,6,7,8]},{"id":"2H_HARPOON_HELL","name":"索魂尖枪","tiers":[4,5,6,7,8]},{"id":"2H_GLAIVE_CRYSTAL","name":"裂隙刺刀","tiers":[4,5,6,7,8]},{"id":"2H_GLAIVE","name":"长刀","tiers":[4,5,6,7,8]},{"id":"2H_SPEAR","name":"长枪","tiers":[4,5,6,7,8]},{"id":"MAIN_SPEAR","name":"长矛","tiers":[4,5,6,7,8]},{"id":"MAIN_SPEAR_KEEPER","name":"鹭鸶长矛","tiers":[4,5,6,7,8]}]}]},{"id":"off","name":"副手","subs":[{"id":"torchtype","name":"火炬","items":[{"id":"OFF_HORN_KEEPER","name":"唤雾号角","tiers":[4,5,6,7,8]},{"id":"OFF_TORCH","name":"火把","tiers":[4,5,6,7,8]},{"id":"OFF_TALISMAN_AVALON","name":"神圣权杖","tiers":[4,5,6,7,8]},{"id":"OFF_LAMP_UNDEAD","name":"茔烛","tiers":[4,5,6,7,8]},{"id":"OFF_TORCH_CRYSTAL","name":"蓝焰火炬","tiers":[4,5,6,7,8]},{"id":"OFF_JESTERCANE_HELL","name":"邪杖","tiers":[4,5,6,7,8]}]},{"id":"shieldtype","name":"盾牌","items":[{"id":"OFF_SHIELD_CRYSTAL","name":"不破护符","tiers":[4,5,6,7,8]},{"id":"OFF_SHIELD_HELL","name":"怯懦盾牌","tiers":[4,5,6,7,8]},{"id":"OFF_SHIELD_AVALON","name":"星域神盾","tiers":[4,5,6,7,8]},{"id":"OFF_SHIELD","name":"盾牌","tiers":[4,5,6,7,8]},{"id":"OFF_TOWERSHIELD_UNDEAD","name":"石棺之盾","tiers":[4,5,6,7,8]},{"id":"OFF_SPIKEDSHIELD_MORGANA","name":"破面之盾","tiers":[4,5,6,7,8]}]},{"id":"booktype","name":"魔法书","items":[{"id":"OFF_BOOK","name":"Rosalia的日记","tiers":[4,5,6,7,8]},{"id":"OFF_DEMONSKULL_HELL","name":"怨灵之链","tiers":[4,5,6,7,8]},{"id":"OFF_TOME_CRYSTAL","name":"时凝魔典","tiers":[4,5,6,7,8]},{"id":"OFF_ORB_MORGANA","name":"秘密之眼","tiers":[4,5,6,7,8]},{"id":"OFF_CENSER_AVALON","name":"苍空香炉","tiers":[4,5,6,7,8]},{"id":"OFF_TOTEM_KEEPER","name":"萨满祭环","tiers":[4,5,6,7,8]}]}]},{"id":"head","name":"头盔","subs":[{"id":"cloth_helmet","name":"布甲头盔","items":[{"id":"HEAD_CLOTH_FEY","name":"妖精之鳞帽子","tiers":[4,5,6,7,8]},{"id":"HEAD_CLOTH_SET1","name":"学士风帽","tiers":[4,5,6,7,8]},{"id":"HEAD_CLOTH_KEEPER","name":"德鲁伊风帽","tiers":[4,5,6,7,8]},{"id":"HEAD_CLOTH_HELL","name":"恶灵风帽","tiers":[4,5,6,7,8]},{"id":"HEAD_CLOTH_SET3","name":"法师风帽","tiers":[4,5,6,7,8]},{"id":"HEAD_CLOTH_SET2","name":"牧师风帽","tiers":[4,5,6,7,8]},{"id":"HEAD_CLOTH_ROYAL","name":"皇家风帽","tiers":[4,5,6,7,8]},{"id":"HEAD_CLOTH_AVALON","name":"纯洁风帽","tiers":[4,5,6,7,8]},{"id":"HEAD_CLOTH_MORGANA","name":"邪教徒风帽","tiers":[4,5,6,7,8]}]},{"id":"plate_helmet","name":"板甲头盔","items":[{"id":"HEAD_PLATE_SET1","name":"士兵头盔","tiers":[4,5,6,7,8]},{"id":"HEAD_PLATE_SET3","name":"守卫头盔","tiers":[4,5,6,7,8]},{"id":"HEAD_PLATE_UNDEAD","name":"守墓人头盔","tiers":[4,5,6,7,8]},{"id":"HEAD_PLATE_KEEPER","name":"审判头盔","tiers":[4,5,6,7,8]},{"id":"HEAD_PLATE_HELL","name":"恶魔头盔","tiers":[4,5,6,7,8]},{"id":"HEAD_PLATE_ROYAL","name":"皇家头盔","tiers":[4,5,6,7,8]},{"id":"HEAD_PLATE_FEY","name":"织暮者头盔","tiers":[4,5,6,7,8]},{"id":"HEAD_PLATE_AVALON","name":"英勇头盔","tiers":[4,5,6,7,8]},{"id":"HEAD_PLATE_SET2","name":"骑士头盔","tiers":[4,5,6,7,8]}]},{"id":"leather_helmet","name":"皮甲头盔","items":[{"id":"HEAD_LEATHER_SET3","name":"刺客兜帽","tiers":[4,5,6,7,8]},{"id":"HEAD_LEATHER_HELL","name":"喧嚣兜帽","tiers":[4,5,6,7,8]},{"id":"HEAD_LEATHER_AVALON","name":"坚韧兜帽","tiers":[4,5,6,7,8]},{"id":"HEAD_LEATHER_DRAGON","name":"屠龙者兜帽","tiers":[4,5,6,7,8]},{"id":"HEAD_LEATHER_UNDEAD","name":"幽灵兜帽","tiers":[4,5,6,7,8]},{"id":"HEAD_LEATHER_MORGANA","name":"潜行者兜帽","tiers":[4,5,6,7,8]},{"id":"HEAD_LEATHER_SET2","name":"猎人兜帽","tiers":[4,5,6,7,8]},{"id":"HEAD_LEATHER_ROYAL","name":"皇家兜帽","tiers":[4,5,6,7,8]},{"id":"HEAD_LEATHER_FEY","name":"迷雾行者兜帽","tiers":[4,5,6,7,8]},{"id":"HEAD_LEATHER_SET1","name":"雇佣兵兜帽","tiers":[4,5,6,7,8]}]}]},{"id":"armor","name":"护甲(衣服)","subs":[{"id":"cloth_armor","name":"布甲","items":[{"id":"ARMOR_CLOTH_FEY","name":"妖精之鳞长袍","tiers":[4,5,6,7,8]},{"id":"ARMOR_CLOTH_SET1","name":"学士长袍","tiers":[4,5,6,7,8]},{"id":"ARMOR_CLOTH_KEEPER","name":"德鲁伊长袍","tiers":[4,5,6,7,8]},{"id":"ARMOR_CLOTH_HELL","name":"恶灵长袍","tiers":[4,5,6,7,8]},{"id":"ARMOR_CLOTH_SET3","name":"法师长袍","tiers":[4,5,6,7,8]},{"id":"ARMOR_CLOTH_SET2","name":"牧师长袍","tiers":[4,5,6,7,8]},{"id":"ARMOR_CLOTH_ROYAL","name":"皇家长袍","tiers":[4,5,6,7,8]},{"id":"ARMOR_CLOTH_AVALON","name":"纯洁长袍","tiers":[4,5,6,7,8]},{"id":"ARMOR_CLOTH_MORGANA","name":"邪教徒长袍","tiers":[4,5,6,7,8]}]},{"id":"plate_armor","name":"板甲","items":[{"id":"ARMOR_PLATE_SET1","name":"士兵盔甲","tiers":[4,5,6,7,8]},{"id":"ARMOR_PLATE_SET3","name":"守卫盔甲","tiers":[4,5,6,7,8]},{"id":"ARMOR_PLATE_UNDEAD","name":"守墓人盔甲","tiers":[4,5,6,7,8]},{"id":"ARMOR_PLATE_KEEPER","name":"审判盔甲","tiers":[4,5,6,7,8]},{"id":"ARMOR_PLATE_HELL","name":"恶魔盔甲","tiers":[4,5,6,7,8]},{"id":"ARMOR_PLATE_ROYAL","name":"皇家盔甲","tiers":[4,5,6,7,8]},{"id":"ARMOR_PLATE_FEY","name":"织暮者盔甲","tiers":[4,5,6,7,8]},{"id":"ARMOR_PLATE_AVALON","name":"英勇盔甲","tiers":[4,5,6,7,8]},{"id":"ARMOR_PLATE_SET2","name":"骑士盔甲","tiers":[4,5,6,7,8]}]},{"id":"leather_armor","name":"皮甲","items":[{"id":"ARMOR_LEATHER_SET3","name":"刺客外套","tiers":[4,5,6,7,8]},{"id":"ARMOR_LEATHER_HELL","name":"喧嚣外套","tiers":[4,5,6,7,8]},{"id":"ARMOR_LEATHER_AVALON","name":"坚韧外套","tiers":[4,5,6,7,8]},{"id":"ARMOR_LEATHER_MORGANA","name":"尾行外套","tiers":[4,5,6,7,8]},{"id":"ARMOR_LEATHER_DRAGON","name":"屠龙者外套","tiers":[4,5,6,7,8]},{"id":"ARMOR_LEATHER_UNDEAD","name":"幽灵外套","tiers":[4,5,6,7,8]},{"id":"ARMOR_LEATHER_SET2","name":"猎人外套","tiers":[4,5,6,7,8]},{"id":"ARMOR_LEATHER_ROYAL","name":"皇家外套","tiers":[4,5,6,7,8]},{"id":"ARMOR_LEATHER_FEY","name":"迷雾行者外套","tiers":[4,5,6,7,8]},{"id":"ARMOR_LEATHER_SET1","name":"雇佣兵外套","tiers":[4,5,6,7,8]}]}]},{"id":"shoes","name":"鞋子","subs":[{"id":"cloth_shoes","name":"布甲鞋","items":[{"id":"SHOES_CLOTH_FEY","name":"妖精之鳞便鞋","tiers":[4,5,6,7,8]},{"id":"SHOES_CLOTH_SET1","name":"学士便鞋","tiers":[4,5,6,7,8]},{"id":"SHOES_CLOTH_KEEPER","name":"德鲁伊便鞋","tiers":[4,5,6,7,8]},{"id":"SHOES_CLOTH_HELL","name":"恶灵便鞋","tiers":[4,5,6,7,8]},{"id":"SHOES_CLOTH_SET3","name":"法师便鞋","tiers":[4,5,6,7,8]},{"id":"SHOES_CLOTH_SET2","name":"牧师便鞋","tiers":[4,5,6,7,8]},{"id":"SHOES_CLOTH_ROYAL","name":"皇家便鞋","tiers":[4,5,6,7,8]},{"id":"SHOES_CLOTH_AVALON","name":"纯洁便鞋","tiers":[4,5,6,7,8]},{"id":"SHOES_CLOTH_MORGANA","name":"邪教徒便鞋","tiers":[4,5,6,7,8]}]},{"id":"plate_shoes","name":"板甲鞋","items":[{"id":"SHOES_PLATE_SET1","name":"士兵长靴","tiers":[4,5,6,7,8]},{"id":"SHOES_PLATE_SET3","name":"守卫长靴","tiers":[4,5,6,7,8]},{"id":"SHOES_PLATE_UNDEAD","name":"守墓人长靴","tiers":[4,5,6,7,8]},{"id":"SHOES_PLATE_KEEPER","name":"审判长靴","tiers":[4,5,6,7,8]},{"id":"SHOES_PLATE_HELL","name":"恶魔长靴","tiers":[4,5,6,7,8]},{"id":"SHOES_PLATE_ROYAL","name":"皇家长靴","tiers":[4,5,6,7,8]},{"id":"SHOES_PLATE_FEY","name":"织暮者长靴","tiers":[4,5,6,7,8]},{"id":"SHOES_PLATE_AVALON","name":"英勇长靴","tiers":[4,5,6,7,8]},{"id":"SHOES_PLATE_SET2","name":"骑士长靴","tiers":[4,5,6,7,8]}]},{"id":"leather_shoes","name":"皮甲鞋","items":[{"id":"SHOES_LEATHER_SET3","name":"刺客鞋子","tiers":[4,5,6,7,8]},{"id":"SHOES_LEATHER_HELL","name":"喧嚣鞋子","tiers":[4,5,6,7,8]},{"id":"SHOES_LEATHER_AVALON","name":"坚韧之鞋","tiers":[4,5,6,7,8]},{"id":"SHOES_LEATHER_MORGANA","name":"尾行鞋子","tiers":[4,5,6,7,8]},{"id":"SHOES_LEATHER_DRAGON","name":"屠龙者鞋子","tiers":[4,5,6,7,8]},{"id":"SHOES_LEATHER_UNDEAD","name":"幽灵鞋子","tiers":[4,5,6,7,8]},{"id":"SHOES_LEATHER_SET2","name":"猎人鞋子","tiers":[4,5,6,7,8]},{"id":"SHOES_LEATHER_ROYAL","name":"皇家鞋子","tiers":[4,5,6,7,8]},{"id":"SHOES_LEATHER_FEY","name":"迷雾行者鞋子","tiers":[4,5,6,7,8]},{"id":"SHOES_LEATHER_SET1","name":"雇佣兵鞋子","tiers":[4,5,6,7,8]}]}]}],"enchants":[0,1,2,3,4],"tiers":[4,5,6,7,8]};
 const SLOT_KEY={main:'MainHand',off:'OffHand',head:'Head',armor:'Armor',shoes:'Shoes'};
 const SHOT_SLOTS=['main','off','head','armor','shoes'],SLOT_NAME={main:'主手',off:'副手',head:'头盔',armor:'衣服',shoes:'鞋子'};
 const st={sel:mq.matches?0:-1,shots:[],shotBusy:false,shotMsg:'',data:null,loading:false,error:'',pos:'',posTouched:false,bagOpen:false,busy:false,loadedAt:0,tab:'claims'};
 // 补装视频：按位置要求先交对局视频、管理员通过后才能申请补装；已通过的视频进复盘大厅（武器、评价、标签、点评全公会可见）
 const onPage=()=>route()==='regear'||route()==='review';
 const vs={d:null,loading:false,error:'',busy:false,cat:'',url:'',note:'',f:{category:'',weapon:'',grade:'',q:'',page:1}};
 // 补装公告：补装页顶部“补装规则 / 补装箱位置”入口，默认折叠；内容由后台编辑，点开时才取图片
 const nt={open:'',d:null,at:-1,loading:false,error:'',lb:-1};
 const ntSeen=()=>Number(localStorage.getItem('jg-regear-notice-seen')||0);
 async function ntLoad(){const sum=st.data&&st.data.notice;if(!sum||nt.loading||(nt.d&&nt.at===sum.updated))return;nt.loading=true;nt.error='';ntPaint();try{nt.d=await siteApi('regear-notice');nt.at=sum.updated}catch(e){nt.error=e&&e.message&&e.message!=='offline'?e.message:mtr('读取失败，请稍后再试。')}nt.loading=false;ntPaint()}
 function ntHtml(){
  const sum=st.data&&st.data.notice;if(!sum||(!sum.has_rules&&!sum.images))return '';
  const fresh=sum.updated>ntSeen();
  const btn=(k,label,n)=>`<button type="button" class="rn-btn${nt.open===k?' on':''}" data-rn-open="${k}" aria-expanded="${nt.open===k}">${k==='rules'?'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 3h8l4 4v14H7z"/><path d="M15 3v4h4M10 11h6M10 15h6"/></svg>':'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 8l8-4 8 4v9l-8 4-8-4z"/><path d="M4 8l8 4 8-4M12 12v9"/></svg>'}<span>${mtr(label)}</span>${n?`<small>${n}</small>`:''}<i>${nt.open===k?'▴':'▾'}</i></button>`;
  let body='';
  if(nt.open){
   const d=nt.d;
   if(nt.error)body=`<p class="rn-msg">${esc(nt.error)}</p>`;
   else if(!d||nt.loading)body=`<p class="rn-msg">${mtr('正在读取…')}</p>`;
   else if(nt.open==='rules')body=d.rules.trim()?`<div class="rn-rules">${esc(d.rules)}</div>`:`<p class="rn-msg">${mtr('暂无补装规则')}</p>`;
   else body=d.images.length?`<ul class="rn-imgs">${d.images.map((m,i)=>`<li><button type="button" data-rn-img="${i}"><img src="${m.src}" alt="${esc(m.caption)}" loading="lazy"><span>${esc(m.caption)||mtr('位置图')+' '+(i+1)}</span></button></li>`).join('')}</ul><p class="rn-tip">${mtr('点图片看大图')}</p>`:`<p class="rn-msg">${mtr('暂无位置图')}</p>`;
   body=`<div class="rn-panel" role="region"><div class="rn-ph"><b>${mtr(nt.open==='rules'?'补装规则':'补装箱位置')}</b><button type="button" class="rn-x" data-rn-close aria-label="${mtr('收起')}">×</button></div><div class="rn-pb">${body}</div></div>`;
  }
  return `<div class="rn${fresh?' is-new':''}">${sum.has_rules?btn('rules','补装规则',0):''}${sum.images?btn('box','补装箱位置',sum.images):''}${fresh?`<em class="rn-new">${mtr('有更新')}</em>`:''}${body}</div>`;
 }
 function ntLightbox(){
  document.querySelector('.rn-lb')?.remove();const d=nt.d;if(nt.lb<0||!d||!d.images[nt.lb])return;
  const m=d.images[nt.lb],n=d.images.length;
  document.body.insertAdjacentHTML('beforeend',`<div class="rn-lb" role="dialog" aria-modal="true" data-rn-lbx><figure><img src="${m.src}" alt="${esc(m.caption)}"><figcaption>${esc(m.caption)||mtr('位置图')} <small>${nt.lb+1} / ${n}</small></figcaption></figure>${n>1?`<button type="button" class="rn-lb-p" data-rn-lbm="-1" aria-label="上一张">‹</button><button type="button" class="rn-lb-n" data-rn-lbm="1" aria-label="下一张">›</button>`:''}<button type="button" class="rn-lb-x" data-rn-lbx aria-label="${mtr('关闭')}">×</button></div>`);
 }
 function ntPaint(){const v=view();if(!v||route()!=='regear')return;const old=v.querySelector('.rn');const html=ntHtml();if(old){if(html)old.outerHTML=html;else old.remove();return}const h=v.querySelector('.rg-page:not(.rv-page) .rg-head');if(h&&html)h.firstElementChild.insertAdjacentHTML('afterend',html)}
 document.addEventListener('click',e=>{
  const lb=document.querySelector('.rn-lb');
  if(lb&&lb.contains(e.target)){const mv=e.target.closest('[data-rn-lbm]');if(mv){const n=nt.d.images.length;nt.lb=(nt.lb+Number(mv.dataset.rnLbm)+n)%n;ntLightbox();return}if(e.target.closest('[data-rn-lbx]')&&!e.target.closest('img')){nt.lb=-1;ntLightbox()}return}
  if(route()!=='regear')return;
  const o=e.target.closest('[data-rn-open]');if(o){nt.open=nt.open===o.dataset.rnOpen?'':o.dataset.rnOpen;if(nt.open){const sum=st.data&&st.data.notice;if(sum)localStorage.setItem('jg-regear-notice-seen',String(sum.updated));ntLoad()}ntPaint();return}
  if(e.target.closest('[data-rn-close]')){nt.open='';ntPaint();return}
  const im=e.target.closest('[data-rn-img]');if(im){nt.lb=Number(im.dataset.rnImg);ntLightbox();return}
  if(nt.open&&mq.matches&&!e.target.closest('.rn')){nt.open='';ntPaint()}
 });
 document.addEventListener('keydown',e=>{if(nt.lb<0||!document.querySelector('.rn-lb'))return;if(e.key==='Escape'){nt.lb=-1;ntLightbox()}else if((e.key==='ArrowRight'||e.key==='ArrowLeft')&&nt.d){const n=nt.d.images.length;nt.lb=(nt.lb+(e.key==='ArrowRight'?1:-1)+n)%n;ntLightbox()}});
 addEventListener('hashchange',()=>{if(route()!=='regear'){nt.open='';nt.lb=-1;ntLightbox()}});
 // 2026-12-21 评价改 1–10 分：9 分以上金、8 分红、6–7 分蓝、5 分以下灰；徽章只写数字，不用翻译
 // 之前审过的保留旧标签（教学级/优秀/合格/需改进），颜色照旧
 const gradeCls=new Proxy({},{get:(_,g)=>{const old={teach:'g-teach',good:'g-good',pass:'g-pass',improve:'g-improve'}[g];if(old)return old;const n=+g;return n>=9?'g-teach':n>=8?'g-good':n>=6?'g-pass':n?'g-improve':''}});
 const gradeTxt=v=>/^\d+$/.test(v.grade||'')?`${v.grade}<small>/10</small>`:esc(mtr(v.grade_name));
 const vDate=t=>t?new Date(t*1000).toLocaleString(lang,{timeZone:'Asia/Shanghai',hour12:false,month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit'}):'';
 const bvOf=u=>{const m=/bilibili\.com\/video\/(BV[0-9A-Za-z]{10})/.exec(u||'');return m?m[1]:''};
 // 成员常直接粘 B站“分享”文本：【标题】 https://…，自动拆出链接，标题作备注
 const splitShare=t=>{const u=/(https?:\/\/[^\s<>"'【】]+)/.exec(t||'');if(!u)return {url:(t||'').trim(),title:''};const m=/【([^】]{1,60})】/.exec(t);return {url:u[1],title:m?m[1].trim():''}};
 const vHost=u=>{try{return new URL(u).hostname.replace(/^www\./,'')}catch(e){return ''}};
 async function loadVideos(){
  if(vs.loading)return;vs.loading=true;vs.error='';paint();
  const f=vs.f,q=new URLSearchParams();for(const k of ['category','weapon','grade','q'])if(f[k])q.set(k,f[k]);if(f.page>1)q.set('page',f.page);
  try{vs.d=await siteApi('regear-videos'+(q.toString()?'?'+q:''));if(!vs.cat){const need=vs.d.positions.find(p=>p.required&&!p.open);vs.cat=need?need.id:((st.data&&st.data.mass&&st.data.mass.category)||'')}}
  catch(e){vs.error=e&&e.message&&e.message!=='offline'?e.message:mtr('补装视频暂时读取失败，请稍后再试。')}
  vs.loading=false;paint();
 }
 function videoCard(v,mine){
  const tags=(v.tags||[]).map(t=>`<button type="button" class="rv-tag" data-rv-tag="${esc(t)}">#${esc(t)}</button>`).join('');
  const wp=v.weapon?`<span class="rv-wp"><img src="icons/${encodeURIComponent(v.weapon)}.png" alt="" loading="lazy" onerror="this.remove()">${esc(itemName(v.weapon,v.weapon_name)||v.weapon)}</span>`:'';
  const st2=mine?`<em class="rv-st s-${v.status}">${esc(mtr({pending:'待审核',approved:'已通过',rejected:'已驳回'}[v.status]||v.status))}</em>`:'';
  const bv=bvOf(v.url),play=bv?`<div class="rv-player" data-rv-play="${esc(bv)}" role="button" tabindex="0" aria-label="${mtr('播放')}"><span class="rv-pl-ic">▶</span><span class="rv-pl-t">${esc(v.note||'')||'Bilibili'}</span><small>${esc(bv)}</small></div>`:'';
  return `<li class="rv-card${bv?' has-pl':''}">${play}<div class="rv-top">${v.grade?`<b class="rv-grade ${gradeCls[v.grade]||''}">${gradeTxt(v)}</b>`:''}<span class="rv-pos">${esc(mtr(v.category_name))}</span>${wp}${st2}</div>
   ${mine?'':`<div class="rv-who"><b>${esc(v.name)}</b><small>${esc(vDate(v.reviewed||v.created))}</small></div>`}
   ${v.comment?`<p class="rv-cm">${v.status==='rejected'?mtr('驳回原因：'):''}${esc(v.comment)}</p>`:''}${v.note&&!bvOf(v.url)?`<p class="rv-note">${esc(v.note)}</p>`:''}
   ${tags?`<div class="rv-tags">${tags}</div>`:''}
   <div class="rv-act"><a href="${esc(v.url)}" target="_blank" rel="noopener noreferrer nofollow">${mtr('看视频')} ↗ <small>${esc(vHost(v.url))}</small></a>${mine?`<small>${esc(vDate(v.created))}</small>${v.status==='pending'?`<button type="button" class="rv-wd" data-rv-wd="${esc(v.id)}">${mtr('撤回')}</button>`:''}`:''}</div></li>`;
 }
 const CAT_ORDER=['dps','support','healer','tank'];      // 学习库不单列 T10，T10 视频归入 DPS
 function libCard(v){
  const bv=bvOf(v.url),title=v.note||'';
  const tags=(v.tags||[]).slice(0,3).map(t=>`<button type="button" class="rv-tag" data-rv-tag="${esc(t)}">#${esc(t)}</button>`).join('');
  const thumb=bv?`<div class="rv-player rl-th" data-rv-play="${esc(bv)}" role="button" tabindex="0" aria-label="${mtr('播放')}"><span class="rv-pl-ic">▶</span>${title?`<span class="rv-pl-t">${esc(title)}</span>`:''}</div>`
   :`<a class="rl-th rl-ext" href="${esc(v.url)}" target="_blank" rel="noopener noreferrer nofollow"><span class="rv-pl-ic">↗</span>${title?`<span class="rv-pl-t">${esc(title)}</span>`:`<span class="rv-pl-t">${esc(vHost(v.url))}</span>`}</a>`;
  return `<li class="rl-card c-${esc(v.category)}" data-vid="${esc(v.id)}"><div class="rl-media">${thumb}${v.grade?`<b class="rv-grade rl-grade ${gradeCls[v.grade]||''}">${gradeTxt(v)}</b>`:''}<span class="rl-cat">${esc(mtr(v.category_name))}</span></div>
   <div class="rl-body"><div class="rl-wp">${v.weapon?`<img src="icons/${encodeURIComponent(v.weapon)}.png" alt="" loading="lazy" onerror="this.remove()"><b>${esc(itemName(v.weapon,v.weapon_name)||v.weapon)}</b>`:`<b class="rl-nowp">${mtr('未标武器')}</b>`}</div>
   <div class="rl-who"><span>${esc(v.name)}</span><small>${esc(vDate(v.reviewed||v.created))}</small></div>
   ${v.comment?`<p class="rl-cm" tabindex="0" title="${esc(mtr('点击展开'))}">${esc(v.comment)}</p>`:''}${tags?`<div class="rv-tags rl-tags">${tags}</div>`:''}<div class="rl-act"><a class="rl-open" href="${esc(v.url)}" target="_blank" rel="noopener noreferrer nofollow">▶ ${mtr('打开视频')} <small>↗</small></a><button type="button" class="rl-cmt" data-rv-cmt title="${mtr('评论')}" aria-label="${mtr('评论')}">💬 <b>${v.comments||0}</b></button></div></div></li>`;
 }
 function libGroups(rows,f){
  const by=(list,key)=>{const m=new Map();for(const r of list){const k=key(r);if(!m.has(k))m.set(k,[]);m.get(k).push(r)}return m};
  const fam=list=>`<ul class="rl-grid">${[...by(list,r=>r.weapon_family||'~')].sort((x,y)=>x[0]==='~'?1:y[0]==='~'?-1:0).flatMap(([,l])=>l).map(libCard).join('')}</ul>`;
  if(f.category)return fam(rows);
  const m=by(rows,r=>r.category==='t10'?'dps':r.category);
  return CAT_ORDER.filter(c=>m.has(c)).map(c=>`<section class="rl-catsec c-${c}"><h4><i></i>${esc(mtr(c==='dps'?'DPS':m.get(c)[0].category_name))} <small>${m.get(c).length}</small></h4>${fam(m.get(c))}</section>`).join('');
 }
 function videoPage(){
  const d=vs.d;
  if(!d)return `<div class="rv-wrap"><p class="rg-hint">${vs.error?esc(vs.error):mtr('正在读取补装视频…')}</p>${vs.error?`<button type="button" class="rg-refresh" data-rv-reload>${mtr('重试')}</button>`:''}</div>`;
  const why={video:'视频解锁至 ',pending:'审核中，临时开放至 ',newbie:'新人开放至 ',launch:'全员开放至 '};
  const pos=d.positions.map(p=>`<li class="${p.required?(p.open?(p.expiring?'is-open is-soon':'is-open'):'is-lock'):'is-free'}"><b>${esc(mtr(p.name))}</b><small>${!p.required?mtr('不需要视频'):p.open?mtr(why[p.source]||'已解锁，到 ')+esc(vDate(p.until))+(p.expiring?' · '+mtr('即将到期'):''):mtr('需要视频')}</small></li>`).join('');
  const cats=d.positions.map(p=>`<button type="button" data-rv-cat="${p.id}" aria-pressed="${vs.cat===p.id}">${esc(mtr(p.name))}${p.required?'<i>●</i>':''}</button>`).join('');
  const mine=d.mine.length?d.mine.map(v=>videoCard(v,true)).join(''):`<li class="rg-empty">${mtr('还没有提交过视频')}</li>`;
  const L=d.library,f=vs.f;
  const opt=(list,cur,all)=>`<option value="">${all}</option>`+list.map(x=>`<option value="${esc(x.id)}" ${cur===x.id?'selected':''}>${esc(mtr(x.name))}</option>`).join('');
  const pages=Math.max(1,Math.ceil(L.total/L.size));
  const hot=L.weapons.map(w=>`<button type="button" class="rl-wchip${f.weapon===w.id?' on':''}" data-rv-wf="${esc(w.id)}" title="${esc(itemName(w.id,w.name))}"><img src="icons/${encodeURIComponent(w.id)}.png" alt="" loading="lazy" onerror="this.remove()"><span>${esc(itemName(w.id,w.name))}</span></button>`).join('');
  return `<div class="rv-wrap">
   <section class="rg-card rv-mine"><h3>${mtr('我的复盘视频')}</h3>
    <p class="rg-hint">${(()=>{const t=d.temp_days??3,g=d.grace_hours,G=g??24,n=d.days,nb=d.newbie_days??7;const tt=t?tr(`提交后先临时开放 ${t} 天`,`提交後先臨時開放 ${t} 天`,`submitting opens it for ${t} days right away`,`ส่งแล้วเปิดชั่วคราว ${t} วันทันที`,`제출하면 바로 ${t}일 임시 개방되고`,`nộp xong được mở tạm ${t} ngày`):tr(`提交后还没审核也能先申请提交前 ${G} 小时内的死亡`,`提交後還沒審核也能先申請提交前 ${G} 小時內的死亡`,`right after submitting, before review, you can already claim deaths from the ${G} hours before`,`ส่งแล้วแม้ยังไม่อนุมัติก็ขอชดเชยการตายภายใน ${G} ชั่วโมงก่อนส่งได้ทันที`,`제출 직후 승인 전에도 제출 전 ${G}시간 내 사망은 바로 신청할 수 있고`,`nộp xong, chưa duyệt đã có thể xin cho các lần chết trong ${G} giờ trước khi nộp`);return tr(`标了 ● 的位置要先交对局视频才能申请这个位置的补装：${tt}，管理员审核通过后覆盖提交前 ${g} 小时到提交后 ${n} 天内的死亡。新人从第一次参加 MASS 起开放 ${nb} 天。到期前⟦bot⟧会私信提醒。`,`標了 ● 的位置要先交對局影片才能申請這個位置的補裝：${tt}，管理員審核通過後涵蓋提交前 ${g} 小時到提交後 ${n} 天內的死亡。新人從第一次參加 MASS 起開放 ${nb} 天。到期前⟦bot⟧會私訊提醒。`,`Positions marked ● need a match video before you can claim a regear there: ${tt}, and once an admin approves it covers deaths from ${g} hours before submitting to ${n} days after. New members get ${nb} days from their first MASS. ⟦bot_en⟧ will DM you before it expires.`,`ตำแหน่งที่มี ● ต้องส่งวิดีโอการเล่นก่อนจึงจะขอชดเชยอุปกรณ์ได้: ${tt} เมื่อแอดมินอนุมัติจะครอบคลุมการตายตั้งแต่ ${g} ชั่วโมงก่อนส่งถึง ${n} วันหลังส่ง สมาชิกใหม่ได้ ${nb} วันนับจาก MASS ครั้งแรก ⟦bot_en⟧ จะส่งข้อความเตือนก่อนหมดเวลา`,`● 표시된 포지션은 영상을 먼저 제출해야 재보급를 신청할 수 있습니다: ${tt}, 관리자 승인 후에는 제출 ${g}시간 전부터 제출 후 ${n}일까지의 사망이 대상입니다. 신규 멤버는 첫 MASS부터 ${nb}일간 개방됩니다. 만료 전에 ⟦bot_en⟧가 DM으로 알려 드립니다.`,`Vị trí có dấu ● cần nộp video trận đấu trước khi xin regear: ${tt}, sau khi admin duyệt sẽ áp dụng cho các lần chết từ ${g} giờ trước khi nộp đến ${n} ngày sau. Thành viên mới được mở ${nb} ngày kể từ MASS đầu tiên. ⟦bot_en⟧ sẽ nhắn riêng trước khi hết hạn.`)+(d.low_score?tr(` DPS 视频评分低于 ${d.low_score} 分的只开放 ${d.low_days} 天。`,` DPS 影片評分低於 ${d.low_score} 分的只開放 ${d.low_days} 天。`,` DPS videos scored below ${d.low_score} only open ${d.low_days} days.`,` วิดีโอ DPS ที่ได้คะแนนต่ำกว่า ${d.low_score} เปิดแค่ ${d.low_days} วัน`,` DPS 영상 점수가 ${d.low_score}점 미만이면 ${d.low_days}일만 개방됩니다.`,` Video DPS dưới ${d.low_score} điểm chỉ mở ${d.low_days} ngày.`):'')+(d.bomb_exempt?tr('炸弹队（BS）在那场 MASS 里的死亡不需要视频。','炸彈隊（BS）在那場 MASS 裡的死亡不需要影片。',' Bomb squad (BS) deaths in that MASS don\'t need a video.',' ทีมระเบิด (BS) ที่ตายใน MASS นั้นไม่ต้องส่งวิดีโอ',' 폭탄조(BS)가 해당 MASS에서 사망한 경우 영상이 필요 없습니다.',' Đội bom (BS) chết trong MASS đó không cần video.'):'')})()}</p>${(()=>{const w=d.reward||{},cs=(w.cats||[]).map(k=>(d.positions.find(p=>p.id===k)||{}).name).filter(Boolean);if(!w.per||!cs.length)return '';const left=w.per-(w.count%w.per),who=esc(cs.map(mtr).join(' / '));return `<p class="rg-hint rv-reward">🎟 ${tr(`${who} 每通过 ${w.per} 条视频送 1 张抽卡券${w.count?`（再通过 ${left} 条就送）`:''}；视频评分（1–10 分）达到下面分数还另发 OC：${(w.oc_tiers||[]).filter(t=>t[1]).map(t=>`${t[0]}+ → ${Number(t[1]).toLocaleString()} OC`).join(' · ')||'—'}。`,`${who} 每通過 ${w.per} 條影片送 1 張抽卡券${w.count?`（再通過 ${left} 條就送）`:''}；影片評分（1–10 分）達到下面分數還另發 OC：${(w.oc_tiers||[]).filter(t=>t[1]).map(t=>`${t[0]}+ → ${Number(t[1]).toLocaleString()} OC`).join(' · ')||'—'}。`,`${who}: every ${w.per} approved videos earn 1 pack ticket${w.count?` (${left} more to go)`:''}; videos scored (1–10) at these levels also earn OC: ${(w.oc_tiers||[]).filter(t=>t[1]).map(t=>`${t[0]}+ → ${Number(t[1]).toLocaleString()} OC`).join(' · ')||'—'}.`,`${who}: ทุก ${w.per} วิดีโอที่ผ่านการอนุมัติได้ตั๋วการ์ด 1 ใบ${w.count?` (อีก ${left} วิดีโอ)`:''}; วิดีโอที่ได้คะแนน (1–10) ตามนี้ได้ OC เพิ่ม: ${(w.oc_tiers||[]).filter(t=>t[1]).map(t=>`${t[0]}+ → ${Number(t[1]).toLocaleString()} OC`).join(' · ')||'—'}`,`${who}: 승인된 영상 ${w.per}개마다 카드 팩 티켓 1장${w.count?` (앞으로 ${left}개)`:''}; 영상 점수(1–10)가 아래 기준에 닿으면 OC도 받습니다: ${(w.oc_tiers||[]).filter(t=>t[1]).map(t=>`${t[0]}+ → ${Number(t[1]).toLocaleString()} OC`).join(' · ')||'—'}.`,`${who}: cứ ${w.per} video được duyệt nhận 1 vé mở thẻ${w.count?` (còn ${left} video)`:''}; video đạt điểm (1–10) theo mức dưới đây còn được thêm OC: ${(w.oc_tiers||[]).filter(t=>t[1]).map(t=>`${t[0]}+ → ${Number(t[1]).toLocaleString()} OC`).join(' · ')||'—'}.`)}</p>`})()}
    <ul class="rv-state">${pos}</ul>
    <h4>${mtr('提交新视频')}</h4><div class="rg-pos rv-cats">${cats}</div>
    <input class="rv-in" data-rv-url maxlength="400" placeholder="${mtr('粘贴视频链接或 B站分享文本（B站 / A站 / YouTube 等）')}" value="${esc(vs.url)}">
    <input class="rv-in" data-rv-note maxlength="200" placeholder="${mtr('标题/说明（公开，可选）：哪场、用的什么武器')}" value="${esc(vs.note)}">
    <button type="button" class="rg-submit" data-rv-submit ${vs.cat&&vs.url.trim()&&!vs.busy?'':'disabled'}>${vs.busy?mtr('提交中…'):!vs.cat?mtr('先选位置'):!vs.url.trim()?mtr('先粘贴视频链接'):mtr('提交视频')}</button>
    <ul class="rv-list">${mine}</ul></section>
   <section class="rg-card rv-lib"><h3>${mtr('复盘大厅')} <small>${L.all||0}</small></h3>
    <div class="rl-cats" role="tablist"><button type="button" data-rv-catf="" aria-pressed="${!f.category}"><b>${mtr('全部')}</b><small>${L.all||0}</small></button>${CAT_ORDER.map(c=>{const p=d.positions.find(x=>x.id===c);return p?`<button type="button" class="c-${c}" data-rv-catf="${c}" aria-pressed="${f.category===c}"><b>${esc(mtr(p.name))}</b><small>${(L.counts||{})[c]||0}</small></button>`:''}).join('')}</div>
    <div class="rv-filter rl-filter"><select data-rv-f="grade"><option value="">${mtr('全部评价')}</option>${['9','8','6'].map(n=>`<option value="${n}" ${f.grade===n?'selected':''}>≥ ${n} / 10</option>`).join('')}</select><input data-rv-q maxlength="30" placeholder="${mtr('搜成员、标题、标签、点评')}" value="${esc(f.q)}"></div>
    ${hot?`<div class="rl-wchips">${hot}</div>`:''}
    <div class="rl-body-wrap">${L.rows.length?libGroups(L.rows,f):`<p class="rg-empty">${mtr('还没有符合条件的视频')}</p>`}</div>
    ${pages>1?`<div class="rv-pg"><button type="button" data-rv-page="${L.page-1}" ${L.page<=1?'disabled':''}>‹</button><span>${L.page} / ${pages}</span><button type="button" data-rv-page="${L.page+1}" ${L.page>=pages?'disabled':''}>›</button></div>`:''}
   </section></div>`;
 }


 const cat=slot=>LIB.cats.find(c=>c.id===slot);
 const sub=(slot,s)=>cat(slot).subs.find(x=>x.id===s);
 const itemOf=(slot,s,id)=>sub(slot,s)?.items.find(x=>x.id===id);
 const picked=shot=>SHOT_SLOTS.map(slot=>{const p=shot.picks[slot];if(!p||!p.item)return null;const x=itemOf(slot,p.sub,p.item);return x?{slot:SLOT_KEY[slot],id:p.item,tier:p.tier,ench:p.ench,text:`${memberItemLabel(x)} T${p.tier}.${p.ench}`}:null}).filter(Boolean);
 function pickRow(si,slot){
  const p=st.shots[si].picks[slot]||{},c=cat(slot);
  const subs=`<select data-rg-sub="${si}:${slot}"><option value="">${p.item?'':mtr('没碎 / 不选')}</option>${c.subs.map(s=>`<option value="${s.id}" ${p.sub===s.id?'selected':''}>${esc(memberItemLabel(s))}</option>`).join('')}</select>`;
  const items=p.sub?mtr`<select data-rg-item="${si}:${slot}"><option value="">选装备</option>${sub(slot,p.sub).items.map(x=>`<option value="${x.id}" ${p.item===x.id?'selected':''}>${esc(memberItemLabel(x))}</option>`).join('')}</select>`:'';
  const cur=p.item?itemOf(slot,p.sub,p.item):null;
  const tiers=cur?`<select data-rg-tier="${si}:${slot}">${cur.tiers.map(t=>`<option value="${t}" ${p.tier==t?'selected':''}>T${t}</option>`).join('')}</select><select data-rg-ench="${si}:${slot}">${LIB.enchants.map(e=>`<option value="${e}" ${p.ench==e?'selected':''}>.${e}</option>`).join('')}</select>`:'';
  return `<div class="rg-slot${p.item?' has':''}"><b>${mtr(SLOT_NAME[slot])}</b><div class="rg-pickers">${subs}${items}${tiers}</div></div>`;
 }
 function siphonHtml(){
  const ready=st.shots.length&&st.shots.every(s=>picked(s).length);
  const shots=st.shots.map((s,i)=>{const pk=picked(s);return mtr`<li class="rg-shot"><div class="rg-shot-top"><img src="${s.url}" alt=""><span>截图 ${i+1}<small>${pk.length?pk.map(x=>esc(x.text)).join(' · '):mtr('还没选装备')}</small></span><button type="button" data-rg-del="${i}" aria-label="移除">×</button></div>${SHOT_SLOTS.map(slot=>pickRow(i,slot)).join('')}${s.err?`<p class="rg-hint" style="color:#c8242c">${esc(mtr(s.err))}</p>`:''}</li>`}).join('');
  return mtr`<h3>虹吸碎装 / 4.4 觉醒武器补装</h3><p class="rg-hint">放入截图，再按装备库选出碎掉的装备和装等；<b>1 张截图每个位置只能提交 1 件</b>（主手、副手、头盔、衣服、鞋子各最多 1 件）。</p><h4>我的位置 <small class="rg-def">${(st.data.mass&&st.data.mass.category)&&!st.posTouched?mtr('默认：')+esc((st.data.mass.activity||mtr('今晚 MASS')))+' · '+esc(mtr(posName[st.data.mass.category]||'')):mtr('请选择')}</small></h4><div class="rg-pos">${st.data.categories.map(c=>`<button type="button" data-rg-pos="${c.id}" aria-pressed="${st.pos===c.id}">${esc(mtr(c.name))}</button>`).join('')}</div>
   <label class="rg-drop" data-rg-drop><input type="file" accept="image/*" multiple data-rg-file hidden><b>点击或拖入截图</b><small>${mq.matches?mtr('也可以直接粘贴(Ctrl+V)；'):''}每张单独选装备（一次最多 5 张，会自动压缩）</small></label>
   ${shots?`<ul class="rg-shots">${shots}</ul>`:''}${st.shotMsg?`<p class="rg-hint">${esc(st.shotMsg)}</p>`:''}
   <button type="button" class="rg-submit" data-rg-ssubmit ${ready&&st.pos&&!st.shotBusy?'':'disabled'}>${st.shotBusy?mtr('提交中…'):!st.shots.length?mtr('先放入截图'):!st.pos?mtr('先选上面的位置'):ready?mtr`提交 ${st.shots.length} 份虹吸碎装申请`:mtr('每张截图至少选 1 件装备')}</button>`;
 }
 // 截图压缩：最长边 1600px 的 JPEG，目标 ≤ 600KB（服务器上限 900KB）
 // 解码：优先 createImageBitmap，不支持或失败(部分手机内置浏览器、HEIC)就退回 <img> 解码
 async function decode(file){
  try{if(typeof createImageBitmap==='function'){const b=await createImageBitmap(file);return {src:b,w:b.width,h:b.height}}}catch(e){}
  const url=URL.createObjectURL(file);
  try{
   const img=await new Promise((ok,no)=>{const i=new Image();i.onload=()=>ok(i);i.onerror=()=>no(Error('decode'));i.src=url});
   return {src:img,w:img.naturalWidth,h:img.naturalHeight};
  }finally{setTimeout(()=>URL.revokeObjectURL(url),30000)}
 }
 // 截图压缩：最长边 1600px 的 JPEG，目标 ≤ 600KB（服务器上限 900KB）
 async function squeeze(file){
  const d=await decode(file);if(!d.w||!d.h)throw Error('empty');
  // 目标 ≤450KB、最长边 1400px(游戏截图足够看清装备)；还超就继续降画质和尺寸，直到 ≤700KB(服务器上限 900KB)
  let scale=Math.min(1,1400/Math.max(d.w,d.h)),q=0.82,blob=null;
  for(let i=0;i<14;i++){
   const c=document.createElement('canvas');c.width=Math.max(1,Math.round(d.w*scale));c.height=Math.max(1,Math.round(d.h*scale));
   const x=c.getContext('2d');x.fillStyle='#fff';x.fillRect(0,0,c.width,c.height);x.drawImage(d.src,0,0,c.width,c.height);
   blob=await new Promise(r=>c.toBlob(r,'image/jpeg',q));
   if(!blob)throw Error('canvas');
   if(blob.size<=450*1024||(i>=8&&blob.size<=700*1024))break;
   if(q>0.5)q-=0.1;else scale*=0.8;
  }
  if(blob.size>700*1024)throw Error('toobig');
  const data=await new Promise((ok,no)=>{const f=new FileReader();f.onload=()=>ok(f.result);f.onerror=no;f.readAsDataURL(blob)});
  return {url:URL.createObjectURL(blob),data,kb:Math.round(blob.size/1024)};
 }
 async function addFiles(files){
  // 不再只认 MIME：手机相册/微信里的照片有时 type 为空或是 image/heic，统一交给解码判断
  const all=[...files].filter(f=>!f.type||f.type.startsWith('image/')||/\.(jpe?g|png|webp|heic|heif)$/i.test(f.name||''));
  const room=5-st.shots.length;
  if(!all.length){st.shotMsg=mtr('选的不是图片，请选择截图或照片。');paint();return}
  if(room<=0){st.shotMsg=mtr('一次最多 5 张，请先提交或移除已有的。');paint();return}
  st.shotMsg=mtr('正在处理图片…');paint();
  const fails=[];
  const why={};for(const f of all.slice(0,room)){try{const r=await squeeze(f);st.shots.push({name:f.name,url:r.url,data:r.data,picks:{}})}catch(e){fails.push(f.name||mtr('照片'));why[e&&e.message||'x']=1}}
  st.shotMsg=fails.length?(why.toobig?mtr`有 ${fails.length} 张图片太大，压缩后仍然超限，请先截取游戏里的装备界面再上传（不要上传整张相机原图）：${fails.join('、')}`:why.canvas?mtr`有 ${fails.length} 张图片尺寸太大，手机处理不了，请先缩小或换一张截图：${fails.join('、')}`:mtr`有 ${fails.length} 张读不出来（可能是 HEIC 等特殊格式），请换成 JPG/PNG 截图，或在相册里先转成普通照片：${fails.join('、')}`):(all.length>room?mtr('超过 5 张的没有加入。'):'');
  paint();
 }
 async function submitShots(){
  st.shotBusy=true;st.shotMsg='';paint();let ok=0;
  for(const s of [...st.shots]){
   try{await siteApi('regear-shot',{category:st.pos,image:s.data,items:picked(s).map(x=>({slot:x.slot,id:x.id,tier:x.tier,ench:x.ench}))});st.shots.splice(st.shots.indexOf(s),1);ok++}
   catch(e){s.err=e&&e.message&&e.message!=='offline'?e.message:mtr('提交失败，请稍后再试')}
  }
  st.shotBusy=false;if(ok){st.shotMsg=mtr`已提交 ${ok} 份，等待管理员核验`;if(typeof toast==='function')toast(st.shotMsg);st.loading=false;await load(true)}else paint();
 }
 async function load(force){
  if(st.loading)return;
  st.loading=true;st.error='';if(force)paint();
  try{
   const d=await siteApi('regear');
   st.data=d;st.loadedAt=Date.now();
   if(st.sel>=d.deaths.length)st.sel=mq.matches?0:-1;
   if(!st.posTouched)st.pos=(d.mass&&d.mass.category)||'';
  }catch(e){st.error=e&&e.message&&e.message!=='offline'?e.message:'死亡记录暂时读取失败，请稍后再试。'}
  st.loading=false;paint();
 }
 const stateOf=d=>d.withdrawn?(d.can_claim?'':'old'):(d.state||(d.can_claim?'':'old'));      // 本人撤回过的：当作没申请过
 const tile=g=>{const n=itemName(g.type,g.name),l=mtr(g.label);return `<div class="rg-it" title="${esc(l+' · '+n+' T'+g.tier+'.'+g.ench)}"><span class="rg-ic"><img src="${icon(g.type)}" alt="" loading="lazy" onerror="this.remove()"><em>${esc(l.slice(0,1))}</em>${g.count>1?`<u>${g.count}</u>`:''}</span><small>${esc(n)} ${g.tier}.${g.ench}</small></div>`};
 const bagTile=b=>{const n=itemName(b.type,b.name);return `<div class="rg-it" title="${esc(n)}"><span class="rg-ic"><img src="${icon(b.type)}" alt="" loading="lazy" onerror="this.remove()"><em>?</em>${b.count>1?`<u>${b.count}</u>`:''}</span><small>${esc(n)}</small></div>`};
 const deathRow=(d,i)=>{const s=stateOf(d);return `<li><button type="button" class="rg-death${i===st.sel?' on':''} is-${s||'open'}" data-rg-sel="${i}"><span class="rg-dt"><b>${esc(d.when)}</b><small>#${esc(d.event)}</small></span><span class="rg-dk"><b>${esc(d.killer)}</b><small>${esc(d.killer_guild||mtr('无公会'))} · IP ${d.detail.killer_ip||'?'}</small></span><span class="rg-df">${fame(d.detail.fame)}</span><em class="rg-st st-${s||'open'}">${mtr(stateLabel[s])}</em></button></li>`};
 const fame=n=>n>=1e6?(n/1e6).toFixed(1)+'M':n>=1e3?Math.round(n/1e3)+'k':String(n||0);

 const capRow=(i,cat)=>{const s=st.data&&st.data.standard;if(!s||!s.enabled)return i;const c=((s.caps||{})[cat]||{})[i.slot];if(!c)return i;const grade=c.tier+c.ench;if(i.tier+i.ench<=grade)return i;const nt=i.tier<=grade?i.tier:grade,ne=i.tier<=grade?grade-i.tier:0;return {...i,tier:nt,ench:ne,capped:true,orig:`T${i.tier}.${i.ench}`}};
 function detail(d){
  const s=stateOf(d),canApply=d.can_claim;
  const mass=st.data.mass||{};
  const posBtns=st.data.categories.map(c=>`<button type="button" data-rg-pos="${c.id}" aria-pressed="${st.pos===c.id}" ${canApply?'':'disabled'}>${esc(mtr(c.name))}${mass.category===c.id?mtr('<i>配装表</i>'):''}</button>`).join('');
  const defText=st.posTouched?mtr('已手动修改'):(mass.category?mtr('默认：')+esc(mass.activity||mtr('今晚 MASS'))+' · '+esc(mtr(posName[mass.category]||mass.category)):mtr('没有报名 MASS，请手动选择'));
  const bag=d.detail.inventory||[];
  const need=['MainHand','OffHand','Head','Armor','Shoes'].concat(['tank','support','healer'].includes(st.pos)?['Cape']:[]),shown=(d.detail.victim_items||[]).filter(i=>need.includes(i.slot)).length?(d.detail.victim_items||[]).filter(i=>need.includes(i.slot)):d.items,list=shown.length?shown.map(x=>capRow(x,st.pos)).map(i=>`<span>${esc(mtr(i.label))} ${i.tier}.${i.ench} ${esc(itemName(i.type,i.name))}${i.capped?mtr`<small>（原 ${esc(i.orig)}，按标准补）</small>`:''}</span>`).join(''):mtr('<span>无可补装备</span>');
  const note=(d.note?mtr`<p class="rg-hint">管理员备注：${esc(d.note)}</p>`:'')+videoHint();
  const btn=canApply?(st.busy?mtr('提交中…'):mtr('申请补装')):(s==='pending'||s==='approved'?mtr('已提交，等待处理'):s==='done'?mtr('这条已经补装完成'):s==='rejected'?mtr('已拒绝'):mtr('这条死亡不在补装范围（超过 7 天或补装起算前）'));
  return mtr`<div class="rg-top"><div><small>#${esc(d.event)}</small><h2>${esc(d.when)}</h2></div><div class="rg-meta"><span>击杀者 <b>${esc(d.killer)}</b></span><span>公会 <b>${esc(d.killer_guild||mtr('无'))}</b></span><span>击杀声望 <b>${fame(d.detail.fame)}</b> · IP <b>${d.ip||'?'}</b></span></div><em class="rg-st st-${s||'open'}">${mtr(stateLabel[s])}</em></div>
   <div class="rg-kill"><div class="rg-vs"><div><h5>我 · 死亡时装备</h5><div class="rg-items">${d.detail.victim_items.map(tile).join('')}</div></div><div class="rg-vsmark">VS</div><div><h5>${esc(d.killer)} · 击杀者装备</h5><div class="rg-items">${d.detail.killer_items.map(tile).join('')}</div></div></div>
    <button type="button" class="rg-bagbtn" data-rg-bag aria-expanded="${st.bagOpen}">背包里的物品 ${bag.length} 种 <i>${st.bagOpen?mtr('▴ 收起'):mtr('▾ 展开')}</i></button>${st.bagOpen?`<div class="rg-bag">${bag.length?bag.map(bagTile).join(''):mtr('<small>背包是空的</small>')}</div>`:''}</div>
   <h4>我的位置 <small class="rg-def">${defText}</small></h4><div class="rg-pos">${posBtns}</div>
   <div class="rg-list"><small>本次补装清单（管理员核对后发放实物）</small><p>${list}</p></div>${note}
   <button type="button" class="rg-submit" data-rg-submit ${canApply&&st.pos&&!st.busy?'':'disabled'}>${btn}${canApply&&!st.pos?mtr('（先选位置）'):''}</button>${s==='pending'&&d.claim?mtr`<button type="button" class="rg-withdraw" data-rg-withdraw="${esc(d.claim)}">撤回申请</button><p class="rg-hint">管理员核验之前可以撤回，撤回后这条死亡可以重新申请。</p>`:''}`;
 }

 function videoHint(){
  const p=st.data&&st.data.video&&st.data.video.positions.find(x=>x.id===st.pos);
  if(!p||!p.required)return '';
  const v=st.data.video,when=t=>{const d=new Date(t*1000);return (d.getMonth()+1)+'-'+String(d.getDate()).padStart(2,'0')+' '+String(d.getHours()).padStart(2,'0')+':'+String(d.getMinutes()).padStart(2,'0')};
  if(p.open)return p.expiring?`<p class="rg-hint rv-soon">${(()=>{const n=esc(mtr(p.name)),w=esc(when(p.until));return tr(`${n}位置的补装权限将在 ${w} 到期，请尽快提交对局视频。`,`${n}位置的補裝權限將在 ${w} 到期，請盡快提交對局影片。`,`Your ${n} regear access expires on ${w}. Please submit a match video soon.`,`สิทธิ์ชดเชยอุปกรณ์ตำแหน่ง ${n} จะหมดเวลา ${w} กรุณาส่งวิดีโอโดยเร็ว`,`${n} 재보급 권한이 ${w}에 만료됩니다. 서둘러 영상을 제출해 주세요.`,`Quyền regear vị trí ${n} sẽ hết hạn lúc ${w}. Hãy sớm nộp video trận đấu.`)})()} <a class="rv-go" href="#review">${mtr('去复盘提交视频')}</a></p>`:'';
  return `<p class="rg-hint rv-need">${(()=>{const n=esc(mtr(p.name)),t=v.temp_days??3,G=v.grace_hours??24,dd=v.days;const tt=t?tr(`提交后先临时开放 ${t} 天`,`提交後先臨時開放 ${t} 天`,`submitting opens it for ${t} days right away`,`ส่งแล้วเปิดชั่วคราว ${t} วันทันที`,`제출하면 바로 ${t}일 임시 개방되고`,`nộp xong được mở tạm ${t} ngày`):tr(`提交后还没审核也能先申请提交前 ${G} 小时内的死亡`,`提交後還沒審核也能先申請提交前 ${G} 小時內的死亡`,`right after submitting, before review, you can already claim deaths from the ${G} hours before`,`ส่งแล้วแม้ยังไม่อนุมัติก็ขอชดเชยการตายภายใน ${G} ชั่วโมงก่อนส่งได้ทันที`,`제출 직후 승인 전에도 제출 전 ${G}시간 내 사망은 바로 신청할 수 있고`,`nộp xong, chưa duyệt đã có thể xin cho các lần chết trong ${G} giờ trước khi nộp`);return tr(`${n}位置需要先提交对局视频才能申请补装：${tt}，审核通过后开放 ${dd} 天。`,`${n}位置需要先提交對局影片才能申請補裝：${tt}，審核通過後開放 ${dd} 天。`,`${n} needs a match video before you can claim a regear: ${tt}, and approval opens it for ${dd} days.`,`ตำแหน่ง ${n} ต้องส่งวิดีโอก่อนจึงจะขอชดเชยอุปกรณ์ได้: ${tt} อนุมัติแล้วเปิด ${dd} วัน`,`${n} 포지션은 영상을 먼저 제출해야 재보급를 신청할 수 있습니다: ${tt}, 승인되면 ${dd}일 개방됩니다.`,`Vị trí ${n} cần nộp video trước khi xin regear: ${tt}, được duyệt thì mở ${dd} ngày.`)})()} <a class="rv-go" href="#review">${mtr('去复盘提交视频')}</a></p>`;
 }
 function tabs(){return `<div class="rv-tabs"><button type="button" data-rg-tab="claims" aria-pressed="${st.tab==='claims'}">${mtr('我的补装')}</button><button type="button" data-rg-tab="video" aria-pressed="${st.tab==='video'}">${mtr('我的复盘 / 复盘大厅')}</button></div>`}
 function page(){
  const d=st.data;
  if(st.tab==='video')return `<div class="rg-page rv-page"><div class="rg-head"><div><h1>${mtr('复盘')}</h1><p>${mtr('提交对局视频解锁补装，也可以看大家的视频学习')}</p></div><button type="button" class="rg-refresh" data-rv-reload>${vs.loading?mtr('读取中…'):mtr('刷新')}</button></div>${videoPage()}</div>`;
  if(!d)return mtr`<div class="rg-page rg-wait"><div class="rg-head"><div><h1>补装</h1><p>${st.error?esc(mtr(st.error)):mtr('正在读取我的最近死亡…')}</p></div>${st.error?mtr('<button type="button" class="rg-refresh" data-rg-refresh>重试</button>'):''}</div></div>`;
  const cut=d.cutoff?new Date(d.cutoff*1000).toLocaleString(lang,{timeZone:'Asia/Shanghai',hour12:false,month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',year:'numeric'}):mtr('不限制');
  if(mq.matches&&st.sel<0)st.sel=0;
  const mobile=!mq.matches;
  const list=d.deaths.map((x,i)=>deathRow(x,i)+(mobile&&i===st.sel?`<li class="rg-inline">${detail(x)}</li>`:'')).join('')||mtr('<li class="rg-empty">最近没有死亡记录</li>');
  const cur=d.deaths[st.sel];
  const hist=d.history.map(h=>`<li><span class="rg-hk">${h.kind==='siphon'?mtr('虹吸'):h.kind==='raffle'?mtr('抽奖'):mtr('死亡')}·${esc(mtr(posName[h.category]||''))}</span><span class="rg-ht">${h.kind==='siphon'||h.kind==='raffle'?esc(h.items.map(i=>itemName(i.type,i.name)+' '+i.tier+'.'+i.ench).join(' · ')):'#'+esc(h.event)+' · '+esc(h.when)}</span><em class="rg-st st-${h.withdrawn?'old':h.status}">${mtr(stateLabel[h.withdrawn?'withdrawn':h.status]||h.status)}</em>${h.status==='pending'?mtr`<button type="button" class="rg-wd" data-rg-withdraw="${esc(h.id)}">撤回</button>`:''}</li>`).join('')||mtr('<li class="rg-empty">还没有申请记录</li>');
  return mtr`<div class="rg-page">
   <div class="rg-head"><div><h1>补装</h1><p>补装起算 ${esc(cut)} · 只受理最近 ${d.window_days} 天 · 死亡记录来自官方接口，约有 6～7 分钟延迟</p></div><button type="button" class="rg-refresh" data-rg-refresh>${st.loading?mtr('读取中…'):mtr('刷新死亡记录')}</button></div>
   <section class="rg-card rg-deaths"><h3>我的最近死亡 <small>${d.deaths.length}</small></h3><ul>${list}</ul><p class="rg-hint">只显示最近 10 条；不在补装范围的记录会灰显。</p></section>
   ${mobile?'':`<section class="rg-card rg-detail">${cur?detail(cur):mtr('<p class="rg-hint">没有可显示的死亡记录。</p>')}</section>`}
   <div class="rg-side">
    <section class="rg-card rg-siphon">${siphonHtml()}</section>
    <section class="rg-card rg-history"><h3>我的申请记录</h3><ul>${hist}</ul></section>
   </div></div>`;
 }

 function paint(){
  const v=view();if(!v||!onPage())return;
  const keep={a:v.querySelector('.rg-deaths ul')?.scrollTop||0,c:v.querySelector('.rg-detail')?.scrollTop||0,m:v.querySelector('.rv-mine')?.scrollTop||0,l:v.querySelector('.rl-body-wrap')?.scrollTop||0};
  const fo=document.activeElement&&document.activeElement.matches?.('[data-rv-url],[data-rv-note],[data-rv-q]')?[[...document.activeElement.attributes].find(a=>a.name.startsWith('data-rv-')).name,document.activeElement.selectionStart]:null;
  v.innerHTML=page();
  {const m=v.querySelector('.rv-mine'),l=v.querySelector('.rl-body-wrap');if(m)m.scrollTop=keep.m;if(l)l.scrollTop=keep.l;if(fo){const el=v.querySelector('['+fo[0]+']');if(el){el.focus();try{el.setSelectionRange(fo[1],fo[1])}catch(e){}}}}
  const a=v.querySelector('.rg-deaths ul'),c=v.querySelector('.rg-detail');
  if(a)a.scrollTop=keep.a;if(c)c.scrollTop=keep.c;
  ntPaint();
 }

 document.addEventListener('click',async e=>{
  if(!onPage())return;
  const q=s=>e.target.closest(s);
  const pl=q('[data-rv-play]');if(pl){pl.outerHTML=`<iframe class="rv-player" src="https://player.bilibili.com/player.html?bvid=${encodeURIComponent(pl.dataset.rvPlay)}&autoplay=1&high_quality=1&danmaku=0" allow="autoplay; fullscreen; picture-in-picture" allowfullscreen referrerpolicy="no-referrer-when-downgrade" sandbox="allow-scripts allow-same-origin allow-popups allow-presentation"></iframe>`;return}
  const del=q('[data-rg-del]'),ss=q('[data-rg-ssubmit]'),drop=q('[data-rg-drop]');
  if(del){st.shots.splice(Number(del.dataset.rgDel),1);paint();return}
  if(ss&&!ss.disabled){submitShots();return}
  if(drop)return;      // 点击由 <label> 原生打开选择器；这里再手动 click 会在手机上重复触发而被取消
  const tb=q('[data-rg-tab]');
  if(tb){st.tab=tb.dataset.rgTab;if(st.tab==='video'&&st.pos&&!vs.cat)vs.cat=st.pos;if(st.tab==='video'&&!vs.d)loadVideos();else if(st.tab==='claims'&&vs.d){paint();load()}else paint();return}
  if(st.tab==='video'){
   const c=q('[data-rv-cat]'),sb=q('[data-rv-submit]'),w=q('[data-rv-wd]'),tg=q('[data-rv-tag]'),pg=q('[data-rv-page]'),rl=q('[data-rv-reload]');
   if(rl){loadVideos();return}
   if(c){vs.cat=c.dataset.rvCat;paint();return}
   const wf=q('[data-rv-wf]');if(wf){vs.f.weapon=vs.f.weapon===wf.dataset.rvWf?'':wf.dataset.rvWf;vs.f.page=1;loadVideos();return}
   const cf=q('[data-rv-catf]');if(cf){vs.f.category=cf.dataset.rvCatf;vs.f.weapon='';vs.f.page=1;loadVideos();return}
   if(tg){vs.f.q=vs.f.q===tg.dataset.rvTag?'':tg.dataset.rvTag;vs.f.page=1;loadVideos();return}
   if(pg&&!pg.disabled){vs.f.page=Number(pg.dataset.rvPage)||1;loadVideos();return}
   if(sb&&!sb.disabled){vs.busy=true;paint();
    try{const sh=splitShare(vs.url);vs.d={...vs.d,...await siteApi('regear-video-submit',{category:vs.cat,url:sh.url,note:(vs.note.trim()||sh.title).slice(0,80)})};vs.url='';vs.note='';if(typeof toast==='function')toast(mtr('视频已提交，等待管理员审核'))}
    catch(err){if(typeof toast==='function')toast(err&&err.message&&err.message!=='offline'?err.message:mtr('提交失败，请稍后再试'))}
    vs.busy=false;paint();return}
   if(w){if(vs.busy||!confirm(mtr('撤回这条视频？')))return;vs.busy=true;
    try{vs.d={...vs.d,...await siteApi('regear-video-withdraw',{id:w.dataset.rvWd})};if(typeof toast==='function')toast(mtr('已撤回'))}
    catch(err){if(typeof toast==='function')toast(err&&err.message&&err.message!=='offline'?err.message:mtr('撤回失败，请稍后再试'))}
    vs.busy=false;paint();return}
   return}
  const sel=q('[data-rg-sel]'),pos=q('[data-rg-pos]'),sub=q('[data-rg-submit]'),bagb=q('[data-rg-bag]'),ref=q('[data-rg-refresh]'),wd=q('[data-rg-withdraw]');
  if(ref){load(true);return}
  if(wd){if(st.busy||!confirm(mtr('撤回这条补装申请？撤回后可以重新申请。')))return;st.busy=true;
   try{await siteApi('regear-withdraw',{id:wd.dataset.rgWithdraw});if(typeof toast==='function')toast(mtr('已撤回补装申请'));st.busy=false;await load(true)}
   catch(err){st.busy=false;if(typeof toast==='function')toast(err&&err.message&&err.message!=='offline'?err.message:mtr('撤回失败，请稍后再试'));paint()}
   return}
  if(sel){const i=Number(sel.dataset.rgSel);st.sel=(!mq.matches&&st.sel===i)?-1:i;st.bagOpen=false;paint();if(!mq.matches&&st.sel>=0)document.querySelector('.rg-death.on')?.scrollIntoView({behavior:'smooth',block:'start'});return}
  if(bagb){st.bagOpen=!st.bagOpen;paint();return}
  if(pos&&!pos.disabled){st.pos=pos.dataset.rgPos;st.posTouched=st.pos!==((st.data.mass||{}).category||'');paint();return}
  if(sub&&!sub.disabled){
   const d=st.data.deaths[st.sel];st.busy=true;paint();
   try{await siteApi('regear-submit',{event:d.event,category:st.pos});if(typeof toast==='function')toast(mtr('补装申请已提交，等待管理员核验'));st.busy=false;st.loading=false;await load(true)}
   catch(err){st.busy=false;if(typeof toast==='function')toast(err&&err.message&&err.message!=='offline'?err.message:mtr('提交失败，请稍后再试'));paint()}
  }
 });

 let rvT=0;
 document.addEventListener('input',e=>{
  if(route()!=='review')return;const t=e.target;
  if(t.matches('[data-rv-url]')){vs.url=t.value;const b=document.querySelector('[data-rv-submit]');if(b){b.disabled=!(vs.cat&&vs.url.trim()&&!vs.busy);b.textContent=!vs.cat?mtr('先选位置'):!vs.url.trim()?mtr('先粘贴视频链接'):mtr('提交视频')}return}
  if(t.matches('[data-rv-note]')){vs.note=t.value;return}
  if(t.matches('[data-rv-q]')){vs.f.q=t.value.trim();vs.f.page=1;clearTimeout(rvT);rvT=setTimeout(loadVideos,400)}
 });
 document.addEventListener('change',e=>{
  if(!onPage())return;const t=e.target;
  if(t.matches('[data-rv-f]')){vs.f[t.dataset.rvF]=t.value;vs.f.page=1;loadVideos();return}
  if(t.matches('[data-rg-file]')){addFiles(t.files);t.value='';return}
  const key=['sub','item','tier','ench'].find(k=>t.dataset['rg'+k[0].toUpperCase()+k.slice(1)]!==undefined);if(!key)return;
  const [si,slot]=t.dataset['rg'+key[0].toUpperCase()+key.slice(1)].split(':'),shot=st.shots[Number(si)];if(!shot)return;
  const p=shot.picks[slot]=shot.picks[slot]||{};
  if(key==='sub'){shot.picks[slot]=t.value?{sub:t.value}:{}}
  else if(key==='item'){const x=itemOf(slot,p.sub,t.value);p.item=t.value||undefined;p.tier=x?x.tiers[x.tiers.length-1]:undefined;p.ench=x?0:undefined}
  else p[key]=Number(t.value);
  shot.err='';paint();
 });
 document.addEventListener('dragover',e=>{if(route()==='regear'&&e.target.closest?.('[data-rg-drop]'))e.preventDefault()});
 document.addEventListener('drop',e=>{const z=route()==='regear'&&e.target.closest?.('[data-rg-drop]');if(!z)return;e.preventDefault();addFiles(e.dataTransfer.files)});
 // Ctrl+V 粘贴截图：只接管剪贴板里带图片的粘贴，粘文字不受影响
 document.addEventListener('paste',e=>{
  if(route()!=='regear'||!st.data||st.shotBusy)return;
  const cd=e.clipboardData;let files=[...(cd?.files||[])];
  if(!files.length)files=[...(cd?.items||[])].filter(i=>i.kind==='file').map(i=>i.getAsFile()).filter(Boolean);
  files=files.filter(f=>f.type.startsWith('image/'));
  if(!files.length)return;
  e.preventDefault();addFiles(files);
 });

 const reviewIcon='<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="M10 9.5v5l4.5-2.5z"/></svg>';
 const navIcon='<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3l7 3v5c0 5-3 8-7 10-4-2-7-5-7-10V6z"/><path d="M9 12l2 2 4-4"/></svg>';
 function reviewHome(){
  const v=view();if(!v||route()!=='home'||mq.matches||!(typeof s!=='undefined'&&s.logged)||v.querySelector('[data-rv-home]'))return;
  const h=document.createElement('a');h.href='#review';h.dataset.rvHome='1';h.className='rf-homelink';
  h.innerHTML=mtr('<b>复盘</b><span>贴对局视频解锁补装，看大家的视频学习</span><i>→</i>');v.prepend(h);
 }
 function addNav(){
  const nav=document.getElementById('nav');if(!nav||nav.hidden)return;
  const rv=nav.querySelector('[data-rv-nav]');if(!mq.matches&&rv){rv.remove();dispatchEvent(new Event('resize'))}
  reviewHome();
  if(mq.matches&&!rv&&nav.querySelector('[data-rg-nav]')){const g=nav.querySelector('[data-rg-nav]'),r=document.createElement('a');r.href='#review';r.dataset.rvNav='1';r.className=route()==='review'?'active':'';r.innerHTML=mtr`<i>${reviewIcon}</i><span>复盘</span>`;g.after(r);dispatchEvent(new Event('resize'))}
  {const g=nav.querySelector('[data-rg-nav]'),r=nav.querySelector('[data-rv-nav]');if(g&&r&&g.nextElementSibling!==r)g.after(r)}   // 其他板块也插在补装后面，复盘始终紧跟补装
  if(nav.querySelector('[data-rg-nav]'))return;
  const a=document.createElement('a');a.href='#regear';a.dataset.rgNav='1';a.className=route()==='regear'?'active':'';a.innerHTML=mtr`<i>${navIcon}</i><span>补装</span>`;
  const battles=nav.querySelector('a[href="#battles"]');(battles?battles.after(a):nav.appendChild(a));
  if(mq.matches){const r=document.createElement('a');r.href='#review';r.dataset.rvNav='1';r.className=route()==='review'?'active':'';r.innerHTML=mtr`<i>${reviewIcon}</i><span>复盘</span>`;a.after(r)}
  const r=nav.querySelector('[data-rv-nav]');
  const cur=route()==='regear'?a:route()==='review'?r:null;if(cur)nav.querySelectorAll('a.active').forEach(x=>{if(x!==cur)x.classList.remove('active')});
  dispatchEvent(new Event('resize'));
 }
 const prev=render;
 render=()=>{prev();if(typeof s!=='undefined'&&s.logged&&route()==='review'){st.tab='video';paint();addNav();if(!vs.d&&!vs.loading)loadVideos();return}if(typeof s!=='undefined'&&s.logged&&route()==='regear'){st.tab='claims';paint();addNav();if(!st.data&&!st.loading)load();else if(st.data&&Date.now()-st.loadedAt>45000&&!st.loading)load()}else addNav()};
 // 停在补装页时每 45 秒、切回页面时立刻重新拉一次死亡记录和申请状态（管理员核验/补完后成员不用手动刷新）
 const stale=ms=>typeof s!=='undefined'&&s.logged&&route()==='regear'&&st.data&&!st.loading&&!st.busy&&document.visibilityState==='visible'&&Date.now()-st.loadedAt>ms;
 setInterval(()=>{if(stale(45000))load()},15000);
 document.addEventListener('visibilitychange',()=>{if(stale(5000))load()});
 addEventListener('hashchange',()=>setTimeout(()=>{addNav();const n=document.getElementById('nav');if(n){const g=n.querySelector('[data-rg-nav]'),r=n.querySelector('[data-rv-nav]');if(g)g.classList.toggle('active',route()==='regear');if(r)r.classList.toggle('active',route()==='review');if(onPage())n.querySelectorAll('a.active').forEach(x=>{if(x!==g&&x!==r)x.classList.remove('active')})}dispatchEvent(new Event('resize'))},0));
 const nav=document.getElementById('nav');if(nav)new MutationObserver(addNav).observe(nav,{childList:true});
 setTimeout(()=>{addNav();if(onPage())render()},800);
 mq.addEventListener?.('change',addNav);
})();

/* 截图认队友 */
// 从截图里认队友：先找游戏队伍面板的红色名字条逐条识别，认不到几个时再整图识别。识别库在 /ocr/，全部在成员自己的浏览器里跑，结果只用来预填队友。
(()=>{
 if(!window.GUILDKIT_CLOUD_MODE&&!window.GUILDKIT_ADMIN_OCR)return;
 let ready=null,queue=Promise.resolve();
 const url=p=>new URL('ocr/'+p,location.origin+'/').href;
 const script=src=>new Promise((ok,no)=>{const t=document.createElement('script');t.src=src;t.onload=ok;t.onerror=()=>{t.remove();no(Error('load'))};document.head.appendChild(t)});
 function worker(){
  if(!ready)ready=(async()=>{if(!window.Tesseract)await script(url('tesseract.min.js?v=5.1.1'));
   return Tesseract.createWorker('eng',1,{workerPath:url('worker.min.js?v=5.1.1'),corePath:url('').replace(/\/$/,''),langPath:url('').replace(/\/$/,''),workerBlobURL:false})})().catch(e=>{ready=null;throw e});
  return ready;
 }
 function canvas(img,sx,sy,sw,sh,scale){
  const c=document.createElement('canvas');c.width=Math.max(1,Math.round(sw*scale));c.height=Math.max(1,Math.round(sh*scale));
  const x=c.getContext('2d',{willReadFrequently:true});x.fillStyle='#000';x.fillRect(0,0,c.width,c.height);x.imageSmoothingQuality='high';x.drawImage(img,sx,sy,sw,sh,0,0,c.width,c.height);return c;
 }
 // 浅色字(白色或橙色)变黑、其余变白，四周留白边；soft 保留灰度过渡，小字和压缩过的图认得更好
 function ink(c,soft){
  const x=c.getContext('2d'),d=x.getImageData(0,0,c.width,c.height),p=d.data;let white=0,orange=0;
  for(let i=0;i<p.length;i+=4){const on=p[i]>165&&p[i+1]>115;if(on){if(p[i+2]>150)white++;else if(p[i+1]<205)orange++}p[i]=p[i+1]=p[i+2]=soft?255-Math.max(0,Math.min(255,(p[i+1]-60)*1.6)):on?0:255}
  x.putImageData(d,0,0);
  const o=document.createElement('canvas');o.width=c.width+40;o.height=c.height+40;const y=o.getContext('2d');y.fillStyle='#fff';y.fillRect(0,0,o.width,o.height);y.drawImage(c,20,20);
  return {image:o,orange:orange>white};
 }
 // 红色连通块里尺寸像名字条的
 function bars(img,w,h){
  const p=canvas(img,0,0,w,h,1).getContext('2d').getImageData(0,0,w,h).data,red=new Uint8Array(w*h);
  for(let i=0;i<w*h;i++){const r=p[i*4],g=p[i*4+1],b=p[i*4+2];red[i]=r>90&&g<95&&b<80&&r>g*1.7?1:0}
  const out=[],stack=new Int32Array(w*h);
  for(let s=0;s<w*h;s++){
   if(red[s]!==1)continue;let x0=w,y0=h,x1=0,y1=0,n=0,top=0;stack[top++]=s;red[s]=2;
   const push=k=>{if(red[k]===1){red[k]=2;stack[top++]=k}};
   while(top){const k=stack[--top],x=k%w,y=(k/w)|0;n++;if(x<x0)x0=x;if(x>x1)x1=x;if(y<y0)y0=y;if(y>y1)y1=y;
    if(x+1<w)push(k+1);if(x>0)push(k-1);if(y+1<h)push(k+w);if(y>0)push(k-w)}
   const bw=x1-x0+1,bh=y1-y0+1;
   if(bw>=55&&bw<=520&&bh>=10&&bh<=90&&bw/bh>2.4&&n/(bw*bh)>0.3)out.push({x:x0,y:y0,w:bw,h:bh});
  }
  return out.sort((a,b)=>a.y-b.y||a.x-b.x).slice(0,60);
 }
 const norm=s=>String(s||'').toLowerCase().replace(/[^a-z0-9]/g,'').replace(/[il1]/g,'l').replace(/0/g,'o');
 function distance(a,b){const d=Array.from({length:b.length+1},(_,i)=>i);for(let i=1;i<=a.length;i++){let p=d[0];d[0]=i;for(let j=1;j<=b.length;j++){const t=d[j];d[j]=Math.min(d[j]+1,d[j-1]+1,p+(a[i-1]===b[j-1]?0:1));p=t}}return d[b.length]}
 // 只认唯一且足够接近的在会成员；名字越短要求越严
 function match(token,list){
  const t=norm(token);if(t.length<3)return null;let best=null,bd=99,tie=false;
  for(const m of list){const d=distance(t,m.key);if(d<bd){best=m;bd=d;tie=false}else if(d===bd)tie=true}
  if(!best||tie||bd>(best.key.length>=8?2:best.key.length>=5?1:0))return null;
  return {id:best.id,sure:bd===0};
 }
 const words=text=>String(text||'').split(/[^A-Za-z0-9_]+/).filter(x=>x.length>=3);
 async function scan(src,members){
  const w=await worker();
  const img=await new Promise((ok,no)=>{const i=new Image();i.onload=()=>ok(i);i.onerror=()=>no(Error('decode'));i.src=src});
  const k=Math.min(1,2600/Math.max(img.naturalWidth,img.naturalHeight)),base=k<1?canvas(img,0,0,img.naturalWidth,img.naturalHeight,k):img;
  const W=base.width||img.naturalWidth,H=base.height||img.naturalHeight;
  const list=members.map(m=>({id:m.id,key:norm(m.name)})).filter(m=>m.key.length>=3);
  const hits=new Map(),unread=[],boxes=[];
  const add=(h,out,sure)=>{const old=hits.get(h.id);if(!old)hits.set(h.id,{id:h.id,sure:sure&&h.sure,out});else{old.sure=old.sure||(sure&&h.sure)}};
  const found=bars(base,W,H);
  for(const r of found){
   const cut=()=>canvas(base,r.x,r.y-1,r.w,r.h+2,Math.min(6,Math.max(2,90/r.h))),c=ink(cut());let gray=null;
   let seen=[],hit=null;
   // 依次尝试，认到能确认的就停；只对得上近似名字时继续试，看有没有一字不差的
   for(const [mode,soft] of [['7',false],['7',true],['6',false],['6',true]]){
    await w.setParameters({tessedit_pageseg_mode:mode});
    const now=words((await w.recognize(soft?(gray||(gray=ink(cut(),true))).image:c.image)).data.text);seen=seen.concat(now);
    for(const t of now){const h=match(t,list);if(h&&(!hit||h.sure))hit=h}
    if(hit?.sure)break;
   }
   if(hit){add(hit,c.orange,true);boxes.push(r)}else{const t=seen.sort((a,b)=>b.length-a.length)[0];if(t&&t.length>=5)unread.push(t)}
  }
  const panel=hits.size>=3;
  // 再整块扫一遍补漏，结果都标成请核对：找到队伍面板就只扫面板周围(免得把聊天里的名字认进来)，否则扫整张图
  let area={x:0,y:0,w:W,h:H};
  if(panel){
   const bw=Math.max(...boxes.map(r=>r.w)),bh=Math.max(...boxes.map(r=>r.h));
   const x=Math.max(0,Math.min(...boxes.map(r=>r.x))-bw*.2),y=Math.max(0,Math.min(...boxes.map(r=>r.y))-bh*3);
   area={x,y,w:Math.min(W,Math.max(...boxes.map(r=>r.x+r.w))+bw*.2)-x,h:Math.min(H,Math.max(...boxes.map(r=>r.y+r.h))+bh*3)-y};
  }
  const scale=Math.min(4,Math.max(1,2400/Math.max(area.w,area.h)));
  await w.setParameters({tessedit_pageseg_mode:'11'});
  for(const soft of panel?[false,true]:[false]){
   for(const t of words((await w.recognize(ink(canvas(base,area.x,area.y,area.w,area.h,scale),soft).image)).data.text)){const h=match(t,list);if(h){const old=hits.get(h.id);if(!old)add(h,false,panel);else if(panel&&h.sure)old.sure=true}}
  }
  // 认出的人数已经不少于名字条数时，剩下的读不通的字多半是重复或杂讯，不提示
  return {hits:[...hits.values()],unread:panel&&hits.size<boxes.length+unread.length?unread:[]};
 }
 // 一次只识别一张；超过 90 秒算失败，免得一直卡着不能提交
 window.rewardOcr={read(src,members){
  const job=queue.then(()=>Promise.race([scan(src,members),new Promise((_,no)=>setTimeout(()=>no(Error('timeout')),90000))]));
  queue=job.catch(()=>{});return job;
 }};
})();

/* 奖励提交页 */
// 奖励提交页（只做电脑版）：上传截图、从公会名单点选队友、提交；审核和入账走后台“奖励审核”同一套。接口 /api/reward、reward-shot、reward-submit。
(()=>{
 if(!window.GUILDKIT_CLOUD_MODE)return;
 const mq=matchMedia('(min-width:1024px)');
 const view=()=>document.getElementById('view');
 const route=()=>location.hash.slice(1).split('?')[0]||'home';
 const esc=v=>String(v??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
 const m=n=>(Math.round(Number(n||0))/1000000).toLocaleString(lang,{maximumFractionDigits:3})+'m';
 const norm=s=>String(s||'').toLowerCase().replace(/[\s_\-.·]/g,'');
 const STATUS={pending:'待审核',approved:'已入账',rejected:'已驳回',withdrawn:'已撤回'};
 window.addEventListener('guildkit-language-before',()=>{if(route()==='award'){const input=view()?.querySelector('[data-aw-qtyin]');if(input)st.qty=Math.min(100,Math.max(1,Math.floor(Number(input.value)||1)))}});
 const st={data:null,loading:false,error:'',kind:'',qty:1,mates:[],shots:[],q:'',busy:false,msg:'',miss:'',auto:{},dropped:new Set(),reading:0,ocr:'',span:'total'};

 async function load(){
  if(st.loading)return;st.loading=true;st.error='';
  try{st.data=await siteApi('reward');if(!st.data.kinds.some(k=>k.kind===st.kind))st.kind=st.data.kinds[0]?.kind||''}
  catch(e){st.error=e&&e.message&&e.message!=='offline'?e.message:'读取失败，请稍后再试。'}
  st.loading=false;paint();
 }
 const byId=id=>st.data.members.find(x=>x.id===id);
 const price=()=>st.data.kinds.find(k=>k.kind===st.kind)?.price||0;
 const total=()=>price()*st.qty;
 const people=()=>1+st.mates.length;
 function matches(){
  const n=norm(st.q);if(!n)return [];
  return st.data.members.filter(x=>x.id!==st.data.me&&!st.mates.includes(x.id)).map(x=>{const k=norm(x.name);return {x,s:k===n?3:k.startsWith(n)?2:k.includes(n)?1:0}}).filter(r=>r.s).sort((a,b)=>b.s-a.s||a.x.name.localeCompare(b.x.name)).slice(0,8).map(r=>r.x);
 }
 // 一次粘贴多个名字：按空格/逗号等拆开，带公会称号的取里面的英文数字部分
 function addMany(text){
  const miss=[];
  for(const piece of text.split(/[\s,，、;；\/&＆+＋和及与]+/).filter(Boolean)){
   const tries=[piece.replace(/^@+/,''),...(piece.match(/[A-Za-z0-9_-]{3,}/g)||[])];
   const hit=tries.map(t=>st.data.members.find(x=>norm(x.name)===norm(t))).find(Boolean);
   if(!hit)miss.push(piece);else if(hit.id!==st.data.me)addMate(hit.id);
  }
  st.miss=miss.length?mtr('名单里没找到：')+miss.join('、'):'';
 }

 // 截图自动认队友：只往队友栏里预填，成员删掉过的不会再自动加回来
 async function recognise(shot){
  if(!window.rewardOcr||!st.data)return;
  st.reading++;st.ocr='';paint();
  try{
   const r=await rewardOcr.read(shot.preview,st.data.members);
   if(!st.shots.includes(shot))return;
   let added=0;
   for(const h of r.hits){
    if(h.id===st.data.me||st.dropped.has(h.id))continue;
    const a=st.auto[h.id];
    if(a){a.shots.add(shot);a.sure=a.sure||h.sure;continue}
    if(st.mates.includes(h.id))continue;
    st.mates.push(h.id);st.auto[h.id]={sure:h.sure,out:h.out,shots:new Set([shot])};added++;
   }
   shot.read=r.hits.length?mtr`认出 ${r.hits.length} 人，新增 ${added} 人`:mtr('没认出在会成员，请手动选');
   if(r.unread.length)shot.read+=mtr`；${r.unread.length} 个名字没匹配上：${r.unread.join('、')}`;
  }catch{if(st.shots.includes(shot))shot.read=mtr('自动识别没成功，请手动选队友')}
  finally{st.reading--;st.ocr=st.shots.map((s,i)=>s.read?mtr`截图${i+1}：${s.read}`:'').filter(Boolean).join('\n');paintKeep()}
 }
 // 识别完成时如果正在打字，重画后把光标放回搜索框
 const paintKeep=()=>paint(document.activeElement?.matches?.('[data-aw-search]'));
 function dropMate(id){st.mates=st.mates.filter(x=>x!==id);delete st.auto[id];st.dropped.add(id)}
 function addMate(id){if(!st.mates.includes(id))st.mates.push(id);delete st.auto[id];st.dropped.delete(id)}
 function dropShot(i){
  const [shot]=st.shots.splice(i,1);if(!shot)return;
  for(const [id,a] of Object.entries(st.auto)){a.shots.delete(shot);if(!a.shots.size){st.mates=st.mates.filter(x=>x!==id);delete st.auto[id]}}
  st.ocr=st.shots.map((s,n)=>s.read?mtr`截图${n+1}：${s.read}`:'').filter(Boolean).join('\n');
 }
 const chip=id=>{const a=st.auto[id],note=a?(a.out?mtr('不在区域内'):a.sure?mtr('自动'):mtr('请核对')):'';return mtr`<span class="aw-chip${a?(a.sure&&!a.out?' is-auto':' is-check'):''}">${esc(byId(id)?.name||id)}${note?`<small>${note}</small>`:''}<button type="button" data-aw-remove="${esc(id)}" aria-label="移除">×</button></span>`};

 const listHtml=()=>{const found=matches();if(!st.q.trim())return '';return found.length?found.map((x,i)=>`<button type="button" class="aw-opt${i===0?' on':''}" data-aw-add="${esc(x.id)}">${esc(x.name)}</button>`).join(''):mtr('<p class="rg-hint">名单里没有匹配的在会成员</p>')};
 // 我参与过多少球：只算审核通过的，按个数累计
 function statsCard(){
  const all=st.data.stats;if(!all)return '';
  const b=all[st.span]||all.total;
  const tab=(k,label)=>`<button type="button" data-aw-span="${k}" aria-pressed="${st.span===k}">${label}</button>`;
  return mtr`<section class="rg-card aw-stats"><div class="aw-stats-head"><h3>我参与的奖励</h3><span>${tab('total',mtr('累计'))}${tab('month',mtr('本月'))}</span></div>
   <div class="aw-nums"><div><small>球</small><b>${b.balls}</b></div><div><small>风</small><b>${b.vortex}</b></div><div><small>分到</small><b>${m(b.share)}</b></div></div>
   <p class="aw-tags">${b.kinds.map(k=>`<span>${esc(mtr(k.kind))} × ${k.quantity}</span>`).join('')||mtr('<em>还没有审核通过的记录</em>')}</p>${all.pending?mtr`<p class="rg-hint">另有 ${all.pending} 个待审核，通过后计入。</p>`:''}</section>`;
 }
 function page(){
  if(!st.data)return mtr`<div class="rg-page aw-page rg-wait"><div class="rg-head"><div><h1>奖励</h1><p>${st.error?esc(mtr(st.error)):mtr('正在读取…')}</p></div>${st.error?mtr('<button type="button" class="rg-refresh" data-aw-refresh>重试</button>'):''}</div></div>`;
  const d=st.data,share=Math.floor(total()/people());
  const kinds=d.kinds.map(k=>`<button type="button" class="aw-kind" data-aw-kind="${esc(k.kind)}" aria-pressed="${st.kind===k.kind}"><b>${esc(mtr(k.kind))}</b><small>${m(k.price)}</small></button>`).join('')||mtr('<p class="rg-hint">目前没有开放的奖励类别。</p>');
  const shots=st.shots.map((s,i)=>mtr`<li class="aw-shot${s.err?' is-bad':''}"><img src="${s.preview}" alt=""><small>${s.remote?mtr('已上传'):s.err?esc(mtr(s.err)):mtr('上传中…')}</small><button type="button" data-aw-del="${i}" aria-label="移除">×</button></li>`).join('');
  const chips=mtr`<span class="aw-chip is-me">${esc(byId(d.me)?.name||mtr('我'))}<small>自己</small></span>`+st.mates.map(chip).join('');
  const ready=st.kind&&st.qty>=1&&st.shots.length&&st.shots.every(s=>s.remote)&&!st.busy&&!st.reading;
  const label=st.busy?mtr('提交中…'):!st.shots.length?mtr('先上传截图'):st.shots.some(s=>!s.remote)?(st.shots.some(s=>s.err)?mtr('有截图没传上去，请移除后重传'):mtr('截图上传中…')):st.reading?mtr('正在识别队友…'):!st.kind?mtr('先选奖励类别'):mtr`提交审核 · ${mtr(st.kind)} × ${st.qty}`;
  const hist=d.history.map(h=>mtr`<li><span class="rg-hk">${esc(mtr(h.kind))} ×${h.quantity}</span><span class="rg-ht">我分得 ${m(h.share)} · ${h.people.length} 人 · ${new Date(h.created*1000).toLocaleDateString(lang,{timeZone:'Asia/Shanghai',month:'2-digit',day:'2-digit'})}${h.status==='rejected'&&h.note&&!h.withdrawn?' · '+esc(h.note):''}</span><em class="rg-st st-${h.status==='approved'?'done':h.status==='rejected'?'old':'pending'}">${mtr(STATUS[h.withdrawn?'withdrawn':h.status]||h.status)}</em>${h.status==='pending'&&h.mine_submitted?mtr`<button type="button" class="rg-wd" data-aw-withdraw="${esc(h.id)}">撤回</button>`:''}</li>`).join('')||mtr('<li class="rg-empty">还没有奖励记录</li>');
  return mtr`<div class="rg-page aw-page">
   <div class="rg-head"><div><h1>奖励</h1><p>上传截图、点选队友，提交后由管理员审核；通过后⟦coin⟧按人数均分入账。</p></div><button type="button" class="rg-refresh" data-aw-refresh>${st.loading?mtr('读取中…'):mtr('刷新')}</button></div>
   <section class="rg-card"><h3>① 奖励类别和数量</h3><div class="aw-kinds">${kinds}</div>
    <div class="aw-qty"><span>数量</span><button type="button" data-aw-qty="-1" aria-label="减少">−</button><input type="number" min="1" max="100" value="${st.qty}" data-aw-qtyin><button type="button" data-aw-qty="1" aria-label="增加">+</button></div>
    <h3>② 截图 <small>${st.shots.length}/9</small></h3>
    <label class="rg-drop" data-aw-drop><input type="file" accept="image/*" multiple data-aw-file hidden><b>点击或拖入截图</b><small>也可以直接粘贴(Ctrl+V)</small></label>
    ${shots?`<ul class="aw-shots">${shots}</ul>`:''}</section>
   <section class="rg-card aw-mates"><h3>③ 队友 <small>${people()} 人参与均分</small></h3>
    <p class="rg-hint aw-ocr" aria-live="polite">${st.reading?mtr('正在从截图识别队友，第一次会稍慢…'):st.ocr?esc(mtr(st.ocr))+mtr('\n提交前请核对名单。'):mtr('上传队伍面板截图，会自动认出队友。')}</p>
    <input class="aw-search" type="text" autocomplete="off" placeholder="输入游戏 ID 点选；也可一次粘贴多个名字" value="${esc(st.q)}" data-aw-search>
    <div class="aw-list" data-aw-list>${listHtml()}</div>${st.miss?`<p class="rg-hint aw-miss">${esc(st.miss)}</p>`:''}
    <div class="aw-chips">${chips}</div>
    <div class="aw-sum"><div><small>总额</small><b>${m(total())}</b></div><div><small>每人约</small><b>${m(share)}</b></div></div>
    ${st.msg?`<p class="rg-hint aw-msg">${esc(mtr(st.msg))}</p>`:''}
    <button type="button" class="rg-submit" data-aw-submit ${ready?'':'disabled'}>${label}</button></section>
   <div class="rg-side">${statsCard()}<section class="rg-card rg-history aw-history"><h3>我的奖励记录</h3><ul>${hist}</ul></section></div></div>`;
 }
 function paint(focus){
  const v=view();if(!v||route()!=='award'||!mq.matches)return;
  const keep=v.querySelector('.aw-mates')?.scrollTop||0;
  v.innerHTML=page();
  const box=v.querySelector('.aw-mates');if(box)box.scrollTop=keep;
  if(focus){const i=v.querySelector('[data-aw-search]');if(i){i.focus();i.setSelectionRange(i.value.length,i.value.length)}}
 }
 async function squeeze(file){
  const url=URL.createObjectURL(file);
  const img=await new Promise((ok,no)=>{const i=new Image();i.onload=()=>ok(i);i.onerror=()=>no(Error('decode'));i.src=url});
  // 目标 ≤600KB：先把长边限到 1920 再降质量，仍超就一路缩小尺寸，直到合格(缩小到长边 640 像素为止)
  const longest=Math.max(img.naturalWidth,img.naturalHeight);
  let scale=Math.min(1,1920/longest),q=0.86,blob=null;
  for(let n=0;n<30;n++){
   const c=document.createElement('canvas');c.width=Math.max(1,Math.round(img.naturalWidth*scale));c.height=Math.max(1,Math.round(img.naturalHeight*scale));
   const x=c.getContext('2d');x.fillStyle='#fff';x.fillRect(0,0,c.width,c.height);x.drawImage(img,0,0,c.width,c.height);
   blob=await new Promise(r=>c.toBlob(r,'image/jpeg',q));
   if(!blob)throw Error('canvas');
   if(blob.size<=600*1024||(n>=8&&blob.size<=880*1024))break;
   if(q>0.55)q-=0.1;else if(Math.max(c.width,c.height)*0.85>=640)scale*=0.85;else break;
  }
  if(blob.size>880*1024)throw Error('toobig');
  const data=await new Promise((ok,no)=>{const f=new FileReader();f.onload=()=>ok(f.result);f.onerror=no;f.readAsDataURL(blob)});
  return {preview:url,data};
 }
 async function addFiles(files){
  const list=[...files].filter(f=>!f.type||f.type.startsWith('image/')).slice(0,9-st.shots.length);
  for(const f of list){
   let shot;
   try{const r=await squeeze(f);shot={preview:r.preview,data:r.data,remote:'',err:''}}
   catch(e){const why=e&&e.message,name=f.name||mtr('图片');st.msg=why==='toosmall'?`图片太小了(${name})：长边至少 480 像素，请换一张完整的游戏截图，不要截很小的一块。`:why==='toobig'?`图片太大压不下来(${name})：请截取游戏窗口里的队伍面板再上传，不要上传整张相机原图。`:why==='canvas'?`图片尺寸太大，手机处理不了(${name})：请先缩小或换一张截图。`:`这张图片读不出来(${name})：可能是 HEIC 等特殊格式，请换成 JPG/PNG 截图，或在相册里先转成普通照片。`;paint();continue}
   st.shots.push(shot);recognise(shot);
   try{shot.remote=(await siteApi('reward-shot',{image:shot.data})).url}catch(e){shot.err=e&&e.message&&e.message!=='offline'?e.message:mtr('上传失败')}
   paint();
  }
 }
 async function submit(){
  st.busy=true;st.msg='';paint();
  try{
   const r=await siteApi('reward-submit',{kind:st.kind,quantity:st.qty,teammates:st.mates,images:st.shots.map(s=>s.remote)});
   st.shots=[];st.mates=[];st.auto={};st.dropped=new Set();st.ocr='';st.qty=1;st.miss='';st.msg='已提交，申请号 '+r.id+'，等待管理员审核。';if(typeof toast==='function')toast(st.msg);st.busy=false;await load();
  }catch(e){st.busy=false;st.msg=e&&e.message&&e.message!=='offline'?e.message:'提交失败，请稍后再试。';paint()}
 }

 const on=()=>route()==='award'&&mq.matches&&st.data;
 document.addEventListener('click',e=>{
  if(route()!=='award')return;
  const q=s=>e.target.closest(s);
  if(q('[data-aw-refresh]')){load();return}
  const wd=q('[data-aw-withdraw]');
  if(wd){if(st.busy||!confirm(mtr('撤回这条奖励申请？撤回后截图可以重新提交。')))return;st.busy=true;
   siteApi('reward-withdraw',{id:wd.dataset.awWithdraw}).then(()=>{st.busy=false;if(typeof toast==='function')toast(mtr('已撤回奖励申请'));load()},err=>{st.busy=false;if(typeof toast==='function')toast(err&&err.message&&err.message!=='offline'?err.message:mtr('撤回失败，请稍后再试'))});return}
  if(!on())return;
  const span=q('[data-aw-span]');if(span){st.span=span.dataset.awSpan;paint();return}
  const kind=q('[data-aw-kind]'),qty=q('[data-aw-qty]'),add=q('[data-aw-add]'),rm=q('[data-aw-remove]'),del=q('[data-aw-del]'),sub=q('[data-aw-submit]');
  if(kind){st.kind=kind.dataset.awKind;paint();return}
  if(qty){st.qty=Math.min(100,Math.max(1,st.qty+Number(qty.dataset.awQty)));paint();return}
  if(add){addMate(add.dataset.awAdd);st.q='';st.miss='';paint(true);return}
  if(rm){dropMate(rm.dataset.awRemove);paint();return}
  if(del){dropShot(Number(del.dataset.awDel));paint();return}
  if(sub&&!sub.disabled)submit();
 });
 document.addEventListener('input',e=>{if(!on()||!e.target.matches('[data-aw-search]'))return;st.q=e.target.value;st.miss='';const l=view().querySelector('[data-aw-list]');if(l)l.innerHTML=listHtml()});
 document.addEventListener('keydown',e=>{
  if(!on()||!e.target.matches?.('[data-aw-search]')||e.key!=='Enter'||e.isComposing)return;
  e.preventDefault();const text=st.q.trim();if(!text)return;
  if(/[\s,，、;；\/&＆+＋和及与]/.test(text)){addMany(text);st.q=''}else{const f=matches()[0];if(f){addMate(f.id);st.q='';st.miss=''}else{addMany(text);st.q=''}}
  paint(true);
 });
 document.addEventListener('change',e=>{
  if(!on())return;
  if(e.target.matches('[data-aw-file]')){addFiles(e.target.files);e.target.value='';return}
  if(e.target.matches('[data-aw-qtyin]')){st.qty=Math.min(100,Math.max(1,Math.floor(Number(e.target.value)||1)));paint()}
 });
 document.addEventListener('paste',e=>{
  if(!on())return;
  const files=[...(e.clipboardData?.files||[])];
  if(files.length){e.preventDefault();addFiles(files);return}
  if(e.target.matches?.('[data-aw-search]')){const text=e.clipboardData.getData('text');if(/[\s,，、;；]/.test(text.trim())){e.preventDefault();addMany(text);st.q='';paint(true)}}
 });
 document.addEventListener('dragover',e=>{if(on()&&e.target.closest?.('[data-aw-drop]'))e.preventDefault()});
 document.addEventListener('drop',e=>{const z=on()&&e.target.closest?.('[data-aw-drop]');if(!z)return;e.preventDefault();addFiles(e.dataTransfer.files)});

 const navIcon='<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M8 4h8v5a4 4 0 0 1-8 0z"/><path d="M8 6H5v1a3 3 0 0 0 3 3M16 6h3v1a3 3 0 0 1-3 3M12 13v4M8 20h8M10 17h4v3h-4z"/></svg>';
 function addNav(){
  const nav=document.getElementById('nav');if(!nav||nav.hidden)return;
  let a=nav.querySelector('[data-aw-nav]');
  if(!mq.matches){a?.remove();return}      // 手机端不加
  if(!a){a=document.createElement('a');a.href='#award';a.dataset.awNav='1';a.innerHTML=mtr`<i>${navIcon}</i><span>奖励</span>`;
   const after=nav.querySelector('a[href="#regear"]')||nav.querySelector('a[href="#battles"]');after?after.after(a):nav.appendChild(a);dispatchEvent(new Event('resize'))}
  const active=route()==='award';
  if(a.classList.contains('active')!==active){a.classList.toggle('active',active);if(active)nav.querySelectorAll('a.active').forEach(x=>{if(x!==a)x.classList.remove('active')});dispatchEvent(new Event('resize'))}
 }
 const prev=render;
 render=()=>{prev();
  if(route()==='award'&&!mq.matches){location.hash='home';return}
  if(typeof s!=='undefined'&&s.logged&&route()==='award'){paint();addNav();if(!st.data&&!st.loading)load()}else addNav()};
 addEventListener('hashchange',()=>setTimeout(addNav,0));
 mq.addEventListener?.('change',addNav);
 const nav=document.getElementById('nav');if(nav)new MutationObserver(addNav).observe(nav,{childList:true});
 setTimeout(()=>{addNav();if(route()==='award')render()},900);
})();

/* 抽奖页 */
// 抽奖页（电脑和手机都有）：一番赏式抽签箱 + 免费抽奖券 + 公会大奖进度 + 奖品袋。接口 /api/raffle、raffle-draw、raffle-claim。
// 撕签、扣券、扣⟦coin⟧ 全在服务器一个事务里完成；这里只负责挑号、展示和翻牌动画，不在页面里算任何奖品。
(()=>{
 if(!window.GUILDKIT_CLOUD_MODE)return;
 const view=()=>document.getElementById('view');
 const route=()=>location.hash.slice(1).split('?')[0]||'home';
 const esc=v=>String(v??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
 const m=n=>(Math.round(Number(n||0))/1000000).toLocaleString(lang,{maximumFractionDigits:3})+'m';
 const icon=(img,size=64)=>img?`<img src="https://render.albiononline.com/v1/item/${encodeURIComponent(img)}.png?size=${size}" alt="" loading="lazy" onerror="this.style.visibility='hidden'">`:'<span class="rf-noimg"></span>';
 const tag=k=>k==='P'?mtr('参'):k;
 // 奖级：特等奖/一等奖/…/参与奖，显示用首字(特/一/二/三/四/参)；老箱子没有奖级时退回字母
 const tierChar=t=>t?t[0]:'';
 const tierOf=(b,k)=>(b&&b.prizes.find(p=>p.key===k)||{}).tier||'';
 // 药水显示瓶数，虹吸能量显示到账数量(feed 里用 bottles/energy 字段，其余用 qty 风格)
 const prizeQty=p=>p.kind==='potion'?' ×'+(p.bottles||0)+mtr('瓶'):p.kind==='siphon'?' +'+Number(p.energy||0).toLocaleString(lang)+(p.energy_hi&&p.energy_hi!==p.energy?'–'+Number(p.energy_hi).toLocaleString(lang):'')+mtr(' 虹吸'):'';
 // 估价档位：具体装备抽到才定，抽之前只显示价值区间
 const partText=p=>({wear:'头盔/衣服/鞋子',weapon:'武器',armor:'防具',headshoes:'头盔/鞋子'}[p.parts])||mtr('装备');
 const bandText=p=>p.kind==='gear'?(p.grade?`T${p.grade} ${partText(p)}`:mtr`估价 ${m(p.lo)}–${m(p.hi)} ${partText(p)}`):'';
 const st={shown:null,probing:false,pc:0,confirm:null,data:null,loading:false,error:'',box:'',sel:new Set(),busy:false,result:null,loadedAt:0,msg:''};
 const reduce=()=>matchMedia('(prefers-reduced-motion:reduce)').matches;
 const desktop=matchMedia('(min-width:1024px)');

 async function load(silent){
  if(st.loading)return;st.loading=true;if(!silent)st.error='';
  try{
   st.data=await siteApi('raffle');st.loadedAt=Date.now();
   if(!st.data.boxes.some(b=>b.id===st.box))st.box=st.data.boxes[0]?.id||'';
   const open=curBox();if(open)for(const n of [...st.sel])if(st.data.boxes.find(b=>b.id===st.box).wall[n])st.sel.delete(n);
  }catch(e){if(!silent||!st.data)st.error=e&&e.message&&e.message!=='offline'?e.message:'读取失败，请稍后再试。'}
  st.loading=false;paint();
 }
 const curBox=()=>st.data&&st.data.boxes.find(b=>b.id===st.box);
 const leftOf=b=>b.size-b.sold;
 // 这次最多能撕几张：个人上限、余量、券+coin 三者取小
 function canTake(b){
  const d=st.data;return Math.max(0,Math.min(b.limit-b.mine,leftOf(b),d.max_per_draw,d.tickets+Math.floor(d.coin/b.price+1e-9)));
 }
 const costOf=(b,n)=>{const free=Math.min(n,st.data.tickets);return{free,coin:(n-free)*b.price}};

 function bigCard(d){
  const g=d.big;if(!g.on)return '';
  const chance=g.total?Math.round(g.mine/g.total*1000)/10:0;
  const ok=d.big.eligible;
  return mtr`<section class="rf-big"><div class="rf-bigimg">${icon(g.img,128)}</div><div class="rf-bigbody"><h3>特等奖 · ${esc(g.name)} <small>公会大奖 · ${m(g.value)}</small></h3>
   <p>${ok?mtr`你有「${esc(g.min_label)}」及以上的武器成就，可以参与：现在你撕开的签里有 <b>${g.mine}</b> 张是特等奖签（全公会共 ${g.total} 张${g.mine?mtr`，中的机会约 ${chance}%`:''}）。没撕的券不算，早撕早有机会。`:mtr`<b>只有拥有「${esc(g.min_label)}」及以上武器成就的成员才能参与特等奖</b>，你现在还没有，撕签不算特等奖签。`}${g.wins.length?mtr(' 上一位得主：')+esc(g.wins[0].name)+'。':''}</p></div></section>`;
 }
 function prizeList(b){
  const big=st.data&&st.data.big&&st.data.big.on?mtr`<li class="rf-prize is-big-row" data-k="A">${icon(st.data.big.img)}<div><b><em class="rf-k" data-k="A">特</em>特等奖 · ${esc(st.data.big.name)}</b><small>公会大奖 · 需「${esc(st.data.big.min_label)}」及以上武器成就${st.data.big.eligible?mtr('（你已达标）'):mtr('（你还没达标）')}</small></div><strong>1<small>/期</small></strong></li>`:'';
  return big+b.prizes.map(p=>`<li class="rf-prize${p.left?'':' is-gone'}" data-k="${p.key}">${icon(p.img)}<div><b><em class="rf-k" data-k="${p.key}">${tierChar(p.tier)||tag(p.key)}</em>${esc(p.tier||p.name)}${p.tier&&p.kind==='item'?' · '+esc(p.name):''}${prizeQty(p)}</b><small>${p.kind==='gear'?bandText(p)+mtr(' · 优先挑你常穿的'):p.kind==='siphon'?mtr('点数随机，直接进虹吸账户'):mtr('价值 ')+m(p.value)}</small></div><strong>${p.left}<small>/${p.count}</small></strong></li>`).join('');
 }
 function wall(b){
  const cells=[];
  for(let n=1;n<=b.size;n++){
   const k=b.wall[n];
   cells.push(k?`<button type="button" class="rf-tk is-open" data-k="${k}" disabled><b>${tierChar(tierOf(b,k))||tag(k)}</b>${mtr(n)}</button>`
    :mtr`<button type="button" class="rf-tk${st.sel.has(n)?' is-sel':''}" data-rf-no="${n}"><b>签</b>${mtr(n)}</button>`);
  }
  return `<div class="rf-wall${b.size>200?' is-big':''}">${cells.join('')}</div>`;
 }
 function dock(b){
  const n=st.sel.size,c=canTake(b),k=costOf(b,n),d=st.data;
  const text=n?mtr`已选 ${n} 张：${k.free?k.free+mtr(' 张用券'):''}${k.free&&k.coin?' + ':''}${k.coin?m(k.coin)+' coin':''} · <b>再点一次选中的签就撕开</b>${k.coin?mtr('（要花 coin，会先让你确认）'):''}`:mtr`点一张签选中，<b>再点一次就撕开</b>；也可以先多选几张。有券先用券，之后每张 ${m(b.price)} coin；这次还能撕 ${c} 张（本箱你已抽 ${b.mine}/${b.limit}）`;
  return mtr`<div class="rf-dock"><button type="button" data-rf-pick="1" ${c<1?'disabled':''}>随手拿 1 张</button><button type="button" data-rf-pick="5" ${c<1?'disabled':''}>随手拿 5 张</button><span class="rf-cost">${text}</span><button type="button" class="rf-go" data-rf-go ${n&&!st.busy?'':'disabled'}>${st.busy?mtr('撕签中…'):mtr('撕签')}</button></div>`;
 }
 // ---- 常驻概率池：没有箱子，每次按公开概率抽；选 1/5/10 次，再点一次同一个就抽 ----
 const poolTake=d=>{const p=d.pool;return Math.max(0,Math.min(d.max_per_draw,d.tickets+Math.floor(d.coin/p.price+1e-9)))};
 const poolCost=(d,n)=>{const free=Math.min(n,d.tickets);return{free,coin:(n-free)*d.pool.price}};
 const pct=v=>(v<1?v.toFixed(2):v<10?v.toFixed(1):String(Math.round(v)))+'%';
 function poolPrizes(d){
  const p=d.pool,big=d.big&&d.big.on?mtr`<li class="rf-prize is-big-row" data-k="A">${icon(d.big.img)}<div><b><em class="rf-k" data-k="A">特</em>特等奖 · ${esc(d.big.name)}</b><small>公会大奖 · 需「${esc(d.big.min_label)}」及以上武器成就${d.big.eligible?mtr('（你已达标）'):mtr('（你还没达标）')}，每抽一次都算一张大奖签</small></div><strong>开奖</strong></li>`:'';
  const rows=p.prizes.map(x=>`<li class="rf-prize${x.available?'':' is-gone'}" data-k="${x.key}">${icon(x.img)}<div><b><em class="rf-k" data-k="${x.key}">${tierChar(x.tier)||tag(x.key)}</em>${esc(x.tier)}${x.kind==='item'?' · '+esc(x.name):''}</b><small>${x.kind==='gear'?bandText(x)+mtr(' · 优先挑你常穿的'):mtr('价值 ')+m(x.value)}${x.week_limit?(x.available?mtr(' · 每周限量'):mtr(' · 本周已发完，下周一恢复')):(x.available?'':mtr(' · 本周奖池已发满，下周一恢复'))}</small></div><strong>${pct(x.pct)}</strong></li>`).join('');
  const part=mtr`<li class="rf-prize" data-k="P"><span class="rf-noimg"></span><div><b><em class="rf-k" data-k="P">参</em>参与奖</b><small>虹吸 ${p.part_lo}–${p.part_hi} 点，抽到直接进虹吸账户</small></div><strong>${pct(p.part_pct)}</strong></li>`;
  return big+rows+part;
 }
 const POOL_CARDS=40;
 function poolWall(d){
  const cells=[];for(let n=1;n<=POOL_CARDS;n++)cells.push(mtr`<button type="button" class="rf-tk${st.sel.has(n)?' is-sel':''}" data-rf-pno="${n}"><b>签</b>${mtr(n)}</button>`);
  return `<div class="rf-wall">${cells.join('')}</div>`;
 }
 function poolDock(d){
  const p=d.pool,n=st.sel.size,c=poolTake(d),k=n?poolCost(d,n):null;
  const text=n?mtr`已选 ${n} 张：${k.free?k.free+mtr(' 张用券'):''}${k.free&&k.coin?' + ':''}${k.coin?m(k.coin)+' coin':''} · <b>再点一次选中的卡片就抽</b>${k.coin?mtr('（要花 coin，会先让你确认）'):''}`:mtr`点一张卡片选中，<b>再点一次就抽</b>；可以多选几张一起抽。有券先用券，之后每张 ${m(p.price)} coin；这次最多还能抽 ${c} 张。`;
  return mtr`<div class="rf-dock"><button type="button" data-rf-ppick="1" ${c<1?'disabled':''}>随手拿 1 张</button><button type="button" data-rf-ppick="5" ${c<1?'disabled':''}>随手拿 5 张</button><button type="button" data-rf-ppick="10" ${c<1?'disabled':''}>随手拿 10 张</button><span class="rf-cost">${text}</span><button type="button" class="rf-go" data-rf-pgo ${n&&!st.busy?'':'disabled'}>${st.busy?mtr('抽奖中…'):mtr('抽奖')}</button></div>`;
 }
 function poolPity(d){
  const p=d.pool;if(!p.pity)return '';
  const lowest=p.prizes.reduce((a,x)=>!a||x.value<a.value?x:a,null);
  return mtr`<div class="rf-pity"><div class="rf-pitybar"><i style="width:${Math.min(100,p.streak/p.pity*100)}%"></i></div><small>保底：连续 ${p.pity} 次没中装备，下一次必出「${esc(lowest.tier)}」。你已连续 ${p.streak} 次没中，还差 ${p.pity_left} 次。</small></div>`;
 }
 function poolMain(d){
  const p=d.pool,exp=d.tickets_expire?new Date(d.tickets_expire*1000).toLocaleDateString(lang,{timeZone:'Asia/Shanghai',month:'numeric',day:'numeric'}):'';
  return mtr`<section class="rf-card rf-main"><div class="rf-boxhead"><h3>${esc(p.name)} <small>每张 ${m(p.price)} · 常驻奖池，概率固定公开${exp&&d.tickets?mtr(' · 免费券 ')+exp+mtr(' 起作废（按月有效）'):''}</small></h3></div>
   <div class="rf-grid"><ul class="rf-prizes">${poolPrizes(d)}</ul><div class="rf-wallbox">${poolWall(d)}</div></div>${poolPity(d)}${st.msg?`<p class="rf-msg">${esc(mtr(st.msg))}</p>`:''}${poolDock(d)}</section>`;
 }
 function poolFeed(d){
  const rows=(d.pool_feed||[]).map(f=>mtr`<li data-k="${f.key}"><span><em class="rf-k" data-k="${f.key}">${tierChar(f.tier)||tag(f.key)}</em>${esc(f.who)} 抽到 ${esc(f.tier)} · ${esc(f.name)}</span></li>`).join('');
  return mtr`<section class="rf-card"><h3>最近开奖</h3><ul class="rf-feed">${rows||mtr('<li class="rf-empty">还没有人抽奖</li>')}</ul></section>`;
 }
 async function goPool(sure){
  const d=st.data,n=st.sel.size;if(!d||!d.pool||!n||st.busy)return;
  const k=poolCost(d,n);
  if(k.coin>0&&sure!==true){st.confirm={n,free:k.free,coin:k.coin,left:d.coin-k.coin,price:d.pool.price,pool:true};paint();return}
  st.confirm=null;st.busy=true;st.msg='';paint();
  try{
   const r=await siteApi('raffle-pool-draw',{pool:d.pool.id,count:n});
   st.sel.clear();
   const gearWon=r.results.filter(x=>x.item).length;
   st.result={...r,open:new Set(),banner:'抽奖中…',note:gearWon?'抽中的装备已推送给补装管理，等管理员在游戏里发放。':''};
   st.busy=false;paint();load(true);
   r.results.forEach((_,i)=>setTimeout(()=>flip(i),reduce()?0:450+i*380));
  }catch(e){st.busy=false;st.msg=e&&e.message&&e.message!=='offline'?e.message:'抽奖没成功，请稍后再试。';await load(true)}
 }
 function bag(d){
  const b=d.bag,done={pending:'待管理员发放',done:'已发放'};
  const rows=d.awards.map(a=>`<li>${icon(a.img,32)}<span>${esc(a.name)}${a.kind==='potion'?' ×'+a.qty+mtr(' 瓶'):a.kind==='siphon'?' +'+a.qty.toLocaleString(lang):''}</span><em class="rf-st is-${a.status}">${a.kind==='siphon'?mtr('已到账虹吸账户'):a.kind==='gear'?(a.status==='done'?mtr('补装已发放'):mtr('待补装发放')):done[a.status]}</em></li>`).join('');
  const need=b.claim_at;
  return mtr`<section class="rf-card"><h3>我的奖品</h3>${b.potions?mtr`<p class="rf-pot"><b>巨化药水 ${b.potions} 瓶</b><button type="button" data-rf-claim ${b.potions>=need&&!st.busy?'':'disabled'}>${b.potions>=need?mtr('申请领取'):mtr('满 ')+need+mtr(' 瓶可领')}</button></p>`:''}
   <p class="rf-hint">抽中的装备会直接推送给补装管理，由管理员在游戏里发给你；虹吸能量抽到就进你的虹吸账户。</p><ul class="rf-awards">${rows||mtr('<li class="rf-empty">还没有待发放的奖品</li>')}</ul></section>`;
 }
 function feed(d){
  const rows=d.feed.map(f=>mtr`<li data-k="${f.key}"><span><em class="rf-k" data-k="${f.key}">${tierChar(f.tier)||tag(f.key)}</em>${esc(f.who)} 抽到 ${f.tier?esc(f.tier)+' · ':''}${esc(f.prize)}${prizeQty(f)}</span></li>`).join('');
  return mtr`<section class="rf-card"><h3>最近开奖</h3><ul class="rf-feed">${rows||mtr('<li class="rf-empty">还没有人撕签</li>')}</ul></section>`;
 }
 function page(){
  if(!st.data)return mtr`<div class="rf-page"><div class="rf-head"><div><h1>抽奖</h1><p>${st.error?esc(mtr(st.error)):mtr('正在读取…')}</p></div>${st.error?mtr('<button type="button" class="rf-refresh" data-rf-refresh>重试</button>'):''}</div></div>`;
  const d=st.data,b=curBox();
  const tabs=d.boxes.length>1?`<div class="rf-tabs">${d.boxes.map(x=>`<button type="button" data-rf-box="${esc(x.id)}" aria-pressed="${x.id===st.box}">${esc(x.name)}<small>${x.size-x.sold}/${x.size}</small></button>`).join('')}</div>`:'';
  const main=d.pool?poolMain(d):b?mtr`<section class="rf-card rf-main"><div class="rf-boxhead"><h3>${esc(b.name)} <small>每张 ${m(b.price)} · 还剩 ${leftOf(b)} / ${b.size} 张</small></h3></div>${tabs}
    <div class="rf-grid"><ul class="rf-prizes">${prizeList(b)}</ul><div class="rf-wallbox">${wall(b)}</div></div>${st.msg?`<p class="rf-msg">${esc(mtr(st.msg))}</p>`:''}${dock(b)}</section>`
   :mtr`<section class="rf-card rf-main"><h3>抽签箱</h3><p class="rf-empty">现在没有开放的箱子，管理员开放后这里会出现。</p></section>`;
  return mtr`<div class="rf-page"><div class="rf-head"><div><h1>抽奖</h1><p>MASS 出勤送免费抽奖券，先用券，没券花⟦coin⟧。奖品都是实物，抽到后管理员在游戏里发给你。</p></div>
   <div class="rf-wallet"><span>抽奖券 <b>${d.tickets}</b></span><span>⟦coin⟧ <b>${m(d.coin)}</b></span></div><button type="button" class="rf-refresh" data-rf-refresh>${st.loading?mtr('读取中…'):mtr('刷新')}</button></div>
   ${bigCard(d)}${main}<div class="rf-side">${bag(d)}${d.pool?poolFeed(d):feed(d)}</div>${st.result?stage():''}${st.confirm?confirmBox():''}</div>`;
 }
 function confirmBox(){
  const c=st.confirm;
  return mtr`<div class="rf-modal" role="dialog" aria-modal="true" aria-label="确认花费⟦coin⟧"><div class="rf-confirm"><h3>要花⟦coin⟧${c.pool?mtr('抽奖'):mtr('撕签')}，确认吗？</h3>
   <p>本次${c.pool?mtr('抽'):mtr('撕')} <b>${c.n}</b> ${c.pool?mtr('次'):mtr('张')}：${c.free?mtr`<b>${c.free}</b> ${c.pool?mtr('次'):mtr('张')}用免费券，`:''}另外 <b>${c.n-c.free}</b> ${c.pool?mtr('次'):mtr('张')}每${c.pool?mtr('次'):mtr('张')} ${m(c.price)}，共花 <b class="rf-pay">${m(c.coin)}</b> ⟦coin⟧。</p>
   <p class="rf-hint">撕完你还剩 ${m(c.left)} ⟦coin⟧。撕开后不能退回。</p>
   <div class="rf-confirm-btns"><button type="button" data-rf-cancel>取消</button><button type="button" class="rf-go" data-rf-ok autofocus>${c.pool?mtr('确认抽奖'):mtr('确认撕签')}</button></div></div></div>`;
 }
 // 翻牌：先把结果算好(服务器已决定)，点一张翻一张；中大奖有撒花
 function stage(){
  const r=st.result;
  return mtr`<div class="rf-stage" data-rf-stage><p class="rf-banner">${esc(r.banner)}</p><div class="rf-cards">${r.results.map((x,i)=>mtr`<button type="button" class="rf-card3 ${x.key==='P'?'':'is-big'}${r.open.has(i)?' is-open':''}" data-rf-flip="${i}" data-k="${x.key}"><div class="rf-in"><div class="rf-face rf-front">第 ${x.no} 号<small>${x.free?mtr('券'):''}撕开</small></div><div class="rf-face rf-back"><strong>${tierChar(x.tier)||tag(x.key)}</strong>${x.tier?`<em class="rf-tier">${esc(x.tier)}</em>`:''}${icon(x.img,128)}<span>${x.kind==='siphon'?mtr('虹吸 +')+Number(x.energy||0).toLocaleString(lang):esc(x.name)+prizeQty(x)}</span>${x.item?`<small>${x.item.reason==='favourite'?mtr('你的常用装备'):mtr('通用推荐')} · ${m(x.item.price)}</small>`:''}</div></div></button>`).join('')}</div>
   ${r.note?`<p class="rf-bignews">${esc(r.note)}</p>`:''}${r.big?`<p class="rf-bignews">${r.big.mine?mtr('🎉 特等奖开奖：')+esc(r.big.name)+mtr(' 是你的！'):mtr('公会大奖开奖了，这轮不是你，下一轮继续。')}</p>`:''}
   <div class="rf-stagebtns"><button type="button" class="rf-go" data-rf-close>收下</button></div></div>`;
 }
 function paint(){
  const v=view();if(!v||route()!=='raffle')return;
  const keep=v.querySelector('.rf-wallbox')?.scrollTop||0,top=window.scrollY;
  v.innerHTML=page();
  const w=v.querySelector('.rf-wallbox');if(w)w.scrollTop=keep;
  fit();
  window.scrollTo(0,top);
 }
 // 电脑版整页一屏：按签墙框剩下的宽高，挑一个列数让所有签刚好放满(格子尽量方)；放不下(太矮)才退回可滚动
 function fit(){
  const box=view()?.querySelector('.rf-wallbox'),w=box?.querySelector('.rf-wall');if(!w)return;
  w.classList.remove('is-scroll','is-tiny');box.classList.remove('is-scroll');
  if(!desktop.matches){w.style.removeProperty('--c');w.style.removeProperty('--ch');return}
  const n=w.children.length,gap=6,W=box.clientWidth-12,H=box.clientHeight-12;let best=null;
  if(n&&W>0&&H>0)for(let c=1;c<=n;c++){const rows=Math.ceil(n/c),cw=(W-(c-1)*gap)/c,ch=(H-(rows-1)*gap)/rows,s=Math.min(cw*1.25,ch);if(!best||s>best.s)best={c,rows,cw,ch,s}}
  if(!best||best.s<18){w.style.setProperty('--c',Math.max(6,Math.floor(W/60)));w.style.setProperty('--ch','64px');w.classList.add('is-scroll');box.classList.add('is-scroll');return}
  w.classList.toggle('is-tiny',best.cw<34);
  w.style.setProperty('--c',best.c);w.style.setProperty('--ch',Math.floor(Math.min(best.ch,best.cw*1.3))+'px');
 }
 addEventListener('resize',()=>{clearTimeout(fit.t);fit.t=setTimeout(fit,80)});
 function pick(n){
  const b=curBox();if(!b)return;
  const pool=[];for(let i=1;i<=b.size;i++)if(!b.wall[i]&&!st.sel.has(i))pool.push(i);
  const free=Math.max(0,canTake(b)-st.sel.size);
  for(let k=0;k<Math.min(n,free)&&pool.length;k++){const j=crypto.getRandomValues(new Uint32Array(1))[0]%pool.length;st.sel.add(pool.splice(j,1)[0])}
  st.msg='';paint();
 }
 // 要花⟦coin⟧的撕签必须先确认；全用免费券撕不用确认
 async function go(sure){
  const b=curBox();if(!b||!st.sel.size||st.busy)return;
  const k=costOf(b,st.sel.size);
  if(k.coin>0&&sure!==true){st.confirm={n:st.sel.size,free:k.free,coin:k.coin,left:st.data.coin-k.coin,price:b.price};paint();return}
  st.confirm=null;st.busy=true;st.msg='';paint();
  try{
   const numbers=[...st.sel].sort((a,c)=>a-c);
   const r=await siteApi('raffle-draw',{box:b.id,numbers});
   st.sel.clear();
   const rare=r.results.filter(x=>x.key!=='P'),gearWon=r.results.filter(x=>x.item).length;
   st.result={...r,open:new Set(),banner:'撕开中…',note:gearWon?'抽中的装备已推送给补装管理，等管理员在游戏里发放。':''};
   st.busy=false;paint();load(true);
   // 不用再点：一张一张自动翻开(没有“减少动态效果”偏好时带间隔)
   r.results.forEach((_,i)=>setTimeout(()=>flip(i),reduce()?0:450+i*380));
  }catch(e){st.busy=false;st.msg=e&&e.message&&e.message!=='offline'?e.message:'撕签没成功，请稍后再试。';await load(true)}
 }
 async function claim(){
  if(st.busy)return;st.busy=true;paint();
  try{const r=await siteApi('raffle-claim',{});if(typeof toast==='function')toast(mtr('已申请领取 ')+r.bottles+mtr(' 瓶药水，等管理员发放'));st.busy=false;await load(true)}
  catch(e){st.busy=false;st.msg=e&&e.message&&e.message!=='offline'?e.message:'申请没成功，请稍后再试。';paint()}
 }
 function flip(i){
  const r=st.result;if(!r||r.open.has(i))return;r.open.add(i);
  const x=r.results[i],card=view().querySelector(`[data-rf-flip="${i}"]`);if(card)card.classList.add('is-open');
  if(x.key!=='P'){const banner=view().querySelector('.rf-banner');if(banner)banner.textContent=mtr('中奖！')+x.name;if(!reduce())burst(x.key)}
 }
 function burst(k){
  const colors={A:'#f0b400',B:'#c8242c',C:'#7a4ce0',D:'#1d7fd6'};
  for(let i=0;i<60;i++){const s=document.createElement('i');s.className='rf-spark';s.style.cssText=`left:${Math.random()*100}vw;background:${i%3?colors[k]||'#f0b400':'#f0b400'};animation-delay:${Math.random()*500|0}ms`;document.body.append(s);setTimeout(()=>s.remove(),2600)}
 }

 document.addEventListener('click',e=>{
  if(route()!=='raffle')return;
  const q=s=>e.target.closest(s);
  if(q('[data-rf-refresh]')){load();return}
  const flipEl=q('[data-rf-flip]');if(flipEl){flip(Number(flipEl.dataset.rfFlip));return}
  if(q('[data-rf-all]')){st.result.results.forEach((_,i)=>setTimeout(()=>flip(i),reduce()?0:i*320));return}
  if(q('[data-rf-ok]')){st.confirm&&st.confirm.pool?goPool(true):go(true);return}
  if(q('[data-rf-cancel]')||e.target.matches('.rf-modal')){st.confirm=null;paint();return}
  if(q('[data-rf-close]')){st.result=null;paint();return}
  if(e.target.matches('[data-rf-stage]')&&st.result&&st.result.open.size>=st.result.results.length){st.result=null;paint();return}      // 都翻完了，点空白处也能收下
  if(!st.data)return;
  const pno=q('[data-rf-pno]');
  if(pno&&st.data&&st.data.pool){const n=Number(pno.dataset.rfPno);
   if(st.sel.has(n)){goPool();return}
   if(st.sel.size<poolTake(st.data))st.sel.add(n);else st.msg=poolTake(st.data)?'这次最多只能再选这么多：受每次上限、券和⟦coin⟧限制。':'你现在没有券，⟦coin⟧也不够抽一张。';paint();return}
  const pp=q('[data-rf-ppick]');
  if(pp&&!pp.disabled){const free=Math.max(0,poolTake(st.data)-st.sel.size),pool=[];for(let i=1;i<=POOL_CARDS;i++)if(!st.sel.has(i))pool.push(i);
   for(let k=0;k<Math.min(Number(pp.dataset.rfPpick),free)&&pool.length;k++){const j=crypto.getRandomValues(new Uint32Array(1))[0]%pool.length;st.sel.add(pool.splice(j,1)[0])}
   st.msg='';paint();return}
  if(q('[data-rf-pgo]')&&!q('[data-rf-pgo]').disabled){goPool();return}
  const no=q('[data-rf-no]');
  if(no){const n=Number(no.dataset.rfNo),b=curBox();
   if(st.sel.has(n)){go();return}      // 点已经选中的签 = 确认，直接撕开(不用再去点右下角)
   if(b&&st.sel.size<canTake(b))st.sel.add(n);else st.msg='这次最多只能再选这么多：受每人上限、券和⟦coin⟧限制。';paint();return}
  const p=q('[data-rf-pick]');if(p){pick(Number(p.dataset.rfPick));return}
  const bx=q('[data-rf-box]');if(bx){st.box=bx.dataset.rfBox;st.sel.clear();st.msg='';paint();return}
  if(q('[data-rf-go]')&&!q('[data-rf-go]').disabled){go();return}
  if(q('[data-rf-claim]')&&!q('[data-rf-claim]').disabled)claim();
 });

 document.addEventListener('keydown',e=>{
  if(route()!=='raffle'||!st.confirm)return;
  if(e.key==='Escape'){st.confirm=null;paint()}
  else if(e.key==='Enter'){e.preventDefault();st.confirm.pool?goPool(true):go(true)}
 });
 const navIcon='<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="8" width="18" height="12" rx="1"/><path d="M12 8v12M3 12h18M12 8c-2-4-6-4-6-1.5S10 8 12 8zM12 8c2-4 6-4 6-1.5S14 8 12 8z"/></svg>';
 // 手机底栏已经排满 6 个入口，再加一个会折成两行：手机端不放底栏入口，改在首页顶上放一张“抽奖”卡片
 function probe(){
  if(st.shown!==null||st.probing||!(typeof s!=='undefined'&&s.logged))return;
  st.probing=true;siteApi('raffle').then(d=>{st.shown=!!(d.pool||(d.boxes&&d.boxes.length))}).catch(()=>{st.shown=false}).finally(()=>{st.probing=false;addNav()})
 }
 function homeCard(){
  const v=view();if(!v||route()!=='home'||desktop.matches||!(typeof s!=='undefined'&&s.logged)||!st.shown)return;
  if(v.querySelector('[data-rf-home]'))return;
  const a=document.createElement('a');a.href='#raffle';a.dataset.rfHome='1';a.className='rf-homelink';
  a.innerHTML=mtr('<b>抽奖</b><span>MASS 出勤送免费券，抽装备、虹吸，概率公开</span><i>→</i>');
  v.prepend(a);
 }
 function addNav(){
  const nav=document.getElementById('nav');if(!nav||nav.hidden)return;
  let a=nav.querySelector('[data-rf-nav]');
  probe();
  if(!st.shown&&route()!=='raffle'){a?.remove();return}
  if(!desktop.matches){a?.remove();homeCard();return}
  if(!a){a=document.createElement('a');a.href='#raffle';a.dataset.rfNav='1';a.innerHTML=mtr`<i>${navIcon}</i><span>抽奖</span>`;
   const after=nav.querySelector('a[href="#award"]')||nav.querySelector('a[href="#regear"]')||nav.querySelector('a[href="#battles"]');after?after.after(a):nav.appendChild(a);dispatchEvent(new Event('resize'))}
  const active=route()==='raffle';
  if(a.classList.contains('active')!==active){a.classList.toggle('active',active);if(active)nav.querySelectorAll('a.active').forEach(x=>{if(x!==a)x.classList.remove('active')});dispatchEvent(new Event('resize'))}
 }
 const prev=render;
 render=()=>{prev();
  if(typeof s!=='undefined'&&s.logged&&route()==='raffle'){paint();addNav();if(!st.data&&!st.loading)load();else if(st.data&&Date.now()-st.loadedAt>20000&&!st.loading&&!st.busy&&!st.result)load(true)}else addNav()};
 addEventListener('hashchange',()=>setTimeout(addNav,0));
 desktop.addEventListener?.('change',addNav);
 const nav=document.getElementById('nav');if(nav)new MutationObserver(addNav).observe(nav,{childList:true});
 setInterval(()=>{if(route()==='raffle'&&st.data&&!st.loading&&!st.busy&&!st.result&&!document.hidden)load(true)},20000);
 setTimeout(()=>{addNav();if(route()==='raffle')render()},900);
})();

/* 拍卖页 */
// 拍卖页：英式竞拍，出价冻结⟦coin⟧，成交的 coin 销毁。接口 /api/auction、auction-bid、auction-image。
// 所有判定(最低出价、余额、延时、结算)都在服务器，这里只负责展示、倒计时和提交。
// 电脑端(≥1024px)是“大厅”布局：左边拍卖列表，右边选中拍品的大图、出价和出价记录；手机端保持原来的卡片列表。
(()=>{
 if(!window.GUILDKIT_CLOUD_MODE)return;
 const view=()=>document.getElementById('view');
 const route=()=>location.hash.slice(1).split('?')[0]||'home';
 const esc=v=>String(v??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
 const m=n=>(Math.round(Number(n||0))/1000000).toLocaleString(lang,{maximumFractionDigits:3})+'m';
 const icon=(img,size=128)=>img?`<img src="https://render.albiononline.com/v1/item/${encodeURIComponent(img)}.png?size=${size}" alt="" loading="lazy" onerror="this.style.visibility='hidden'">`:'<span class="rf-noimg"></span>';
 const desktop=matchMedia('(min-width:1024px)');
 const st={data:null,loading:false,error:'',loadedAt:0,skew:0,busy:'',msg:{},confirm:null,light:null,sel:'',gal:{}};
 const nowSec=()=>Date.now()/1000+st.skew;
 const left=ends=>{let s=Math.max(0,Math.round(ends-nowSec()));if(s>=86400)return Math.floor(s/86400)+mtr('天')+Math.floor(s%86400/3600)+mtr('小时');const h=Math.floor(s/3600),mi=Math.floor(s%3600/60);s%=60;return h?`${h}:${String(mi).padStart(2,'0')}:${String(s).padStart(2,'0')}`:`${mi}:${String(s).padStart(2,'0')}`};
 const clock=ts=>new Date(ts*1000).toLocaleString(lang,{timeZone:'Asia/Shanghai',month:'numeric',day:'numeric',hour:'2-digit',minute:'2-digit',hour12:false});
 const typing=()=>document.activeElement&&document.activeElement.matches&&document.activeElement.matches('[data-au-amount]');

 async function load(silent){
  if(st.loading)return;st.loading=true;if(!silent)st.error='';
  try{st.data=await siteApi('auction');st.loadedAt=Date.now();st.skew=st.data.now-Date.now()/1000}
  catch(e){if(!silent||!st.data)st.error=e&&e.message&&e.message!=='offline'?e.message:'读取失败，请稍后再试。'}
  st.loading=false;if(!silent||!typing())paint();
 }
 const pics={},asked={};
 function pic(id){if(pics[id])return pics[id];if(!asked[id]){asked[id]=1;siteApi('auction-image?id='+encodeURIComponent(id)).then(r=>{pics[id]=r.data;if(!typing())paint()}).catch(()=>{asked[id]=0})}return ''}
 const allAuctions=()=>st.data?[...st.data.auctions,...st.data.recent,...st.data.mine]:[];
 function lightbox(){
  const a=allAuctions().find(x=>x.id===st.light.id);if(!a||!a.images.length){st.light=null;return ''}
  const i=Math.min(st.light.i,a.images.length-1),src=pic(a.images[i]);
  return mtr`<div class="rf-modal au-light" role="dialog" aria-modal="true" aria-label="查看图片" data-au-close><div class="au-lightbox"><button type="button" class="au-x" data-au-close aria-label="关闭">×</button>${src?`<img src="${src}" alt="${esc(a.name)}">`:mtr('<p class="rf-hint">图片加载中…</p>')}<div class="au-lnav"><button type="button" data-au-prev ${i?'':'disabled'}>‹</button><span>${esc(a.name)} · ${i+1}/${a.images.length}</span><button type="button" data-au-next ${i<a.images.length-1?'':'disabled'}>›</button></div></div></div>`;
 }
 function confirmBox(){
  const c=st.confirm;
  return mtr`<div class="rf-modal" role="dialog" aria-modal="true" aria-label="确认出价"><div class="rf-confirm"><h3>确认出价？</h3>
   <p>「${esc(c.name)}」出价 <b class="rf-pay">${m(c.amount)}</b>。这笔 coin 会<b>立刻冻结</b>，被别人超过自动解冻；到点你还是最高价就<b>成交扣款并销毁，不能退</b>。</p>
   <p class="rf-hint">出价后你的可用 coin 剩 ${m(c.left)}。</p><div class="rf-confirm-btns"><button type="button" data-au-cancel>取消</button><button type="button" class="rf-go" data-au-ok autofocus>确认出价</button></div></div></div>`;
 }
 const head=d=>mtr`<div class="rf-head"><div><h1>拍卖</h1><p>用⟦coin⟧竞拍公会的好东西。出价会冻结 coin，被超过自动解冻；成交的 coin 直接销毁，不退回。</p></div>
   <div class="rf-wallet"><span>可用 coin <b>${m(d.available)}</b></span><span>冻结中 <b>${m(d.held)}</b></span></div><button type="button" class="rf-refresh" data-au-refresh>${st.loading?mtr('读取中…'):mtr('刷新')}</button></div>`;

 // ---------- 手机端：原来的卡片列表(不变) ----------
 const histOld=a=>a.history&&a.history.length?mtr`<details class="au-hist" open><summary>最近 ${a.history.length} 次出价（实名公开）</summary><ul>${a.history.map(h=>`<li${h.me?' class="is-me"':''}><span>${esc(clock(h.at))}</span><b>${esc(h.who)}${h.me?mtr('（我）'):''}</b><em>${m(h.amount)}</em></li>`).join('')}</ul></details>`:mtr('<p class="rf-hint">还没有人出价</p>');
 function photoOld(a){
  if(!a.images||!a.images.length)return `<div class="au-img">${icon(a.img)}</div>`;
  const src=pic(a.images[0]);
  return mtr`<div class="au-img au-photo" data-au-light="${esc(a.id)}" title="点击看大图">${src?`<img src="${src}" alt="">`:'<span class="rf-noimg"></span>'}${a.images.length>1?mtr`<small>${a.images.length} 张</small>`:''}</div>`;
 }
 function cardOld(a){
  const ended=a.ends<=nowSec();
  return mtr`<article class="rf-card au-card${a.mine?' is-lead':''}" data-au-id="${esc(a.id)}">${photoOld(a)}<div class="au-body"><h3>${esc(a.name)}</h3>${a.note?`<p class="rf-hint">${esc(a.note)}</p>`:''}
   <p class="au-price"><small>${a.bids?mtr('当前最高价'):mtr('起拍价')}</small><b>${m(a.price)}</b>${a.mine?mtr('<em class="au-lead">你领先中</em>'):a.top_name?mtr`<small>${esc(a.top_name)} 领先</small>`:''}</p>
   <p class="rf-hint">剩余 <b data-au-end="${a.ends}">${ended?mtr('结算中…'):left(a.ends)}</b> · 结束于 ${esc(clock(a.ends))}${a.extend?mtr` · 最后 ${a.extend/60} 分钟有人出价会自动延时`:''} · 加价幅度 ${m(a.step)} · ${a.bids} 次出价</p>
   ${a.mine?mtr`<p class="rf-hint">你的 ${m(a.price)} 已冻结，被超过会自动解冻；到点还领先就成交扣款。</p>`
    :mtr`<div class="au-bid"><input type="number" data-au-amount min="${a.least/1e6}" step="any" value="${a.least/1e6}" aria-label="出价(m)"><span>m</span><button type="button" data-au-up="${esc(a.id)}" title="加一个加价幅度">＋${m(a.step)}</button><button type="button" class="rf-go" data-au-bid="${esc(a.id)}" ${st.busy||ended?'disabled':''}>${st.busy===a.id?mtr('出价中…'):mtr('出价')}</button></div>`}
   ${st.msg[a.id]?`<p class="rf-msg">${esc(mtr(st.msg[a.id]))}</p>`:''}${histOld(a)}</div></article>`;
 }
 function pageMobile(d){
  const wins=d.mine.length?mtr`<section class="rf-card"><h3>我拍到的</h3><ul class="rf-awards">${d.mine.map(a=>`<li>${icon(a.img,32)}<span>${esc(a.name)} · ${m(a.final_price)}</span><em class="rf-st is-${a.delivered?'done':'pending'}">${a.delivered?mtr('已发放'):mtr('待管理员发放')}</em></li>`).join('')}</ul></section>`:'';
  const recent=mtr`<section class="rf-card"><h3>最近成交</h3><ul class="rf-feed">${d.recent.map(a=>`<li><span>${esc(a.name)} · ${a.status==='sold'?esc(a.top_name)+mtr(' 以 ')+m(a.final_price)+mtr(' 拍得'):mtr('流拍')}</span>${histOld(a)}</li>`).join('')||mtr('<li class="rf-empty">还没有成交记录</li>')}</ul></section>`;
  return `<div class="rf-page rf-flow">${head(d)}<div class="au-list">${d.auctions.length?d.auctions.map(cardOld).join(''):mtr('<section class="rf-card"><p class="rf-empty">现在没有进行中的拍卖，管理员上架后这里会出现。</p></section>')}</div><div class="rf-side">${wins}${recent}</div>${st.confirm?confirmBox():''}${st.light?lightbox():''}</div>`;
 }

 // ---------- 电脑端：大厅，左边列表右边详情 ----------
 const live=()=>st.data.auctions;
 const byEnd=()=>live().slice().sort((x,y)=>x.ends-y.ends);
 const cur=()=>live().find(x=>x.id===st.sel)||byEnd()[0]||null;
 const hist=(a,n)=>a.history&&a.history.length?`<ul class="auD-hl">${a.history.slice(0,n||10).map(h=>`<li${h.me?' class="is-me"':''}><span>${esc(clock(h.at))}</span><b>${esc(h.who)}${h.me?mtr('（我）'):''}</b><em>${m(h.amount)}</em></li>`).join('')}</ul>`:mtr('<p class="auD-none">还没有人出价</p>');
 function gallery(a){
  const imgs=a.images||[];
  if(!imgs.length)return `<div class="auD-gal"><div class="auD-main is-icon">${icon(a.img,256)}</div></div>`;
  const i=Math.min(st.gal[a.id]||0,imgs.length-1),src=pic(imgs[i]);
  return mtr`<div class="auD-gal"><div class="auD-main" data-au-light="${esc(a.id)}" data-i="${i}" title="点击看大图">${src?`<img src="${src}" alt="">`:'<span class="rf-noimg"></span>'}</div>${imgs.length>1?`<div class="auD-thumbs">${imgs.map((id,k)=>{const s2=pic(id);return `<button type="button" class="${k===i?'is-on':''}" data-au-gal="${esc(a.id)}" data-i="${k}">${s2?`<img src="${s2}" alt="">`:''}</button>`}).join('')}</div>`:''}</div>`;
 }
 function thumb(a){
  const imgs=a.images||[],src=imgs.length?pic(imgs[0]):'';
  return src?`<img src="${src}" alt="">`:imgs.length?'<span class="rf-noimg"></span>':icon(a.img,96);
 }
 function bidBox(a){
  const ended=a.ends<=nowSec();
  if(a.mine)return mtr`<div class="auD-bidbox is-lead"><b>你正在领先</b><p>你的 ${m(a.price)} 已冻结，被超过会自动解冻；到点还领先就成交扣款。</p></div>`;
  const q=[a.least,a.least+a.step*2,a.least+a.step*5];
  return mtr`<div class="auD-bidbox"><div class="au-bid"><input type="number" data-au-amount min="${a.least/1e6}" step="any" value="${a.least/1e6}" aria-label="出价(m)"><span>m</span><button type="button" class="rf-go" data-au-bid="${esc(a.id)}" ${st.busy||ended?'disabled':''}>${st.busy===a.id?mtr('出价中…'):mtr('出价')}</button></div>
   <div class="auD-quick">${q.map((v,i)=>`<button type="button" data-au-set="${v}">${i?'+'+(i===1?'2':'5')+mtr(' 档 '):mtr('最低 ')}${m(v)}</button>`).join('')}</div>
   <p class="auD-hint">加价幅度 ${m(a.step)}${a.extend?mtr` · 最后 ${a.extend/60} 分钟有人出价自动延时`:''}。出价会冻结 coin，被超过自动解冻。</p>${st.msg[a.id]?`<p class="rf-msg">${esc(mtr(st.msg[a.id]))}</p>`:''}</div>`;
 }
 const priceLine=a=>`<div class="auD-price"><small>${a.bids?mtr('当前最高价'):mtr('起拍价')}</small><b>${m(a.price)}</b>${a.mine?mtr('<em class="auD-lead">你领先中</em>'):a.top_name?mtr`<small>${esc(a.top_name)} 领先</small>`:''}</div>`;
 const timeLine=a=>mtr`<div class="auD-time"><small>剩余</small><b data-au-end="${a.ends}">${a.ends<=nowSec()?mtr('结算中…'):left(a.ends)}</b><small>结束于 ${esc(clock(a.ends))} · ${a.bids} 次出价</small></div>`;
 function bottom(d){
  const wins=d.mine.length?mtr`<section class="auD-card"><h4>我拍到的</h4><ul class="auD-wins">${d.mine.map(a=>`<li><i>${thumb(a)}</i><span>${esc(a.name)} · ${m(a.final_price)}</span><em class="rf-st is-${a.delivered?'done':'pending'}">${a.delivered?mtr('已发放'):mtr('待管理员发放')}</em></li>`).join('')}</ul></section>`:'';
  const recent=mtr`<section class="auD-card"><h4>最近成交</h4><ul class="auD-wins">${d.recent.map(a=>`<li><i>${thumb(a)}</i><span>${esc(a.name)} · ${a.status==='sold'?esc(a.top_name)+mtr(' 以 ')+m(a.final_price)+mtr(' 拍得'):mtr('流拍')}</span></li>`).join('')||mtr('<li class="auD-none">还没有成交记录</li>')}</ul></section>`;
  return `<div class="auD-bottom">${wins}${recent}</div>`;
 }
 function pageDesktop(d){
  const a=cur();
  const body=a?mtr`<div class="auD"><aside class="auD-list"><h4>进行中 <small>${live().length} 场拍卖</small></h4>${byEnd().map(x=>`<button type="button" class="auD-row${x.id===a.id?' is-on':''}${x.mine?' is-lead':''}" data-au-pick="${esc(x.id)}"><i>${thumb(x)}</i><div><b>${esc(x.name)}</b><span>${m(x.price)}${x.mine?mtr(' · 你领先'):x.top_name?' · '+esc(x.top_name):''}</span></div><em data-au-end="${x.ends}">${left(x.ends)}</em></button>`).join('')}</aside>
   <section class="auD-detail"><div class="auD-top">${gallery(a)}<div class="auD-info"><h2>${esc(a.name)}</h2>${a.note?`<p class="auD-note">${esc(a.note)}</p>`:''}${priceLine(a)}${timeLine(a)}${bidBox(a)}</div></div>
    <div class="auD-hist"><h4>出价记录 <small>最近 ${Math.min(10,(a.history||[]).length)} 次，实名公开</small></h4>${hist(a)}</div></section></div>`
   :mtr('<section class="auD-card"><p class="auD-none">现在没有进行中的拍卖，管理员上架后这里会出现。</p></section>');
  return `<div class="rf-page rf-flow auD-page">${head(d)}${body}${bottom(d)}${st.confirm?confirmBox():''}${st.light?lightbox():''}</div>`;
 }
 function page(){
  if(!st.data)return mtr`<div class="rf-page rf-flow"><div class="rf-head"><div><h1>拍卖</h1><p>${st.error?esc(mtr(st.error)):mtr('正在读取…')}</p></div>${st.error?mtr('<button type="button" class="rf-refresh" data-au-refresh>重试</button>'):''}</div></div>`;
  return desktop.matches?pageDesktop(st.data):pageMobile(st.data);
 }
 function paint(){
  const v=view();if(!v||route()!=='auction')return;
  const top=window.scrollY;v.innerHTML=page();window.scrollTo(0,top);
 }
 async function bid(){
  const c=st.confirm;if(!c||st.busy)return;
  st.busy=c.id;st.confirm=null;st.msg={};paint();
  try{const r=await siteApi('auction-bid',{id:c.id,amount:c.amount});st.busy='';if(typeof toast==='function')toast(r.extended?mtr('出价成功，拍卖已自动延时'):mtr('出价成功，你现在领先'));await load(true)}
  catch(e){st.busy='';st.msg[c.id]=e&&e.message&&e.message!=='offline'?e.message:mtr('出价没成功，请稍后再试。');await load(true)}
 }
 setInterval(()=>{if(route()!=='auction'||!st.data)return;document.querySelectorAll('[data-au-end]').forEach(el=>{const e=Number(el.dataset.auEnd);el.textContent=e<=nowSec()?mtr('结算中…'):left(e)});
  if(st.data.auctions.some(a=>a.ends<=nowSec())&&Date.now()-st.loadedAt>3000&&!st.loading)load(true)},1000);
 document.addEventListener('click',e=>{
  if(route()!=='auction')return;const q=s=>e.target.closest(s);
  if(q('[data-au-refresh]')){load();return}
  const lg=q('[data-au-light]');if(lg){st.light={id:lg.dataset.auLight,i:Number(lg.dataset.i)||0};paint();return}
  if(q('[data-au-prev]')){if(st.light.i>0)st.light.i--;paint();return}
  if(q('[data-au-next]')){st.light.i++;paint();return}
  if(st.light&&(q('[data-au-close]')&&(e.target.closest('.au-x')||e.target.matches('.au-light')))){st.light=null;paint();return}
  if(q('[data-au-ok]')){bid();return}
  if(q('[data-au-cancel]')||e.target.matches('.rf-modal')){st.confirm=null;paint();return}
  const gl=q('[data-au-gal]');if(gl){st.gal[gl.dataset.auGal]=Number(gl.dataset.i)||0;paint();return}
  const pk=q('[data-au-pick]');if(pk){st.sel=pk.dataset.auPick;paint();return}
  const sv=q('[data-au-set]');if(sv){const inp=sv.closest('.auD-bidbox').querySelector('input');inp.value=Math.round(Number(sv.dataset.auSet))/1e6;return}
  const up=q('[data-au-up]');if(up){const a=st.data.auctions.find(x=>x.id===up.dataset.auUp),inp=up.closest('.au-bid').querySelector('input');inp.value=Math.round((parseFloat(inp.value||a.least/1e6)*1e6+a.step))/1e6;return}
  const b=q('[data-au-bid]');if(b&&!b.disabled){
   const a=st.data.auctions.find(x=>x.id===b.dataset.auBid),amount=Math.round(parseFloat(b.closest('.au-bid').querySelector('input').value)*1e6);
   if(!a||!amount){return}
   if(amount<a.least){st.msg={[a.id]:'出价太低：现在至少要出 '+m(a.least)+'。'};paint();return}
   if(amount>st.data.available){st.msg={[a.id]:'可用⟦coin⟧不够：你可用 '+m(st.data.available)+'。'};paint();return}
   st.msg={};st.confirm={id:a.id,name:a.name,amount,left:st.data.available-amount};paint()}
 });
 document.addEventListener('keydown',e=>{
  if(route()!=='auction')return;
  if(st.light&&e.key==='Escape'){st.light=null;paint();return}
  if(!st.confirm)return;
  if(e.key==='Escape'){st.confirm=null;paint()}else if(e.key==='Enter'){e.preventDefault();bid()}
 });
 const navIcon='<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M14 4l6 6M4 20l9-9M11 7l6 6M9 9l6-6 6 6-6 6zM3 21h8"/></svg>';
 function homeCard(){
  const v=view();if(!v||route()!=='home'||desktop.matches||!(typeof s!=='undefined'&&s.logged))return;
  if(v.querySelector('[data-au-home]'))return;
  const a=document.createElement('a');a.href='#auction';a.dataset.auHome='1';a.className='rf-homelink';
  a.innerHTML=mtr('<b>拍卖</b><span>用⟦coin⟧竞拍公会的好东西</span><i>→</i>');v.prepend(a);
 }
 function addNav(){
  const nav=document.getElementById('nav');if(!nav||nav.hidden)return;
  let a=nav.querySelector('[data-au-nav]');
  if(!desktop.matches){a?.remove();homeCard();return}
  if(!a){a=document.createElement('a');a.href='#auction';a.dataset.auNav='1';a.innerHTML=mtr`<i>${navIcon}</i><span>拍卖</span>`;
   const after=nav.querySelector('[data-rf-nav]')||nav.querySelector('a[href="#award"]')||nav.querySelector('a[href="#regear"]');after?after.after(a):nav.appendChild(a);dispatchEvent(new Event('resize'))}
  const active=route()==='auction';
  if(a.classList.contains('active')!==active){a.classList.toggle('active',active);if(active)nav.querySelectorAll('a.active').forEach(x=>{if(x!==a)x.classList.remove('active')});dispatchEvent(new Event('resize'))}
 }
 const prev=render;
 render=()=>{prev();
  if(typeof s!=='undefined'&&s.logged&&route()==='auction'){paint();addNav();if(!st.data&&!st.loading)load();else if(st.data&&Date.now()-st.loadedAt>5000&&!st.loading&&!st.busy&&!st.confirm)load(true)}else addNav()};
 addEventListener('hashchange',()=>setTimeout(addNav,0));
 desktop.addEventListener?.('change',()=>{addNav();paint()});
 const nav=document.getElementById('nav');if(nav)new MutationObserver(addNav).observe(nav,{childList:true});
 setInterval(()=>{if(route()==='auction'&&st.data&&!st.loading&&!st.busy&&!st.confirm&&!document.hidden&&!typing())load(true)},5000);
 setTimeout(()=>{addNav();if(route()==='auction')render()},900);
})();

/* 拆卡页 */
// 拆卡（取代盲盒）：只有五连抽。MASS 出勤送券，1 张券 = 1 次五连；券用完花⟦coin⟧（一次五连的价格由服务器给，默认 2m）。每次五连必出 1 张限量卡（池里还有时）。

// 接口 /api/cards、cards-draw、card-detail。扣券、扣 coin、出哪张卡全在服务器一个事务里定好；这里只负责展示。旧的 #blindbox 地址跳到这里。
(()=>{
 if(!window.GUILDKIT_CLOUD_MODE)return;
 const V='cards-83';
 const view=()=>document.getElementById('view');
 const route=()=>location.hash.slice(1).split('?')[0]||'home';
 const esc=v=>String(v??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
 const m=n=>(Math.round(Number(n||0))/1000000).toLocaleString(typeof lang==='string'?lang:'zh-CN',{maximumFractionDigits:3})+'m';
 const desktop=matchMedia('(min-width:1024px)');
 const T=(...a)=>typeof tr==='function'?tr(...a):a[0];     // 简,繁,英,泰,韩,越
 const TT=c=>window.GUILDKIT_FACES?.title?window.GUILDKIT_FACES.title(c):c.title;     // 卡名按语言拼
 const RAR={N:['普通','普通','Common','ธรรมดา','일반','Thường'],R:['稀有','稀有','Rare','หายาก','레어','Hiếm'],E:['史诗','史詩','Epic','เอพิค','에픽','Sử thi'],X:['传说','傳說','Legend','ตำนาน','레전드','Huyền thoại'],L:['限量','限量','Limited','ลิมิเต็ด','한정','Giới hạn']};
 const bj=t=>{if(!t)return '';const d=new Date(Number(t)*1000+8*3600e3),p=n=>String(n).padStart(2,'0');return `${d.getUTCFullYear()}-${p(d.getUTCMonth()+1)}-${p(d.getUTCDate())} ${p(d.getUTCHours())}:${p(d.getUTCMinutes())}`};
 
 const GROUP=c=>{const k=c.kind,d=c.data||{};if(k==='limited')return 'limited';if(k==='idstyle')return 'id';if(k.startsWith('kill_')||k==='hunter'||(k==='first'&&d.what==='kill'))return 'kill';
  if(['battle','best','first'].includes(k))return 'battle';if(['elder','weapon_rank','weapon_kill','war_mount'].includes(k))return 'weapon';if(k==='signature')return 'sign';return 'att'};
 const SUB=c=>{const d=c.data||{};if(c.kind==='limited')return 'lim_'+String(d.edition||'').split(':')[0];if(c.kind==='first')return d.what==='kill'?'first_kill':'first_battle';return c.kind};
 const SUBN={kill_high_ip:['高装击杀','高裝擊殺','High-IP kill'],kill_king:['击杀王','擊殺王','Kill king'],kill_milestone:['击杀里程碑','擊殺里程碑','Kill milestone'],kill_notable:['名人击杀','名人擊殺','Notable kill'],
  hunter:['猎手','獵手','Hunter'],first_kill:['首杀','首殺','First kill'],battle:['战报','戰報','Battle report'],best:['单场最佳','單場最佳','Best of battle'],first_battle:['首战','首戰','First battle'],
  mass:['MASS 纪念','MASS 紀念','MASS memorial'],attendance:['出勤里程碑','出勤里程碑','Attendance'],streak:['连续出勤','連續出勤','Streak'],season:['赛季卡','賽季卡','Season'],veteran:['老兵','老兵','Veteran'],
  elder:['禅师','禪師','Elder'],weapon_rank:['武器段位','武器段位','Weapon rank'],weapon_kill:['武器击杀','武器擊殺','Weapon kills'],war_mount:['战坐','戰坐','War mount'],signature:['签名','簽名','Signature'],idstyle:['个性 ID','個性 ID','Name style'],
  lim_sweapon:['S35 限定武器','S35 限定武器','S35 weapons'],lim_free_loot:['Free Loot','Free Loot','Free Loot'],lim_s25:['S25 纪念','S25 紀念','S25'],lim_killking:['月度击杀王','月度擊殺王','Monthly kill king'],
  lim_attking:['月度出勤王','月度出勤王','Monthly attendance king'],lim_voice:['语录','語錄','Quotes'],lim_battle:['经典战报','經典戰報','Classic battle'],lim_wipe:['团灭纪念','團滅紀念','Wipe'],
  lim_commander:['击杀指挥','擊殺指揮','Commander kill'],lim_count:['公会里程碑','公會里程碑','Guild milestone'],lim_xmas:['圣诞','聖誕','Christmas'],lim_cny:['新春','新春','New Year'],lim_loot:['战利品','戰利品','Loot']};
 const subName=k=>{const n=SUBN[k];return n?T(n[0],n[1],n[2],n[2],n[2],n[2]):k.replace(/^lim_/,'')};
 const st={tab:'draw',filter:'all',data:null,loading:false,error:'',busy:false,msg:'',confirm:null,detail:null,loadedAt:0,ready:false,packOpen:false,gv:null,toast:'',styleBusy:false};

 // 设计稿代码按需加载（只在进拆卡页时）
 let kit=null;
 function loadKit(){
  if(kit)return kit;
  const css=h=>new Promise(r=>{const l=document.createElement('link');l.rel='stylesheet';l.href=h+'?v='+V;l.onload=l.onerror=r;document.head.appendChild(l)});
  // 卡面脚本同时下载、按顺序执行（async=false），不再一个下完才开始下一个
  const js=h=>new Promise((r,j)=>{const s=document.createElement('script');s.src=h+'?v='+V;s.async=false;s.onload=r;s.onerror=()=>j(Error(T('卡面资源没加载出来，请刷新重试。','卡面資源沒載入，請重新整理再試。','Card files failed to load. Please refresh.','โหลดไฟล์การ์ดไม่สำเร็จ โปรดรีเฟรช','카드 파일을 불러오지 못했습니다. 새로고침하세요.','Không tải được tệp thẻ, vui lòng tải lại trang.')));document.head.appendChild(s)});
  window.GUILDKIT_NF_MS=true;      
  kit=Promise.all([css('cards/cards.css'),css('cards/tiers.css'),css('cards/pack.css'),js('cards/holo.js'),js('cards/art.js'),js('cards/faces.js'),css('cards/member-faces.css'),js('cards/member-faces.js'),css('cards/new-faces.css'),js('cards/new-faces.js'),js('cards/pack.js'),css('cards/showcase.css'),js('cards/showcase.js')])
   .then(()=>document.fonts?.load('34px Barlow','⟦guild_en⟧ IX').catch(()=>{})).then(()=>{st.ready=true;paint()}).catch(e=>{kit=null;st.error=e.message;paint()});
  return kit;
 }
 async function load(silent){
  if(st.loading)return;st.loading=true;if(!silent)st.error='';
  // 改样式期间发出的旧请求不覆盖刚选的样式
  try{const t0=Date.now(),x=await siteApi('cards');if(st.data&&st.styleAt>t0)x.style=st.data.style;st.data=x;st.loadedAt=Date.now()}catch(e){if(!silent||!st.data)st.error=e&&e.message&&e.message!=='offline'?e.message:T('读取失败，请稍后再试。','讀取失敗，請稍後再試。','Could not load. Please try again later.','โหลดไม่สำเร็จ โปรดลองใหม่ภายหลัง','불러오지 못했습니다. 잠시 후 다시 시도하세요.','Tải thất bại, vui lòng thử lại sau.')}
  st.loading=false;paint();
 }
 // ---------- 页面 ----------
 function head(){
  const d=st.data;
  return `<div class="cp-head"><div><h2>BATTLE CARDS <small>S35</small></h2><p>${T(`自己报名、按时参加 MASS，每 2 场送 1 张抽卡券，1 张券五连抽 1 次；券用完 ${m(d.price)} 五连抽一次。`,`自己報名、按時參加 MASS，每 2 場送 1 張抽卡券，1 張券五連抽 1 次；券用完 ${m(d.price)} 五連抽一次。`,`Sign up yourself and attend MASS on time: 1 pack ticket per 2 MASS. 1 ticket opens 5 cards; out of tickets, 5 cards cost ${m(d.price)}.`,`ลงชื่อเองและเข้าร่วม MASS ตรงเวลา ทุก 2 MASS รับตั๋ว 1 ใบ ตั๋ว 1 ใบเปิดได้ 5 ใบ ตั๋วหมดแล้วเปิด 5 ใบราคา ${m(d.price)}`,`직접 신청하고 MASS에 제시간에 참여하면 2회마다 카드팩 티켓 1장, 티켓 1장으로 5장을 뽑습니다. 티켓이 없으면 5장에 ${m(d.price)}.`,`Tự đăng ký và tham gia MASS đúng giờ: cứ 2 MASS nhận 1 vé; 1 vé mở 5 thẻ. Hết vé thì mở 5 thẻ giá ${m(d.price)}.`)}</p></div>
   <div class="cp-wallet"><span><small>${T('抽卡券','抽卡券','Pack tickets','ตั๋วซองการ์ด','카드팩 티켓','Vé gói thẻ')}</small><b>${d.tickets}</b>${d.mass_progress?`<em class="cp-prog">${T(`再出勤 ${d.mass_progress.need} 场 MASS 得 1 张`,`再出勤 ${d.mass_progress.need} 場 MASS 得 1 張`,`${d.mass_progress.need} more MASS for 1 ticket`,`อีก ${d.mass_progress.need} MASS ได้ 1 ตั๋ว`,`MASS ${d.mass_progress.need}회 더 참여 시 1장`,`Thêm ${d.mass_progress.need} MASS được 1 vé`)}</em>`:''}</span><span><small>${T('可用⟦coin⟧','可用⟦coin⟧','⟦coin_en⟧ available','⟦coin_en⟧ ที่ใช้ได้','사용 가능한 ⟦coin_en⟧','⟦coin_en⟧ khả dụng')}</small><b>${m(d.available)}</b></span></div></div>
   <div class="cp-tabs" role="tablist"><button role="tab" aria-selected="${st.tab==='draw'}" data-cp-tab="draw">${T('拆卡','拆卡','Open packs','เปิดซอง','카드팩 열기','Mở gói')}</button><button role="tab" aria-selected="${st.tab==='book'}" data-cp-tab="book">${T('我的卡册','我的卡冊','My collection','สมุดการ์ดของฉัน','내 카드북','Bộ sưu tập')} <small>${d.cards.length}</small></button><button role="tab" aria-selected="${st.tab==='show'}" data-cp-tab="show">${T('展示页','展示頁','Showcase','โชว์เคส','쇼케이스','Trưng bày')}</button></div>`;
 }
 function cost(n){const d=st.data,use=d.tickets>0?1:0,pay=use?0:d.price;return {use,pay,text:use?T('1 张券','1 張券','1 ticket','ตั๋ว 1 ใบ','티켓 1장','1 vé'):m(pay)}}
 function drawTab(){
  const d=st.data,one=cost(5),short=d.pool?.total<5,off=st.busy||!d.enabled||short;
  const odds=d.odds.map(o=>`<li><i class="cp-dot cp-${o.rarity}"></i>${RAR[o.rarity]?`<b class="rk">${({N:'COMMON',R:'RARE',E:'EPIC',X:'LEGEND',L:'LIMITED'})[o.rarity]}</b> ${esc(T(...RAR[o.rarity]))}`:esc(o.text)} ${o.weight}%</li>`).join('');
  const sv=(d.silver_tiers||[]).map(x=>x.label).join(' / '),svOdds=(d.silver_chance||d.silver_chance_ticket)?`<li><i class="cp-dot cp-R"></i><b class="rk">💰</b> ${T(`银币卡：付费五连 ${d.silver_chance}%、用券 ${d.silver_chance_ticket}% 出 1 张（${sv}），抽到自动存入⟦coin⟧`,`銀幣卡：付費五連 ${d.silver_chance}%、用券 ${d.silver_chance_ticket}% 出 1 張（${sv}），抽到自動存入⟦coin⟧`,`Silver card: ${d.silver_chance}% on paid packs, ${d.silver_chance_ticket}% on ticket packs (${sv}), credited to ⟦coin_en⟧`,`การ์ดเงิน: แพ็กจ่าย ${d.silver_chance}% / ตั๋ว ${d.silver_chance_ticket}% (${sv}) เข้าบัญชีอัตโนมัติ`,`실버 카드: 유료 ${d.silver_chance}%, 티켓 ${d.silver_chance_ticket}% (${sv}), 자동 지급`,`Thẻ bạc: gói trả phí ${d.silver_chance}%, vé ${d.silver_chance_ticket}% (${sv}), tự cộng vào coin`)}</li>`:'';
  const idOdds=d.id_chance?`<li><i class="cp-dot cp-L"></i><b class="rk">ID</b> ${T(`⟦coin⟧ 付费五连 ${d.id_chance}% 掉 1 张个性 ID 卡（已有的款不再掉）`,`⟦coin⟧ 付費五連 ${d.id_chance}% 掉 1 張個性 ID 卡（已有的款不再掉）`,`Paid packs: ${d.id_chance}% to drop a name-style card (no repeats)`,`แพ็กจ่ายเงิน: ${d.id_chance}% ได้การ์ดสไตล์ชื่อ`,`유료 팩: ${d.id_chance}% 확률로 이름 스타일 카드`,`Gói trả phí: ${d.id_chance}% rơi thẻ kiểu tên`)}</li>`:'';
  return `${hotBar(d)}<div class="cp-stage"><button type="button" class="cp-packwrap" data-cp-draw="5" ${off?'disabled':''} aria-label="${T('点卡包五连抽','點卡包五連抽','Tap the pack to open 5 cards','แตะซองเพื่อเปิด 5 ใบ','팩을 눌러 5장 뽑기','Chạm vào gói để mở 5 thẻ')}"><canvas class="cp-packart" width="260" height="365" aria-hidden="true"></canvas></button>
   <p class="cp-tap">${T('点卡包五连抽','點卡包五連抽','Tap the pack to open 5 cards','แตะซองเพื่อเปิด 5 ใบ','팩을 눌러 5장 뽑기','Chạm vào gói để mở 5 thẻ')} · ${one.text}</p>
   ${short?`<p class="cp-msg">${T('可抽卡片不足 5 张，暂时无法拆包。','可抽卡片不足 5 張，暫時無法拆包。','Fewer than 5 cards are available.','เหลือการ์ดไม่ถึง 5 ใบ','뽑을 수 있는 카드가 5장 미만입니다.','Không đủ 5 thẻ để mở gói.')}</p>`:''}${d.enabled?'':`<p class="cp-msg">${T('拆卡暂时关闭。','拆卡暫時關閉。','Pack opening is closed for now.','ปิดการเปิดซองชั่วคราว','카드팩 열기가 잠시 닫혀 있습니다.','Tạm thời đóng mở gói.')}</p>`}${st.busy?`<p class="cp-hint">${T('正在拆包…','正在拆包…','Opening…','กำลังเปิดซอง…','여는 중…','Đang mở…')}</p>`:''}${st.msg?`<p class="cp-msg" role="alert">${esc(st.msg)}</p>`:''}</div>
   <div class="cp-info"><h3>${T('出货规则','出貨規則','Drop rates','อัตราการได้รับ','등장 확률','Tỉ lệ rơi')}</h3><ul class="cp-odds">${odds}${idOdds}</ul>
   <p>${T('公共卡池','公共卡池','Guild pool','กองกลาง','공용 카드','Kho chung')} <b>${d.pool?.public??'—'}</b> · ${T('本人专属','本人專屬','Only for you','เฉพาะคุณ','본인 전용','Chỉ dành cho bạn')} <b>${d.pool?.personal_signature??0}</b></p>
   <p>${T('剩余限量卡','剩餘限量卡','Limited cards left','การ์ดลิมิเต็ดที่เหลือ','남은 한정 카드','Thẻ giới hạn còn lại')} <b>${d.limited_pool}</b>${d.limited_pool?' · '+T('每包保底一张，同款可中多个编号','每包保底一張，同款可中多個編號','At least one per pack. You can pull multiple serials of an edition.','อย่างน้อยหนึ่งใบต่อซอง รับรุ่นเดียวกันต่างหมายเลขได้','팩당 1장 이상. 같은 에디션의 다른 번호도 획득할 수 있습니다.','Mỗi gói có ít nhất một thẻ. Có thể mở nhiều số cùng phiên bản.')+(d.limited_chance?' · '+T('单张概率','單張機率','Per card','โอกาสต่อใบ','장당 확률','Mỗi thẻ')+' '+d.limited_chance+'%':'') :''}${d.next_release?`<br><small>${T(`下一批限量卡 ${bj(d.next_release.at).slice(5,16)} 放出 · ${d.next_release.count} 张`,`下一批限量卡 ${bj(d.next_release.at).slice(5,16)} 放出 · ${d.next_release.count} 張`,`Next limited batch: ${bj(d.next_release.at).slice(5,16)} · ${d.next_release.count} cards`,`ล็อตถัดไป ${bj(d.next_release.at).slice(5,16)} · ${d.next_release.count} ใบ`,`다음 한정 배치 ${bj(d.next_release.at).slice(5,16)} · ${d.next_release.count}장`,`Đợt tiếp theo ${bj(d.next_release.at).slice(5,16)} · ${d.next_release.count} thẻ`)}</small>`:''}</p>
   <p class="cp-note">${T('战绩、击杀、出勤里程碑和 2024 老兵卡都进公共卡池。抽走一张，池里就少一张。所有战卡都可以赠送。','戰績、擊殺、出勤里程碑和 2024 老兵卡都進公共卡池。抽走一張，池裡就少一張。所有戰卡都可以贈送。','Battle, kill, attendance and 2024 veteran cards share one pool. Each pull removes a card. All cards can be gifted.','การ์ดศึก สังหาร การเข้าร่วม และทหารผ่านศึก 2024 อยู่ในกองกลาง หยิบแล้วหมดไป ทุกใบส่งให้เพื่อนได้','전투, 처치, 출석, 2024 베테랑 카드는 공용 풀에서 뽑으면 사라집니다. 모든 카드를 선물할 수 있습니다.','Thẻ trận, hạ gục, tham gia và cựu binh 2024 nằm trong kho chung. Mỗi thẻ chỉ rút một lần và đều có thể tặng.')}</p>
   <p class="cp-note">${T('出勤满 20 次后，只有你能抽到自己的签名卡。卡面数据在抽中时定格。','出勤滿 20 次後，只有你能抽到自己的簽名卡。卡面資料在抽中時定格。','After 20 appearances, only you can pull your signature. Its stats freeze when drawn.','เมื่อเข้าร่วมครบ 20 ครั้ง คุณเท่านั้นที่สุ่มลายเซ็นตัวเองได้ สถิติจะคงที่เมื่อได้รับ','20회 출석 후 본인만 자신의 서명 카드를 뽑을 수 있습니다. 뽑는 순간 기록이 고정됩니다.','Sau 20 lần tham gia, chỉ bạn mới rút được thẻ chữ ký của mình. Chỉ số được chốt khi rút.')}</p>
   ${d.recent_limited.length?`<h3>${T('最近抽到限量卡','最近抽到限量卡','Recent limited pulls','การ์ดลิมิเต็ดที่เพิ่งได้','최근 뽑힌 한정 카드','Thẻ giới hạn vừa mở')}</h3><ul class="cp-recent">${d.recent_limited.map(x=>`<li><b>${esc(x.who)}</b> ${esc(TT({kind:'limited',title:x.title,data:{face:x.face||{}}}))} <span>${String(x.serial).padStart(3,'0')}/${x.total}</span></li>`).join('')}</ul>`:''}</div>`;
 }
 function hotBar(d){const h=d.hot;if(!h)return '';const left=Math.max(1,Math.ceil((h.until*1000-Date.now())/3600e3)),day=bj(Date.parse(h.started)/1000).slice(5,16);
  return `<div class="cp-hot"><b>HOT</b><span>${T(`热卡：${day} 这场所在当天的战报卡、这场的单场最佳卡 24 小时内出率 ×${h.boost}，还剩约 ${left} 小时。`,`熱卡：${day} 這場所在當天的戰報卡、這場的單場最佳卡 24 小時內出率 ×${h.boost}，還剩約 ${left} 小時。`,`Hot cards: that day's battle card and this battle's best-battle card (${day}) drop ×${h.boost} for 24 hours. About ${left}h left.`,`การ์ดฮอต: การ์ดรายงานศึกของวันนั้นและการ์ดศึกยอดเยี่ยมของศึกนี้ (${day}) ออกบ่อยขึ้น ×${h.boost} ใน 24 ชม. เหลืออีกราว ${left} ชม.`,`핫 카드: ${day} 그날의 전투 카드와 이 전투의 최고의 전투 카드가 24시간 동안 ×${h.boost} 확률. 약 ${left}시간 남음.`,`Thẻ hot: thẻ trận của ngày đó và thẻ trận xuất sắc của trận này (${day}) rơi ×${h.boost} trong 24 giờ. Còn khoảng ${left} giờ.`)}${h.mine?'':` <small>${T('（你没参加这场）','（你沒參加這場）','(you were not in it)','(คุณไม่ได้อยู่ในศึกนี้)','(이 전투에 참여하지 않음)','(bạn không tham gia trận này)')}</small>`}</span></div>`}
 // ---------- 个性 ID ----------
 const NSL={auto:['自动','自動','Auto','อัตโนมัติ','자동','Tự động'],none:['不变色','不變色','Plain','ปกติ','기본','Mặc định'],E:['史诗款','史詩款','Epic','เอพิค','에픽','Sử thi'],X:['传说款','傳說款','Legend','ตำนาน','레전드','Huyền thoại'],L:['限量款','限量款','Limited','ลิมิเต็ด','한정','Giới hạn'],bubble:['泡泡款','泡泡款','Bubble','บับเบิล','버블','Bong bóng'],glitch:['故障款','故障款','Glitch','กลิตช์','글리치','Lỗi'],blaze:['炎魂款','炎魂款','Blaze','เปลวไฟ','블레이즈','Lửa'],d1:['白金款','白金款','Platinum','แพลทินัม','플래티넘','Bạch kim'],d5:['黄金款','黃金款','Gold','ทอง','골드','Vàng'],d20:['帝王 · 酒红','帝王 · 酒紅','Imperial · Wine','จักรพรรดิ · ไวน์','임페리얼 · 와인','Đế vương · Rượu vang'],d20k:['帝王 · 黑金','帝王 · 黑金','Imperial · Black gold','จักรพรรดิ · ทองดำ','임페리얼 · 블랙 골드','Đế vương · Vàng đen'],d20g:['帝王 · 祖母绿','帝王 · 祖母綠','Imperial · Emerald','จักรพรรดิ · มรกต','임페리얼 · 에메랄드','Đế vương · Ngọc lục bảo'],d20n:['帝王 · 午夜蓝','帝王 · 午夜藍','Imperial · Midnight','จักรพรรดิ · เที่ยงคืน','임페리얼 · 미드나잇','Đế vương · Xanh đêm'],d20i:['帝王 · 象牙白','帝王 · 象牙白','Imperial · Ivory','จักรพรรดิ · งาช้าง','임페리얼 · 아이보리','Đế vương · Ngà'],d20p:['帝王 · 紫金','帝王 · 紫金','Imperial · Purple gold','จักรพรรดิ · ม่วงทอง','임페리얼 · 퍼플 골드','Đế vương · Tím vàng'],d10:['至尊款','至尊款','Sovereign','สูงสุด','소버린','Tối thượng']};
 const NSN={E:['付费五连掉落解锁','付費五連掉落解鎖','Drops from paid packs','ดรอปจากแพ็กที่จ่ายเงิน','유료 팩에서 획득','Rơi từ gói trả phí'],X:['付费五连掉落解锁','付費五連掉落解鎖','Drops from paid packs','ดรอปจากแพ็กที่จ่ายเงิน','유료 팩에서 획득','Rơi từ gói trả phí'],L:['付费五连掉落解锁','付費五連掉落解鎖','Drops from paid packs','ดรอปจากแพ็กที่จ่ายเงิน','유료 팩에서 획득','Rơi từ gói trả phí'],bubble:['付费五连掉落解锁','付費五連掉落解鎖','Drops from paid packs','ดรอปจากแพ็กที่จ่ายเงิน','유료 팩에서 획득','Rơi từ gói trả phí'],glitch:['付费五连掉落解锁','付費五連掉落解鎖','Drops from paid packs','ดรอปจากแพ็กที่จ่ายเงิน','유료 팩에서 획득','Rơi từ gói trả phí'],blaze:['付费五连掉落解锁','付費五連掉落解鎖','Drops from paid packs','ดรอปจากแพ็กที่จ่ายเงิน','유료 팩에서 획득','Rơi từ gói trả phí']};
 function nsName(name,style){return `<span class="slot-name jns${style?' ns-'+style:''}">${style==='bubble'?window.GUILDKIT_BUB(name):esc(name)}</span>`}
 function stylePanel(){const y=st.data.style;if(!y)return '';const name=window.__viewer?.name||'⟦game⟧',un=new Set(y.unlocked);
  const btn=(o,on,sty)=>`<button type="button" data-cp-style="${o}" aria-pressed="${y.choice===o}" ${on&&!st.styleBusy?'':'disabled'}><b class="slot-id">${nsName(name,sty)}</b><small>${esc(T(...NSL[o]))}${on?'':' · '+esc(T(...NSN[o]))}</small></button>`;
  return `<div class="cp-style"><h3>${T('个性 ID','個性 ID','Name style','สไตล์ชื่อ','이름 스타일','Kiểu tên')}</h3><p class="cp-note">${T('MASS 报名位上你的名字会按这里变色。','MASS 報名位上你的名字會按這裡變色。','Your name in MASS signup slots uses this style.','ชื่อของคุณในช่องลงชื่อ MASS จะใช้สไตล์นี้','MASS 신청 칸의 이름에 이 스타일이 적용됩니다.','Tên bạn ở ô đăng ký MASS dùng kiểu này.')}</p>
   <div class="cp-styles">${btn('auto',true,y.unlocked[y.unlocked.length-1]||'')}${btn('none',true,'')}${['E','bubble','glitch','X','blaze','L'].map(o=>btn(o,un.has(o),o)).join('')}${['d1','d5','d10'].filter(o=>un.has(o)).map(o=>btn(o,true,o)).join('')}${un.has('d20')?impGroup():''}</div></div>`
  function impGroup(){const F=['d20','d20k','d20g','d20n','d20i','d20p'],on=F.includes(y.choice),cur=on?y.choice:(F.includes(y.style)?y.style:'d20');
   return `<div class="cp-imp${on?' on':''}"><button type="button" data-cp-style="${cur}" aria-pressed="${on}" ${st.styleBusy?'disabled':''}><b class="slot-id">${nsName(name,cur)}</b><small>${esc(T(...NSL[cur]))}</small></button>`
    +`<div class="cp-sw" role="group" aria-label="${esc(T('帝王款配色','帝王款配色','Imperial colours','สีจักรพรรดิ','임페리얼 색상','Màu đế vương'))}">${F.map(k=>`<button type="button" data-cp-style="${k}" class="sw sw-${k}" title="${esc(T(...NSL[k]))}" aria-label="${esc(T(...NSL[k]))}" aria-pressed="${on&&y.choice===k}" ${st.styleBusy?'disabled':''}></button>`).join('')}</div></div>`}}
 // ---------- 赠卡 ----------
 function giftCard(g){return g.card||{key:'limited:'+g.edition+':'+g.serial,kind:'limited',rarity:'L',title:g.title,count:1,data:{edition:g.edition,serial:g.serial,total:g.total,face:g.face}}}
 function inboxBar(){const n=(st.data.gifts||[]).length;if(!n)return '';
  return `<button type="button" class="cp-inbox" data-cp-inbox><b>${T(`你收到 ${n} 张赠卡`,`你收到 ${n} 張贈卡`,`You received ${n} gift card${n>1?'s':''}`,`คุณได้รับการ์ดของขวัญ ${n} ใบ`,`선물 카드 ${n}장을 받았습니다`,`Bạn nhận được ${n} thẻ quà`)}</b><span>${T('点开看看','點開看看','Open','เปิดดู','열어 보기','Mở xem')} →</span></button>`}
 function giftBox(){const gs=st.data.gifts||[],g=gs[st.gv];if(!g)return '';const last=st.gv>=gs.length-1;
  return `<div class="rf-modal cp-modal" role="dialog" aria-modal="true" aria-label="${T('赠卡','贈卡','Gift card','การ์ดของขวัญ','선물 카드','Thẻ quà')}"><div class="cp-greveal">
   <p class="cp-gfrom">${T(`<b>${esc(g.from_name)}</b> 送你一张战卡`,`<b>${esc(g.from_name)}</b> 送你一張戰卡`,`<b>${esc(g.from_name)}</b> sent you a battle card`,`<b>${esc(g.from_name)}</b> ส่งการ์ดให้คุณ`,`<b>${esc(g.from_name)}</b> 님이 카드를 보냈습니다`,`<b>${esc(g.from_name)}</b> tặng bạn một thẻ chiến`)}</p>
   <div class="cp-dface"><div class="jcell cp-big" data-cp-gbig></div></div>${g.message?`<p class="cp-gmsg">“${esc(g.message)}”</p>`:''}
   <button type="button" class="cp-go cp-five" data-cp-gnext>${last?T('收进卡册','收進卡冊','Add to collection','เก็บเข้าสมุด','컬렉션에 넣기','Cất vào bộ sưu tập'):T(`下一张（${st.gv+1}/${gs.length}）`,`下一張（${st.gv+1}/${gs.length}）`,`Next (${st.gv+1}/${gs.length})`,`ถัดไป (${st.gv+1}/${gs.length})`,`다음 (${st.gv+1}/${gs.length})`,`Tiếp (${st.gv+1}/${gs.length})`)}</button></div></div>`}
 function giftPart(x){
  if(!st.detail)return '';
  if(x&&x.kind==='idstyle')return `<p class="cp-note">${T('个性 ID 卡绑定本人，不能赠送。','個性 ID 卡綁定本人，不能贈送。','Name-style cards are bound to you and cannot be gifted.','การ์ดสไตล์ชื่อผูกกับคุณ ส่งต่อไม่ได้','이름 스타일 카드는 귀속되어 선물할 수 없습니다.','Thẻ kiểu tên gắn với bạn, không thể tặng.')}</p>`;
  const d=st.data,q=d.gift_quota||{left:0},r=d.gift_rules||{per_week:3,hold_days:7,message:30},f=st.detail.form,gs=x.gifts||[];
  const hist=gs.length?`<h4>${T('赠送记录','贈送記錄','Gift history','ประวัติการส่ง','선물 기록','Lịch sử tặng')}</h4><ul class="cp-ghist">${gs.map(g=>`<li>${bj(g.at).slice(0,10)} · ${esc(g.from_name)} → ${esc(g.to_name)}${g.message?` · “${esc(g.message)}”`:''}</li>`).join('')}</ul>`:'';
  const rule=T(`每周最多送 ${r.per_week} 张，这周还能送 ${q.left} 张；收到的赠卡 ${r.hold_days} 天后才能再送。送出后不能撤回。`,`每週最多送 ${r.per_week} 張，這週還能送 ${q.left} 張；收到的贈卡 ${r.hold_days} 天後才能再送。送出後不能撤回。`,`Up to ${r.per_week} gifts a week (${q.left} left this week). A card you received can be passed on after ${r.hold_days} days. Gifts cannot be undone.`,`ส่งได้สัปดาห์ละ ${r.per_week} ใบ (สัปดาห์นี้เหลือ ${q.left}) การ์ดที่ได้รับต้องเก็บ ${r.hold_days} วันก่อนส่งต่อ ส่งแล้วยกเลิกไม่ได้`,`주당 최대 ${r.per_week}장 (이번 주 ${q.left}장 남음). 받은 카드는 ${r.hold_days}일 후에 다시 보낼 수 있습니다. 보낸 뒤 취소할 수 없습니다.`,`Tối đa ${r.per_week} thẻ mỗi tuần (tuần này còn ${q.left}). Thẻ được tặng phải giữ ${r.hold_days} ngày mới tặng tiếp. Tặng rồi không hoàn lại.`);
  if(!f)return `<div class="cp-gift">${hist}<button type="button" class="cp-go cp-five" data-cp-gift-open ${q.left?'':'disabled'}>${T('送给队友','送給隊友','Gift to a guildmate','ส่งให้เพื่อนกิลด์','길드원에게 선물','Tặng đồng đội')}</button><p class="cp-note">${rule}</p></div>`;
  return `<div class="cp-gift cp-gform"><label>${T('送给谁（游戏名）','送給誰（遊戲名）','To (in-game name)','ส่งให้ใคร (ชื่อในเกม)','받는 사람 (게임 닉네임)','Tặng ai (tên trong game)')}<input data-cp-gto list="cp-members" autocomplete="off" value="${esc(f.to)}"></label><datalist id="cp-members">${(d.members||[]).map(n=>`<option value="${esc(n)}">`).join('')}</datalist>
   <label>${T('留言（可不填）','留言（可不填）','Message (optional)','ข้อความ (ไม่บังคับ)','메시지 (선택)','Lời nhắn (không bắt buộc)')}<input data-cp-gmsg maxlength="${r.message}" value="${esc(f.msg)}"></label>
   ${f.err?`<p class="cp-msg">${esc(f.err)}</p>`:''}<p class="cp-note">${rule}</p>
   <div class="rf-confirm-btns"><button type="button" data-cp-gift-cancel>${T('取消','取消','Cancel','ยกเลิก','취소','Hủy')}</button><button type="button" class="rf-go" data-cp-gift-send ${f.busy?'disabled':''}>${T('确认送出','確認送出','Send gift','ยืนยันส่ง','선물 보내기','Xác nhận tặng')}</button></div></div>`}
 async function sendGift(){const f=st.detail&&st.detail.form;if(!f||f.busy)return;
  f.to=(document.querySelector('[data-cp-gto]')?.value||'').trim();f.msg=document.querySelector('[data-cp-gmsg]')?.value||'';
  if(!f.to){f.err=T('先填对方的游戏名。','先填對方的遊戲名。','Enter the in-game name first.','กรอกชื่อในเกมของผู้รับก่อน','받는 사람의 게임 닉네임을 입력하세요.','Nhập tên trong game trước.');paintDetail();return}
  f.busy=true;f.err='';paintDetail();
  try{const r=await siteApi('cards-gift',{key:st.detail.card.key,to:f.to,message:f.msg});st.detail=null;
   st.toast=T(`已送给 ${r.to}`,`已送給 ${r.to}`,`Sent to ${r.to}`,`ส่งให้ ${r.to} แล้ว`,`${r.to}님에게 보냈습니다`,`Đã tặng ${r.to}`);paint();load(true);window.GUILDKIT_NS?.refresh()}
  catch(e){f.busy=false;f.err=e&&e.message&&e.message!=='offline'?e.message:T('没送成，请稍后再试。','沒送成，請稍後再試。','The gift did not go through. Please try again later.','ส่งไม่สำเร็จ โปรดลองใหม่ภายหลัง','선물하지 못했습니다. 잠시 후 다시 시도하세요.','Tặng không thành công, vui lòng thử lại sau.');paintDetail()}}
 async function setStyle(o){if(st.styleBusy)return;st.styleBusy=true;paint();
  try{st.data.style=await siteApi('cards-style',{style:o});st.styleAt=Date.now();window.GUILDKIT_NS?.refresh()}catch(e){st.toast=e&&e.message&&e.message!=='offline'?e.message:''}
  st.styleBusy=false;paint()}
 function bookTab(){
  const all=st.data.cards,cnt=g=>g==='all'?all.length:all.filter(c=>GROUP(c)===g).length;
  if(st.filter!=='all'&&!cnt(st.filter))st.filter='all';
  const inG=st.filter==='all'?all:all.filter(c=>GROUP(c)===st.filter);
  const subs=[...new Set(inG.map(SUB))];if(st.sub&&!subs.includes(st.sub))st.sub='';
  const inS=st.sub?inG.filter(c=>SUB(c)===st.sub):inG;
  const rars=['N','E','X','L'].filter(r=>inS.some(c=>c.rarity===r));if(st.rar&&!rars.includes(st.rar))st.rar='';
  const list=st.rar?inS.filter(c=>c.rarity===st.rar):inS;
  const G=[['all',['全部','全部','All','ทั้งหมด','전체','Tất cả']],['kill',['击杀','擊殺','Kills','สังหาร','처치','Hạ gục']],['battle',['战报','戰報','Battles','รายงานศึก','전투','Trận đánh']],
   ['att',['出勤','出勤','Attendance','การออกศึก','출석','Điểm danh']],['weapon',['武器 / 战坐','武器 / 戰坐','Weapons & mounts','อาวุธ / พาหนะ','무기 / 탈것','Vũ khí / thú cưỡi']],
   ['sign',['签名','簽名','Signature','ลายเซ็น','서명','Chữ ký']],['id',['个性 ID','個性 ID','Name style','สไตล์ชื่อ','이름 스타일','Kiểu tên']],['limited',['限量','限量','Limited','ลิมิเต็ด','한정','Giới hạn']]];
  const RC={N:'COMMON',E:'EPIC',X:'LEGEND',L:'LIMITED'},rl=r=>{const n=T(...RAR[r]);return `<b class="rk">${RC[r]}</b>${n.toUpperCase()===RC[r]?'':' '+esc(n)}`};
  const chips=G.filter(([k])=>k==='all'||cnt(k)).map(([k,t])=>`<button aria-pressed="${st.filter===k}" data-cp-filter="${k}">${T(...t)} <small>${cnt(k)}</small></button>`).join('')
   +(st.filter!=='all'&&subs.length>1?`</div><div class="cp-chips cp-sub"><button aria-pressed="${!st.sub}" data-cp-sub="">${T('全部','全部','All','ทั้งหมด','전체','Tất cả')} <small>${inG.length}</small></button>`
     +subs.sort((x,y)=>inG.filter(c=>SUB(c)===y).length-inG.filter(c=>SUB(c)===x).length).map(k=>`<button aria-pressed="${st.sub===k}" data-cp-sub="${esc(k)}">${esc(subName(k))} <small>${inG.filter(c=>SUB(c)===k).length}</small></button>`).join(''):'')
   +(rars.length>1?`</div><div class="cp-chips cp-rar"><button aria-pressed="${!st.rar}" data-cp-rar="">${T('全部稀有度','全部稀有度','Any rarity','ทุกระดับ','모든 등급','Mọi độ hiếm')}</button>`
     +rars.map(r=>`<button class="r-${r}" aria-pressed="${st.rar===r}" data-cp-rar="${r}">${rl(r)} <small>${inS.filter(c=>c.rarity===r).length}</small></button>`).join(''):'');
  return `${stylePanel()}<div class="cp-chips">${chips}</div>${list.length?`<div class="cp-grid">${list.map(c=>`<div class="cp-item"><button class="jcell" data-cp-card="${esc(c.key)}" aria-label="${esc(TT(c))}"></button><p>${esc(TT(c))}${c.count>1?` <b>×${c.count}</b>`:''}</p></div>`).join('')}</div>`:`<p class="cp-empty">${T('这里还没有卡。','這裡還沒有卡。','No cards here yet.','ยังไม่มีการ์ดตรงนี้','아직 카드가 없습니다.','Chưa có thẻ nào.')}</p>`}`;
 }
 
 const sc={me:null,loading:false,err:'',edit:false,sel:[],flt:'all',busy:false,other:null,otherBusy:false,q:''};
 async function scLoad(){if(sc.loading)return;sc.loading=true;sc.err='';
  try{sc.me=await siteApi('cards-showcase')}catch(e){sc.err=e&&e.message&&e.message!=='offline'?e.message:T('读取失败。','讀取失敗。','Could not load.','โหลดไม่สำเร็จ','불러오지 못했습니다.','Tải thất bại.')}
  sc.loading=false;paint()}
 async function scOpen(name){name=String(name||'').trim();if(!name)return;sc.otherBusy=true;sc.err='';paint();
  try{const x=await siteApi('cards-showcase?q='+encodeURIComponent(name));sc.other=x.mine?null:x;if(x.mine){sc.otherBusy=false;st.tab='show';paint();return}}
  catch(e){sc.err=e&&e.message&&e.message!=='offline'?e.message:T('读取失败。','讀取失敗。','Could not load.','โหลดไม่สำเร็จ','불러오지 못했습니다.','Tải thất bại.')}
  sc.otherBusy=false;paint()}
 window.GUILDKIT_SHOWCASE_OPEN=name=>{if(location.hash!=='#cards')location.hash='#cards';st.tab='show';setTimeout(()=>scOpen(name),0)};
 const scStats=x=>`<div class="sc-tg"><span>${T('卡册','卡冊','Cards','การ์ด','카드','Thẻ')} <b>${x.stats.total}</b></span><span>${T('红镭射','紅鐳射','Legend','ตำนาน','레전드','Huyền thoại')} <b>${x.stats.red}</b></span><span>${T('限量','限量','Limited','ลิมิเต็ด','한정','Giới hạn')} <b>${x.stats.limited}</b></span></div>`;
 const scHead=(x,act)=>`<div class="sc-top"><div class="sc-who"><div class="sc-av">${esc((x.name||'?').slice(0,1).toUpperCase())}</div><div style="min-width:0"><div class="sc-nm">${esc(x.name||'')}</div>${scStats(x)}</div></div>${act||''}</div>`;
 const scEmpty=mine=>`<p class="sc-empty">${mine?T('还没有摆卡。点“编辑展示”从卡册里挑最多 10 张。','還沒有擺卡。點「編輯展示」從卡冊裡挑最多 10 張。','Nothing here yet. Tap “Edit showcase” to pick up to 10 cards.','ยังไม่มีการ์ด แตะ “แก้ไข” เพื่อเลือกได้สูงสุด 10 ใบ','아직 비어 있습니다. “편집”을 눌러 최대 10장을 고르세요.','Chưa có thẻ. Bấm “Sửa” để chọn tối đa 10 thẻ.'):T('他还没有摆卡。','他還沒有擺卡。','No cards on display yet.','ยังไม่มีการ์ดจัดแสดง','아직 전시한 카드가 없습니다.','Chưa trưng bày thẻ nào.')}</p>`;
 function showTab(){
  if(!sc.me){if(!sc.loading&&!sc.err)setTimeout(scLoad,0);return sc.err?`<p class="sc-err">${esc(sc.err)}</p>`:`<p class="cp-empty">${T('正在读取…','正在讀取…','Loading…','กำลังโหลด…','불러오는 중…','Đang tải…')}</p>`}
  const x=sc.me,cards=sc.edit?sc.sel.map(k=>st.data.cards.find(c=>c.key===k)).filter(Boolean):x.cards;
  const act=sc.edit?`<div class="sc-act"><button class="sc-btn" data-sc-cancel>${T('取消','取消','Cancel','ยกเลิก','취소','Hủy')}</button><button class="sc-btn pri" data-sc-save ${sc.busy?'disabled':''}>${T('保存','儲存','Save','บันทึก','저장','Lưu')}</button></div>`
   :`<div class="sc-act"><button class="sc-btn pri" data-sc-edit>${T('编辑展示','編輯展示','Edit showcase','แก้ไขโชว์เคส','쇼케이스 편집','Sửa trưng bày')}</button></div>`;
  const find=`<div class="sc-find"><input data-sc-q list="sc-members" placeholder="${T('输入成员名字，看他的展示页','輸入成員名字，看他的展示頁','Type a member name to view their showcase','พิมพ์ชื่อสมาชิกเพื่อดูโชว์เคส','멤버 이름을 입력해 쇼케이스 보기','Nhập tên thành viên để xem')}" value="${esc(sc.q)}"><datalist id="sc-members">${(st.data.members||[]).map(n=>`<option value="${esc(n)}">`).join('')}</datalist><button class="sc-btn" data-sc-find ${sc.otherBusy?'disabled':''}>${T('查看','查看','View','ดู','보기','Xem')}</button></div>`;
  return `<div class="sc-box">${scHead(x,act)}${cards.length?`<div data-sc-ring data-sig="${esc(cards.map(c=>c.key).join(','))}"></div>`:scEmpty(true)}</div>${sc.err?`<p class="sc-err">${esc(sc.err)}</p>`:''}${sc.edit?scEditor():find}`;
 }
 function scEditor(){
  const all=st.data.cards.filter(c=>c.kind!=='silver'),F_=[['all',T('全部','全部','All','ทั้งหมด','전체','Tất cả')],['X',T('红镭射','紅鐳射','Legend','ตำนาน','레전드','Huyền thoại')],['L',T('限量','限量','Limited','ลิมิเต็ด','한정','Giới hạn')],['E',T('紫','紫','Epic','มหากาพย์','에픽','Sử thi')]];
  const list=sc.flt==='all'?all:all.filter(c=>c.rarity===sc.flt||(sc.flt==='L'&&c.kind==='limited'));
  const order=sc.sel.map((k,i)=>{const c=st.data.cards.find(x=>x.key===k);return c?`<li><b>${i+1}</b><span>${esc(TT(c))}</span><button data-sc-up="${i}" aria-label="up">↑</button><button data-sc-del="${i}" aria-label="remove">×</button></li>`:''}).join('');
  return `<div class="sc-ed"><div class="sc-pk"><h4>${T('我的卡册','我的卡冊','My collection','สมุดการ์ดของฉัน','내 카드북','Bộ sưu tập')}</h4><p class="h">${T('点一下放进展示，再点一下拿掉；最多 10 张。','點一下放進展示，再點一下拿掉；最多 10 張。','Tap to add, tap again to remove. Up to 10.','แตะเพื่อเพิ่ม แตะอีกครั้งเพื่อเอาออก สูงสุด 10 ใบ','탭하여 추가, 다시 탭하여 제거. 최대 10장.','Chạm để thêm, chạm lại để bỏ. Tối đa 10.')}</p>
   <div class="sc-flt">${F_.map(([k,t])=>`<button aria-pressed="${sc.flt===k}" data-sc-flt="${k}">${t}</button>`).join('')}</div>
   <div class="sc-grid">${list.map(c=>{const n=sc.sel.indexOf(c.key);return `<button class="sc-mini" data-sc-mini="${esc(c.key)}"${n>=0?` data-n="${n+1}"`:''} aria-label="${esc(TT(c))}"><div class="jcell"></div></button>`}).join('')}</div></div>
   <div class="sc-pk"><h4>${T('展示顺序','展示順序','Order','ลำดับ','순서','Thứ tự')} <small>${sc.sel.length}/10</small></h4><p class="h">${T('第 1 张会最先转到正面。','第 1 張會最先轉到正面。','Card 1 faces front first.','ใบที่ 1 จะหันหน้าก่อน','1번 카드가 먼저 정면에 옵니다.','Thẻ 1 hiện trước.')}</p><ol class="sc-order">${order}</ol></div></div>`;
 }
 function otherBox(){const x=sc.other;
  return `<div class="sc-modal" data-sc-modal role="dialog" aria-modal="true"><div class="sc-box"><button class="sc-x" data-sc-x aria-label="close">×</button>${scHead(x,'')}${x.cards.length?`<div data-sc-oring data-sig="o:${esc(x.name)}:${esc(x.cards.map(c=>c.key).join(','))}"></div>`:scEmpty(false)}</div></div>`}
 function scMount(v){
  const R=window.GUILDKIT_SHOWCASE,F=window.GUILDKIT_FACES;if(!R||!F)return;
  const mount=(el,b)=>thumbMount(el,b),lab=c=>TT(c);
  const h=v.querySelector('[data-sc-ring]');if(h&&!h.dataset.on){h.dataset.on='1';const cards=sc.edit?sc.sel.map(k=>st.data.cards.find(c=>c.key===k)).filter(Boolean):sc.me.cards;R.ring(h,cards,{mount,label:lab,onPick:sc.edit?null:c=>openDetail(c.key)})}
  const o=v.querySelector('[data-sc-oring]');if(o&&!o.dataset.on&&sc.other){o.dataset.on='1';R.ring(o,sc.other.cards,{mount,label:lab})}
  v.querySelectorAll('[data-sc-mini] .jcell').forEach(el=>{if(el.dataset.on)return;const c=st.data.cards.find(x=>x.key===el.parentElement.dataset.scMini);if(!c)return;el.dataset.on='1';try{thumbMount(el,F.build(c))}catch(e){}});
 }
 async function scSave(){sc.busy=true;sc.err='';paint();
  try{await siteApi('cards-showcase',{keys:sc.sel});sc.edit=false;sc.me=null;await scLoad()}catch(e){sc.err=e&&e.message&&e.message!=='offline'?e.message:T('没保存上，请稍后再试。','沒儲存上，請稍後再試。','Could not save. Please try again.','บันทึกไม่สำเร็จ','저장하지 못했습니다.','Không lưu được.')}
  sc.busy=false;paint()}
 function page(){
  if(st.error&&(!st.data||!st.ready))return `<section class="cp-wrap"><p class="cp-msg">${esc(st.error)}</p><button class="cp-go" data-cp-refresh>${T('重试','重試','Retry','ลองอีกครั้ง','다시 시도','Thử lại')}</button></section>`;
  if(!st.data||!st.ready)return `<section class="cp-wrap"><p class="cp-empty">${T('正在读取…','正在讀取…','Loading…','กำลังโหลด…','불러오는 중…','Đang tải…')}</p></section>`;
  return `<section class="cp-wrap">${head()}${st.toast?`<p class="cp-toast" role="status">${esc(st.toast)}</p>`:''}${inboxBar()}${st.tab==='draw'?drawTab():st.tab==='show'?showTab():bookTab()}${sc.other?otherBox():''}${st.confirm?confirmBox():''}${st.detail?detailBox():''}${st.gv!=null?giftBox():''}</section>`;
 }
 function confirmBox(){
  const c=st.confirm;
  return `<div class="rf-modal" role="dialog" aria-modal="true" aria-label="${T('确认拆卡','確認拆卡','Confirm','ยืนยัน','확인','Xác nhận')}"><div class="rf-confirm"><h3>${T('五连抽','五連抽','Open 5 cards','เปิด 5 ใบ','5장 뽑기','Mở 5 thẻ')}</h3>
   <p>${T(`花 <b class="rf-pay">${m(c.pay)}</b> ⟦coin⟧，<b>会销毁，不能退</b>。`,`花 <b class="rf-pay">${m(c.pay)}</b> ⟦coin⟧，<b>會銷毀，不能退</b>。`,`Spend <b class="rf-pay">${m(c.pay)}</b> ⟦coin_en⟧. <b>It is burned and cannot be refunded.</b>`,`ใช้ ⟦coin_en⟧ <b class="rf-pay">${m(c.pay)}</b> <b>coin จะถูกเผาและคืนไม่ได้</b>`,`⟦coin_en⟧ <b class="rf-pay">${m(c.pay)}</b>을 사용합니다. <b>소각되며 환불되지 않습니다.</b>`,`Tiêu <b class="rf-pay">${m(c.pay)}</b> ⟦coin_en⟧. <b>Coin sẽ bị hủy, không hoàn lại.</b>`)}</p>
   <div class="rf-confirm-btns"><button type="button" data-cp-cancel>${T('取消','取消','Cancel','ยกเลิก','취소','Hủy')}</button><button type="button" class="rf-go" data-cp-ok autofocus>${T('确认','確認','Confirm','ยืนยัน','확인','Xác nhận')}</button></div></div></div>`;
 }
 // ---------- 卡片详情 ----------
 function detailBody(x){
  const F=window.GUILDKIT_FACES;
  if(!x)return `<p class="cp-empty">${T('正在读取…','正在讀取…','Loading…','กำลังโหลด…','불러오는 중…','Đang tải…')}</p>`;
  if(x.error)return `<p class="cp-msg">${esc(x.error)}</p>`;
  const ttl=st.detail?TT(st.detail.card):x.title;
  if(x.kind==='idstyle'){const nm={E:T('史诗款','史詩款','Epic style','สไตล์เอพิค','에픽 스타일','Kiểu sử thi'),X:T('传说款','傳說款','Legend style','สไตล์ตำนาน','레전드 스타일','Kiểu huyền thoại'),L:T('限量款','限量款','Limited style','สไตล์ลิมิเต็ด','한정 스타일','Kiểu giới hạn'),bubble:T('泡泡款','泡泡款','Bubble style','สไตล์บับเบิล','버블 스타일','Kiểu bong bóng'),glitch:T('故障款','故障款','Glitch style','สไตล์กลิตช์','글리치 스타일','Kiểu lỗi'),blaze:T('炎魂款','炎魂款','Blaze style','สไตล์เปลวไฟ','블레이즈 스타일','Kiểu lửa'),d1:T('白金款','白金款','Platinum style','สไตล์แพลทินัม','플래티넘 스타일','Kiểu bạch kim'),d5:T('黄金款','黃金款','Gold style','สไตล์ทอง','골드 스타일','Kiểu vàng'),d20:T('帝王款','帝王款','Imperial style','สไตล์จักรพรรดิ','임페리얼 스타일','Kiểu đế vương'),d10:T('至尊款','至尊款','Sovereign style','สไตล์สูงสุด','소버린 스타일','Kiểu tối thượng')}[x.style]||'';
   return `<div class="dhead"><h3>${esc(ttl)}</h3></div><p>${x.source==='legacy'?T('改规则前已解锁，保留','改規則前已解鎖，保留','Unlocked before the rule change, kept','ปลดล็อกก่อนเปลี่ยนกติกา เก็บไว้','규칙 변경 전 해금, 유지','Mở trước khi đổi luật, giữ lại'):x.source==='grant'?T('管理员发放','管理員發放','Granted by staff','แอดมินมอบให้','관리자 지급','Quản trị viên trao'):T('⟦coin⟧ 付费五连掉落','⟦coin⟧ 付費五連掉落','Dropped from a paid pack','ได้จากแพ็กที่จ่ายเงิน','유료 팩에서 획득','Rơi từ gói trả phí')} · ${bj(x.at).slice(0,10)}</p>${x.style==='d20'?`<p class="cp-note">${T('帝王款一次解锁 6 种配色：酒红、黑金、祖母绿、午夜蓝、象牙白、紫金。','帝王款一次解鎖 6 種配色：酒紅、黑金、祖母綠、午夜藍、象牙白、紫金。','Imperial unlocks 6 colours: wine, black gold, emerald, midnight, ivory, purple gold.','สไตล์จักรพรรดิปลดล็อก 6 สี','임페리얼은 6가지 색을 해금합니다.','Kiểu đế vương mở khóa 6 màu.')}</p>`:''}<p class="cp-note">${T(`解锁个性 ID「${nm}」：MASS 报名位上你的名字可以用这一款配色，在上面“个性 ID”里切换。`,`解鎖個性 ID「${nm}」：MASS 報名位上你的名字可以用這一款配色，在上面「個性 ID」裡切換。`,`Unlocks the ${nm} for your name in MASS signup slots. Switch it under Name style above.`,`ปลดล็อก ${nm} ให้ชื่อในช่องลงชื่อ MASS`,`MASS 신청 칸 이름에 ${nm} 적용 가능`,`Mở ${nm} cho tên trong ô đăng ký MASS`)}</p>${giftPart(x)}`}
  if(x.event!==undefined)return F.killDetail({...x,title:ttl})+giftPart(x);
  if(x.kind==='free_loot')return flBody(x,ttl);
  if(x.kind==='sweapon'){const f=x.face||{},n=+f.season||35,sr=String(x.serial||(x.data||{}).serial||'').padStart(2,'0');      // 赛季限定武器卡：不是战报，不放战斗表
   return `<div class="dhead"><h3>${esc(ttl)}</h3><span>${esc(f.en||'')}</span></div>
   <p>${T(`S${n} 赛季限定 · 8.4 金边武器 · 编号 ${sr} / 10`,`S${n} 賽季限定 · 8.4 金邊武器 · 編號 ${sr} / 10`,`Season ${n} limited · Tier 8.4 · No.${sr} / 10`,`ลิมิเต็ดซีซัน ${n} · Tier 8.4 · No.${sr} / 10`,`S${n} 시즌 한정 · 8.4 · No.${sr} / 10`,`Giới hạn mùa ${n} · Tier 8.4 · No.${sr} / 10`)}</p>
   <p class="note">${T('限量卡：这个赛季每把 8.4 武器只发行 10 张，所有编号都在拆卡时抽出，发完不补。','限量卡：這個賽季每把 8.4 武器只發行 10 張，所有編號都在拆卡時抽出，發完不補。','Limited card: only 10 copies of each Tier 8.4 weapon this season, all drawn from packs and never reprinted.','การ์ดลิมิเต็ด: อาวุธ 8.4 แต่ละชนิดมีแค่ 10 ใบในซีซันนี้ สุ่มได้จากซองเท่านั้น และไม่พิมพ์ซ้ำ','한정 카드: 이번 시즌 8.4 무기마다 10장만 발행되며 모두 팩에서 나오고 다시 찍지 않습니다.','Thẻ giới hạn: mỗi vũ khí 8.4 mùa này chỉ có 10 thẻ, chỉ rút từ gói và không in lại.')}</p>`+giftPart(x)}
  if(x.face)return F.battleDetail({...x,title:ttl})+giftPart(x);
  const d=x.data||{};
  const line=x.kind==='signature'?T('抽中时定格','抽中時定格','Frozen at draw','บันทึกเมื่อสุ่มได้','뽑은 시점에 고정','Chốt khi rút')+' · '+bj(d.frozen_at):x.kind==='attendance'?esc(d.reached?.slice(0,10)):x.kind==='veteran'?esc(d.since):['hunter','first'].includes(x.kind)?esc(d.day||d.victim||''):d.day&&d.ids?`${esc(d.day)} · ${T(`当天 ${d.battles} 场 · 合计 ${d.kills} 杀 ${d.deaths} 死 · ${F.M(d.fame)} 击杀声望`,`當天 ${d.battles} 場 · 合計 ${d.kills} 殺 ${d.deaths} 死 · ${F.M(d.fame)} 擊殺聲望`,`${d.battles} battle${d.battles==1?'':'s'} that day · ${d.kills} kill${d.kills==1?'':'s'} ${d.deaths} death${d.deaths==1?'':'s'} in total · ${F.M(d.fame)} kill fame`,`วันนั้น ${d.battles} ศึก · รวมฆ่า ${d.kills} ตาย ${d.deaths} · ชื่อเสียงสังหาร ${F.M(d.fame)}`,`그날 ${d.battles}회 전투 · 합계 ${d.kills}킬 ${d.deaths}데스 · 처치 명성 ${F.M(d.fame)}`,`${d.battles} trận trong ngày · tổng ${d.kills} hạ ${d.deaths} chết · ${F.M(d.fame)} danh vọng hạ gục`)}`:d.battle?`${F.bjt(Date.parse(d.started)/1000)} · ${T(`${d.kills} 杀 ${d.deaths} 死 · ${F.M(d.fame)} 击杀声望`,`${d.kills} 殺 ${d.deaths} 死 · ${F.M(d.fame)} 擊殺聲望`,`${d.kills} kill${d.kills==1?'':'s'} ${d.deaths} death${d.deaths==1?'':'s'} · ${F.M(d.fame)} kill fame`,`ฆ่า ${d.kills} ตาย ${d.deaths} · ชื่อเสียงสังหาร ${F.M(d.fame)}`,`${d.kills}킬 ${d.deaths}데스 · 처치 명성 ${F.M(d.fame)}`,`${d.kills} hạ ${d.deaths} chết · ${F.M(d.fame)} danh vọng hạ gục`)}`:d.days?T(`连续 ${d.days} 天出现在战场，到 ${esc(d.until)}`,`連續 ${d.days} 天出現在戰場，到 ${esc(d.until)}`,`On the battlefield ${d.days} days in a row, through ${esc(d.until)}`,`ออกศึกติดต่อกัน ${d.days} วัน ถึง ${esc(d.until)}`,`${esc(d.until)}까지 ${d.days}일 연속 전장 출전`,`${d.days} ngày liên tiếp ra trận, đến ${esc(d.until)}`):x.kind==='mass'?T(`第 ${d.n} 次参加 MASS${d.label?' · '+esc(d.label):''}`,`第 ${d.n} 次參加 MASS${d.label?' · '+esc(d.label):''}`,`MASS #${d.n}${d.label?' · '+esc(d.label):''}`,`เข้าร่วม MASS ครั้งที่ ${d.n}${d.label?' · '+esc(d.label):''}`,`${d.n}번째 MASS 참가${d.label?' · '+esc(d.label):''}`,`Lần tham gia MASS thứ ${d.n}${d.label?' · '+esc(d.label):''}`):x.kind==='elder'&&d.weapon?T(`这把武器出勤 ${d.n} 次，达到禅师`,`這把武器出勤 ${d.n} 次，達到禪師`,`${d.n} appearances with this weapon, Elder reached`,`ใช้อาวุธนี้ออกศึก ${d.n} ครั้ง ถึงระดับปรมาจารย์`,`이 무기로 ${d.n}회 출전, 선사 달성`,`Ra trận ${d.n} lần với vũ khí này, đạt Bậc thầy`):d.activity?`${esc(d.day)} ${esc(d.label||'')}`:T('S35 赛季卡','S35 賽季卡','S35 season card','การ์ดซีซัน S35','S35 시즌 카드','Thẻ mùa S35');
  return `<div class="dhead"><h3>${esc(ttl)}</h3></div>${d.origin_name?`<p>${T('卡面成员','卡面成員','Featured member','สมาชิกบนการ์ด','카드 주인공','Thành viên trên thẻ')} · ${esc(d.origin_name)}</p>`:''}${line?`<p>${line}</p>`:''}<p class="note">${T('第一次抽到','第一次抽到','First pulled','เปิดได้ครั้งแรก','처음 뽑은 날','Lần đầu mở')} ${bj(x.first_at)}${x.count>1?' · '+T(`共 ${x.count} 张`,`共 ${x.count} 張`,`${x.count} copies`,`ทั้งหมด ${x.count} ใบ`,`총 ${x.count}장`,`tổng ${x.count} thẻ`):''}</p>`+giftPart(x);
 }
 
 function flBody(x,ttl){const fl=x.free_loot||{},u=fl.use||{},when=a=>esc(String(a.activity_start||a.start||'').replace('T',' '))+((a.activity_name||a.name)?' · '+esc(a.activity_name||a.name):'');
  const rule=T('持卡人在这场 MASS 舔到的 Loot 全部不用上交，不设上限。要用时直接找管理员，管理员登记后生效。Reset Day 不能用；一场 MASS 只能 1 个人用。舔到队友掉的 8.3 装备，队友找来要归还。用掉后卡留在卡册里，不能再送。','持卡人在這場 MASS 舔到的 Loot 全部不用上交，不設上限。要用時直接找管理員，管理員登記後生效。Reset Day 不能用；一場 MASS 只能 1 個人用。舔到隊友掉的 8.3 裝備，隊友找來要歸還。用掉後卡留在卡冊裡，不能再送。','All loot you pick up in that MASS is yours to keep, with no cap. To use it, contact an officer directly; it takes effect once they log it. Not usable on Reset Day, and only one person can use it per MASS. If you loot a teammate\'s 8.3 gear and they ask for it, give it back. A used card stays in your album and can no longer be gifted.','Loot ทั้งหมดที่คุณเก็บได้ใน MASS นั้นเป็นของคุณ ไม่จำกัด เมื่อต้องการใช้ ให้ติดต่อผู้ดูแลโดยตรง มีผลเมื่อผู้ดูแลบันทึกแล้ว ใช้ใน Reset Day ไม่ได้ และหนึ่ง MASS ใช้ได้แค่ 1 คน ถ้าเก็บอุปกรณ์ 8.3 ของเพื่อนร่วมทีมแล้วเขามาขอ ให้คืน การ์ดที่ใช้แล้วยังอยู่ในอัลบั้มแต่ส่งต่อไม่ได้','그 MASS에서 주운 전리품은 전부 반납하지 않아도 되며 제한이 없습니다. 사용하려면 관리자에게 직접 말하세요. 관리자가 등록하면 적용됩니다. Reset Day에는 사용할 수 없고, MASS 하나당 1명만 쓸 수 있습니다. 팀원의 8.3 장비를 주웠고 팀원이 요청하면 돌려주세요. 사용한 카드는 앨범에 남지만 더 이상 선물할 수 없습니다.','Toàn bộ loot bạn nhặt trong MASS đó là của bạn, không giới hạn. Muốn dùng thì liên hệ trực tiếp quản trị; có hiệu lực khi quản trị ghi nhận. Không dùng được vào Reset Day, mỗi MASS chỉ 1 người dùng. Nếu nhặt đồ 8.3 của đồng đội và họ hỏi lại thì phải trả. Thẻ đã dùng vẫn nằm trong bộ sưu tập nhưng không thể tặng nữa.');
  let act='';
  if(fl.status==='approved')act=`<p class="cp-fl on">${T('已使用','已使用','Used','ใช้แล้ว','사용함','Đã dùng')} · ${when(u)}</p>`;
  else if(fl.status==='pending')act=`<p class="cp-fl">${T('申请中，等管理确认','申請中，等管理確認','Waiting for admin approval','รอผู้ดูแลอนุมัติ','관리자 승인 대기 중','Đang chờ quản trị duyệt')} · ${when(u)}</p><div class="rf-confirm-btns"><button type="button" data-cp-fl-cancel="${esc(u.id||'')}">${T('撤回申请','撤回申請','Withdraw','ถอนคำขอ','신청 취소','Rút đơn')}</button></div>`;
  else act=`<p class="cp-fl">${T('未使用 · 要用时直接找管理员登记','未使用 · 要用時直接找管理員登記','Unused · contact an officer to use it','ยังไม่ได้ใช้ · ติดต่อผู้ดูแลเพื่อใช้','미사용 · 사용하려면 관리자에게 연락','Chưa dùng · liên hệ quản trị để dùng')}</p>`;
  const err=st.detail&&st.detail.flErr?`<p class="cp-msg">${esc(st.detail.flErr)}</p>`:'';
  return `<div class="dhead"><h3>${esc(ttl)}</h3></div><p>No.${String(x.serial||'').padStart(2,'0')} / ${String(x.total||'').padStart(2,'0')} · S${esc((x.face||{}).season??'')}</p><p class="cp-note">${rule}</p>${act}${err}`+(fl.status?'':giftPart(x))}
 async function flAct(path,body){const card=st.detail&&st.detail.card;if(!card||st.detail.flBusy)return;st.detail.flBusy=true;st.detail.flErr='';paintDetail();
  try{await siteApi(path,body);const x=await siteApi('card-detail?key='+encodeURIComponent(card.key));if(st.detail&&st.detail.card===card){st.detail.flBusy=false;st.detail.data=x;paintDetail()}load(true)}
  catch(e){if(st.detail){st.detail.flBusy=false;st.detail.flErr=e&&e.message&&e.message!=='offline'?e.message:T('没成功，请稍后再试。','沒成功，請稍後再試。','That did not go through. Please try again later.','ไม่สำเร็จ โปรดลองใหม่ภายหลัง','실패했습니다. 잠시 후 다시 시도하세요.','Không thành công, vui lòng thử lại sau.');paintDetail()}}}
 function detailBox(){const {card,data}=st.detail;
  return `<div class="rf-modal cp-modal" role="dialog" aria-modal="true" aria-label="${esc(TT(card))}"><div class="cp-detail"><button class="cp-x" data-cp-dclose aria-label="${T('关闭','關閉','Close','ปิด','닫기','Đóng')}">×</button>
   <div class="cp-dface"><div class="jcell cp-big" data-cp-big></div></div><div class="jcd">${detailBody(data)}</div></div></div>`}
 async function openDetail(key){const card=st.data.cards.find(c=>c.key===key);if(!card)return;st.detail={card,data:null};paint();
  try{const x=await siteApi('card-detail?key='+encodeURIComponent(key));if(st.detail&&st.detail.card===card){st.detail.data=x;paintDetail()}}
  catch(e){if(st.detail&&st.detail.card===card){st.detail.data={error:e&&e.message&&e.message!=='offline'?e.message:T('读取失败。','讀取失敗。','Could not load.','โหลดไม่สำเร็จ','불러오지 못했습니다.','Tải thất bại.')};paintDetail()}}}
 function paintDetail(){const b=document.querySelector('.cp-detail .jcd');if(b&&st.detail)b.innerHTML=detailBody(st.detail.data)}

 // ---------- 画 ----------
 /* 卡册性能（2026-12-17）：
    ① 每次 paint 都会重画整页，原来 70 张卡全部重新挂载（每张都要生成遮罩），开关详情就卡半秒。现在已挂好的卡按 key+内容 缓存，重画时把旧节点直接搬回去。
    ② 卡只在滚到屏幕附近时才挂载。
    ③ 卡册缩略图不再每帧一起晃动（原来每帧要读写全部卡的位置和光照），平时静止，鼠标放上去只算这一张的倾斜。 */
 const thumbs=new Map();let thumbIO=null;
 const sig=c=>c.key+'|'+(c.count||1)+'|'+(c.rarity||'')+'|'+(c.dup?1:0);
 function thumbMount(host,b){
  if(!matchMedia('(hover:hover)').matches){   // 手机/触屏：卡册缩略图只画平面静态卡，不做 3D 厚度、光晕、镭射和循环动画；点开详情才显示 3D（2026-12-17 手机卡顿反馈）
   host.classList.remove('tw','t-0','t-1','t-2','t-3');host.classList.add('tw','t-'+(b.t??1),'cp-thumb','cp-flat');
   host.innerHTML=`<div class="jsc"><div class="jc3 c-${b.r}">${b.html}</div></div>`;return}
  const edges=Array.from({length:4},(_,k)=>`<div class="jed" style="transform:translateZ(${-(k+1)*1.7}px);background:linear-gradient(rgba(0,0,0,${(k*.14).toFixed(2)}),rgba(0,0,0,${(k*.14).toFixed(2)})),var(--edge)"></div>`).join('');   // 电脑卡册：厚度 4 层（详情仍是 8 层）
  host.classList.remove('tw','t-0','t-1','t-2','t-3');host.classList.add('tw','t-'+(b.t??1),'cp-thumb','cp-pc');
  host.innerHTML=`<div class="jsc"><div class="jfl"></div><div class="jc3 c-${b.r}"><div class="jgl"></div>${edges}${b.html}</div></div>`;
  const H=window.GUILDKIT_HOLO,cf=host.querySelector('.cf'),c3=host.querySelector('.jc3');
  try{H.fx(cf,{r:b.r,img:b.img}).then(t=>host.style.setProperty('--tint',t))}catch(_){}
  try{H.light(cf,4,9)}catch(_){}c3.style.transform='translateY(-3px) rotateX(4deg) rotateY(9deg)';
  if(!matchMedia('(hover:hover)').matches)return;
  const o={rx:4,ry:9,y:-3,tx:0,ty:0,on:false,raf:0};
  const step=()=>{const trx=o.on?-o.ty*16:4,try_=o.on?o.tx*22:9,ty=o.on?-6:-3;o.rx+=(trx-o.rx)*.18;o.ry+=(try_-o.ry)*.18;o.y+=(ty-o.y)*.18;
   c3.style.transform=`translateY(${o.y.toFixed(2)}px) rotateX(${o.rx.toFixed(2)}deg) rotateY(${o.ry.toFixed(2)}deg)`;try{H.light(cf,o.rx,o.ry)}catch(_){}
   o.raf=(o.on||Math.abs(trx-o.rx)+Math.abs(try_-o.ry)>.05)?requestAnimationFrame(step):0};
  host.addEventListener('pointermove',e=>{const r=c3.getBoundingClientRect();o.tx=Math.max(-1,Math.min(1,(e.clientX-(r.left+r.width/2))/(r.width/2)));o.ty=Math.max(-1,Math.min(1,(e.clientY-(r.top+r.height/2))/(r.height/2)));o.on=true;if(!o.raf)o.raf=requestAnimationFrame(step)});
  host.addEventListener('pointerleave',()=>{o.on=false;if(!o.raf)o.raf=requestAnimationFrame(step)})}
 function paint(){
  const v=view();if(!v||route()!=='cards')return;const top=window.scrollY;
  const keep=new Map();v.querySelectorAll('.cp-grid [data-cp-card][data-sig]').forEach(el=>keep.set(el.dataset.sig,el));
  const keepR=new Map();v.querySelectorAll('[data-sc-ring][data-on],[data-sc-oring][data-on]').forEach(el=>keepR.set(el.dataset.sig,el));
  const keepM=new Map();v.querySelectorAll('[data-sc-mini] .jcell[data-on]').forEach(el=>keepM.set(el.parentElement.dataset.scMini,el));
  v.innerHTML=page();
  v.querySelectorAll('[data-sc-ring],[data-sc-oring]').forEach(el=>{const o=keepR.get(el.dataset.sig);if(o)el.replaceWith(o)});
  v.querySelectorAll('[data-sc-mini] .jcell').forEach(el=>{const o=keepM.get(el.parentElement.dataset.scMini);if(o)el.replaceWith(o)});
  v.querySelectorAll('.cp-grid [data-cp-card]').forEach(el=>{const c=st.data&&st.data.cards.find(x=>x.key===el.dataset.cpCard);if(!c)return;const k=sig(c),old=keep.get(k);
   if(old){el.replaceWith(old);keep.delete(k)}else el.dataset.sig=k});
  window.scrollTo(0,top);
  if(!st.ready||!st.data)return;const F=window.GUILDKIT_FACES;
  const pc=v.querySelector('.cp-packart');if(pc){const R=Math.min(3,(devicePixelRatio||1)*1.2),art=GUILDKIT_ART.pack(R,5);pc.width=art.width;pc.height=art.height;pc.getContext('2d').drawImage(art,0,0);}
  if(!thumbIO)thumbIO=new IntersectionObserver(es=>es.forEach(e=>{if(!e.isIntersecting)return;const el=e.target;thumbIO.unobserve(el);if(el.dataset.mounted)return;
   const c=st.data&&st.data.cards.find(x=>x.key===el.dataset.cpCard);if(!c)return;el.dataset.mounted='1';try{thumbMount(el,window.GUILDKIT_FACES.build(c))}catch(err){console.error(err)}}),{rootMargin:'600px 0px'});
  v.querySelectorAll('.cp-grid [data-cp-card]').forEach(el=>{if(!el.dataset.mounted)thumbIO.observe(el)});
  scMount(v);
  const big=v.querySelector('[data-cp-big]');if(big&&st.detail)F.mount(big,F.build(st.detail.card));
  const gb=v.querySelector('[data-cp-gbig]');if(gb&&st.gv!=null&&st.data.gifts[st.gv])F.mount(gb,F.build(giftCard(st.data.gifts[st.gv])));
 }
 async function draw(n){
  const c=cost(n);if(c.pay&&!st.confirm){st.confirm={n,...c};paint();return}
  st.confirm=null;st.busy=true;st.msg='';paint();
  try{const r=await siteApi('cards-draw',{count:n});st.busy=false;st.packOpen=true;paint();
   const F=window.GUILDKIT_FACES;
   GUILDKIT_PACK.open(r.cards.map(F.build),{onClose:()=>{st.packOpen=false;st.tab='book';st.filter='all';st.sub='';st.rar='';if(r.silver){const sv=r.silver>=1e6?r.silver/1e6+'M':r.silver/1e3+'K';st.toast=T(`银币卡 +${sv} 已存入⟦coin⟧`,`銀幣卡 +${sv} 已存入⟦coin⟧`,`Silver card +${sv} added to ⟦coin_en⟧`,`การ์ดเงิน +${sv} เข้าบัญชีแล้ว`,`실버 카드 +${sv} 지급 완료`,`Thẻ bạc +${sv} đã cộng vào coin`)}window.scrollTo(0,0);load(true)}});
   load(true)}
  catch(e){st.busy=false;st.msg=e&&e.message&&e.message!=='offline'?e.message:T('没抽成，请稍后再试。','沒抽成，請稍後再試。','The pull did not go through. Please try again later.','เปิดไม่สำเร็จ โปรดลองใหม่ภายหลัง','뽑기에 실패했습니다. 잠시 후 다시 시도하세요.','Mở thất bại, vui lòng thử lại sau.');paint()}
 }

 document.addEventListener('click',e=>{
  if(route()!=='cards'||st.packOpen)return;const q=s=>e.target.closest(s);
  if(q('[data-cp-refresh]')){st.error='';loadKit();return load()}
  if(st.gv!=null){if(q('[data-cp-gnext]')){const gs=st.data.gifts||[];if(st.gv<gs.length-1){st.gv++;paint()}else{const ids=gs.map(g=>g.id);st.gv=null;st.data.gifts=[];st.tab='book';st.filter='all';st.sub='';st.rar='';paint();siteApi('cards-gift-seen',{ids}).catch(()=>{}).then(()=>load(true))}}return}
  if(q('[data-cp-inbox]')){st.gv=0;st.toast='';paint();return}
  if(sc.other&&!st.detail){if(q('[data-sc-x]')||e.target.matches('[data-sc-modal]')){sc.other=null;paint()}return}
  if(st.tab==='show'&&!st.detail){
   if(q('[data-sc-edit]')){sc.edit=true;sc.sel=(sc.me?sc.me.cards:[]).map(c=>c.key);sc.err='';paint();return}
   if(q('[data-sc-cancel]')){sc.edit=false;sc.err='';paint();return}
   if(q('[data-sc-save]'))return scSave();
   const fl=q('[data-sc-flt]');if(fl){sc.flt=fl.dataset.scFlt;paint();return}
   const mi=q('[data-sc-mini]');if(mi){const k=mi.dataset.scMini,i=sc.sel.indexOf(k);if(i>=0)sc.sel.splice(i,1);else if(sc.sel.length<10)sc.sel.push(k);else sc.err=T('最多 10 张。','最多 10 張。','Up to 10 cards.','สูงสุด 10 ใบ','최대 10장.','Tối đa 10 thẻ.');paint();return}
   const up=q('[data-sc-up]');if(up){const i=+up.dataset.scUp;if(i>0){[sc.sel[i-1],sc.sel[i]]=[sc.sel[i],sc.sel[i-1]];paint()}return}
   const dl=q('[data-sc-del]');if(dl){sc.sel.splice(+dl.dataset.scDel,1);paint();return}
   if(q('[data-sc-find]')){sc.q=document.querySelector('[data-sc-q]')?.value||'';return scOpen(sc.q)}
  }
  if(st.detail){
   if(q('[data-cp-gift-open]')){st.detail.form={to:'',msg:'',err:'',busy:false};paintDetail();document.querySelector('[data-cp-gto]')?.focus();return}
   if(q('[data-cp-gift-cancel]')){st.detail.form=null;paintDetail();return}
   if(q('[data-cp-gift-send]'))return sendGift();
   if(q('[data-cp-fl-use]'))return flAct('cards-freeloot-use',{key:st.detail.card.key,activity:document.querySelector('[data-cp-fl-act]')?.value||''});
   const fc=q('[data-cp-fl-cancel]');if(fc)return flAct('cards-freeloot-cancel',{use:fc.dataset.cpFlCancel});
   if(q('[data-cp-dclose]')||e.target.matches('.cp-modal')){st.detail=null;paint()}return}
  const sy=q('[data-cp-style]');if(sy&&!sy.disabled){setStyle(sy.dataset.cpStyle);return}
  if(st.confirm){if(q('[data-cp-ok]'))return draw(st.confirm.n);if(q('[data-cp-cancel]')||e.target.matches('.rf-modal')){st.confirm=null;paint()}return}
  const t=q('[data-cp-tab]');if(t){st.tab=t.dataset.cpTab;st.msg='';st.toast='';paint();return}
  const f=q('[data-cp-filter]');if(f){st.filter=f.dataset.cpFilter;st.sub='';st.rar='';paint();return}
  const sb=q('[data-cp-sub]');if(sb){st.sub=sb.dataset.cpSub;st.rar='';paint();return}
  const rb=q('[data-cp-rar]');if(rb){st.rar=rb.dataset.cpRar;paint();return}
  const d=q('[data-cp-draw]');if(d&&!d.disabled){draw(Number(d.dataset.cpDraw));return}
  const c=q('[data-cp-card]');if(c)openDetail(c.dataset.cpCard);
 });
 document.addEventListener('keydown',e=>{
  if(route()==='cards'&&e.key==='Enter'&&e.target.matches?.('[data-sc-q]')){sc.q=e.target.value;scOpen(sc.q);return}
  if(route()!=='cards'||st.packOpen||e.key!=='Escape')return;
  if(st.gv!=null)return;      // 赠卡要点按钮收下
  if(st.detail){st.detail=null;paint()}else if(sc.other){sc.other=null;paint()}else if(st.confirm){st.confirm=null;paint()}
 });

 const navIcon='<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="6" y="3" width="12" height="18" rx="2"/><path d="M9 7h6M9 17h6"/></svg>';
 const allowed=()=>!!(window.__viewer&&window.__viewer.cards);      // 2026-12-17：正式先只对后台管理员开放，成员看不到入口
 function homeCard(){
  const v=view();if(!v||route()!=='home'||desktop.matches||!(typeof s!=='undefined'&&s.logged))return;
  if(!allowed()){v.querySelector('[data-cp-home]')?.remove();return}
  if(v.querySelector('[data-cp-home]'))return;
  const a=document.createElement('a');a.href='#cards';a.dataset.cpHome='1';a.className='rf-homelink';
  a.innerHTML=`<b>${T('战卡','戰卡','Battle Cards','การ์ดศึก','배틀 카드','Thẻ chiến')}</b><span>${T('参加 MASS 送抽卡券','參加 MASS 送抽卡券','Join MASS to earn pack tickets','เข้าร่วม MASS รับตั๋วซองการ์ด','MASS 참여 시 카드팩 티켓 지급','Tham gia MASS nhận vé gói thẻ')}</span><i>→</i>`;v.prepend(a);
 }
 function addNav(){
  const nav=document.getElementById('nav');if(!nav||nav.hidden||!(typeof s!=='undefined'&&s.logged))return;
  let a=nav.querySelector('[data-cp-nav]');
  if(!allowed()){a?.remove();homeCard();return}
  if(!desktop.matches){a?.remove();homeCard();return}
  if(!a){a=document.createElement('a');a.href='#cards';a.dataset.cpNav='1';a.innerHTML=`<i>${navIcon}</i><span>${T('战卡','戰卡','Battle Cards','การ์ดศึก','배틀 카드','Thẻ chiến')}</span>`;
   const after=nav.querySelector('[data-au-nav]')||nav.querySelector('[data-rf-nav]')||nav.querySelector('a[href="#award"]')||nav.querySelector('a[href="#regear"]');after?after.after(a):nav.appendChild(a);dispatchEvent(new Event('resize'))}
  {const sp=a.querySelector('span'),lb=T('战卡','戰卡','Battle Cards','การ์ดศึก','배틀 카드','Thẻ chiến');if(sp&&sp.textContent!==lb)sp.textContent=lb}     // 切换语言后入口文字跟着变
  const active=route()==='cards';
  if(a.classList.contains('active')!==active){a.classList.toggle('active',active);if(active)nav.querySelectorAll('a.active').forEach(x=>{if(x!==a)x.classList.remove('active')});dispatchEvent(new Event('resize'))}
 }
 const prev=render;
 render=()=>{
  if(route()==='blindbox'){location.replace('#home');return}     // 盲盒已封，不再跳拆卡
  prev();
  if(typeof s!=='undefined'&&s.logged&&route()==='cards'&&window.__viewer&&!allowed()){location.replace('#home');return}
  if(typeof s!=='undefined'&&s.logged&&route()==='cards'){loadKit();paint();addNav();if(!st.data&&!st.loading)load();else if(st.data&&Date.now()-st.loadedAt>8000&&!st.loading&&!st.busy&&!st.packOpen)load(true)}else addNav()};
 addEventListener('hashchange',()=>setTimeout(addNav,0));
 desktop.addEventListener?.('change',addNav);
 const nav=document.getElementById('nav');if(nav)new MutationObserver(addNav).observe(nav,{childList:true});
 setTimeout(()=>{addNav();if(route()==='cards')render()},900);
})();


/* 个性 ID · 泡泡款：名字拆成一个个字母，每个字母一种马卡龙渐变（2026-12-17） */
window.GUILDKIT_BUB=t=>{const P=[['#ffe680','#ff9a1f'],['#ffb3d4','#ff4f9a'],['#b4f2d2','#1fc48a'],['#d9c8ff','#8a63ff'],['#bfe7ff','#2fa3ff'],['#ffec99','#f5b800'],['#ffc9b5','#ff6a3d'],['#ccf7b0','#5cc43a']];
 const e=c=>c.replace(/[&<>"']/g,m=>'&#'+m.charCodeAt(0)+';');return [...String(t||'')].map((c,i)=>`<i class="bl" data-c="${e(c)}" style="--ba:${P[i%8][0]};--bb:${P[i%8][1]}">${e(c)}</i>`).join('')};

(()=>{
 if(!window.GUILDKIT_CLOUD_MODE)return;
 let map=null,at=0,busy=false;const NSK=['E','X','L','bubble','glitch','blaze','d1','d5','d10','d20','d20k','d20g','d20n','d20i','d20p'];
 const logged=()=>typeof s!=='undefined'&&s.logged;
 async function get(){if(busy||!logged())return;busy=true;try{map=(await siteApi('card-styles')).styles||{};at=Date.now()}catch(e){map=map||{}}busy=false;deco()}
 function deco(){if(!map)return;
  document.querySelectorAll('.slot-id .slot-name:not(.jns)').forEach(el=>{const chip=el.closest('.slot-id'),x=map[String(chip?.title||el.textContent||'').trim().toLowerCase()],key=x?x.s:'';
   if(el.dataset.ns===key)return;el.classList.remove(...NSK.map(k=>'ns-'+k));chip?.querySelector(':scope>.ns-badge')?.remove();
   if(el.dataset.ns==='bubble')el.textContent=el.textContent;
   if(x){el.classList.add('ns-'+x.s);if(x.s==='bubble')el.innerHTML=window.GUILDKIT_BUB(el.textContent)}
   el.dataset.ns=key})}
 new MutationObserver(()=>{if(!document.querySelector('.slot-id .slot-name:not(.jns):not([data-ns])'))return;if(!map||Date.now()-at>120000)get();else deco()}).observe(document.body,{childList:true,subtree:true});
 window.GUILDKIT_NS={refresh(){at=0;document.querySelectorAll('.slot-id .slot-name[data-ns]').forEach(el=>delete el.dataset.ns);get()}};
})();


/* 我的 MASS 武器（真数据，2026-12-22 从「我的」搬到 MASS 页：平时一条摘要，点“管理”展开）：成员自己填 主玩(最多3把，按熟练度排) + 可补位(最多3把)，按“保存”才生效。
   管理员在后台 MASS 点开成员时看到这两栏。数据：GET/POST /api/mass-weapons（身份只取登录会话）。没填的人在 MASS 页和首页各有一句轻提示。 */
(()=>{
 if(!window.GUILDKIT_CLOUD_MODE)return;
 const route=()=>location.hash.slice(1).split('?')[0]||'home';
 const esc=v=>String(v??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
 const MAX=3,ROLE_TABS=[['','全部'],['tank','坦克'],['support','辅助'],['dps','输出'],['healer','奶妈'],['battle_mount','战坐']];
 const st={who:'',saved:null,main:[],fill:[],loading:false,error:'',busy:false,msg:'',pick:null,open:false,filter:{role:'',family:'',q:''}};
 const pool=()=>{const list=(window.WEAPON_CATALOG?.weapons||[]).map(w=>({id:w.id,name:w.names[languages.indexOf(lang)]||w.names[2]||w.names[0],aliases:[...(w.names||[]),...(w.aliases||[])],roles:w.roles||[],family:w.family}));list.push({id:'BATTLE_MOUNT',name:mtr('战争坐骑'),aliases:['战坐','战争坐骑'],roles:['battle_mount'],family:''});return list};
 const famName=id=>(window.WEAPON_CATALOG?.families||[]).find(f=>f.id===id)?.names[languages.indexOf(lang)]||'';
 const known=id=>pool().some(w=>w.id===id);
 const nameOf=id=>id==='BATTLE_MOUNT'?mtr('战争坐骑'):(window.WEAPON_CATALOG?.weapons||[]).find(w=>w.id===id)?.names[languages.indexOf(lang)]||id;
 const img=id=>{const i=typeof weaponIndex==='function'?weaponIndex(id):-1;return i>=0?`<img src="${esc(wi(i))}" alt="" loading="lazy">`:'<span class="mw-noimg">◇</span>'};
 const battles=id=>(typeof realProfile!=='undefined'&&realProfile?.weapons||[]).find(w=>w.id===id)?.attendance||0;
 const dirty=()=>!!st.saved&&(JSON.stringify(st.main)!==JSON.stringify(st.saved.main)||JSON.stringify(st.fill)!==JSON.stringify(st.saved.fill));
 const empty=()=>!!st.saved&&!st.saved.main.length&&!st.saved.fill.length;
 const say=m=>{const el=document.getElementById('toast');if(!el)return;el.textContent=m;el.hidden=false;clearTimeout(say.t);say.t=setTimeout(()=>el.hidden=true,3500)};
 async function load(){
  const who=window.__viewer?.id||'';if(!who||st.loading)return;
  st.loading=true;st.error='';st.who=who;
  try{const d=await siteApi('mass-weapons');if((window.__viewer?.id||'')!==who)return;st.who=who;st.saved={main:d.main||[],fill:d.fill||[],updated:d.updated};st.main=[...st.saved.main];st.fill=[...st.saved.fill]}
  catch(e){st.error=e?.message&&e.message!=='offline'?e.message:'读取失败，请稍后刷新。'}
  finally{st.loading=false;paint()}
 }
 function rowHtml(list,id,i){
  const n=battles(id),main=list==='main';
  return mtr`<li class="mw-row">${main?`<i class="mw-no">${'①②③'[i]}</i>`:''}${img(id)}<span class="mw-name"><b>${esc(nameOf(id))}</b><small>${n?mtr`战报 ${n} 次`:mtr('战报里还没有')}</small></span>
   <span class="mw-ops">${main?mtr`<button type="button" data-mw-up="${i}" aria-label="往前排" ${i?'':'disabled'}>↑</button><button type="button" data-mw-down="${i}" aria-label="往后排" ${i<st.main.length-1?'':'disabled'}>↓</button>`:''}<button type="button" data-mw-del="${list}:${i}" aria-label="移除">×</button></span></li>`;
 }
 function colHtml(list){
  const ids=st[list],main=list==='main';
  const add=ids.length<MAX?`<li><button type="button" class="mw-add" data-mw-add="${list}">＋ ${main?mtr('添加主玩武器'):mtr('添加可补位武器')} <small>${ids.length}/${MAX}</small></button></li>`:'';
  return `<div class="mw-col mw-${list}"><h4>${main?mtr('主玩武器'):mtr('可补位武器')}<small>${main?mtr('按熟练度排，最熟的放第一'):mtr('能临时顶上的，不排名')}</small></h4><ul>${ids.map((id,i)=>rowHtml(list,id,i)).join('')}${add}</ul></div>`;
 }
 function cardHtml(){
  if(!st.saved)return mtr`<section class="mw-card"><div class="mw-head"><h3>我的 MASS 武器</h3></div><p class="mw-hint">${st.error?esc(mtr(st.error)):mtr('正在读取…')}</p></section>`;
  const hasBattles=(typeof realProfile!=='undefined'&&realProfile?.weapons||[]).some(w=>w.attendance>0&&known(w.id));
  const note=st.msg?esc(mtr(st.msg)):dirty()?mtr('<b>还没保存</b>，按“保存”后管理员才看得到。'):empty()?mtr('还没填写。管理员排人时会参考这里，花 1 分钟填一下。'):st.saved.updated?mtr('已保存 · 管理员排人时会参考。'):'';
  return mtr`<section class="mw-card${empty()&&!dirty()?' is-empty':''}"><div class="mw-head"><h3>我的 MASS 武器</h3><div class="mw-actions"><button type="button" data-mw-fill ${hasBattles&&!st.busy?'':'disabled'} title="按战报里出勤最多的武器预填，保存前可以再改">从我的战报带入</button><button type="button" class="mw-save" data-mw-save ${dirty()&&!st.busy?'':'disabled'}>${st.busy?mtr('保存中…'):mtr('保存')}</button></div></div>
   <div class="mw-cols">${colHtml('main')}${colHtml('fill')}</div><p class="mw-hint">${note}</p></section>`;
 }
 function paint(){
  if(route()==='mass')paintMass();
  if(route()==='home')nudge();
  if(st.pick)pickerPaint();
 }
 // MASS 页：场次信息下面一条“我的武器”，点“管理”展开编辑卡（电脑浮在名单上面，不挤名单）；没有开放的 MASS 时直接显示编辑卡
 const chip=(id,i,main)=>`<span class="mw-chip" title="${esc(nameOf(id))}">${main?`<i>${'①②③'[i]}</i>`:''}${img(id)}<b>${esc(nameOf(id))}</b></span>`;
 function barHtml(){
  const none=empty()&&!dirty(),lab={t:tr('我的 MASS 武器','我的 MASS 武器','My MASS weapons','อาวุธ MASS ของฉัน','내 MASS 무기','Vũ khí MASS của tôi'),m:tr('主玩','主玩','Main','หลัก','주력','Chính'),f:tr('补位','補位','Fill','สำรอง','대체','Dự bị'),o:tr('管理','管理','Manage','จัดการ','관리','Quản lý'),c:tr('收起','收起','Close','ปิด','닫기','Đóng'),w:tr('去填写','去填寫','Fill in','กรอก','작성하기','Điền ngay'),n:tr('还没填写，管理员排人时会参考这里','還沒填寫，管理員排人時會參考這裡','Not filled in yet – admins use this when building teams','ยังไม่ได้กรอก แอดมินใช้ข้อมูลนี้จัดทีม','아직 작성하지 않았습니다. 운영진이 편성할 때 참고합니다','Chưa điền – quản trị viên dựa vào đây để xếp đội'),u:tr('还没保存','還沒儲存','Not saved','ยังไม่บันทึก','저장 안 됨','Chưa lưu')};
  const grp=(k,n)=>st[k].length?`<span class="mw-grp mw-g-${k}"><small>${n}</small>${st[k].map((id,i)=>chip(id,i,k==='main')).join('')}</span>`:'';
  return `<div class="mw-bar${none?' is-empty':''}"><strong>${lab.t}</strong><div class="mw-bar-list">${none?`<span class="mw-bar-none">${lab.n}</span>`:grp('main',lab.m)+grp('fill',lab.f)}</div>${dirty()?`<em>${lab.u}</em>`:''}<button type="button" data-mw-open aria-expanded="${st.open}">${st.open?lab.c:none?lab.w:lab.o}</button></div>`;
 }
 function paintMass(){
  const view=document.getElementById('view');if(!view)return;
  const none=view.querySelector(':scope>.mass-none'),at=none||view.querySelector(':scope>.pc-top')||view.querySelector(':scope>.mx-info');
  if(!at||(!none&&!st.saved&&!st.error)){view.querySelector(':scope>.mw-dock')?.remove();return}
  const html=none||!st.saved?cardHtml():barHtml()+(st.open?cardHtml():'');
  let el=view.querySelector(':scope>.mw-dock');
  if(!el){el=document.createElement('div');el.className='mw-dock';none?at.before(el):at.after(el)}
  if(el.__html!==html){el.__html=html;el.innerHTML=html}
 }
 function nudge(){
  const view=document.getElementById('view');if(!view)return;
  let el=view.querySelector('.mw-nudge');
  if(!empty()){el?.remove();return}
  if(el)return;
  el=document.createElement('a');el.className='mw-nudge';el.href='#mass';el.innerHTML=mtr('<b>还没填写「我的 MASS 武器」</b><span>告诉管理员你主玩和能补位的武器，排人时会参考 ›</span>');
  const at=view.querySelector(':scope>.home-top')||view.querySelector(':scope>.welcome-v4,:scope>.welcome-card');at?at.after(el):view.append(el);
 }
 // ---- 选武器：沿用武器库的 岗位分类 / 武器系列 / 搜索 ----
 function pickerList(){
  const f=st.filter,q=f.q.trim().toLowerCase(),used=new Set([...st.main,...st.fill]);
  const list=pool().filter(w=>(!f.role||w.roles.includes(f.role))&&(!f.family||w.family===f.family)&&(!q||[w.id,w.name,...w.aliases].some(x=>String(x).toLowerCase().includes(q))));
  if(!list.length)return mtr('<p class="mw-hint">没有匹配的武器</p>');
  return `<div class="mw-pick-grid">${list.map(w=>{const where=st.main.includes(w.id)?mtr('已在主玩'):st.fill.includes(w.id)?mtr('已在补位'):'',n=battles(w.id);
   return `<button type="button" class="mw-pick" data-mw-choose="${esc(w.id)}" ${where?'disabled':''}>${img(w.id)}<span><b>${esc(w.name)}</b><small>${where||[famName(w.family),n?mtr`战报 ${n} 次`:''].filter(Boolean).join(' · ')||'&nbsp;'}</small></span></button>`}).join('')}</div>`;
 }
 function pickerPaint(){
  const body=document.getElementById('dialogBody'),grid=body?.querySelector('[data-mw-grid]');
  if(grid)grid.innerHTML=pickerList();
  body?.querySelectorAll('[data-mw-role]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.mwRole===st.filter.role)));
 }
 function openPicker(list,keep=false){
  st.pick=list;if(!keep)st.filter={role:'',family:'',q:''};modalType='mass-weapons';
  const fams=(window.WEAPON_CATALOG?.families||[]).map(f=>`<option value="${esc(f.id)}">${esc(f.names[languages.indexOf(lang)]||f.names[2])}</option>`).join('');
  modal(mtr`<div class="mw-picker"><h2>${list==='main'?mtr('添加主玩武器'):mtr('添加可补位武器')}</h2><div class="catalog-role-tabs mw-roles">${ROLE_TABS.map(([r,n])=>`<button type="button" data-mw-role="${r}" aria-pressed="${r===''}">${mtr(n)}</button>`).join('')}</div>
   <div class="mw-tools"><select data-mw-family aria-label="武器系列"><option value="">全部系列</option>${fams}</select><input type="search" data-mw-q autocomplete="off" placeholder="搜索武器或俗称，如奶锤"></div><div data-mw-grid>${pickerList()}</div></div>`);
 }
 const dialog=document.getElementById('dialog');
 dialog?.addEventListener('close',()=>{if(st.pick){st.pick=null;if(modalType==='mass-weapons')modalType=''}});
 document.addEventListener('input',e=>{const q=e.target.closest?.('[data-mw-q]');if(q&&st.pick){st.filter.q=q.value;pickerPaint()}});
 document.addEventListener('change',e=>{const f=e.target.closest?.('[data-mw-family]');if(f&&st.pick){st.filter.family=f.value;pickerPaint()}});
 document.addEventListener('click',async e=>{
  const t=e.target.closest?.('[data-mw-add],[data-mw-up],[data-mw-down],[data-mw-del],[data-mw-fill],[data-mw-save],[data-mw-role],[data-mw-choose],[data-mw-open]');
  if(!t){if(st.open&&!dirty()&&route()==='mass'&&!e.target.closest?.('.mw-dock,dialog')){st.open=false;paint()}return}
  const d=t.dataset;st.msg='';
  if('mwOpen' in d){st.open=!st.open;paint();return}
  if('mwAdd' in d){openPicker(d.mwAdd);return}
  if('mwRole' in d){st.filter.role=d.mwRole;pickerPaint();return}
  if('mwChoose' in d){const list=st.pick,id=d.mwChoose;if(list&&st[list].length<MAX&&!st.main.includes(id)&&!st.fill.includes(id))st[list].push(id);st.pick=null;dialog?.close();paint();return}
  if('mwUp' in d||'mwDown' in d){const i=Number(d.mwUp??d.mwDown),j='mwUp' in d?i-1:i+1;if(j<0||j>=st.main.length)return;[st.main[i],st.main[j]]=[st.main[j],st.main[i]];paint();return}
  if('mwDel' in d){const [list,i]=d.mwDel.split(':');st[list].splice(Number(i),1);paint();return}
  if('mwFill' in d){
   const ranked=(realProfile?.weapons||[]).filter(w=>w.attendance>0&&known(w.id)).sort((a,b)=>b.attendance-a.attendance).map(w=>w.id);
   if(!ranked.length){say(mtr('战报里还没有你的武器记录'));return}
   st.main=ranked.slice(0,MAX);st.fill=ranked.slice(MAX,MAX*2);st.msg='已按战报出勤次数预填，确认无误后按“保存”。';paint();return}
  if('mwSave' in d){
   if(!dirty()||st.busy)return;st.busy=true;paint();
   try{const r=await siteApi('mass-weapons',{main:st.main,fill:st.fill});st.saved={main:r.main||[],fill:r.fill||[],updated:r.updated};st.main=[...st.saved.main];st.fill=[...st.saved.fill];st.open=false;say(empty()?mtr('已清空我的 MASS 武器'):mtr('已保存，管理员排人时能看到'))}
   catch(err){st.msg=err?.message&&err.message!=='offline'?err.message:'保存失败，请稍后再试。'}
   finally{st.busy=false;paint()}
  }
 });
 const prev=render;
 render=()=>{prev();
  if(typeof s==='undefined'||!s.logged)return;
  const who=window.__viewer?.id||'';
  if(who&&who!==st.who&&!st.loading){st.saved=null;st.main=[];st.fill=[];load();}
  if(route()!=='mass')st.open=false;
  if(route()==='mass'||route()==='home')paint()};
 setTimeout(()=>{if(route()==='mass'||route()==='home')render()},900);
})();

/* 捐精 · Focus Donate：成员自报专注、装备、装等、件数并附截图，直接计入；本周/本月/全部排行（2026-12-16 Claude） */
(()=>{
 if(!window.GUILDKIT_CLOUD_MODE)return;
 const mq=matchMedia('(min-width:1024px)');
 const view=()=>document.getElementById('view');
 const route=()=>location.hash.slice(1).split('?')[0]||'home';
 const esc=v=>String(v??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
 const T=(...a)=>typeof tr==='function'?tr(...a):a[0];      // 2026-12-18 审查：捐精页补多语言（简,繁,英,泰,韩,越）
 const num=n=>Number(n||0).toLocaleString('zh-CN');
 const when=ts=>new Date(ts*1000).toLocaleString('zh-CN',{timeZone:'Asia/Shanghai',hour12:false,month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit'});
 const PERIOD={get week(){return T('本周','本週','This week','สัปดาห์นี้','이번 주','Tuần này')},get month(){return T('本月','本月','This month','เดือนนี้','이번 달','Tháng này')},get all(){return T('全部','全部','All time','ทั้งหมด','전체','Tất cả')}};
 const LEVELS=['8','9','10','11'];      // 装备等级按等效等级填 T8~T11；存成 T8 底子 8.0~8.3，图标照这个取
 const lv=v=>{const n=Number(v)||8;return {tier:8,ench:Math.max(0,n-8)}};
 const tierLabel=(t,e)=>t?`T${t+(e||0)}`:'';
 const icon=(id,t,e,size=64)=>id&&t?`https://render.albiononline.com/v1/item/${encodeURIComponent('T'+t+'_'+id+(e?'@'+e:''))}.png?size=${size}`:'';
 const st={data:null,loading:false,busy:false,error:'',msg:'',period:'week',form:{focus:'',equip:'',id:'',level:'8',qty:'1'},shots:[],sug:[],sugAt:-1,sugOpen:false};
 const MAX=()=>st.data?.max_images||3;
 // 2026-12-21 截图改存后端本库，按需取回（和拍卖图片一样）；老的 KOOK 地址已被清掉，显示“已失效”
 const fdPics={},fdAsked={};
 function fdPic(u){if(!/^local:/.test(u))return '';if(fdPics[u])return fdPics[u];if(!fdAsked[u]){fdAsked[u]=1;siteApi('focus-image?id='+encodeURIComponent(u)).then(r=>{fdPics[u]=r.data;document.querySelectorAll('[data-fd-pic]').forEach(el=>{if(el.dataset.fdPic!==u)return;const a=document.createElement('a');a.href=r.data;a.target='_blank';a.rel='noopener';a.className='fd-pic';a.title=el.title;const im=document.createElement('img');im.src=r.data;im.alt='';a.append(im);el.replaceWith(a)})}).catch(()=>{const el=document.querySelector(`[data-fd-pic="${CSS.escape(u)}"]`);if(el){el.classList.add('fd-pic-gone');el.textContent='×'}})}return ''}
 // ---- 装备名联想：官方译名表 ITEM_NAMES（简/繁/英/韩）+ 自己最近报过的 ----
 let catalog=null;
 function items(){
  if(catalog)return catalog;
  const t=window.ITEM_NAMES||{};
  catalog=Object.entries(t).map(([id,r])=>({id,zh:r[0],tw:r[1],en:r[2],ko:r[3],key:(r.join(' ')+' '+id).toLowerCase()}));
  return catalog;
 }
 function suggest(q){
  q=String(q||'').trim().toLowerCase();
  const mine=(st.data?.items||[]);
  if(!q)return mine.slice(0,8).map(zh=>items().find(x=>x.zh===zh)||{id:'',zh,en:''});
  const hit=items().filter(x=>x.key.includes(q));
  hit.sort((a,b)=>((b.zh.toLowerCase().startsWith(q)||b.en.toLowerCase().startsWith(q))-(a.zh.toLowerCase().startsWith(q)||a.en.toLowerCase().startsWith(q)))||(mine.includes(b.zh)-mine.includes(a.zh))||a.zh.length-b.zh.length);
  return hit.slice(0,8);
 }
 function sugHtml(){
  if(!st.sugOpen||!st.sug.length)return '';
  const {tier:t,ench:e}=lv(st.form.level);
  return `<ul class="fd-sug" role="listbox">${st.sug.map((x,i)=>`<li role="option" data-fd-pick="${i}" class="${i===st.sugAt?'on':''}">${x.id?`<img src="${icon(x.id,t,e,40)}" alt="" loading="lazy">`:'<i></i>'}<b>${esc(x.zh)}</b><small>${esc(x.en||'')}</small></li>`).join('')}</ul>`;
 }
 function paintSug(){const box=view()?.querySelector('.fd-equip');if(!box)return;box.querySelector('.fd-sug')?.remove();box.insertAdjacentHTML('beforeend',sugHtml())}
 function pick(i){const x=st.sug[i];if(!x)return;st.form.equip=x.zh;st.form.id=x.id||'';st.sugOpen=false;paint();view()?.querySelector('[data-fd-form] [name="qty"]')?.focus()}
 // ---- 截图：压缩成 JPEG 后传到图床，和奖励页同一套做法 ----
 async function decode(file){
  try{if(typeof createImageBitmap==='function'){const b=await createImageBitmap(file);return {src:b,w:b.width,h:b.height}}}catch(e){}
  const url=URL.createObjectURL(file);
  try{const img=await new Promise((ok,no)=>{const i=new Image();i.onload=()=>ok(i);i.onerror=()=>no(Error('decode'));i.src=url});return {src:img,w:img.naturalWidth,h:img.naturalHeight}}
  finally{setTimeout(()=>URL.revokeObjectURL(url),30000)}
 }
 async function squeeze(file){
  const d=await decode(file);if(!d.w||!d.h)throw Error('decode');
  let scale=Math.min(1,1400/Math.max(d.w,d.h)),q=0.82,blob=null;
  for(let i=0;i<14;i++){
   const c=document.createElement('canvas');c.width=Math.max(1,Math.round(d.w*scale));c.height=Math.max(1,Math.round(d.h*scale));
   const x=c.getContext('2d');x.fillStyle='#fff';x.fillRect(0,0,c.width,c.height);x.drawImage(d.src,0,0,c.width,c.height);
   blob=await new Promise(r=>c.toBlob(r,'image/jpeg',q));if(!blob)throw Error('decode');
   if(blob.size<=450*1024||(i>=8&&blob.size<=700*1024))break;
   if(q>0.5)q-=0.1;else scale*=0.8;
  }
  if(blob.size>700*1024)throw Error('toobig');
  const data=await new Promise((ok,no)=>{const f=new FileReader();f.onload=()=>ok(f.result);f.onerror=no;f.readAsDataURL(blob)});
  return {preview:URL.createObjectURL(blob),data};
 }
 async function addFiles(files){
  const list=[...files].filter(f=>!f.type||f.type.startsWith('image/')).slice(0,Math.max(0,MAX()-st.shots.length));
  if(!list.length&&files.length){st.error=T('截图最多 {n} 张。','截圖最多 {n} 張。','Up to {n} screenshots.','ภาพหน้าจอได้สูงสุด {n} ภาพ','스크린샷은 최대 {n}장입니다.','Tối đa {n} ảnh chụp màn hình.').replace('{n}',MAX());paint();return}
  for(const f of list){
   const shot={preview:'',url:'',err:'',busy:true};st.shots.push(shot);
   try{const r=await squeeze(f);shot.preview=r.preview;paint();shot.url=(await siteApi('focus-shot',{image:r.data})).url}
   catch(e){shot.err=e?.message==='toobig'?T('图片太大压不下来','圖片太大壓不下來','Image too large to compress','รูปใหญ่เกินไป บีบอัดไม่ได้','이미지가 너무 커서 압축할 수 없습니다','Ảnh quá lớn, không nén được'):e?.message==='decode'?T('读不出这张图片','讀不出這張圖片','Could not read this image','อ่านรูปนี้ไม่ได้','이 이미지를 읽을 수 없습니다','Không đọc được ảnh này'):(e?.message&&e.message!=='offline'?e.message:T('上传失败','上傳失敗','Upload failed','อัปโหลดไม่สำเร็จ','업로드 실패','Tải lên thất bại'))}
   shot.busy=false;paint();
  }
 }
 let seq=0;      // 2026-12-18 审查：快速切 本周/本月 时，只认最后一次请求的结果
 async function load(){
  const my=++seq,period=st.period;
  st.loading=true;st.error='';paint();
  try{const d=await siteApi('focus?period='+period);if(my!==seq)return;st.data=d}catch(e){if(my!==seq)return;st.error=e.message||T('读取失败，请稍后再试。','讀取失敗，請稍後再試。','Could not load. Please try again later.','โหลดไม่สำเร็จ โปรดลองใหม่ภายหลัง','불러오지 못했습니다. 잠시 후 다시 시도하세요.','Không tải được, vui lòng thử lại sau.')}
  st.loading=false;paint();
 }
 async function send(op,payload,ok,after){
  if(st.busy)return;st.busy=true;st.error='';st.msg='';paint();
  try{st.data=await siteApi(op,{...payload,period:st.period});st.msg=ok;after&&after()}
  catch(e){st.error=e.message||T('提交失败，请稍后再试。','提交失敗，請稍後再試。','Could not submit. Please try again later.','ส่งไม่สำเร็จ โปรดลองใหม่ภายหลัง','제출하지 못했습니다. 잠시 후 다시 시도하세요.','Gửi thất bại, vui lòng thử lại sau.')}
  st.busy=false;paint();
 }
 function board(d){
  const rows=d.board.map(r=>`<li class="fd-row${r.me?' is-me':''}${r.rank<=3?' top'+r.rank:''}"><b class="fd-rank">${r.rank}</b><span class="fd-name">${esc(r.name)}${r.me?`<em>${T('我','我','Me','ฉัน','나','Tôi')}</em>`:''}</span><span class="fd-num"><strong>${num(r.focus)}</strong><small>${num(r.qty)} ${T('件','件','pcs','ชิ้น','개','món')} · ${r.count} ${T('次','次','times','ครั้ง','회','lần')}</small></span></li>`).join('');
  return `<section class="fd-card fd-board"><div class="fd-bhead"><h3>${T('公会排行','公會排行','Guild ranking','อันดับกิลด์','길드 순위','Xếp hạng bang')}</h3><div class="fd-tabs">${Object.entries(PERIOD).map(([k,l])=>`<button type="button" data-fd-period="${k}" class="${st.period===k?'on':''}">${l}</button>`).join('')}</div></div>
   <p class="fd-guild">${PERIOD[st.period]} · ${T('全公会','全公會','Guild total','ทั้งกิลด์','길드 전체','Cả bang')} <b>${num(d.guild.focus)}</b> ${T('专注','專注','focus','โฟกัส','집중','focus')} · ${num(d.guild.qty)} ${T('件','件','pcs','ชิ้น','개','món')} · ${d.guild.people} ${T('人参与','人參與','members','คนร่วม','명 참여','người tham gia')}${d.my_rank?` · ${T('我排第','我排第','My rank','อันดับของฉัน','내 순위','Hạng của tôi')} <b>${d.my_rank}</b>`:''}</p>
   <ol>${rows||`<li class="fd-empty">${T('这段时间还没有人报捐精，来当第一个。','這段時間還沒有人報捐精，來當第一個。','No donations in this period yet. Be the first!','ยังไม่มีใครบริจาคในช่วงนี้ มาเป็นคนแรกกัน','이 기간에는 아직 기부가 없습니다. 첫 번째가 되어 보세요.','Chưa có ai quyên góp trong giai đoạn này, hãy là người đầu tiên.')}</li>`}</ol></section>`;
 }
 function shotsHtml(){
  const tiles=st.shots.map((s,i)=>`<div class="fd-shot${s.err?' bad':''}">${s.preview?`<img src="${s.preview}" alt="">`:''}${s.busy?`<span class="fd-shot-st">${T('上传中…','上傳中…','Uploading…','กำลังอัปโหลด…','업로드 중…','Đang tải lên…')}</span>`:s.err?`<span class="fd-shot-st">${esc(s.err)}</span>`:''}<button type="button" data-fd-unshot="${i}" title="${T('移除','移除','Remove','ลบ','삭제','Xóa')}">×</button></div>`).join('');
  const add=st.shots.length<MAX()?`<label class="fd-shot fd-shot-add"><input type="file" accept="image/*" multiple data-fd-file hidden><b>＋</b><span>${T('添加截图','添加截圖','Add screenshot','เพิ่มภาพหน้าจอ','스크린샷 추가','Thêm ảnh')}</span></label>`:'';
  return `<div class="fd-shots">${tiles}${add}</div><p class="fd-tip">${T('至少 1 张、最多 {n} 张：做装备时的专注消耗或成品截图。电脑上也可以直接 Ctrl+V 粘贴。','至少 1 張、最多 {n} 張：做裝備時的專注消耗或成品截圖。電腦上也可以直接 Ctrl+V 貼上。','1 to {n} screenshots of the focus used or the crafted gear. On PC you can paste with Ctrl+V.','1–{n} ภาพ: ภาพโฟกัสที่ใช้หรือของที่คราฟต์ บนคอมกด Ctrl+V วางได้','1~{n}장: 사용한 집중 또는 제작 결과 스크린샷. PC에서는 Ctrl+V로 붙여넣을 수 있습니다.','1–{n} ảnh: ảnh focus đã dùng hoặc đồ đã chế tạo. Trên máy tính có thể dán bằng Ctrl+V.').replace('{n}',MAX())}</p>`;
 }
 function page(){
  const d=st.data;
  const head=`<div class="fd-head"><div><h1>${T('捐精','捐精','Focus Donate','บริจาคโฟกัส','집중 기부','Quyên góp focus')}${T('1','1','','1','1','1')?' <small>Focus Donate</small>':''}</h1><p>${T('用自己的专注帮公会做装备后在这里登记，提交即计入统计和排行。24 小时内可以删掉自己报错的记录。','用自己的專注幫公會做裝備後在這裡登記，提交即計入統計和排行。24 小時內可以刪掉自己報錯的記錄。','After crafting gear for the guild with your own focus, log it here. It counts toward the stats and ranking right away. You can delete a wrong entry within 24 hours.','หลังใช้โฟกัสของตัวเองคราฟต์ของให้กิลด์ ให้มาบันทึกที่นี่ ส่งแล้วนับเข้าสถิติและอันดับทันที ลบรายการที่ผิดได้ภายใน 24 ชั่วโมง','자신의 집중으로 길드 장비를 만든 뒤 여기에 기록하세요. 제출하면 바로 통계와 순위에 반영됩니다. 잘못 올린 기록은 24시간 안에 삭제할 수 있습니다.','Sau khi dùng focus của mình chế tạo đồ cho bang, hãy ghi lại ở đây. Gửi xong sẽ được tính vào thống kê và xếp hạng ngay. Có thể xóa bản ghi sai trong 24 giờ.')}</p></div></div>`;
  if(!d)return `<div class="fd-page">${head}<section class="fd-card"><p class="fd-hint">${st.error?esc(st.error)+` <button type="button" class="fd-btn" data-fd-reload>${T('重试','重試','Retry','ลองใหม่','다시 시도','Thử lại')}</button>`:T('正在读取…','正在讀取…','Loading…','กำลังโหลด…','불러오는 중…','Đang tải…')}</p></section></div>`;
  const f=st.form,t=d.totals,{tier:ft,ench:fe}=lv(f.level);
  const ready=st.shots.length&&st.shots.every(s=>s.url&&!s.busy);
  const form=`<section class="fd-card fd-form"><h3>${T('登记一笔捐精','登記一筆捐精','Log a donation','บันทึกการบริจาค','기부 기록하기','Ghi một lần quyên góp')}</h3><form data-fd-form autocomplete="off">
   <label class="fd-equip">${T('装备','裝備','Gear','อุปกรณ์','장비','Trang bị')}<span class="fd-equip-in">${f.id?`<img src="${icon(f.id,ft,fe,64)}" alt="">`:''}<input name="equip" maxlength="40" placeholder="${T('输入名称搜索，例如 阔刃 / Claymore','輸入名稱搜尋，例如 闊刃 / Claymore','Search by name, e.g. Claymore','พิมพ์ชื่อเพื่อค้นหา เช่น Claymore','이름으로 검색, 예: Claymore','Gõ tên để tìm, ví dụ Claymore')}" value="${esc(f.equip)}" required></span>${sugHtml()}</label>
   <label>${T('装备等级','裝備等級','Tier','ระดับ','티어','Cấp')}<select name="level">${LEVELS.map(x=>`<option value="${x}"${x===f.level?' selected':''}>T${x}</option>`).join('')}</select></label>
   <label>${T('件数','件數','Quantity','จำนวน','수량','Số lượng')}<input name="qty" inputmode="numeric" value="${esc(f.qty)}" required></label>
   <label>${T('专注点数','專注點數','Focus points','แต้มโฟกัส','집중 포인트','Điểm focus')}<input name="focus" inputmode="numeric" placeholder="${T('例如 30000','例如 30000','e.g. 30000','เช่น 30000','예: 30000','ví dụ 30000')}" value="${esc(f.focus)}" required></label>
   <div class="fd-shotwrap"><span class="fd-lab">${T('截图','截圖','Screenshots','ภาพหน้าจอ','스크린샷','Ảnh chụp')}</span>${shotsHtml()}</div>
   <button type="submit" class="fd-btn fd-primary"${st.busy||!ready?' disabled':''}>${st.busy?T('提交中…','提交中…','Submitting…','กำลังส่ง…','제출 중…','Đang gửi…'):!st.shots.length?T('先添加截图','先添加截圖','Add a screenshot first','เพิ่มภาพหน้าจอก่อน','먼저 스크린샷을 추가하세요','Thêm ảnh trước'):!ready?T('截图上传中…','截圖上傳中…','Uploading screenshots…','กำลังอัปโหลดภาพ…','스크린샷 업로드 중…','Đang tải ảnh lên…'):T('提交','提交','Submit','ส่ง','제출','Gửi')}</button></form>
   ${st.error?`<p class="fd-err">${esc(st.error)}</p>`:''}${st.msg?`<p class="fd-ok">${esc(st.msg)}</p>`:''}</section>`;
  const stat=k=>`<div class="fd-stat"><small>${PERIOD[k]}</small><strong>${num(t[k].focus)}</strong><span>${num(t[k].qty)} ${T('件','件','pcs','ชิ้น','개','món')} · ${t[k].count} ${T('次','次','times','ครั้ง','회','lần')}</span></div>`;
  const rec=r=>`<li><span class="fd-when">${esc(when(r.created))}</span><span class="fd-item">${r.item_id&&r.tier?`<img src="${icon(r.item_id,r.tier,r.ench,40)}" alt="" loading="lazy">`:''}${r.tier?`<em>${tierLabel(r.tier,r.ench)}</em>`:''}${esc(r.item)} × ${num(r.qty)}${(r.images||[]).map((u,i)=>{const p=fdPic(u);return p?`<a href="${esc(p)}" target="_blank" rel="noopener" class="fd-pic" title="截图 ${i+1}"><img src="${esc(p)}" alt=""></a>`:/^local:/.test(u)?`<span class="fd-pic fd-pic-wait" data-fd-pic="${esc(u)}" title="截图 ${i+1}"></span>`:`<span class="fd-pic fd-pic-gone" title="${T('截图已失效','截圖已失效','Screenshot expired','ภาพหมดอายุแล้ว','스크린샷 만료','Ảnh đã hết hạn')}">×</span>`}).join('')}</span><b>${num(r.focus)}</b>${r.can_delete?`<button type="button" class="fd-del" data-fd-del="${r.id}" title="删除这条">删除</button>`:'<i></i>'}</li>`;
  const mine=`<section class="fd-card fd-mine"><h3>${T('我的捐精','我的捐精','My donations','การบริจาคของฉัน','내 기부','Quyên góp của tôi')}</h3><div class="fd-stats">${stat('week')}${stat('month')}${stat('all')}</div>
   <ul class="fd-list">${d.recent.map(rec).join('')||`<li class="fd-empty">${T('还没有记录。','還沒有記錄。','No entries yet.','ยังไม่มีรายการ','아직 기록이 없습니다.','Chưa có bản ghi.')}</li>`}</ul></section>`;
  return `<div class="fd-page">${head}<div class="fd-left">${form}${mine}</div>${board(d)}</div>`;
 }
 function paint(){
  const v=view();if(!v||route()!=='focus')return;
  const a=document.activeElement,name=a&&a.form&&a.form.matches('[data-fd-form]')?a.name:'',pos=a&&a.selectionStart;
  v.innerHTML=page();
  if(name){const el=v.querySelector(`[data-fd-form] [name="${name}"]`);if(el){el.focus();try{if(pos!=null)el.setSelectionRange(pos,pos)}catch(e){}}}
 }
 document.addEventListener('input',e=>{
  const f=e.target.closest&&e.target.closest('[data-fd-form]');if(!f||!e.target.name)return;
  st.form[e.target.name]=e.target.value;
  if(e.target.name==='equip'){st.form.id='';st.sug=suggest(e.target.value);st.sugAt=-1;st.sugOpen=true;paintSug();const img=f.querySelector('.fd-equip-in img');img&&img.remove()}
 });
 document.addEventListener('change',e=>{
  const f=e.target.closest&&e.target.closest('[data-fd-form]');if(!f)return;
  if(e.target.name==='level'){st.form.level=e.target.value;paint();return}
  if(e.target.matches('[data-fd-file]')){addFiles(e.target.files);e.target.value=''}
 });
 document.addEventListener('focusin',e=>{if(e.target.matches?.('[data-fd-form] [name="equip"]')&&!st.sugOpen){st.sug=suggest(e.target.value);st.sugAt=-1;st.sugOpen=true;paintSug()}});
 document.addEventListener('focusout',e=>{if(e.target.matches?.('[data-fd-form] [name="equip"]'))setTimeout(()=>{if(st.sugOpen&&document.activeElement?.name!=='equip'){st.sugOpen=false;paintSug()}},150)});
 document.addEventListener('keydown',e=>{
  if(!e.target.matches?.('[data-fd-form] [name="equip"]')||!st.sugOpen||!st.sug.length)return;
  if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();st.sugAt=(st.sugAt+(e.key==='ArrowDown'?1:-1)+st.sug.length)%st.sug.length;paintSug()}
  else if(e.key==='Enter'&&st.sugAt>=0){e.preventDefault();pick(st.sugAt)}
  else if(e.key==='Escape'){st.sugOpen=false;paintSug()}
 });
 document.addEventListener('mousedown',e=>{const li=e.target.closest&&e.target.closest('[data-fd-pick]');if(li){e.preventDefault();pick(Number(li.dataset.fdPick))}});
 document.addEventListener('pointerdown',e=>{if(st.sugOpen&&!(e.target.closest&&e.target.closest('.fd-equip'))){st.sugOpen=false;paintSug()}});
 document.addEventListener('paste',e=>{
  if(route()!=='focus'||!view()?.querySelector('[data-fd-form]'))return;
  const files=[...(e.clipboardData?.files||[])].filter(f=>f.type.startsWith('image/'));
  if(files.length){e.preventDefault();addFiles(files)}
 });
 document.addEventListener('submit',e=>{
  const f=e.target.closest&&e.target.closest('[data-fd-form]');if(!f)return;e.preventDefault();
  const el=f.elements,v={...st.form,focus:el.namedItem('focus').value,equip:el.namedItem('equip').value,qty:el.namedItem('qty').value,level:el.namedItem('level').value};st.form=v;
  const label=`T${v.level} ${v.equip.trim()}`;
  send('focus-submit',{focus:v.focus,item:v.equip,item_id:v.id,level:Number(v.level),qty:v.qty,images:st.shots.map(s=>s.url).filter(Boolean)},
   `${T('已登记','已登記','Logged','บันทึกแล้ว','기록됨','Đã ghi')}: ${label} × ${v.qty}, ${num(String(v.focus).replace(/,/g,''))} ${T('专注','專注','focus','โฟกัส','집중','focus')}`,()=>{st.form={...st.form,focus:'',qty:'1'};st.shots=[]});
 });
 document.addEventListener('click',e=>{
  if(route()!=='focus')return;
  const p=e.target.closest('[data-fd-period]');if(p){st.period=p.dataset.fdPeriod;load();return}
  if(e.target.closest('[data-fd-reload]')){load();return}
  const u=e.target.closest('[data-fd-unshot]');if(u){st.shots.splice(Number(u.dataset.fdUnshot),1);paint();return}
  const d=e.target.closest('[data-fd-del]');if(d&&confirm(T('删除这条捐精记录？','刪除這條捐精記錄？','Delete this donation entry?','ลบรายการบริจาคนี้?','이 기부 기록을 삭제할까요?','Xóa bản ghi quyên góp này?')))send('focus-delete',{id:Number(d.dataset.fdDel)},T('已删除。','已刪除。','Deleted.','ลบแล้ว','삭제했습니다.','Đã xóa.'));
 });
 const navIcon='<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><circle cx="12" cy="12" r="7.5"/><path d="M12 2v2.5M12 19.5V22M2 12h2.5M19.5 12H22"/></svg>';
 function homeCard(){
  const v=view();if(!v||route()!=='home'||mq.matches||!(typeof s!=='undefined'&&s.logged))return;
  if(v.querySelector('[data-fd-home]'))return;
  const a=document.createElement('a');a.href='#focus';a.dataset.fdHome='1';a.className='rf-homelink';
  a.innerHTML=`<b>${T('捐精','捐精','Focus Donate','บริจาคโฟกัส','집중 기부','Quyên góp focus')}</b><span>${T('登记专注，看公会排行','登記專注，看公會排行','Log focus, see the guild ranking','บันทึกโฟกัส ดูอันดับกิลด์','집중 기록, 길드 순위 보기','Ghi focus, xem xếp hạng bang')}</span><i>→</i>`;v.prepend(a);
 }
 function addNav(){
  const nav=document.getElementById('nav');if(!nav||nav.hidden)return;
  let a=nav.querySelector('[data-fd-nav]');
  if(!mq.matches){if(a){a.remove();dispatchEvent(new Event('resize'))}homeCard();return}   // 手机底栏只有 6 格，入口放首页
  if(!a){a=document.createElement('a');a.href='#focus';a.dataset.fdNav='1';a.innerHTML=`<i>${navIcon}</i><span>${T('捐精','捐精','Focus','โฟกัส','집중 기부','Focus')}</span>`;
   const after=nav.querySelector('a[href="#regear"]')||nav.querySelector('a[href="#battles"]');(after?after.after(a):nav.appendChild(a));dispatchEvent(new Event('resize'))}
  a.className=route()==='focus'?'active':'';
  if(route()==='focus')nav.querySelectorAll('a.active').forEach(x=>{if(x!==a)x.classList.remove('active')});
 }
 const prev=render;
 render=()=>{prev();addNav();if(typeof s!=='undefined'&&s.logged&&route()==='focus'){paint();if(!st.data&&!st.loading)load()}};
 addEventListener('hashchange',()=>setTimeout(()=>{addNav();if(route()==='focus')render()},0));
 const nav=document.getElementById('nav');if(nav)new MutationObserver(()=>{if(!nav.querySelector('[data-fd-nav]'))addNav()}).observe(nav,{childList:true});
 // 手机首页：捐精、战卡、拍卖等入口卡不放顶部，统一收进首页最下面的“更多玩法”
 function gatherHome(){
  const v=view();if(!v||route()!=='home'||mq.matches)return;
  const loose=[...v.children].filter(x=>x.classList&&x.classList.contains('rf-homelink'));
  let box=v.querySelector(':scope>.home-more');
  if(!loose.length&&(!box||box===v.lastElementChild))return;
  if(!box){box=document.createElement('section');box.className='home-more';box.innerHTML=`<h3>${T('更多玩法','更多玩法','More','เพิ่มเติม','더 보기','Thêm')}</h3><div class="home-more-grid"></div>`}
  const grid=box.querySelector('.home-more-grid');loose.forEach(x=>grid.appendChild(x));
  if(box!==v.lastElementChild)v.appendChild(box);
  box.hidden=!grid.children.length;
 }
 {const v=view();if(v)new MutationObserver(()=>gatherHome()).observe(v,{childList:true})}
 mq.addEventListener?.('change',()=>addNav());
 setTimeout(()=>{addNav();if(route()==='focus')render()},900);
})();
// 2026-12-20 复盘大厅：长点评点一下展开 / 收起
// 2026-12-21 复盘大厅：点评/评论点开是浮动小窗（电脑贴着卡片弹出，手机从底部弹出），卡片本身不变高；小窗里有成员评论区
(()=>{
 let pop=null,from=null;
 const T=x=>typeof mtr==='function'?mtr(x):x;
 const esc=v=>String(v??'').replace(/[&<>"]/g,ch=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[ch]));
 const close=()=>{if(!pop)return;pop.remove();document.querySelector('.rl-pop-mask')?.remove();from?.classList.remove('is-pop');pop=null;from=null};
 const when=t=>{const d=new Date(t*1000),p=n=>String(n).padStart(2,'0');return `${p(d.getMonth()+1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`};
 const paintCmts=(box,rows,card)=>{
  box.querySelector('.rl-cmts-n').textContent=rows.length;
  const n=card?.querySelector('.rl-cmt b');if(n)n.textContent=rows.length;
  box.querySelector('.rl-cmts-ul').innerHTML=rows.length?rows.map(r=>`<li><div><span class="slot-id rl-cmt-id" title="${esc(r.name)}"><span class="slot-name">${esc(r.name)}</span></span><small>${when(r.created)}</small>${r.mine?`<button type="button" class="rl-cmts-del" data-del="${esc(r.id)}">${T('删除')}</button>`:''}</div><p>${esc(r.text)}</p></li>`).join(''):`<li class="rl-cmts-empty">${T('还没有评论，来说第一句吧')}</li>`;
 };
 const place=(card,anchor)=>{
  if(pop.classList.contains('is-sheet'))return;
  const r=card.getBoundingClientRect(),w=Math.min(400,innerWidth-24),h=pop.offsetHeight;
  let left=r.right+10;if(left+w>innerWidth-12)left=r.left-w-10;if(left<12)left=Math.max(12,Math.min(innerWidth-w-12,r.left));
  let top=Math.max(12,Math.min(anchor.getBoundingClientRect().top-14,innerHeight-h-12));
  pop.style.width=w+'px';pop.style.left=(left+scrollX)+'px';pop.style.top=(top+scrollY)+'px';
 };
 const open=(anchor,focusInput)=>{
  close();const card=anchor.closest('.rl-card');if(!card)return;
  from=card;card.classList.add('is-pop');const vid=card.dataset.vid||'';
  const wp=card.querySelector('.rl-wp')?.innerHTML||'',who=card.querySelector('.rl-who span')?.textContent||'',at=card.querySelector('.rl-who small')?.textContent||'';
  const grade=card.querySelector('.rl-grade')?.outerHTML.replace('rl-grade','rl-pop-grade')||'',cat=card.querySelector('.rl-cat')?.textContent||'';
  const tags=[...card.querySelectorAll('.rl-tags .rv-tag')].map(t=>`<span class="rv-tag">${esc(t.textContent)}</span>`).join('');
  const link=card.querySelector('.rl-open')?.getAttribute('href')||'',cm=card.querySelector('.rl-cm')?.textContent||'';
  const phone=matchMedia('(max-width:720px)').matches;
  pop=document.createElement('div');pop.className='rl-pop'+(phone?' is-sheet':'');pop.setAttribute('role','dialog');
  pop.innerHTML=`<button type="button" class="rl-pop-x" aria-label="${T('关闭')}">×</button>
   <div class="rl-pop-hd"><div class="rl-wp">${wp}</div>${grade}</div>
   <div class="rl-pop-who"><b>${esc(who)}</b> · ${esc(cat)} · ${esc(at)}</div>
   ${cm?`<h6 class="rl-pop-h">${T('管理员点评')}</h6><p class="rl-pop-cm">${esc(cm)}</p>`:''}${tags?`<div class="rv-tags">${tags}</div>`:''}
   ${link?`<a class="rl-pop-go" href="${esc(link)}" target="_blank" rel="noopener noreferrer nofollow">▶ ${T('打开视频')} ↗</a>`:''}
   ${vid?`<section class="rl-cmts"><h6 class="rl-pop-h">${T('成员评论')} <small class="rl-cmts-n">…</small></h6><ul class="rl-cmts-ul"><li class="rl-cmts-empty">${T('正在读取评论…')}</li></ul>
    <form class="rl-cmts-f"><textarea maxlength="300" rows="2" placeholder="${esc(T('说点什么…（公开，最多 300 字）'))}"></textarea><div><small class="rl-cmts-c">0 / 300</small><button type="submit" disabled>${T('发表')}</button></div></form></section>`:''}`;
  document.body.append(pop);
  if(phone){const m=document.createElement('div');m.className='rl-pop-mask';m.onclick=close;document.body.append(m)}
  place(card,anchor);
  const box=pop.querySelector('.rl-cmts');
  if(box){
   const me=pop,f=box.querySelector('form'),ta=f.querySelector('textarea'),btn=f.querySelector('button'),cnt=f.querySelector('.rl-cmts-c');
   const sync=()=>{cnt.textContent=`${ta.value.length} / 300`;btn.disabled=!ta.value.trim()||f.dataset.busy==='1'};ta.addEventListener('input',sync);
   siteApi('regear-video-comments?id='+encodeURIComponent(vid)).then(d=>{if(pop===me){paintCmts(box,d.rows||[],card);place(card,anchor)}}).catch(()=>{if(pop===me)box.querySelector('.rl-cmts-ul').innerHTML=`<li class="rl-cmts-empty">${T('评论读取失败')}</li>`});
   f.addEventListener('submit',async e=>{e.preventDefault();const text=ta.value.trim();if(!text)return;f.dataset.busy='1';btn.textContent=T('发送中…');sync();
    try{const d=await siteApi('regear-video-comment',{id:vid,text});if(pop!==me)return;ta.value='';paintCmts(box,d.rows||[],card);const ul=box.querySelector('.rl-cmts-ul');ul.scrollTop=ul.scrollHeight}
    catch(err){if(typeof toast==='function')toast(err&&err.message&&err.message!=='offline'?err.message:T('评论读取失败'))}
    f.dataset.busy='';btn.textContent=T('发表');sync()});
   box.addEventListener('click',async e=>{const b=e.target.closest('[data-del]');if(!b||!confirm(T('确定删除这条评论？')))return;
    try{const d=await siteApi('regear-video-comment',{id:vid,delete:b.dataset.del});if(pop===me)paintCmts(box,d.rows||[],card)}catch(err){if(typeof toast==='function')toast(err&&err.message||'')}});
   if(focusInput)ta.focus({preventScroll:true});else pop.querySelector('.rl-pop-x').focus({preventScroll:true});
  }else pop.querySelector('.rl-pop-x').focus({preventScroll:true});
 };
 document.addEventListener('click',e=>{
  if(!e.target.closest)return;
  if(e.target.closest('.rl-pop-x')){close();return}
  if(pop&&pop.contains(e.target))return;
  const c=e.target.closest('.rl-cm,.rl-cmt');if(c){if(from&&from.contains(c)){close();return}open(c,c.classList.contains('rl-cmt'));return}
  if(pop)close();
 });
 document.addEventListener('keydown',e=>{if(e.key==='Escape')close();if(e.key==='Enter'&&e.target.classList?.contains('rl-cm'))open(e.target)});
 addEventListener('hashchange',close);addEventListener('resize',()=>{if(pop&&!pop.contains(document.activeElement))close()});
})();

/* 抽奖页（2026-12-25）：管理员在后台发起，所有成员免费参加，到点服务器自动开奖。接口 draws / draws-join / draws-image，名单和中奖人全由服务器决定。 */
(()=>{
 if(!window.GUILDKIT_CLOUD_MODE)return;
 const T=(...a)=>typeof tr==='function'?tr(...a):a[0];     // 简,繁,英,泰,韩,越
 const view=()=>document.getElementById('view'),route=()=>location.hash.slice(1).split('?')[0]||'home';
 const esc=v=>String(v??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
 const desktop=matchMedia('(min-width:1024px)'),calm=matchMedia('(prefers-reduced-motion:reduce)');
 const st={data:null,loading:false,error:'',at:0,skew:0,busy:'',roll:null,names:{},all:{}},pics={},asked={};
 const now=()=>Date.now()/1000+st.skew,logged=()=>typeof s!=='undefined'&&s.logged;
 const coin=n=>String(Math.round(n/1e4)/100)+'m';
 const clock=ts=>new Date(ts*1000).toLocaleString(lang,{timeZone:'Asia/Shanghai',month:'numeric',day:'numeric',hour:'2-digit',minute:'2-digit',hour12:false});
 const title=()=>T('抽奖','抽獎','Giveaways','จับรางวัล','추첨','Rút thăm');
 const live=()=>(st.data?.draws||[]).filter(d=>d.status==='open'),past=()=>(st.data?.draws||[]).filter(d=>d.status==='done');
 function take(d){
  const was=st.data;st.data=d;st.at=Date.now();st.skew=d.now-Date.now()/1000;
  d.draws.forEach(x=>{if(x.status==='open')st.names[x.id]=x.entries});
  // 正看着的这期刚开奖：名字先滚一会儿再停在中奖人上
  if(was&&route()==='draw'&&!document.hidden&&!calm.matches){const hit=d.draws.find(x=>x.status==='done'&&x.wins.length&&was.draws.some(y=>y.id===x.id&&y.status==='open'));if(hit)roll(hit)}
 }
 async function load(){
  if(st.loading)return;st.loading=true;
  try{take(await siteApi('draws'));st.error=''}catch(e){if(!st.data)st.error=e?.message&&e.message!=='offline'?e.message:T('读取失败，请稍后再试。','讀取失敗，請稍後再試。','Could not load. Try again later.','โหลดไม่สำเร็จ ลองใหม่ภายหลัง','불러오지 못했습니다. 잠시 후 다시 시도하세요.','Không tải được. Thử lại sau.')}
  st.loading=false;paint();addNav();
 }
 function pic(id){if(pics[id])return pics[id];if(!asked[id]){asked[id]=1;siteApi('draws-image?id='+encodeURIComponent(id)).then(r=>{pics[id]=r.data;paint()}).catch(()=>{asked[id]=0})}return ''}
 const chest='<svg viewBox="0 0 64 64" fill="none" stroke="currentColor" stroke-width="3" stroke-linejoin="round" aria-hidden="true"><path d="M8 28c0-10 6-16 14-16h20c8 0 14 6 14 16v4H8z"/><path d="M8 32h48v20H8z"/><path d="M26 27h12v11l-6 5-6-5z" fill="currentColor"/></svg>';
 const plate=n=>`<b class="slot-id dw-id" title="${esc(n)}"><span class="slot-name">${esc(n)}</span></b>`;
 function prize(d,p){
  const src=p.image?pic(d.id+'.'+p.pos):'',name=p.kind==='coin'?T('⟦coin⟧','⟦coin⟧','⟦coin_en⟧','⟦coin_en⟧','⟦coin_en⟧','⟦coin_en⟧'):esc(p.name);
  return `<li class="dw-prize is-${p.kind}"><div class="dw-art">${p.kind==='coin'?`<strong>${coin(p.amount)}</strong>`:src?`<img src="${src}" alt="">`:chest}</div><p>${name}</p><em>${T(`${p.count} 人中`,`${p.count} 人中`,p.count>1?`${p.count} winners`:'1 winner',`${p.count} รางวัล`,`${p.count}명 당첨`,`${p.count} người trúng`)}</em></li>`;
 }
 const pad=n=>String(n).padStart(2,'0');
 function left(ends){const t=Math.max(0,Math.ceil(ends-now())),d=Math.floor(t/86400);return (d?`<span><i>${d}</i><u>${T('天','天','d','วัน','일','ngày')}</u></span>`:'')+`<span><i>${pad(Math.floor(t%86400/3600))}</i><u>:</u><i>${pad(Math.floor(t%3600/60))}</i><u>:</u><i>${pad(t%60)}</i></span>`}
 function people(d){
  const all=st.all[d.id],max=desktop.matches?40:18,list=all?d.entries:d.entries.slice(0,max),more=d.entries.length-list.length;
  return `<div class="dw-people"><h4>${T('已参加','已參加','Entered','เข้าร่วมแล้ว','참가자','Đã tham gia')} <b>${d.count}</b></h4>${d.count?`<div class="dw-ids">${list.map(plate).join('')}${more>0?`<button type="button" data-dw-all="${d.id}">+${more}</button>`:''}</div>`:`<p>${T('还没有人参加，来当第一个。','還沒有人參加，來當第一個。','Nobody has entered yet. Be the first.','ยังไม่มีใครเข้าร่วม มาเป็นคนแรกเลย','아직 참가자가 없습니다. 첫 번째로 참가하세요.','Chưa có ai tham gia. Hãy là người đầu tiên.')}</p>`}</div>`;
 }
 function ticket(d){
  const busy=st.busy===d.id,over=now()>=d.ends;
  const act=over?`<button type="button" class="dw-go" disabled>${T('正在开奖…','正在開獎…','Drawing…','กำลังจับรางวัล…','추첨 중…','Đang rút…')}</button>`
   :d.joined?`<p class="dw-in">${T('你已参加','你已參加','You are in','คุณเข้าร่วมแล้ว','참가 완료','Bạn đã tham gia')}</p><button type="button" class="dw-out" data-dw-leave="${d.id}" ${busy?'disabled':''}>${T('退出','退出','Leave','ออก','참가 취소','Rời')}</button>`
   :`<button type="button" class="dw-go" data-dw-join="${d.id}" ${busy?'disabled':''}>${T('参加抽奖','參加抽獎','Enter','เข้าร่วม','참가하기','Tham gia')}</button>`;
  return `<article class="dw-ticket ${d.joined?'is-in':''}"><div class="dw-main"><h2>${esc(d.title)}</h2>${d.note?`<p class="dw-note">${esc(d.note)}</p>`:''}<ul class="dw-prizes n${d.prizes.length}">${d.prizes.map(p=>prize(d,p)).join('')}</ul></div>
   <div class="dw-stub"><small>${T('距离开奖','距離開獎','Draw in','จับรางวัลใน','추첨까지','Rút thăm sau')}</small><div class="dw-time" data-dw-ends="${d.ends}">${left(d.ends)}</div><small>${clock(d.ends)} ${T('北京时间','北京時間','Beijing time','เวลาปักกิ่ง','베이징 시간','giờ Bắc Kinh')}</small>${act}</div>${people(d)}</article>`;
 }
 function result(d,big){
  const mine=d.won&&d.prizes[d.won.pos],rolling=st.roll?.id===d.id;
  const rows=d.prizes.map(p=>{const w=d.wins.filter(x=>x.pos===p.pos);return `<li><span>${p.kind==='coin'?`${T('⟦coin⟧','⟦coin⟧','⟦coin_en⟧','⟦coin_en⟧','⟦coin_en⟧','⟦coin_en⟧')} ${coin(p.amount)}`:esc(p.name)}</span><div>${w.length?w.map(x=>rolling?`<b class="slot-id dw-id is-roll" data-dw-roll="${esc(x.name)}"><span>${esc(x.name)}</span></b>`:plate(x.name)).join(''):`<i>${T('没有人中','沒有人中','No winner','ไม่มีผู้ชนะ','당첨자 없음','Không có người trúng')}</i>`}</div></li>`}).join('');
  const won=mine&&!rolling?`<p class="dw-won"><b>${T('你中奖了！','你中獎了！','You won!','คุณถูกรางวัล!','당첨되었습니다!','Bạn đã trúng!')}</b> ${mine.kind==='coin'?T(`${coin(mine.amount)} ⟦coin⟧ 已入账。`,`${coin(mine.amount)} ⟦coin⟧ 已入帳。`,`${coin(mine.amount)} ⟦coin_en⟧ was added to your balance.`,`เพิ่ม ${coin(mine.amount)} ⟦coin_en⟧ เข้าบัญชีแล้ว`,`⟦coin_en⟧ ${coin(mine.amount)}이 입금되었습니다.`,`Đã cộng ${coin(mine.amount)} ⟦coin_en⟧.`):d.won.done?T(`${esc(mine.name)} 已发放。`,`${esc(mine.name)} 已發放。`,`${esc(mine.name)} has been delivered.`,`ส่งมอบ ${esc(mine.name)} แล้ว`,`${esc(mine.name)} 지급 완료.`,`Đã trao ${esc(mine.name)}.`):T(`${esc(mine.name)} 等管理员在游戏里发给你。`,`${esc(mine.name)} 等管理員在遊戲裡發給你。`,`An officer will hand you ${esc(mine.name)} in game.`,`รอแอดมินมอบ ${esc(mine.name)} ในเกม`,`운영진이 게임에서 ${esc(mine.name)}을(를) 지급합니다.`,`Quản trị viên sẽ trao ${esc(mine.name)} trong game.`)}</p>`:'';
  return `<article class="dw-result ${big?'is-big':''} ${mine&&!rolling?'is-won':''}"><h3>${esc(d.title)}</h3><small>${clock(d.closed||d.ends)} · ${T(`${d.count} 人参加`,`${d.count} 人參加`,`${d.count} entered`,`${d.count} คนเข้าร่วม`,`${d.count}명 참가`,`${d.count} người tham gia`)}</small>${won}<ul>${rows}</ul></article>`;
 }
 function page(){
  if(!st.data)return `<div class="rf-page dw-page"><p class="dw-empty">${st.error?esc(st.error):T('正在读取…','正在讀取…','Loading…','กำลังโหลด…','불러오는 중…','Đang tải…')}</p></div>`;
  const L=live(),P=past(),hot=st.last&&P.find(d=>d.id===st.last),rest=P.filter(d=>d!==hot);
  return `<div class="rf-page dw-page"><div class="dw-head"><h1>${title()}</h1><p>${T('免费参加，每人一次，每期最多中一个奖。到点自动开奖。','免費參加，每人一次，每期最多中一個獎。到點自動開獎。','Free to enter, one entry each, one prize at most per giveaway. Winners are drawn automatically.','เข้าร่วมฟรี คนละหนึ่งครั้ง ถูกรางวัลได้สูงสุดหนึ่งรางวัลต่อรอบ ระบบจับอัตโนมัติเมื่อถึงเวลา','무료 참가, 1인 1회, 회차당 최대 1개 당첨. 시간이 되면 자동 추첨합니다.','Miễn phí, mỗi người một lượt, tối đa một giải mỗi đợt. Tự động rút khi đến giờ.')}</p></div>
   <section class="dw-live">${hot?result(hot,true):''}${L.map(ticket).join('')}${!L.length&&!hot?`<div class="dw-none">${chest}<p>${T('现在没有进行中的抽奖','現在沒有進行中的抽獎','No giveaway running right now','ตอนนี้ไม่มีการจับรางวัล','진행 중인 추첨이 없습니다','Hiện không có đợt rút thăm nào')}</p></div>`:''}</section>
   <aside class="dw-past"><h2>${T('最近开奖','最近開獎','Recent results','ผลล่าสุด','최근 결과','Kết quả gần đây')}</h2>${rest.map(d=>result(d)).join('')||`<p class="dw-empty">${T('最近 30 天还没有开过奖。','最近 30 天還沒有開過獎。','No results in the last 30 days.','ไม่มีผลใน 30 วันที่ผ่านมา','최근 30일 동안 결과가 없습니다.','Chưa có kết quả trong 30 ngày qua.')}</p>`}</aside></div>`;
 }
 function paint(){
  const v=view();if(!v||route()!=='draw')return;
  const keep=['.dw-live','.dw-past'].map(q=>v.querySelector(q)?.scrollTop||0),y=scrollY,f=document.activeElement,key=f&&['dwJoin','dwLeave'].find(k=>f.dataset?.[k]),id=key&&f.dataset[key];
  v.innerHTML=page();window.scrollTo(0,y);['.dw-live','.dw-past'].forEach((q,i)=>{const e=v.querySelector(q);if(e)e.scrollTop=keep[i]});
  if(id)v.querySelector(`[data-dw-join="${id}"],[data-dw-leave="${id}"]`)?.focus({preventScroll:true});
 }
 function roll(d){
  if(st.roll)clearInterval(st.roll.timer);const pool=st.names[d.id]?.length?st.names[d.id]:d.wins.map(w=>w.name),t0=Date.now();
  st.last=d.id;      // 刚开的这期留在最上面，离开这一页才收进“最近开奖”
  st.roll={id:d.id,timer:setInterval(()=>{
   const els=[...document.querySelectorAll('[data-dw-roll]')],t=Date.now()-t0,gap=Math.min(350,2500/Math.max(1,els.length));let on=false;
   els.forEach((el,i)=>{const stop=t>1600+i*gap,name=el.firstElementChild;if(!stop)on=true;const next=stop?el.dataset.dwRoll:pool[Math.floor(Math.random()*pool.length)];if(name.textContent!==next)name.textContent=next;el.classList.toggle('is-roll',!stop)});
   if(!on&&t>1700){clearInterval(st.roll.timer);st.roll=null;paint()}
  },80)};
 }
 async function act(id,leave){
  if(st.busy)return;st.busy=id;paint();
  try{const r=await siteApi('draws-join',{id,leave});st.busy='';take(r);if(typeof toast==='function')toast(leave?T('已退出这期抽奖','已退出這期抽獎','You left the giveaway','ออกจากการจับรางวัลแล้ว','참가를 취소했습니다','Bạn đã rời đợt rút thăm'):T('参加成功，等开奖吧','參加成功，等開獎吧','You are in. Good luck!','เข้าร่วมแล้ว ขอให้โชคดี!','참가 완료! 행운을 빕니다!','Đã tham gia. Chúc may mắn!'))}
  catch(e){st.busy='';if(typeof toast==='function')toast(e?.message&&e.message!=='offline'?mtr(e.message):T('没能确认结果，请刷新后查看。','沒能確認結果，請重新整理後查看。','Could not confirm. Refresh to check.','ยืนยันผลไม่ได้ กรุณารีเฟรช','결과를 확인하지 못했습니다. 새로고침하세요.','Không xác nhận được. Hãy tải lại.'));await load()}
  paint();addNav();
 }
 document.addEventListener('click',e=>{
  if(route()!=='draw')return;const q=x=>e.target.closest(x);let b;
  if(b=q('[data-dw-join]'))act(b.dataset.dwJoin,false);else if(b=q('[data-dw-leave]'))act(b.dataset.dwLeave,true);else if(b=q('[data-dw-all]')){st.all[b.dataset.dwAll]=1;paint()}
 });
 const icon='<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 11h16v10H4zM3 7h18v4H3zM12 7v14M12 7c-2-5-7-4-6-1 .5 1.3 3 1 6 1zM12 7c2-5 7-4 6-1-.5 1.3-3 1-6 1z"/></svg>';
 const fresh=()=>live().filter(d=>!d.joined&&now()<d.ends).length;
 function addNav(){
  if(!logged())return;const v=view(),n=fresh();
  let h=v?.querySelector('[data-dw-home]');
  if(desktop.matches||route()!=='home'||!v)h?.remove();
  else if(!h){h=document.createElement('a');h.href='#draw';h.dataset.dwHome='1';h.className='rf-homelink';h.innerHTML=`<b>${title()}</b><span>${T('免费参加，到点自动开奖','免費參加，到點自動開獎','Free to enter, drawn automatically','เข้าร่วมฟรี จับอัตโนมัติ','무료 참가, 자동 추첨','Miễn phí, tự động rút')}</span><i>→</i>`;v.prepend(h)}
  const tip=h?.isConnected&&h.querySelector('span'),say=n?T(`${n} 期正在抽，点进来参加`,`${n} 期正在抽，點進來參加`,`${n} open now, tap to enter`,`เปิดอยู่ ${n} รอบ แตะเพื่อเข้าร่วม`,`${n}개 진행 중, 눌러서 참가`,`${n} đợt đang mở, chạm để tham gia`):T('免费参加，到点自动开奖','免費參加，到點自動開獎','Free to enter, drawn automatically','เข้าร่วมฟรี จับอัตโนมัติ','무료 참가, 자동 추첨','Miễn phí, tự động rút');if(tip&&tip.textContent!==say)tip.textContent=say;
  const nav=document.getElementById('nav');if(!nav||nav.hidden)return;let a=nav.querySelector('[data-dw-nav]');
  if(!desktop.matches){a?.remove();return}
  if(!a){a=document.createElement('a');a.href='#draw';a.dataset.dwNav='1';a.innerHTML=`<i>${icon}</i><span>${title()}</span>`;const after=nav.querySelector('[data-au-nav]')||nav.querySelector('a[href="#award"]')||nav.querySelector('a[href="#regear"]');after?after.after(a):nav.appendChild(a);dispatchEvent(new Event('resize'))}
  if((a.dataset.new||'')!==(n?String(n):''))n?a.dataset.new=n:delete a.dataset.new;
  const on=route()==='draw';if(a.classList.contains('active')!==on){a.classList.toggle('active',on);if(on)nav.querySelectorAll('a.active').forEach(x=>{if(x!==a)x.classList.remove('active')});dispatchEvent(new Event('resize'))}
 }
 const prev=render;
 render=()=>{prev();if(logged()&&(route()==='draw'||!st.data)){if(route()==='draw')paint();if(!st.data||Date.now()-st.at>4000)load()}addNav()};
 addEventListener('hashchange',()=>{if(route()!=='draw')st.last='';setTimeout(addNav,0)});
 desktop.addEventListener?.('change',()=>{addNav();paint()});
 const nav=document.getElementById('nav');if(nav)new MutationObserver(addNav).observe(nav,{childList:true});
 setInterval(()=>{
  if(route()!=='draw'||!st.data||document.hidden)return;let due=false;
  document.querySelectorAll('[data-dw-ends]').forEach(el=>{const e=+el.dataset.dwEnds;el.innerHTML=left(e);if(now()>=e)due=true});
  if(!st.busy&&!st.roll&&!st.loading&&Date.now()-st.at>(due?1500:10000)){if(due)paint();load()}
 },1000);
 setTimeout(()=>{addNav();if(route()==='draw')render()},900);
})();
