'use strict';
// Accounts page (preview, sample data). One wide switch (⟦coin⟧ / 虹吸库存); under it your own balance on the left and
// your records on the right; one shared leaderboard (top 10 + your own place); a members list that shows who is exempt.
// All numbers are sample data derived from the real roster names; nothing here reads or writes the real ledger.
// Exempt tags are a preview-only local toggle in the admin view until the admin backend provides them.
(()=>{
 const A=(...a)=>tr(...a);
 const hash=v=>{let h=2166136261;for(const c of String(v)){h^=c.charCodeAt(0);h=Math.imul(h,16777619)}return h>>>0};
 const fmt=(v,isCoin)=>isCoin?coin(v):String(v);
 const signed=(v,isCoin)=>(v>0?'+':v<0?'−':'')+fmt(Math.abs(v),isCoin);
 const date=d=>d||'2026.11.14';
 // ---- own records (sample deposits + admin spending; MASS settlement from the demo ledger is included) ----
 const cloud=()=>window.GUILDKIT_CLOUD_MODE?window.GUILDKIT_ACCOUNTS:null;
 const coinRecords=()=>{
  if(window.GUILDKIT_CLOUD_MODE)return cloud()?.coinRecords||[];
  const sample=[
   {reason:A('出勤奖励 · 战报','出勤獎勵 · 戰報','Attendance reward · battle','รางวัลเข้าร่วม · การรบ','출석 보상 · 전투','Thưởng điểm danh · trận'),amount:100000,date:'2026.11.12'},
   {reason:A('MASS 出勤','MASS 出勤','MASS attendance','เข้าร่วม MASS','MASS 출석','Điểm danh MASS'),amount:100000,date:'2026.11.12'},
   {reason:A('管理员支出 · 领装备','管理員支出 · 領裝備','Admin spend · gear','แอดมินจ่าย · อุปกรณ์','관리자 지출 · 장비','Chi tiêu admin · trang bị'),amount:-2400000,date:'2026.11.09'},
   {reason:A('金球奖励（均分）','金球獎勵（均分）','Gold orb reward (split)','รางวัลออร์บทอง (แบ่ง)','골드 오브 보상(분배)','Thưởng orb vàng (chia đều)'),amount:5000000,date:'2026.11.07'},
   {reason:A('试用期初余额','試用期初餘額','Trial opening balance','ยอดตั้งต้น','체험 초기 잔액','Số dư đầu thử nghiệm'),amount:30000,date:'2026.11.01'}
  ];
  const led=[...s.ledger].reverse().map(r=>({reason:r.reasonKey?t(r.reasonKey):r.reason,amount:r.amount,date:r.date}));
  return [...led,...sample];
 };
 const siphonRecords=()=>window.GUILDKIT_CLOUD_MODE?(cloud()?.siphonRecords||[]):[
  {reason:A('虹吸入库（示例）','虹吸入庫（示例）','Siphon in (sample)','รับเข้า (ตัวอย่าง)','입고(예시)','Siphon vào (mẫu)'),amount:300,date:'2026.11.13'},
  {reason:A('虹吸出库（示例）','虹吸出庫（示例）','Siphon out (sample)','จ่ายออก (ตัวอย่าง)','출고(예시)','Siphon ra (mẫu)'),amount:-60,date:'2026.11.12'}
 ];
 // ---- members (names from the real roster; values are deterministic samples) ----
 const members=()=>{
  if(window.GUILDKIT_CLOUD_MODE)return cloud()?.members||[];
  const vId=realProfile?.viewer.id,vName=realProfile?.viewer.name||'player001';
  const src=realProfile?realProfile.members.map(p=>({id:p.id,name:p.name,att:p.attendance,left:realProfile.roster.find(r=>r.id===p.id)?.active===false}))
   :[['m1','Player012',50],['m2','Player013',30],['m3',vName,13],['m4','FormerMember',4]].map(([id,name,att])=>({id,name,att,left:name==='FormerMember'}));
  const meId=vId||'m3',myCoin=coinRecords().reduce((n,r)=>n+r.amount,0),myInv=siphonRecords().reduce((n,r)=>n+r.amount,0);
  return src.map(p=>{
   const h=hash(p.id),me=p.id===meId;
   const exempt=s.exemptDemo&&Object.hasOwn(s.exemptDemo,p.id)?!!s.exemptDemo[p.id]:(!me&&h%11===0);
   return {id:p.id,name:p.name,left:p.left,me,exempt,
    coin:me?myCoin:Math.max(0,p.att*100000+((h%9)-3)*100000),
    inv:me?myInv:((h>>>3)%900)-280};
  });
 };
 // competition ranking (ties share a place), same idea as the home leaderboard
 const ranked=(list,key,asc)=>{
  const rows=[...list].sort((a,b)=>(asc?a[key]-b[key]:b[key]-a[key])||String(a.name).localeCompare(String(b.name)));
  let prev,place=0;rows.forEach((r,i)=>{if(i===0||r[key]!==prev)place=i+1;r.place=place;prev=r[key]});
  return rows;
 };
 const tag=(cls,text)=>`<em class="acct-tag ${cls}">${text}</em>`;
 const exemptTag=()=>tag('exempt',A('豁免','豁免','Exempt','ยกเว้น','면제','Miễn'));
 const leftTag=()=>tag('left',t('departed'));
 const placeBadge=p=>`<i class="${p<=3?'top'+p:''}">${p}</i>`;
 function monthlySiphonTotals(records,now=new Date()){
  const parts=new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Shanghai',year:'numeric',month:'2-digit'}).formatToParts(now);
  const year=Number(parts.find(p=>p.type==='year').value),month=Number(parts.find(p=>p.type==='month').value);
  const key=(y,m)=>`${y}-${String(m).padStart(2,'0')}`;
  const current=key(year,month),previous=month===1?key(year-1,12):key(year,month-1);
  const totals={[current]:0,[previous]:0};
  for(const row of records){
   const amount=Number(row.amount);if(!Number.isFinite(amount)||amount>=0)continue;
   const raw=String(row.date||'');let period='';
   if(/^\d{4}[-.]\d{2}[-.]\d{2}$/.test(raw))period=raw.slice(0,7).replace('.','-');
   else if(raw.includes('T')){const stamp=new Date(raw);if(Number.isFinite(stamp.getTime())){const p=new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Shanghai',year:'numeric',month:'2-digit'}).formatToParts(stamp);period=p.find(v=>v.type==='year').value+'-'+p.find(v=>v.type==='month').value}}
   if(Object.hasOwn(totals,period))totals[period]-=amount;
  }
  return {current,previous,currentTotal:totals[current],previousTotal:totals[previous]};
 }
 accounts=()=>{
  const isCoin=s.account!=='siphon',key=isCoin?'coin':'inv';
  const all=members().map(m=>({...m,exempt:!isCoin&&!!m.exempt}));
  const eligible=isCoin?all.filter(m=>m.coin>=0):all;           // coin: 0 or positive only
  const rows=ranked(eligible,key,!isCoin);                       // coin high→low; siphon most negative first
  const me=all.find(m=>m.me),meRow=rows.find(m=>m.me);
  const records=isCoin?coinRecords():siphonRecords();
  const totals=cloud()?.totals[isCoin?'coin':'siphon'];
  const inSum=totals?totals.in:records.filter(r=>r.amount>0).reduce((n,r)=>n+r.amount,0),outSum=totals?totals.out:records.filter(r=>r.amount<0).reduce((n,r)=>n-r.amount,0);
  const myVal=me?me[key]:0,neg=myVal<0;
  const labelIn=isCoin?A('累计存入','累計存入','Total in','รวมเข้า','누적 입금','Tổng vào'):A('累计入库','累計入庫','Total in','รวมเข้า','누적 입고','Tổng vào');
  const labelOut=isCoin?A('管理员支出','管理員支出','Admin spend','แอดมินจ่าย','관리자 지출','Chi tiêu admin'):A('累计出库','累計出庫','Total out','รวมออก','누적 출고','Tổng ra');
  const sw=`<div class="seg-switch seg-wide" data-switch="acct" role="group" aria-label="${esc(t('accounts'))}"><button data-account="coin" aria-pressed="${isCoin}">${t('coin')}</button><button data-account="siphon" aria-pressed="${!isCoin}">${t('siphon')}</button></div>`;
  const tags=[me?.exempt?exemptTag():'',!isCoin&&neg?tag('neg',A('负库存','負庫存','Negative','ติดลบ','마이너스','Âm')):''].join('');
  const left=`<section class="card acct-balance ${neg?'is-neg':''}"><div class="acct-bt"><small>${isCoin?t('balance'):A('我的库存','我的庫存','My stock','สต็อกของฉัน','내 재고','Kho của tôi')}</small><strong class="acct-big ${neg?'negative':''}">${fmt(myVal,isCoin)}</strong><div class="acct-tags">${tags}</div></div><dl class="acct-stats"><div><dt>${labelIn}</dt><dd class="positive">+${fmt(inSum,isCoin)}</dd></div><div><dt>${labelOut}</dt><dd class="negative">−${fmt(outSum,isCoin)}</dd></div></dl><div class="acct-myrank"><small>${A('我的名次','我的名次','My rank','อันดับของฉัน','내 순위','Hạng của tôi')}</small><strong>${meRow?'#'+meRow.place:'—'}<small> / ${rows.length}</small></strong></div></section>`;
  const shortReason=reason=>{
  const text=String(reason||'');
  if(/补贴|補貼/.test(text)&&!/撤销|撤銷|冲正|沖正|退回/.test(text))return A('岗位补贴','崗位補貼','Role subsidy','เงินสนับสนุนตำแหน่ง','역할 지원금','Trợ cấp vai trò');
  return text.split(/\s*[·｜|]\s*/)[0];
 };
 const item=r=>`<li><div class="acct-rec-top"><b>${esc(mtr(shortReason(r.reason)))}</b></div><div class="acct-rec-bot"><small>${date(r.date)}</small><strong class="${r.amount<0?'negative':'positive'}">${signed(r.amount,isCoin)}</strong></div></li>`;
  const first=records.slice(0,3),rest=records.slice(3);
  const detailCard=`<section class="card acct-details"><h3>${t('my_transactions')}<small>${isCoin?(cloud()?.coinTotal??records.length):records.length}</small></h3>${records.length?`<ul>${first.map(item).join('')}</ul>`:`<p class="empty">${t('empty')}</p>`}${rest.length?`<details class="acct-more"><summary>${A('全部','全部','All','ทั้งหมด','전체','Tất cả')} ${records.length}</summary><ul>${rest.map(item).join('')}</ul></details>`:''}</section>`;
  const monthly=cloud()?.months||monthlySiphonTotals(records);
  const monthlyCard=`<section class="card acct-details acct-monthly"><h3>${A('我的虹吸支出','我的虹吸支出','My siphon spending','การใช้พลังงานของฉัน','내 사이펀 지출','Chi tiêu Siphon của tôi')}</h3><div class="acct-monthly-grid">${[
   [A('本月','本月','This month','เดือนนี้','이번 달','Tháng này'),monthly.current,monthly.currentTotal],
   [A('上月','上月','Last month','เดือนก่อน','지난달','Tháng trước'),monthly.previous,monthly.previousTotal]
  ].map(([label,period,total])=>`<div class="acct-monthly-item"><small>${label}</small><strong>${total.toLocaleString(lang)}</strong><span>${period}</span></div>`).join('')}</div><p class="hint">${A('北京时间 · 仅计支出','北京時間 · 僅計支出','Beijing time · spending only','เวลาปักกิ่ง · เฉพาะจ่าย','베이징 시간 · 지출만','Giờ Bắc Kinh · chỉ chi tiêu')}</p></section>`;
  const siphonHistory=!isCoin?`<details class="card acct-details acct-siphon-history" ${s.siphonLedgerOpen?'open':''}><summary>${A('虹吸流水','虹吸流水','Siphon transactions','รายการพลังงาน','에너지 거래','Giao dịch Siphon')} <small>${cloud()?.siphonTotal??records.length}</small></summary>${records.length?`<ul>${records.map(item).join('')}</ul>`:`<p class="empty">${t('empty')}</p>`}</details>`:'';
  const right=isCoin?detailCard:monthlyCard;
  const top=rows.slice(0,10);
  const rowHtml=r=>`<li class="${r.me?'mine':''}">${placeBadge(r.place)}<span class="acct-name">${esc(r.name)}${r.exempt?exemptTag():''}${r.left?leftTag():''}</span><b class="${r[key]<0?'negative':''}">${fmt(r[key],isCoin)}</b></li>`;
  const selfLine=meRow
   ?`<div class="acct-self"><span>${esc(me.name)}${me.exempt?exemptTag():''}</span><b>#${meRow.place}<small> / ${rows.length}</small></b></div>`
   :`<div class="acct-self"><span>${esc(me?me.name:'')}</span><small>${A('余额为负，暂不进榜','餘額為負，暫不進榜','Negative balance — not ranked','ยอดติดลบ ไม่ติดอันดับ','잔액이 마이너스라 순위에 없음','Số dư âm — không xếp hạng')}</small></div>`;
  const rankCard=`<section class="card acct-rank"><div class="acct-rank-head"><h3>${t('leaderboard')}</h3><small>${isCoin?A('余额从高到低','餘額由高到低','Highest first','มากไปน้อย','높은 순','Cao nhất trước'):A('负库存最多在前','負庫存最多在前','Most negative first','ติดลบมากสุดก่อน','마이너스 많은 순','Âm nhiều nhất trước')}</small></div><ol>${top.map(rowHtml).join('')}</ol>${selfLine}</section>`;
  const exemptCount=all.filter(m=>m.exempt).length;
  const list=ranked(all,key,!isCoin);
  const memberRow=r=>`<div class="acct-member ${r.exempt?'is-exempt':''}" data-person="${esc(r.name.toLowerCase())}"><div class="acct-name"><b>${esc(r.name)}</b>${r.exempt?exemptTag():''}${r.left?leftTag():''}</div>${s.admin?`<button type="button" class="exempt-toggle" data-exempt="${esc(r.id)}" aria-pressed="${r.exempt}">${A('豁免','豁免','Exempt','ยกเว้น','면제','Miễn')}</button>`:''}<strong class="${r[key]<0?'negative':''}">${fmt(r[key],isCoin)}</strong></div>`;
  const membersCard=`<details class="card acct-members"><summary><span>${A('公会成员','公會成員','Guild members','สมาชิกกิลด์','길드원','Thành viên guild')} <small>${all.length}</small></span><span class="acct-ex-count">${A('豁免','豁免','Exempt','ยกเว้น','면제','Miễn')} ${exemptCount}</span></summary>${s.admin?`<p class="hint">${A('管理员视角：点“豁免”可标记（预览示例，正式版由后台设置）。','管理員視角：點「豁免」可標記（預覽示例，正式版由後台設定）。','Admin view: tap “Exempt” to tag (preview sample; the real tag comes from the backend).','มุมมองแอดมิน: แตะ “ยกเว้น” เพื่อติดแท็ก (ตัวอย่าง)','관리자 보기: “면제”를 눌러 표시(미리보기 예시)','Chế độ admin: chạm “Miễn” để gắn thẻ (mẫu xem trước; thẻ thật lấy từ backend).')}</p>`:''}<input id="search" placeholder="${esc(t('search'))}"><label class="acct-only-ex"><input type="checkbox" id="onlyExempt"> ${A('只看豁免','只看豁免','Exempt only','เฉพาะยกเว้น','면제만','Chỉ miễn')} (${exemptCount})</label><div class="acct-member-list">${list.map(memberRow).join('')}</div></details>`;
  return title('accounts')+sw+`<div class="acct-top">${left}${right}</div>`+siphonHistory+rankCard+membersCard+`<p class="hint acct-note">${window.GUILDKIT_CLOUD_MODE?A('云端账目 · 与公会后台同步','雲端帳目 · 與公會後台同步','Cloud accounts · synced with guild dashboard','บัญชีคลาวด์ · ซิงก์กับแดชบอร์ด','클라우드 장부 · 길드 관리와 동기화','Tài khoản đám mây · đồng bộ với bảng điều khiển guild'):A('示例数据：成员名取自真实名册，金额与库存为演示值。','示例資料：成員名取自真實名冊，金額與庫存為演示值。','Sample data: names come from the real roster; amounts and stock are demo values.','ข้อมูลตัวอย่าง: ชื่อมาจากรายชื่อจริง ส่วนจำนวนเป็นค่าสาธิต','예시 데이터: 이름은 실제 명단, 금액과 재고는 데모 값입니다.','Dữ liệu mẫu: tên lấy từ danh sách thật; số tiền và kho là giá trị demo.')}</p>`;
 };
 // admin preview toggle for the exempt tag
 const base=render;
 render=function(){
  base.apply(this,arguments);
  document.querySelector('.acct-siphon-history')?.addEventListener('toggle',e=>{s.siphonLedgerOpen=e.target.open;save()});
  document.querySelector('#onlyExempt')?.addEventListener('change',e=>document.querySelector('.acct-member-list')?.classList.toggle('only-exempt',e.target.checked));
  document.querySelectorAll('[data-exempt]').forEach(b=>b.onclick=()=>{
   const id=b.dataset.exempt,cur=b.getAttribute('aria-pressed')==='true';
   s.exemptDemo={...(s.exemptDemo||{}),[id]:!cur};save();
   const open=document.querySelector('.acct-members')?.open;render();
   if(open){const d=document.querySelector('.acct-members');if(d)d.open=true}
  });
 };
 render();
})();
