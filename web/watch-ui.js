"use strict";
// 关注公会（后台设置）：战报页最上面列出关注的公会（简约 KD + 平均出勤），点进去是和我们自己公会战报同款的详细页：
// 统计四格、战斗列表，展开某一场看出勤名单和反推的各队配置（谁在几队、玩什么武器、装等、击杀死亡、fame），管理员标注的 caller 会高亮。
// 统计规则：整场战斗总人数 ≥100，且该公会出勤人数 ≥ 后台为这个公会设定的门槛。
(()=>{
 const T=(...a)=>tr(...a);
 let data=null,loading=false,error='',loadedAt=0,openBattle='',details={},busy='',leadRole='',leadName='';
 let fxAll=()=>{};
 const guildRoute=()=>location.hash.startsWith('#watch/');
 const guildId=()=>decodeURIComponent(location.hash.slice(7));
 const bj=iso=>{const t=Date.parse(iso);if(!t)return '—';const d=new Date(t+8*3600000),p=n=>String(n).padStart(2,'0');return `${d.getUTCFullYear()}/${p(d.getUTCMonth()+1)}/${p(d.getUTCDate())} ${p(d.getUTCHours())}:${p(d.getUTCMinutes())}`};
 const kd=(k,d)=>d?(k/d).toFixed(2):(k?'∞':'—');
 const fame=n=>n>=1e6?(n/1e6).toFixed(1)+'M':n>=1e3?Math.round(n/1e3)+'k':String(n||0);
 const metric=(label,value,red)=>typeof battleMetric==='function'?battleMetric(label,value,red):`<div class="battle-metric ${red?'red':''}"><small>${label}</small><b>${value}</b></div>`;
 const weapon=id=>{const i=id?weaponIndex(id):-1,name=id?weaponName(id):'';return `<span class="wt-weapon" title="${esc(name)}" aria-label="${esc(name)}">${i>=0?`<img src="${wi(i)}" alt="">`:'<i class="wt-noicon">?</i>'}</span>`};
 const roleName=r=>({tank:T('坦克','坦克','Tank','แทงค์','탱커','Tank'),healer:T('治疗','治療','Healer','ฮีลเลอร์','힐러','Healer'),support:T('辅助','輔助','Support','ซัพพอร์ต','서포터','Support'),range:T('远程','遠程','Ranged','ระยะไกล','원거리','Tầm xa'),melee:T('近战','近戰','Melee','ระยะประชิด','근접','Cận chiến'),dps:T('输出','輸出','DPS','DPS','딜러','DPS'),battlemount:T('战争坐骑','戰爭坐騎','Battle mount','พาหนะรบ','전투 탈것','Battle mount')})[String(r).toLowerCase()]||(r?String(r):'');
 const L={
  title:()=>T('关注公会','關注公會','Followed guilds','กิลด์ที่ติดตาม','관심 길드','Guild đang theo dõi'),
  rule:()=>T('最近30天 · 整场≥100人 · 公会出勤≥{n}人','最近30天 · 整場≥100人 · 公會出勤≥{n}人','Battle ≥100 players · guild attendance ≥{n}','การรบ ≥100 คน · กิลด์เข้าร่วม ≥{n}','전투 ≥100명 · 길드 출석 ≥{n}','Trận ≥100 người · guild tham gia ≥{n}'),
  loading:()=>T('正在读取…','正在讀取…','Loading…','กำลังโหลด…','불러오는 중…','Đang tải…'),
  avg:()=>T('平均出勤','平均出勤','Avg attendance','เข้าร่วมเฉลี่ย','평균 출석','Điểm danh TB'),
  people:()=>T('人','人','','','명',''),
  battles:()=>T('战报场数','戰報場數','Battles','การรบ','전투 수','Trận'),
  stats:()=>T('战报统计','戰報統計','Battle stats','สถิติ','전투 통계','Thống kê trận'),
  list:()=>T('战报列表','戰報列表','Battles','รายการ','전투 목록','Trận'),
  none:()=>T('近期没有符合条件的战斗','近期沒有符合條件的戰鬥','No qualifying battles recently','ไม่มีการรบที่เข้าเกณฑ์','조건에 맞는 전투 없음','Gần đây không có trận đủ điều kiện'),
  att:()=>T('出勤','出勤','Attendance','เข้าร่วม','출석','Điểm danh'),
  total:()=>T('整场人数','整場人數','Total players','ผู้เล่นทั้งหมด','전체 인원','Tổng người chơi'),
  squad:()=>T('队','隊','Squad','ทีม','팀','Tổ đội'),
  unknown:()=>T('未识别','未識別','Unassigned','ไม่ระบุ','미분류','Chưa phân công'),
  unknownHint:()=>T('没有击杀记录且 fame 无法匹配，无法归队','沒有擊殺記錄且 fame 無法匹配，無法歸隊','No kill record and no fame match, cannot be grouped','ไม่มีบันทึกและจับคู่ fame ไม่ได้','킬 기록과 fame 일치가 없어 분류 불가','Không có kill và không khớp fame, không thể xếp nhóm'),
  reading:()=>T('正在读取击杀记录并反推各队配置，大型战斗可能需要十几秒…','正在讀取擊殺記錄並反推各隊配置，大型戰鬥可能需要十幾秒…','Reading kill records to infer squads; large battles can take a while…','กำลังวิเคราะห์ทีม อาจใช้เวลา…','킬 기록으로 팀 구성을 추정하는 중입니다…','Đang đọc dữ liệu kill để suy ra tổ đội; trận lớn có thể mất một lúc…'),
  how:()=>T('各队由官方击杀记录里“每次击杀时的小队成员”合并反推，再用 fame 把没有击杀的人补进对应小队；这是估计，不是官方组队信息。','各隊由官方擊殺記錄中「每次擊殺時的小隊成員」合併反推，再用 fame 把沒有擊殺的人補進對應小隊；這是估計，不是官方組隊資訊。','Squads are inferred from the party members in official kill events, then fame is used to place players without kills. It is an estimate, not official party data.','ทีมประมาณจากบันทึกการสังหารและ fame ไม่ใช่ข้อมูลทางการ','팀은 공식 킬 이벤트와 fame으로 추정한 값이며 공식 파티 정보가 아닙니다.','Tổ đội được suy ra từ thành viên party trong các sự kiện kill chính thức, sau đó dùng fame để xếp người chơi không có kill. Đây là ước tính, không phải dữ liệu party chính thức.'),
  caller:()=>'caller',
  back:()=>T('战报','戰報','Battles','การรบ','전투','Trận'),
  missing:()=>T('这个公会已不在关注列表里。','這個公會已不在關注列表裡。','This guild is no longer followed.','กิลด์นี้ไม่ได้ติดตามแล้ว','더 이상 관심 길드가 아닙니다.','Không còn theo dõi guild này.')
 };

 async function load(force){
  if(loading||!s.logged)return;
  if(!force&&Date.now()-loadedAt<60000)return;
  loading=true;
  try{data=await siteApi('watch');error='';loadedAt=Date.now()}
  catch(e){error=e.message||'读取失败';loadedAt=Date.now()}
  finally{loading=false;if(location.hash==='#battles'||guildRoute())render()}
 }
 async function loadDetail(id,gid){
  const key=gid+':'+id;
  if(details[key]&&!details[key].error)return;
  busy=key;details[key]={loading:true};render();
  try{details[key]=await siteApi('watch-battle?id='+encodeURIComponent(id)+'&guild='+encodeURIComponent(gid))}
  catch(e){details[key]={error:e.message||'读取失败'}}
  finally{
   busy='';
   if(guildRoute()){render();requestAnimationFrame(()=>{const nav=document.querySelector('.wt-nav');if(nav)window.scrollTo({top:nav.getBoundingClientRect().top+window.scrollY-64})})}   // 队号条贴到屏幕上方，一屏看全一队 20 人
  }
 }

 // ---- 战报页最上面：关注公会列表 ----
 // 后台为这个公会（或合并组）设置的指挥：主 caller、副 caller、炸弹队指挥；战报统计卡片里列出具体 ID
 function rolesBlock(g){
  const r=g.roles||{},deputies=r.deputies||[],bombs=r.bombs||[];
  if(!r.main&&!deputies.length&&!bombs.length)return '';
  const row=(label,ids,cls)=>ids.length?`<div class="wt-role ${cls}"><small>${label}</small><span>${ids.map(n=>`<b>${esc(n)}</b>`).join('')}</span></div>`:'';
  return `<div class="wt-roles">${row(T('主 caller','主 caller','Main caller','ผู้นำหลัก','주 caller','Caller chính'),r.main?[r.main]:[],'main')}${row(T('副 caller','副 caller','Deputy','รอง','부 caller','Đội phó'),deputies,'deputy')}${row(T('炸弹队指挥','炸彈隊指揮','Bomb leads','ผู้นำบอมบ์','봄 지휘','Trưởng nhóm Bomb'),bombs,'bomb')}</div>`;
 }
 function guildCard(g){
  const sum=g.summary,r=g.roles||{};
  const stat=g.error?`<small class="wt-err">${esc(g.error)}</small>`:sum?`<span class="wt-kd">${kd(sum.kills,sum.deaths)}</span><small>KD · ${sum.kills}/${sum.deaths}</small><span class="wt-att"><b>${sum.avg_attendance}</b> ${L.people()} <small>${L.avg()}</small></span>`:'';
  return `<a class="wt-guild-head" href="#watch/${encodeURIComponent(g.guild_id)}"><span class="wt-name"><b>${esc(g.name)}</b><small>${L.rule().replace('{n}',g.min_players)}</small>${r.main||(r.bombs||[]).length?`<small class="wt-card-roles">${r.main?T('指挥','指揮','Lead','ผู้นำ','지휘','Dẫn')+' '+esc(r.main):''}${(r.bombs||[]).length?' · '+T('炸弹队','炸彈隊','Bomb','บอมบ์','봄','Bomb')+' '+(r.bombs||[]).map(esc).join('/'):''}</small>`:''}</span><span class="wt-stat">${stat}<i aria-hidden="true">›</i></span></a>`;
 }
 function section(){
  if(!data)return `<section class="card wt"><div class="wt-title"><h2>${L.title()}</h2></div><p class="hint">${error?esc(error):L.loading()}</p></section>`;
  if(!data.guilds.length)return '';
  return `<section class="card wt"><div class="wt-title"><h2>${L.title()}</h2></div>${data.guilds.map(guildCard).join('')}</section>`;
 }

 // ---- 公会详情页：和我们自己公会战报同款 ----
 function squadHtml(sq){
  sq={...sq,players:[...sq.players].sort((a,b)=>(a.name===sq.caller?-1:b.name===sq.caller?1:0)||(['tank','support','healer','dps','battle_mount','unknown'].indexOf(a.role_key)-['tank','support','healer','dps','battle_mount','unknown'].indexOf(b.role_key)))};
  const real=sq.key!=='unassigned';
  const comp={};sq.players.forEach(p=>{const k=p.role_key||'unknown';comp[k]=(comp[k]||0)+1});
  const chips=['tank','support','healer','dps','battle_mount','unknown'].filter(k=>comp[k]).map(k=>`<em class="r-${k}">${esc(roleName(k==='battle_mount'?'battlemount':k)||'?')} ${comp[k]}</em>`).join('');
  const rows=sq.players.map((p,i)=>`<li class="r-${p.role_key||'unknown'} ${p.call?'is-caller':''}"><i title="${esc(roleName(p.role_key)||'?')} · ${i+1}">${({tank:T('坦','坦','T','T','탱','T'),support:T('辅','輔','S','S','보','S'),healer:T('奶','奶','H','H','힐','H'),dps:'D',battle_mount:T('战','戰','M','M','탈','M')})[p.role_key]||'?'}</i>${weapon(p.weapon)}<b>${esc(p.name)}${p.call?`<em class="wt-tag">${(p.call==='bomb'?T('炸弹队指挥','炸彈隊指揮','Bomb lead','ผู้นำบอมบ์','봄 지휘','Trưởng nhóm Bomb'):(p.name===leadName?T('指挥','指揮','Lead','ผู้นำ','지휘','Dẫn'):T('副','副','Dep','รอง','부','Phó')))}</em>`:''}</b><span class="wt-ip">${p.ip?Math.round(p.ip):'—'}</span><span class="wt-kdv">${p.kills}/${p.deaths}</span><span class="wt-fame">${fame(p.fame)}</span></li>`).join('');
  const bombLabel=T('炸弹队','炸彈隊','Bomb squad','ทีมบอมบ์','봄 스쿼드','Đội Bomb');
  return `<section class="wt-squad ${sq.bomb?'is-bomb':''}"><header><b>${real?sq.label+' '+L.squad():L.unknown()}</b>${sq.bomb?`<span class="wt-bomb">${bombLabel}</span>`:''}<span>${sq.size} ${L.people()} · ${sq.kills}/${sq.deaths} · KD ${kd(sq.kills,sq.deaths)}</span>${sq.caller?`<span class="wt-caller">${sq.bomb?bombLabel:T('指挥','指揮','Lead','ผู้นำ','지휘','Dẫn')} · ${esc(sq.caller)}</span>`:''}${chips?`<div class="wt-chips">${chips}</div>`:''}</header>${real?'':`<p class="hint">${L.unknownHint()}</p>`}<ol>${rows}</ol></section>`;
 }
 // 队伍左右滑动视图（关注公会的战报详情、⟦guild⟧自己的“MASS记录”封存卡片共用）
 function squadView(d){
  leadRole=d.commander_role||'';leadName=d.main_caller||'';
  return `<div class="wt-nav" role="tablist">${d.squads.map((sq,i)=>`<button type="button" role="tab" class="${i===0?'on':''} ${sq.bomb?'bomb':''}" data-wt-go="${i}">${sq.key==='unassigned'?L.unknown():sq.label+L.squad()}${sq.bomb?'·'+T('炸','炸','B','บ','봄','B'):''}</button>`).join('')}</div><div class="wt-swipe" data-wt-swipe>${d.squads.map(squadHtml).join('')}</div><p class="hint wt-swipe-hint">${T('左右滑动切换小队','左右滑動切換小隊','Swipe left/right to switch squads','ปัดซ้ายขวาเพื่อสลับทีม','좌우로 밀어 팀 전환','Vuốt trái/phải để đổi tổ đội')}</p>`;
 }
 window.GuildSquadView=squadView;
 window.GuildSquadFx=()=>fxAll();
 function detailHtml(g,b){
  const d=details[g.guild_id+':'+b.id];
  const ctx=`<div class="battle-context"><span>${L.total()} <b>${b.total_players}</b></span><span>${L.att()} <b>${b.attendance}</b></span><span>${T('击杀','擊殺','Kills','คิล','킬','Hạ gục')} <b>${b.kills}</b></span><span>${T('死亡','死亡','Deaths','ตาย','데스','Lần chết')} <b>${b.deaths}</b></span></div>`;
  if(!d||d.loading)return ctx+`<p class="hint wt-busy">${L.reading()}</p>`;
  if(d.error)return ctx+`<p class="cloud-error" role="alert">${esc(d.error)}</p>`;
  leadRole=d.commander_role;leadName=d.main_caller;const main=d.main_caller?`<p class="wt-main"><b>${T('本场指挥','本場指揮','Commander','ผู้นำ','지휘','Chỉ huy')}</b> ${esc(d.main_caller)} <small>${d.commander_role==='deputy'?T('主 caller 不在，副 caller 代指挥','主 caller 不在，副 caller 代指揮','Main caller absent, deputy leads','รองผู้นำแทน','주 caller 부재, 부 caller 지휘','Caller chính vắng, phó dẫn đoàn'):T('主 caller 在场','主 caller 在場','Main caller present','ผู้นำหลักอยู่','주 caller 참가','Caller chính có mặt')}</small></p>`:'';
  return ctx+main+`<div class="wt-nav" role="tablist">${d.squads.map((sq,i)=>`<button type="button" role="tab" class="${i===0?'on':''} ${sq.bomb?'bomb':''}" data-wt-go="${i}">${sq.key==='unassigned'?L.unknown():sq.label+L.squad()}${sq.bomb?'·'+T('炸','炸','B','บ','봄','B'):''}</button>`).join('')}</div><div class="wt-swipe" data-wt-swipe>${d.squads.map(squadHtml).join('')}</div><p class="hint wt-swipe-hint">${T('左右滑动切换小队','左右滑動切換小隊','Swipe left/right to switch squads','ปัดซ้ายขวาเพื่อสลับทีม','좌우로 밀어 팀 전환','Vuốt trái/phải để đổi tổ đội')}</p><p class="hint wt-how">${L.how()}${d.truncated?' · '+T('战斗太大只读了前一部分击杀，可能漏掉部分小队。','戰鬥太大只讀了前一部分擊殺，可能漏掉部分小隊。','Large battle: only the first kills were read, some squads may be missing.','','','Trận lớn: chỉ đọc được các lượt hạ gục đầu tiên, có thể thiếu một số tổ.')  :''}</p>`;
 }
 function battleRow(g,b){
  const open=openBattle===b.id;
  return `<details class="saved-battle" ${open?'open':''}><summary data-wt-sum="${esc(b.id)}" data-wt-g="${esc(g.guild_id)}"><div><small>${bj(b.start)}</small><b>#${esc(b.id)}</b><span class="battle-person-tag">${L.att()} ${b.attendance}</span></div><div class="saved-battle-score"><b>${b.kills}<small> / ${b.deaths}</small></b><span>KD ${kd(b.kills,b.deaths)}</span></div></summary>${open?`<div class="saved-battle-detail">${detailHtml(g,b)}</div>`:''}</details>`;
 }
 function guildPage(){
  const back=`<a class="back-link" href="#battles">‹ ${L.back()}</a>`;
  if(!data)return back+`<section class="card"><p>${error?esc(error):L.loading()}</p></section>`;
  const g=data.guilds.find(x=>x.guild_id===guildId());
  if(!g)return back+`<section class="card"><p>${L.missing()}</p></section>`;
  const sum=g.summary||{battles:0,kills:0,deaths:0,kd:null,avg_attendance:0,unique_players:0};
  return back+`<div class="page-head"><div><h1>${esc(g.name)}</h1><p>${L.rule().replace('{n}',g.min_players)}${g.alliance?' · '+esc(g.alliance):''}</p></div></div>`
   +(g.error?`<section class="card battle-error" role="alert">${esc(g.error)}</section>`:'')
   +`<section class="card guild-war-summary"><div class="battle-section-heading"><h2>${(g.merged&&g.merged.length)?T('联盟战报统计','聯盟戰報統計','Alliance battle stats','สถิติพันธมิตร','연합 전투 통계','Thống kê trận của liên minh'):L.stats()}</h2></div><div class="battle-metrics">${metric(L.battles(),sum.battles,true)}${metric(T('击杀','擊殺','Kills','คิล','킬','Hạ gục'),sum.kills)}${metric(T('死亡','死亡','Deaths','ตาย','데스','Lần chết'),sum.deaths)}${metric('KD',kd(sum.kills,sum.deaths))}</div><p class="battle-unique">${L.att()} <b>${sum.unique_players}</b> ${L.people()} · ${L.avg()} <b>${sum.avg_attendance}</b></p>${rolesBlock(g)}</section>`
   +`<section class="card"><h2>${L.list()} <small>${g.battles.length}</small></h2>${g.loading_history?`<p class="empty">${T('更早的战报正在后台补充，稍后会更多','更早的戰報正在背景補充，稍後會更多','Older battles are still being collected','กำลังรวบรวมการรบเก่า','이전 전투를 불러오는 중입니다','Các trận cũ hơn vẫn đang được thu thập')}</p>`:''}<div>${g.battles.map(b=>battleRow(g,b)).join('')||`<p class="empty">${L.none()}</p>`}</div></section>`;
 }

 // ---- 接入页面 ----
 const inner=battles;
 // 放在“我的武器记录”卡片下面（战报列表上面）；页面还没读到数据时（没有武器卡）先放在筛选卡前面
 battles=()=>{
  const html=inner(),weapons=html.indexOf('id="realWeaponRows"');
  if(weapons>=0){const end=html.indexOf('</section>',weapons);if(end>=0){const at=end+10;return html.slice(0,at)+section()+html.slice(at)}}
  const marker='<section class="card battle-controls">',i=html.indexOf(marker);
  return i<0?section()+html:html.slice(0,i)+section()+html.slice(i);
 };
 const base=render;
 render=()=>{
  base();
  if(s.logged&&location.hash==='#history')fxAll();      // “MASS记录”里的队伍滑动视图也要套上缩放/淡入淡出
  if(!s.logged||!guildRoute())return;
  $('#view').innerHTML=guildPage();
  fxAll();
  document.querySelectorAll('#nav a').forEach(a=>a.classList.toggle('active',a.getAttribute('href')==='#battles'));
  load(false);
 };
 document.addEventListener('click',e=>{
  const sum=e.target.closest('[data-wt-sum]');
  if(!sum||!guildRoute())return;
  e.preventDefault();
  const id=sum.dataset.wtSum;
  if(openBattle===id){openBattle='';render();return}
  openBattle=id;render();loadDetail(id,sum.dataset.wtG);
 });

 // 小队左右滑：点上面的队号滚到对应小队；滑动时高亮当前队号（按每一队的真实位置算，队与队之间有间距）
 const swipePos=(box,i)=>box.children[i].offsetLeft-box.offsetLeft;
 // 淡入淡出 + 缩放：当前这队最大最清楚，旁边的队缩小、变淡并往后退（露出一部分武器图标，提示可以滑）
 const fx=box=>{
  if(!box||!box.children.length)return;
  const step=box.children.length>1?swipePos(box,1)-swipePos(box,0):box.clientWidth;
  for(let i=0;i<box.children.length;i++){
   const d=(swipePos(box,i)-box.scrollLeft)/Math.max(1,step),p=Math.min(1,Math.abs(d)),el=box.children[i];
   el.style.transform=`scale(${(1-0.09*p).toFixed(3)})`;
   el.style.opacity=(1-0.5*p).toFixed(3);
   el.style.transformOrigin=d>0?'left center':'right center';
   el.style.zIndex=String(10-Math.round(p*5));
  }
 };
 fxAll=()=>document.querySelectorAll('[data-wt-swipe]').forEach(fx);
 document.addEventListener('click',e=>{
  const go=e.target.closest('[data-wt-go]');
  if(!go)return;
  const box=go.closest('.saved-battle-detail,.ms-squad-body').querySelector('[data-wt-swipe]');
  box.scrollTo({left:swipePos(box,Number(go.dataset.wtGo)),behavior:'smooth'});
 });
 document.addEventListener('scroll',e=>{
  const box=e.target;
  if(!box||!box.matches||!box.matches('[data-wt-swipe]'))return;
  fx(box);
  let best=0;
  for(let i=1;i<box.children.length;i++)if(Math.abs(swipePos(box,i)-box.scrollLeft)<Math.abs(swipePos(box,best)-box.scrollLeft))best=i;
  const nav=box.closest('.saved-battle-detail,.ms-squad-body').querySelector('.wt-nav');
  nav.querySelectorAll('button').forEach((b,k)=>{
   const on=k===best;
   if(on&&!b.classList.contains('on'))nav.scrollTo({left:b.offsetLeft-nav.clientWidth/2+b.clientWidth/2,behavior:'smooth'});
   b.classList.toggle('on',on);
  });
 },true);
 // 手机右滑（从左边 80px 内起滑）回到战报页
 let sx=0,sy=0,tracking=false;
 document.addEventListener('touchstart',e=>{const t=e.touches[0];tracking=guildRoute()&&e.touches.length===1&&t.clientX<=80&&!e.target.closest('[data-wt-swipe]');sx=t.clientX;sy=t.clientY},{passive:true});
 document.addEventListener('touchend',e=>{if(!tracking)return;tracking=false;const t=e.changedTouches[0],dx=t.clientX-sx,dy=t.clientY-sy;if(dx>70&&Math.abs(dx)>Math.abs(dy)*1.8&&guildRoute())(window.guildkitGo?window.guildkitGo('#battles'):location.hash='battles')},{passive:true});
 const before=bind;
 bind=()=>{before();if(location.hash==='#battles'||guildRoute())load(false)};
 window.addEventListener('hashchange',()=>{openBattle=''});
 render();
})();
