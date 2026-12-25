'use strict';
// MASS 记录（重做）：只显示管理员已封存的记录（按场或按天），每条一张主题色卡片：
// ⟦guild⟧人数、联盟人数、公会击杀、联盟击杀，以及公会成员的击杀与死亡；卡片上有封存时间。
(()=>{
 let payload=null,failed=false,loading=false,loadedAt=0;const open=new Set();
 const L=(...a)=>tr(...a);
 const T={
  title:()=>L('MASS记录','MASS紀錄','MASS records','บันทึก MASS','MASS 기록','Hồ sơ MASS'),
  note:()=>L('只显示管理员已封存的记录。','只顯示管理員已封存的紀錄。','Only records sealed by admins are shown.','แสดงเฉพาะบันทึกที่ผู้ดูแลปิดสรุปแล้ว','관리자가 봉인한 기록만 표시됩니다.','Chỉ hiển thị hồ sơ đã được admin niêm phong.'),
  empty:()=>L('还没有封存的记录。管理员封存后会显示在这里。','還沒有封存的紀錄。管理員封存後會顯示在這裡。','No sealed records yet. They appear here once an admin seals them.','ยังไม่มีบันทึกที่ปิดสรุป','아직 봉인된 기록이 없습니다.','Chưa có hồ sơ niêm phong. Sẽ hiện ở đây khi admin niêm phong.'),
  fail:()=>L('记录读取失败，请刷新重试。','紀錄讀取失敗，請重新整理。','Could not load records. Retry.','โหลดไม่สำเร็จ','불러오지 못했습니다.','Không thể tải bản ghi. Thử lại.'),
  loading:()=>L('正在读取…','讀取中…','Loading…','กำลังโหลด…','불러오는 중…','Đang tải…'),
  byDay:()=>L('按天','按天','Daily','รายวัน','일별','Hằng ngày'),byMass:()=>L('按场','按場','Per MASS','รายรอบ','회차별','Mỗi MASS'),
  members:()=>L('⟦guild⟧人数','⟦guild⟧人數','⟦game⟧ players','สมาชิก ⟦game⟧','⟦game⟧ 인원','Người chơi ⟦game⟧'),
  alliance:()=>L('联盟人数','聯盟人數','Alliance players','สมาชิกพันธมิตร','연합 인원','Người chơi liên minh'),
  guildKills:()=>L('公会击杀','公會擊殺','Guild kills','คิลกิลด์','길드 킬','Hạ gục của guild'),
  allianceKills:()=>L('联盟击杀','聯盟擊殺','Alliance kills','คิลพันธมิตร','연합 킬','Hạ gục của liên minh'),
  battles:n=>L(`${n} 场战斗`,`${n} 場戰鬥`,`${n} battle${n===1?'':'s'}`,`${n} การรบ`,`전투 ${n}회`,`${n} trận`),
  sealed:()=>L('封存于','封存於','Sealed','ปิดสรุปเมื่อ','봉인','Đã niêm phong'),
  test:()=>L('测试数据','測試資料','Test data','ข้อมูลทดสอบ','테스트 데이터','Dữ liệu thử'),
  rank:()=>L('击杀排名','擊殺排名','Kill ranking','อันดับคิล','킬 순위','Xếp hạng hạ gục'),
  you:()=>L('我','我','You','ฉัน','나','Bạn'),
  noMe:()=>L('这一天没有你的战绩记录','這一天沒有你的戰績紀錄','No record for you on this day','ไม่มีบันทึกของคุณในวันนี้','이 날 내 기록이 없습니다','Bạn không có hồ sơ trong ngày này'),
  kills:()=>L('击杀','擊殺','K','คิล','킬','K'),deaths:()=>L('死亡','死亡','D','ตาย','데스','D'),
  showAll:n=>L(`展开全部 ${n} 人`,`展開全部 ${n} 人`,`Show all ${n}`,`ดูทั้งหมด ${n}`,`전체 ${n}명 보기`,`Hiện tất cả ${n}`),
  fold:()=>L('收起','收起','Collapse','ย่อ','접기','Thu gọn')
 };
 const fmt=(at,opts)=>new Intl.DateTimeFormat(lang,{timeZone:'Asia/Shanghai',...opts}).format(new Date(at*1000));
 const clock=at=>fmt(at,{hour:'2-digit',minute:'2-digit',hour12:false});
 const stamp=at=>fmt(at,{year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hour12:false});
 const num=n=>Number(n||0).toLocaleString(lang);
 function card(r){
  const day=r.kind==='day';
  // 排名：只显示前五名 + 当前登录的人（不在前五也单独列出，带名次）；当天没有他的战绩就给一行说明
  const me=String(window.viewerName?.()||'').toLowerCase(),position=me?r.members.findIndex(m=>m.name.toLowerCase()===me):-1;
  const row=(m,rank,mine)=>`<li class="${mine?'mine':''}"><i>${rank}</i><b>${esc(m.name)}${mine?`<em>${T.you()}</em>`:''}</b><span class="k">${num(m.kills)}</span><span class="d">${num(m.deaths)}</span></li>`;
  let board=r.members.slice(0,5).map((m,i)=>row(m,i+1,i===position)).join('');
  if(position>=5)board+=`<li class="gap" aria-hidden="true"><i></i><b>⋯</b></li>`+row(r.members[position],position+1,true);
  else if(position<0&&me)board+=`<li class="none"><i></i><b>${T.noMe()}</b></li>`;
  const heading=day?fmt(r.start,{year:'numeric',month:'long',day:'numeric',weekday:'short'}):esc(r.title);
  const sub=day?T.battles(r.battles):`${fmt(r.start,{month:'2-digit',day:'2-digit'})} ${clock(r.start)} – ${clock(r.end)} · ${T.battles(r.battles)}`;
  const stat=(label,value,key)=>`<div class="ms-stat ${key}"><strong>${num(value)}</strong><span>${label}</span></div>`;
  return `<article class="ms-card ${day?'is-day':'is-mass'}" data-seal-id="${esc(r.id)}">
   <header><div><span class="ms-kind">${day?T.byDay():T.byMass()}</span>${r.test?`<span class="ms-kind ms-test">${T.test()}</span>`:''}<h2>${heading}</h2><p>${sub}</p></div></header>
   <div class="ms-stats">${stat(T.members(),r.guild_players,'a')}${stat(T.alliance(),r.alliance_players,'b')}${stat(T.guildKills(),r.guild_kills,'c')}${stat(T.allianceKills(),r.alliance_kills,'d')}</div>
   <div class="ms-members"><h3><span>${T.rank()}</span><span class="k">${T.kills()}</span><span class="d">${T.deaths()}</span></h3><ol>${board}</ol></div>
   ${attendanceBlock(r)}
   ${squadsBlock(r)}
   <footer>${T.sealed()} ${stamp(r.sealed_at)}</footer>
  </article>`;
 }
 // 封存时一并保存的⟦guild⟧各队配置：每场战斗一段，左右滑动看各队（和“关注公会”的战报详情同一套视图：职责着色、指挥/炸弹队标签、武器只显示图标）
 function squadsBlock(r){
  if(!r.squads||!r.squads.length||!window.GuildSquadView)return '';
  const title=L('队伍配置','隊伍配置','Squads','การจัดทีม','팀 구성','Tổ đội');
  const people=L('人出勤','人出勤','attended','คนเข้าร่วม','명 출석','đã tham dự');
  return `<details class="ms-squads" open><summary>${title}<small>${T.battles(r.squads.length)}</small></summary>${r.squads.map(b=>`<section class="ms-squad-battle"><h4><span>${clock(Date.parse(b.start)/1000)}</span><b>${b.kills} / ${b.deaths}</b><small>${b.attendance} ${people}</small></h4><div class="ms-squad-body">${window.GuildSquadView(b)}</div></section>`).join('')}</details>`;
 }
 // 封存时一并保存的出勤标记：迟到（点已进队时间比开组晚 20 分钟以上）、填表未来、不填表自己来了、备选
 function attendanceBlock(r){
  const list=(r.attendance||[]).filter(a=>a.late?.length||a.no_show?.length||a.walk_in?.length||a.standby?.length||a.joined||a.weapons?.length);
  const extra=(r.extra_battles||[]).length;
  if(!list.length&&!extra)return '';
  const title=L('出勤情况','出勤情況','Attendance','การเข้าร่วม','출석 현황','Điểm danh');
  const names=(label,cls,items)=>items.length?`<p class="ms-att ${cls}"><b>${label}</b><span>${items.map(esc).join('、')}</span></p>`:'';
  const body=list.map(a=>{
   const late=(a.late||[]).map(x=>`${x.name} ${L('迟到'+x.minutes+'分','遲到'+x.minutes+'分','late '+x.minutes+' min','สาย '+x.minutes+' นาที','지각 '+x.minutes+'분','Trễ '+x.minutes+' phút')}`);
   return `<section class="ms-att-act"><h4><span>${clock(Date.parse(a.start+':00+08:00')/1000)}</span><small>${a.joined}/${a.filled} ${L('已进队','已進隊','in party','เข้าทีมแล้ว','입장','trong party')}</small></h4>${names(L('迟到 ≥'+(a.lateMinutes||20)+' 分钟','遲到 ≥'+(a.lateMinutes||20)+' 分鐘','Late ≥'+(a.lateMinutes||20)+' min','สาย ≥'+(a.lateMinutes||20)+' นาที','지각 ≥'+(a.lateMinutes||20)+'분','Trễ ≥'+(a.lateMinutes||20)+' phút'),'late',late)}${names(L('填表未来','填表未來','Signed up, no show','ลงชื่อแต่ไม่มา','신청 후 불참','Đã đăng ký, không đến'),'no',a.no_show||[])}${names(L('不填表自己来了','不填表自己來了','Walk-in (no sign-up)','มาเองไม่ลงชื่อ','미신청 참가','Đến không đăng ký'),'walk',a.walk_in||[])}${names(L('备选','備選','Standby','สำรอง','대기','Dự bị'),'stand',a.standby||[])}${names(L('锁定武器','鎖定武器','Locked weapons','อาวุธที่ล็อก','확정 무기','Vũ khí đã khóa'),'weapon',(a.weapons||[]).map(x=>x.name+' · '+(x.weaponName||L('未锁定','未鎖定','not locked','ยังไม่ล็อก','미확정','chưa khóa'))))}</section>`;
  }).join('');
  const added=extra?`<p class="ms-att extra"><b>${L('补充战报','補充戰報','Added battles','การรบที่เพิ่ม','추가 전투','Trận đã thêm')}</b><span>${extra}</span></p>`:'';
  return `<details class="ms-attendance" open><summary>${title}</summary>${body}${added}</details>`;
 }
 historyPage=()=>{
  const head=`<div class="page-head"><div><h1>${T.title()}</h1><p>${T.note()}</p></div></div>`;
  if(!payload)return head+`<section class="card">${failed?T.fail():T.loading()}</section>`;
  if(!payload.records.length)return head+`<section class="card ms-empty">${T.empty()}</section>`;
  return head+`<div class="ms-list">${payload.records.map(card).join('')}</div>`;
 };
 async function load(){
  if(loading)return;loading=true;
  try{const next=await siteApi('mass-seals');failed=false;const changed=JSON.stringify(payload)!==JSON.stringify(next);payload=next;loadedAt=Date.now();if(changed&&location.hash==='#history')render()}
  catch{failed=!payload;if(failed&&location.hash==='#history')render()}
  finally{loading=false}
 }
 const bindBefore=bind;
 bind=()=>{
  bindBefore();
  if(location.hash!=='#history')return;
  if(Date.now()-loadedAt>15000)load();
 };
 // 旧的“#mass-record/…”详情页链接：统一回到记录列表。
 const renderBefore=render;
 render=()=>{
  if(location.hash.startsWith('#mass-record/'))location.hash='history';
  renderBefore();
  // MASS 记录只保留首页一个入口：其它页面（如“我的”）里的记录入口去掉
  if((location.hash.slice(1)||'home')!=='home')document.querySelectorAll('#view a[href="#history"]').forEach(a=>a.remove());
 };
 // 手机右滑返回首页（只在 MASS 记录页生效；从屏幕左侧约 80px 内起滑，横向为主、距离足够）
 let sx=0,sy=0,tracking=false;
 document.addEventListener('touchstart',e=>{
  const t=e.touches[0];tracking=location.hash==='#history'&&e.touches.length===1&&t.clientX<=80&&!e.target.closest('[data-wt-swipe]');sx=t.clientX;sy=t.clientY;
 },{passive:true});
 document.addEventListener('touchend',e=>{
  if(!tracking)return;tracking=false;
  const t=e.changedTouches[0],dx=t.clientX-sx,dy=t.clientY-sy;
  if(dx>70&&Math.abs(dx)>Math.abs(dy)*1.8&&location.hash==='#history')location.hash='home';
 },{passive:true});
})();
