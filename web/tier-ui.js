'use strict';
// 段位改名（老手 / 专家 / 大师 / 宗师 / 禅师，对应游戏里 4.4 / 5.4 / 6.4 / 7.4 / 8.4）。
// 每张武器成就卡底部有“外环”按钮：只列该武器已达到的段位，点哪个，这张卡和（若是主武器）主武器卡就用哪个段位的外框与金边图标；
// 卡片上的徽章始终显示该武器已获得的最高段位。选择按账号、按武器保存在本机浏览器。
const tierNameTable={
 'zh-CN':['老手','专家','大师','宗师','禅师','Master'],
 'zh-TW':['老手','專家','大師','宗師','禪師','Master'],
 en:['Adept','Expert','Master','Grandmaster','Elder'],
 th:['Adept','Expert','Master','Grandmaster','Elder'],
 ko:['Adept','Expert','Master','Grandmaster','Elder']
};
const tierEnglish=tierNameTable.en;
for(const code of languages){const names=tierNameTable[code]||tierNameTable.en;tierKeys.forEach((key,i)=>{window.DEMO_LOCALES[code][key]=names[i]})}
// 文案里写死了“铜级 / 钻石”的两句，跟着改名。
siteText.needBronze=['主武器可任选，出勤次数照常累计成就','主武器可任選，出勤次數照常累計成就','Any weapon can be your main; attendance still counts toward ranks','เลือกอาวุธหลักได้ทุกชิ้น การเข้าร่วมยังนับระดับตามปกติ','아무 무기나 주무기로 선택 가능, 출석은 계속 등급에 반영','Chọn bất kỳ vũ khí chính nào; điểm danh vẫn tính hạng'];
siteText.max=['已达到禅师','已達到禪師','Elder achieved','ถึงระดับ Elder แล้ว','Elder 달성','Đạt Elder'];
siteText.earnedAt=['获得于','獲得於','Earned','ได้รับเมื่อ','달성일','Đã nhận'];
siteText.noDate=['获得时间未记录','獲得時間未記錄','Date not recorded','ไม่มีบันทึกวันที่','달성일 기록 없음','Chưa ghi ngày'];
let dateShown=null;      // {id,key}：当前点开了哪把武器的哪个段位的获得时间（只在本次浏览中有效）

const tierDay=ts=>{if(!ts)return '';try{return new Intl.DateTimeFormat('sv-SE',{timeZone:'Asia/Shanghai',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date(ts*1000))}catch{return ''}};
const ringLabel=['外环','外環','Ring','กรอบ','테두리','Nhẫn'];
// 游戏品质：老手=T4.4 … 禅师=T8.4。图标文件 icons/T{4..8}_{武器}@4.png
const tierItemTier=key=>4+tierKeys.indexOf(key);
function tierIconFor(weaponId,key,fallbackKey='MAIN_SWORD'){
  const base=!weaponId||weaponId==='BATTLE_MOUNT'?fallbackKey:String(weaponId).replace(/^T\d_/,'');
  return `icons/T${tierItemTier(key)}_${base}@4.png`;
}
const frameStorageKey=weaponId=>'guildkit-frame:'+(realProfile?.viewer?.id||'')+':'+weaponId;
function selectedRow(){return realProfile?.weapons.find(w=>w.id===realProfile.selected&&w.eligible)||null}
// 这把武器当前用哪个外环：保存的选择（不能超过已达到的最高段位），没选过就是最高段位
function chosenFrame(row){
  if(!row?.tier)return null;
  let saved='';try{saved=localStorage.getItem(frameStorageKey(row.id))||''}catch{}
  const at=tierKeys.indexOf(saved);
  return at>=0&&at<=tierKeys.indexOf(row.tier)?saved:row.tier;
}
const primaryBeforeTierUi=primary;
primary=()=>{
  const row=selectedRow(),frame=chosenFrame(row);
  if(!row||frame===row.tier)return primaryBeforeTierUi();
  const real=row.tier;row.tier=frame; // 只在生成这张卡的 HTML 时临时换成所选外环
  try{return primaryBeforeTierUi()}finally{row.tier=real}
};
function useIcon(img,src){if(!img)return;const original=img.getAttribute('src');img.onerror=()=>{img.onerror=null;img.src=original};img.src=src}
const bindBeforeTierUi=bind;
bind=()=>{
  bindBeforeTierUi();
  if(!realProfile)return;
  // 1) 主武器卡：所选外环对应的金边图标 + 英文小标
  const row=selectedRow(),frame=chosenFrame(row),card=document.querySelector('.weapon-profile');
  if(card&&row&&frame){
    if(row.id!=='BATTLE_MOUNT')useIcon(card.querySelector('.profile-v3-stage > img'),tierIconFor(row.id,frame)); // 战争坐骑没有品质图标，保留原图
    const small=card.querySelector('.weapon-profile-head b small');
    if(small)small.textContent=tierEnglish[tierKeys.indexOf(frame)].toUpperCase();
    // 主武器卡底部“老手 2 / 专家 5 / … / 禅师 100”：已达到的段位可点击，点哪个外环就换成哪个
    const earnedIndex=tierKeys.indexOf(row.tier);
    card.querySelectorAll('.profile-v3-levels > span').forEach((cell,i)=>{
      const key=tierKeys[i];
      if(row.id!=='BATTLE_MOUNT')cell.style.setProperty('--ghost',`url("${tierIconFor(row.id,key)}")`); // 按钮背后的武器虚影
      if(i>earnedIndex)return;
      cell.setAttribute('role','button');cell.tabIndex=0;cell.setAttribute('aria-pressed',String(key===frame));cell.classList.add('ring-option');
      const choose=()=>{try{localStorage.setItem(frameStorageKey(row.id),key)}catch{}dateShown=dateShown&&dateShown.id===row.id&&dateShown.key===key?null:{id:row.id,key};render()};      // 点哪个段位就显示哪个的获得时间，再点一次收起
      cell.onclick=choose;cell.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();choose()}};
    });
    // 只有点过某个段位，才在段位格下面显示它的获得时间
    const levels=card.querySelector('.profile-v3-levels'),shown=dateShown&&dateShown.id===row.id?dateShown.key:'',when=shown&&earnedIndex>=tierKeys.indexOf(shown)?tierDay(row.tier_dates?.[shown]):'';
    if(levels&&shown){const p=document.createElement('p');p.className='tier-date-line';p.innerHTML=when?`<b>${esc(t(shown))}</b> · ${esc(st('earnedAt'))} ${when}`:`<b>${esc(t(shown))}</b> · ${esc(st('noDate'))}`;levels.after(p)}
  }
  // 2) 成就页顶部“成就等级”：只展示五档名称与金边图标，不可点击
  const gallery=document.querySelector('.real-tier-gallery');
  if(gallery)gallery.querySelectorAll(':scope > div').forEach(cell=>{
    const key=tierKeys.find(k=>cell.classList.contains('tier-'+k)),medalSvg=cell.querySelector('.medal-svg');
    if(!key||!medalSvg)return;
    const img=document.createElement('img');img.className='tier-weapon';img.alt='';img.src=tierIconFor(row?.id,key);img.onerror=()=>img.replaceWith(medalSvg);medalSvg.replaceWith(img);
  });
  // 3) 每张武器成就卡：外框/图标跟随所选外环；徽章保持最高段位；底部加外环按钮（只列已达到的段位）
  document.querySelectorAll('.real-achievement').forEach((cardEl,i)=>{
    const entry=realProfile.weapons[i];if(!entry?.tier)return;
    const ring=chosenFrame(entry),top=tierKeys.indexOf(entry.tier);
    tierKeys.forEach(k=>cardEl.classList.remove('tier-'+k));cardEl.classList.add('tier-'+ring);
    if(entry.id!=='BATTLE_MOUNT')useIcon(cardEl.querySelector('.achievement-item-top > img'),tierIconFor(entry.id,ring));
    void top;
  });
};
