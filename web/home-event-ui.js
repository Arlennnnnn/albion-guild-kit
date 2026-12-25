'use strict';
// Home-only presentation. Does not replace the registration page or financial rules.
(()=>{
 const L=(...a)=>tr(...a);let daily=null,dayKey='',loading=false,error=false,lastFetch=0,dailyOwner='',checkedDay='';
 const identity=()=>window.__viewer?.id||realProfile?.viewer?.id||'';
 function today(){const p=new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Shanghai',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(new Date());return ['year','month','day'].map(k=>p.find(v=>v.type===k).value).join('-')}
 function published(){const now=Date.now();const eligible=massActivities().filter(a=>{if(a.id==='demo-original'||a.cancelled||a.state?.cancelled||a.state?.sealed)return false;const at=Date.parse(a.start+':00+08:00');if(!Number.isFinite(at))return false;const dayEnd=Date.parse(a.start.slice(0,10)+'T00:00:00+08:00')+86400000;return now<dayEnd});return eligible.find(a=>a.id===s.activeMassId)||eligible.sort((a,b)=>a.start.localeCompare(b.start))[0]||null}
 window.GUILDKIT_PUBLISHED_MASS=published;   // 首页与 MASS 报名页共用同一条“是否有已发布 MASS”规则（见 mass-gate.js）
 // 同晚多场：一张首页卡片同时显示每一场的开组时间、各自报名人数和“我”的报名情况（第1场金色、第2场蓝色）。
 // 红黑撞色的 MASS 卡片：同晚多场与单场共用同一套版式；每一场各有自己的集合地点（都一样时只写一次）。
 const mxPin='<svg class="mx-pin" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 22s7-6.2 7-12a7 7 0 1 0-14 0c0 5.8 7 12 7 12z" fill="currentColor"/><circle cx="12" cy="10" r="2.6" fill="#0b0b0d"/></svg>';
 function multiEventCard(list){
  const viewer=(realProfile?.viewer?.name||window.__viewer?.name||'').toLowerCase(),first=list[0],multi=list.length>1;
  const stateOf=x=>(x.id===activeMass().id?massState():x.state)||{};
  const info=x=>{const st=stateOf(x),edits=st.rowEdits||{},names=Object.values(edits).filter(v=>typeof v==='string'&&v.trim());const key=Object.entries(edits).find(([,v])=>String(v).trim().toLowerCase()===viewer)?.[0];const tid=key?.split(':')[0],cfg=st.massConfig||{},teamIndex=(cfg.teams||[]).findIndex(t=>t.id===tid),bomb=(cfg.bombs||[]).find(b=>b.id===tid),spec=tid==='special'?cfg.special?.[Number(key.split(':')[1])]:bomb?bomb.slots?.[Number(key.split(':')[1])]:(cfg.teams||[])[teamIndex]?.slots?.[Number(key?.split(':')[1])];return {count:names.length,mine:!!key,team:bomb?L('炸弹队','炸彈隊','Bomb squad','ทีมบอมบ์','폭탄 분대','Đội Bomb')+' · '+bomb.name:tid==='special'?t('looter'):L('第'+(teamIndex+1)+'队','第'+(teamIndex+1)+'隊','Team '+(teamIndex+1),'ทีม '+(teamIndex+1),(teamIndex+1)+'팀','Đội '+(teamIndex+1)),weapon:spec?.equipment?weaponName(spec.equipment):''}};
  const infos=list.map(info),anyMine=infos.some(i=>i.mine),unique=new Set(list.flatMap(x=>Object.values(stateOf(x).rowEdits||{}).filter(v=>typeof v==='string'&&v.trim()).map(v=>v.trim().toLowerCase()))).size;
  const date=new Intl.DateTimeFormat(lang,{timeZone:'Asia/Shanghai',month:'long',day:'numeric'}).format(new Date(first.start+':00+08:00'));
  const tba=L('地点待公布','地點待公布','To be announced','รอประกาศ','추후 공지','Sẽ thông báo'),locs=list.map(x=>(x.location||'').trim()),common=locs.every(v=>v===locs[0]);
  const short=i=>infos[i].mine?L('已报名','已報名','Registered','สมัครแล้ว','신청 완료','Đã đăng ký')+' · '+infos[i].team:L('未报名','未報名','Not registered','ยังไม่สมัคร','미신청','Chưa đăng ký');
  const slotName=(x,i)=>multi?L('第'+(x.slot||i+1)+'场','第'+(x.slot||i+1)+'場','Slot '+(x.slot||i+1),'รอบที่ '+(x.slot||i+1),(x.slot||i+1)+'회차','Lượt '+(x.slot||i+1)):L('开组','開組','Start','เริ่ม','집결','Bắt đầu');
  return `<section class="mx-card mx-home home-event ${multi?'home-event-multi':''}"><header class="mx-head"><div class="mx-date"><small>MASS</small><h2>${esc(date)}</h2></div><span class="mx-tag">${multi?L('同晚 '+list.length+' 场','同晚 '+list.length+' 場','Tonight · '+list.length+' slots','คืนนี้ '+list.length+' รอบ','오늘 밤 '+list.length+'회','Tối nay '+list.length+' lượt'):`${unique} ${L('人已报名','人已報名','registered','คนสมัครแล้ว','명 신청','đã đăng ký')}`}</span></header>${common?`<p class="mx-place">${mxPin}<span>${esc(locs[0]||tba)}</span></p>`:''}<div class="mx-slots n${list.length}">${list.map((x,i)=>`<div class="mx-slot s${x.slot||i+1}"><div class="mx-time"><i>${slotName(x,i)}</i><b>${esc(x.start.slice(11,16))}</b></div><div class="mx-body"><span class="mx-count"><b>${infos[i].count}</b>${L('人','人',' ppl','คน','명',' người')}</span>${common?'':`<p class="mx-place">${mxPin}<span>${esc(locs[i]||tba)}</span></p>`}<p class="mx-state ${infos[i].mine?'registered':''}" title="${esc(infos[i].weapon)}">${esc(short(i))}</p></div></div>`).join('')}</div><a class="mx-cta" href="#mass" data-home-mass="${esc(first.id)}">${anyMine?L('查看我的报名','查看我的報名','View registration','ดูการสมัคร','내 신청 보기','Xem đăng ký'):multi?L('选择场次与位置','選擇場次與位置','Choose slot & position','เลือกรอบและตำแหน่ง','회차와 역할 선택','Chọn ô & vị trí'):L('选择队伍与位置','選擇隊伍與位置','Choose team & position','เลือกทีมและตำแหน่ง','팀과 역할 선택','Chọn đội & vị trí')} ↗</a></section>`;
 }
 function eventCard(){
  if(!shared.ready)return `<section class="card hero home-event"><h2>${L('MASS活动','MASS活動','MASS activity','กิจกรรม MASS','MASS 활동','Hoạt động MASS')}</h2><p>${L('正在读取已发布活动…','正在讀取已發布活動…','Loading published activities…','กำลังโหลดกิจกรรม…','게시된 활동 불러오는 중…','Đang tải hoạt động đã công bố…')}</p></section>`;
  const a=published();
  if(!a)return `<section class="card hero home-event home-event-empty"><h2>${L('当前暂无开放的MASS','目前暫無開放的MASS','No open MASS','ยังไม่มี MASS ที่เปิดรับ','신청 가능한 MASS가 없습니다','Không có MASS đang mở')}</h2><p>${L('活动未发布或已组队完成，新活动开放后会显示在这里。','活動未發佈或已組隊完成，新活動開放後會顯示在這裡。','Activities are unpublished or finalized. New open activities will appear here.','กิจกรรมยังไม่ประกาศหรือจัดทีมเสร็จแล้ว','활동이 미게시 또는 편성 완료 상태입니다. 새 활동이 열리면 표시됩니다.','Hoạt động chưa công bố hoặc đã chốt. Hoạt động mới sẽ hiện ở đây.')}</p>${s.admin?`<a class="red" href="#mass-create">${L('发布MASS','發布MASS','Publish MASS','ประกาศ MASS','MASS 게시','Đăng MASS')} ↗</a>`:''}</section>`;
  const mates=a.group?massActivities().filter(x=>x.group===a.group&&!x.cancelled&&!x.state?.cancelled&&!x.state?.sealed).sort((p,q)=>(p.slot||0)-(q.slot||0)):[];
  return multiEventCard(mates.length>1?mates:[a]);
 }
 function summary(){
  const valid=daily&&dailyOwner===identity(),d=valid?daily:null;
  const guild=d?.guild,me=d?.me,kd=guild&&guild.deaths>0?(guild.kills/guild.deaths).toFixed(2):'—';
  const label=(...a)=>L(...a);
   if(document.documentElement.hasAttribute('data-pc')){
    // 电脑新版：战报卡信息更丰富（同一份 guild-battles 数据：当日战斗列表 + 击杀榜 + 我的表现）
    const hhmm=v=>{try{return new Intl.DateTimeFormat('en-GB',{timeZone:'Asia/Shanghai',hour:'2-digit',minute:'2-digit',hour12:false}).format(new Date(v))}catch{return '--:--'}};
    const mineName=String(realProfile?.viewer?.name||'').toLowerCase();
    const fights=(d?.battles||[]).map(b=>`<div class="tb-row"><i>${hhmm(b.start)}</i><span>${esc(b.alliance||'')}${b.guild_players!=null?` · ${b.guild_players}${label('人','人','p','คน','명','p')}`:''}</span><b>${b.kills}<small>/</small>${b.deaths}</b><u>${b.kd_label||'—'}</u>${b.me?`<s>${label('我','我','Me','ฉัน','나','Tôi')} ${b.me.kills}/${b.me.deaths}</s>`:''}</div>`).join('');
    const killers=[...(d?.members||[])].sort((a,b)=>b.kills-a.kills||a.deaths-b.deaths).slice(0,10).map((m,i)=>`<div class="tb-row${String(m.name).toLowerCase()===mineName?' mine':''}"><i>${i+1}</i><span>${esc(m.name)}</span><b>${m.kills}<small>/</small>${m.deaths}</b></div>`).join('');
    return `<section class="home-daily-strip today-battle-card tb2" aria-label="${label('最近战报','最近戰報','Latest battles','การรบล่าสุด','최근 전투','Trận mới nhất')}">
     <header class="today-battle-heading"><div><h2>${label('最近战报','最近戰報','Latest battles','การรบล่าสุด','최근 전투','Trận mới nhất')}</h2><p>${dayKey?esc((dayKey.slice(0,4)===today().slice(0,4)?dayKey.slice(5):dayKey).replaceAll('-',' / ')):'—'}<span>·</span>${d?guild.battles:'—'} ${label('场有效战报','場有效戰報','eligible battles','การรบที่เข้าเกณฑ์','유효 전투','trận hợp lệ')}</p></div><a href="#battles" id="homeTodayBattles">${label('查看战报','查看戰報','View battles','ดูการรบ','전투 보기','Xem trận')} <span aria-hidden="true">↗</span></a></header>
     <div class="tb-tiles"><div><strong>${guild?.kills??'—'}</strong><span>${t('kills')}</span></div><div><strong>${guild?.deaths??'—'}</strong><span>${t('deaths')}</span></div><div><strong>${kd}</strong><span>KD</span></div><div><strong>${guild?.people??'—'}</strong><span>${label('出勤人数','出勤人數','Participants','ผู้เข้าร่วม','출석 인원','Người tham gia')}</span></div></div>
     <div class="tb-body"><div class="tb-list"><h3>${label('当日战斗','當日戰鬥','Battles','การรบ','전투','Trận')}${d?` · ${d.battles?.length||0}`:''}</h3><div class="tb-rows">${fights}</div></div><div class="tb-list"><h3>${label('击杀榜','擊殺榜','Top kills','อันดับสังหาร','처치 순위','Kill nhiều nhất')}</h3><div class="tb-rows">${killers}</div></div></div>
     <div class="tb-me"><b>${label('我的表现','我的表現','My performance','ผลงานของฉัน','내 전적','Thành tích của tôi')}</b><span>${t('kills')}<strong>${me?.kills??'—'}</strong></span><span>${t('deaths')}<strong>${me?.deaths??'—'}</strong></span><span>${t('attendance')}<strong>${me?.attendance??'—'}</strong></span></div>
     ${error?`<div class="today-status" role="alert">${label('暂时无法读取战报','暫時無法讀取戰報','Unable to load battles','โหลดการรบไม่ได้','전투 불러오기 실패','Không thể tải trận')} <button id="homeDailyRetry">${label('重试','重試','Retry','ลองใหม่','다시 시도','Thử lại')}</button></div>`:d&&!guild.battles?`<p class="today-status">${label('暂无已保存的有效战报','暫無已儲存的有效戰報','No saved eligible battles','ยังไม่มีการรบที่เข้าเกณฑ์บันทึกไว้','저장된 유효 전투가 없습니다','Không có trận hợp lệ đã lưu')}</p>`:''}
    </section>`;
   }
  return `<section class="home-daily-strip today-battle-card" aria-label="${label('最近战报','最近戰報','Latest battles','การรบล่าสุด','최근 전투','Trận mới nhất')}">
   <header class="today-battle-heading"><div><h2>${label('最近战报','最近戰報','Latest battles','การรบล่าสุด','최근 전투','Trận mới nhất')}</h2><p>${dayKey?esc((dayKey.slice(0,4)===today().slice(0,4)?dayKey.slice(5):dayKey).replaceAll('-',' / ')):'—'}<span>·</span>${d?guild.battles:'—'} ${label('场有效战报','場有效戰報','eligible battles','การรบที่เข้าเกณฑ์','유효 전투','trận hợp lệ')}</p></div><a href="#battles" id="homeTodayBattles">${label('查看战报','查看戰報','View battles','ดูการรบ','전투 보기','Xem trận')} <span aria-hidden="true">↗</span></a></header>
   <div class="today-battle-main"><div class="today-guild"><small>${label('⟦guild⟧ · 公会战绩','⟦guild⟧ · 公會戰績','⟦guild_en⟧ · guild results','⟦guild_en⟧ · ผลกิลด์','⟦guild_en⟧ · 길드 전적','⟦guild_en⟧ · kết quả guild')}</small><div class="today-score"><div><strong>${guild?.kills??'—'}</strong><span>${t('kills')}</span></div><i aria-hidden="true">/</i><div><strong>${guild?.deaths??'—'}</strong><span>${t('deaths')}</span></div></div><span class="today-kd">KD <b>${kd}</b></span></div><div class="today-attendance"><strong>${guild?.people??'—'}</strong><span>${label('出勤人数','出勤人數','Participants','ผู้เข้าร่วม','출석 인원','Người tham gia')}</span><small>${label('当日去重','當日去重','Unique today','ไม่ซ้ำวันนี้','오늘 중복 제외','Không trùng hôm nay')}</small></div></div>
   <div class="today-personal"><b>${label('我的表现','我的表現','My performance','ผลงานของฉัน','내 전적','Thành tích của tôi')}</b><p><span>${t('kills')}</span><strong>${me?.kills??'—'}</strong></p><p><span>${t('deaths')}</span><strong>${me?.deaths??'—'}</strong></p><p><span>${t('attendance')}</span><strong>${me?.attendance??'—'}</strong></p></div>
   ${error?`<div class="today-status" role="alert">${label('暂时无法读取战报','暫時無法讀取戰報','Unable to load battles','โหลดการรบไม่ได้','전투 불러오기 실패','Không thể tải trận')} <button id="homeDailyRetry">${label('重试','重試','Retry','ลองใหม่','다시 시도','Thử lại')}</button></div>`:d&&!guild.battles?`<p class="today-status">${label('暂无已保存的有效战报','暫無已儲存的有效戰報','No saved eligible battles','ยังไม่มีการรบที่เข้าเกณฑ์บันทึกไว้','저장된 유효 전투가 없습니다','Không có trận hợp lệ đã lưu')}</p>`:''}
  </section>`;
 }
 const oldHome=home;home=()=>{const template=document.createElement('template');template.innerHTML=oldHome();const old=template.content.querySelector('.home-mass>.hero');if(old){old.insertAdjacentHTML('beforebegin',eventCard());old.remove()}template.content.querySelector('.home-top')?.insertAdjacentHTML('afterend',summary());return template.innerHTML};
 function battleDay(value){
  const date=new Date(typeof value==='number'?value*1000:value);
  if(!Number.isFinite(date.getTime()))throw Error(L('战报日期无效，请重试','戰報日期無效，請重試','Invalid battle date; retry','วันที่การรบไม่ถูกต้อง','전투 날짜가 유효하지 않습니다','Ngày trận không hợp lệ; thử lại'));
  const parts=new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Shanghai',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(date);
  return ['year','month','day'].map(k=>parts.find(p=>p.type===k).value).join('-');
 }
 async function load(force=false){
  if(loading||!s.logged||!['','#home'].includes(location.hash))return;
  const owner=identity(),key=today();
  if(!force&&dailyOwner===owner&&checkedDay===key&&Date.now()-lastFetch<60000)return;
  loading=true;
  try{
   const from=Date.parse(key+'T00:00:00+08:00')/1000,now=Date.now()/1000;
   let selectedDay=key,result=await siteApi('guild-battles?scope=recent&from='+from+'&to='+Math.min(now,from+86400-.001));
   if(owner!==identity())return;
   if(!result.guild.battles){
    // Discover the latest saved eligible day without assuming it was yesterday or in the last 30 days.
    const history=await siteApi('guild-battles?scope=recent&from=0&to='+(from-.001));
    if(owner!==identity())return;
    if(history.guild.battles){
     selectedDay=battleDay(history.latest||history.battles?.[0]?.start||history.battles?.[0]?.at);
     const start=Date.parse(selectedDay+'T00:00:00+08:00')/1000;
     result=await siteApi('guild-battles?scope=recent&from='+start+'&to='+(start+86400-.001));
    }else selectedDay='';
   }
   if(owner!==identity())return;
   daily=result;dailyOwner=owner;dayKey=selectedDay;checkedDay=key;lastFetch=Date.now();error=false;
  }catch{if(owner===identity()){error=true;lastFetch=Date.now()}}
  finally{loading=false;if(['','#home'].includes(location.hash)&&mayRenderShared())render()}
 }
 const oldBind=bind;bind=()=>{oldBind();if(!['','#home'].includes(location.hash))return;$('#homeDailyRetry')?.addEventListener('click',()=>load(true));$('#homeTodayBattles')?.addEventListener('click',()=>{guildBattleView.scope='recent';guildBattleView.range='custom';guildBattleView.from=dayKey||today();guildBattleView.to=dayKey||today();guildBattleView.query='';guildBattleView.mine=false});document.querySelector('[data-home-mass]')?.addEventListener('click',e=>{const id=e.currentTarget.dataset.homeMass;if(id===activeMass().id)return;const target=massActivities().find(a=>a.id===id);if(!target)return;activeMass().state=massState();for(const field of scopeFields)s[field]=sharedClone(target.state[field]??(['rowEdits','rowWeaponEdits'].includes(field)?{}:null));s.activeMassId=id;s.followSharedMass=false;ensureMassConfig();save()});if(!loading&&!error)queueMicrotask(load)};
 window.addEventListener('focus',()=>load(true));window.addEventListener('hashchange',()=>load());setInterval(()=>{if(!document.hidden)load()},60000);render();
})();
