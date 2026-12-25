'use strict';
// 关注公会：后台选择要关注的公会、给每个公会单独设“公会最少出勤”，用卡片查看 KD / 出勤 / 每场战报；
// 点某一场进入“出勤与组队”：和 MASS 组队配置同款的队伍表（坦克、辅助、治疗、输出的顺序一致），每队表头下插入该队 KD；
// 指挥在公会卡片里设置一次（主 caller；副 caller 和炸弹队指挥可按需新增），所有战报通用；几个公会可以合并成一组按联盟战报显示。成员站“战报”页只读显示同样的数据。
const WK=window.adminKit,wApi=WK.api,wEsc=WK.esc,wPanel=WK.panel,wModal=WK.modal,wNotice=WK.notice,wRun=WK.run,wRender=WK.render,w$=WK.$;
const watchRoute=()=>location.hash.slice(1)==='watch';
let watchData=null,watchOpen='',watchBattle=null,watchDetail=null,watchDetailError='',watchSearch=null,watchCatalog=null;
const watchOperator=()=>localStorage.getItem('guildkit_operator')||'';
const watchWeapon=id=>id?((watchCatalog?.equipment||[]).find(w=>w.id===id)?.name||id.replace(/^T\d_/,'')):'—';
const watchTime=iso=>{const t=Date.parse(iso);if(!t)return '—';const d=new Date(t+8*3600000),p=n=>String(n).padStart(2,'0');return `${p(d.getUTCMonth()+1)}-${p(d.getUTCDate())} ${p(d.getUTCHours())}:${p(d.getUTCMinutes())}`};
const watchKd=(k,d)=>d?(k/d).toFixed(2):(k?'∞':'—');
const watchRoleName=r=>({tank:'坦克',healer:'治疗',support:'辅助',dps:'输出',battle_mount:'战争坐骑',unknown:'未知'})[r]||r||'';
const watchRoleAbbr={tank:'坦',support:'辅',healer:'奶',dps:'D',battle_mount:'战',unknown:'—'};
const watchFame=n=>n>=1e6?(n/1e6).toFixed(1)+'M':n>=1e3?Math.round(n/1e3)+'k':String(n||0);
const watchIcon=id=>typeof massEquipmentIcon==='function'&&id?massEquipmentIcon(id):'';

async function loadWatch(){
  try{watchData=await wApi('watch');if(!watchCatalog)watchCatalog=await wApi('mass/catalog').catch(()=>({equipment:[]}))}
  catch(error){watchData={guilds:[],failed:error.message||'读取失败'}}
  if(watchRoute())wRender();
}

// ---- 公会：卡片 ----
// 指挥设置的草稿：新增/删除输入框后重新渲染也不丢，点“保存指挥”才写入后台
const watchDraft={};
function watchDraftOf(g){
  if(!watchDraft[g.guild_id]){const r=g.roles||{};watchDraft[g.guild_id]={main:r.main||'',deputies:[...(r.deputies||[])],bombs:(r.bombs&&r.bombs.length)?[...r.bombs]:['']}}
  return watchDraft[g.guild_id];
}
function watchRolesBox(g){
  const d=watchDraftOf(g),list=`wl-${g.guild_id}`;
  const names=(g.members||[]).map(n=>`<option value="${wEsc(n)}">`).join('');
  const input=(kind,i,v,ph)=>`<span class="watch-role-input"><input list="${list}" data-watch-role="${kind}" data-i="${i}" value="${wEsc(v)}" maxlength="100" placeholder="${ph}" autocomplete="off">${(kind==='bomb'&&d.bombs.length>1)||kind==='deputy'?`<button type="button" class="small" data-watch-role-del="${kind}:${i}" title="删除">×</button>`:''}</span>`;
  return `<div class="watch-roles" data-watch-roles-for="${wEsc(g.guild_id)}"><datalist id="${list}">${names}</datalist>
    <label>主 caller${input('main',0,d.main,'输入游戏 ID，可联想')}</label>
    ${d.deputies.length?`<label>副 caller（主 caller 不在时代替）${d.deputies.map((v,i)=>input('deputy',i,v,'游戏 ID')).join('')}</label>`:''}
    <label>炸弹队指挥${d.bombs.map((v,i)=>input('bomb',i,v,'游戏 ID')).join('')}</label>
    <div class="watch-roles-actions"><button type="button" class="small" data-watch-role-add="deputy">＋ 新增副 caller</button><button type="button" class="small" data-watch-role-add="bomb">＋ 新增炸弹队指挥</button><button type="button" class="small primary" data-watch-roles-save="${wEsc(g.guild_id)}">保存指挥</button></div></div>`;
}
const watchMoreOpen=new Set();   // 展开了“指挥与合并”的公会卡片（重新渲染后保持展开）
function watchGuildCard(g){
  const s=g.summary,open=watchOpen===g.guild_id,r=g.roles||{};
  const alliance=g.merged?.length;
  const stats=g.error?`<span class="watch-card-error">${wEsc(g.error)}</span>`
    :s?`<span class="c"><small>击杀</small><b>${s.kills}</b></span><span class="c"><small>死亡</small><b>${s.deaths}</b></span><span class="c"><small>平均出勤</small><b>${s.avg_attendance}</b></span><span class="c"><small>战报</small><b>${s.battles}</b></span>`:'<span class="muted">读取中…</span>';
  const kd=s?`<div class="watch-card-kd"><b>${watchKd(s.kills,s.deaths)}</b><span>KD</span></div>`:'<div class="watch-card-kd"></div>';
  const mergeable=(watchData.guilds||[]).filter(x=>x.guild_id!==g.guild_id&&!(x.merged&&x.merged.length));
  const merged=(g.merged||[]).map(m=>`<span class="watch-merged">${wEsc(m.name)}<button type="button" data-watch-unmerge="${wEsc(m.guild_id)}" title="取消合并">×</button></span>`).join('');
  const merge=`<div class="watch-merge"><span>合并公会</span>${merged}${mergeable.length?`<select data-watch-merge-from="${wEsc(g.guild_id)}"><option value="">＋ 并入另一个公会…</option>${mergeable.map(x=>`<option value="${wEsc(x.guild_id)}">${wEsc(x.name)}</option>`).join('')}</select>`:''}</div>`;
  const brief=[r.main?'主 '+r.main:'未设主 caller',(r.deputies||[]).length?'副 '+r.deputies.length:'',(r.bombs||[]).length?'炸弹队 '+r.bombs.length:'',alliance?'合并 '+g.merged.length:''].filter(Boolean).join(' · ');
  const more=`<details class="watch-card-more" data-watch-more="${wEsc(g.guild_id)}" ${watchMoreOpen.has(g.guild_id)?'open':''}><summary>指挥与合并 <span class="watch-more-brief">${wEsc(brief)}</span></summary>${merge}${watchRolesBox(g)}</details>`;
  return `<article class="watch-card ${open?'is-open':''}"><div class="wc-head"><div class="watch-card-name"><b>${wEsc(g.name)}</b><small>${alliance?'联盟战报 · ':''}${g.alliance?wEsc(g.alliance):'整场≥100人'}</small></div><button class="small danger" data-watch-remove="${wEsc(g.guild_id)}" title="取消关注">×</button></div><div class="wc-body">${kd}<div class="watch-card-stats">${stats}</div></div><div class="wc-foot"><label class="watch-min">公会最少出勤 ≥<input type="number" min="1" max="500" value="${g.min_players}" data-watch-min="${wEsc(g.guild_id)}">人</label><button class="small ${open?'primary':''}" data-watch-open="${wEsc(g.guild_id)}">${open?'收起战报':'查看战报'}</button></div>${more}</article>`;
}

// ---- 战报：卡片 ----
function watchBattleCards(g){
  if(!g)return '';
  if(!g.battles?.length)return wPanel(wEsc(g.name)+' · 战报',`<p class="note">最近没有“整场 ≥100 人且该公会出勤 ≥${g.min_players} 人”的战斗。可以在上面把公会最少出勤调低。</p>`);
  const cards=g.battles.map(b=>`<button type="button" class="watch-battle ${watchBattle===b.id?'is-open':''}" data-watch-battle="${wEsc(b.id)}"><span class="watch-battle-time">${watchTime(b.start)}</span><span class="watch-battle-kd"><b>${watchKd(b.kills,b.deaths)}</b><small>KD</small></span><span class="watch-battle-kdv">${b.kills} / ${b.deaths}</span><span class="watch-battle-meta"><span>出勤 <b>${b.attendance}</b></span><span>整场 ${b.total_players}</span></span><em>${watchBattle===b.id?'已展开 ↓':'出勤与组队 →'}</em></button>`).join('');
  return wPanel(wEsc(g.name)+' · 战报（整场≥100 · 出勤≥'+g.min_players+' 人）',`<div class="watch-battles">${cards}</div>`)+watchDetailPanel();
}

// ---- 出勤与组队：和 MASS 组队配置同款的队伍表 ----
function watchSquadColumn(s){
  const real=s.key!=='unassigned';
  const comp={};s.players.forEach(p=>{const r=watchRoleName(p.role_key);if(r)comp[r]=(comp[r]||0)+1});
  const chips=Object.entries(comp).map(([r,n])=>`<em>${wEsc(r)} ${n}</em>`).join('');
  const unknown=real?'':'<p class="watch-unknown">没有击杀记录且 fame 无法匹配，无法归队</p>';
  // 指挥直接标在配表那一行上（不再单独占一行），每队的行数保持一致
  const tagText=p=>p.call==='bomb'?'炸弹队指挥':(p.name===watchDetail.main_caller?'指挥':(p.call==='deputy'?'副':'指挥'));
  const rows=s.players.map((p,i)=>`<div class="mass-board-row ${p.call?'is-locked':''}" title="装等 ${p.ip?Math.round(p.ip):'—'} · fame ${watchFame(p.fame)}${p.guild?' · '+wEsc(p.guild):''}"><span class="mass-row-number">${i+1}</span><span class="mass-row-role role-${wEsc(p.role_key||'unknown')}" title="${wEsc(watchRoleName(p.role_key))}">${watchRoleAbbr[p.role_key]||'—'}</span><span class="mass-row-equipment">${watchIcon(p.weapon)}<span>${wEsc(watchWeapon(p.weapon))}</span></span><span class="mass-row-member">${wEsc(p.name)}${p.call?`<em class="mass-cmd ${p.call}">${tagText(p)}</em>`:''}</span><span class="watch-row-kd">${p.kills}/${p.deaths}</span><span class="watch-row-fame">${watchFame(p.fame)}</span></div>`).join('');
  return `<section class="mass-board-team watch-team ${s.bomb?'is-bomb':''}"><header><strong>${real?s.label+' 队':'未识别'}${s.bomb?' · 炸弹队':''}</strong><span>${s.size} 人</span></header><div class="watch-kdbar"><span>击杀 <b>${s.kills}</b></span><span>死亡 <b>${s.deaths}</b></span><span class="kd">KD <b>${watchKd(s.kills,s.deaths)}</b></span></div>${unknown}${chips?`<div class="watch-chips">${chips}</div>`:''}<div class="watch-colhead"><span>#</span><span></span><span>武器</span><span>ID</span><span>击/死</span><span>fame</span></div><div>${rows}</div></section>`;
}
function watchDetailPanel(){
  if(!watchBattle)return '';
  if(watchDetailError)return wPanel('出勤与组队',`<p class="note negative">${wEsc(watchDetailError)}</p>`);
  if(!watchDetail)return wPanel('出勤与组队','<p class="note">正在读取击杀记录并反推组队，大型战斗可能需要十几秒…</p>');
  const d=watchDetail,r=d.roles||{};
  const set=r.main||(r.deputies||[]).length;
  const who=d.main_caller?`<b>本场指挥：${wEsc(d.main_caller)}</b><small>${d.commander_role==='main'?'主 caller 在场':'主 caller 不在，副 caller 代指挥'}</small>`:`<b>本场没有指挥在场</b><small>${set?'主/副 caller 都不在这场的出勤名单里':'还没有设置主 caller：在上面公会卡片里设置一次，所有战报通用'}</small>`;
  const head=`<div class="watch-main-caller ${d.main_caller?'':'none'}">${who}<span class="watch-guild-kd">${d.guild.guilds&&d.guild.guilds.length>1?'联盟战报 · '+d.guild.guilds.map(wEsc).join(' + ')+' · ':''}本场 KD <b>${watchKd(d.battle.guild_kills,d.battle.guild_deaths)}</b> · ${d.battle.guild_kills}/${d.battle.guild_deaths} · 出勤 ${d.attendance} / 整场 ${d.battle.total_players}</span></div>`;
  const note=`<p class="note">各队由官方击杀记录里“每次击杀时的小队成员”合并反推，再用 fame 把没有击杀的人补进对应小队（已读 ${d.events_used} 条击杀${d.truncated?'，战斗太大只读了前一部分，可能漏掉部分小队':''}）；这是估计，不是官方组队信息。队内按 坦克、辅助、治疗、输出 排序；主 caller 在场时他所在的队是 1 队，不在场就看副 caller，炸弹队指挥所在的队自动标为炸弹队，并统一排在所有队伍的最后。</p>`;
  return wPanel('出勤与组队 · '+watchTime(d.battle.start),note+head+`<div class="mass-board-scroll" tabindex="0"><div class="mass-team-board watch-team-board" style="--mass-team-count:${d.squads.length}">${d.squads.map(watchSquadColumn).join('')}</div></div>`);
}

function watchSearchBox(){
  const results=watchSearch?(watchSearch.length?watchSearch.map(r=>`<div class="watch-result"><span><b>${wEsc(r.name)}</b>${r.alliance?` <small class="muted">${wEsc(r.alliance)}</small>`:''}</span><label>公会最少出勤 ≥<input type="number" min="1" max="500" value="20" data-watch-new-min="${wEsc(r.guild_id)}"> 人</label><button class="small primary" data-watch-add="${wEsc(r.guild_id)}" data-name="${wEsc(r.name)}" data-alliance="${wEsc(r.alliance)}">关注</button></div>`).join(''):'<p class="note">没有找到这个公会，请输入完整或部分名称。</p>'):'';
  return `<form id="watchSearchForm" class="watch-search"><label class="field">添加关注的公会<input name="q" maxlength="80" placeholder="输入公会名称，例如 One Class"></label><button class="primary">搜索</button></form>${results}`;
}

function watchPage(){
  if(!watchData)return '<p class="empty">正在读取关注公会…</p>';
  if(watchData.failed)return wPanel('关注公会',`<p class="note negative">${wEsc(watchData.failed)}</p>`);
  const list=watchData.guilds||[];
  const cards=list.length?`<div class="watch-cards">${list.map(watchGuildCard).join('')}</div>`:'<p class="note">还没有关注任何公会。搜索公会名称并添加，成员站“战报”页就会显示它们。</p>';
  return wPanel('关注公会',`<p class="note">统计规则：整场战斗总人数必须 ≥100；每个公会再单独设置“公会最少出勤”（该公会在这场战斗里的出勤人数不低于它才统计）。成员站“战报”页的“关注公会”卡片显示 KD 与出勤，点进去是和我们自己公会战报一样的详细页。</p>${watchSearchBox()}${cards}`)+watchBattleCards(list.find(g=>g.guild_id===watchOpen));
}

async function watchLoadDetail(id,force){
  watchBattle=id;watchDetail=null;watchDetailError='';wRender();
  try{watchDetail=await wApi(`watch/battle?id=${encodeURIComponent(id)}&guild=${encodeURIComponent(watchOpen)}${force?'&force=1':''}`)}
  catch(error){watchDetailError=error.message||'读取失败'}
  if(watchRoute())wRender();
}

function watchBind(){
  w$('#watchSearchForm')?.addEventListener('submit',e=>{e.preventDefault();const q=new FormData(e.target).get('q');wRun(async()=>{watchSearch=(await wApi('watch/search?q='+encodeURIComponent(q))).results;wRender()})});
  document.querySelectorAll('[data-watch-add]').forEach(b=>b.onclick=()=>{const id=b.dataset.watchAdd,min=document.querySelector(`[data-watch-new-min="${id}"]`).value;wRun(async()=>{await wApi('watch/add',{guild_id:id,name:b.dataset.name,alliance:b.dataset.alliance,min_players:Number(min),operator:watchOperator()});watchSearch=null;await loadWatch();wNotice('已关注 '+b.dataset.name+'。')})});
  document.querySelectorAll('[data-watch-min]').forEach(i=>i.onchange=()=>wRun(async()=>{await wApi('watch/min',{guild_id:i.dataset.watchMin,min_players:Number(i.value)});await loadWatch();wNotice('公会最少出勤已更新。')}));
  document.querySelectorAll('[data-watch-remove]').forEach(b=>b.onclick=()=>{const g=watchData.guilds.find(x=>x.guild_id===b.dataset.watchRemove);wModal(`<h2>取消关注「${wEsc(g.name)}」？</h2><p class="sub">成员站将不再显示它；这个公会已标注的指挥和炸弹队也会一起清除。</p><div class="actions"><button data-close>取消</button><button class="danger" id="watchConfirmRemove">确认取消关注</button></div>`);w$('#watchConfirmRemove').onclick=()=>wRun(async()=>{await wApi('watch/remove',{guild_id:g.guild_id});w$('#dialog').close();if(watchOpen===g.guild_id){watchOpen='';watchBattle=null;watchDetail=null}await loadWatch();wNotice('已取消关注。')})});
  document.querySelectorAll('[data-watch-more]').forEach(d=>d.ontoggle=()=>{if(d.open)watchMoreOpen.add(d.dataset.watchMore);else watchMoreOpen.delete(d.dataset.watchMore)});
  document.querySelectorAll('[data-watch-open]').forEach(b=>b.onclick=()=>{watchOpen=watchOpen===b.dataset.watchOpen?'':b.dataset.watchOpen;watchBattle=null;watchDetail=null;watchDetailError='';wRender()});
  document.querySelectorAll('[data-watch-battle]').forEach(b=>b.onclick=()=>watchLoadDetail(b.dataset.watchBattle,false));
  const draftFor=el=>watchDraft[el.closest('[data-watch-roles-for]').dataset.watchRolesFor];
  document.querySelectorAll('[data-watch-role]').forEach(i=>i.oninput=()=>{const d=draftFor(i),k=i.dataset.watchRole,n=Number(i.dataset.i);if(k==='main')d.main=i.value;else if(k==='deputy')d.deputies[n]=i.value;else d.bombs[n]=i.value});
  document.querySelectorAll('[data-watch-role-add]').forEach(b=>b.onclick=()=>{const d=draftFor(b);if(b.dataset.watchRoleAdd==='deputy')d.deputies.push('');else d.bombs.push('');wRender()});
  document.querySelectorAll('[data-watch-role-del]').forEach(b=>b.onclick=()=>{const d=draftFor(b),[k,n]=b.dataset.watchRoleDel.split(':');if(k==='deputy')d.deputies.splice(Number(n),1);else if(d.bombs.length>1)d.bombs.splice(Number(n),1);wRender()});
  document.querySelectorAll('[data-watch-roles-save]').forEach(b=>b.onclick=()=>{const id=b.dataset.watchRolesSave,d=watchDraft[id],clean=a=>a.map(x=>x.trim()).filter(Boolean);wRun(async()=>{await wApi('watch/roles',{guild_id:id,main:d.main.trim(),deputies:clean(d.deputies),bombs:clean(d.bombs),operator:watchOperator()});delete watchDraft[id];await loadWatch();if(watchBattle&&watchOpen===id)await watchLoadDetail(watchBattle,false);wNotice('指挥已保存：所有战报通用，不用每场再锁定。')})});
  document.querySelectorAll('[data-watch-merge-from]').forEach(s=>s.onchange=()=>{if(!s.value)return;const from=watchData.guilds.find(x=>x.guild_id===s.value),into=watchData.guilds.find(x=>x.guild_id===s.dataset.watchMergeFrom);wRun(async()=>{await wApi('watch/merge',{guild_id:from.guild_id,into:into.guild_id});watchBattle=null;watchDetail=null;await loadWatch();wNotice(`已合并：${from.name} 并入 ${into.name}，按联盟战报一起统计，共用一套指挥。`)})});
  document.querySelectorAll('[data-watch-unmerge]').forEach(b=>b.onclick=()=>wRun(async()=>{await wApi('watch/merge',{guild_id:b.dataset.watchUnmerge,into:''});watchBattle=null;watchDetail=null;await loadWatch();wNotice('已取消合并。')}));
}

// ===== 击杀卡页面（#killcards）=====
// 击杀卡：⟦bot⟧自动记录⟦guild⟧击杀（官方击杀者是⟦guild⟧成员），为公共卡池生成高装击杀、击杀王、里程碑、名人击杀四种战卡。
// 这一页看记录情况和最近生成的卡，维护“名人名单”（管理员手动加，⟦bot⟧只推荐候选，不自动认定）。
const KK=window.adminKit,kApi=KK.api,kEsc=KK.esc,kPanel=KK.panel,kTable=KK.table,kNotice=KK.notice,kRun=KK.run,kRender=KK.render,k$=KK.$;
let kcData=null,kcSearch=null;
const kcKind={high_ip:'高装击杀',king:'击杀王',milestone:'里程碑',notable:'名人击杀'};
const kcRarity={rare:'稀有',epic:'史诗',secret:'隐藏'};
const kcTime=t=>{if(!t)return '—';const d=new Date(Number(t)*1000+8*3600000),p=n=>String(n).padStart(2,'0');return `${p(d.getUTCMonth()+1)}-${p(d.getUTCDate())} ${p(d.getUTCHours())}:${p(d.getUTCMinutes())}`};
const kcFame=n=>n>=1e6?(n/1e6).toFixed(1)+'M':n>=1e3?Math.round(n/1e3)+'K':String(n||0);

async function loadKillcards(){
  try{kcData=await kApi('killcards')}catch(error){kcData={failed:error.message||'读取失败'}}
  if(location.hash.slice(1)==='killcards')kRender();
}

function killcardsPage(){
  if(!kcData)return kPanel('击杀卡','<p class="note">正在读取…</p>');
  if(kcData.failed)return kPanel('击杀卡',`<p class="note">读取失败：${kEsc(kcData.failed)}</p>`);
  const f=kcData.feed||{},by=kcData.by_kind||{};
  const count=k=>Object.values(by[k]||{}).reduce((a,b)=>a+b,0);
  const split=k=>['rare','epic','secret'].filter(r=>(by[k]||{})[r]).map(r=>kcRarity[r]+' '+by[k][r]).join(' · ')||'还没有';
  const stats=`<div class="stats">${Object.keys(kcKind).map(k=>`<article class="stat"><label>${kcKind[k]}</label><strong class="num">${count(k)}</strong><small>${kEsc(split(k))}</small></article>`).join('')}</div>`;
  const feed=`<p class="note">已记录⟦guild⟧击杀 ${f.events||0} 条（${kcTime(f.first_at)} 起，最新 ${kcTime(f.last_at)}），上次拉取 ${kcTime(f.last_poll)}。官方只能往前翻约 10 天，里程碑从开始记录那天起算。${f.gap_before?`<br><b>注意：</b>${kcTime(f.gap_before)} 之前有一段可能漏记（⟦bot⟧停机太久）。`:''}</p>`;
  const recent=(kcData.recent||[]).map(c=>`<tr><td>${kEsc(c.day)}</td><td><span class="tag">${kcKind[c.kind]||kEsc(c.kind)}</span></td><td>${kcRarity[c.rarity]||kEsc(c.rarity)}</td><td>${kEsc(c.player_name)}</td><td>${kEsc(c.title)}</td></tr>`);
  const notable=(kcData.notable||[]).map(n=>`<tr><td><b>${kEsc(n.name)}</b>${n.guild?` <small>[${kEsc(n.guild)}]</small>`:''}</td><td>${n.note?kEsc(n.note):'<small>—</small>'}</td><td>${kEsc(KK.opName(n.added_by)||n.added_by||'—')}</td><td>${kcTime(n.added_at)}</td><td><button class="danger" data-kc-remove="${kEsc(n.player_id)}">移出</button></td></tr>`);
  const pick=(p,why)=>`<tr><td><b>${kEsc(p.name)}</b>${p.guild?` <small>[${kEsc(p.guild)}]</small>`:''}</td><td>${why}</td><td><button data-kc-pick="${kEsc(p.player_id)}" data-name="${kEsc(p.name)}" data-guild="${kEsc(p.guild||'')}">加入名单</button></td></tr>`;
  const results=kcSearch?(kcSearch.length?kTable(['玩家','终身击杀声望',''],kcSearch.map(p=>pick(p,kcFame(p.kill_fame))))
    :'<p class="note">没找到这个玩家。</p>'):'';
  const cands=(kcData.candidates||[]).map(p=>pick(p,`被杀时装等 ${p.best_ip} · 被⟦guild⟧杀过 ${p.killed} 次`));
  return stats+kPanel('击杀记录',feed)
    +kPanel('名人名单',`<p class="note">⟦guild⟧成员击杀名单中的玩家后，相关击杀卡会进入公共卡池。历史击杀也会补入卡池。</p>`
      +(notable.length?kTable(['玩家','备注','添加人','时间',''],notable):'<p class="note">名单还是空的。</p>')
      +`<form id="kcSearchForm" class="watch-search"><label class="field">添加名人<input name="q" maxlength="40" placeholder="输入游戏名搜索"></label><button class="primary">搜索</button></form>${results}`)
    +kPanel('候选（⟦bot⟧推荐，按被杀时装等排；要看对方终身击杀声望，用上面的搜索）',cands.length?kTable(['玩家','依据',''],cands):'<p class="note">暂时没有候选。</p>')
    +kPanel('最近生成的卡',recent.length?kTable(['日期','类型','稀有度','击杀者','内容'],recent):'<p class="note">还没有生成卡。</p>');
}

function killcardsBind(){
  k$('#kcSearchForm')?.addEventListener('submit',e=>{e.preventDefault();const q=String(new FormData(e.target).get('q')||'').trim();
    kRun(async()=>{kcSearch=(await kApi('killcards/search?q='+encodeURIComponent(q))).results;kRender()})});
  document.querySelectorAll('[data-kc-pick]').forEach(b=>b.onclick=()=>{
    KK.modal(`<h2>加入名人名单</h2><form id="kcNoteForm" class="gridform"><label class="field">${kEsc(b.dataset.name)} 备注（选填，一句话，会写在卡的标题里）<input name="note" maxlength="60" placeholder="可不填，例如：PLAC 主指挥"></label><div class="actions"><button type="button" data-close>取消</button><button class="primary">加入</button></div></form>`);
    k$('#kcNoteForm').onsubmit=e=>{e.preventDefault();const note=String(new FormData(e.target).get('note')||'').trim();
      kRun(async()=>{await kApi('killcards/notable',{player_id:b.dataset.kcPick,name:b.dataset.name,guild:b.dataset.guild,note});k$('#dialog').close();kcSearch=null;kNotice('已加入名人名单');await loadKillcards()})}});
  document.querySelectorAll('[data-kc-remove]').forEach(b=>b.onclick=()=>kRun(async()=>{await kApi('killcards/notable/remove',{player_id:b.dataset.kcRemove});kNotice('已移出名单');await loadKillcards()}));
}

// ===== 限量卡页面（#limited）=====
// 七种限量卡：经典战报 / 团灭纪念（选战报）、击杀指挥（选一条击杀）、圣诞 / 新春（选日期）、公会里程碑（手填）、战利品（选物品 + 战报或击杀）。
// 编号限量；所有编号进入拆卡池，五连抽必出一张。发行后不能改发行量、不能重印；池里还没人抽到时可以撤回整期。
// 卡面除新春标题外只印英文，所以印在卡上的栏位要写英文（服务器也会拦）。
let lcData=null;
const lcTime=s=>{const t=typeof s==='number'?s*1000:Date.parse(s);return Number.isFinite(t)?kcTime(t/1000):'—'};
const lcVs=f=>f&&f.us?`⟦guild⟧ <b>${f.us.players}</b> 人 ${f.us.kills}:${f.us.deaths}${f.them?` · ${kEsc(f.them.name)} ${f.them.players} 人`:''}`:'<small>明细未存，发行时会先读一次</small>';
const lcKind={battle:'经典战报',wipe:'团灭纪念',commander:'击杀指挥',xmas:'圣诞',cny:'新春',count:'公会里程碑',loot:'战利品',voice:'语录',s25:'S25 纪念',free_loot:'Free Loot',sweapon:'赛季限定武器'};
const lcM=v=>{v=Number(v)||0;return v>=1e6?(v/1e6).toFixed(v>=1e7?0:1)+'m':v>=1e3?Math.round(v/1e3)+'k':String(v)};
const lcIcon=(id,s=32)=>id?`<img src="https://render.albiononline.com/v1/item/${encodeURIComponent(id)}.png?size=${s}" width="${s}" height="${s}" alt="" style="vertical-align:middle">`:'';
function lcSum(e){const f=e.face||{};
  if(e.kind==='battle')return lcVs(f);
  if(e.kind==='wipe')return `⟦guild⟧ ${f.kills}:${f.deaths}${f.quote?` · “${kEsc(f.quote)}”`:''}`;
  if(e.kind==='commander')return `${kEsc(f.killer)} 击杀 <b>${kEsc(f.victim)}</b> [${kEsc(f.victim_guild)}]`;
  if(e.kind==='xmas'||e.kind==='cny')return `当天出勤 ${f.players} 人 · 击杀 ${f.kills}${f.title?` · ${kEsc(f.title)}`:''}`;
  if(e.kind==='count')return `${Number(f.count).toLocaleString()}${f.goal&&f.goal!==f.count?' / '+Number(f.goal).toLocaleString():''} ${kEsc(f.unit||'')}`;
  if(e.kind==='s25')return '黑金纪念卡 · 卡面印 SEASON 25 · FINAL STANDING #2';
  if(e.kind==='sweapon')return `${e.weapons} 把 8.4 武器 · 每把 10 张 · 已被抽走 ${e.drawn||0} / ${e.total}`;
  if(e.kind==='free_loot')return `特权卡 · 进拆卡池 · 已被抽走 ${e.drawn||0} / ${e.total}`;
  if(e.kind==='voice')return `「${kEsc(f.word)}」 · ${kEsc(f.book||'')} · ${kEsc(f.speaker||'')} 原声`;
  if(e.kind==='loot')return `${lcIcon(f.item,24)} ${kEsc(f.item)} ← ${kEsc(f.victim)}${f.guild?` [${kEsc(f.guild)}]`:''} · ${lcM(f.value)}`;
  return ''}

async function loadLimited(){
  try{lcData=await kApi('limited')}catch(error){lcData={failed:error.message||'读取失败'}}
  if(location.hash.slice(1)==='limited')kRender();
}

function limitedPage(){
  if(!lcData)return kPanel('限量卡','<p class="note">正在读取…</p>');
  if(lcData.failed)return kPanel('限量卡',`<p class="note">读取失败：${kEsc(lcData.failed)}</p>`);
  const eds=lcData.editions||[],sum=k=>eds.reduce((a,e)=>a+(e[k]||0),0);
  const stats=`<div class="stats"><article class="stat"><label>已发行</label><strong class="num">${eds.length}</strong><small>期</small></article><article class="stat"><label>先得</label><strong class="num">${sum('present')}</strong><small>张</small></article><article class="stat"><label>留在拆卡池</label><strong class="num">${sum('left')}</strong><small>张（拆卡时被抽走）</small></article><article class="stat"><label>已被抽走</label><strong class="num">${sum('drawn')}</strong><small>张</small></article></div>`;
  const rows=lcFold(eds).map(e=>`<tr><td><span class="tag">${lcKind[e.kind]||kEsc(e.kind_name||e.kind)}</span></td><td><b>${kEsc(e.title)}</b>${e.note?`<br><small>${kEsc(e.note)}</small>`:''}</td><td>${e.face.start?lcTime(e.face.start):kEsc(e.face.day||'—')}</td><td>${lcSum(e)}</td><td class="num">${e.total}</td><td class="num">${e.present}</td><td class="num">${e.left}</td><td class="actions-cell">${e.fold?`<small>每把武器一期，共 ${e.weapons} 期</small>`:`<button data-lc-detail="${kEsc(e.id)}">编号名单</button> <button data-lc-edit="${kEsc(e.id)}" data-title="${kEsc(e.title)}" data-note="${kEsc(e.note)}">改标题</button> ${e.drawn||e.granted?'':`<button class="danger" data-lc-revoke="${kEsc(e.id)}" data-title="${kEsc(e.title)}">撤回</button>`}`}</td></tr>`);
  const bs=(lcData.battles||[]).map(b=>`<tr><td>${lcTime(b.start)}</td><td class="num">${b.total_players??'—'}</td><td class="num">${b.total_kills??'—'}</td><td>${lcVs(b.face)}</td><td class="actions-cell">${b.issued?'<span class="tag">已发经典战报</span>':`<button class="primary" data-lc-issue="${kEsc(b.id)}" data-present="${b.face?b.face.us.players:''}">经典战报</button>`} <button data-lc-wipe="${kEsc(b.id)}" data-present="${b.face?b.face.us.players:''}">团灭纪念</button></td></tr>`);
  const make=`<div class="actions" style="justify-content:flex-start;margin-top:0;flex-wrap:wrap"><button class="primary" data-lc-new="commander">击杀指挥</button><button class="primary" data-lc-new="loot">战利品</button><button data-lc-new="xmas">圣诞</button><button data-lc-new="cny">新春</button><button data-lc-new="count">公会里程碑</button><button data-lc-new="voice">语录</button><button data-lc-new="s25">S25 纪念</button><button data-lc-new="free_loot">Free Loot</button><button data-lc-new="sweapon">赛季限定武器</button></div>
    <p class="note">经典战报和团灭纪念在下面的战报列表里选场次发行。印在卡面上的栏位只写英文（新春标题除外），卡面不印中文。</p>`;
  return stats
    +kPanel('发行新的限量卡',make)
    +flPanel()
    +kPanel('已发行',`<p class="note">每期编号 001 起，全部留在拆卡池里。发行量和已分出的编号不能改，也不能重印。</p>`+(rows.length?`<div class="scroll">${kTable(['种类','标题','日期','内容','发行量','先得','池里剩','操作'],rows)}</div>`:'<p class="note">还没有发行过限量卡。</p>'))
    +kPanel('近 30 天⟦guild⟧参战的战报',bs.length?`<div class="scroll">${kTable(['时间','全场人数','全场击杀','⟦guild⟧ / 主要对手',''],bs)}</div>`:'<p class="note">近 30 天没有已同步的⟦guild⟧战报。可以先到“⟦guild⟧战报”页同步。</p>');
}

// 每种卡共用的三栏：标题、一句话、发行量；extra 是这种卡自己的栏位；collect 返回要提交的数据（返回 null 表示还没选好）
function lcIssue(kind,head,extra,collect,{present=0,bind}={}){
  const min=lcData?.min_total||10,max=lcData?.max_total||500,def=Math.min(max,Math.max(100,present+10));
  KK.modal(`<h2>${head}</h2><form id="lcIssueForm" class="gridform">${extra}
    <label class="field">标题（后台和卡册里显示，20 字内）<input name="title" maxlength="20" required></label>
    <label class="field">发行量（${min}–${max} 张）<input name="total" type="number" min="${min}" max="${max}" value="${def}" required></label>
    <label class="field wide">一句话（可不填，60 字内）<input name="note" maxlength="60"></label>
    <p class="note wide" id="lcHint">现在所有编号都进拆卡池（不先发给在场成员）。发行后不能改发行量、不能重印。</p>
    <div class="actions wide"><button type="button" data-close>取消</button><button class="primary">确认发行</button></div></form>`);
  const f=k$('#lcIssueForm');if(bind)bind(f);
  f.onsubmit=e=>{e.preventDefault();const d=Object.fromEntries(new FormData(f)),x=collect(f,d);if(!x)return;
    kRun(async()=>{const r=await kApi('limited/issue',{kind,title:d.title,note:d.note,total:Number(d.total),...x});k$('#dialog').close();kNotice(`已发行：${r.pool} 张进池`);await loadLimited()})}}

// 搜击杀记录：选中后写进 form.event
function lcKillPicker(f,box){
  const q=box.querySelector('[data-kq]'),out=box.querySelector('[data-kout]');
  box.querySelector('[data-kgo]').onclick=()=>kRun(async()=>{const r=await kApi('limited/kills?q='+encodeURIComponent(q.value.trim()));
    out.innerHTML=r.results.length?kTable(['日期','击杀者','被杀者','装等','声望',''],r.results.map(k=>`<tr><td>${kEsc(k.day)}</td><td>${kEsc(k.killer)}</td><td><b>${kEsc(k.victim)}</b> <small>[${kEsc(k.victim_guild||'')}]</small></td><td class="num">${Math.floor(k.victim_ip||0)}</td><td class="num">${lcM(k.fame)}</td><td><button type="button" data-kpick="${k.event_id}" data-victim="${kEsc(k.victim)}" data-guild="${kEsc(k.victim_guild||'')}" data-day="${kEsc(k.day)}">选这条</button></td></tr>`)):'<p class="note">没找到。只能搜到⟦bot⟧记下的⟦guild⟧击杀（⟦guild⟧成员最后一击）。</p>';
    out.querySelectorAll('[data-kpick]').forEach(b=>b.onclick=()=>{f.event.value=b.dataset.kpick;out.innerHTML=`<p class="note">已选：${kEsc(b.dataset.victim)} [${kEsc(b.dataset.guild)}] · ${kEsc(b.dataset.day)}</p>`;f.dispatchEvent(new CustomEvent('lc-kill',{detail:b.dataset}))})});
  q.onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();box.querySelector('[data-kgo]').click()}}}
const lcKillBox=label=>`<div class="wide" data-kbox><label class="field">${label}<span style="display:flex;gap:8px"><input data-kq placeholder="被杀者或击杀者游戏名" style="flex:1"><button type="button" data-kgo>搜索</button></span></label><input type="hidden" name="event"><div data-kout class="scroll" style="max-height:240px"></div></div>`;

// Free Loot：每个赛季 5 张，不进拆卡池，管理员发给成员；成员在 MASS 封存名单前申请使用，这里确认后当晚 Loot 不用上交
const flWhen=u=>`${kEsc(String(u.activity_start||'').replace('T',' '))} · ${kEsc(u.activity_name||'')}`;
function flPanel(){
  const fl=lcData.free_loot||{editions:[],pending:[],history:[]},st={approved:'已使用',pending:'申请中'};
  const pend=fl.pending.map(u=>`<tr><td><b>${kEsc(u.member_name)}</b></td><td class="num">${kEsc(u.edition.split(':')[1]||'')} · ${String(u.serial).padStart(2,'0')}</td><td>${flWhen(u)}</td><td>${lcTime(u.requested_at)}</td><td class="actions-cell"><button class="primary" data-fl-ok="${kEsc(u.id)}" data-who="${kEsc(u.member_name)}" data-when="${kEsc(flWhen(u))}">确认</button> <button data-fl-no="${kEsc(u.id)}">驳回</button></td></tr>`);
  const cards=fl.editions.map(e=>`<h3 style="margin:14px 0 6px">${kEsc(e.title)}</h3><div class="scroll">`+kTable(['编号','持有人','状态',''],e.cards.map(c=>`<tr><td class="num">${String(c.serial).padStart(2,'0')}/05</td><td>${c.holder_name?kEsc(c.holder_name):c.source==='reserve'?'<small>未发出</small>':'<small>池里</small>'}</td><td>${c.status?st[c.status]+' · '+flWhen(c):c.holder_name?'未使用':'—'}</td><td class="actions-cell">${c.source==='reserve'?`<button class="primary" data-fl-grant="${kEsc(e.id)}" data-serial="${c.serial}">发给成员</button>`:c.holder_name&&c.status!=='approved'?`<button class="primary" data-fl-use="${kEsc(e.id)}" data-serial="${c.serial}" data-who="${kEsc(c.holder_name)}">登记使用</button>`:''}</td></tr>`))+'</div>').join('');
  const hist=fl.history.map(u=>`<tr><td>${kEsc(u.member_name)}</td><td class="num">${String(u.serial).padStart(2,'0')}</td><td>${flWhen(u)}</td><td>${u.status==='approved'?'<span class="tag">已确认</span>':'驳回'}</td><td>${kEsc(u.decided_by||'')}</td></tr>`);
  const acts=(fl.activities||[]).map(a=>`<tr><td>${kEsc(String(a.start||'').replace('T',' '))} · ${kEsc(a.name||'')}</td><td>${a.reset?'<span class="tag">Reset Day</span>':'可以用'}${a.taken?' · '+kEsc(a.taken)+' 已使用':''}</td><td class="actions-cell"><button data-fl-reset="${kEsc(a.id)}" data-on="${a.reset?0:1}">${a.reset?'取消 Reset Day':'标成 Reset Day'}</button></td></tr>`);
  return kPanel('Free Loot 特权卡',`<p class="note">每个赛季 5 张，编号 01–05，和其他限量卡一样全部进拆卡池，谁拆到归谁。抽到后可以转手。持卡人不在网站申请，直接找管理员；管理员在下面对应卡号点“登记使用”，选这场 MASS，登记后他当晚舔到的 Loot 全部不用上交，不设上限，卡记为已使用、不能再送。Reset Day 不能用；一场 MASS 只能 1 个人用；舔到队友掉的 8.3 装备，队友找来要归还。</p>`
    +(pend.length?`<h3 style="margin:10px 0 6px">待确认（${pend.length}）</h3><div class="scroll">${kTable(['成员','卡','用在哪场 MASS','申请时间',''],pend)}</div>`:'')
    +(acts.length?`<details style="margin:10px 0"><summary>Reset Day（名字带 reset / 重置 的场次自动算；标成 Reset Day 后这场不能用，已申请的一起驳回）</summary><div class="scroll">${kTable(['MASS','状态',''],acts)}</div></details>`:'')
    +(fl.editions.length?cards:'<p class="note">还没发行 Free Loot。点上面的“Free Loot”发行本赛季的 5 张，发行后全部进拆卡池。</p>')
    +(hist.length?`<details style="margin-top:12px"><summary>处理记录</summary><div class="scroll">${kTable(['成员','编号','MASS','结果','处理人'],hist)}</div></details>`:''))}

// 赛季限定武器卡每把武器一期（136 期），列表里按赛季合成一行
function lcFold(eds){const out=[],by={};
  for(const e of eds){if(e.kind!=='sweapon'){out.push(e);continue}
    const k=e.face.season;let g=by[k];
    if(!g){g=by[k]={...e,id:'',title:`S${k} 限定武器卡`,note:'',total:0,present:0,left:0,drawn:0,weapons:0,fold:true};out.push(g)}
    g.total+=e.total;g.present+=e.present;g.left+=e.left;g.drawn+=e.drawn;g.weapons++}
  return out}
function lcNew(kind){
  if(kind==='sweapon'){
    KK.modal(`<h2>发行赛季限定武器卡</h2><form id="swIssueForm" class="gridform"><label class="field">赛季（数字）<input name="season" type="number" min="1" max="99" value="35" required></label><span></span>
      <p class="note wide">每把 8.4 金边武器各发 10 张（编号 01–10），共 ${lcData?.season_weapons||136} 把，全部进拆卡池。S35 用弥散卡面。每个赛季只能发一次。抽卡时整季算一个系列，不会挤掉其他限量卡。</p>
      <div class="actions wide"><button type="button" data-close>取消</button><button class="primary">确认发行</button></div></form>`);
    k$('#swIssueForm').onsubmit=e=>{e.preventDefault();const d=Object.fromEntries(new FormData(e.target));
      kRun(async()=>{const r=await kApi('limited/issue',{kind:'sweapon',season:Number(d.season)});k$('#dialog').close();kNotice(`已发行：${r.weapons} 把武器，共 ${r.pool} 张进池`);await loadLimited()})};return}
  if(kind==='s25'){if((lcData.editions||[]).some(e=>e.kind==='s25'))return kNotice('S25 纪念卡已经发行过了');
    return lcIssue('s25','发行 S25 赛季纪念卡','<p class="note wide">黑金卡面，正中印大号 25，名次只写一行 FINAL STANDING #2。只能发一期，全部编号进拆卡池。</p>',()=>({}),{present:90})}
  if(kind==='free_loot'){
    KK.modal(`<h2>发行 Free Loot</h2><form id="flIssueForm" class="gridform"><label class="field">赛季（数字）<input name="season" type="number" min="1" max="99" value="35" required></label><label class="field">标题（可不填，默认 Free Loot · S35）<input name="title" maxlength="20"></label>
      <p class="note wide">固定 5 张，编号 01–05，全部进拆卡池，谁拆到归谁。每个赛季只能发一次。S35 用钛金卡面，S36 换孟菲斯拼贴。</p>
      <div class="actions wide"><button type="button" data-close>取消</button><button class="primary">确认发行</button></div></form>`);
    k$('#flIssueForm').onsubmit=e=>{e.preventDefault();const d=Object.fromEntries(new FormData(e.target));
      kRun(async()=>{const r=await kApi('limited/issue',{kind:'free_loot',season:Number(d.season),title:d.title});k$('#dialog').close();kNotice(`已发行：${r.pool} 张进池`);await loadLimited()})};return}
  const today=new Date(Date.now()+8*3600e3).toISOString().slice(0,10);
  if(kind==='commander')return lcIssue('commander','发行击杀指挥限量卡',lcKillBox('选一条击杀（对方指挥被⟦guild⟧杀了）'),
    (f,d)=>d.event?{event:d.event}:(kNotice('请先搜索并选一条击杀'),null),{bind:f=>lcKillPicker(f,f.querySelector('[data-kbox]'))});
  if(kind==='xmas'||kind==='cny')return lcIssue(kind,`发行${lcKind[kind]}限量卡`,
    `<label class="field">纪念日期<input name="day" type="date" value="${today}" required></label>`+(kind==='cny'?'<label class="field">卡面中文标题（8 字内，可不填，默认“新春第一战”）<input name="cny_title" maxlength="8"></label>':'<span></span>'),
    (f,d)=>({day:d.day,cny_title:d.cny_title||''}));
  if(kind==='voice'){const vs=(lcData?.voices||[]).filter(v=>!v.issued);if(!vs.length)return kNotice('语音都已经发行过了');
    return lcIssue('voice','发行语录限量卡',`<label class="field wide">选一段语音（卡面印中文短词，卡册里能放原声）<select name="key">${vs.map(v=>`<option value="${kEsc(v.key)}">${kEsc(v.book)} · ${kEsc(v.word)}</option>`).join('')}</select></label>`,
      (f,d)=>({key:d.key}),{bind:f=>{const t=f.title,pick=()=>{const v=vs.find(x=>x.key===f.key.value);if(v&&(!t.value||t.dataset.auto))t.value=t.dataset.auto=('圣经 · '+v.word).slice(0,20)};f.key.onchange=pick;pick()}})}
  if(kind==='count')return lcIssue('count','发行公会里程碑限量卡',
    `<label class="field">数字（印在卡上，比如 10000）<input name="count" type="number" min="1" required></label>
     <label class="field">目标（进度条满格的数，可不填）<input name="goal" type="number" min="1"></label>
     <label class="field">上方小字（英文，如 GUILD KILLS）<input name="label" maxlength="24"></label>
     <label class="field">单位（英文，如 KILLS · SEASON 35）<input name="unit" maxlength="24"></label>
     <label class="field">卡面大标题（英文，可不填）<input name="ctitle" maxlength="24"></label>
     <label class="field">副标题（英文，可不填）<input name="sub" maxlength="40"></label>
     <label class="field">达成日期<input name="day" type="date" value="${today}" required></label>
     <label class="field">用了多少天（可不填）<input name="days" type="number" min="1"></label>
     <label class="field">达成者（英文，可不填，如 ⟦guild_en⟧）<input name="by" maxlength="20"></label>
     <label class="field wide">所有编号均进入公共卡池</label>`,
    (f,d)=>({count:d.count,goal:d.goal,label:d.label,unit:d.unit,title_en:d.ctitle,sub:d.sub,day:d.day,days:d.days,by:d.by}));
  if(kind==='loot'){
    const bopts=(lcData.battles||[]).map(b=>`<option value="${kEsc(b.id)}">${lcTime(b.start)} · ${b.face?`⟦guild⟧ ${b.face.us.players} 人`:''}${b.face&&b.face.them?' vs '+kEsc(b.face.them.name):''}</option>`).join('');
    return lcIssue('loot','发行战利品限量卡',
      `<div class="wide"><label class="field">物品（搜中文名）<span style="display:flex;gap:8px"><input data-iq placeholder="例如：号令猛犸象" style="flex:1"><button type="button" data-igo>搜索</button></span></label><div data-iout class="scroll" style="max-height:200px"></div><input type="hidden" name="base"></div>
       <label class="field">品阶<select name="tier">${[8,7,6,5,4].map(t=>`<option>${t}</option>`).join('')}</select></label>
       <label class="field">附魔<select name="ench">${[0,1,2,3,4].map(t=>`<option>${t}</option>`).join('')}</select></label>
       <label class="field">原主人（游戏名）<input name="victim" maxlength="30" required></label>
       <label class="field">原主人公会（可不填）<input name="guild" maxlength="20"></label>
       <label class="field">估价（m，银币百万）<input name="value" type="number" min="0" step="0.1"></label>
       <label class="field">日期<input name="day" type="date" value="${today}" required></label>
       <label class="field wide">卡面物品英文名（可不填，默认用游戏里的英文名）<input name="ename" maxlength="30"></label>
       <label class="field wide">关联记录<select name="src"><option value="kill">一条击杀里的⟦guild⟧成员（击杀者和助攻）</option><option value="battle">一场战报里在场的⟦guild⟧成员</option></select></label>
       <label class="field wide" data-bsel hidden>战报<select name="battle">${bopts}</select></label>
       ${lcKillBox('选一条击杀（东西从这个人身上掉的）')}`,
      (f,d)=>{if(!d.base){kNotice('请先搜索并选物品');return null}
        if(d.src==='kill'&&!d.event){kNotice('请先搜索并选一条击杀');return null}
        if(d.src==='battle'&&!d.battle){kNotice('近 30 天没有战报可选');return null}
        return {item:`T${d.tier}_${d.base}${d.ench!=='0'?'@'+d.ench:''}`,name:d.ename,victim:d.victim,guild:d.guild,value:Math.round((Number(d.value)||0)*1e6),day:d.day,
          ...(d.src==='kill'?{event:d.event}:{battle:d.battle})}},
      {bind:f=>{lcKillPicker(f,f.querySelector('[data-kbox]'));
        f.addEventListener('lc-kill',e=>{if(!f.victim.value)f.victim.value=e.detail.victim;if(!f.guild.value)f.guild.value=e.detail.guild;if(e.detail.day)f.day.value=e.detail.day});
        f.src.onchange=()=>{const k=f.src.value==='kill';f.querySelector('[data-kbox]').hidden=!k;f.querySelector('[data-bsel]').hidden=k};
        const iq=f.querySelector('[data-iq]'),iout=f.querySelector('[data-iout]');
        f.querySelector('[data-igo]').onclick=()=>kRun(async()=>{const r=await kApi('limited/items?q='+encodeURIComponent(iq.value.trim()));
          iout.innerHTML=r.results.length?r.results.map(i=>`<button type="button" class="small" data-ipick="${kEsc(i.id)}" style="margin:2px">${lcIcon('T8_'+i.id,24)} ${kEsc(i.name)}</button>`).join(''):'<p class="note">没找到这个物品。</p>';
          iout.querySelectorAll('[data-ipick]').forEach(b=>b.onclick=()=>{f.base.value=b.dataset.ipick;iout.innerHTML=`<p class="note">已选：${b.innerHTML}</p>`})});
        iq.onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();f.querySelector('[data-igo]').click()}}}});
  }
}

function limitedBind(){
  document.querySelectorAll('[data-fl-grant]').forEach(b=>b.onclick=()=>{
    KK.modal(`<h2>发 Free Loot ${String(b.dataset.serial).padStart(2,'0')}/05</h2><form id="flGrantForm" class="gridform"><label class="field wide">发给谁（在会成员游戏名）<input name="to" maxlength="30" required></label><p class="note wide">发出后不能收回。成员拿到后可以自己留着用，也可以按限量卡规则转送队友。</p><div class="actions wide"><button type="button" data-close>取消</button><button class="primary">确认发出</button></div></form>`);
    k$('#flGrantForm').onsubmit=e=>{e.preventDefault();const to=new FormData(e.target).get('to');
      kRun(async()=>{const r=await kApi('limited/freeloot/grant',{id:b.dataset.flGrant,serial:Number(b.dataset.serial),to});k$('#dialog').close();kNotice(`已发给 ${r.to}`);await loadLimited()})}});
  document.querySelectorAll('[data-fl-use]').forEach(b=>b.onclick=()=>{
    const acts=(lcData.free_loot||{}).activities||[];
    const opts=acts.map(a=>`<option value="${kEsc(a.id)}"${a.reset||a.taken?' disabled':''}>${kEsc(String(a.start||'').replace('T',' '))} · ${kEsc(a.name||'')}${a.reset?' · Reset Day':a.taken?' · '+kEsc(a.taken)+' 已使用':''}</option>`).join('');
    KK.modal(`<h2>登记 ${kEsc(b.dataset.who)} 使用 Free Loot ${String(b.dataset.serial).padStart(2,'0')}/05</h2><form id="flUseForm" class="gridform"><label class="field wide">用在哪场 MASS<select name="activity" required>${opts||'<option value="">前 3 天到后 14 天没有 MASS</option>'}</select></label><p class="note wide">登记后，他这场 MASS 舔到的 Loot 全部不用上交，这张卡记为已使用，不能再送。Reset Day 不能用；一场只能 1 个人用。</p><div class="actions wide"><button type="button" data-close>取消</button><button class="primary">确认登记</button></div></form>`);
    k$('#flUseForm').onsubmit=e=>{e.preventDefault();const activity=new FormData(e.target).get('activity');
      kRun(async()=>{await kApi('limited/freeloot/use',{id:b.dataset.flUse,serial:Number(b.dataset.serial),activity});k$('#dialog').close();kNotice('已登记使用');await loadLimited()})}});
  document.querySelectorAll('[data-fl-ok]').forEach(b=>b.onclick=()=>{
    KK.modal(`<h2>确认 ${kEsc(b.dataset.who)} 使用 Free Loot？</h2><p class="note">${b.dataset.when}<br>确认后，他这场 MASS 舔到的 Loot 全部不用上交，这张卡记为已使用，不能再送。</p><div class="actions"><button type="button" data-close>取消</button><button class="primary" id="flOkGo">确认使用</button></div>`);
    k$('#flOkGo').onclick=()=>kRun(async()=>{await kApi('limited/freeloot/decide',{use:b.dataset.flOk,approve:true});k$('#dialog').close();kNotice('已确认');await loadLimited()})});
  document.querySelectorAll('[data-fl-reset]').forEach(b=>b.onclick=()=>kRun(async()=>{const on=b.dataset.on==='1';const r=await kApi('limited/freeloot/reset',{activity:b.dataset.flReset,on});kNotice(on?`已标成 Reset Day${r.rejected?`，驳回了 ${r.rejected} 条申请`:''}`:'已取消 Reset Day');await loadLimited()}));
  document.querySelectorAll('[data-fl-no]').forEach(b=>b.onclick=()=>kRun(async()=>{await kApi('limited/freeloot/decide',{use:b.dataset.flNo,approve:false});kNotice('已驳回，卡退回成员');await loadLimited()}));
  document.querySelectorAll('[data-lc-new]').forEach(b=>b.onclick=()=>lcNew(b.dataset.lcNew));
  document.querySelectorAll('[data-lc-issue]').forEach(b=>b.onclick=()=>lcIssue('battle','发行经典战报限量卡','',()=>({battle:b.dataset.lcIssue}),{present:Number(b.dataset.present)||0}));
  document.querySelectorAll('[data-lc-wipe]').forEach(b=>b.onclick=()=>lcIssue('wipe','发行团灭纪念限量卡',
    '<label class="field wide">名言（英文，印在卡上，可不填，例如 We will be back）<input name="quote" maxlength="60"></label>',(f,d)=>({battle:b.dataset.lcWipe,quote:d.quote}),{present:Number(b.dataset.present)||0}));
  document.querySelectorAll('[data-lc-edit]').forEach(b=>b.onclick=()=>{
    KK.modal(`<h2>改标题</h2><form id="lcEditForm" class="gridform"><label class="field">标题<input name="title" maxlength="20" required value="${kEsc(b.dataset.title)}"></label><label class="field">一句话<input name="note" maxlength="60" value="${kEsc(b.dataset.note)}"></label><div class="actions"><button type="button" data-close>取消</button><button class="primary">保存</button></div></form>`);
    k$('#lcEditForm').onsubmit=e=>{e.preventDefault();const d=Object.fromEntries(new FormData(e.target));
      kRun(async()=>{await kApi('limited/update',{id:b.dataset.lcEdit,title:d.title,note:d.note});k$('#dialog').close();kNotice('已保存');await loadLimited()})}});
  document.querySelectorAll('[data-lc-revoke]').forEach(b=>b.onclick=()=>{
    KK.modal(`<h2>撤回“${kEsc(b.dataset.title)}”？</h2><p class="note">整期作废：已分给先得成员的编号一起收回，池里的编号删除。池里还没人抽到，所以现在还能撤回。</p><div class="actions"><button type="button" data-close>取消</button><button class="danger" id="lcRevokeGo">撤回整期</button></div>`);
    k$('#lcRevokeGo').onclick=()=>kRun(async()=>{await kApi('limited/revoke',{id:b.dataset.lcRevoke});k$('#dialog').close();kNotice('已撤回');await loadLimited()})});
  document.querySelectorAll('[data-lc-detail]').forEach(b=>b.onclick=()=>kRun(async()=>{
    const d=await kApi('limited/detail?id='+encodeURIComponent(b.dataset.lcDetail)),w=String(d.total).length;
    const src={present:'先得',pool:'拆卡抽到',reserve:'未发出',grant:'管理发放'};
    const rows=d.cards.map(c=>`<tr><td class="num">${String(c.serial).padStart(Math.max(3,w),'0')}/${d.total}</td><td>${c.holder_name?kEsc(c.holder_name):'<small>池里</small>'}${c.holder_name&&!c.holder_id?' <small>（名单里没对上编号）</small>':''}</td><td>${src[c.source]||'—'}</td></tr>`);
    KK.modal(`<h2>${kEsc(d.title)} · 编号名单</h2><p class="note">先得 ${d.present} · 池里剩 ${d.left} · 已被抽走 ${d.drawn}</p><div class="scroll" style="max-height:60vh">${kTable(['编号','持有人','来源'],rows)}</div><div class="actions"><button type="button" data-close>关闭</button></div>`)}));
}

// ===== 拆卡页面（#cardpacks，取代盲盒）=====
// 成员参加 MASS（组队完成时算出勤）自动得 1 张抽卡券；券用完花⟦coin⟧抽。五连抽必出 1 张限量卡（池里还有时）。
let cpData=null;
const cpRar={N:'普通',R:'稀有',E:'史诗',X:'隐藏',L:'限量'};
async function loadCardpacks(){
  try{cpData=await kApi('cardpacks')}catch(error){cpData={failed:error.message||'读取失败'}}
  await loadCpLedger(false);
  if(location.hash.slice(1)==='cardpacks')kRender();
}
// 消费明细：金额全部取自⟦coin⟧ 流水，合计和经济看板“战卡抽卡”一致
let cpLedger=null;const cpLq={name:'',range:'all',from:'',to:''};
const cpDayStart=d=>Date.parse(d+'T00:00:00+08:00')/1000;
function cpLedgerQuery(){
  const now=Date.now()/1000,today=cpDayStart(new Date(now*1000+8*3600000).toISOString().slice(0,10));
  const weekday=(new Date(today*1000+8*3600000).getUTCDay()+6)%7;
  let from=0,to=0;
  if(cpLq.range==='week')from=today-weekday*86400;
  else if(cpLq.range==='month')from=today-29*86400;
  else if(cpLq.range==='custom'){from=cpLq.from?cpDayStart(cpLq.from):0;to=cpLq.to?cpDayStart(cpLq.to)+86400:0}
  const q=new URLSearchParams();if(cpLq.name)q.set('name',cpLq.name);if(from)q.set('from',from);if(to)q.set('to',to);
  return q.toString();
}
async function loadCpLedger(render=true){
  try{cpLedger=await kApi('cardpacks/ledger?'+cpLedgerQuery())}catch(error){cpLedger={failed:error.message||'读取失败'}}
  if(render&&location.hash.slice(1)==='cardpacks')kRender();
}
function cpLedgerPanel(){
  const m=n=>(n/1e6).toLocaleString('zh-CN',{maximumFractionDigits:3})+'m',L=cpLedger;
  const opt=(v,t)=>`<option value="${v}" ${cpLq.range===v?'selected':''}>${t}</option>`;
  const form=`<form id="cpLedgerForm" class="gridform cp-ledger-form"><label class="field">成员（空 = 所有人）<input name="name" list="cpDonorNames" value="${kEsc(cpLq.name)}" maxlength="40" autocomplete="off" placeholder="输入几个字母会联想"></label>
    <label class="field">时间<select name="range">${opt('all','全部')}${opt('week','本周')}${opt('month','近 30 天')}${opt('custom','自定义')}</select></label>
    <label class="field">从<input type="date" name="from" value="${kEsc(cpLq.from)}" ${cpLq.range==='custom'?'':'disabled'}></label><label class="field">到<input type="date" name="to" value="${kEsc(cpLq.to)}" ${cpLq.range==='custom'?'':'disabled'}></label>
    <div class="actions"><button class="primary">查询</button><a class="button" href="/api/cardpacks/ledger.csv?${cpLedgerQuery()}" download>导出 CSV</a></div></form>`;
  if(!L)return form+'<p class="note">正在读取…</p>';
  if(L.failed)return form+`<p class="note">读取失败：${kEsc(L.failed)}</p>`;
  const t=L.totals;
  const sum=`<p class="note">共 <b>${t.packs}</b> 包（⟦coin⟧ ${t.coin_packs} · 券 ${t.ticket_packs} · 免费 ${t.free_packs}），净花费 <b>${m(t.net)}</b>（扣款 ${m(t.charged)} − 退款 ${m(t.refunded)}），和经济看板“战卡抽卡”同一口径。${t.silver?`银币卡发出 <b>${m(t.silver)}</b>（经济看板“战卡银币卡”）。`:""}${t.hidden?`开放前回收的包和回收退款共 ${t.hidden} 条已算进合计，下面不逐条列出。`:''}</p>`;
  const per=L.members.map(p=>`<tr><td>${kEsc(p.name)}</td><td class="num">${p.packs}</td><td class="num">${p.coin_packs}</td><td class="num">${p.ticket_packs}</td><td class="num"><b>${m(p.net)}</b></td><td class="num">${p.silver?'+'+m(p.silver):'—'}</td></tr>`);
  const TY={pack:'开包',recovered:'开包（卡已回收）',refund:'回收退款',reversal:'撤销扣款'},PD={coin:'⟦coin⟧',ticket:'券',free:'免费'};
  const SHOW=200,pay=r=>r.type==='pack'?(PD[r.paid]||'—'):(TY[r.type]||kEsc(r.type));
  const rows=L.rows.slice(0,SHOW).map(r=>`<div class="cp-pack"><div class="cp-pack-head"><span class="cp-pack-time">${kcTime(r.at)}</span><b>${kEsc(r.name)}</b><span class="cp-pay cp-pay-${kEsc(r.type==='pack'?r.paid:r.type)}">${pay(r)}</span><span class="cp-pack-coin">${r.coin?(r.coin>0?'−':'+')+m(Math.abs(r.coin)):''}</span></div>${r.cards.length?`<div class="cp-pack-cards">${r.cards.map(c=>c.silver?`<span class="cp-chip cp-silver"><i>银币</i>+${m(c.silver)}</span>`:`<span class="cp-chip cp-r-${kEsc(c.rarity)}"><i>${cpRar[c.rarity]||kEsc(c.rarity)}</i>${kEsc(c.title)}</span>`).join('')}</div>`:''}</div>`);
  // 明细超出条数的说明放在明细卡标题里
  const topNote=L.members.length?`共 ${L.members.length} 人，按花费从高到低`:'';
  const left=`<article class="cp-ledger-card"><h3 class="cp-ledger-h">消费<small>${topNote}</small></h3>${per.length?`<div class="cp-scroll">${kTable(['成员','开包','⟦coin⟧','券','花费','银币卡'],per)}</div>`:'<p class="note">这段时间没有抽卡记录。</p>'}</article>`;
  const right=`<article class="cp-ledger-card"><h3 class="cp-ledger-h">明细<small>${L.total_rows>SHOW?`最近 ${SHOW} 包，共 ${L.total_rows} 包，完整的请导出 CSV`:`共 ${L.total_rows} 包，最新的在上面`}</small></h3>${rows.length?`<div class="cp-scroll cp-packs">${rows.join('')}</div>`:'<p class="note">没有记录。</p>'}</article>`;
  return `<div class="cp-ledger">`+form+sum+`<div class="cp-ledger-grid">${left}${right}</div></div>`;
}
function cardpacksPage(){
  if(!cpData)return kPanel('拆卡','<p class="note">正在读取…</p>');
  if(cpData.failed)return kPanel('拆卡',`<p class="note">读取失败：${kEsc(cpData.failed)}</p>`);
  const s=cpData.settings,m=n=>(n/1e6).toLocaleString('zh-CN',{maximumFractionDigits:3})+'m';
  const stats=`<div class="stats"><article class="stat"><label>总抽卡次数</label><strong class="num">${cpData.draws}</strong><small>其中花 coin ${cpData.coin_draws} 次</small></article><article class="stat"><label>销毁⟦coin⟧</label><strong class="num">${m(cpData.coin_spent)}</strong><small>${cpData.coin_flow&&cpData.coin_flow.refunded+cpData.coin_flow.reversed?`扣款 ${m(cpData.coin_flow.charged)} − 退款 ${m(cpData.coin_flow.refunded+cpData.coin_flow.reversed)}`:'抽卡花掉的'}</small></article><article class="stat"><label>银币卡</label><strong class="num">${m(cpData.coin_flow?.silver||0)}</strong><small>抽出 ${cpData.coin_flow?.silver_count||0} 张，已自动入账</small></article><article class="stat"><label>抽卡券</label><strong class="num">${cpData.tickets_left}</strong><small>未用 · 累计发出 ${cpData.tickets_granted}</small></article><article class="stat"><label>限量卡池</label><strong class="num">${cpData.limited_pool}</strong><small>剩余 · 已被抽走 ${cpData.limited_drawn}</small></article></div>`;
  const form=`<form id="cpSettings" class="gridform"><label class="field"><span><input type="checkbox" name="enabled" ${s.enabled?'checked':''}> 开放拆卡</span></label><label class="field"><span><input type="checkbox" name="staff_only" ${s.staff_only?'checked':''}> 仅后台管理员可见（成员看不到战卡入口）</span></label>
    <label class="field">券用完后每次五连价格（m）<input name="price_m" value="${s.price/1e6}" inputmode="decimal" required></label>
    <label class="field">每张出限量卡概率（%，池里有已放出的限量卡时每次五连另外保底 1 张）<input name="limited_chance" type="number" min="0" max="100" value="${s.limited_chance}" required></label>
    <label class="field">付费五连掉个性 ID 卡概率（%，可填一位小数；只在⟦coin⟧ 付费时掉，已有的款不再掉。4.4% ≈ 每 5 包约 20% 出一张）<input name="id_chance" type="number" min="0" max="100" step="0.1" value="${s.id_chance??10}" required></label>
    <label class="field">付费五连出银币卡概率（%，可填一位小数；抽到自动给⟦coin⟧ 入账）<input name="silver_chance" type="number" min="0" max="100" step="0.1" value="${s.silver_chance??20}" required></label>
    <label class="field">用券五连出银币卡概率（%，比付费低）<input name="silver_chance_ticket" type="number" min="0" max="100" step="0.1" value="${s.silver_chance_ticket??5}" required></label>
    <div class="actions"><button class="primary">保存设置</button></div></form>
    <p class="note">稀有度出货：${cpData.odds.map(o=>`${o.text} ${o.weight}%`).join(' · ')}。抽到的档位没有新卡就往下一档找，都抽齐了出重复卡。</p>
    <p class="note">银币卡：每包最多 1 张，占一个位置。出了以后面额按权重抽：${(cpData.silver_tiers||[]).map(t=>`${t.label} ${t.weight}%`).join(' · ')}；平均每张约 ${m((cpData.silver_tiers||[]).reduce((a,t)=>a+t.amount*t.weight,0)/100)}。</p>`;
  const grant=`<form id="cpGrant" class="gridform"><label class="field">成员游戏名<input name="name" required maxlength="40"></label><label class="field">张数（扣券填负数）<input name="amount" type="number" min="-100" max="100" value="1" required></label><label class="field">原因<input name="reason" required maxlength="100" placeholder="例如：活动补发"></label><div class="actions"><button class="primary">发券</button></div></form>`;
  const rows=(cpData.recent||[]).map(r=>`<tr><td>${kcTime(r.at)}</td><td>${kEsc(r.name)}</td><td>${cpRar[r.rarity]||kEsc(r.rarity)}</td><td>${kEsc(r.title)}</td><td>${r.paid==='coin'?'⟦coin⟧':'券'}</td></tr>`);
  const rl=cpData.release||{released:0,pending:0,batches:[]};
  const relRows=(rl.batches||[]).map((b,i)=>`<tr><td>第 ${i+2} 批</td><td>${kcTime(b.at)}</td><td class="num">${b.count}</td></tr>`);
  const release=`<p class="note">现在卡池里可抽的限量卡 <b>${rl.released}</b> 张，还没放出 <b>${rl.pending}</b> 张。分批放出：把所有没人持有的限量卡按期均匀分到 N 周，第 1 批马上放，之后每周一北京时间 0 点放下一批；之后新发行的限量卡不排期，发行就能抽。重新排会覆盖旧排期。</p>
    <form id="cpRelease" class="gridform"><label class="field">分几周放完<input name="weeks" type="number" min="1" max="52" value="12" required></label><div class="actions"><button class="primary">按周数重新排期</button><button type="button" id="cpReleaseNow">全部立即放出</button></div></form>
    ${relRows.length?kTable(['批次','放出时间','张数'],relRows):'<p class="note">没有待放出的限量卡。</p>'}`;
  const DN={d1:'白金 · 100M',d5:'黄金 · 500M',d10:'至尊 · 1B',d20:'帝王 · 2B'};
  const dlist=`<datalist id="cpDonorNames">${(cpData.member_names||[]).map(n=>`<option value="${kEsc(n)}">`).join('')}</datalist>`;
  const donorForm=`<form id="cpDonor" class="gridform">${dlist}<label class="field">成员游戏名<input name="name" list="cpDonorNames" required maxlength="40" autocomplete="off" placeholder="输入几个字母会联想"></label><label class="field">捐赠档<select name="style">${Object.entries(DN).map(([k,v])=>`<option value="${k}">${v}</option>`).join('')}</select></label><div class="actions"><button class="primary" value="grant">发放</button><button value="revoke">收回</button></div></form>`;
  const donorRows=(cpData.donors||[]).map(d=>`<tr><td>${kEsc(d.name)}</td><td><b>${DN[d.top]||kEsc(d.top)}</b></td><td>${d.styles.map(x=>(DN[x]||x).split(' ')[0]).join('、')}</td><td>${kcTime(d.at)}</td><td>${kEsc(d.by||'')}</td></tr>`);
  const donor=`<p class="note">捐赠档个性 ID 不进抽卡，只能在这里发。按累计捐款发对应一档：100M 白金、500M 黄金、1B 至尊、2B 帝王；升档时直接发新的一档，旧档保留，成员默认显示最高档。收回只收这里发的，抽到的 ID 卡不受影响。</p>${donorForm}
    ${donorRows.length?kTable(['成员','最高档','已发','最近发放','操作人'],donorRows):'<p class="note">还没有发过捐赠档。</p>'}`;
  return stats+kPanel('消费明细',cpLedgerPanel())+kPanel('设置',form)+kPanel('捐赠 ID',donor)+kPanel('限量卡分批放出',release)
    +kPanel('手动发券',`<p class="note">MASS 出勤券在“组队完成”时自动记：自己报名、按时到场的每出勤 2 场送 1 张；这里只用来补发或扣回。</p>${grant}`)
    +kPanel('最近抽卡',rows.length?kTable(['时间','成员','稀有度','卡','支付'],rows):'<p class="note">还没有人抽过卡。</p>');
}
function cardpacksBind(){
  const lf=k$('#cpLedgerForm');
  lf?.range.addEventListener('change',()=>{const c=lf.range.value==='custom';lf.from.disabled=!c;lf.to.disabled=!c});
  lf?.addEventListener('submit',e=>{e.preventDefault();cpLq.name=lf.name.value.trim();cpLq.range=lf.range.value;cpLq.from=lf.from.value;cpLq.to=lf.to.value;
    cpLedger=null;kRender();kRun(()=>loadCpLedger())});
  k$('#cpSettings')?.addEventListener('submit',e=>{e.preventDefault();const f=e.target;
    kRun(async()=>{await kApi('cardpacks/settings',{enabled:f.enabled.checked,staff_only:f.staff_only.checked,price_m:f.price_m.value,limited_chance:Number(f.limited_chance.value),id_chance:Number(f.id_chance.value),silver_chance:Number(f.silver_chance.value),silver_chance_ticket:Number(f.silver_chance_ticket.value)});kNotice('已保存');await loadCardpacks()})});
  k$('#cpRelease')?.addEventListener('submit',e=>{e.preventDefault();const w=Number(e.target.weeks.value);
    if(!confirm(`把所有没人持有的限量卡重新分成 ${w} 周放出？第 1 批马上可抽。`))return;
    kRun(async()=>{const r=await kApi('cardpacks/release',{mode:'schedule',weeks:w});kNotice(`已排期：现在可抽 ${r.released} 张，待放出 ${r.pending} 张`);await loadCardpacks()})});
  k$('#cpReleaseNow')?.addEventListener('click',()=>{if(!confirm('取消分批，所有限量卡立即放进卡池？'))return;
    kRun(async()=>{const r=await kApi('cardpacks/release',{mode:'now'});kNotice(`已全部放出：可抽 ${r.released} 张`);await loadCardpacks()})});
  k$('#cpDonor')?.addEventListener('submit',e=>{e.preventDefault();const f=e.target,act=e.submitter?.value||'grant',DN={d1:'白金',d5:'黄金',d10:'至尊',d20:'帝王'};
    const name=f.name.value.trim(),st=f.style.value;
    if(act==='revoke'&&!confirm(`收回 ${name} 的${DN[st]}款捐赠 ID？`))return;
    kRun(async()=>{const r=await kApi('cardpacks/idcard',{name,style:st,action:act});
      kNotice(act==='revoke'?`已收回 ${r.name} 的${DN[st]}款`:(r.granted?`已给 ${r.name} 发${DN[st]}款`:`${r.name} 已经有${DN[st]}款，没有重复发`));await loadCardpacks()})});
  k$('#cpGrant')?.addEventListener('submit',e=>{e.preventDefault();const d=Object.fromEntries(new FormData(e.target));
    kRun(async()=>{const r=await kApi('cardpacks/tickets',{name:d.name,amount:Number(d.amount),reason:d.reason});kNotice(`${r.name} 现在有 ${r.tickets} 张券`);await loadCardpacks()})});
}
