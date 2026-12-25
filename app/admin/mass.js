'use strict';
// MASS 管理：发布活动、调整队数/地点/时间、安排成员、改配装、管理模板。数据与成员站共用，后台只是它的管理入口。
// app.js 的 const 与函数都在它自己的块作用域里，通过 window.adminKit 取用（别名加 m 前缀，避免与全局重名）。
const K=window.adminKit,$=K.$,esc=K.esc,panel=K.panel,mTable=K.table,mApi=K.api,mModal=K.modal,mNotice=K.notice,mRun=K.run,mRender=K.render;
const massRoute=()=>location.hash.slice(1)==='mass';
let massDetails={},massData=null,massActive='',massDetail=null,massCatalog=null,massTeam='',massTemplateDraft=null,massPublishDraft=null;
const massRoleNames={tank:'坦克',support:'辅助',dps:'输出',healer:'治疗',battle_mount:'战争坐骑',looter:'Looter'};
const massEquip=id=>(massCatalog?.equipment||[]).find(w=>w.id===id);
const massEquipName=id=>id==='ROLE_LOOTER'?'Looter':massEquip(id)?.name||id;
const massBeijing=()=>new Date(Date.now()+8*3600000).toISOString();
const massOperator=()=>localStorage.getItem('guildkit_operator')||'';
const massTeamLabel=(config,id)=>id==='special'?'独立岗位':(config.findIndex(t=>t.id===id)+1)+'队';
function massStartText(a){return (a.start||'').replace('T',' ')}

let massSeals=null,massLiveEpoch=0,massLiveBusy=false,massPickerRefresh=null;
const massJoinedPending=new Set();
const massBj=t=>new Date((t+8*3600)*1000).toISOString().slice(0,16).replace('T',' ');
const massBjInput=t=>new Date((t+8*3600)*1000).toISOString().slice(0,16);
// KOOK 状态预取：全员一次给全(约 100 人)。点 ID 时先用这里的结果立刻显示，不现场等 KOOK；武器统计接口本身已是毫秒级。
let massPresence=null,massPresenceAt=0,massPresenceBusy=false;const massInfoCache={};
async function massPresenceLoad(){
 if(massPresenceBusy)return;massPresenceBusy=true;
 try{const r=await mApi('mass/presence');if(r&&(r.available||!massPresence?.available)){massPresence=r;massPresenceAt=Date.now()}}catch{}
 finally{massPresenceBusy=false}
}
function massPresenceOf(name){
 const by=massPresence?.by_name||{};if(by[name])return by[name];
 const low=String(name).toLowerCase(),k=Object.keys(by).find(x=>x.toLowerCase()===low);return k?by[k]:null;
}
setInterval(()=>{if(massRoute()&&!document.hidden)massPresenceLoad()},25000);
async function loadMass(){
  massLiveEpoch++;
  massPresenceLoad();
  // 能同时取的一起取：原来五六个请求一个等一个，线路慢时要等好几秒
  const act=id=>mApi('mass/activity?id='+encodeURIComponent(id)),guess=massActive,early=guess?act(guess).catch(()=>null):null;
  const [seals,data,catalog]=await Promise.all([mApi('mass/seals').catch(()=>({candidates:[],failed:true})),mApi('mass'),massCatalog||mApi('mass/catalog')]);
  massSeals=seals;massData=data;massCatalog=catalog;
  if(massData.initialized&&massData.activities.length){
    if(!massData.activities.some(a=>a.id===massActive))massActive=massData.defaultActivityId;
    const main=massActive,here=massData.activities.find(a=>a.id===main);   // 同晚多场：把同一组每一场的名单一起读出来，页面上并排显示
    const ids0=[main,...(here?.group?massData.activities.filter(a=>a.group===here.group&&a.id!==main).map(a=>a.id):[])];
    const got=await Promise.all(ids0.map(async id=>(id===guess&&await early)||act(id)));
    massDetails=Object.fromEntries(ids0.map((id,i)=>[id,got[i]]));massDetail=massDetails[main];massActive=main;
    const ids=teamIds();
    if(!ids.includes(massTeam))massTeam=ids[0]||'';
  }
  if(!massData.activities.length){massActive='';massDetail=null}
  if(massRoute())mRender();
}
// 同晚两场并排时，每张卡片各管一场：点卡片里的任何按钮前，先把“当前操作的活动”切到这张卡片对应的那一场。
function massFocus(node){const id=node?.closest?.('[data-aid]')?.dataset.aid;if(id&&massDetails[id]){massActive=id;massDetail=massDetails[id]}}
function teamIds(d=massDetail){return [...new Set((d?.rows||[]).filter(r=>r.team!=='special'&&!r.bomb).map(r=>r.team))]}      // 只算大团各队；炸弹队另列
async function massReload(message){await loadMass();if(message)mNotice(message)}

function massPage(){
  if(!massData)return '<p class="empty">正在读取 MASS 数据…</p>';
  if(!massData.initialized)return massSealPanel()+panel('尚未初始化','<p class="note">共享数据还没有建立。请先在成员站打开一次页面，之后这里就可以发布和管理 MASS。</p>');
  const current=massList();   // 先生成当前活动（同时生成历史部分）
  return massHead()+massSealBar()+current+massEditor()+massTemplates()+`<details class="mass-archive-tools" open><summary>按天封存战报记录</summary>${massSealPanel()}</details>`+massHistory();
}
// 战报记录封存：成员站的“MASS记录”只显示这里封存过的（按场或按天），并显示封存时间。
// 页面最上方的“封存今天的战报”快捷入口（战报刷新后随时可以封存；之后又有新战报，再点一次即可更新）
function massTodayKey(){const p=new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Shanghai',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(new Date());return ['year','month','day'].map(k=>p.find(v=>v.type===k).value).join('-')}
function massSealBar(){
  const day=massTodayKey(),c=(massSeals?.candidates||[]).find(x=>x.id==='day:'+day);
  const state=massSeals?.sync?.running?'正在自动同步⟦region⟧最新战报，完成后列表自动更新':massSeals?.sync?.complete===false&&!massSeals?.sync?.running?'同步暂缓：'+(massSeals.sync.message||'稍后自动重试')+'；已保存记录仍可封存':!massSeals?'正在读取…':!c?'今天还没有符合规则的战报（整场 ≥100 人、⟦guild⟧所属联盟 ≥60 人）；系统自动读取⟦region⟧战报，无需逐条粘贴':c.sealed?`已封存（${c.battles} 场）· 之后又有新战报，可再点一次更新`:`今天已有 ${c.battles} 场符合规则的战报，可以封存`;
  return `<section class="panel mass-seal-bar"><div><h3>封存战报记录</h3><p class="note">${day.slice(5)} · ${esc(state)}</p></div><div class="actions"><button type="button" class="primary" data-seal-today="${day}">${c?.sealed?'重新封存今天':'封存今天的战报'}</button><button type="button" data-seal-today-more>其他日期 ↓</button></div></section>`;
}
function massSealPanel(){
  const list=(massSeals?.candidates||[]);
  const rows=list.map(c=>{
    const status=c.sealed?`<span class="tag bs">已封存</span> <small class="muted">${esc(massBj(c.sealed_at))}</small>`:'<span class="tag">未封存</span>';
    const actions=c.battles?`<button class="small" data-seal="${esc(c.id)}">${c.sealed?'重新封存':'封存 / 补战报'}</button>${c.sealed?` <button class="small danger" data-unseal="${esc(c.id)}">撤销</button>`:''}`:'<small class="muted">没有符合规则的战报</small>';
    return `<tr><td class="name">${esc(c.title)}</td><td class="muted">00:00 → 24:00</td><td class="num">${c.battles}</td><td>${status}</td><td>${actions}</td></tr>`;
  });
  const body=list.length?mTable(['日期（北京时间）','统计时间','符合规则的战报','状态',''],rows):`<p class="note">${massSeals?.failed?'读取失败，请刷新。':'还没有可封存的战报。'}</p>`;
  const custom=`<div class="mass-seal-custom"><label>没有出现在列表里的日期（补充战报后封存）：<input type="date" id="massSealCustomDay"></label><button type="button" class="small" data-seal-custom>补充战报并封存…</button></div>`;
  return panel('封存战报记录（按天）',`${custom}<p class="note">这些封存记录将在会员网站云端入口上线后展示。按天封存：把当天（北京时间 00:00–24:00）符合规则的战报汇总成一张卡片（⟦guild⟧人数、联盟人数、公会击杀、联盟击杀、成员击杀排名）并冻结，之后战报库再变化也不影响；可以重新封存刷新，也可以撤销。战报沿用成员站的规则：整场 ≥100 人、⟦guild⟧所属联盟 ≥60 人；当天也可以随时封存：只统计到现在已刷新出来的战报，之后又有新战报，重新封存即可。</p>${body}`);
}
function massSealModal(id,custom){
  const c=custom||(massSeals?.candidates||[]).find(x=>x.id===id);if(!c)return;
  const endField=c.kind==='mass'?`<label class="field">统计结束时间（北京时间）<input id="massSealEnd" type="datetime-local" value="${esc(massBjInput(c.end))}"></label><p class="note">开始：${esc(massBj(c.start))}。${c.provisional?'这场没有填结束时间，默认取“下一场开始”或当天 24 点较早者，可以在这里改。':''}</p>`:`<p class="note">统计范围：${esc(c.title)} 00:00 到 24:00（北京时间）。</p>`;
  mModal(`<h2>${c.sealed?'重新封存':'封存'}「${esc(c.title)}」？</h2>${endField}<label class="field">补充战报（可选）<textarea id="massSealExtra" rows="3" placeholder="每行一个战报编号，或直接粘贴 albion 战报链接。自动统计没收进来的战报（人数不够、跨日等）可以在这里加。"></textarea></label><p class="note">补充的战报会计入这张封存卡片，只用于这条记录，不会写进战报库，也不影响出勤奖励。封存时会同时记录当天各场的出勤标记（迟到、填表未来、不填表自己来了、备选）。</p><p class="sub">封存后保存这一天的战绩快照；成员在“MASS记录”里可以看到。</p><div class="actions"><button data-close>取消</button><button class="primary" id="massSealConfirm">确认封存</button></div>`);
  $('#massSealConfirm').onclick=()=>mRun(async()=>{
    const body={kind:c.kind,key:c.key,operator:massOperator()};
    if(c.kind==='mass'){const v=$('#massSealEnd').value;if(v)body.end=v}
    const extra=($('#massSealExtra')?.value||'').trim();if(extra)body.extraBattles=extra;
    const r=await mApi('mass/seal',body);$('#dialog').close();await massReload(`已封存：⟦guild⟧ ${r.guild_players} 人 · 联盟 ${r.alliance_players} 人 · 公会击杀 ${r.guild_kills} · 联盟击杀 ${r.alliance_kills}`);
  });
}
function massHead(){return `<div class="summaryheading"><div><span class="eyebrow">MASS</span><h2>活动与报名</h2><p>发布活动、保存配装模板、调整队伍与成员。会员网站云端入口将另行上线。</p></div><button class="primary" data-mass-publish>＋ 发布 MASS</button></div>`}
// 报名人数：有炸弹队时分开写主团和炸弹队。
function massCount(a){const bs=a.bombs||[];if(!bs.length)return `已排 <b>${a.filled}</b>/${a.total}`;
 const bf=bs.reduce((n,b)=>n+(b.filled||0),0),bt=bs.reduce((n,b)=>n+(b.total||0),0);
 return `<span class="mass-count-part">主团 <b>${a.filled-bf}</b>/${a.total-bt}</span><span class="mass-count-sep">·</span><span class="mass-count-part">炸弹队 <b>${bf}</b>/${bt}</span>`}
function massList(){
  const today=massBeijing().slice(0,10),history=a=>a.sealed||String(a.start).slice(0,10)<today;
  // 同晚多场：一张卡片同时显示每一场的时间和各自已排人数；点某一场就切到那一场。
  const groupCard=list=>{const first=list[0],on=list.some(a=>a.id===massActive),done=list.every(a=>a.sealed),old=list.every(history);
    return `<div class="mass-activity-card mass-group-card ${on?'is-selected':''}"><span class="mass-activity-status">${done?'已封存':old?'历史活动':list.some(a=>a.id===massData.defaultActivityId)?'当前活动':'待开组'}<span>同晚 ${list.length} 场</span></span><strong>MASS · ${esc(String(first.start).slice(5,10))}</strong><span class="mass-activity-place">${esc(first.location||'尚未填写集合地点')}</span><span class="mass-slot-lines">${list.map(a=>`<button type="button" class="mass-slot-line s${a.slot} ${a.id===massActive?'is-on':''}" data-mass-open="${esc(a.id)}" aria-pressed="${a.id===massActive}"><i>第${a.slot}场</i><b>${esc(String(a.start).slice(11,16))}</b><span class="mass-slot-count">${massCount(a)}</span>${a.sealed?'<em>已封存</em>':''}</button>`).join('')}</span><span class="mass-activity-footer"><span>${first.teams} 队</span><span>点某一场查看配置</span></span></div>`};
  const cardsOf=list=>{const seen=new Set();return list.map(a=>{if(!a.group)return single(a);if(seen.has(a.group))return '';seen.add(a.group);return groupCard(list.filter(x=>x.group===a.group))}).join('')};
  const single=a=>`<button type="button" class="mass-activity-card ${a.id===massActive?'is-selected':''}" data-mass-open="${esc(a.id)}" aria-pressed="${a.id===massActive}"><span class="mass-activity-status">${a.sealed?'已封存':history(a)?'历史活动':a.id===massData.defaultActivityId?'当前活动':'待开组'}<span>${a.id===massActive?'正在查看':'查看配置'}</span></span><strong>${esc(a.name)}</strong>${a.slot?`<span class="mass-slot-badge">同晚 · 第${a.slot}场</span>`:''}<span class="mass-activity-time">${esc(String(a.start).slice(5,10))}<b>${esc(String(a.start).slice(11,16))}</b><small>开组 · 北京时间</small></span><span class="mass-activity-place">${esc(a.location||'尚未填写集合地点')}</span><span class="mass-activity-footer"><span>${a.teams} 队</span><span>${massCount(a)}</span></span></button>`;
  const lastOf={};massData.activities.forEach(a=>{if(a.group)lastOf[a.group]=[lastOf[a.group]||'',a.start].sort().pop()});
  const order=(x,y)=>String(lastOf[y.group]||y.start).localeCompare(String(lastOf[x.group]||x.start))||(x.group===y.group?(x.slot||0)-(y.slot||0):0);   // 同晚两场挨在一起，第1场在前
  const current=massData.activities.filter(a=>!history(a)).sort(order),old=massData.activities.filter(history).sort(order);
  massList.history=`<details class="mass-history-cards" ${old.some(a=>a.id===massActive)?'open':''}><summary>历史 MASS <span>${old.length}</span></summary><div class="mass-activity-cards">${cardsOf(old)||'<p class="note">暂无历史活动。</p>'}</div></details>`;
  return `<section class="mass-activity-section"><h2>当前与待开组 MASS <small>${current.length}</small></h2><div class="mass-activity-cards">${cardsOf(current)||'<p class="note">尚未发布 MASS，可点击上方按钮创建活动。</p>'}</div></section>`;
}
// 历史 MASS 放在整页最下面（和当前活动分开，避免点错）；由 massList() 一并生成，页面里最后拼接。
const massHistory=()=>massList.history||'';
function massEquipmentIcon(equipment){
 const item=equipment==='BATTLE_MOUNT'?'T8_MOUNT_MAMMOTH_BATTLE':equipment;
 if(/^FREE_/.test(item))return `<span class="mass-equipment-image mass-free-icon role-${esc(item.slice(5).toLowerCase())}" aria-hidden="true">自由</span>`;      // 自由位：成员报名后自己选武器
 if(item==='ROLE_LOOTER')return '<svg class="mass-equipment-image" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><path d="M8 7 6 3h12l-2 4m-8 0h8l4 10c1 3-2 4-8 4s-9-1-8-4L8 7Z"/><path d="M8 9h8"/></svg>';
 return `<img class="mass-equipment-image" loading="lazy" src="https://render.albiononline.com/v1/item/${encodeURIComponent(item)}.png?size=64" alt="">`;
}
const massPoolTags={standby:'备选',no_show:'填表未来',walk_in:'不填表自己来了'};
function massAttendChips(d){
 const late=d.rows.filter(r=>r.late).length,walk=d.rows.filter(r=>r.tag==='walk_in').length+(d.pool||[]).filter(x=>x.tag==='walk_in').length,no=d.rows.filter(r=>r.tag==='no_show').length+(d.pool||[]).filter(x=>x.tag==='no_show').length,stand=(d.pool||[]).filter(x=>x.tag==='standby').length;
 return [late?`<i class="mass-chip late">迟到 ${late}</i>`:'',walk?`<i class="mass-chip walk">自来 ${walk}</i>`:'',no?`<i class="mass-chip no">未到 ${no}</i>`:'',stand?`<i class="mass-chip stand">备选 ${stand}</i>`:''].join('');
}
function massPoolBlock(d){
 const pool=d.pool||[],a=d.activity,opts=cur=>Object.entries(massPoolTags).map(([k,v])=>`<option value="${k}" ${k===cur?'selected':''}>${v}</option>`).join('');
 const cards=pool.map(x=>`<div class="mass-pool-card tag-${esc(x.tag)}" data-pool-name="${esc(x.name)}"><b>${esc(x.name)}</b><small>${x.from?'原 '+esc(massSlotLabelOf(d,x.from)):'直接放入'}</small><select data-pool-tag aria-label="标签">${opts(x.tag)}</select><span class="mass-pool-actions"><button type="button" class="small" data-pool-tail ${a.sealed?'disabled':''} title="补进最后一队的第一个空位">进尾队</button><button type="button" class="small danger" data-pool-remove title="从备选池移除">×</button></span></div>`).join('');
 return `<div class="mass-pool"><div class="mass-pool-head"><h3>备选池 <small>没来的、自己来的先放这里；要补位：点空位的“＋ 安排”，池里的人排在最前；也可以直接“进尾队”</small></h3><form class="mass-pool-add"><input name="name" list="massPoolRoster" autocomplete="off" maxlength="40" placeholder="丢一个游戏ID进来"><datalist id="massPoolRoster">${(massCatalog?.members||[]).map(m=>`<option value="${esc(m.name)}"></option>`).join('')}</datalist><select name="tag" aria-label="标签">${opts('walk_in')}</select><button class="small">＋ 放入</button></form></div><div class="mass-pool-cards">${cards||'<p class="note">备选池是空的。</p>'}</div></div>`;
}
async function massPoolCall(aid,body,button){
 if(button)button.disabled=true;
 try{await mApi('mass/pool',{id:aid,operator:massOperator(),...body});await massRefreshPositions(aid)}catch(error){mNotice(error.message,true)}
 finally{if(button?.isConnected)button.disabled=false}
}
function massBindPool(card){
 card.querySelectorAll('.mass-pool-add').forEach(f=>f.onsubmit=e=>{e.preventDefault();massFocus(f);const v=Object.fromEntries(new FormData(f)),name=(v.name||'').trim();if(!name)return;const aid=massActive;massPoolCall(aid,{action:'add',name,tag:v.tag},f.querySelector('button')).then(()=>{f.reset?.()})});
 card.querySelectorAll('[data-pool-tag]').forEach(s=>s.onchange=()=>{massFocus(s);massPoolCall(massActive,{action:'tag',name:s.closest('[data-pool-name]').dataset.poolName,tag:s.value})});
 card.querySelectorAll('[data-pool-tail]').forEach(b=>b.onclick=()=>{massFocus(b);massPoolCall(massActive,{action:'fill',tail:true,name:b.closest('[data-pool-name]').dataset.poolName},b)});
 card.querySelectorAll('[data-pool-remove]').forEach(b=>b.onclick=()=>{massFocus(b);massPoolCall(massActive,{action:'remove',name:b.closest('[data-pool-name]').dataset.poolName},b)});
}
function massTeamBoard(d){
 const sealed=d.activity.sealed,teams=teamIds(d),bombs=d.bombs||[],abbreviations={tank:'坦',support:'辅',dps:'D',healer:'奶',battle_mount:'战',looter:'L'};
 const row=r=>`<div class="mass-board-row ${r.locked?'is-locked':''} ${r.joined?'is-joined':''} ${r.late?'is-late':''} ${r.tag==='walk_in'?'is-walkin':''} ${r.tag==='no_show'?'is-noshow':''}"><span class="mass-row-number">${r.index+1}</span><span class="mass-row-role role-${esc(r.role)}" title="${esc(massRoleNames[r.role]||r.role)}">${abbreviations[r.role]||'—'}</span><button type="button" class="mass-row-equipment ${(r.alts||[]).length?'has-alts':''}" data-mass-equip="${esc(r.key)}" title="${esc([r.equipment,...(r.alts||[])].map(massEquipName).join(' / '))}${(r.alts||[]).length?'（任选其一）':''}" aria-label="更换${esc(massEquipName(r.equipment))}" ${sealed||r.team==='special'?'disabled':''}>${r.pick?massEquipmentIcon(r.pick):massEquipmentIcon(r.equipment)+(r.alts||[]).map(massEquipmentIcon).join('')}<span>${esc(massEquipName(r.pick||r.equipment))}${r.pick?` <em class="mass-alt-count pick" title="${esc(r.member)} 选的">选</em>`:(r.alts||[]).length?` <em class="mass-alt-count">+${r.alts.length}</em>`:''}</span></button><button type="button" class="mass-row-member ${r.member?'':'is-empty'} ${r.locked?'is-locked':''}" data-mass-member="${esc(r.key)}" title="${esc(r.locked?(r.bomb?'队长':'指挥')+'位置已锁定：'+r.member:(r.member||'安排成员'))}" aria-label="${esc(r.locked?(r.bomb?'队长 ':'指挥 ')+r.member+'（已锁定）':(r.member?'更换成员 '+r.member:'安排成员'))}" ${sealed&&!r.member?'disabled':''}>${r.member?`<span class="mass-member-name">${esc(r.member)}</span>`:'＋ 安排'}${r.locked?`<em class="mass-cmd ${r.bomb?'captain':''}">${r.bomb?'队长':'指挥'}</em>`:''}${r.tag==='walk_in'?'<em class="mass-badge walk" title="不填表自己来了">自来</em>':''}${r.tag==='no_show'?'<em class="mass-badge no" title="填表未来">未到</em>':''}${r.late?`<em class="mass-badge late" title="点已进队时比开组晚 ${r.late} 分钟">迟${r.late}</em>`:''}</button>${r.member?`<button type="button" class="mass-row-join ${r.joined?'is-on':''}" data-mass-joined="${esc(r.key)}" aria-pressed="${!!r.joined}" title="${r.joined?'已进队（点击取消）':'标记已进队'}" aria-label="${esc(r.member)} ${r.joined?'已进队，点击取消':'标记已进队'}">${r.joined?'✓':''}</button>`:'<span class="mass-row-join-blank"></span>'}</div>`;
 const board=(team,index)=>{const rows=d.rows.filter(r=>r.team===team),filled=rows.filter(r=>r.member).length;return `<section class="mass-board-team"><header><strong>${index+1}队</strong><span>${filled} / 20${rows.some(r=>r.member)?` · 进队 <b>${rows.filter(r=>r.joined).length}</b>`:''}</span></header><div>${rows.map(row).join('')}</div></section>`};
 const special=d.rows.filter(r=>r.team==='special'),looters=d.rows.filter(r=>r.role==='looter'&&r.team!=='special');
 return `<div class="mass-board-heading"><h3>组队配置 <small data-mass-live-status>自动同步</small>${sealed?'':` <button type="button" class="small mass-bomb-add" data-bomb-add ${bombs.length>=4?'disabled title="每场最多 4 支炸弹队"':''}>＋ 炸弹队</button>`}</h3><span>${teams.length} 队${bombs.length?` + 炸弹队 ${bombs.length} 支`:''}${looters.length?` · Looter <b>${looters.filter(r=>r.member).length}</b> / ${looters.length}`:''} · 已进队 <b>${d.rows.filter(r=>r.joined).length}</b> / 已排 ${d.rows.filter(r=>r.member).length}${massAttendChips(d)} · 点 ✓ 标记已进队</span></div><div class="mass-board-scroll" tabindex="0" aria-label="全部队伍配置，可横向滚动"><div class="mass-team-board" style="--mass-team-count:${teams.length+bombs.reduce((n,b)=>n+Math.max(1,Math.ceil(b.size/20)),0)}">${teams.map(board).join('')}${bombs.map(b=>massBombBoard(d,b,row)).join('')}</div></div>${special.length?`<div class="mass-board-special"><h3>独立岗位 <small>旧场次保留；新场次的 Looter 放在队伍岗位里</small></h3>${special.map(row).join('')}</div>`:''}${massPoolBlock(d)}`;
}
// 一场活动的编辑内容：活动信息表单、指挥行、队伍配置。单场和同晚多场共用；多场时每场放进自己的卡片（data-aid）。
const doneButtons=sealed=>sealed?'<span class="tag bs">已组队完成</span><button type="button" data-mass-done="0">重新开放</button>':'<button type="button" class="red" data-mass-done="1">组队完成</button>';
function massSlotParts(d,compact){
  const a=d.activity,sealed=a.sealed;
  const info=`<form class="massInfoForm mass-info-form" ${compact?'':'id="massInfoForm"'}><label class="field f-name">活动名称<input name="name" maxlength="80" value="${esc(a.name)}" ${sealed?'disabled':''}></label><label class="field f-time">开组时间（24小时制）<span class="mass-datetime">${massDateHtml('startDate',String(a.start).slice(0,10),'',sealed?'disabled':'')}${massTimeHtml('start',String(a.start).slice(11,16),sealed?'disabled':'')}</span></label><label class="field f-place">集合地点<input name="location" maxlength="120" value="${esc(a.location)}" placeholder="例如：星月城北门" ${sealed?'disabled':''}></label><label class="field f-gather">组队时间（分钟）<input name="gather" type="number" min="0" max="180" step="1" value="${esc(d.gatherMinutes??20)}" title="开组后超过这个时间进队算迟到，迟到不发出勤奖励" ${sealed?'disabled':''}></label><div class="mass-info-actions"><button class="primary" ${sealed?'disabled':''}>保存</button>${d.default?'<span class="tag bs">当前活动</span>':'<button type="button" data-mass-default>设为当前</button>'}${compact?'':doneButtons(sealed)}${compact||d.activity.group?'':'<button type="button" data-mass-add-slot>＋ 同晚加开第二场</button>'}<button type="button" class="danger" data-mass-delete>删除</button></div></form>`;
  const cmd=d.commander,cmdRow=`<div class="mass-commander"><span class="mass-commander-label">指挥</span>${cmd?`<b>${esc(cmd.name)}</b><small>${esc(massSlotLabelOf(d,cmd.slot))} · 已锁定</small>`:'<span class="muted">未设置</span>'}${sealed?'':`<button type="button" class="small" data-mass-cmd>${cmd?'更换指挥':'设置指挥'}</button>${cmd?'<button type="button" class="small danger" data-mass-cmd-clear>取消指挥</button>':''}`}</div>`;
  return {info,cmdRow,done:doneButtons(sealed),board:massTeamBoard(d)};
}
function massEditor(){
  const d=massDetail;if(!d)return '';
  const a=d.activity,mates=a.group?massData.activities.filter(x=>x.group===a.group).sort((x,y)=>x.slot-y.slot):[];
  if(mates.length>1&&mates.every(x=>massDetails[x.id]))return massGroupEditor(mates);
  const p=massSlotParts(d,false),sealed=a.sealed;
  return panel('编辑 · '+esc(a.name),`${sealed?'<p class="note">此活动已组队完成：成员不能再报名、换位置或取消，后台名单也只读。需要修改请先点“重新开放”。</p>':''}<div data-aid="${esc(a.id)}">${p.info}${p.cmdRow}${p.board}</div><p class="note">装备改动只影响这场活动。队伍配置来自发布时选择的模板。这里保存活动与名单，不自动发放出勤奖励。</p>`);
}// 同晚两场：上下两块，第1场在上、第2场在下，各显示自己的报名表（和单场一样宽）。
function massGroupEditor(mates){
  const cards=mates.map(m=>{
    const d=massDetails[m.id],p=massSlotParts(d,true),a=d.activity;
    return `<section class="panel mass-slot-card s${m.slot}" data-aid="${esc(m.id)}"><header class="mass-slot-card-head"><span class="mass-slot-badge s${m.slot}">第${m.slot}场</span><strong>${esc(String(a.start).slice(5,10))} <b>${esc(String(a.start).slice(11,16))}</b></strong><span class="mass-slot-card-count">${massCount(a)}</span><span class="mass-slot-card-actions">${p.done}</span></header>${a.sealed?'<p class="note">已组队完成，名单只读；点“重新开放”可继续调整。</p>':''}${p.cmdRow}<details class="mass-slot-settings"><summary>场次设置（名称、时间、地点、删除）</summary>${p.info}</details>${p.board}</section>`;
  }).join('');
  return `<div class="mass-slot-pair">${cards}</div><p class="note">同晚两场各自独立：名单、组队完成、指挥互不影响。装备改动只影响所在那一场。</p>`;
}
function massSlotLabelOf(d,key){const r=d.rows.find(x=>x.key===key);if(!r)return key;if(r.bomb)return `炸弹队「${(d.bombs||[]).find(b=>b.id===r.team)?.name||''}」第${r.index+1}位`;const ids=teamIds(d);return r.team==='special'?'独立岗位':`${ids.indexOf(r.team)+1}队 第${r.index+1}位`}
function massTemplates(){
  const list=massData.templates.map(t=>`<tr><td class="name">${esc(t.name)}</td><td class="num">${t.teams} × 20</td><td><button class="small" data-mass-tpl="${esc(t.id)}">${t.id==='builtin'?'查看 / 另存':'编辑'}</button>${t.id==='builtin'?'':` <button class="small danger" data-mass-tpl-del="${esc(t.id)}">删除</button>`}</td></tr>`);
  return panel('配装模板',`<div class="toolbar"><button data-mass-tpl-new>＋ 新建模板</button><button data-mass-tpl-current ${massDetail?'':'disabled'}>把当前活动存为模板</button></div>${mTable(['模板','规模',''],list)}<p class="note">模板只保存岗位和装备，不保存报名ID；每队 20 个位置，Looter 是一种职业，放在队伍岗位里。已发布的活动使用各自的独立快照，不受模板修改影响。</p><h3 class="mass-bomb-tpl-heading">炸弹队模板</h3><div class="toolbar"><button data-mass-bombtpl-new>＋ 新建炸弹队模板</button></div>${(massData.bombTemplates||[]).length?mTable(['模板','人数',''],(massData.bombTemplates||[]).map(t=>`<tr><td class="name">${esc(t.name)}</td><td class="num">${t.size} 人</td><td><button class="small" data-mass-bombtpl="${esc(t.id)}">编辑</button> <button class="small danger" data-mass-tpl-del="${esc(t.id)}">删除</button></td></tr>`)):'<p class="note">还没有炸弹队模板。</p>'}<p class="note">新增炸弹队时可以直接选这里的模板；人数不限（1–100），每 20 人一个小队，岗位和装备的改法和主团一样。</p>`)+(massTemplateDraft?massTemplateEditor():'');
}
function massTemplateChoices(selected,attr,disabled=false){
 return `<div class="mass-template-choices" role="group" aria-label="已保存队伍模板">${massData.templates.map(t=>`<button type="button" ${attr}="${esc(t.id)}" class="mass-template-choice ${t.id===selected?'is-selected':''}" aria-pressed="${t.id===selected}" ${disabled?'disabled':''}><strong>${esc(t.name)}</strong><span>${t.teams} 队 · ${t.teams*20} 个位置${t.id===massData.defaultTemplateId?' · 默认':''}</span></button>`).join('')}</div>`;
}
function massActivityTemplates(d){return `<div class="mass-board-heading"><h3>选择队伍模板</h3><span>点击模板，直接载入整套配置</span></div>${massTemplateChoices(d.activity.templateId,'data-mass-apply-template',d.activity.sealed)}`;}
function massBombTplColumns(slots,editable,abbreviations){
 const parts=Math.max(1,Math.ceil(slots.length/20));
 return `<div class="mass-team-board mass-template-board is-bomb-tpl" style="--mass-team-count:${parts};grid-template-columns:repeat(${parts},240px)">${Array.from({length:parts},(_,p)=>`<section class="mass-board-team"><header><strong>炸弹队${parts>1?` · ${p+1}队`:''}</strong><span>${Math.min(20,slots.length-p*20)} 个位置</span></header>${slots.slice(p*20,p*20+20).map((slot,k)=>{const si=p*20+k;return `<div class="mass-board-row mass-template-row"><span class="mass-row-number">${si+1}</span><span class="mass-row-role role-${esc(slot.role)}" title="${esc(massRoleNames[slot.role]||slot.role)}">${abbreviations[slot.role]||'—'}</span>${editable?`<button type="button" class="mass-row-equipment" data-mass-tpl-slot="0:${si}" aria-label="第${si+1}位，更换${esc(massEquipName(slot.equipment))}">`:'<span class="mass-row-equipment">'}${massEquipmentIcon(slot.equipment)}${(slot.alts||[]).map(massEquipmentIcon).join('')}<span>${esc(massEquipName(slot.equipment))}${(slot.alts||[]).length?` <em class="mass-alt-count">+${slot.alts.length}</em>`:''}</span>${editable?'</button>':'</span>'}</div>`}).join('')}</section>`).join('')}</div>`;
}
function massTemplateBoard(config,editable=false,bomb=false){
 const abbreviations={tank:'坦',support:'辅',dps:'D',healer:'奶',battle_mount:'战',looter:'L'};
 return `<div class="mass-board-scroll mass-template-scroll" tabindex="0" aria-label="模板队伍配置，可横向滚动">${bomb?massBombTplColumns(config.teams[0].slots,editable,abbreviations):''}<div class="mass-team-board mass-template-board" style="--mass-team-count:${config.teams.length}" ${bomb?'hidden':''}>${(bomb?[]:config.teams).map((team,ti)=>`<section class="mass-board-team"><header><strong>${bomb?'炸弹队':ti+1+'队'}</strong>${bomb?`<span>${team.slots.length} 个位置</span>`:editable?`<button type="button" class="mass-tpl-remove" data-mass-tpl-remove="${ti}" aria-label="移除第${ti+1}队" ${config.teams.length===1?'disabled':''}>移除</button>`:'<span>20 个位置</span>'}</header>${team.slots.map((slot,si)=>`<div class="mass-board-row mass-template-row"><span class="mass-row-number">${si+1}</span><span class="mass-row-role role-${esc(slot.role)}" title="${esc(massRoleNames[slot.role]||slot.role)}">${abbreviations[slot.role]||'—'}</span>${editable?`<button type="button" class="mass-row-equipment" data-mass-tpl-slot="${ti}:${si}" aria-label="第${ti+1}队第${si+1}位，更换${esc(massEquipName(slot.equipment))}">`:'<span class="mass-row-equipment">'}${massEquipmentIcon(slot.equipment)}${(slot.alts||[]).map(massEquipmentIcon).join('')}<span>${esc(massEquipName(slot.equipment))}${(slot.alts||[]).length?` <em class="mass-alt-count">+${slot.alts.length}</em>`:''}</span>${editable?'</button>':'</span>'}</div>`).join('')}</section>`).join('')}</div></div>`;
}
function massTemplateEditor(){
 const d=massTemplateDraft;
 if(d.kind==='bomb'){const n=d.config.teams[0].slots.length;return panel(d.id?'编辑炸弹队模板':'新建炸弹队模板',`<div class="mass-template-toolbar"><label class="field">模板名称<input id="massTplName" maxlength="80" value="${esc(d.name)}" placeholder="例如：10人炸弹队"></label><label class="field">人数（1–100）<input id="massTplSize" type="number" min="1" max="100" step="1" value="${n}"></label><span>${n} 个位置</span></div><p class="note">点击装备图标调整配装；加人会复制最后一个位置，减人从最后一位去掉。</p>${massTemplateBoard(d.config,true,true)}<div class="actions"><button data-mass-tpl-cancel>取消</button><button class="primary" data-mass-tpl-save>保存炸弹队模板</button></div>`)}
 return panel(d.id?'编辑模板':'新建模板',`<div class="mass-template-toolbar"><label class="field">模板名称<input id="massTplName" maxlength="80" value="${esc(d.name)}" placeholder="例如：60人主团"></label><span>${d.config.teams.length} 队 · ${d.config.teams.length*20} 个位置</span><button type="button" data-mass-tpl-add ${d.config.teams.length>=20?'disabled':''}>新增队伍</button></div><p class="note">点击装备图标调整配装；新增队伍会复制最后一队，可继续修改。要 Looter 就把某个岗位改成 Looter（在“Looter”分类里），占这队 20 人名额。</p>${massTemplateBoard(d.config,true)}<div class="actions"><button data-mass-tpl-cancel>取消</button><button class="primary" data-mass-tpl-save>保存模板</button></div>`);
}
async function massApplyTemplate(id){
 const config=(await mApi('mass/template?id='+encodeURIComponent(id))).config;
 const apply=async()=>{await mApi('mass/update',{id:massActive,template:id,operator:massOperator()});$('#dialog').open&&$('#dialog').close();await massReload('已采用模板的全部队伍配置。')};
 if(!massDetail.rows.some(r=>r.member)&&!massDetail.reg)return apply();
 mModal(`<h2>更换队伍模板</h2><p class="sub">将采用下面 ${config.teams.length} 队配装。已有成员和指挥保留原位置；如果新模板容不下已报名的队伍，将停止更换。</p>${massTemplateBoard(config)}<div class="actions"><button data-close>取消</button><button class="primary" id="massApplyTemplateConfirm">采用此模板</button></div>`);
 $('#massApplyTemplateConfirm').onclick=()=>mRun(apply);
}

// ---- 弹窗 ----
// ---- 日期（日历）+ 星期 + 24 小时制时间 ----
const massWeekdays=['周日','周一','周二','周三','周四','周五','周六'];
const massWeekdayOf=ymd=>{const [y,m,d]=String(ymd).split('-').map(Number);return y?massWeekdays[new Date(y,m-1,d).getDay()]:''};
const massIsWeekend=ymd=>{const [y,m,d]=String(ymd).split('-').map(Number);return !!y&&[0,6].includes(new Date(y,m-1,d).getDay())};
const massHourOptions=h=>Array.from({length:24},(_,i)=>String(i).padStart(2,'0')).map(x=>`<option ${x===h?'selected':''}>${x}</option>`).join('');
const massMinuteOptions=m=>{const list=Array.from({length:12},(_,i)=>String(i*5).padStart(2,'0'));if(!list.includes(m))list.push(m);list.sort();return list.map(x=>`<option ${x===m?'selected':''}>${x}</option>`).join('')};
function massDateHtml(name,date,min,disabled=''){return `<span class="mass-datefield"><input type="date" name="${name}" value="${esc(date)}" ${min?`min="${esc(min)}"`:''} required ${disabled}><b class="mass-weekday ${massIsWeekend(date)?'is-weekend':''}" data-weekday-of="${name}">${massWeekdayOf(date)}</b></span>`}
function massTimeHtml(prefix,time,disabled=''){const [h,m]=String(time||'21:30').split(':');return `<span class="mass-timefield"><select name="${prefix}Hour" aria-label="时（24小时制）" ${disabled}>${massHourOptions(h)}</select><i>:</i><select name="${prefix}Min" aria-label="分" ${disabled}>${massMinuteOptions(m)}</select></span>`}
function massBindWeekday(root){root.querySelectorAll('input[type=date]').forEach(input=>input.addEventListener('input',()=>{const tag=root.querySelector(`[data-weekday-of="${input.name}"]`);if(!tag)return;tag.textContent=massWeekdayOf(input.value);tag.classList.toggle('is-weekend',massIsWeekend(input.value))}))}

function massDefaultDate(now,time){
  const today=now.slice(0,10);
  if(time>now.slice(11,16))return today;
  const [y,m,d]=today.split('-').map(Number),t=new Date(Date.UTC(y,m-1,d+1));
  return t.toISOString().slice(0,10);
}
async function massPublishModal(){
  const today=massBeijing().slice(0,10),byStart=[...massData.activities].sort((a,b)=>String(b.start).localeCompare(String(a.start)));
  const last=byStart[0],lastCmd=byStart.find(a=>a.commander),lastTime=last?String(last.start).slice(11,16):'21:30';
  if(massPublishDraft&&massPublishDraft.date<today)massPublishDraft=null;      // 隔天重开时不沿用旧日期
  const draft=massPublishDraft||(massPublishDraft={date:massDefaultDate(massBeijing(),lastTime),hour:lastTime.slice(0,2),min:lastTime.slice(3,5),template:massData.defaultTemplateId||'builtin',second:false,cmd2On:false,cmd2:'',cmd2Team:1,cmd2Pos:1,sHour:String(Math.min(23,Number(lastTime.slice(0,2))+2)).padStart(2,'0'),sMin:lastTime.slice(3,5),location:'',location2:'',commander:lastCmd?.commander||'',cmdTeam:lastCmd?.commanderPos?.[0]||1,cmdPos:lastCmd?.commanderPos?.[1]||1,cmdDefault:!!lastCmd});
  const tpl=massData.templates.find(t=>t.id===draft.template)||massData.templates[0],teams=tpl.teams;   // 队数由配装模板决定（模板是几队，这场就是几队）
  const preview=(await mApi('mass/template?id='+encodeURIComponent(tpl.id))).config;
  mModal(`<h2>发布 MASS</h2><p class="sub">日期点开是日历，旁边显示星期；开组时间为北京时间、24 小时制。</p><form id="massPublishForm"><div class="gridform"><label class="field">日期<span class="mass-datefield"><input type="date" name="date" value="${esc(draft.date)}" min="${today}" required><b class="mass-weekday ${massIsWeekend(draft.date)?'is-weekend':''}" data-weekday-of="date">${massWeekdayOf(draft.date)}</b></span></label><label class="field">开组时间（24 小时制）${massTimeHtml('t',`${draft.hour}:${draft.min}`)}</label><div class="field mass-second-slot ${draft.second?'is-on':''}"><label class="mass-second-check"><input type="checkbox" name="second" value="1" ${draft.second?'checked':''}> 同晚加开第二场</label>${massTimeHtml('s',`${draft.sHour}:${draft.sMin}`,draft.second?'':'disabled')}<small class="muted">两场用同一套模板、同一个指挥，名单各自独立；时间不限制间隔。成员报名时可选第一场、第二场或同时报名。</small>${draft.second?`<label class="mass-second-check"><input type="checkbox" name="cmd2On" value="1" ${draft.cmd2On?'checked':''}> 第二场使用不同的指挥（默认与第一场相同）</label>${draft.cmd2On?`<span class="mass-cmd-slot2"><input name="cmd2" list="massRoster" autocomplete="off" maxlength="40" placeholder="第二场指挥ID" value="${esc(draft.cmd2||'')}"><select name="cmd2Team">${Array.from({length:teams},(_,i)=>`<option value="${i+1}" ${Number(draft.cmd2Team||1)===i+1?'selected':''}>${i+1} 队</option>`).join('')}</select><select name="cmd2Pos">${Array.from({length:20},(_,i)=>`<option value="${i+1}" ${Number(draft.cmd2Pos||1)===i+1?'selected':''}>第 ${i+1} 位</option>`).join('')}</select></span>`:''}`:''}</div><label class="field">${draft.second?'第一场集合地点（可选）':'集合地点（可选）'}<input name="location" maxlength="120" value="${esc(draft.location)}"></label><label class="field">组队时间（分钟，开组后超过这个时间进队算迟到，迟到不发出勤奖励）<input type="number" name="gather" min="0" max="180" step="1" value="${esc(draft.gather??20)}"></label>${draft.second?`<label class="field">第二场集合地点（可选，不填同第一场）<input name="location2" maxlength="120" value="${esc(draft.location2||'')}"></label>`:''}<label class="field">指挥${draft.cmdDefault&&draft.commander?' <small class="muted">（默认上一场指挥）</small>':''}<input name="commander" list="massRoster" autocomplete="off" maxlength="40" placeholder="选择或输入成员ID，留空则不设指挥" value="${esc(draft.commander||'')}"></label><label class="field">指挥位置（直接锁定）<span class="mass-cmd-slot"><select name="cmdTeam">${Array.from({length:teams},(_,i)=>`<option value="${i+1}" ${Number(draft.cmdTeam||1)===i+1?'selected':''}>${i+1} 队</option>`).join('')}</select><select name="cmdPos">${Array.from({length:20},(_,i)=>`<option value="${i+1}" ${Number(draft.cmdPos||1)===i+1?'selected':''}>第 ${i+1} 位</option>`).join('')}</select></span></label></div><datalist id="massRoster">${(massCatalog?.members||[]).map(m=>`<option value="${esc(m.name)}"></option>`).join('')}</datalist><div class="mass-board-heading"><h3>选择队伍模板</h3><span>队伍数与配装采用模板</span></div><input type="hidden" name="template" value="${esc(tpl.id)}">${massTemplateChoices(tpl.id,'data-mass-publish-template')}${massTemplateBoard(preview)}<p class="note">选了指挥，他会直接占住这个位置并锁定：成员报名、后台调整和拖动都动不了它，要改需在“指挥”里更换或取消。</p><div class="actions"><button type="button" data-close>取消</button><button class="primary">发布</button></div></form>`);
  const form=$('#massPublishForm');massBindWeekday(form);
  form.onchange=e=>{const v=Object.fromEntries(new FormData(form));massPublishDraft={date:v.date,hour:v.tHour,min:v.tMin,second:!!v.second,cmd2On:!!v.cmd2On,cmd2:v.cmd2||'',cmd2Team:Number(v.cmd2Team)||1,cmd2Pos:Number(v.cmd2Pos)||1,sHour:v.sHour||'22',sMin:v.sMin||'30',template:v.template,location:v.location,location2:v.location2||'',commander:v.commander,cmdTeam:Number(v.cmdTeam)||1,cmdPos:Number(v.cmdPos)||1,cmdDefault:false};if(['template','second','cmd2On'].includes(e.target.name))mRun(massPublishModal)};
  document.querySelectorAll('[data-mass-publish-template]').forEach(b=>b.onclick=()=>{form.elements.template.value=b.dataset.massPublishTemplate;form.onchange({target:{name:'template'}})});
  form.onsubmit=e=>{e.preventDefault();const v=Object.fromEntries(new FormData(form)),[year,month,day]=String(v.date).split('-').map(Number),who=(v.commander||'').trim();mRun(async()=>{const r=await mApi('mass/publish',{year,month,day,time:`${v.tHour}:${v.tMin}`,template:v.template,location:v.location,secondLocation:v.second?(v.location2||'').trim():'',gatherMinutes:v.gather===''||v.gather==null?undefined:Number(v.gather),commander:who,commanderSlot:who?`${Number(v.cmdTeam)||1}:${Number(v.cmdPos)||1}`:'',secondTime:v.second?`${v.sHour}:${v.sMin}`:'',secondCommander:v.second&&v.cmd2On?(v.cmd2||'').trim():'',secondCommanderSlot:v.second&&v.cmd2On&&(v.cmd2||'').trim()?`${Number(v.cmd2Team)||1}:${Number(v.cmd2Pos)||1}`:'',operator:massOperator()});massPublishDraft=null;massActive=r.id;$('#dialog').close();await massReload(r.ids&&r.ids.length>1?'已发布同晚两场 MASS（各自独立名单），可以分别调整配置和名单。':'MASS 已发布，可以调整各队配置和名单。')})};
}
// 挑成员、挑装备这类“从一排按钮里选一个”的操作，用贴着被点按钮的小浮层，不再整块从右边滑出来。
let massPopEl=null,massPopCleanup=null;
function massPopClose(){massPickerRefresh=null;massPopEl?.remove();massPopEl=null;if(massPopCleanup){massPopCleanup();massPopCleanup=null}}
function massPop(html,anchor){
  const keep=massPopEl&&massPopEl.dataset.anchor===(anchor?.dataset.massMember||anchor?.dataset.massEquip||anchor?.dataset.massTplSlot||'');
  massPopClose();
  const el=document.createElement('div');el.id='massPop';el.className='mass-pop';el.setAttribute('role','dialog');el.dataset.anchor=anchor?.dataset.massMember||anchor?.dataset.massEquip||anchor?.dataset.massTplSlot||'';
  el.innerHTML=`<button type="button" class="mass-pop-x" aria-label="关闭">×</button>${html}`;document.body.appendChild(el);massPopEl=el;void keep;
  const place=()=>{const r=anchor.getBoundingClientRect(),width=Math.min(340,innerWidth-16);el.style.width=width+'px';
    const left=Math.max(8,Math.min(r.left,innerWidth-width-8)),below=innerHeight-r.bottom-14,above=r.top-14;
    el.style.left=left+'px';
    if(below>=300||below>=above){el.style.top=(r.bottom+6)+'px';el.style.bottom='auto';el.style.maxHeight=Math.max(220,below)+'px'}
    else{el.style.bottom=(innerHeight-r.top+6)+'px';el.style.top='auto';el.style.maxHeight=Math.max(220,above)+'px'}};
  place();
  const onDown=e=>{if(!el.contains(e.target)&&!anchor.contains(e.target))massPopClose()},onKey=e=>{if(e.key==='Escape')massPopClose()};
  document.addEventListener('mousedown',onDown);document.addEventListener('keydown',onKey);window.addEventListener('resize',place);window.addEventListener('scroll',place,true);
  massPopCleanup=()=>{document.removeEventListener('mousedown',onDown);document.removeEventListener('keydown',onKey);window.removeEventListener('resize',place);window.removeEventListener('scroll',place,true)};
  el.querySelector('.mass-pop-x').onclick=massPopClose;el.querySelectorAll('[data-close]').forEach(b=>b.onclick=massPopClose);
  return el;
}
function massRoleOrOnly(w,done,anchor){
  if(w.roles.length===1)return done(w.roles[0]);
  const html=`<h2>${esc(w.name)}</h2><p class="sub">这把武器可用于多个岗位，请选择：</p><div class="actions">${w.roles.map(r=>`<button class="primary" data-pick-role="${r}">${massRoleNames[r]||r}</button>`).join('')}</div>`;
  if(anchor)massPop(html,anchor);else mModal(html);
  document.querySelectorAll('[data-pick-role]').forEach(b=>b.onclick=()=>done(b.dataset.pickRole));
}
function massEquipModal(onPick,anchor,current){
  const equipment=massCatalog.equipment||[],families=[...new Map(equipment.map(w=>[w.family||'other',w.familyName||'其他装备'])).entries()];
  let picked=(current?.ids||[]).length>1?[...current.ids]:[],family='';
  const inFamily=id=>equipment.filter(w=>(w.family||'other')===id);
  const matches=q=>{q=q.trim().toLowerCase();return equipment.filter(w=>[w.name,w.en,w.id,...(w.aliases||[])].some(n=>String(n).toLowerCase().includes(q)))};
  const dots=w=>w.roles.map(r=>`<i class="mass-role-dot role-${esc(r)}" title="${esc(massRoleNames[r]||r)}"></i>`).join('');
  const card=w=>`<button type="button" class="mass-weapon-card ${picked.includes(w.id)?'is-picked':''}" data-equip-pick="${esc(w.id)}" title="${esc(w.en||w.name)}">${massEquipmentIcon(w.id)}<span>${esc(w.name)}</span><em>${dots(w)}</em></button>`;
  const html=`<h2>选择装备</h2><label class="mass-multi-toggle"><input type="checkbox" id="massEquipMulti" ${picked.length?'checked':''}> 几选一：这个位置可以用多把武器，成员任选其一</label><div id="massEquipPicked" class="mass-picked"></div><input id="massEquipSearch" class="mass-equip-search" autocomplete="off" placeholder="搜索名称或别名">${''}<div id="massEquipFamilies" class="mass-family-grid">${families.map(([id,name])=>`<button type="button" class="mass-family-chip" data-equip-family="${esc(id)}">${esc(name)}</button>`).join('')}</div><div id="massEquipList" class="mass-weapon-grid is-results" hidden></div><div class="actions"><button data-close>取消</button><button class="primary" id="massEquipDone" hidden>确定</button></div>`;
  if(anchor)massPop(html,anchor);else mModal(html);
  const host=anchor?massPopEl:$('#dialogbody');
  host.classList.add('mass-equip-pop');
  // 右侧小类面板：点大类后从右边滑出来，大类列表保持不动
  const side=document.createElement('aside');side.id='massEquipSide';side.className='mass-equip-side';side.hidden=true;
  side.innerHTML='<header><b id="massSideTitle"></b><small id="massSideCount"></small><button type="button" id="massSideClose" aria-label="收起">×</button></header><div id="massSideGrid" class="mass-weapon-grid"></div>';
  host.appendChild(side);
  const place=()=>{const r=host.getBoundingClientRect(),right=anchor&&r.right+330<=innerWidth,left=anchor&&!right&&r.left-330>=8;side.classList.toggle('on-left',!!left);side.classList.toggle('inline',!right&&!left)};   // 右边放得下放右边；不行放左边；都不行（窄屏）就接在大类下面
  const refreshPicked=()=>document.querySelectorAll('#massEquipSide [data-equip-pick],#massEquipList [data-equip-pick]').forEach(b=>b.classList.toggle('is-picked',picked.includes(b.dataset.equipPick)));
  const paintPicked=()=>{
    const box=$('#massEquipPicked'),done=$('#massEquipDone');if(!box)return;
    const multi=$('#massEquipMulti')?.checked;
    box.hidden=!multi;
    box.innerHTML=picked.length?picked.map((id,i)=>`<span class="mass-picked-chip" data-unpick="${esc(id)}">${i===0?'主 ':''}${esc(massEquipName(id))} ×</span>`).join(''):'<small class="muted">点武器加入，第一把是主武器；点已选的可取消。</small>';
    box.querySelectorAll('[data-unpick]').forEach(c=>c.onclick=()=>{picked.splice(picked.indexOf(c.dataset.unpick),1);paintPicked();refreshPicked()});
    done.hidden=!(multi&&picked.length>=1);done.textContent=picked.length>1?`确定（${picked.length} 选 1）`:'确定（单武器）';
  };
  const choose=id=>{
    const w=massEquip(id);if(!w)return;
    if($('#massEquipMulti')?.checked&&/^FREE_/.test(w.id)){mNotice('自由位已经是成员自己选武器，不能放进几选一。',true);return}
    if($('#massEquipMulti')?.checked){const at=picked.indexOf(w.id);if(at>=0)picked.splice(at,1);else if(picked.length<5)picked.push(w.id);else mNotice('一个位置最多 5 把（1 主 + 4 备选）。',true);paintPicked();refreshPicked();return}
    massRoleOrOnly(w,role=>{if(anchor)massPopClose();else $('#dialog').close();onPick(w.id,role)},anchor);
  };
  const bindCards=root=>root.querySelectorAll('[data-equip-pick]').forEach(b=>b.onclick=()=>choose(b.dataset.equipPick));
  const openFamily=id=>{
    family=id;const items=inFamily(id);
    document.querySelectorAll('.mass-family-chip').forEach(c=>c.classList.toggle('is-open',c.dataset.equipFamily===id));
    $('#massSideTitle').textContent=families.find(([k])=>k===id)?.[1]||'';$('#massSideCount').textContent=items.length+' 件';
    const grid=$('#massSideGrid');grid.innerHTML=items.map(card).join('');bindCards(grid);grid.scrollTop=0;
    place();side.hidden=false;side.classList.remove('show');void side.offsetWidth;side.classList.add('show');
  };
  const closeSide=()=>{side.hidden=true;side.classList.remove('show');family='';document.querySelectorAll('.mass-family-chip').forEach(c=>c.classList.remove('is-open'))};
  document.querySelectorAll('.mass-family-chip').forEach(c=>c.onclick=()=>family===c.dataset.equipFamily&&!side.hidden?closeSide():openFamily(c.dataset.equipFamily));
  $('#massSideClose').onclick=closeSide;
  $('#massEquipSearch').oninput=e=>{
    const q=e.target.value.trim(),list=$('#massEquipList');
    $('#massEquipFamilies').hidden=!!q;list.hidden=!q;if(q){closeSide();const found=matches(q);list.innerHTML=found.length?found.slice(0,60).map(card).join(''):'<p class="empty">没有匹配的装备。</p>';bindCards(list)}
  };
  $('#massEquipMulti').onchange=()=>{paintPicked();refreshPicked()};
  $('#massEquipDone').onclick=()=>{
    const common=picked.map(id=>massEquip(id)?.roles||[]).reduce((a,b)=>a.filter(x=>b.includes(x)));
    if(!common.length){mNotice('这几把武器没有共同的岗位类型，请换选。',true);return}
    const finish=role=>{if(anchor)massPopClose();else $('#dialog').close();onPick(picked[0],role,picked.slice(1))};
    if(common.length===1)finish(common[0]);else massRoleOrOnly({name:'这几把武器',roles:common},finish,anchor);
  };
  paintPicked();$('#massEquipSearch').focus();
}
function massMemberModal(key,anchor){
  const lockedRow=massDetail.rows.find(r=>r.key===key);
  if(lockedRow?.locked&&lockedRow.bomb){mModal(`<h2>队长位置已锁定</h2><p class="sub">这个位置是炸弹队队长「${esc(lockedRow.member)}」的，成员和后台都不能直接挪动或清空。需要调整，请点这支炸弹队下方的“设置”更换或取消队长。</p><div class="actions"><button data-close>知道了</button></div>`);return}
  if(lockedRow?.locked){mModal(`<h2>指挥位置已锁定</h2><p class="sub">这个位置是指挥「${esc(massDetail.rows.find(r=>r.key===key).member)}」的，成员和后台都不能直接挪动或清空。需要调整，请点上方“指挥”里的“更换指挥”或“取消指挥”。</p><div class="actions"><button data-close>知道了</button></div>`);return}
  const aid=massActive,expectedMember=massDetail.rows.find(r=>r.key===key)?.member||'',current=expectedMember;
  let taken=new Map(massDetail.rows.filter(r=>r.member).map(r=>[r.member.toLowerCase(),r.key]));
  // 候选排序：优先列出用过这个位置武器出勤的成员（次数多、最近的在前），其余成员在后；接口没返回前先显示普通名册。
  let suggest=null;
  const item=(m,badge)=>{const at=taken.get(m.name.toLowerCase()),busy=at&&at!==key,online=m.online||m.voice;return `<button class="command-result ${m.count?'is-favourite':''} ${m.voice?'is-voice':''}" data-member-pick="${esc(m.name)}" ${busy?'disabled':''}><span>${online?'<i class="kook-dot" title="KOOK在线"></i>':''}${esc(m.name)}${m.voice?` <em class="kook-tag voice">🎙 ${esc(m.voice)}</em>`:online?' <em class="kook-tag">KOOK在线</em>':''}</span><small class="muted">${busy?'已在其他岗位':badge}</small></button>`};
  const list=q=>{q=q.trim().toLowerCase();const hit=m=>!q||m.name.toLowerCase().includes(q);
    if(!suggest){const rows=(massCatalog.members||[]).filter(hit).slice(0,40).map(m=>item(m,'')).join('');return rows||'<p class="empty">名册里没有匹配的成员。</p>'}
    // 四组，按优先级：①常玩这把武器且在 KOOK 在线 ②没玩过这把武器但在线 ③常玩这把武器但不在线 ④其他。
    // 每一行都写清楚两个数：这把武器的出勤次数、总出勤次数（总出勤不分武器）。
    const weapon=esc(massEquipName(suggest.equipment)),onFav=(suggest.online_favourite||[]).filter(hit),onOther=(suggest.online_others||[]).filter(hit),fav=suggest.favourite.filter(hit),rest=suggest.others.filter(hit).slice(0,40);
    const used=m=>`这把武器 <b>${m.count||0}</b> 次${m.count&&m.last?' · 最近 '+esc(massBj(m.last).slice(5,10)):''} · 总出勤 ${m.total||0} 次`;
    const group=(title,rows,cls='')=>rows.length?`<p class="mass-suggest-head ${cls}">${title} · ${rows.length} 人</p>${rows.map(m=>item(m,used(m))).join('')}`:'';
    const kookNote=suggest.kook&&!suggest.kook.available?`<p class="mass-suggest-head muted">KOOK / DC 语音状态暂时读不到，下面只按出勤排序。</p>`:'';
    const head=group(`常玩「${weapon}」· 在线（KOOK / DC 语音）`,onFav,'voice')+group('其他 · 在线（没玩过这把武器）',onOther,'voice')+group(`常玩「${weapon}」· 不在线`,fav)+group('其他成员',rest);
    const tail='';
    return (onFav.length||onOther.length||fav.length||rest.length)?kookNote+head+tail:'<p class="empty">名册里没有匹配的成员。</p>'};
  const sealedNow=!!massDetail.activity.sealed,pool=massDetail.pool||[],lateNow=current?(massDetail.rows.find(r=>r.key===key)?.late||0):0;
  const infoCard=current?`<div class="mass-member-info" id="massMemberInfo"><div class="mmi-head"><b>${esc(current)}</b><span class="mmi-state" data-state="loading">读取在线状态…</span></div><div class="mmi-pref"><small class="muted">读取成员自填的武器…</small></div><details class="mmi-recent"><summary>最近玩的武器（战报）</summary><div class="mmi-weapons"><small class="muted">读取中…</small></div></details></div>`:'';
  const tools=current?`${infoCard}<div class="mass-member-tools">${sealedNow?'':'<button type="button" data-mass-tool="bench">没来 → 移到备选池</button>'}<button type="button" data-mass-tool="walk_in">标记：不填表自己来了</button><button type="button" data-mass-tool="no_show">标记：填表未来</button><button type="button" data-mass-tool="clear">清除标记</button>${lateNow?`<button type="button" data-mass-late-clear>清除迟到 ${lateNow} 分钟（按准时算，可领出勤）</button>`:''}</div>`:'';
  const poolHtml=!sealedNow&&pool.length&&!current?`<p class="mass-suggest-head voice">备选池 · ${pool.length} 人（点一下直接补进这个位置）</p>${pool.map(x=>`<button class="command-result is-pool" data-pool-pick="${esc(x.name)}"><span>${esc(x.name)} <em class="kook-tag">${esc(massPoolTags[x.tag]||x.tag)}</em></span><small class="muted">${x.from?'原 '+esc(massSlotLabelOf(massDetail,x.from)):'直接放入'}</small></button>`).join('')}`:'';
  const html=sealedNow?`<h2>标记出勤</h2><p class="sub">已组队完成，名单只读；仍可事后标记。</p>${tools}<div class="actions"><button data-close>关闭</button></div>`:`<h2>安排成员</h2>${tools}<p class="sub">从公会在会名册选择；近似输入只给候选，点击后才写入准确ID。</p><label class="field">搜索游戏ID<input id="massMemberSearch" autocomplete="off" maxlength="40"></label><div id="massMemberList" class="command-results">${poolHtml}${list('')}</div><div class="actions"><button data-close>取消</button>${current?'<button class="danger" id="massMemberClear">清空此岗位</button>':''}</div>`;
  if(anchor)massPop(html,anchor);else mModal(html);
  if(current){
    const showState=(available,voice,online)=>{const box=$('#massMemberInfo');if(!box)return;const st=box.querySelector('.mmi-state');
      if(!available){st.dataset.state='unknown';st.textContent='KOOK / DC 状态读不到'}else if(voice){st.dataset.state='voice';st.textContent='🎙 '+voice}else if(online){st.dataset.state='online';st.textContent='KOOK 在线'}else{st.dataset.state='off';st.textContent='不在线'}};
    // 成员在网站「我的」自己填的：主玩 ①②③（按熟练度）+ 可补位；和这个岗位的武器（含任选其一）一致的标“✓本岗”。没填显示“还没填写”。
    const slotRow=massDetail.rows.find(r=>r.key===key)||{},here=new Set([slotRow.equipment,...(slotRow.alts||[])].filter(Boolean));
    const showPref=info=>{const box=$('#massMemberInfo');if(!box)return;const el=box.querySelector('.mmi-pref'),p=info.pref;
      if(!p){el.innerHTML='<small class="muted">还没填写「我的 MASS 武器」。</small>';return}
      const chip=(id,i)=>`<span class="mmi-pw ${here.has(id)?'is-here':''}" title="${esc(massEquipName(id))}">${i===undefined?'':`<i>${'①②③'[i]||''}</i>`}${massEquipmentIcon(id)}<b>${esc(massEquipName(id))}</b>${here.has(id)?'<em>✓本岗</em>':''}</span>`;
      el.innerHTML=`<div class="mmi-pcol"><small>主玩</small>${p.main.map((id,i)=>chip(id,i)).join('')||'<span class="muted">—</span>'}</div><div class="mmi-pcol"><small>可补位</small>${p.fill.map(id=>chip(id)).join('')||'<span class="muted">—</span>'}</div>`};
    const showWeapons=info=>{const box=$('#massMemberInfo');if(!box)return;const day=ts=>ts?massBj(ts).slice(5,10):'';showPref(info);
      const sum=box.querySelector('.mmi-recent>summary');if(sum)sum.textContent=info.weapons.length?`最近玩的武器（战报）· 总出勤 ${info.total} 次${info.last?' · 最近 '+day(info.last):''}`:'最近玩的武器（战报）';
      box.querySelector('.mmi-weapons').innerHTML=info.weapons.length?`<div class="mmi-list">${info.weapons.map(w=>`<span class="mmi-weapon" title="${esc(massEquipName(w.id))} · ${w.n} 次 · 最近 ${day(w.last)}">${massEquipmentIcon(w.id)}<b>${esc(massEquipName(w.id))}</b><i>×${w.n}</i><em>${day(w.last)}</em></span>`).join('')}</div>`:'<small class="muted">战报里还没有他的出勤记录。</small>'};
    const local=massPresence?.available?massPresenceOf(current):null;
    if(massPresence?.available)showState(true,local?.voice||'',!!local?.online);      // 预取的 KOOK 状态：立刻显示
    const cached=massInfoCache[current];if(cached&&Date.now()-cached.at<120000)showWeapons(cached.info);      // 两分钟内看过的人：武器立刻显示
    mApi('mass/member-info?name='+encodeURIComponent(current)).then(info=>{massInfoCache[current]={at:Date.now(),info};
      if(info.kook?.available||!massPresence?.available)showState(!!info.kook?.available,info.voice,info.online);showWeapons(info)})
     .catch(()=>{const box=$('#massMemberInfo');if(box&&!massPresence?.available){box.querySelector('.mmi-state').textContent='读取失败'}if(box&&!(cached&&Date.now()-cached.at<120000)){box.querySelector('.mmi-weapons').innerHTML='';box.querySelector('.mmi-pref').innerHTML='<small class="muted">读取失败</small>'}});
  }
  document.querySelectorAll('[data-mass-tool]').forEach(b=>b.onclick=()=>mRun(async()=>{const tool=b.dataset.massTool;if(tool==='bench')await mApi('mass/bench',{id:aid,key,tag:'standby',operator:massOperator()});else await mApi('mass/row-tag',{id:aid,key,tag:tool==='clear'?'':tool,operator:massOperator()});if(anchor)massPopClose();else $('#dialog').close();await massRefreshPositions(aid)}));
  $('[data-mass-late-clear]')?.addEventListener('click',()=>mRun(async()=>{const r=await mApi('mass/late-clear',{id:aid,key,operator:massOperator()});if(anchor)massPopClose();else $('#dialog').close();await massRefreshPositions(aid);
    const pay=r.attendance_reward;mNotice(pay?.error||(pay&&(pay.paid||pay.adjusted)?`已清除 ${current} 的迟到，出勤奖励已补发。`:`已清除 ${current} 的迟到${sealedNow?'。':'，组队完成时会按准时发出勤奖励。'}`),!!pay?.error)}));
  if(sealedNow)return;
  const set=name=>mRun(async()=>{await massApi('mass/member',{id:aid,key,member:name,expected_member:expectedMember,operator:massOperator()});if(anchor)massPopClose();else $('#dialog').close();await massRefreshPositions(aid)});
  const bindList=()=>{document.querySelectorAll('[data-member-pick]').forEach(b=>b.onclick=()=>set(b.dataset.memberPick));document.querySelectorAll('[data-pool-pick]').forEach(b=>b.onclick=()=>mRun(async()=>{await massApi('mass/pool',{id:aid,action:'fill',name:b.dataset.poolPick,key,operator:massOperator()});if(anchor)massPopClose();else $('#dialog').close();await massRefreshPositions(aid)}))};
  const input=$('#massMemberSearch'),container=$('#massMemberList');
  const update=()=>{
    if($('#massMemberList')!==container||!(anchor?massPopEl?.contains(container):$('#dialog').open))return;
    const detail=massDetails[aid];if(!detail)return;
    taken=new Map(detail.rows.filter(r=>r.member).map(r=>[r.member.toLowerCase(),r.key]));
    const scroll=container.scrollTop;container.innerHTML=(input.value.trim()?'':poolHtml)+list(input.value);bindList();container.scrollTop=scroll;
    const changed=(detail.rows.find(r=>r.key===key)?.member||'')!==expectedMember||detail.activity.sealed;
    if(changed){container.insertAdjacentHTML('afterbegin','<p class="mass-live-conflict" role="status">这个岗位的报名刚刚发生变化，请核对最新名单后重新选择。</p>');container.querySelectorAll('button').forEach(b=>b.disabled=true)}
    const clear=$('#massMemberClear');if(clear)clear.disabled=changed;
  };
  massPickerRefresh=update;input.oninput=update;bindList();$('#massMemberClear')?.addEventListener('click',()=>set(''));input.focus();
  mApi('mass/suggest?id='+encodeURIComponent(aid)+'&key='+encodeURIComponent(key)).then(s=>{if($('#massMemberList')!==container)return;suggest=s;update()}).catch(()=>{});
}
function massBombTemplateStart(id){
  mRun(async()=>{
    let slots,name='',tid=null;
    if(id){const t=await mApi('mass/template?id='+encodeURIComponent(id));slots=t.config.teams[0].slots;name=t.name;tid=t.id}
    else{const t=await mApi('mass/template?id='+encodeURIComponent(massData.defaultTemplateId||'builtin'));slots=t.config.teams[0].slots.slice(0,10)}
    massTemplateDraft={id:tid,name,kind:'bomb',config:{teams:[{id:'bomb',slots:JSON.parse(JSON.stringify(slots))}]},team:0,builtin:false};mRender();
    document.querySelector('#massTplName')?.scrollIntoView({block:'center'});
  });
}
function massTemplateStart(id,fromCurrent){
  mRun(async()=>{
    let config,name='',tid=null,builtin=false;
    if(fromCurrent){
      const ids=teamIds();config={teams:ids.map(t=>({id:t,slots:massDetail.rows.filter(r=>r.team===t).map(r=>({equipment:r.equipment,role:r.role}))}))};
    }else if(id){const t=await mApi('mass/template?id='+encodeURIComponent(id));config=t.config;name=t.builtin?'':t.name;tid=t.builtin?null:t.id;builtin=t.builtin}
    else{const t=await mApi('mass/template?id='+encodeURIComponent(massData.defaultTemplateId||'builtin'));config={teams:[t.config.teams[0]]}}
    massTemplateDraft={id:tid,name,config:{teams:JSON.parse(JSON.stringify(config.teams))},team:0,builtin};mRender();
    document.querySelector('#massTplName')?.scrollIntoView({block:'center'});
  });
}
function massAddDraftTeam(){
 const teams=massTemplateDraft.config.teams;if(teams.length>=20)return;
 let id='team-'+(teams.length+1);while(teams.some(t=>t.id===id))id+='-new';
 teams.push({id,slots:JSON.parse(JSON.stringify(teams[teams.length-1].slots))});mRender();
}

// 拖动已报名成员的 ID，放到空位上：从原位置挪到新位置（只允许放到空位，已有人的位置不接收）。
// 拖武器：放到另一个位置的武器上，两个位置整行对调——武器和位置上的人一起换（指挥锁定的位置、Looter 不能拖）。
let massDragKey='',massDragAid='',massDragPool='',massDragEquip='';
function massSlotLabel(key){return massDetail?massSlotLabelOf(massDetail,key):key}
function massBindDrag(){
 if(!massDetail)return;
 const nodes=document.querySelectorAll('.mass-row-member');
 nodes.forEach(b=>{b.draggable=false;for(const key of ['ondragstart','ondragend','ondragover','ondragenter','ondragleave','ondrop'])b[key]=null});
 document.querySelectorAll('.mass-row-equipment[data-mass-equip]').forEach(b=>{b.draggable=false;for(const key of ['ondragstart','ondragend','ondragover','ondragenter','ondragleave','ondrop'])b[key]=null});
 document.querySelectorAll('[data-aid]').forEach(card=>{
  const aid=card.dataset.aid,detail=massDetails[aid];if(!detail||detail.activity.sealed)return;
  card.querySelectorAll('.mass-row-member:not(.is-empty):not(.is-locked)').forEach(b=>{
   b.draggable=true;b.ondragstart=e=>{massFocus(b);massDragAid=aid;massDragKey=b.dataset.massMember;e.dataTransfer.setData('text/plain',massDragKey);e.dataTransfer.effectAllowed='move';b.classList.add('is-dragging');document.body.classList.add('mass-dragging')};
   b.ondragend=()=>{massDragKey='';massDragAid='';b.classList.remove('is-dragging');document.body.classList.remove('mass-dragging');document.querySelectorAll('.drop-ready').forEach(x=>x.classList.remove('drop-ready'))};
  });
  card.querySelectorAll('.mass-row-member.is-empty:not(.is-locked)').forEach(b=>{
   const allowed=()=>(!!massDragKey||!!massDragPool)&&massDragAid===aid;
   b.ondragover=e=>{if(allowed()){e.preventDefault();e.dataTransfer.dropEffect='move'}};
   b.ondragenter=e=>{if(allowed()){e.preventDefault();b.classList.add('drop-ready')}};
   b.ondragleave=()=>b.classList.remove('drop-ready');
   b.ondrop=e=>{e.preventDefault();b.classList.remove('drop-ready');if(!allowed())return;const pooled=massDragPool,from=massDragKey,to=b.dataset.massMember;massDragKey='';massDragPool='';massDragAid='';document.body.classList.remove('mass-dragging');
    if(pooled){massFocus(b);mRun(async()=>{await massApi('mass/pool',{id:aid,action:'fill',name:pooled,key:to,operator:massOperator()});await massRefreshPositions(aid,`已把 ${pooled} 补进 ${massSlotLabel(to)}。`)});return}
    if(!from||from===to)return;massFocus(b);const who=massDetail.rows.find(r=>r.key===from)?.member||'';mRun(async()=>{await massApi('mass/move',{id:aid,from,to,operator:massOperator()});await massRefreshPositions(aid,`已把 ${who} 调到 ${massSlotLabel(to)}。`)})};
  });
  card.querySelectorAll('.mass-board-row:not(.is-locked) .mass-row-equipment[data-mass-equip]:not([disabled])').forEach(b=>{
   b.draggable=true;
   b.ondragstart=e=>{massFocus(b);massDragAid=aid;massDragEquip=b.dataset.massEquip;massDragKey='';massDragPool='';e.dataTransfer.setData('text/plain',massDragEquip);e.dataTransfer.effectAllowed='move';b.classList.add('is-dragging');document.body.classList.add('mass-dragging','mass-dragging-equip')};
   b.ondragend=()=>{massDragEquip='';massDragAid='';b.classList.remove('is-dragging');document.body.classList.remove('mass-dragging','mass-dragging-equip');document.querySelectorAll('.drop-ready').forEach(x=>x.classList.remove('drop-ready'))};
   const allowed=()=>!!massDragEquip&&massDragAid===aid&&massDragEquip!==b.dataset.massEquip;
   b.ondragover=e=>{if(allowed()){e.preventDefault();e.dataTransfer.dropEffect='move'}};
   b.ondragenter=e=>{if(allowed()){e.preventDefault();b.classList.add('drop-ready')}};
   b.ondragleave=()=>b.classList.remove('drop-ready');
   b.ondrop=e=>{e.preventDefault();b.classList.remove('drop-ready');if(!allowed())return;const from=massDragEquip,to=b.dataset.massEquip;massDragEquip='';massDragAid='';document.body.classList.remove('mass-dragging','mass-dragging-equip');massFocus(b);
    mRun(async()=>{await massApi('mass/swap',{id:aid,a:from,b:to,operator:massOperator()});await massRefreshPositions(aid,`已把 ${massSlotLabel(from)} 和 ${massSlotLabel(to)} 整行对调（武器和人一起换）。`)})};
  });
  // 备选池里的人也可以拖回队伍的空位（带着标签上场）
  card.querySelectorAll('.mass-pool-card').forEach(c=>{
   c.draggable=true;
   c.ondragstart=e=>{massDragPool=c.dataset.poolName;massDragKey='';massDragAid=aid;e.dataTransfer.setData('text/plain',massDragPool);e.dataTransfer.effectAllowed='move';c.classList.add('is-dragging');document.body.classList.add('mass-dragging')};
   c.ondragend=()=>{massDragPool='';massDragAid='';c.classList.remove('is-dragging');document.body.classList.remove('mass-dragging');document.querySelectorAll('.drop-ready').forEach(x=>x.classList.remove('drop-ready'))};
  });
  // 把 ID 直接拖进备选池（没来的人）：位置腾出来，ID 进池，标签默认“备选”
  card.querySelectorAll('.mass-pool').forEach(pool=>{
   const allowed=()=>!!massDragKey&&!massDragPool&&massDragAid===aid;
   pool.ondragover=e=>{if(allowed()){e.preventDefault();e.dataTransfer.dropEffect='move';pool.classList.add('drop-ready')}};
   pool.ondragleave=e=>{if(!pool.contains(e.relatedTarget))pool.classList.remove('drop-ready')};
   pool.ondrop=e=>{e.preventDefault();pool.classList.remove('drop-ready');if(!allowed())return;const from=massDragKey;massDragKey='';massDragAid='';document.body.classList.remove('mass-dragging');if(!from)return;const who=detail.rows.find(r=>r.key===from)?.member||'';mRun(async()=>{await mApi('mass/bench',{id:aid,key:from,tag:'standby',operator:massOperator()});await massRefreshPositions(aid,`已把 ${who} 移到备选池。`)})};
  });
 });
}
// 指挥：设置或更换（选成员 + 队 + 位置），或取消锁定。
function massCommanderModal(){
  const d=massDetail,ids=teamIds(),cur=d.commander,curRow=cur?d.rows.find(r=>r.key===cur.slot):null;
  const teamOf=cur?ids.indexOf(curRow?.team)+1:1,posOf=cur?(curRow?.index||0)+1:1;
  mModal(`<h2>${cur?'更换指挥':'设置指挥'}</h2><p class="sub">指挥会直接占住所选位置并锁定：成员报名、后台调整和拖动都动不了它。选的位置如果已有别人，需要先清空。</p><form id="massCmdForm"><label class="field">指挥（成员ID）<input name="name" list="massRoster" autocomplete="off" maxlength="40" required value="${esc(cur?.name||'')}" placeholder="选择或输入成员ID"></label><datalist id="massRoster">${(massCatalog?.members||[]).map(m=>`<option value="${esc(m.name)}"></option>`).join('')}</datalist><label class="field">位置<span class="mass-cmd-slot"><select name="team">${ids.map((id,i)=>`<option value="${esc(id)}" ${i+1===teamOf?'selected':''}>${i+1} 队</option>`).join('')}</select><select name="pos">${Array.from({length:20},(_,i)=>`<option value="${i}" ${i+1===posOf?'selected':''}>第 ${i+1} 位</option>`).join('')}</select></span></label><div class="actions"><button type="button" data-close>取消</button><button class="primary">锁定指挥</button></div></form>`);
  $('#massCmdForm').onsubmit=e=>{e.preventDefault();const v=Object.fromEntries(new FormData(e.target));mRun(async()=>{await mApi('mass/commander',{id:massActive,name:v.name,slot:`${v.team}:${v.pos}`,operator:massOperator()});$('#dialog').close();await massReload('指挥已锁定。')})};
}
// 已经发布了一场之后，当晚再加开第二场：沿用这一场的配装、地点和指挥，另起一张空名单，前台自动并成一张卡。
function massAddSlotModal(){
  const d=massDetail,a=d.activity,ids=teamIds(),first=String(a.start).slice(11,16),hh=Math.min(23,Number(first.slice(0,2))+2);
  mModal(`<h2>同晚加开第二场</h2><p class="sub">「${esc(a.name)}」开组 ${esc(first)}。第二场会沿用它的队伍配装和集合地点${d.commander?`，指挥默认也是「${esc(d.commander.name)}」`:''}，名单是全新的；成员站会把两场并成一张卡片，报名时可选第一场、第二场或同时报名。</p><form id="massAddSlotForm"><label class="field">第二场开组时间（${esc(String(a.start).slice(5,10))}，24 小时制）${massTimeHtml('s',`${String(hh).padStart(2,'0')}:${first.slice(3,5)}`)}</label><label class="mass-second-check"><input type="checkbox" name="diff" value="1"> 第二场使用不同的指挥</label><div class="mass-cmd-slot2"><input name="cmd" list="massRoster" autocomplete="off" maxlength="40" placeholder="第二场指挥ID（勾选上面才生效）"><select name="cmdTeam">${ids.map((id,i)=>`<option value="${i+1}">${i+1} 队</option>`).join('')}</select><select name="cmdPos">${Array.from({length:20},(_,i)=>`<option value="${i+1}">第 ${i+1} 位</option>`).join('')}</select></div><datalist id="massRoster">${(massCatalog?.members||[]).map(m=>`<option value="${esc(m.name)}"></option>`).join('')}</datalist><div class="actions"><button type="button" data-close>取消</button><button class="primary">加开第二场</button></div></form>`);
  $('#massAddSlotForm').onsubmit=e=>{e.preventDefault();const v=Object.fromEntries(new FormData(e.target)),aid=a.id;mRun(async()=>{await mApi('mass/add-slot',{id:aid,time:`${v.sHour}:${v.sMin}`,differentCommander:!!v.diff,commander:(v.cmd||'').trim(),commanderSlot:v.diff&&(v.cmd||'').trim()?`${Number(v.cmdTeam)||1}:${Number(v.cmdPos)||1}`:'',operator:massOperator()});$('#dialog').close();massActive=aid;await massReload('已加开第二场（名单独立），前台会并成一张卡片。')})};
}
function massBind(){
  document.querySelectorAll('[data-mass-cmd]').forEach(b=>b.addEventListener('click',()=>{massFocus(b);massCommanderModal()}));
  document.querySelectorAll('[data-mass-cmd-clear]').forEach(b=>b.addEventListener('click',()=>{massFocus(b);const c=massDetail.commander;mModal(`<h2>取消指挥「${esc(c.name)}」？</h2><p class="sub">只解除锁定，「${esc(c.name)}」仍留在 ${esc(massSlotLabel(c.slot))}；也可以同时把他从位置上移走。</p><div class="actions"><button data-close>取消</button><button id="massCmdKeep" class="primary">只解除锁定</button><button id="massCmdRemove" class="danger">解除并清空位置</button></div>`);const go=remove=>mRun(async()=>{await mApi('mass/commander-clear',{id:massActive,remove,operator:massOperator()});$('#dialog').close();await massReload('已取消指挥。')});$('#massCmdKeep').onclick=()=>go(false);$('#massCmdRemove').onclick=()=>go(true)}));
  massBindSeals();
  $('[data-mass-publish]')?.addEventListener('click',()=>mRun(massPublishModal));
  document.querySelectorAll('[data-mass-apply-template]').forEach(b=>b.onclick=()=>mRun(()=>massApplyTemplate(b.dataset.massApplyTemplate)));
  document.querySelectorAll('[data-mass-open]').forEach(b=>b.onclick=()=>mRun(async()=>{massActive=b.dataset.massOpen;massTeam='';await loadMass()}));
  document.querySelectorAll('[data-mass-team]').forEach(b=>b.onclick=()=>{massTeam=b.dataset.massTeam;mRender()});
  document.querySelectorAll('.massInfoForm').forEach(form=>{massBindWeekday(form);form.addEventListener('submit',e=>{e.preventDefault();massFocus(form);const v=Object.fromEntries(new FormData(form));
    mRun(async()=>{const body={id:massActive,operator:massOperator(),location:v.location,name:v.name,gatherMinutes:v.gather===''||v.gather==null?undefined:Number(v.gather),start:`${v.startDate}T${v.startHour}:${v.startMin}`};await mApi('mass/update',body);await massReload('活动信息已保存。')})})});
  document.querySelectorAll('[data-mass-done]').forEach(btn=>btn.addEventListener('click',e=>{
  massFocus(btn);const done=btn.dataset.massDone==='1',a=massDetail.activity;
  const fm=n=>(Math.round(Number(n||0))/1000000).toLocaleString('zh-CN',{maximumFractionDigits:3})+'m';
  const summary=r=>{if(!r)return '';if(r.error)return ' '+r.error;if(r.legacy)return ' 这场之前已按旧规则发过出勤奖励，不再重复发放。';if(!r.enabled)return ' 出勤奖励未启用，没有发放。';if(r.mode==='ticket')return ' 已按名单发抽奖券。';
    const parts=[];if(r.paid)parts.push(`发放 ${r.paid} 人共 ${fm(r.pay_total)}`);if(r.penalized)parts.push(`报名未到扣款 ${r.penalized} 人共 ${fm(r.penalty_total)}`);if(r.adjusted)parts.push(`调整 ${r.adjusted} 人`);return parts.length?' 出勤奖励：'+parts.join('，')+'。':' 出勤奖励：没有需要新发或扣的。'};
  const run=()=>mRun(async()=>{const r=await mApi('mass/done',{id:massActive,done,operator:massOperator()});$('#dialog').open&&$('#dialog').close();await massReload(done?'已组队完成，成员不能再修改。'+summary(r.attendance_reward):'已重新开放，成员可以继续报名。')});
  if(!done)return run();
  mModal(`<h2>「${esc(a.name)}」组队完成？</h2><p class="sub">当前 ${a.filled||0} 人报名。确认后成员不能再报名、换位置或取消，后台名单也变为只读；之后可以点“重新开放”恢复。</p><div id="massSettlePreview" class="mass-settle-preview"><p class="note">正在计算这场的出勤奖励…</p></div><div class="actions"><button data-close>取消</button><button class="primary" id="massConfirmDone">确认组队完成</button></div>`);
  $('#massConfirmDone').onclick=run;
  const roleName={tank:'坦克',healer:'奶妈',support:'辅助',battle_mount:'战坐',dps:'输出',looter:'Looter'};
  mApi('mass/settle-preview?id='+encodeURIComponent(massActive)).then(p=>{const box=$('#massSettlePreview');if(!box)return;
    if(p.legacy){box.innerHTML='<p class="note">这场之前已按旧规则（每人每场）发过出勤奖励，这次不再重复发放。</p>';return}
    if(!p.enabled){box.innerHTML='<p class="note">出勤奖励未启用：组队完成不会发放或扣款。</p>';return}
    if(p.mode==='ticket'){box.innerHTML='<p class="note">出勤奖励是“抽奖券”模式：名单里该发的人每人 1 张券，不扣款。</p>';return}
    const pays=(p.details||[]).filter(x=>x.amount>0),cuts=(p.details||[]).filter(x=>x.amount<0);
    const li=x=>`<li><b>${esc(x.name)}</b><span>${esc(roleName[x.role]||x.role||'备选池')}${x.weapon?' · '+esc(massEquipName(x.weapon)):''}</span><em class="${x.amount<0?'negative':'positive'}">${x.amount>0?'+':''}${fm(x.amount)}</em></li>`;
    box.innerHTML=`<p class="note"><b>确认后会按这场的组队名单结算出勤奖励：</b>发放 <b>${pays.length} 人共 ${fm(pays.reduce((s,x)=>s+x.amount,0))}</b>；报名了没来（标“填表未来”）扣款 <b>${cuts.length} 人共 ${fm(-cuts.reduce((s,x)=>s+x.amount,0))}</b>。输出不发；标“不填表自己来了”和迟到的人不发。${(p.skipped||[]).length?'<br>名册里找不到、不会结算：'+p.skipped.map(esc).join('、'):''}${p.already?`<br>已经结算过、不变的 ${p.already} 人不会重复发。`:''}</p>${pays.length||cuts.length?`<details><summary>明细（${pays.length+cuts.length} 人）</summary><ul class="mass-settle-list">${[...cuts,...pays].map(li).join('')}</ul></details>`:''}`})
   .catch(()=>{const box=$('#massSettlePreview');if(box)box.innerHTML='<p class="note">出勤奖励预览读不到；确认后仍会按名单结算。</p>'});
 }));
 document.querySelectorAll('[data-mass-default]').forEach(btn=>btn.addEventListener('click',()=>{massFocus(btn);mRun(async()=>{await mApi('mass/update',{id:massActive,default:true,operator:massOperator()});await massReload('已设为当前活动。')})}));
  document.querySelectorAll('[data-mass-delete]').forEach(btn=>btn.addEventListener('click',()=>{
    massFocus(btn);const a=massDetail.activity,risky=a.filled>0||a.sealed;
    const warn=risky?`<div class="mass-delete-warn"><b>这场${a.filled?`已有 ${a.filled} 人报名`:''}${a.filled&&a.sealed?'，并且':''}${a.sealed?'已封存':''}。</b>删除后整场活动${a.filled?'、报名名单':''}${a.sealed?'和封存状态':''}都会消失，页面上不能撤销（系统会自动保留删除前的一份备份，需要时可由技术人员恢复）。</div><label class="mass-delete-confirm"><input type="checkbox" id="massDeleteSure"> 我确认要删除这场 MASS</label>`:'<p class="sub">这场没有人报名，删除后不能在页面上撤销。</p>';
    mModal(`<h2>删除「${esc(a.name)}」？</h2>${warn}<div class="actions"><button data-close>取消</button><button class="danger" id="massConfirmDelete" ${risky?'disabled':''}>确认删除</button></div>`);
    if(risky)$('#massDeleteSure').onchange=e=>{$('#massConfirmDelete').disabled=!e.target.checked};
    $('#massConfirmDelete').onclick=()=>mRun(async()=>{await mApi('mass/delete',{id:massActive,force:risky,operator:massOperator()});$('#dialog').close();await massReload('活动已删除。')});
  }));
  document.querySelectorAll('[data-mass-equip]').forEach(b=>b.onclick=()=>{massFocus(b);const aid=massActive;massEquipModal((equipment,role,alts)=>mRun(async()=>{await mApi('mass/equipment',{id:aid,key:b.dataset.massEquip,equipment,role,alts:alts||[],operator:massOperator()});await massRefreshPositions(aid)}),b,(r=>({ids:[r?.equipment,...(r?.alts||[])]}))(massDetails[aid]?.rows.find(x=>x.key===b.dataset.massEquip)))});
  document.querySelectorAll('[data-mass-member]').forEach(b=>b.onclick=()=>{massFocus(b);massMemberModal(b.dataset.massMember,b)});
  document.querySelectorAll('[data-mass-add-slot]').forEach(b=>b.addEventListener('click',()=>{massFocus(b);massAddSlotModal()}));
  document.querySelectorAll('[data-mass-joined]').forEach(b=>b.onclick=()=>massToggleJoined(b));
  document.querySelectorAll('[data-aid]').forEach(c=>{if(c.querySelector('.mass-pool'))massBindPool(c)});
  massBindDrag();
  $('[data-mass-tpl-new]')?.addEventListener('click',()=>massTemplateStart(null,false));
  $('[data-mass-tpl-current]')?.addEventListener('click',()=>massTemplateStart(null,true));
  document.querySelectorAll('[data-mass-tpl]').forEach(b=>b.onclick=()=>massTemplateStart(b.dataset.massTpl,false));
  $('[data-mass-bombtpl-new]')?.addEventListener('click',()=>massBombTemplateStart(null));
  document.querySelectorAll('[data-mass-bombtpl]').forEach(b=>b.onclick=()=>massBombTemplateStart(b.dataset.massBombtpl));
  document.querySelectorAll('[data-mass-tpl-del]').forEach(b=>b.onclick=()=>{const t=massData.templates.find(t=>t.id===b.dataset.massTplDel)||(massData.bombTemplates||[]).find(t=>t.id===b.dataset.massTplDel);mModal(`<h2>删除模板「${esc(t.name)}」？</h2><p class="sub">已发布的活动不受影响。</p><div class="actions"><button data-close>取消</button><button class="danger" id="massConfirmTplDel">确认删除</button></div>`);$('#massConfirmTplDel').onclick=()=>mRun(async()=>{await mApi('mass/template-delete',{id:t.id,operator:massOperator()});$('#dialog').close();await massReload('模板已删除。')})});
  const d=massTemplateDraft;
  if(d){
    $('#massTplName')?.addEventListener('input',e=>{d.name=e.target.value});
    $('[data-mass-tpl-add]')?.addEventListener('click',massAddDraftTeam);
    $('#massTplSize')?.addEventListener('change',e=>{const slots=d.config.teams[0].slots,n=Math.max(1,Math.min(100,Math.round(Number(e.target.value))||slots.length));while(slots.length<n)slots.push(JSON.parse(JSON.stringify(slots[slots.length-1])));slots.length=n;mRender()});
    document.querySelectorAll('[data-mass-tpl-remove]').forEach(b=>b.onclick=()=>{if(d.config.teams.length>1){d.config.teams.splice(Number(b.dataset.massTplRemove),1);mRender()}});
    document.querySelectorAll('[data-mass-tpl-slot]').forEach(b=>b.onclick=()=>{const [ti,si]=b.dataset.massTplSlot.split(':').map(Number),cur=d.config.teams[ti].slots[si];massEquipModal((equipment,role,alts)=>{d.config.teams[ti].slots[si]={equipment,role,...(alts&&alts.length?{alts}:{})};mRender()},b,{ids:[cur.equipment,...(cur.alts||[])]})});
    $('[data-mass-tpl-cancel]')?.addEventListener('click',()=>{massTemplateDraft=null;mRender()});
    $('[data-mass-tpl-save]')?.addEventListener('click',()=>mRun(async()=>{
      if(d.kind==='bomb'){await mApi('mass/bomb',{action:'save-template',template:d.id||'',name:d.name,slots:d.config.teams[0].slots,operator:massOperator()});massTemplateDraft=null;await massReload('炸弹队模板已保存。');return}
      await mApi('mass/template-save',{id:d.id,name:d.name,config:d.config,operator:massOperator()});massTemplateDraft=null;await massReload('模板已保存。')}));
  }
}

// Read-only roster polling: patch board nodes, never rebuild forms, popovers or #view.
function massMorph(target,source){
 if(target.nodeType!==source.nodeType||target.nodeName!==source.nodeName){target.replaceWith(source.cloneNode(true));return}
 if(target.nodeType===Node.TEXT_NODE){if(target.nodeValue!==source.nodeValue)target.nodeValue=source.nodeValue;return}
 if(target.nodeType!==Node.ELEMENT_NODE)return;
 for(const a of [...target.attributes])if(!source.hasAttribute(a.name))target.removeAttribute(a.name);
 for(const a of source.attributes)if(target.getAttribute(a.name)!==a.value)target.setAttribute(a.name,a.value);
 for(let i=0;i<source.childNodes.length;i++){const node=target.childNodes[i];if(node)massMorph(node,source.childNodes[i]);else target.append(source.childNodes[i].cloneNode(true))}
 while(target.childNodes.length>source.childNodes.length)target.lastChild.remove();
}
// A joined check saves locally: never dim or disable the whole #view.
async function massToggleJoined(button){
 massFocus(button);
 const aid=massActive,key=button.dataset.massJoined,pending=aid+':'+key;
 if(massJoinedPending.has(pending))return;
 const on=button.getAttribute('aria-pressed')!=='true';
 massJoinedPending.add(pending);massLiveEpoch++;
 // 先在本页变过来，再提交；没存上就还原并提示。连续点很多人时，全部存完只核对一次名单
 const row=massDetails[aid]?.rows.find(r=>r.key===key),member=row?.member,old=row?.joined;
 const show=v=>{const d=massDetails[aid],r=d?.rows.find(x=>x.key===key),card=button.closest('[data-aid]');if(!r||r.member!==member)return;r.joined=v;if(card?.isConnected)massPatchBoard(card,d)};
 show(on);
 try{await mApi('mass/joined',{id:aid,key,joined:on,operator:massOperator()})}
 catch(error){show(old);mNotice(`${member||'这个位置'} 的进队没有存上：${error.message}`,true)}
 finally{massJoinedPending.delete(pending);massJoinedAids.add(aid);massJoinedSync()}
}
const massJoinedAids=new Set();
function massJoinedSync(){
 clearTimeout(massJoinedSync.timer);
 massJoinedSync.timer=setTimeout(async()=>{
  if(massJoinedPending.size)return;
  const ids=[...massJoinedAids];massJoinedAids.clear();
  for(const id of ids)try{await massRefreshPositions(id)}catch{}
 },500);
}
function massBindLiveBoard(card){
 card.querySelectorAll('[data-mass-member]').forEach(b=>b.onclick=()=>{massFocus(b);massMemberModal(b.dataset.massMember,b)});
 card.querySelectorAll('[data-mass-equip]').forEach(b=>b.onclick=()=>{massFocus(b);const aid=massActive;massEquipModal((equipment,role,alts)=>mRun(async()=>{await mApi('mass/equipment',{id:aid,key:b.dataset.massEquip,equipment,role,alts:alts||[],operator:massOperator()});await massRefreshPositions(aid)}),b,(r=>({ids:[r?.equipment,...(r?.alts||[])]}))(massDetails[aid]?.rows.find(x=>x.key===b.dataset.massEquip)))});
 card.querySelectorAll('[data-mass-joined]').forEach(b=>b.onclick=()=>massToggleJoined(b));
 massBindPool(card);
}
function massPatchBoard(card,detail){
 const template=document.createElement('template');template.innerHTML=massTeamBoard(detail);
 for(const selector of ['.mass-board-heading','.mass-board-scroll','.mass-board-special','.mass-pool-cards']){
  const before=card.querySelector(selector),after=template.content.querySelector(selector);
  if(before&&after&&before.innerHTML!==after.innerHTML)massMorph(before,after);
 }
 const count=card.querySelector('.mass-slot-card-count');if(count)count.innerHTML=massCount(detail.activity);
 massBindLiveBoard(card);
}
function massPatchActivityCounts(details){
 for(const d of details)document.querySelectorAll('[data-mass-open]').forEach(b=>{if(b.dataset.massOpen!==d.activity.id)return;const count=b.querySelector('.mass-slot-count');if(count)count.innerHTML=`已排 <b>${d.activity.filled}</b>/${d.activity.total}`;const footer=b.querySelector('.mass-activity-footer>span:last-child');if(footer)footer.innerHTML=`已排 <b>${d.activity.filled}</b> / ${d.activity.total}`});
}
async function massRefreshPositions(aid,message){
 const epoch=++massLiveEpoch;
 const [detail,overview]=await Promise.all([mApi('mass/activity?id='+encodeURIComponent(aid)),mApi('mass')]);
 if(epoch!==massLiveEpoch)return;
 const card=[...document.querySelectorAll('[data-aid]')].find(c=>c.dataset.aid===aid&&c.querySelector('.mass-team-board'));
 if(massRoute()&&card){
  massData=overview;massDetails[aid]=detail;if(massActive===aid)massDetail=detail;
  massPatchBoard(card,detail);massBindDrag();massPatchActivityCounts([detail]);massPickerRefresh?.();
  card.querySelectorAll('[data-mass-live-status]').forEach(s=>s.textContent='实时同步');
 }
 if(message)mNotice(message);
}
async function massPollLive(){
 if(massJoinedPending.size||massLiveBusy||!massRoute()||document.hidden||document.body.classList.contains('mass-dragging')||$('#view')?.getAttribute('aria-busy')==='true'||!massData)return;
 const cards=[...document.querySelectorAll('[data-aid]')].filter(c=>c.querySelector('.mass-team-board'));if(!cards.length)return;
 const epoch=massLiveEpoch;massLiveBusy=true;
 try{
  const overview=await mApi('mass');
  if(epoch!==massLiveEpoch||!massRoute()||$('#view')?.getAttribute('aria-busy')==='true')return;
  if(overview.revision===massData.revision&&cards.every(c=>massDetails[c.dataset.aid]?.revision===overview.revision)){document.querySelectorAll('[data-mass-live-status]').forEach(s=>{s.textContent='实时同步';s.title='报名变化约1–2秒更新，不刷新整页'});return;}
  const details=await Promise.all(cards.map(c=>mApi('mass/activity?id='+encodeURIComponent(c.dataset.aid))));
  if(epoch!==massLiveEpoch||!massRoute()||$('#view')?.getAttribute('aria-busy')==='true'||document.body.classList.contains('mass-dragging')||cards.some(c=>!c.isConnected))return;
  // A configuration/seal change is deferred while a picker is open; ordinary signups are always patched.
  if(massPickerRefresh&&details.some(d=>{const old=massDetails[d.activity.id];return JSON.stringify(old?.rows.map(r=>[r.key,r.equipment,r.role,r.locked]))!==JSON.stringify(d.rows.map(r=>[r.key,r.equipment,r.role,r.locked]))||old?.activity.sealed!==d.activity.sealed}))return;
  massData=overview;
  for(const detail of details){massDetails[detail.activity.id]=detail;if(massActive===detail.activity.id)massDetail=detail;massPatchBoard(cards.find(c=>c.dataset.aid===detail.activity.id),detail)}
  massBindDrag();massPickerRefresh?.();
  massPatchActivityCounts(details);
  document.querySelectorAll('[data-mass-live-status]').forEach(s=>{s.textContent='实时同步';s.title='报名变化约1–2秒更新，不刷新整页'});
 }catch{document.querySelectorAll('[data-mass-live-status]').forEach(s=>{s.textContent='同步暂缓';s.title='连接恢复后自动重试'})}
 finally{massLiveBusy=false}
}
setInterval(massPollLive,1500);
window.addEventListener('focus',massPollLive);
document.addEventListener('visibilitychange',()=>{if(!document.hidden)massPollLive()});

function massBindSeals(){
  document.querySelectorAll('[data-seal]').forEach(b=>b.onclick=()=>massSealModal(b.dataset.seal));
  document.querySelectorAll('[data-seal-today]').forEach(b=>b.onclick=()=>{const day=b.dataset.sealToday;massSealModal('day:'+day,(massSeals?.candidates||[]).find(x=>x.id==='day:'+day)||{kind:'day',key:day,id:'day:'+day,title:day,sealed:false})});   document.querySelectorAll('[data-seal-today-more]').forEach(b=>b.onclick=()=>{const d=document.querySelector('.mass-archive-tools');if(d){d.open=true;d.scrollIntoView({behavior:'smooth',block:'start'})}});   document.querySelectorAll('[data-seal-custom]').forEach(b=>b.onclick=()=>{const day=$('#massSealCustomDay')?.value;if(!day){mNotice('请先选择日期。',true);return}massSealModal('day:'+day,{kind:'day',key:day,id:'day:'+day,title:day,sealed:false})});
  document.querySelectorAll('[data-unseal]').forEach(b=>b.onclick=()=>{const c=massSeals.candidates.find(x=>x.id===b.dataset.unseal);mModal(`<h2>撤销封存「${esc(c.title)}」？</h2><p class="sub">成员将不再在“MASS记录”看到这一条。之后可以重新封存。</p><div class="actions"><button data-close>取消</button><button class="danger" id="massUnsealConfirm">撤销封存</button></div>`);$('#massUnsealConfirm').onclick=()=>mRun(async()=>{await mApi('mass/unseal',{id:c.id,operator:massOperator()});$('#dialog').close();await massReload('已撤销封存。')})});

}

let massSealPolling=false;
async function massPollSeals(){
 if(massSealPolling||!massRoute()||document.hidden||$('#dialog')?.open||$('#view')?.getAttribute('aria-busy')==='true')return;
 massSealPolling=true;
 try{
  const next=await mApi('mass/seals');
  if(!massRoute()||$('#dialog')?.open)return;
  massSeals=next;
  const bar=$('.mass-seal-bar');if(bar){const t=document.createElement('template');t.innerHTML=massSealBar();massMorph(bar,t.content.firstElementChild)}
  const panel=$('.mass-archive-tools .panel');
  if(panel&&!panel.contains(document.activeElement)){
   const date=$('#massSealCustomDay')?.value||'',t=document.createElement('template');t.innerHTML=massSealPanel();
   massMorph(panel,t.content.firstElementChild);if($('#massSealCustomDay'))$('#massSealCustomDay').value=date;
  }
  massBindSeals();
 }catch{}finally{massSealPolling=false}
}
setInterval(massPollSeals,10000);

// ---- 炸弹队：挂在这场 MASS 下的特殊队伍（队名、队长、人数不限、名单、锁定名单）。同晚两场一起改，报名各场独立。 ----
const massBombOf=(d,id)=>(d?.bombs||[]).find(b=>b.id===id);
function massBombBoard(d,bomb,row){
 // 一支炸弹队超过 20 人时，每 20 人显示成一个小队（1队、2队…）；队名、队长、名单仍是同一支。位置编号保持全队连续。
 const rows=d.rows.filter(r=>r.team===bomb.id),filled=rows.filter(r=>r.member).length,sealed=d.activity.sealed,parts=Math.max(1,Math.ceil(rows.length/20));
 const footer=`<footer class="mass-bomb-bar"><span class="mass-bomb-state ${bomb.locked?'on':''}">${bomb.locked?'名单已锁定':'仅名单报名'}</span><span class="mass-bomb-count">名单 ${bomb.roster.length} 人</span>${sealed?'':`<span class="mass-bomb-actions"><button type="button" class="small" data-bomb-roster="${esc(bomb.id)}">名单</button><button type="button" class="small ${bomb.locked?'':'mass-bomb-lock'}" data-bomb-lock="${esc(bomb.id)}">${bomb.locked?'解锁':'锁定名单'}</button><button type="button" class="small" data-bomb-edit="${esc(bomb.id)}">设置</button></span>`}</footer>`;
 return Array.from({length:parts},(_,p)=>{const part=rows.slice(p*20,p*20+20),pf=part.filter(r=>r.member).length,joined=part.filter(r=>r.joined).length;
  return `<section class="mass-board-team mass-bomb-team ${bomb.locked?'is-roster-locked':''} ${p?'is-bomb-part':''}" data-bomb="${esc(bomb.id)}"><header><strong title="${esc(bomb.name)}">炸弹队 · ${esc(bomb.name)}${parts>1?` · ${p+1}队`:''}</strong><span>${parts>1?`${pf} / ${part.length}`:`${filled} / ${bomb.size}`}${joined?` · 进队 <b>${joined}</b>`:''}</span></header><div>${part.map(row).join('')}</div>${p===parts-1?footer:''}</section>`}).join('');
}
function massAsk(title,text,ok,danger=false){return new Promise(resolve=>{let done=false;const fin=v=>{if(!done){done=true;resolve(v)}};
 mModal(`<h2>${esc(title)}</h2><p class="sub">${esc(text)}</p><div class="actions"><button data-close>取消</button><button class="${danger?'danger':'primary'}" id="massAskYes">${esc(ok)}</button></div>`);
 $('#massAskYes').onclick=()=>{fin(true);$('#dialog').close()};$('#dialog').addEventListener('close',()=>fin(false),{once:true})})}
// 往已锁定名单的炸弹队里放名单外的人：先问一句，确认后服务器顺手把他加进名单再放。
async function massApi(path,body){
 try{return await mApi(path,body)}catch(error){
  const m=/^(.+) 不在炸弹队「(.*)」的名单里。$/.exec(error.message||'');if(!m)throw error;
  if(!await massAsk(`${m[1]} 不在「${m[2]}」的名单里`,`这支炸弹队已锁定名单，只收名单里的人。要把 ${m[1]} 加进名单并放进来吗？`,'加入名单并放进来'))return null;
  return mApi(path,{...body,addRoster:true});
 }
}
const massRosterList=()=>`<datalist id="massBombRoster">${(massCatalog?.members||[]).map(m=>`<option value="${esc(m.name)}"></option>`).join('')}</datalist>`;
async function massBombAddModal(){
 const d=massDetail,aid=massActive;
 try{massCatalog=await mApi('mass/catalog')}catch{}      // 常驻炸弹队可能刚在成员页改过
 const squads=massCatalog?.bombTeams||[],tpls=massData.bombTemplates||[];
 mModal(`<h2>加一支炸弹队</h2>${d.activity.group?`<div class="mass-bomb-scope"><label><input type="radio" name="bombScope" value="both" form="massBombForm" checked> <b>两场都加</b><small>第1场、第2场同时加上；队名、队长、名单、锁定两场同步，报名各场独立</small></label><label><input type="radio" name="bombScope" value="one" form="massBombForm"> <b>只加第${d.activity.slot}场</b><small>只在这一场显示</small></label></div>`:''}<p class="sub">仅本场名单内成员可自助报名这支队，名单内成员本场不能自报主团。队长自动进入名单并锁定位置。人数不限，超过 20 人时每 20 人显示成一个小队（40 人 = 1队 + 2队）；Looter 等岗位之后可以逐个改。</p><form id="massBombForm"><label class="field">从常驻炸弹队带入（队名、队长、队员名单）<select name="profile"><option value="">不带入，这场临时新建</option>${squads.map(t=>`<option value="${esc(t.id)}">${esc(t.title)} · ${t.members.length} 人</option>`).join('')}</select></label><div class="gridform"><label class="field">队名（最多 20 字）<input name="name" maxlength="20" placeholder="例如：雷火"></label><label class="field">队长<input name="captain" list="massBombRoster" autocomplete="off" maxlength="40" placeholder="从名册选择，可留空"></label><label class="field">队长位置<select name="captainIndex">${Array.from({length:10},(_,i)=>`<option value="${i}">第 ${i+1} 位</option>`).join('')}</select></label><label class="field">人数（1–100）<input name="size" type="number" min="1" max="100" step="1" value="10"></label><label class="field">配装模板${tpls.length?'':'（还没有，可在“配装模板”里新建）'}<select name="template"><option value="">先用默认岗位，之后逐个改</option>${tpls.map(t=>`<option value="${esc(t.id)}">${esc(t.name)} · ${t.size} 人</option>`).join('')}</select></label></div><label class="mass-second-check"><input type="checkbox" name="lock" value="1"> 同时锁定管理员排人（安排名单外成员须先确认加入名单）</label>${massRosterList()}<div class="actions"><button type="button" data-close>取消</button><button class="primary">加入这场</button></div></form>`);
 const f=$('#massBombForm');
 f.elements.profile.onchange=()=>{const t=squads.find(x=>x.id===f.elements.profile.value);if(t){f.elements.name.value=t.title.slice(0,20);f.elements.captain.value=t.captain||''}};
 const capOpts=()=>{const n=Math.max(1,Math.min(100,Math.round(Number(f.elements.size.value))||10)),cur=Math.min(Number(f.elements.captainIndex.value)||0,n-1);f.elements.captainIndex.innerHTML=Array.from({length:n},(_,i)=>`<option value="${i}" ${i===cur?'selected':''}>第 ${i+1} 位</option>`).join('')};
 f.elements.size.oninput=capOpts;
 f.elements.template.onchange=()=>{const t=tpls.find(x=>x.id===f.elements.template.value);f.elements.size.disabled=!!t;if(t)f.elements.size.value=t.size;capOpts()};
 f.onsubmit=e=>{e.preventDefault();const v=Object.fromEntries(new FormData(f)),t=squads.find(x=>x.id===v.profile);
  mRun(async()=>{await mApi('mass/bomb',{action:'add',id:aid,name:(v.name||'').trim(),captain:(v.captain||'').trim(),captainIndex:Number(v.captainIndex)||0,size:v.template?undefined:Number(v.size)||10,template:v.template||'',profile:v.profile||'',roster:t?t.members:[],lock:!!v.lock,both:v.bombScope!=='one',operator:massOperator()});$('#dialog').close();await massReload(d.activity.group&&v.bombScope!=='one'?'炸弹队已加入同晚两场。':'炸弹队已加入这场 MASS。')})};
}
function massBombEditModal(id){
 const d=massDetail,aid=massActive,b=massBombOf(d,id);if(!b)return;
 const capIndex=b.captainSlot?Number(b.captainSlot.split(':')[1]):0,tpls=massData.bombTemplates||[];
 mModal(`<h2>炸弹队设置 · ${esc(b.name)}</h2><form id="massBombEdit"><div class="gridform"><label class="field">队名（最多 20 字）<input name="name" maxlength="20" required value="${esc(b.name)}"></label><label class="field">队长（清空 = 取消队长，人留在原位）<input name="captain" list="massBombRoster" autocomplete="off" maxlength="40" value="${esc(b.captain)}"></label><label class="field">队长位置<select name="captainIndex">${Array.from({length:b.size},(_,i)=>`<option value="${i}" ${i===capIndex?'selected':''}>第 ${i+1} 位</option>`).join('')}</select></label><label class="field">人数（1–100；减人时去掉的位置要先空出来）<input name="size" type="number" min="1" max="100" step="1" value="${b.size}"></label></div>${massRosterList()}<div class="actions"><button type="button" class="danger" id="massBombRemove">删除这支炸弹队</button><button type="button" data-close>取消</button><button class="primary">保存</button></div></form><h3>岗位模板</h3><div class="mass-bomb-tpl"><select id="massBombTpl" aria-label="炸弹队模板"><option value="">选择炸弹队模板…</option>${tpls.map(t=>`<option value="${esc(t.id)}">${esc(t.name)} · ${t.size} 人</option>`).join('')}</select><button type="button" id="massBombTplApply">套用到这支队</button></div><div class="mass-bomb-tpl"><input id="massBombTplName" maxlength="80" placeholder="模板名称，例如：10人炸弹" aria-label="模板名称"><button type="button" id="massBombTplSave">把这支队的岗位存为模板</button></div><p class="note">炸弹队模板和大团模板分开保存，只存岗位和装备，不存人。</p>`);
 const f=$('#massBombEdit');
 f.onsubmit=e=>{e.preventDefault();const v=Object.fromEntries(new FormData(f)),body={action:'update',id:aid,bomb:id,operator:massOperator()};
  if(v.name.trim()!==b.name)body.name=v.name.trim();
  if(Number(v.size)!==b.size)body.size=Number(v.size);
  if((v.captain||'').trim()!==b.captain||(b.captain&&Number(v.captainIndex)!==capIndex)){body.captain=(v.captain||'').trim();body.captainIndex=Number(v.captainIndex)||0}
  mRun(async()=>{await mApi('mass/bomb',body);$('#dialog').close();await massReload('炸弹队已保存。')})};
 $('#massBombRemove').onclick=()=>mRun(async()=>{
  try{await mApi('mass/bomb',{action:'remove',id:aid,bomb:id,operator:massOperator()})}
  catch(error){if(!/需要确认/.test(error.message))throw error;if(!await massAsk(`删除炸弹队「${b.name}」？`,error.message+' 删除后这些人的报名一起清掉，不会进备选池。','确认删除',true))return;await mApi('mass/bomb',{action:'remove',id:aid,bomb:id,force:true,operator:massOperator()})}
  $('#dialog').close();await massReload('炸弹队已删除。')});
 $('#massBombTplApply').onclick=()=>{const t=$('#massBombTpl').value;if(!t)return;mRun(async()=>{await mApi('mass/bomb',{action:'template',id:aid,bomb:id,template:t,operator:massOperator()});$('#dialog').close();await massReload('已套用炸弹队模板。')})};
 $('#massBombTplSave').onclick=()=>{const name=$('#massBombTplName').value.trim();if(!name){mNotice('请先填模板名称。',true);return}
  const slots=d.rows.filter(r=>r.team===id).map(r=>({equipment:r.equipment,role:r.role,...((r.alts||[]).length?{alts:r.alts}:{})}));
  const same=(massData.bombTemplates||[]).find(t=>t.name.toLowerCase()===name.toLowerCase());
  mRun(async()=>{await mApi('mass/bomb',{action:'save-template',template:same?.id||'',name,slots,operator:massOperator()});$('#dialog').close();await massReload(same?'炸弹队模板已覆盖。':'已存为炸弹队模板。')})};
}
// 名单：加人/删人；locking=true 时是“锁定名单”弹窗（默认带入已报名的人），锁定后管理员排人也要核对名单。
async function massBombRosterModal(id,locking){
 const d=massDetail,aid=massActive,b=massBombOf(d,id);if(!b)return;
 try{massCatalog=await mApi('mass/catalog')}catch{}
 const squads=massCatalog?.bombTeams||[],low=x=>String(x).toLowerCase(),signed=d.rows.filter(r=>r.team===id&&r.member).map(r=>r.member);
 let names=[...b.roster];
 const add=list=>{for(const n of list){const v=String(n||'').trim();if(v&&!names.some(x=>low(x)===low(v)))names.push(v)}};
 if(locking)add(signed);
 const paint=()=>{
  const outsiders=signed.filter(n=>!names.some(x=>low(x)===low(n)));
  $('#massRosterChips').innerHTML=names.length?names.map(n=>`<span class="mass-roster-chip ${low(n)===low(b.captain)?'is-captain':''}">${esc(n)}${low(n)===low(b.captain)?'<em>队长</em>':`<button type="button" data-roster-del="${esc(n)}" aria-label="移出 ${esc(n)}">×</button>`}</span>`).join(''):'<span class="muted">名单是空的。</span>';
  $('#massRosterCount').textContent=`${names.length} 人`;
  const warn=$('#massRosterOut');if(warn)warn.innerHTML=outsiders.length&&(locking||b.locked)?`<b>${outsiders.map(esc).join('、')}</b> 已报名但不在名单里：${locking?'锁定后移到本场备选池（勾选下面一项则保留原位并加入名单）':'保存后移到本场备选池'}。`:'';
  document.querySelectorAll('[data-roster-del]').forEach(x=>x.onclick=()=>{names=names.filter(n=>low(n)!==low(x.dataset.rosterDel));paint()});
 };
 mModal(`<h2>${locking?'锁定名单':'名单'} · ${esc(b.name)}</h2><p class="sub">${locking?'锁定后，管理员安排名单外成员也要先确认加入名单。':b.locked?'名单已锁定：只有名单里的人能报名进这支队。':'仅名单内成员能自助报名这支队，且本场不能自报主团。'}名单可以比岗位多，多出来的就是替补。</p><div class="mass-roster-sources"><button type="button" class="small" id="massRosterSigned" ${signed.length?'':'disabled'}>加入已报名的 ${signed.length} 人</button><select id="massRosterSquad" aria-label="带入常驻炸弹队队员"><option value="">带入常驻炸弹队队员…</option>${squads.map(t=>`<option value="${esc(t.id)}">${esc(t.title)} · ${t.members.length} 人</option>`).join('')}</select><button type="button" class="small" id="massRosterClear">清空（保留队长）</button></div><form id="massRosterAdd" class="mass-roster-add"><input name="name" list="massBombRoster" autocomplete="off" maxlength="40" placeholder="输入游戏ID加人"><button class="small">＋ 加入</button></form>${massRosterList()}<div class="mass-roster-head"><b>名单</b> <span id="massRosterCount"></span></div><div id="massRosterChips" class="mass-roster-chips"></div><p id="massRosterOut" class="mass-roster-warn"></p>${locking?'<label class="mass-second-check"><input type="checkbox" id="massRosterKeep"> 已报名但不在名单里的人：保留原位并加入名单</label>':''}<div class="actions"><button type="button" data-close>取消</button><button class="primary" id="massRosterSave">${locking?'锁定名单':'保存名单'}</button></div>`);
 paint();
 $('#massRosterSigned').onclick=()=>{add(signed);paint()};
 $('#massRosterSquad').onchange=e=>{const t=squads.find(x=>x.id===e.target.value);if(t)add(t.members);e.target.value='';paint()};
 $('#massRosterClear').onclick=()=>{names=names.filter(n=>low(n)===low(b.captain));paint()};
 $('#massRosterAdd').onsubmit=e=>{e.preventDefault();const input=e.target.elements.name,v=input.value.trim();if(!v)return;const hit=(massCatalog?.members||[]).find(m=>low(m.name)===low(v));if(!hit){mNotice('名册里没有这个在会成员，请从候选里选择。',true);return}add([hit.name]);input.value='';paint();input.focus()};
 $('#massRosterSave').onclick=()=>mRun(async()=>{
  let r;
  if(locking)r=await mApi('mass/bomb',{action:'lock',id:aid,bomb:id,locked:true,roster:names,keep:!!$('#massRosterKeep')?.checked,operator:massOperator()});
  else{const before=b.roster.map(low),after=names.map(low);r=await mApi('mass/bomb',{action:'roster',id:aid,bomb:id,add:names.filter(n=>!before.includes(low(n))),remove:b.roster.filter(n=>!after.includes(low(n))),operator:massOperator()})}
  $('#dialog').close();await massReload((locking?'名单已锁定。':'名单已保存。')+(r?.moved?.length?`${r.moved.join('、')} 不在名单里，已移到备选池。`:''))});
}
function massBombUnlock(id){
 const b=massBombOf(massDetail,id),aid=massActive;if(!b)return;
 massAsk(`解锁「${b.name}」的名单？`,'解锁后管理员可以直接调配名单外成员。自助报名仍限本场名单内成员。','解锁').then(ok=>{if(ok)mRun(async()=>{await mApi('mass/bomb',{action:'lock',id:aid,bomb:id,locked:false,operator:massOperator()});await massReload('已解锁管理员排人限制，自助报名仍限名单内成员。')})});
}
if(!window.__massBombBound){window.__massBombBound=true;      // 事件委托：配置板会局部重绘，按钮随时换新，这里只绑一次
 document.addEventListener('click',e=>{const b=e.target.closest?.('[data-bomb-add],[data-bomb-roster],[data-bomb-lock],[data-bomb-edit]');if(!b||!massRoute())return;massFocus(b);
  if(b.hasAttribute('data-bomb-add'))mRun(massBombAddModal);
  else if(b.dataset.bombRoster)mRun(()=>massBombRosterModal(b.dataset.bombRoster,false));
  else if(b.dataset.bombEdit)massBombEditModal(b.dataset.bombEdit);
  else if(b.dataset.bombLock){const bomb=massBombOf(massDetail,b.dataset.bombLock);if(bomb?.locked)massBombUnlock(bomb.id);else mRun(()=>massBombRosterModal(b.dataset.bombLock,true))}});
}
