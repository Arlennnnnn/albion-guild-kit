'use strict';
// 语音统计：把“晚上参加 MASS 的 CTA 时间段”里谁在 KOOK 语音频道、连了多久记录下来并保存；
// 一场一张卡片（点开看详情）：在线人数曲线、每人连接时长条、迟到/早退/掉线，以及和 MASS 报名、战报出勤的对比（查缺补漏）。
const VK=window.adminKit,vApi=VK.api,vEsc=VK.esc,vPanel=VK.panel,vModal=VK.modal,vNotice=VK.notice,vRun=VK.run,vRender=VK.render,v$=VK.$;
const voiceRoute=()=>location.hash.slice(1)==='voice';
let voiceData=null,voiceOpen='',voiceDetail=null,voiceDetailError='',voiceFilter='all',voiceTimer=null;
const voiceOperator=()=>localStorage.getItem('guildkit_operator')||'';
const vp=n=>String(n).padStart(2,'0');
const vBj=ts=>new Date((ts+8*3600)*1000);
const vClock=ts=>{const d=vBj(ts);return vp(d.getUTCHours())+':'+vp(d.getUTCMinutes())};
const vDay=ts=>{const d=vBj(ts);return vp(d.getUTCMonth()+1)+'-'+vp(d.getUTCDate())+' 周'+'日一二三四五六'[d.getUTCDay()]};
const vMin=sec=>{const m=Math.round(sec/60);return m>=60?Math.floor(m/60)+'小时'+(m%60?vp(m%60)+'分':''):m+'分钟'};
const vStateText={recording:'记录中',done:'已结束',scheduled:'待开始',cancelled:'已取消'};
const vKind={manual:'手动',mass:'跟随 MASS',recurring:'每周固定'};

async function loadVoice(){
  try{voiceData=await vApi('voice');if(voiceOpen)voiceDetail=await vApi('voice/session?id='+encodeURIComponent(voiceOpen)).catch(e=>{voiceDetailError=e.message;return null})}
  catch(error){voiceData={failed:error.message||'读取失败',sessions:[],settings:{},history:{rows:[]},kook:{},channels:[]}}
  if(voiceRoute())vRender();
  clearInterval(voiceTimer);
  voiceTimer=setInterval(()=>{if(!voiceRoute()){clearInterval(voiceTimer);return}if((voiceData.sessions||[]).some(s=>s.state==='recording'))loadVoice()},30000);
}

// ---- 迷你图 ----
function vSpark(values,w=120,h=34){
  const v=(values||[]).map(x=>x==null?0:x);if(v.length<2)return `<svg class="voice-spark" viewBox="0 0 ${w} ${h}"></svg>`;
  const max=Math.max(1,...v),step=w/(v.length-1);
  const pts=v.map((x,i)=>`${(i*step).toFixed(1)},${(h-2-(x/max)*(h-6)).toFixed(1)}`);
  return `<svg class="voice-spark" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none"><path d="M0,${h} L${pts.join(' L')} L${w},${h} Z" fill="#fdeceb"/><polyline points="${pts.join(' ')}" fill="none" stroke="#dc2f36" stroke-width="1.5"/></svg>`;
}
function vChart(d){
  const s=d.session,pts=d.timeline,W=640,H=150,padL=28,padB=18;
  const t0=s.start,t1=Math.max(s.end,pts.length?pts[pts.length-1].ts:s.end),len=Math.max(1,t1-t0);
  const max=Math.max(5,...pts.map(p=>p.total||0)),X=ts=>padL+(ts-t0)/len*(W-padL-6),Y=n=>H-padB-(n/max)*(H-padB-8);
  const ok=pts.filter(p=>p.total!=null);
  const area=ok.length?`<path d="M${X(ok[0].ts).toFixed(1)},${Y(0)} ${ok.map(p=>`L${X(p.ts).toFixed(1)},${Y(p.total).toFixed(1)}`).join(' ')} L${X(ok[ok.length-1].ts).toFixed(1)},${Y(0)} Z" fill="#fdeceb"/><polyline fill="none" stroke="#dc2f36" stroke-width="2" points="${ok.map(p=>`${X(p.ts).toFixed(1)},${Y(p.total).toFixed(1)}`).join(' ')}"/>`:'';
  const gaps=pts.filter(p=>p.total==null).map(p=>`<line x1="${X(p.ts).toFixed(1)}" x2="${X(p.ts).toFixed(1)}" y1="${Y(max)}" y2="${Y(0)}" stroke="#b0aaa2" stroke-dasharray="2 2"/>`).join('');
  const ticks=[0,.25,.5,.75,1].map(f=>`<text x="${X(t0+len*f).toFixed(1)}" y="${H-4}" font-size="10" fill="#75757b" text-anchor="${f===0?'start':f===1?'end':'middle'}">${vClock(t0+len*f)}</text>`).join('');
  const grid=[0,.5,1].map(f=>`<line x1="${padL}" x2="${W-6}" y1="${Y(max*f).toFixed(1)}" y2="${Y(max*f).toFixed(1)}" stroke="#eceae6"/><text x="${padL-4}" y="${(Y(max*f)+3).toFixed(1)}" font-size="10" fill="#75757b" text-anchor="end">${Math.round(max*f)}</text>`).join('');
  return `<svg class="voice-chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="在线人数曲线">${grid}${area}${gaps}${ticks}</svg>`;
}

// ---- 场次卡片 ----
function vCard(s){
  const m=s.summary,open=voiceOpen===s.id;
  const rate=m.participants?Math.round(100*m.qualified/m.participants):0;
  return `<button type="button" class="voice-card ${open?'is-open':''} st-${s.state}" data-voice-open="${vEsc(s.id)}">
    <span class="voice-card-top"><span class="voice-state ${s.state}">${s.state==='recording'?'<i></i>':''}${vStateText[s.state]||s.state}</span><span class="voice-kind">${vKind[s.kind]||s.kind}</span></span>
    <b class="voice-card-name">${vEsc(s.name)}</b>
    <span class="voice-card-time">${vDay(s.start)} · ${vClock(s.start)}–${vClock(s.end)}</span>
    <span class="voice-card-main"><span class="voice-big">${m.qualified}<small>/${m.participants}</small></span><span class="voice-big-label">达标 / 参与<br>${rate}%</span>${vSpark(m.spark)}</span>
    <span class="voice-card-foot"><span>峰值 <b>${m.peak}</b></span><span>平均 <b>${Math.round(m.avg_minutes)}</b> 分钟</span>${m.late?`<span class="warn">迟到 ${m.late}</span>`:''}${m.gaps?`<span class="gap">缺口 ${m.gaps}</span>`:''}</span>
  </button>`;
}

// ---- 详情 ----
function vMetric(label,value,hint,tone){return `<div class="voice-metric ${tone||''}"><small>${label}</small><b>${value}</b>${hint?`<em>${hint}</em>`:''}</div>`}
function vBar(m,s){
  const len=Math.max(1,s.end-s.start);
  return `<span class="voice-bar">${m.stays.map(st=>{const l=Math.max(0,(st.start-s.start)/len*100),w=Math.max(.6,(Math.min(st.end,s.end)-Math.max(st.start,s.start))/len*100);return `<i style="left:${l.toFixed(2)}%;width:${w.toFixed(2)}%" title="${vEsc(st.channel)} ${vClock(st.start)}–${vClock(Math.min(st.end,s.end))}"></i>`}).join('')}</span>`;
}
function vFilterList(d){
  const g=d.gaps||{},all=d.members;
  const by={all:()=>all,qualified:()=>all.filter(m=>m.qualified),unqualified:()=>all.filter(m=>!m.qualified),late:()=>all.filter(m=>m.late_min),rejoin:()=>all.filter(m=>m.rejoins),
    signed_short:()=>all.filter(m=>m.signup&&!m.qualified),walk_in:()=>all.filter(m=>m.member&&!m.signup&&d.gaps&&d.gaps.walk_in),no_battle:()=>all.filter(m=>m.member&&m.qualified&&m.battle===false),guest:()=>all.filter(m=>!m.member)};
  return (by[voiceFilter]||by.all)();
}
function vRow(m,s,d){
  const tags=[m.qualified?'<em class="ok">达标</em>':'<em class="no">未达标</em>',m.late_min?`<em class="warn">迟到 ${m.late_min}分</em>`:'',m.early_min?`<em class="warn">早退 ${m.early_min}分</em>`:'',m.rejoins?`<em class="warn">重连 ${m.rejoins}次</em>`:'',
    m.member?'':'<em class="muted">非名册</em>',m.signup?`<em class="info">报名 ${m.signup.team==='special'?'独立':m.signup.team+'队'}</em>`:(d.gaps&&d.gaps.signed_absent!==undefined&&m.member?'<em class="muted">未报名</em>':''),
    m.battle===true?'<em class="info">战报有出勤</em>':(m.battle===false&&m.qualified?'<em class="no">战报无出勤</em>':'')].join('');
  return `<div class="voice-row"><div class="voice-who"><b>${vEsc(m.member||m.name)}</b>${m.member&&m.name&&m.name!==m.member?`<small>${vEsc(m.name)}</small>`:''}</div>${vBar(m,s)}<div class="voice-num"><b>${vMin(m.seconds)}</b><small>${m.pct}%</small></div><div class="voice-times">${vClock(m.first_in)}–${vClock(m.last_out)}</div><div class="voice-tags">${tags}</div></div>`;
}
function vGapCard(key,label,count,tone,hint){
  const on=voiceFilter===key;
  return `<button type="button" class="voice-gap ${tone} ${on?'is-on':''}" data-voice-filter="${key}"><b>${count}</b><span>${label}</span>${hint?`<small>${hint}</small>`:''}</button>`;
}
function voiceDetailPanel(){
  if(!voiceOpen)return '';
  if(voiceDetailError)return vPanel('时段详情',`<p class="note negative">${vEsc(voiceDetailError)}</p>`);
  if(!voiceDetail)return vPanel('时段详情','<p class="note">正在读取…</p>');
  const d=voiceDetail,s=d.session,m=d.summary,g=d.gaps,ctx=d.context||{};
  const th=d.settings.threshold_pct;
  const head=`<div class="voice-detail-head"><div><b>${vEsc(s.name)}</b><span>${vDay(s.start)} · ${vClock(s.start)}–${vClock(s.end)}（北京时间） · ${vStateText[s.state]}</span><small>${ctx.mass?`已关联 MASS：${vEsc(ctx.mass.name)}（报名 ${ctx.signups} 人）`:'未关联 MASS（没有对应的 MASS 活动，无法对比报名）'} · ${ctx.battles?`对应 ${ctx.battles} 场战报`:'没有对应的战报'}</small></div><div class="voice-detail-actions"><a class="btn small" href="/api/voice/export?id=${encodeURIComponent(s.id)}" download>导出 CSV</a>${s.state==='recording'?'<button class="small" data-voice-stop>提前结束</button>':''}<button class="small danger" data-voice-delete>删除</button></div></div>`;
  const metrics=`<div class="voice-metrics">${vMetric('参与人数',m.participants,'进过语音的人')}${vMetric('达标',m.qualified,`连接 ≥ ${th}% 的时段`,'ok')}${vMetric('平均连接',Math.round(m.avg_minutes)+'<small>分钟</small>')}${vMetric('峰值在线',m.peak)}${vMetric('迟到',m.late,'晚于开始 '+d.settings.late_grace_min+' 分钟以上',m.late?'warn':'')}${vMetric('断线重连',m.rejoin,'中途掉线又回来',m.rejoin?'warn':'')}${vMetric('数据缺口',m.gaps,m.gaps?'机器人读不到 KOOK 的次数':'记录完整',m.gaps?'warn':'')}</div>`;
  const chart=`<div class="voice-chart-box"><h4>在线人数曲线 <small>每 ${s.interval} 秒采样一次${m.gaps?'，虚线 = 读取失败的缺口':''}</small></h4>${vChart(d)}</div>`;
  let gapCards=`<div class="voice-gaps">${vGapCard('all','全部成员',d.members.length,'')}${vGapCard('qualified','达标',m.qualified,'ok')}${vGapCard('unqualified','未达标',m.participants-m.qualified,'no')}${vGapCard('late','迟到',m.late,'warn')}${vGapCard('rejoin','断线重连',m.rejoin,'warn')}${vGapCard('guest','非名册访客',d.members.filter(x=>!x.member).length,'')}`;
  if(g){
    if(g.signed_absent!==undefined)gapCards+=vGapCard('signed_absent','报名了没来',g.signed_absent.length,'no','一次都没进语音')+vGapCard('signed_short','报名但未达标',g.signed_short.length,'warn')+vGapCard('walk_in','没报名却在场',g.walk_in.length,'info','临时顶上的');
    if(g.no_battle!==undefined)gapCards+=vGapCard('no_battle','语音达标·战报无出勤',g.no_battle.length,'warn','可能挂机/没打')+vGapCard('battle_no_voice','战报有出勤·没进语音',g.battle_no_voice.length,'info');
  }
  gapCards+='</div>';
  let list;
  if(voiceFilter==='signed_absent')list=`<div class="voice-chips">${g.signed_absent.map(x=>`<span class="voice-chip no">${vEsc(x.name)}<small>${x.team==='special'?'独立':x.team+'队'}</small></span>`).join('')||'<p class="empty">没有</p>'}</div>`;
  else if(voiceFilter==='battle_no_voice')list=`<div class="voice-chips">${g.battle_no_voice.map(n=>`<span class="voice-chip info">${vEsc(n)}</span>`).join('')||'<p class="empty">没有</p>'}</div>`;
  else{const rows=vFilterList(d);list=`<div class="voice-list"><div class="voice-row head"><span>成员</span><span>连接时间条（${vClock(s.start)} → ${vClock(s.end)}）</span><span>时长</span><span>进出</span><span>标签</span></div>${rows.map(r=>vRow(r,s,d)).join('')||'<p class="empty">这个分类下没有人</p>'}</div>`}
  const noLink=g?'':'<p class="note">这个时段没有对应的 MASS 或战报，所以没有“查缺补漏”的对比。时段名称或时间和某场 MASS 对上（开组前 30 分钟内）会自动关联；也可以在设置里让记录器跟着 MASS 自动建时段。</p>';
  return vPanel('时段详情',head+metrics+chart+noLink+gapCards+list);
}

// ---- 总览 ----
function voiceSummary(list){
  const done=list.filter(s=>s.state==='done'||s.state==='recording').slice(0,8);
  if(!done.length)return {n:0};
  const avg=f=>Math.round(done.reduce((a,s)=>a+f(s),0)/done.length);
  return {n:done.length,people:avg(s=>s.summary.participants),peak:avg(s=>s.summary.peak),rate:avg(s=>s.summary.participants?100*s.summary.qualified/s.summary.participants:0),minutes:avg(s=>s.summary.avg_minutes)};
}
function voiceHistory(h){
  if(!h||!h.total_sessions)return '';
  const rows=h.rows,top=rows.slice(0,10),warn=rows.filter(r=>r.rate<50).slice(-10).reverse();
  const chip=r=>`<span class="voice-chip ${r.rate>=80?'ok':r.rate<50?'no':''}">${vEsc(r.name)}<small>${r.rate}% · ${r.qualified}/${h.total_sessions}</small></span>`;
  return vPanel(`成员累计（近 ${h.total_sessions} 场）`,`<div class="voice-hist"><div><h4>出勤率最高</h4><div class="voice-chips">${top.map(chip).join('')}</div></div><div><h4>需要关注（达标率低于 50%）</h4><div class="voice-chips">${warn.map(chip).join('')||'<span class="muted">暂时没有</span>'}</div></div></div><p class="note">只统计名册里能对上的成员；达标 = 连接时长达到时段的 ${voiceData.settings.threshold_pct}%。</p>`);
}
function voicePage(){
  if(!voiceData)return '<p class="empty">正在读取语音统计…</p>';
  if(voiceData.failed)return vPanel('语音统计',`<p class="note negative">${vEsc(voiceData.failed)}</p>`);
  const k=voiceData.kook||{},list=voiceData.sessions||[],sum=voiceSummary(list),rec=list.find(s=>s.state==='recording');
  const status=`<div class="voice-status">
    <div class="voice-metric ${k.available?'ok':'no'}"><small>KOOK 连接</small><b>${k.available?'正常':'读取失败'}</b><em>${k.available?`此刻语音里 ${k.live} 人（名册内 ${k.live_known}）`:vEsc(k.error||'机器人读不到 KOOK 语音频道')}</em></div>
    <div class="voice-metric ${voiceData.runner?'ok':'warn'}"><small>记录器</small><b>${voiceData.runner?'运行中':'未启用'}</b><em>${rec?`正在记录：${vEsc(rec.name)}`:(voiceData.runner?'没有进行中的时段':'本机没有连接 KOOK，不会自动记录')}</em></div>
    <div class="voice-metric"><small>近 ${sum.n||0} 场平均</small><b>${sum.n?sum.people+'<small>人</small>':'—'}</b><em>${sum.n?`达标率 ${sum.rate}% · 平均连接 ${sum.minutes} 分钟 · 峰值 ${sum.peak}`:'还没有记录'}</em></div>
    <div class="voice-actions"><button class="primary" data-voice-new>＋ 新建时段</button><button data-voice-settings>设置</button></div></div>`;
  const rules=(voiceData.settings.recurring||[]).length||voiceData.settings.auto_mass;
  const empty=`<p class="note">还没有记录。${rules?'到了设定的时间，记录器会自动开始。':'先点“设置”，让记录器跟着 MASS 或每周固定时间自动记录；也可以“新建时段”手动记一次。'}</p>`;
  return vPanel('语音统计',`<p class="note">在 CTA/MASS 时间段内，每 ${voiceData.settings.interval} 秒取一次 KOOK 语音频道里的人，合并成每人的连接时长并保存。点卡片看详情。</p>${status}${list.length?`<div class="voice-cards">${list.map(vCard).join('')}</div>`:empty}`)+voiceDetailPanel()+voiceHistory(voiceData.history);
}

// ---- 弹窗 ----
function vTimeSelect(name,value){const [h,m]=value.split(':');return `<span class="mass-datetime"><select name="${name}H">${Array.from({length:24},(_,i)=>`<option ${vp(i)===h?'selected':''}>${vp(i)}</option>`).join('')}</select>:<select name="${name}M">${['00','05','10','15','20','25','30','35','40','45','50','55'].map(x=>`<option ${x===m?'selected':''}>${x}</option>`).join('')}</select></span>`}
function voiceNewModal(){
  const today=new Date(Date.now()+8*3600000).toISOString().slice(0,10);
  vModal(`<h2>新建语音记录时段</h2><form id="voiceNewForm" class="voice-form"><label class="field">名称<input name="name" maxlength="60" value="周末 CTA"></label><label class="field">日期<input type="date" name="date" value="${today}"></label><label class="field">开始（24 小时制，北京时间）${vTimeSelect('s','20:30')}</label><label class="field">结束${vTimeSelect('e','22:30')}</label><p class="note">开始后记录器每 ${voiceData.settings.interval} 秒取一次语音频道里的人；已经过去的时间段补不回来。</p><div class="actions"><button type="button" data-close>取消</button><button class="primary">创建</button></div></form>`);
  v$('#voiceNewForm').onsubmit=e=>{e.preventDefault();const f=Object.fromEntries(new FormData(e.target));let end=f.date;if(`${f.eH}${f.eM}`<=`${f.sH}${f.sM}`){const d=new Date(Date.parse(f.date+'T00:00:00Z')+86400000);end=d.toISOString().slice(0,10)}
    vRun(async()=>{await vApi('voice/create',{name:f.name,start:`${f.date}T${f.sH}:${f.sM}`,end:`${end}T${f.eH}:${f.eM}`,operator:voiceOperator()});v$('#dialog').close();await loadVoice();vNotice('时段已创建。')})};
}
const vWeek='一二三四五六日';
function vRuleRow(r,i){return `<div class="voice-rule" data-rule="${i}"><input name="rname" value="${vEsc(r.name||'')}" placeholder="名称，例如 周六 CTA" maxlength="40"><select name="rweek">${[...vWeek].map((w,d)=>`<option value="${d}" ${d===r.weekday?'selected':''}>周${w}</option>`).join('')}</select>${vTimeSelect('r'+i,r.start||'20:30')}<input name="rmin" type="number" min="30" max="360" value="${r.minutes||150}" title="时长（分钟）"><span class="muted">分钟</span><button type="button" class="small danger" data-rule-del="${i}">×</button></div>`}
function voiceSettingsModal(){
  const st=voiceData.settings,rules=JSON.parse(JSON.stringify(st.recurring||[]));
  const chans=(voiceData.channels||[]).map(c=>`<label class="voice-check"><input type="checkbox" name="chan" value="${vEsc(c.id)}" ${(st.channels||[]).includes(c.id)?'checked':''}> ${vEsc(c.name)}</label>`).join('')||'<span class="muted">读不到频道列表（KOOK 未连接）；不选 = 统计全部语音频道。</span>';
  const draw=()=>{v$('#voiceRules').innerHTML=rules.map(vRuleRow).join('')||'<p class="muted">没有每周固定时段。</p>';document.querySelectorAll('[data-rule-del]').forEach(b=>b.onclick=()=>{rules.splice(Number(b.dataset.ruleDel),1);collect();draw()})};
  const collect=()=>{document.querySelectorAll('.voice-rule').forEach((row,i)=>{const g=n=>row.querySelector(`[name="${n}"]`);rules[i]={name:g('rname').value,weekday:Number(g('rweek').value),start:`${g('r'+i+'H').value}:${g('r'+i+'M').value}`,minutes:Number(g('rmin').value)}})};
  vModal(`<h2>语音统计设置</h2><form id="voiceSetForm" class="voice-form"><div class="voice-form-grid"><label class="field">采样间隔（秒）<input type="number" name="interval" min="30" max="300" value="${st.interval}"></label><label class="field">达标线（连接 ≥ 时段的 %）<input type="number" name="threshold_pct" min="10" max="100" value="${st.threshold_pct}"></label><label class="field">迟到/早退宽限（分钟）<input type="number" name="late_grace_min" min="0" max="60" value="${st.late_grace_min}"></label></div>
    <fieldset><legend>自动记录</legend><label class="voice-check"><input type="checkbox" name="auto_mass" ${st.auto_mass?'checked':''}> 跟着已发布的 MASS 自动建时段</label><div class="voice-form-grid"><label class="field">开组前提前记（分钟）<input type="number" name="mass_pre_min" min="0" max="120" value="${st.mass_pre_min}"></label><label class="field">一共记（分钟）<input type="number" name="mass_minutes" min="30" max="360" value="${st.mass_minutes}"></label></div>
    <h4>每周固定时段（24 小时制，北京时间）</h4><div id="voiceRules"></div><button type="button" class="small" id="voiceAddRule">＋ 添加固定时段</button></fieldset>
    <fieldset><legend>统计哪些语音频道</legend><div class="voice-checks">${chans}</div></fieldset><div class="actions"><button type="button" data-close>取消</button><button class="primary">保存设置</button></div></form>`);
  draw();
  v$('#voiceAddRule').onclick=()=>{collect();rules.push({name:'',weekday:5,start:'20:30',minutes:150});draw()};
  v$('#voiceSetForm').onsubmit=e=>{e.preventDefault();collect();const f=new FormData(e.target);
    const body={interval:Number(f.get('interval')),threshold_pct:Number(f.get('threshold_pct')),late_grace_min:Number(f.get('late_grace_min')),auto_mass:f.get('auto_mass')==='on',mass_pre_min:Number(f.get('mass_pre_min')),mass_minutes:Number(f.get('mass_minutes')),channels:f.getAll('chan'),recurring:rules};
    vRun(async()=>{await vApi('voice/settings',body);v$('#dialog').close();await loadVoice();vNotice('设置已保存。')})};
}

function voiceBind(){
  document.querySelectorAll('[data-voice-open]').forEach(b=>b.onclick=()=>vRun(async()=>{const id=b.dataset.voiceOpen;if(voiceOpen===id){voiceOpen='';voiceDetail=null;vRender();return}voiceOpen=id;voiceDetail=null;voiceDetailError='';voiceFilter='all';vRender();try{voiceDetail=await vApi('voice/session?id='+encodeURIComponent(id))}catch(e){voiceDetailError=e.message||'读取失败'}vRender()}));
  document.querySelectorAll('[data-voice-filter]').forEach(b=>b.onclick=()=>{voiceFilter=b.dataset.voiceFilter;vRender()});
  v$('[data-voice-new]')?.addEventListener('click',voiceNewModal);
  v$('[data-voice-settings]')?.addEventListener('click',()=>vRun(async()=>{try{const fresh=await vApi('voice');voiceData=fresh}catch(e){/* 用已有数据 */}voiceSettingsModal()}));
  v$('[data-voice-stop]')?.addEventListener('click',()=>vRun(async()=>{await vApi('voice/stop',{id:voiceOpen});await loadVoice();vNotice('已提前结束这个时段。')}));
  v$('[data-voice-delete]')?.addEventListener('click',()=>{const s=voiceDetail.session;vModal(`<h2>删除「${vEsc(s.name)}」？</h2><p class="sub">这个时段的全部语音记录都会删除，不能恢复。要保留请先“导出 CSV”。</p><div class="actions"><button data-close>取消</button><button class="danger" id="voiceConfirmDelete">确认删除</button></div>`);v$('#voiceConfirmDelete').onclick=()=>vRun(async()=>{await vApi('voice/delete',{id:s.id});v$('#dialog').close();voiceOpen='';voiceDetail=null;await loadVoice();vNotice('已删除。')})});
}

// ===== 补装申请页（放在这个文件里：服务器上的静态文件白名单只认已有的几个文件名）=====
// 补装工作流：成员在 KOOK/Discord 对应位置的补装频道里 /补装 提交 → 这里「核验 / 拒绝」→ 已核验的留在这里 → 管理员发完装备后，在「按成员」里点「补装完成」封存。
// 所有操作都是局部刷新（只重画下面几块），不整页刷新。输出补十字架；坦克/辅助/奶妈另加披风，OC 由管理员自行判断；装备自己发，不入⟦coin⟧。
const gOp=v=>window.adminKit.opName?window.adminKit.opName(v):String(v??'');
const GK=window.adminKit,gApi=GK.api,gEsc=GK.esc,gPanel=GK.panel,gModal=GK.modal,gNotice=GK.notice,gRun=GK.run,gRender=GK.render,g$=GK.$;
let gearState=null,gearError='',gearCat='all',gearStatus='open',gearDay='all',gearQ='',gearFound=null;      // gearFound：按 ID 搜到的补装记录
const gearOpen=new Set(),gearLess=new Set();      // gearLess：明细里手动收起了“击杀详情”的申请（默认展开）
const GCATS=[['dps','DPS'],['support','辅助'],['healer','奶妈'],['tank','坦克'],['t10','T10']];
const GCATLABEL=Object.fromEntries(GCATS);
const GROLE={tank:'坦克',support:'辅助',healer:'治疗',dps:'输出',battle_mount:'战坐',unknown:'未识别'};
const GSTATUS={pending:'待核验',approved:'已核验·待补装',done:'补装完成',rejected:'已拒绝'};
const GAREA={OPEN_WORLD:'野外',ARENA:'竞技场',HELLGATE:'地狱之门',EXPEDITION:'远征',CORRUPTED_DUNGEON:'堕落地牢',GVG_SEASON:'公会战',GVG_TOURNAMENT:'公会战'};
const GORDER=['主手','副手','头盔','衣服','鞋子','披风'];
const gearThumb=(type,quality)=>`https://render.albiononline.com/v1/item/${encodeURIComponent(type)}.png?size=64&quality=${Math.max(1,Math.min(5,quality||1))}`;
const gearTier=r=>`T${r.tier}.${r.ench}`;
const gearTierNote=r=>r.capped?` ↓原${r.orig}`:'';
const gearRows=()=>(gearState&&gearState.gear_claims)||[];

const GWEEK='日一二三四五六';
const gearWhen=c=>{const d=c.data||{};return Number(d.stamp)||Number(c.created)||0};
const gearDayKey=ts=>ts?new Date(ts*1000).toLocaleDateString('sv-SE',{timeZone:'Asia/Shanghai'}):'未知';
const gearDayLabel=k=>{if(k==='未知')return '日期未知';const [y,m,d]=k.split('-').map(Number),w=new Date(Date.UTC(y,m-1,d)).getUTCDay(),t=gearDayKey(Date.now()/1000),yd=gearDayKey(Date.now()/1000-86400);
  return `${m}月${d}日 周${GWEEK[w]}${k===t?' · 今天':k===yd?' · 昨天':''}`};
const gearHm=ts=>ts?new Date(ts*1000).toLocaleTimeString('zh-CN',{timeZone:'Asia/Shanghai',hour12:false,hour:'2-digit',minute:'2-digit'}):'';
const gearMd=ts=>{const k=gearDayKey(ts);return k==='未知'?'':k.slice(5)};
const gearDayOK=c=>gearDay==='all'||gearDayKey(gearWhen(c))===gearDay;
const gearStatusOK=c=>gearStatus==='all'||(gearStatus==='open'?gearIsOpen(c):c.status===gearStatus);
const gearIcon=(r,size)=>`<img src="${gEsc(gearThumb(r.type,r.quality))}" alt="" width="${size}" height="${size}" loading="lazy">`;
const gearIsOpen=c=>c.status==='pending'||c.status==='approved';
const gearInCat=c=>gearCat==='all'||(c.data&&c.data.category)===gearCat;
const gearClock=ts=>ts?new Date(ts*1000).toLocaleString('zh-CN',{timeZone:'Asia/Shanghai',hour12:false,month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit'}):'';
function gearOperatorGet(){let v=localStorage.getItem('guildkit_operator')||'';if(!v){v=(prompt('请填写经办人（会记在记录里）')||'').trim();if(v)localStorage.setItem('guildkit_operator',v)}return v}
// 汇总按“等级 = 品阶 + 附魔”合并：8.1、7.2、6.3、5.4 都算 T9；4.4 单独列出(不并进 T8)
const gearGrade=r=>r.tier===4&&r.ench===4?'4.4':'T'+(r.tier+r.ench);
function gearTotals(list){
  const sum={};
  for(const c of list)for(const r of c.data.items||[]){
    if(r.comp)continue;      // 已折⟦coin⟧的件不用再备装
    const grade=gearGrade(r),k=[r.label,grade,r.name].join('|'),n=r.count||1;
    const e=sum[k]=sum[k]||{row:r,grade,level:r.tier+r.ench,count:0,parts:{}};
    e.count+=n;const part=r.tier+'.'+r.ench;e.parts[part]=(e.parts[part]||0)+n;
    if(r.tier>e.row.tier)e.row=r;      // 图标用其中品阶最高的那一件
  }
  return Object.values(sum).sort((a,b)=>(GORDER.indexOf(a.row.label)-GORDER.indexOf(b.row.label))||(b.level-a.level)||((a.grade==='4.4')-(b.grade==='4.4'))||a.row.name.localeCompare(b.row.name));
}
// ---- 击杀详情（仿游戏里的击杀详情）----
const gearStrip=(rows,mark)=>rows.length?`<div class="gear-strip">${rows.map(r=>`<span class="gi${mark&&mark.has(r.slot)?' gi-mark':''}${r.comp?' gi-comp':''}" title="${gEsc(r.label)} ${gearTier(r)} ${gEsc(r.name)}${r.count>1?' ×'+r.count:''}${r.comp?' · 已折 '+gM(r.comp.amount)+' ⟦coin⟧':''}">${gearIcon(r,40)}<small>${gearTier(r)}${r.capped?'<br>↓原'+gEsc(r.orig):''}</small>${r.count>1?`<em>${r.count}</em>`:''}${r.comp?'<i class="gi-coin">折coin</i>':''}</span>`).join('')}</div>`:'<p class="note">接口里没有记录。</p>';
const gM=n=>(Number(n||0)/1e6).toLocaleString('zh-CN',{maximumFractionDigits:3})+'m';
const GSLOTS=[['Bag'],['Head'],['Cape'],['MainHand'],['Armor'],['OffHand'],['Potion'],['Shoes'],['Food'],[null],['Mount'],[null]];
function gearSide(kind,title,sub,rows,mark){
  const by={};for(const r of rows||[])by[r.slot]=r;
  const cells=GSLOTS.map(([slot])=>{const r=slot&&by[slot];if(!r)return `<span class="gk-cell gk-empty"></span>`;
    return `<span class="gk-cell${mark&&mark.has(slot)?' gk-mark':''}" title="${gEsc(r.label)} ${gearTier(r)} ${gEsc(r.name)}${r.count>1?' ×'+r.count:''}">${gearIcon(r,56)}<small>${gearTier(r)}</small>${r.count>1?`<em>${r.count}</em>`:''}</span>`}).join('');
  return `<div class="gk-side gk-${kind}"><div class="gk-head"><b>${title}</b><span>${sub}</span></div><div class="gk-grid">${cells}</div></div>`;
}
function gearDetail(c,noList){
  const d=c.data,x=d.detail,list=noList?'':`<div class="gear-block"><h4>补装清单（${(d.items||[]).length} 件，只补穿在身上的装备）</h4>${gearStrip(d.items||[])}</div>`;
  if(d.via==='raffle')return `<div class="gear-block"><h4>抽奖奖品 · 估价 ${gEsc(((d.value||0)/1e6).toLocaleString('zh-CN',{maximumFractionDigits:3}))}m</h4>${gearStrip(d.items||[])}<p class="note">成员抽奖抽中，系统已自动核验；按补装名单发放即可，发完点「补装完成」。不计入死亡补装金额。</p></div>`;
  if(d.via==='siphon'){const src='/api/gear-shot?id='+encodeURIComponent(d.shot||'');return `<div class="gear-block"><h4>虹吸碎装 · 成员选了 ${(d.items||[]).length} 件，请对照截图核验</h4>${gearStrip(d.items||[])}<a href="${gEsc(src)}" target="_blank" rel="noopener"><img src="${gEsc(src)}" alt="成员提交的截图" style="max-width:100%;max-height:460px;border:1px solid #ccc;border-radius:4px;margin-top:8px"></a></div>`}
  if(!x)return list;
  const mark=new Set((d.items||[]).map(r=>r.slot)),area=GAREA[x.area]||x.area||'未知',inv=x.inventory||[];
  const killer=gearSide('killer',gEsc(d.killer||'未知'),`${d.killer_guild?gEsc(d.killer_guild)+' · ':''}装备评分 ${gEsc(x.killer_ip||'?')}`,x.killer_items,null);
  const victim=gearSide('victim',gEsc(c.name),`死者 · 装备评分 ${gEsc(d.ip||'?')} · 框住的是补装范围`,x.victim_items,mark);
  return list+`<div class="gk"><div class="gk-title"><b>击杀详情</b><span>${gEsc(d.when||'')}（北京） · 区域 ${gEsc(area)} · 地点：官方接口没有提供 · 击杀声望 ${gEsc(x.fame||'?')} · 参与 ${gEsc(x.participants||'?')} 人${x.battle&&x.battle!=='0'?' · 战斗 '+gEsc(x.battle):''}</span></div><div class="gk-body">${killer}<div class="gk-vs">⚔<small>击杀</small></div>${victim}</div></div>`
   +`<details class="gear-block gear-bag"><summary><b>死亡背包 ${inv.length} 种（不在补装范围，点开查看）</b></summary>${inv.length?gearStrip(inv):'<p class="note">这次死亡的背包里没有记录，或接口没有返回。</p>'}</details>`;
}
// ---- 顶部：位置切换 + 状态筛选 ----
function gearTopHtml(){
  const open=gearRows().filter(gearIsOpen),count=k=>k==='all'?open.length:open.filter(c=>c.data.category===k).length;      // 标签上的数字 = 待处理（待核验+待补装）
  const tabs=[['all','全部'],...GCATS].map(([k,l])=>`<button type="button" class="gear-tab${gearCat===k?' on':''}" data-gear-tab="${k}">${l}<b>${count(k)}</b></button>`).join('');
  const ch=gearState.gear_channels||{},chText=GCATS.map(([k,l])=>`${l}${ch[k]?'✓':'—'}`).join(' ');
  const opts=[['open','待处理（待核验+待补装）'],['pending','待核验'],['approved','已核验·待补装'],['done','补装完成（已封存）'],['rejected','已拒绝'],['all','全部']].map(([v,l])=>`<option value="${v}"${gearStatus===v?' selected':''}>${l}</option>`).join('');
  const pool=gearRows().filter(c=>gearInCat(c)&&gearStatusOK(c)),days={};for(const c of pool){const k=gearDayKey(gearWhen(c));days[k]=(days[k]||0)+1}
  const keys=Object.keys(days).sort().reverse();if(gearDay!=='all'&&!days[gearDay])gearDay='all';
  const chip=(k,l,n)=>`<button type="button" class="gear-day${gearDay===k?' on':''}" data-gear-day="${gEsc(k)}">${l}<b>${n}</b></button>`;
  const chips=`<div class="gear-days"><span class="gear-days-lab">死亡日期</span>${chip('all','全部',pool.length)}${keys.map(k=>chip(k,gearDayLabel(k),days[k])).join('')}</div>`;
  const search=`<form class="gear-search" data-gear-search><span class="gear-sbox"><input type="search" name="q" value="${gEsc(gearQ)}" placeholder="搜索游戏 ID，输入几个字母会联想" autocomplete="off" data-gear-q><span class="gear-sug" hidden></span></span><button type="submit" class="small primary">搜索</button>${gearFound?'<button type="button" class="small" data-gear-search-clear>清除</button>':''}</form>`;
  return `<div class="gear-tabs">${tabs}</div>${search}${chips}<div class="gear-tools"><label class="field">明细状态<select data-gear-status>${opts}</select></label><button type="button" class="small" data-gear-reload>刷新数据</button><button type="button" class="small" data-gear-standard title="设置每个位置每个部位最高补到什么品阶/附魔，超过的按标准补">补装标准</button><button type="button" class="small" data-gear-prices title="导出所有装备单价估价，手动修正后上传">装备单价</button><span class="note">补装频道：${chText}（—表示未绑定，不限制；在对应 KOOK 频道发 /补装频道 DPS 等来绑定）</span></div>`;
}
// ---- 左：本次补装汇总（只算已核验、还没补装完成的装备）----
const gearSumCard=x=>`<div class="gs-card" title="${gEsc(x.row.label)} ${x.grade} ${gEsc(x.row.name)} × ${x.count}（其中 ${Object.entries(x.parts).map(([p,n])=>p+'×'+n).join('、')}）">${gearIcon(x.row,34)}<div class="gs-text"><b>${gEsc(x.row.name)}</b><span>${gEsc(x.row.label)} · ${x.grade}</span></div><em>×${x.count}</em></div>`;
function gearSummaryHtml(){
  // 只汇总「已核验」的申请；还没核验的不算（等核验后才需要准备装备）
  const rows=gearRows().filter(c=>gearInCat(c)&&gearDayOK(c)),use=rows.filter(c=>c.status==='approved'),waiting=rows.filter(c=>c.status==='pending').length;
  const t=gearTotals(use),pieces=t.reduce((n,x)=>n+x.count,0),where=(gearCat==='all'?'全部位置':(GCATLABEL[gearCat]||''))+(gearDay==='all'?' · 全部日期':' · '+gearDayLabel(gearDay));
  const head=`<p class="note gear-sumhead"><b>${gEsc(where)}</b> · 已核验 <b>${use.length}</b> 次死亡 · 共 <b>${pieces}</b> 件${waiting?`（另有 ${waiting} 条待核验，核验后才计入）`:''}</p>`;
  if(!t.length)return head+'<p class="note">还没有已核验的补装。</p>';
  return head+`<div class="gs-grid">${t.map(gearSumCard).join('')}</div>`;
}
// ---- 右：补装名单（只列已核验的成员，按位置分组；成员 ID 右边是「补装完成」）----
const gearBoxTag=id=>{const b=gearState&&gearState.boxes&&gearState.boxes[id];return b?`<small class="gm-box" title="补装箱编号">箱 ${gEsc(b)}</small>`:''};
// 名单按补装箱编号排：先字母再数字（A2 < A10 < B1），没分箱子的排最后再按名字
const gearBoxKey=id=>{const b=String((gearState&&gearState.boxes&&gearState.boxes[id])||''),m=b.match(/^([A-Za-z]*)(\d*)/);return b?[0,(m[1]||'').toUpperCase(),Number(m[2]||0),b]:[1,'',0,'']};
const gearBoxCmp=(a,b)=>{const x=gearBoxKey(a[0]),y=gearBoxKey(b[0]);for(let i=0;i<4;i++){if(x[i]<y[i])return -1;if(x[i]>y[i])return 1}return a[1][0].name.localeCompare(b[1][0].name)};
function gearMembersHtml(){
  const open=gearRows().filter(c=>c.status==='approved'&&gearInCat(c)&&gearDayOK(c));      // 补装名单只列已核验的（跟着顶部日期筛选）
  const cats=GCATS.filter(([k])=>gearCat==='all'||gearCat===k);
  const out=cats.map(([k,l])=>{
    const rows=open.filter(c=>c.data.category===k);if(!rows.length)return '';
    const byMember={};for(const c of rows)(byMember[c.member]=byMember[c.member]||[]).push(c);
    const cards=Object.entries(byMember).sort((a,b)=>gearBoxCmp(a,b)).map(([id,claims])=>{
      const key=k+'|'+id,pieces=claims.reduce((n,c)=>n+(c.data.items||[]).filter(r=>!r.comp).length,0),comp=claims.reduce((n,c)=>n+(c.data.items||[]).filter(r=>r.comp).length,0);
      const btn=`<span class="gm-btns"><button type="button" class="small gm-coin" data-gear-act="compensate" data-member="${gEsc(id)}" data-cat="${k}" title="没有配件时，选中缺的装备改发⟦coin⟧">缺件折coin</button><button type="button" class="small primary gm-done" data-gear-act="complete" data-member="${gEsc(id)}" data-cat="${k}" data-name="${gEsc(claims[0].name)}" data-n="${pieces}">补装完成</button></span>`;
      const when=claims.map(gearWhen).sort((x,y)=>y-x).map(ts=>`<span>${gEsc((gearDay==='all'?gearMd(ts)+' ':'')+gearHm(ts))}</span>`).join('');
      return `<details class="gm gm-row" data-key="${gEsc(key)}"${gearOpen.has(key)?' open':''}><summary><span class="gm-who"><b>${gEsc(claims[0].name)}</b>${gearBoxTag(id)}</span><span class="gm-meta"><span class="gm-count">${claims.length} 次 · ${pieces} 件${comp?` · 已折coin ${comp} 件`:''}</span><span class="gm-when" title="死亡时间（北京）">${when}</span></span>${btn}</summary><div class="gs-grid gs-small">${gearTotals(claims).map(gearSumCard).join('')}</div></details>`;
    }).join('');
    return `<div class="gm-cat"><b>${l}</b><span>${Object.keys(byMember).length} 人 · ${rows.length} 次</span></div><div class="gm-list">${cards}</div>`;
  }).join('');
  return out||'<p class="note">这个位置还没有已核验、等待补装的成员。</p>';
}
// ---- 下：申请明细（核验 / 拒绝）----
const gearVia=d=>d.via==='raffle'?' · 来源：抽奖奖品（已自动核验，直接备装发放）':d.via==='siphon'?' · 来源：成员网站虹吸碎装（截图）':d.via?` · 提交频道：${gEsc(d.channel_name||d.channel||'?')}（${{bound:'管理员绑定的频道',name:'按频道名称归类',weapon:'频道没识别出位置，按死者主手武器归类'}[d.via]||''}）`:'';

function gearCardHtml(c,withDay){
  const d=c.data,special=d.via==='siphon'||d.via==='raffle',x=d.detail||{};
  const act=c.status==='pending'
    ?`<span class="gc2-act"><button type="button" class="primary small" data-gear-act="approve" data-id="${gEsc(c.id)}">核验</button><button type="button" class="small danger" data-gear-act="reject" data-id="${gEsc(c.id)}">拒绝</button></span>`:'';
  const state=c.status==='approved'?`已核验 · ${gEsc(gOp(c.operator))} · 发完后在「补装名单」点补装完成`
    :c.status==='done'?`补装完成 · ${gEsc(gOp(c.done_by))} · ${gEsc(gearClock(c.done))}`
    :c.status==='rejected'?(c.operator==='本人撤回'?'成员本人撤回':`已拒绝 · ${gEsc(gOp(c.operator))}${c.note?' · '+gEsc(c.note):''}`):'';
  const where=gearIsOpen(c)?`<select class="gear-move" data-gear-move="${gEsc(c.id)}" title="归到哪个位置（成员发错频道时在这里改）">${GCATS.map(([k,l])=>`<option value="${k}"${k===d.category?' selected':''}>${l}</option>`).join('')}</select>`:`<span class="gc2-cat">${gEsc(GCATLABEL[d.category]||'')}</span>`;
  const kind=d.via==='siphon'?'虹吸碎装':d.via==='raffle'?'抽奖奖品':`死亡时主手 ${gEsc(GROLE[d.role]||'未识别')} · 被 <b>${gEsc(d.killer||'未知')}</b>${d.killer_guild?'（'+gEsc(d.killer_guild)+'）':''}击杀 · ${gEsc(GAREA[x.area]||x.area||'区域未知')} · 装等 ${gEsc(d.ip||'?')}`;
  const n=(d.items||[]).length,body=special?gearDetail(c)
    :`<div class="gc2-items"><span class="gc2-lab">补装 ${n} 件</span>${gearStrip(d.items||[])}</div>`
     +`<details class="gc2-more" data-more="${gEsc(c.id)}"${gearLess.has(c.id)?'':' open'}><summary>击杀详情 · 死亡背包（点这里收起/展开）</summary>${gearDetail(c,true)}</details>`;
  return `<article class="panel claimcard gear-card gc2 gc2-${c.status}" data-id="${gEsc(c.id)}">`
   +`<div class="gc2-head"><span class="gc2-time">${gEsc((withDay?gearMd(gearWhen(c))+' ':'')+gearHm(gearWhen(c)))}</span><b class="gc2-name">${gEsc(c.name)}</b>${where}<span class="tag gt-${c.status}">${GSTATUS[c.status]||gEsc(c.status)}</span>${act}</div>`
   +`<p class="gc2-meta">${kind}</p>${body}`
   +`<p class="gc2-foot">${state?state+' · ':''}申请号 ${gEsc(c.id)}${special?'':' · 死亡事件 '+gEsc(c.event)}${gearVia(d)}</p></article>`;
}
function gearCardsHtml(){
  const rows=gearRows().filter(c=>gearInCat(c)&&gearStatusOK(c)&&gearDayOK(c));
  if(!rows.length)return '<p class="note">这个位置、这个状态、这个日期下暂时没有记录。</p>';
  const days={};for(const c of rows)(days[gearDayKey(gearWhen(c))]=days[gearDayKey(gearWhen(c))]||[]).push(c);
  const keys=Object.keys(days).sort().reverse();
  const groups=keys.map(k=>{
    const list=days[k].sort((a,b)=>gearWhen(b)-gearWhen(a)),cnt=s=>list.filter(c=>c.status===s).length,p=cnt('pending'),a=cnt('approved');
    return `<section class="gear-dayblock"><h3 class="gear-dayhead">${gEsc(gearDayLabel(k))}<span>${list.length} 条${p?` · <b class="gd-p">待核验 ${p}</b>`:''}${a?` · 待补装 ${a}`:''}</span></h3><div class="claimgrid gear-grid">${list.map(gearCardHtml).join('')}</div></section>`}).join('');
  return groups;
}
// 搜索结果：按名字分人，每人按死亡时间从新到旧；已在主列表里的申请用主列表那份（核验、改位置后立刻同步）
function gearFoundHtml(){
  if(!gearFound)return '';
  const live=new Map(gearRows().map(c=>[c.id,c])),list=gearFound.map(c=>live.get(c.id)||c);
  if(!list.length)return gPanel(`搜索「${gEsc(gearQ)}」`,`<p class="note">没有找到这个 ID 的补装记录。名字要和游戏里一致，可以只输一部分。</p>`);
  const who={};for(const c of list)(who[c.name]=who[c.name]||[]).push(c);
  const cnt=(l,s)=>l.filter(c=>c.status===s).length;
  const body=Object.entries(who).map(([name,l])=>{l.sort((a,b)=>gearWhen(b)-gearWhen(a));
    const sum=[['pending','待核验'],['approved','待补装'],['done','补装完成'],['rejected','已拒绝']].map(([k,t])=>cnt(l,k)?`${t} ${cnt(l,k)}`:'').filter(Boolean).join(' · ');
    return `<section class="gear-dayblock"><h3 class="gear-dayhead">${gEsc(name)}<span>共 ${l.length} 条${sum?' · '+sum:''}</span></h3><div class="claimgrid gear-grid">${l.map(c=>gearCardHtml(c,true)).join('')}</div></section>`}).join('');
  return gPanel(`搜索「${gEsc(gearQ)}」的补装记录（${list.length} 条，含已封存和已拒绝${list.length>=60?'，只显示最近 60 条':''}）`,body);
}
function gearPaint(){      // 局部刷新：只重画这几块，页面其它部分不动
  const set=(id,html)=>{const el=g$('#'+id);if(el)el.innerHTML=html};
  set('gearTop',gearTopHtml());set('gearFound',gearFoundHtml());set('gearSummary',gearSummaryHtml());set('gearMembers',gearMembersHtml());set('gearCards',gearCardsHtml());
}
function gearPage(){
  if(gearError)return gPanel('补装申请',`<p class="note negative">${gEsc(gearError)}</p>`);
  if(!gearState)return gPanel('补装申请','<p class="note">正在读取…</p>');
  return `<div id="gearRoot">`+gPanel('补装申请',`<p class="note">成员在对应位置的补装频道发 /补装。输出补十字架（头盔、衣服、鞋子、主副手）；坦克、辅助、奶妈另加披风，OC 自行判断；主手装等（品阶+附魔）≥10 的进 T10。装备由管理员自行发放，不入⟦coin⟧。死亡记录来自官方接口，每人只能看到最近 10 条，接口不提供击杀地点。装等 T6.2 = 6 阶 .2 附魔。</p><div id="gearTop">${gearTopHtml()}</div>`)
   +`<div id="gearNotice">${gnHtml()}</div>`
   +`<div id="gearFound">${gearFoundHtml()}</div>`
   +`<div class="gear-two"><div class="gear-half">${gPanel('本次补装汇总',`<div id="gearSummary" class="gear-scroll">${gearSummaryHtml()}</div>`)}</div><div class="gear-half">${gPanel('补装名单',`<div id="gearMembers" class="gear-scroll">${gearMembersHtml()}</div>`)}</div></div>`
   +gPanel('申请补装明细（按死亡日期）',`<div id="gearCards">${gearCardsHtml()}</div>`)+`</div>`;
}
// ---- 操作 ----
const gearFind=id=>gearRows().find(c=>c.id===id);
async function gearApprove(id){
  const op=gearOperatorGet();if(!op)return;
  await gApi('gear-review',{id,approve:true,operator:op,note:''});
  const c=gearFind(id);if(c){c.status='approved';c.operator=op}
  gearPaint();gNotice('已核验，记录留在这里，等发完装备后封存。');
}
function gearRejectModal(id){
  const c=gearFind(id);if(!c)return;
  gModal(`<h2>拒绝 ${gEsc(c.name)} 的补装申请</h2><p class="note">${gEsc(GCATLABEL[c.data.category]||'')} · 死亡 ${gEsc(c.data.when||'')}（北京）</p><form id="gearRejectForm"><label class="field">经办人<input name="operator" required maxlength="60" value="${gEsc(localStorage.getItem('guildkit_operator')||'')}"></label><label class="field">拒绝原因（可选，成员会看到）<input name="note" maxlength="120"></label><div class="actions"><button type="button" data-close>取消</button><button class="danger" type="submit">确认拒绝</button></div></form>`);
  g$('#gearRejectForm').onsubmit=e=>{e.preventDefault();const f=new FormData(e.target),op=String(f.get('operator')||'').trim(),note=String(f.get('note')||'');localStorage.setItem('guildkit_operator',op);
    gRun(async()=>{await gApi('gear-review',{id,approve:false,operator:op,note});c.status='rejected';c.operator=op;c.note=note;g$('#dialog').close();gearPaint();gNotice('已拒绝。')})};
}
async function gearComplete(member,cat,name,n){
  const pick=gearRows().filter(c=>c.status==='approved'&&c.member===member&&c.data.category===cat&&gearDayOK(c)).map(c=>c.id);
  if(!confirm(`确认 ${name}（${GCATLABEL[cat]}）${gearDay==='all'?'':gearDayLabel(gearDay)+' '}已核验的 ${n} 件装备已经发放完成？确认后封存这 ${pick.length} 条记录，汇总的件数会相应减少。`))return;
  const op=gearOperatorGet();if(!op)return;
  const res=await gApi('gear-complete',{member,category:cat,operator:op,ids:pick});
  const ids=new Set(res.ids||[]);
  for(const c of gearRows())if(ids.has(c.id)){c.status='done';c.done_by=op;c.done=Date.now()/1000}
  gearPaint();gNotice(`${name} 的补装已封存（${ids.size} 条）。`);
}
// 缺件折coin：同一件装备(同一个装备编号，品阶和附魔都相同)在几次死亡里重复出现时合并成一行，管理员填件数和单价
function gearCompGroups(claims){
  const by={},out=[];
  for(const c of claims)(c.data.items||[]).forEach((r,i)=>{
    if(r.comp)return;
    const k=r.type||[r.label,r.tier,r.ench,r.name].join('|');
    let g=by[k];if(!g){g=by[k]={key:k,row:r,price:0,pieces:[]};out.push(g)}
    g.pieces.push({c,r,i});const p=r.price>0?r.price:r.price_hint>0?r.price_hint:0;if(p&&!g.price)g.price=p;
  });
  const pos=l=>{const n=GORDER.indexOf(l);return n<0?99:n};
  return out.sort((a,b)=>(pos(a.row.label)-pos(b.row.label))||((b.row.tier+b.row.ench)-(a.row.tier+a.row.ench))||String(a.row.name).localeCompare(String(b.row.name)));
}
// 单价(m 文本) → 银币整数；不合法(空、≤0、超过 6 位小数)返回 0
const gearCompUnit=v=>{const s=String(v==null?'':v).trim();if(!/^\d+(\.\d{1,6})?$/.test(s))return 0;const n=Math.round(parseFloat(s)*1e6);return n>0&&n<=1e10?n:0};
// 每行的件数和单价 → 提交给后端的逐件列表(和原来逐件勾选一样：每件一条 claim+index+金额)，以及合计
function gearCompPlan(groups,qty,unit,on){      // on[n]=这一行勾选了；勾选的行件数至少 1
  const picks=[],bad=[];let total=0,pieces=0;
  groups.forEach((g,n)=>{
    if(on&&!on[n])return;
    const q=Number(qty[n]);
    if(!Number.isInteger(q)||q<(on?1:0)||q>g.pieces.length){bad.push(n);return}
    if(!q)return;
    const amt=gearCompUnit(unit[n]);if(!amt){bad.push(n);return}
    for(const p of g.pieces.slice(0,q))picks.push({claim:p.c.id,index:p.i,amount_m:String(unit[n]).trim()});
    total+=amt*q;pieces+=q;
  });
  return {picks,total,pieces,bad};
}
function gearCompensateModal(member,cat){
  const claims=gearRows().filter(c=>c.status==='approved'&&c.member===member&&c.data.category===cat&&gearDayOK(c));      // 跟着顶部日期筛选
  const groups=gearCompGroups(claims);
  if(!groups.length){gNotice('这个成员在该位置没有可以折现的装备。');return}
  const name=claims[0].name,def=g=>g.price?String(Math.round(g.price/1e4)/100):'';
  const rows=groups.map((g,n)=>{const r=g.row,all=g.pieces.length;
    return `<div class="gc-row" data-gc-row="${n}"><input type="checkbox" class="gc-pick" id="gcPick${n}" data-gc="${n}" aria-label="选中 ${gEsc(r.name)}"><label class="gc-icon" for="gcPick${n}">${gearIcon(r,36)}</label><label class="gc-name" for="gcPick${n}"><b>${gEsc(r.name)}</b><small>${gEsc(r.label)} · ${gearTier(r)} · 共 ${all} 件${g.price?' · 估价 '+gM(g.price):' · <b class="negative">没有估价，选中后手填单价</b>'}</small></label><label class="gc-qty"><input type="number" inputmode="numeric" min="1" max="${all}" step="1" data-gc-qty="${n}" value="${all}" disabled aria-label="${gEsc(r.name)} 折几件"><small>/${all} 件</small></label><span class="gc-x">×</span><label class="gc-amt"><input type="number" inputmode="decimal" min="0.000001" step="any" data-gc-amt="${n}" value="${def(g)}" placeholder="${g.price?'单价':'手填单价'}" disabled aria-label="${gEsc(r.name)} 每件多少 m"><small>m</small></label><span class="gc-sub" data-gc-sub="${n}"></span></div>`}).join('');
  gModal(`<h2>缺件折⟦coin⟧ · ${gEsc(name)}</h2><p class="note">${gEsc(GCATLABEL[cat]||'')} · 同一件装备合并成一行。勾选缺件的装备，填要折几件（默认全部件数，可以改少），按“件数 × 单价（m）”发⟦coin⟧。有估价的自动填估价，可以改；没有估价的请手填单价。填过的单价系统会记住，下次自动填。确认后这些件不再计入补装汇总；一次死亡的装备全部折现后自动封存。发出去的⟦coin⟧记一条流水，成员会收到到账通知。</p><form id="gearCompForm"><div class="gc-list">${rows}</div><p class="gc-total" id="gcTotal"></p><label class="field">经办人<input name="operator" required maxlength="60" value="${gEsc(localStorage.getItem('guildkit_operator')||'')}"></label><div class="actions"><button type="button" data-close>取消</button><button class="primary" type="submit" id="gcSubmit" disabled>确认发放</button></div></form>`);
  const form=g$('#gearCompForm'),el=(attr,n)=>form.querySelector(`[data-${attr}="${n}"]`);
  const on=()=>groups.map((g,n)=>el('gc',n).checked);
  const plan=()=>gearCompPlan(groups,groups.map((g,n)=>{const v=el('gc-qty',n).value.trim();return v===''?NaN:Number(v)}),groups.map((g,n)=>el('gc-amt',n).value),on());
  const sum=()=>{const p=plan(),bad=new Set(p.bad),sel=on();
    groups.forEach((g,n)=>{const q=Number(el('gc-qty',n).value)||0,u=gearCompUnit(el('gc-amt',n).value),row=el('gc-row',n);
      row.classList.toggle('gc-on',sel[n]);row.classList.toggle('gc-bad',bad.has(n));
      el('gc-sub',n).innerHTML=!sel[n]?'未选':bad.has(n)?'<b class="negative">'+(!u&&q>=1&&q<=g.pieces.length?'填单价':'件数不对')+'</b>':'= '+gM(u*q)});
    const n=sel.filter(Boolean).length;
    g$('#gcTotal').innerHTML=!n?'还没选装备':`选了 <b>${n}</b> 种 · 折 <b>${p.pieces}</b> 件 · 合计 <b>${gM(p.total)}</b> ⟦coin⟧${p.bad.length?` <b class="negative">有 ${p.bad.length} 行没填好</b>`:''}`;
    g$('#gcSubmit').disabled=!p.pieces||p.bad.length>0||p.picks.length>60;
    if(p.picks.length>60)g$('#gcTotal').innerHTML+=' <b class="negative">一次最多折 60 件，请分两次</b>'};
  form.addEventListener('change',e=>{const n=e.target.dataset.gc;if(n!=null){const c=e.target.checked,q=el('gc-qty',n),a=el('gc-amt',n);q.disabled=a.disabled=!c;if(c&&!a.value)a.focus()}sum()});
  form.addEventListener('input',sum);sum();
  form.onsubmit=e=>{e.preventDefault();const p=plan(),op=String(new FormData(form).get('operator')||'').trim();if(!p.pieces||p.bad.length||!op)return;
    if(!confirm(`给 ${name} 发 ${gM(p.total)} ⟦coin⟧，抵 ${p.pieces} 件没配件的补装？`))return;
    localStorage.setItem('guildkit_operator',op);
    gRun(async()=>{const res=await gApi('gear-compensate',{member,category:cat,operator:op,picks:p.picks});
      const at=Date.now()/1000,idx=new Map(claims.map(c=>[c.id,c]));
      for(const q of p.picks){const c=idx.get(q.claim),r=c&&(c.data.items||[])[q.index];if(r)r.comp={amount:gearCompUnit(q.amount_m),by:op,at}}
      const sealed=new Set(res.sealed||[]);for(const c of claims)if(sealed.has(c.id)){c.status='done';c.done_by=op;c.done=at}
      g$('#dialog').close();gearPaint();gNotice(`已给 ${name} 发 ${gM(res.amount)} ⟦coin⟧（${res.pieces} 件）${sealed.size?`，${sealed.size} 条申请已全部折现并封存`:''}。${res.remembered?`已记住 ${res.remembered} 种装备的单价，以后自动估价（可在“装备单价”里改）。`:''}`);
      if(res.remembered)await gearReload()})};
}
// ---- 装备单价：导出模板 → 改“手动价” → 上传预览 → 确认生效。手动价优先于行情，行情刷新不覆盖 ----
const gPm=v=>v==null?'—':(v/1e6).toLocaleString('zh-CN',{maximumFractionDigits:6})+'m';
async function gearPricesModal(preview){
  const st=await gApi('gear-prices'),man=st.manual||[];
  const manRows=man.map(r=>`<tr><td><b>${gEsc(r.name)}</b><small>${gEsc(r.label)} · ${gEsc(r.grade)}</small></td><td class="num">${gPm(r.market||null)}</td><td class="num"><b>${gPm(r.manual)}</b></td><td><small>${gEsc(gOp(r.operator))}</small></td><td><button type="button" class="small" data-gp-clear="${gEsc(r.type)}">恢复行情价</button></td></tr>`).join('');
  const pv=preview?`<div class="gp-preview"><h4>上传预览 · 表里 ${preview.rows} 行，要改 <b>${preview.changes.length}</b> 条${preview.error_count?` · <span class="negative">${preview.error_count} 行有问题，会跳过</span>`:''}</h4>${preview.errors.length?`<ul class="gp-errors">${preview.errors.map(x=>`<li>${gEsc(x)}</li>`).join('')}</ul>`:''}${preview.changes.length?`<div class="gp-table"><table><thead><tr><th>装备</th><th>行情价</th><th>原手动价</th><th>改成</th></tr></thead><tbody>${preview.changes.map(c=>`<tr><td><b>${gEsc(c.name)}</b><small>${gEsc(c.label)} · ${gEsc(c.grade)}</small></td><td class="num">${gPm(c.market||null)}</td><td class="num">${gPm(c.old)}</td><td class="num"><b>${c.new==null?'恢复行情价':gPm(c.new)}</b></td></tr>`).join('')}</tbody></table></div><form id="gpApplyForm" class="gp-apply"><label class="field">经办人<input name="operator" required maxlength="60" value="${gEsc(localStorage.getItem('guildkit_operator')||'')}"></label><div class="actions"><button type="button" data-gp-discard>放弃</button><button class="primary">确认生效（${preview.changes.length} 条）</button></div></form>`:'<p class="note">和现在的手动价比，没有需要改的。</p>'}</div>`:'';
  if(g$('#dialog').open)g$('#dialog').close();      // 预览/生效后原地重画弹窗
  gModal(`<h2>装备单价</h2><p class="note">符合补装标准（DPS 等级≥9；坦克、奶妈、辅助和裂域斧、断水剑≥8；不含 7.3、8.3；披风只要 4.3）的装备单价共 <b>${st.total}</b> 种，其中 ${st.priced} 种查到了行情价，<b>${man.length}</b> 种设了手动价。手动价优先于行情，行情每 6 小时刷新也不会覆盖；补装估价、缺件折coin 默认金额、抽奖奖品估值都用它。</p>
  <div class="gp-steps"><div class="gp-step"><b>① 下载模板</b><span>每种装备一行，带系统行情价和来源。只改黄色的“手动价(m)”一列：填数字 = 用这个价，空着 = 用行情价。</span><button type="button" class="small primary" data-gp-download>下载 Excel 模板</button></div>
  <div class="gp-step"><b>② 上传修正好的表</b><span>先预览改动，确认后才生效。还没补装完成的申请会按新价重算，已封存的不改。</span><form id="gpUploadForm" class="gp-upload"><input id="gpFile" type="file" accept=".xlsx" required><button class="small">上传预览</button></form></div></div>
  ${pv}<h4>现在的手动价（${man.length}）</h4>${man.length?`<div class="gp-table"><table><thead><tr><th>装备</th><th>行情价</th><th>手动价</th><th>经办人</th><th></th></tr></thead><tbody>${manRows}</tbody></table></div>`:'<p class="note">还没有手动价。</p>'}<div class="actions"><button type="button" data-close>关闭</button></div>`);
  const dlg=g$('#dialog');
  g$('#gpUploadForm').onsubmit=e=>{e.preventDefault();const f=g$('#gpFile').files[0];if(!f)return;
    gRun(async()=>{const body=new FormData();body.append('file',f);const res=await fetch('/api/gear-price-upload',{method:'POST',body});const r=await res.json();if(!res.ok)throw Error(r.error||'读取失败');await gearPricesModal(r);gNotice('预览已生成，确认前不会改单价。')})};
  const ap=g$('#gpApplyForm');if(ap)ap.onsubmit=e=>{e.preventDefault();const op=String(new FormData(ap).get('operator')||'').trim();if(!op)return;localStorage.setItem('guildkit_operator',op);
    gRun(async()=>{const r=await gApi('gear-price-apply',{operator:op,changes:preview.changes.map(c=>({type:c.type,price_m:c.new==null?null:String(c.new/1e6)}))});await gearPricesModal();await gearReload();gNotice(`单价已生效：设置 ${r.set} 条、恢复行情价 ${r.cleared} 条，重算了 ${r.claims} 条未完成的补装申请。`)})};
  dlg.querySelector('[data-gp-download]').onclick=()=>{location.href='/api/gear-price-template'};      // 返回的是附件，页面不会跳走
  dlg.querySelector('[data-gp-discard]')?.addEventListener('click',()=>gRun(()=>gearPricesModal()));
  dlg.querySelectorAll('[data-gp-clear]').forEach(b=>b.onclick=()=>{const r=man.find(x=>x.type===b.dataset.gpClear);if(!r||!confirm(`${r.name} ${r.grade} 恢复成行情价（${gPm(r.market||null)}）？`))return;const op=gearOperatorGet();if(!op)return;
    gRun(async()=>{const x=await gApi('gear-price-apply',{operator:op,changes:[{type:r.type,price_m:null}]});await gearPricesModal();await gearReload();gNotice(`${r.name} 已恢复行情价，重算了 ${x.claims} 条未完成的补装申请。`)})});
}
const GSTD_SLOTS=[['MainHand','主手'],['OffHand','副手'],['Head','头盔'],['Armor','衣服'],['Shoes','鞋子'],['Cape','披风']];
async function gearStandardModal(){
  const st=await gApi('gear-standard');
  const cell=(cat,slot)=>{const c=(st.caps[cat]||{})[slot],g=c?c.tier+c.ench:0;
    return `<td><select name="g-${cat}-${slot}"><option value="">不限</option>${[4,5,6,7,8,9,10,11,12].map(n=>`<option value="${n}"${g===n?' selected':''}>${n}</option>`).join('')}</select></td>`};
  const rows=GCATS.map(([k,l])=>`<tr><th>${l}</th>${GSTD_SLOTS.map(([s])=>cell(k,s)).join('')}</tr>`).join('');
  gModal(`<h2>补装标准</h2><p class="note">给每个位置的每个部位设最高补到什么品阶和附魔：直接选等级数字：等级 = 品阶 + 附魔，比如 8.1、7.2、6.3、5.4 都是 9，4.3、5.2、7.0 都是 7。成员穿的等级超过你选的数字就降到这个数字（尽量保持原品阶只降附魔，比如选 9：穿 8.3 补 8.1，穿 7.4 补 7.2）；不超过的照实际穿的补；选“不限”就不降级。启用后，新提交的申请和还没核验的申请按标准算，已核验的不改。</p><form id="gearStdForm"><label class="field" style="display:flex;gap:8px;align-items:center"><input type="checkbox" name="enabled"${st.enabled?' checked':''}> 启用补装标准（默认关闭，关闭时按成员实际穿的装备）</label><div style="overflow:auto"><table><thead><tr><th>位置</th>${GSTD_SLOTS.map(([,n])=>`<th>${n}</th>`).join('')}</tr></thead><tbody>${rows}</tbody></table></div><label class="field">经办人<input name="operator" required maxlength="60" value="${gEsc(localStorage.getItem('guildkit_operator')||'')}"></label><div class="actions"><button type="button" data-close>取消</button><button class="primary">保存</button></div></form>`);
  g$('#gearStdForm').onsubmit=e=>{e.preventDefault();const f=new FormData(e.target),op=String(f.get('operator')||'').trim();localStorage.setItem('guildkit_operator',op);
    const caps={};for(const [k] of GCATS){caps[k]={};for(const [s] of GSTD_SLOTS){const grade=f.get(`g-${k}-${s}`);if(grade)caps[k][s]={grade:+grade}}}
    gRun(async()=>{const r=await gApi('gear-standard',{enabled:f.get('enabled')==='on',caps,operator:op});g$('#dialog').close();await gearReload();gNotice(`补装标准已${r.enabled?'启用':'关闭'}，重算了 ${r.updated} 条待核验申请。`)})};
}
async function loadGear(){try{gearState=await gApi('state');gearError=''}catch(e){gearError=e.message}gRender();gnLoad()}
/* ---- 补装公告：成员补装页顶部的“补装规则 / 补装箱位置”，默认折叠 ---- */
let gn=null,gnErr='',gnOpen=false;
async function gnLoad(){try{gn=await gApi('gear-notice');gnErr=''}catch(e){gnErr=e.message}gnPaint()}
function gnPaint(){const el=g$('#gearNotice');if(el)el.innerHTML=gnHtml()}
function gnHtml(){
  const head=gn?`${gn.rules?.trim()?'规则已填写':'规则未填写'} · 位置图 ${gn.images.length} 张${gn.updated?' · 更新于 '+new Date(gn.updated*1000).toLocaleString('zh-CN',{hour12:false}):''}`:(gnErr?'读取失败':'正在读取…');
  let body='';
  if(gnErr)body=`<p class="note negative">${gEsc(gnErr)}</p>`;
  else if(gn)body=`<div class="gn-sec"><div class="gn-h"><b>补装规则</b><button type="button" data-gn-rules>编辑规则</button></div>${gn.rules?.trim()?`<pre class="gn-rules">${gEsc(gn.rules)}</pre>`:'<p class="note">还没有填写。成员端不会显示“补装规则”入口。</p>'}</div>`
   +`<div class="gn-sec"><div class="gn-h"><b>补装箱位置图</b><label class="button gn-up">上传图片<input type="file" accept="image/*" multiple data-gn-file hidden></label><small>最多 8 张，自动压缩；也可以直接粘贴截图</small></div>`
   +(gn.images.length?`<ul class="gn-imgs">${gn.images.map((m,i)=>`<li><img src="${m.src}" alt="" data-gn-view="${m.id}"><input value="${gEsc(m.caption)}" maxlength="60" placeholder="说明，如：岛屋二楼左侧箱子" data-gn-cap="${m.id}"><div class="gn-ops"><button type="button" data-gn-move="${m.id}" data-d="-1" ${i?'':'disabled'}>前移</button><button type="button" data-gn-move="${m.id}" data-d="1" ${i<gn.images.length-1?'':'disabled'}>后移</button><button type="button" class="danger" data-gn-del="${m.id}">删除</button></div></li>`).join('')}</ul>`:'<p class="note">还没有图片。成员端不会显示“补装箱位置”入口。</p>')+`</div>`;
  return `<details class="panel gn" ${gnOpen?'open':''} data-gn-box><summary><b>补装公告</b><span>成员补装页顶部的规则和补装箱位置图 · ${head}</span></summary><div class="gn-body">${body}</div></details>`;
}
function gnCompress(file){return new Promise((ok,no)=>{const r=new FileReader();r.onerror=()=>no(Error('读取图片失败。'));r.onload=()=>{const img=new Image();img.onload=()=>{try{let max=1800,q=.86,data='';for(let n=0;n<5;n++){const k=Math.min(1,max/Math.max(img.width,img.height)),c=document.createElement('canvas');c.width=Math.max(1,Math.round(img.width*k));c.height=Math.max(1,Math.round(img.height*k));const x=c.getContext('2d');x.fillStyle='#fff';x.fillRect(0,0,c.width,c.height);x.drawImage(img,0,0,c.width,c.height);data=c.toDataURL('image/jpeg',q);if(data.length*.75<850*1024)break;max*=.8;q=Math.max(.6,q-.08)}ok(data)}catch(e){no(e)}};img.onerror=()=>no(Error('这张图片无法解码，请换一张。'));img.src=r.result};r.readAsDataURL(file)})}
async function gnUpload(files){for(const f of files){const image=await gnCompress(f);gn=await gApi('gear-notice',{action:'add',image,caption:''})}gnOpen=true;gnPaint();gNotice('补装箱位置图已上传，成员端马上可见。')}
function gnBind(){
  const root=g$('#gearNotice');if(!root||root.dataset.bound)return;root.dataset.bound='1';
  root.addEventListener('toggle',e=>{if(e.target.matches('[data-gn-box]'))gnOpen=e.target.open},true);
  root.addEventListener('change',e=>{
    const f=e.target.closest('[data-gn-file]');if(f){const files=[...f.files];f.value='';if(files.length)gRun(()=>gnUpload(files));return}
    const c=e.target.closest('[data-gn-cap]');if(c)gRun(async()=>{gn=await gApi('gear-notice',{action:'edit',id:c.dataset.gnCap,caption:c.value});gnPaint();gNotice('说明已保存。')});
  });
  root.addEventListener('paste',e=>{if(!gnOpen||e.target.closest('input,textarea'))return;const files=auClipboardFiles(e);if(files.length){e.preventDefault();gRun(()=>gnUpload(files))}});
  root.addEventListener('click',e=>{
    if(e.target.closest('[data-gn-rules]')){
      gModal(`<h2>编辑补装规则</h2><p class="note">成员在补装页顶部点“补装规则”展开看到。每行一条，空行分段；清空后成员端不显示这个入口。</p><form id="gnRulesForm"><textarea name="rules" rows="16" maxlength="4000" style="width:100%">${gEsc(gn.rules||'')}</textarea><div class="actions"><button type="button" class="secondary" value="cancel" onclick="this.closest('dialog').close()">取消</button><button>保存</button></div></form>`);
      g$('#gnRulesForm').onsubmit=ev=>{ev.preventDefault();const rules=new FormData(ev.target).get('rules');gRun(async()=>{gn=await gApi('gear-notice',{action:'rules',rules});g$('#dialog').close();gnPaint();gNotice('补装规则已保存，成员端马上可见。')})};return}
    const mv=e.target.closest('[data-gn-move]');if(mv){gRun(async()=>{gn=await gApi('gear-notice',{action:'edit',id:mv.dataset.gnMove,move:+mv.dataset.d});gnPaint()});return}
    const del=e.target.closest('[data-gn-del]');if(del){if(!confirm('删除这张补装箱位置图？'))return;gRun(async()=>{gn=await gApi('gear-notice',{action:'edit',id:del.dataset.gnDel,delete:true});gnPaint();gNotice('已删除。')});return}
    const v=e.target.closest('[data-gn-view]');if(v){gModal(`<h2>查看图片</h2><p><img src="${v.src}" style="max-width:100%;max-height:75vh"></p>`)}
  });
}
// ---- 补装视频：成员按位置贴对局视频，管理员看过后通过/驳回并标注（武器、评价、标签、点评）；需要视频的位置要有通过的视频才能申请补装 ----
const gv={d:null,status:'pending',q:'',err:'',loading:false};
const GV_ST=[['pending','待审核'],['approved','已通过'],['rejected','已驳回'],['all','全部']];
// 复盘：独立页面（成员贴对局视频，管理员审核标注；按位置可要求先交视频才能申请补装）
function reviewPage(){return `<div id="reviewRoot">`+gPanel('复盘视频审核',`<div id="gearVideos">${gvHtml()}</div>`)+`</div>`}
async function loadReview(){await gvLoad()}
function reviewBind(){
  const root=g$('#reviewRoot');if(!root)return;
  root.addEventListener('click',e=>{
    const gst=e.target.closest('[data-gv-st]');if(gst){gv.status=gst.dataset.gvSt;gvLoad();return}
    if(e.target.closest('[data-gv-reload]')){gvLoad();return}
    if(e.target.closest('[data-gv-rules]')){gvRulesModal();return}
    const grv=e.target.closest('[data-gv-review]');if(grv){gvReviewModal(grv.dataset.gvReview);return}
  });
  root.addEventListener('submit',e=>{const f=e.target.closest('[data-gv-search]');if(!f)return;e.preventDefault();gv.q=String(f.q.value||'').trim();gvLoad()});
}
async function gvLoad(){
  gv.loading=true;gvPaint();
  try{gv.d=await gApi('gear-videos?status='+encodeURIComponent(gv.status)+'&q='+encodeURIComponent(gv.q));gv.err=''}catch(e){gv.err=e.message}
  gv.loading=false;gvPaint();
}
function gvPaint(){const el=g$('#gearVideos');if(el)el.innerHTML=gvHtml()}
const gvHost=u=>{try{return new URL(u).hostname.replace(/^www\./,'')}catch(e){return ''}};
function gvHtml(){
  if(gv.err)return `<p class="note negative">${gEsc(gv.err)}</p><button type="button" class="small" data-gv-reload>重试</button>`;
  const d=gv.d;if(!d)return '<p class="note">正在读取…</p>';
  const lt=t=>new Date(t*1000).toLocaleString('zh-CN',{month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hour12:false});
  const rules=GCATS.map(([k,l])=>{const lu=d.rules[k]&&d.launches&&d.launches[k];return `<span class="gv-rule${d.rules[k]?' on':''}">${l} ${d.rules[k]?'要视频':'不要'}${lu&&lu*1000>Date.now()?` <small>全员开放至 ${lt(lu)}</small>`:''}</span>`}).join('');
  const n=d.nums||{};
  const chips=GV_ST.map(([k,l])=>`<button type="button" class="gear-day${gv.status===k?' on':''}" data-gv-st="${k}">${l}${k==='all'?'':`<b>${d.counts[k]||0}</b>`}</button>`).join('');
  const W=Object.fromEntries(d.weapons.map(w=>[w.id,w.name]));
  const row=v=>`<tr class="gv-${v.status}"><td><b>${gEsc(v.name)}</b><small>${gearClock(v.created)}</small></td><td>${gEsc(GCATLABEL[v.category]||v.category)}</td>
    <td class="gv-url"><a href="${gEsc(v.url)}" target="_blank" rel="noopener noreferrer">${gEsc(gvHost(v.url)||'链接')} ↗</a>${v.note?`<small>${gEsc(v.note)}</small>`:''}</td>
    <td>${v.status==='pending'?'<em class="gv-st p">待审核</em>':v.status==='approved'?`<em class="gv-st a">${gEsc(v.grade_name)}</em>${v.weapon?`<small>${gEsc(W[v.weapon]||v.weapon)}</small>`:''}${(v.tags||[]).length?`<small>${v.tags.map(t=>'#'+gEsc(t)).join(' ')}</small>`:''}`:'<em class="gv-st r">已驳回</em>'}${v.comment?`<small class="gv-cm" title="${gEsc(v.comment)}">${gEsc(v.comment)}</small>`:''}${v.oc?`<small class="gv-oc">已发 ${Number(v.oc).toLocaleString()} OC</small>`:''}${v.comments?`<small class="gv-ncm">💬 ${v.comments} 条成员评论</small>`:''}</td>
    <td>${v.reviewer?`<small>${gEsc(v.reviewer)}<br>${gearClock(v.reviewed)}</small>`:''}</td>
    <td><button type="button" class="small ${v.status==='pending'?'primary':''}" data-gv-review="${gEsc(v.id)}">${v.status==='pending'?'审核标注':'修改'}</button></td></tr>`;
  const list=d.rows.length?`<div class="gv-scroll"><table class="gv-table"><thead><tr><th>成员 / 提交</th><th>位置</th><th>视频</th><th>标注</th><th>经办</th><th></th></tr></thead><tbody>${d.rows.map(row).join('')}</tbody></table></div>`:'<p class="note">这里没有视频。</p>';
  return `<div class="gv-top"><div class="gv-rules">${rules}<span class="note">通过的视频覆盖提交前 ${d.grace_hours??48} 小时到提交后 ${d.days} 天${n.low_score?`（DPS 低于 ${n.low_score} 分只开 ${n.low_days??7} 天）`:''}；${(n.temp_days??3)?`审核中先开 ${n.temp_days??3} 天`:`没审核也覆盖提交前 ${d.grace_hours??48} 小时`}；新人第一次 MASS 起开放 ${n.newbie_days??7} 天；到期前 ${n.remind_hours??48} 小时⟦bot⟧私信提醒${(n.bomb_exempt??1)?'；炸弹队不需要视频':''}${n.per_ticket&&GCATS.some(([k])=>(d.rewards||{})[k])?`；${GCATS.filter(([k])=>(d.rewards||{})[k]).map(([,l])=>l).join('/')}每通过 ${n.per_ticket} 条送 1 张券`:''}${(d.oc_tiers||[]).some(t=>t[1])?`；评分${(d.oc_tiers||[]).filter(t=>t[1]).map(t=>` ${t[0]} 分以上 ${Number(t[1]).toLocaleString()} OC`).join('、')}`:''}</span><button type="button" class="small" data-gv-rules>视频规则</button></div>
   <div class="gear-days">${chips}<form class="gv-search" data-gv-search><input type="search" name="q" value="${gEsc(gv.q)}" placeholder="按游戏 ID 搜"><button type="submit" class="small">搜索</button></form><button type="button" class="small" data-gv-reload>${gv.loading?'读取中…':'刷新'}</button></div></div>${list}`;
}
function gvRulesModal(){
  const d=gv.d;if(!d)return;
  gModal(`<h2>补装视频规则</h2><p class="note">勾选的位置，成员要先在“复盘”提交对局视频才能申请这个位置的补装：提交后先临时开放几天，审核通过后按解锁天数开放，驳回立即收回。新勾选一个位置时，所有人从今天起先开放“新人开放天数”这么多天。没勾选的位置照旧可以直接申请；已提交的补装申请不受影响。</p>
   <form id="gvRulesForm"><div class="gv-checks">${GCATS.map(([k,l])=>`<label><input type="checkbox" name="r-${k}" ${d.rules[k]?'checked':''}> ${l}</label>`).join('')}</div>
   <label class="field">一条通过的视频解锁多少天（1～90）<input name="days" type="number" min="1" max="90" required value="${d.days}"></label>
   <label class="field">提交后、审核前临时开放多少天（0～14；0 表示没审核只管提交前 ${d.grace_hours??48} 小时内的死亡）<input name="temp_days" type="number" min="0" max="14" required value="${(d.nums||{}).temp_days??3}"></label>
   <label class="field">DPS 视频低于几分算低分（0～10，不含这个分数；0 表示不区分）<input name="low_score" type="number" min="0" max="10" required value="${(d.nums||{}).low_score??6}"></label>
   <label class="field">DPS 低分视频解锁多少天（1～90）<input name="low_days" type="number" min="1" max="90" required value="${(d.nums||{}).low_days??7}"></label>
   <label class="field">新人开放天数：从第一次参加 MASS 起；新勾选位置时全员也开放这么多天（0～60）<input name="newbie_days" type="number" min="0" max="60" required value="${(d.nums||{}).newbie_days??7}"></label>
   <label class="gv-bomb"><input type="checkbox" name="bomb_exempt" ${(d.nums||{}).bomb_exempt??1?'checked':''}> 炸弹队（BS）不需要视频：死亡发生在他被排进炸弹队的那场 MASS 里，就不检查视频</label>
   <div class="field"><span>交视频送抽卡券的位置（审核通过才算）</span><div class="gv-checks">${GCATS.map(([k,l])=>`<label><input type="checkbox" name="w-${k}" ${(d.rewards||{})[k]?'checked':''}> ${l}</label>`).join('')}</div></div>
   <label class="field">每通过几条视频送 1 张抽卡券（0～20，0 表示不送）<input name="per_ticket" type="number" min="0" max="20" required value="${(d.nums||{}).per_ticket??2}"></label>
   <div class="field"><span>评分另发 OC（写入该成员虹吸库存；取够得着的最高一档；每条视频只发一次，之后改分不补不扣；分数留空的行不算）</span><div class="gv-octiers">${[0,1,2,3,4].map(i=>{const t=(d.oc_tiers||[])[i]||['',''];return `<label>≥ <input name="ocs-${i}" type="number" min="1" max="10" value="${t[0]}"> 分 → <input name="oca-${i}" type="number" min="0" max="1000000" value="${t[1]}"> OC</label>`}).join('')}</div></div>
   <label class="field">到期前多少小时⟦bot⟧私信提醒（0～240，0 表示不提醒）<input name="remind_hours" type="number" min="0" max="240" required value="${(d.nums||{}).remind_hours??48}"></label>
   <div class="actions"><button type="button" data-close>取消</button><button class="primary">保存</button></div></form>`);
  g$('#gvRulesForm').onsubmit=e=>{e.preventDefault();const f=new FormData(e.target),rules={};for(const [k] of GCATS)rules[k]=f.get('r-'+k)==='on';
    gRun(async()=>{const rewards={};for(const [k] of GCATS)rewards[k]=f.get('w-'+k)==='on';const oc_tiers=[0,1,2,3,4].filter(i=>String(f.get('ocs-'+i)||'').trim()).map(i=>[+f.get('ocs-'+i),+f.get('oca-'+i)||0]);const r=await gApi('gear-video-rules',{rules,rewards,oc_tiers,days:+f.get('days'),nums:{temp_days:+f.get('temp_days'),newbie_days:+f.get('newbie_days'),remind_hours:+f.get('remind_hours'),per_ticket:+f.get('per_ticket'),low_score:+f.get('low_score'),low_days:+f.get('low_days'),bomb_exempt:f.get('bomb_exempt')==='on'?1:0}});Object.assign(gv.d,r);g$('#dialog').close();gvPaint();gNotice('补装视频规则已保存。')})};
}
function gvReviewModal(id){
  const d=gv.d,v=d&&d.rows.find(x=>x.id===id);if(!v)return;
  const grades=[...d.grades].sort((a,b)=>+a.id-+b.id).map(g=>`<label class="gv-score"><input type="radio" name="grade" value="${g.id}" ${v.grade===g.id?'checked':''}><b>${g.id}</b></label>`).join('');
  const ocOf=g=>Math.max(0,...(d.oc_tiers||[]).filter(t=>+g>=t[0]).map(t=>t[1]));
  const fit=w=>v.category==='t10'||(w.roles||[]).includes(v.category),fam={['常用于'+(GCATLABEL[v.category]||'')]:d.weapons.filter(fit)};for(const w of d.weapons)if(!fit(w))(fam[w.family]=fam[w.family]||[]).push(w);
  const wsel=`<select name="weapon"><option value="">不标武器</option>${Object.entries(fam).map(([f,ws])=>`<optgroup label="${gEsc(f)}">${ws.map(w=>`<option value="${w.id}" ${v.weapon===w.id?'selected':''}>${gEsc(w.name)} · ${gEsc(w.en)}</option>`).join('')}</optgroup>`).join('')}</select>`;
  gModal(`<h2>审核 ${gEsc(v.name)} 的补装视频</h2><p class="note">${gEsc(GCATLABEL[v.category]||v.category)} · 提交于 ${gearClock(v.created)} · <a href="${gEsc(v.url)}" target="_blank" rel="noopener noreferrer">打开视频 ↗</a>${v.note?`<br>成员备注：${gEsc(v.note)}`:''}</p>
   <form id="gvReviewForm"><div class="field"><span>武器</span><input type="search" class="gv-wq" placeholder="搜武器：中文或英文名，回车选第一个" autocomplete="off"><small class="gv-wn"></small><div class="gv-wres"></div>${wsel}</div>
   <div class="field"><span>评分（1–10 分）${v.grade&&!/^\d+$/.test(v.grade)?` <small>原评价：${gEsc(v.grade_name)}（旧标签，重新保存要改成分数）</small>`:''}</span><div class="gv-grades gv-scores">${grades}</div></div>
   <label class="field">标签（逗号或空格分隔，最多 6 个，成员在复盘大厅里能按标签筛）<input name="tags" maxlength="100" value="${gEsc((v.tags||[]).join(' '))}" placeholder="例如：开团 走位 控场"></label>
   <label class="field gv-cmf">点评（驳回时写原因，成员能看到）<textarea name="comment" maxlength="1000" rows="7">${gEsc(v.comment||'')}</textarea><small class="gv-cmn"></small></label>
   <p class="note gv-ocf"></p>
   ${v.status==='approved'?`<div class="field"><span>成员评论 <small class="gv-cmts-n">${v.comments||0}</small></span><ul class="gv-cmts"><li class="note">${v.comments?'读取中…':'还没有成员评论。'}</li></ul></div>`:''}
   <label class="field">经办人<input name="operator" required maxlength="40" value="${gEsc(localStorage.getItem('guildkit_operator')||'')}"></label>
   <p class="note">通过后：这条视频进复盘大厅全公会可见，并为该成员解锁${gEsc(GCATLABEL[v.category]||'')}位置补装${(d.rewards||{})[v.category]&&(d.nums||{}).per_ticket?`；按“每通过 ${d.nums.per_ticket} 条送 1 张抽卡券”计入送券进度（每条只算一次，之后驳回也不收回）`:''}。驳回后：不解锁，只有本人看得到。</p>
   <div class="actions"><button type="button" data-close>取消</button><button type="submit" value="reject" class="danger">驳回</button><button type="submit" value="approve" class="primary">通过并保存标注</button></div></form>`);
  {const ta=g$('#gvReviewForm textarea[name=comment]'),cn=g$('#gvReviewForm .gv-cmn'),upd=()=>{cn.textContent=`${ta.value.length} / 1000`};ta.addEventListener('input',upd);upd();
   const q=g$('#gvReviewForm .gv-wq'),sel=g$('#gvReviewForm select[name=weapon]'),wn=g$('#gvReviewForm .gv-wn'),wr=g$('#gvReviewForm .gv-wres'),norm=x=>String(x||'').toLowerCase().replace(/\s+/g,'');
   const filt=()=>{const k=norm(q.value);let n=0,first=null;for(const o of sel.querySelectorAll('option')){if(!o.value){o.hidden=false;continue}const hit=!k||norm(o.textContent).includes(k);o.hidden=!hit;if(hit){n++;first=first||o}}for(const g of sel.querySelectorAll('optgroup'))g.hidden=![...g.children].some(o=>!o.hidden);wn.textContent=k?(n?`找到 ${n} 把`:'没找到，换个写法试试'):'';if(k&&first&&(!sel.value||sel.selectedOptions[0].hidden))sel.value=first.value;const hits=k?[...sel.querySelectorAll('option')].filter(o=>o.value&&!o.hidden).slice(0,12):[];wr.innerHTML=hits.map(o=>`<button type="button" class="gv-wpick${o.value===sel.value?' on':''}" data-w="${gEsc(o.value)}">${gEsc(o.textContent)}</button>`).join('');return first};
   wr.addEventListener('click',e=>{const b=e.target.closest('[data-w]');if(!b)return;sel.value=b.dataset.w;wr.querySelectorAll('.gv-wpick').forEach(x=>x.classList.toggle('on',x===b))});
   q.addEventListener('input',filt);q.addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();const f=filt();if(f)sel.value=f.value}});}
  g$('#gvReviewForm').onsubmit=e=>{e.preventDefault();const f=new FormData(e.target),op=String(f.get('operator')||'').trim(),action=e.submitter&&e.submitter.value||'approve';localStorage.setItem('guildkit_operator',op);
    const oc=action==='approve'&&!v.oc?ocOf(f.get('grade')):0;if(oc&&!confirm(`${f.get('grade')} 分，按档位给 ${v.name} 发 ${oc.toLocaleString()} OC，写入虹吸库存？每条视频只发一次。`))return;
    gRun(async()=>{const r=await gApi('gear-video-review',{id,action,operator:op,weapon:f.get('weapon')||'',grade:f.get('grade')||'',tags:String(f.get('tags')||''),comment:String(f.get('comment')||'')});g$('#dialog').close();await gvLoad();
      const rw=r.reward||{},t=rw.ticket;gNotice(action==='approve'?'已通过，视频进入复盘大厅。'+(t?(t.got?' 送出 1 张抽卡券。':` 送券进度 ${t.count%t.per}/${t.per}。`):'')+(rw.oc&&!v.oc?` 已发 ${Number(rw.oc).toLocaleString()} OC。`:''):'已驳回。')})};
  if(v.status==='approved'&&v.comments){const ul=g$('#gvReviewForm .gv-cmts'),paint=rows=>{g$('#gvReviewForm .gv-cmts-n').textContent=rows.length;v.comments=rows.length;ul.innerHTML=rows.length?rows.map(r=>`<li><div><b>${gEsc(r.name)}</b><small>${gearClock(r.created)}</small><button type="button" class="small danger" data-gv-cdel="${gEsc(r.id)}">删除</button></div><p>${gEsc(r.text)}</p></li>`).join(''):'<li class="note">还没有成员评论。</li>'};
   gApi('gear-video-comments?id='+encodeURIComponent(id)).then(d=>paint(d.rows||[])).catch(e=>{ul.innerHTML=`<li class="note">${gEsc(e.message||'读取失败')}</li>`});
   ul.addEventListener('click',e=>{const b=e.target.closest('[data-gv-cdel]');if(!b)return;const op=String(g$('#gvReviewForm input[name=operator]').value||'').trim();if(!op){alert('先填经办人。');return}if(!confirm('删除这条成员评论？成员那边会看不到。'))return;gRun(async()=>{const d=await gApi('gear-video-comment-delete',{id:b.dataset.gvCdel,operator:op});paint(d.rows||[]);gvPaint();gNotice('已删除这条评论。')})});}
  const syncOc=()=>{const g=(g$('#gvReviewForm input[name=grade]:checked')||{}).value,box=g$('#gvReviewForm .gv-ocf');if(!box)return;const n=g?ocOf(g):0;box.textContent=v.oc?`这条视频已发 ${Number(v.oc).toLocaleString()} OC，改分不补不扣。`:!g?'选好分数后显示要发的 OC。':n?`通过后按 ${g} 分自动发 ${n.toLocaleString()} OC，写入虹吸库存。`:`${g} 分不发 OC。`};
  g$('#gvReviewForm').addEventListener('change',e=>{if(e.target.name==='grade')syncOc()});syncOc();
}
async function gearReload(){gearState=await gApi('state');gearPaint()}
function gearBind(){
  gnBind();
  const root=g$('#gearRoot');if(!root)return;
  root.addEventListener('click',e=>{
    const tab=e.target.closest('[data-gear-tab]');if(tab){gearCat=tab.dataset.gearTab;gearPaint();return}
    if(e.target.closest('[data-gear-search-clear]')){gearQ='';gearFound=null;gearPaint();return}
    const day=e.target.closest('[data-gear-day]');if(day){gearDay=day.dataset.gearDay;gearPaint();return}
    if(e.target.closest('[data-gear-reload]')){gRun(gearReload);return}
    if(e.target.closest('[data-gear-standard]')){gRun(gearStandardModal);return}
    if(e.target.closest('[data-gear-prices]')){gRun(gearPricesModal);return}
    const b=e.target.closest('[data-gear-act]');if(!b)return;
    e.preventDefault();e.stopPropagation();      // 按钮在 <summary> 里，别触发展开/收起
    const act=b.dataset.gearAct;
    if(act==='approve')gRun(()=>gearApprove(b.dataset.id));
    else if(act==='reject')gearRejectModal(b.dataset.id);
    else if(act==='complete')gRun(()=>gearComplete(b.dataset.member,b.dataset.cat,b.dataset.name,b.dataset.n));
    else if(act==='compensate')gearCompensateModal(b.dataset.member,b.dataset.cat);
  });
  // 输入时联想 ID：停顿 180ms 再查；上下键选、回车查、Esc 关
  let sugTimer=0,sugSeq=0;
  const sugBox=()=>g$('.gear-sug'),sugHide=()=>{const b=sugBox();if(b){b.hidden=true;b.innerHTML=''}};
  const sugGo=name=>{const f=g$('[data-gear-search]');if(!f)return;f.q.value=name;sugHide();f.requestSubmit()};
  root.addEventListener('input',e=>{
    if(!e.target.matches('[data-gear-q]'))return;
    clearTimeout(sugTimer);const q=e.target.value.trim();if(!q){sugHide();return}
    const seq=++sugSeq;
    sugTimer=setTimeout(async()=>{try{
      const res=await gApi('gear-names?q='+encodeURIComponent(q));if(seq!==sugSeq)return;
      const b=sugBox();if(!b)return;const list=res.names||[];
      if(!list.length){b.innerHTML='<span class="gear-sug-none">没有这个 ID 的补装记录</span>';b.hidden=false;return}
      b.innerHTML=list.map((x,i)=>`<button type="button" class="gear-sug-item${i?'':' on'}" data-gear-sug="${gEsc(x.name)}"><b>${gEsc(x.name)}</b><small>${x.count} 条</small></button>`).join('');b.hidden=false;
    }catch(err){}},180);
  });
  root.addEventListener('keydown',e=>{
    if(!e.target.matches('[data-gear-q]'))return;const b=sugBox();if(!b||b.hidden)return;
    const items=[...b.querySelectorAll('.gear-sug-item')],i=items.findIndex(x=>x.classList.contains('on'));
    if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();if(!items.length)return;const n=(i+(e.key==='ArrowDown'?1:-1)+items.length)%items.length;items.forEach((x,k)=>x.classList.toggle('on',k===n));items[n].scrollIntoView({block:'nearest'})}
    else if(e.key==='Enter'&&i>=0){e.preventDefault();sugGo(items[i].dataset.gearSug)}
    else if(e.key==='Escape')sugHide();
  });
  root.addEventListener('mousedown',e=>{const it=e.target.closest('[data-gear-sug]');if(it){e.preventDefault();sugGo(it.dataset.gearSug)}});
  root.addEventListener('focusout',e=>{if(e.target.matches('[data-gear-q]'))setTimeout(sugHide,120)});
  root.addEventListener('submit',e=>{
    const f=e.target.closest('[data-gear-search]');if(!f)return;e.preventDefault();
    const q=f.q.value.trim();if(!q){gearQ='';gearFound=null;gearPaint();return}
    gRun(async()=>{const res=await gApi('gear-search?q='+encodeURIComponent(q));gearQ=q;gearFound=res.claims||[];gearPaint();
      const el=g$('#gearFound');if(el)el.scrollIntoView({behavior:'smooth',block:'start'})});
  });
  root.addEventListener('change',e=>{
    if(e.target.matches('[data-gear-status]')){gearStatus=e.target.value;gearPaint()}
    else if(e.target.matches('[data-gear-move]')){const id=e.target.dataset.gearMove,cat=e.target.value,op=gearOperatorGet();if(!op){gearPaint();return}
      gRun(async()=>{await gApi('gear-move',{id,category:cat,operator:op});const c=gearFind(id);if(c)c.data.category=cat;gearPaint();gNotice('已改到 '+(GCATLABEL[cat]||cat)+'。')})}
  });
  root.addEventListener('toggle',e=>{const d=e.target;if(d.matches&&d.matches('details.gm')){if(d.open)gearOpen.add(d.dataset.key);else gearOpen.delete(d.dataset.key)}
    else if(d.matches&&d.matches('details.gc2-more')){if(d.open)gearLess.delete(d.dataset.more);else gearLess.add(d.dataset.more)}},true);
}

// ===== 补装箱：位图表格（每个房间 14 个箱子，一格一个 ID，输入支持近似匹配）=====
let boxesData=null,boxesError='',boxesTimer=null;
const BOX_COLORS=['#9bd5f4','#fbd5dd','#fff3c4','#bfe4fb','#e3c3f5','#ffe28a'];
function boxesCellHtml(room,c){
  const text=c.state==='member'?c.name:(c.label||''),hint=c.state==='unmatched'?'名册里没匹配到这个名字，请改成正确的 ID':c.state==='empty'?'空箱子：输入 ID':'';
  return `<div class="rb-row rb-${c.state}" data-room="${gEsc(room)}" data-slot="${c.slot}"><span class="rb-no">${gEsc(room)}${c.slot}</span><input class="rb-input" data-rb-input data-orig="${gEsc(text)}" value="${gEsc(text)}" placeholder="空" autocomplete="off" spellcheck="false" title="${gEsc(hint)}" maxlength="60"><div class="rb-sug" hidden></div></div>`;
}
function boxesGridHtml(){
  return boxesData.rooms.map((r,i)=>`<section class="rb-room"><header class="rb-head" style="background:${BOX_COLORS[i%BOX_COLORS.length]}">${gEsc(r.room)}房间<small>${r.cells.filter(c=>c.state!=='empty').length}/${boxesData.size}</small></header>${r.cells.map(c=>boxesCellHtml(r.room,c)).join('')}</section>`).join('');
}
function boxesInfoHtml(){
  const d=boxesData,notes=d.notes.length?`<div class="rb-notes"><b>导入位图时需要你处理的：</b><ul>${d.notes.map(n=>`<li>${gEsc(n.text)}</li>`).join('')}</ul><button type="button" class="small" data-rb-notes-clear>知道了，清除这些提示</button></div>`:'';
  const un=d.unboxed.length?`<div class="rb-unboxed"><b>在会但还没有箱子的成员（${d.unboxed.length}）：</b> ${d.unboxed.map(m=>`<span class="rb-chip">${gEsc(m.name)}</span>`).join('')}<p class="note">导入位图时已经在会、但位图里没有他们的，不会被自动塞箱子；需要的话在上面的空格里输入他的 ID。之后新入会的成员，注册⟦bot⟧网站后会自动分到最靠前的空箱子。</p></div>`:'';
  return `<p class="note">每个房间 14 个箱子，一格只能填一个 ID；输入时会按近似 ID 给出候选，选中即可。箱子填好后，成员网站和成员名册里会在 ID 右边显示（补装箱编号 A4）。成员退会，箱子自动清空；新成员入会后，在⟦bot⟧网站注册完成时自动分到最靠前的空箱子，所有房间都满了才会自动开新房间。已用 ${d.used}/${d.total}。</p>${notes}${un}`;
}
const boxesOperator=()=>{try{return localStorage.getItem('guildkit_operator')||'管理员'}catch{return '管理员'}};
const boxesClock=ts=>ts?new Date(ts*1000).toLocaleString('zh-CN',{timeZone:'Asia/Shanghai',hour12:false,year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit'}):'';
function boxesLogHtml(){
  const rows=(boxesData&&boxesData.log)||[];
  if(!rows.length)return '<p class="note">还没有编号调整记录。从现在起，自动分箱、退会清箱、手动放入、搬箱和清空都会记在这里，方便你在游戏里对照配置 ID。</p>';
  const tone={auto_assign:'#1f8a5b',auto_free:'#b3261e',assign:'#185fa5',move:'#854f0b',clear:'#b3261e',seed:'#5f5e5a'};
  return `<div style="overflow:auto;max-height:520px"><table><thead><tr><th>时间（北京）</th><th>操作</th><th>箱号</th><th>成员 ID</th><th>说明</th><th>操作人</th></tr></thead><tbody>${rows.map(r=>`<tr><td>${gEsc(boxesClock(r.at))}</td><td><b style="color:${tone[r.action]||'inherit'}">${gEsc(r.label)}</b></td><td><b>${gEsc(r.box||'—')}</b></td><td>${gEsc(r.name||'—')}</td><td>${gEsc(r.detail||'')}</td><td>${gEsc(gOp(r.operator))}</td></tr>`).join('')}</tbody></table></div><p class="note">最近 ${rows.length} 条；箱号就是游戏里配置 ID 用的编号（房间字母 + 1~14）。</p>`;
}
function boxesPage(){
  if(boxesError)return gPanel('补装箱',`<p class="note negative">${gEsc(boxesError)}</p>`);
  if(!boxesData)return gPanel('补装箱','<p class="note">正在读取…</p>');
  return `<div id="boxesRoot">`+gPanel('补装箱',`<div id="boxesInfo">${boxesInfoHtml()}</div>`)+gPanel('补装箱位图',`<div id="boxesGrid" class="rb-grid">${boxesGridHtml()}</div>`)+gPanel('编号调整记录',`<div id="boxesLog">${boxesLogHtml()}</div>`)+`</div>`;
}
function boxesPaint(){const a=g$('#boxesInfo'),b=g$('#boxesGrid'),c=g$('#boxesLog');if(a)a.innerHTML=boxesInfoHtml();if(b)b.innerHTML=boxesGridHtml();if(c)c.innerHTML=boxesLogHtml()}
async function loadBoxes(){try{boxesData=await gApi('repair-boxes');boxesError=''}catch(e){boxesError=e.message}gRender()}
async function boxesReload(){boxesData=await gApi('repair-boxes');boxesPaint()}
function boxesSuggest(row,list,message){
  const box=row.querySelector('.rb-sug');if(!box)return;
  if(!list||!list.length){box.hidden=!message;box.innerHTML=message?`<p class="note rb-msg">${gEsc(message)}</p>`:'';return}
  box.hidden=false;box.innerHTML=(message?`<p class="note rb-msg">${gEsc(message)}</p>`:'')+list.map(m=>`<button type="button" data-rb-pick="${gEsc(m.id)}"><b>${gEsc(m.name)}</b><small>${Math.round(m.score*100)}%${m.active===false?' · 已退会':''}</small></button>`).join('');
}
function boxesCloseSuggest(except){document.querySelectorAll('#boxesRoot .rb-sug').forEach(b=>{if(b!==except){b.hidden=true;b.innerHTML=''}})}
async function boxesPick(row,member,force){
  try{await gApi('repair-box-member',{room:row.dataset.room,slot:+row.dataset.slot,member,force:!!force,operator:boxesOperator()});await boxesReload();gNotice('已放进 '+row.dataset.room+row.dataset.slot+' 号箱。')}
  catch(e){if(!force&&/确认后才能搬到/.test(e.message)&&confirm(e.message+'\n要把他搬到这个箱子吗？旧箱子会被清空。'))return boxesPick(row,member,true);boxesSuggest(row,null,e.message);gNotice(e.message,true)}
}
async function boxesCommit(row,input){
  const text=input.value.trim();if(text===input.dataset.orig.trim())return;
  try{
    const r=await gApi('repair-box-text',{room:row.dataset.room,slot:+row.dataset.slot,text,operator:boxesOperator()});
    if(r.ok){await boxesReload();gNotice(r.cleared?row.dataset.room+row.dataset.slot+' 号箱已清空。':'已放进 '+row.dataset.room+row.dataset.slot+' 号箱：'+r.member.name+(r.moved_from?'（从 '+r.moved_from+' 搬来）':''));return}
    boxesSuggest(row,r.candidates,r.candidates.length?'没有唯一匹配的 ID，请从下面选一个：':'名册里找不到相近的 ID。');
  }catch(e){
    if(/确认后才能搬到/.test(e.message)){const found=await gApi('repair-box-search?q='+encodeURIComponent(text));const m=(found.candidates||[])[0];if(m)return boxesPick(row,m.id,false)}
    boxesSuggest(row,null,e.message);gNotice(e.message,true)}
}
function boxesBind(){
  const root=g$('#boxesRoot');if(!root)return;
  root.addEventListener('input',e=>{
    const input=e.target.closest('[data-rb-input]');if(!input)return;
    const row=input.closest('.rb-row');clearTimeout(boxesTimer);const q=input.value.trim();
    if(!q){boxesSuggest(row,null,'');return}
    boxesTimer=setTimeout(async()=>{try{const r=await gApi('repair-box-search?q='+encodeURIComponent(q));if(input.value.trim()===q){boxesCloseSuggest(row.querySelector('.rb-sug'));boxesSuggest(row,r.candidates,r.candidates.length?'':'名册里找不到相近的 ID。')}}catch{}},220);
  });
  root.addEventListener('keydown',e=>{const input=e.target.closest('[data-rb-input]');if(!input)return;if(e.key==='Enter'){e.preventDefault();const row=input.closest('.rb-row');gRun(()=>boxesCommit(row,input))}else if(e.key==='Escape'){input.value=input.dataset.orig;boxesCloseSuggest()}});
  root.addEventListener('click',e=>{
    const pick=e.target.closest('[data-rb-pick]');if(pick){e.preventDefault();const row=pick.closest('.rb-row');gRun(()=>boxesPick(row,pick.dataset.rbPick,false));return}
    if(e.target.closest('[data-rb-notes-clear]')){gRun(async()=>{await gApi('repair-box-notes-clear',{});await boxesReload()});return}
    if(!e.target.closest('.rb-row'))boxesCloseSuggest();
  });
  document.addEventListener('click',e=>{if(!e.target.closest('#boxesRoot'))boxesCloseSuggest()});
}

// ---- 抽奖：抽签箱、免费券、公会大奖、发放队列(后台) ----
// 成员网站“抽奖”页配套：管理员在这里配箱子和奖品、开放/收起、发放奖品、设置出勤发券和公会大奖。
let raffleData=null,raffleError='';
const rfM=n=>(Number(n||0)/1e6).toLocaleString('zh-CN',{maximumFractionDigits:3})+'m';
const rfOp=()=>{try{return localStorage.getItem('guildkit_operator')||'管理员'}catch{return '管理员'}};
const rfClock=ts=>ts?new Date(ts*1000).toLocaleString('zh-CN',{timeZone:'Asia/Shanghai',hour12:false,month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit'}):'';
const RF_STATUS={draft:'草稿',open:'开放中',closed:'已结束'};
// 奖品类型：gear=估价档位(只填价值区间，抽到时系统按成员常穿的武器配件挑具体装备，推给补装发放)；item=固定奖品(战坐等，手动发)；siphon=虹吸能量(直接到账)；potion=药水(旧)
const RF_TEMPLATES={
  week:{name:'周箱',price:0.25,limit:30,cap:0,prizes:[{tier:'二等奖',name:'7.3 武器',kind:'gear',count:1,parts:'weapon',grade:'7.3'},{tier:'三等奖',name:'6.3 武器',kind:'gear',count:3,parts:'weapon',grade:'6.3'},{tier:'四等奖',name:'6.3 防具',kind:'gear',count:5,parts:'armor',grade:'6.3'},{tier:'五等奖',name:'T8 头鞋',kind:'gear',count:20,parts:'headshoes',grade:'8'},{tier:'参与奖',name:'虹吸',kind:'siphon',count:171,energy:3,energy_hi:10}]},
  big:{name:'大箱',price:0.3,limit:30,cap:0,prizes:[{tier:'一等奖',name:'8.3 武器',kind:'gear',count:1,parts:'weapon',grade:'8.3'},{tier:'二等奖',name:'7.3 武器',kind:'gear',count:3,parts:'weapon',grade:'7.3'},{tier:'三等奖',name:'6.3 武器',kind:'gear',count:8,parts:'weapon',grade:'6.3'},{tier:'四等奖',name:'6.3 防具',kind:'gear',count:12,parts:'armor',grade:'6.3'},{tier:'五等奖',name:'T8 头鞋',kind:'gear',count:60,parts:'headshoes',grade:'8'},{tier:'参与奖',name:'虹吸',kind:'siphon',count:416,energy:3,energy_hi:10}]}};
const rfPrizeText=p=>p.kind==='gear'?`${p.grade?'T'+p.grade+' ':''}${rfPartsText(p.parts)||'装备'}（估价 ${rfM(p.lo)}–${rfM(p.hi)}，按成员常穿的挑）`:p.kind==='siphon'?`虹吸 ${p.energy.toLocaleString('zh-CN')}${p.energy_hi&&p.energy_hi!==p.energy?'–'+p.energy_hi.toLocaleString('zh-CN'):''} 点（开放时随机定好，直接到账）`:p.kind==='potion'?`${gEsc(p.name)} ×${p.bottles}瓶`:gEsc(p.name);
async function loadRaffle(){try{raffleData=await gApi('raffle');raffleError=''}catch(e){raffleError=e.message}gRender()}
async function raffleReload(){raffleData=await gApi('raffle');gRender()}
const rfIcon=img=>img?`<img src="https://render.albiononline.com/v1/item/${encodeURIComponent(img)}.png?size=64" alt="" width="28" height="28" style="vertical-align:middle;margin-right:6px">`:'';
function rfModePanel(d){
  const a=d.attendance||{},ticket=a.mode==='ticket';
  return gPanel('出勤奖励发什么',`<p class="note">MASS 封存当天时，每个报名参加的人每场发一次。选“抽奖券”：每场发 1 张免费抽奖券，不再发 coin；成员在网站“抽奖”里先用券，券用完才花 coin。只影响以后的封存，已经发出的不会改。虚无轨迹、战坐等补贴不受影响。</p>
  <div class="actions" style="justify-content:flex-start;gap:18px;flex-wrap:wrap"><label><input type="radio" name="rfMode" value="coin" ${ticket?'':'checked'}> ⟦coin⟧（${a.enabled?'每场 '+rfM(a.amount):'目前未开启'}）</label><label><input type="radio" name="rfMode" value="ticket" ${ticket?'checked':''}> 免费抽奖券（每场 1 张）</label><button type="button" class="primary small" data-rf="mode">保存</button></div><p class="note">现在：<b>${ticket?'发抽奖券':'发⟦coin⟧'}</b>。全公会已发出的抽奖券余额合计 ${d.ticket_total} 张。</p>`);
}
function rfBoxCard(b){
  const rows=b.prizes.map(p=>`<tr><td><b>${gEsc(p.tier||(p.key==='P'?'参与奖':p.key+'赏'))}</b></td><td>${rfIcon(p.img)}<b>${gEsc(p.name)}</b> <small class="note">${p.kind==='item'?'':rfPrizeText(p)}</small></td><td class="num">${p.kind==='gear'?rfM(p.lo)+'–'+rfM(p.hi):p.kind==='siphon'?'均 '+rfM(p.value):rfM(p.value)}</td><td class="num">${p.left}/${p.count}</td></tr>`).join('');
  const stat=b.status==='draft'?'':`<p class="note">已抽 ${b.sold}/${b.size}（免费 ${b.free} · 付费 ${b.paid}）· 已收回 <b>${rfM(b.recovered)}</b> · 已送出奖品 <b>${rfM(b.given)}</b> · 差额 <b class="${b.recovered-b.given>=0?'positive':'negative'}">${rfM(b.recovered-b.given)}</b></p>`;
  const acts=b.status==='draft'?`<button type="button" class="primary small" data-rf="open" data-id="${gEsc(b.id)}">开放</button><button type="button" class="small" data-rf="edit" data-id="${gEsc(b.id)}">编辑</button><button type="button" class="small danger" data-rf="delete" data-id="${gEsc(b.id)}">删除</button>`
    :b.status==='open'?`<button type="button" class="small danger" data-rf="close" data-id="${gEsc(b.id)}">收起（不再卖）</button>`
    :(b.sold?'':`<button type="button" class="small danger" data-rf="delete" data-id="${gEsc(b.id)}">删除</button>`);
  return `<article class="panel" style="margin:0 0 12px"><div class="split"><b>${gEsc(b.name)} · ${b.size} 张 · 每张 ${rfM(b.price)}</b><span class="tag">${RF_STATUS[b.status]||b.status}</span></div>
  <p class="note">整箱奖品总值 <b>${rfM(b.total_value)}</b>${b.exact?'（开放后虹吸数量已定死，这是确切数字）':'（期望值）'} · 最坏 ${rfM(b.worst_value)}${b.cap?' · 上限 '+rfM(b.cap):''} · 每张平均 ${rfM(b.size?b.total_value/b.size:0)} = 票价的 ${b.price&&b.size?Math.round(b.total_value/b.size/b.price*100):0}%</p>
  <p class="note">不亏线：付费至少 <b>${b.break_even}</b> 张（${b.size?Math.round(b.break_even/b.size*100):0}%，只算付费收入）${b.break_even_ref===null?'':` · 含免费券抵出勤 coin 后至少 <b>${b.break_even_ref}</b> 张（${b.size?Math.round(b.break_even_ref/b.size*100):0}%）`} · 每人最多 ${b.limit} 张${b.opened?' · 开放于 '+gEsc(rfClock(b.opened)):''}</p>${stat}
  <div style="overflow:auto"><table><thead><tr><th>奖项</th><th>奖品</th><th>价值</th><th>剩余/总数</th></tr></thead><tbody>${rows}</tbody></table></div><div class="actions" style="justify-content:flex-start;margin-top:8px">${acts}</div></article>`;
}
function rfBoxesPanel(d){
  const cards=d.boxes.length?d.boxes.map(rfBoxCard).join(''):'<p class="note">还没有箱子。点右上角“新建箱子”，可以先用模板再改。</p>';
  return gPanel('抽签箱',`<p class="note">成员在网站“抽奖”里挑号撕签，奖品当场揭晓；一次撕签只扣一条 coin 流水。<b>估价档位装备</b>：你只填价值区间，成员抽中时系统按补装的估价簿，优先从他日常会穿的武器和配件里挑一件区间内的装备，直接推进“补装申请”(已核验)，由补装管理在补装名单里发放；挑不出就变成待发放的手动奖品。<b>虹吸能量</b>：抽到就直接记进个人虹吸账户（流水在“虹吸库存”里，来源“抽奖奖励”）。箱子开放后奖品不能再改（签已经洗好）；卖完自动结束，卖不动可以手动收起。</p>${cards}`,'<button type="button" class="primary small" data-rf="new">新建箱子</button>');
}
function rfAwardsPanel(d){
  const row=(a,done)=>`<tr><td>${gEsc(a.who)}</td><td><b>${gEsc(a.name)}</b>${a.kind==='potion'?' ×'+a.qty+' 瓶':a.kind==='siphon'?' +'+a.qty.toLocaleString('zh-CN')+' 虹吸':a.qty>1?' ×'+a.qty:''}${a.kind==='big'?' <span class="tag">公会大奖</span>':''}</td><td class="muted">${gEsc(rfClock(a.created))}</td><td>${done?`<span class="muted">${gEsc(gOp(a.operator))} · ${gEsc(rfClock(a.done_at))}</span> ${a.kind==='siphon'?'<span class="muted">已自动到账</span>':`<button type="button" class="small" data-rf="undo" data-id="${gEsc(a.id)}">撤回</button>`}`:`<button type="button" class="primary small" data-rf="deliver" data-id="${gEsc(a.id)}">已发放</button>`}</td></tr>`;
  const head='<thead><tr><th>成员</th><th>奖品</th><th>抽到时间</th><th></th></tr></thead>';
  return gPanel('待发放奖品（固定奖品、公会大奖）',`<p class="note">估价档位抽中的装备不在这里：它们已经自动进了“补装申请”，在补装名单里点“补装完成”发放。</p>${d.awards.length?`<div style="overflow:auto"><table>${head}<tbody>${d.awards.map(a=>row(a,false)).join('')}</tbody></table></div>`:'<p class="note">现在没有待发放的奖品。</p>'}
  ${d.done.length?`<details style="margin-top:10px"><summary>最近已发放（${d.done.length}）</summary><div style="overflow:auto"><table>${head}<tbody>${d.done.map(a=>row(a,true)).join('')}</tbody></table></div></details>`:''}`);
}
function rfBigPanel(d){
  const s=d.settings,b=d.big,wins=b.wins.length?'<p class="note">最近中奖：'+b.wins.map(w=>`第 ${w.cycle} 轮 ${gEsc(w.name)}`).join('；')+'</p>':'';
  const day=ts=>ts?new Date(ts*1000).toLocaleDateString('zh-CN',{timeZone:'Asia/Shanghai',month:'2-digit',day:'2-digit'}):'—';
  return gPanel('公会大奖与虹吸单价',`<p class="note">按周期开奖：周期内成员<b>撕过</b>的签才是大奖签（没撕的券不算，所以囤券没好处），只有武器成就达到“最低武器段位”(默认大师)的成员，撕的签才算大奖签；到期在本轮所有大奖签里按张数抽 1 位，进待发放队列。本轮付费收入没达到“大奖价值 × 所需百分比”就顺延，先收够 coin 再送。</p>
  <p class="note">第 ${b.cycle} 轮 · 开始 ${day(b.start)} · 预计开奖 <b>${day(b.ends)}</b> · 大奖签 <b>${b.total}</b> 张 · 本轮付费收入 <b>${rfM(b.revenue)}</b> / 需要 ${rfM(b.need)}</p>${wins}
  <form id="rfSettings" class="gridform"><label class="field"><span>启用公会大奖</span><select name="big_on"><option value="1" ${s.big_on?'selected':''}>启用</option><option value="0" ${s.big_on?'':'selected'}>关闭</option></select></label><label class="field">奖品名称<input name="big_name" maxlength="30" value="${gEsc(s.big_name)}"></label><label class="field">价值（m）<input name="big_value_m" type="number" min="0" step="any" value="${s.big_value/1e6}"></label><label class="field">开奖周期（天）<input name="big_days" type="number" min="1" max="365" value="${s.big_days}"></label><label class="field">大象最低武器段位<select name="big_min_tier">${RF_MASTERY.map(([k,l])=>`<option value="${k}" ${s.big_min_tier===k?'selected':''}>${l}及以上</option>`).join('')}</select></label><label class="field">哪些签算大奖签<select name="big_count"><option value="all" ${s.big_count==='all'?'selected':''}>全部撕过的签（免费券也算）</option><option value="paid" ${s.big_count==='paid'?'selected':''}>只算付费撕的</option></select></label><label class="field">开奖所需付费收入（占大奖价值 %，0=不要求）<input name="big_ratio" type="number" min="0" max="1000" value="${s.big_ratio}"></label><label class="field">图标编号（可空）<input name="big_img" maxlength="60" value="${gEsc(s.big_img)}"></label><label class="field">1 点虹吸折多少银币（m）<input name="siphon_value_m" type="number" min="0.000001" step="any" value="${(s.siphon_value||10000)/1e6}" title="算奖品价值和不亏线用；你说约 1 点 = 1 万"></label><div class="actions"><button class="primary small">保存设置</button></div></form>`);
}
function rfGrantPanel(){
  return gPanel('抽奖券',`<p class="note">发券或补发、扣券都留记录。出勤发券是封存时自动发的，这里用于补偿、活动奖励或试玩。</p><div class="actions" style="justify-content:flex-start"><button type="button" class="small" data-rf="grant">发券 / 扣券</button></div>`);
}
function rfFeedPanel(d){
  const rows=d.feed.map(f=>`<tr><td class="muted">${gEsc(rfClock(f.at))}</td><td>${gEsc(f.who)}</td><td>${f.key==='P'?'参与奖':f.key+'赏'} ${gEsc(f.prize)}${f.kind==='potion'?' ×'+f.bottles:f.kind==='siphon'?' +'+f.energy.toLocaleString('zh-CN')+' 虹吸':''}</td></tr>`).join('');
  return gPanel('最近开奖',rows?`<div style="overflow:auto;max-height:320px"><table><tbody>${rows}</tbody></table></div>`:'<p class="note">还没有人撕签。</p>');
}
const RF_POOL_TEMPLATE={name:'常驻池',price:0.25,week_budget:60,day_budget:30,pity:10,part_lo:3,part_hi:10,prizes:[
  {tier:'一等奖',name:'8.3 武器',kind:'gear',weight:0.2,week_limit:1,parts:'weapon',grade:'8.3'},
  {tier:'二等奖',name:'7.3 武器',kind:'gear',weight:0.8,week_limit:3,parts:'weapon',grade:'7.3'},
  {tier:'三等奖',name:'6.3 武器',kind:'gear',weight:2,week_limit:0,parts:'weapon',grade:'6.3'},
  {tier:'四等奖',name:'6.3 防具',kind:'gear',weight:4,week_limit:0,parts:'armor',grade:'6.3'},
  {tier:'五等奖',name:'T8 头鞋',kind:'gear',weight:8,week_limit:0,parts:'headshoes',grade:'8'}]};
function rfPoolCard(b){
  const w=b.week||{},rows=b.prizes.map(p=>`<tr><td><b>${gEsc(p.tier)}</b></td><td>${rfIcon(p.img)}<b>${gEsc(p.name)}</b> <small class="note">${p.kind==='gear'?rfPrizeText(p):''}</small></td><td class="num">${(p.weight/100).toFixed(2)}%</td><td class="num">${p.week_limit?(p.used||0)+'/'+p.week_limit:'不限'}</td><td class="num">${p.kind==='gear'?rfM(p.lo)+'–'+rfM(p.hi):rfM(p.value)}</td></tr>`).join('')+`<tr><td><b>参与奖</b></td><td>虹吸 ${b.part_lo}–${b.part_hi} 点</td><td class="num">${(b.part_share/100).toFixed(2)}%</td><td class="num">不限</td><td class="num">均 ${rfM(b.part_value)}</td></tr>`;
  const acts=b.status==='draft'?`<button type="button" class="primary small" data-rf="popen" data-id="${gEsc(b.id)}">开放</button><button type="button" class="small" data-rf="pedit" data-id="${gEsc(b.id)}">编辑</button><button type="button" class="small danger" data-rf="pdelete" data-id="${gEsc(b.id)}">删除</button>`
    :b.status==='open'?`<button type="button" class="small danger" data-rf="pclose" data-id="${gEsc(b.id)}">关闭（不再开放）</button>`:(w.draws?'':`<button type="button" class="small danger" data-rf="pdelete" data-id="${gEsc(b.id)}">删除</button>`);
  const stat=b.status==='draft'?'':`<p class="note">本周（周一 0 点起）已抽 ${w.draws}（付费 ${w.paid}）· 收回 <b>${rfM(w.recovered)}</b> · 送出奖品 <b>${rfM(w.spent)}</b>（今日 ${rfM(w.spent_day)}）· 差额 <b class="${w.recovered-w.spent>=0?'positive':'negative'}">${rfM(w.recovered-w.spent)}</b>${b.week_budget?' · 周预算剩 '+rfM(Math.max(0,b.week_budget-w.spent)):''}</p>`;
  return `<article class="panel" style="margin:0 0 12px"><div class="split"><b>${gEsc(b.name)} · 每次 ${rfM(b.price)}</b><span class="tag">${RF_STATUS[b.status]||b.status}</span></div>
  <p class="note">每抽期望奖品价值 <b>${rfM(b.ev)}</b> = 票价的 <b>${Math.round(b.rtp*100)}%</b>（玩家平均返还；低于 100% 才是公会净赚）· 大奖概率合计 ${(b.hit/100).toFixed(2)}% · ${b.pity?'连续 '+b.pity+' 次没中装备，下一次必出最低档装备':'不保底'} · ${b.week_budget?'每周奖品总值预算 '+rfM(b.week_budget):'周预算不限'}${b.day_budget?' · 每天 '+rfM(b.day_budget):''}（预算用完只出参与奖）</p>${stat}
  <div style="overflow:auto"><table><thead><tr><th>奖级</th><th>奖品</th><th>概率</th><th>本周已出/周限</th><th>价值</th></tr></thead><tbody>${rows}</tbody></table></div><div class="actions" style="justify-content:flex-start;margin-top:8px">${acts}</div></article>`;
}
function rfPoolsPanel(d){
  const cards=(d.pools||[]).length?d.pools.map(rfPoolCard).join(''):'<p class="note">还没有概率池。点右上角“新建概率池”，可套用模板。</p>';
  return gPanel('常驻概率池（成员网站优先显示开放中的这个）',`<p class="note">没有箱子、不用刷新：成员每次抽奖按固定概率表出奖，概率公开。大奖可设<b>每周限量</b>；<b>周/日预算</b>是奖品总值的熔断线，用完当周(日)只出参与奖；<b>保底</b>是连续几次没中装备就必出最低档装备。免费券按自然月有效，月底作废（所以不能囤）。装备奖照旧推进“补装申请”，不计入死亡补装的统计。开放中的池不能改概率，要改请新建一个再关掉旧的。</p>${cards}`,'<button type="button" class="primary small" data-rf="pnew">新建概率池</button>');
}
function rfPoolRow(p={}){
  const kind=p.kind||'gear',lo=kind==='gear'?(p.lo!=null?p.lo:''):(p.value!=null?p.value:''),hi=kind==='gear'?(p.hi!=null?p.hi:''):'';
  return `<tr data-rp-row><td><select name="tier" style="width:96px"><option value="">自动</option>${RF_TIERS.filter(t=>t!=='参与奖').map(t=>`<option value="${t}" ${p.tier===t?'selected':''}>${t}</option>`).join('')}</select></td><td><input name="name" maxlength="30" placeholder="备注名" value="${gEsc(p.name||'')}" required></td><td><select name="kind"><option value="gear" ${kind==='gear'?'selected':''}>品阶/估价档装备</option><option value="item" ${kind==='item'?'selected':''}>固定奖品(手动发)</option></select></td><td><input name="weight" type="number" min="0.01" max="99" step="any" value="${p.weight??''}" style="width:78px" required></td><td><input name="week_limit" type="number" min="0" max="1000" value="${p.week_limit||0}" style="width:70px"></td><td><select name="parts" style="width:130px">${RF_PARTS.map(([k,l])=>`<option value="${k}" ${(p.parts||'all')===k?'selected':''}>${l}</option>`).join('')}</select></td><td><input name="grade" maxlength="3" placeholder="8.3 或 8" value="${gEsc(p.grade||'')}" style="width:76px"></td><td><input name="lo" type="number" min="0" step="any" value="${lo}" style="width:84px" placeholder="估价下限/价值"></td><td><input name="hi" type="number" min="0" step="any" value="${hi}" style="width:84px" placeholder="估价上限"></td><td><button type="button" class="small danger" data-rp-del>×</button></td></tr>`;
}
function rfPoolModal(id){
  const old=id?(raffleData.pools||[]).find(b=>b.id===id):null;
  const base=old?{name:old.name,price:old.price/1e6,week_budget:old.week_budget/1e6,day_budget:old.day_budget/1e6,pity:old.pity,part_lo:old.part_lo,part_hi:old.part_hi,prizes:old.prizes.map(p=>({tier:p.tier,name:p.name,kind:p.kind,weight:p.weight/100,week_limit:p.week_limit,parts:p.parts,grade:p.grade,lo:p.lo/1e6,hi:p.hi/1e6,value:p.value/1e6}))}:RF_POOL_TEMPLATE;
  gModal(`<h2>${old?'编辑草稿概率池':'新建概率池'}</h2><form id="rfPoolForm"><div class="gridform"><label class="field">名称<input name="pname" required maxlength="40" value="${gEsc(base.name)}"></label><label class="field">每次价格（m）<input name="price" type="number" step="any" min="0.000001" required value="${base.price}"></label><label class="field">每周奖品总值预算（m，0=不限）<input name="week_budget" type="number" min="0" step="any" value="${base.week_budget}"></label><label class="field">每天奖品总值预算（m，0=不限）<input name="day_budget" type="number" min="0" step="any" value="${base.day_budget}"></label><label class="field">保底：连续几次没中装备（0=不保底）<input name="pity" type="number" min="0" max="200" value="${base.pity}"></label><label class="field">参与奖虹吸最少（点）<input name="part_lo" type="number" min="1" value="${base.part_lo}"></label><label class="field">参与奖虹吸最多（点）<input name="part_hi" type="number" min="1" value="${base.part_hi}"></label></div>
  <div style="overflow:auto"><table><thead><tr><th>奖级</th><th>备注名</th><th>类型</th><th>概率(%)</th><th>每周限量</th><th>部位</th><th>品阶</th><th>估价下限/价值(m)</th><th>估价上限(m)</th><th></th></tr></thead><tbody id="rpRows">${base.prizes.map(rfPoolRow).join('')}</tbody></table></div>
  <div class="actions" style="justify-content:flex-start"><button type="button" class="small" data-rp-add>+ 加一行奖品</button></div><p class="note">填了“品阶”的装备不用填估价：成本按估价簿同品阶同部位装备算(下限/上限按最低/第 90 百分位，期望按中位数)。剩下的概率就是参与奖(虹吸)。</p><p class="note" id="rpSum"></p>
  <label class="field">经办人<input name="operator" required maxlength="60" value="${gEsc(rfOp())}"></label><div class="actions"><button type="button" data-close>取消</button><button class="primary">保存草稿</button></div></form>`);
  const form=g$('#rfPoolForm');
  const sum=()=>{let w=0,exp=0,miss=0;const price=parseFloat(form.elements.price.value)||0,sv=((raffleData.settings&&raffleData.settings.siphon_value)||10000)/1e6,pl=+form.elements.part_lo.value||0,ph=+form.elements.part_hi.value||pl;
    form.querySelectorAll('[data-rp-row]').forEach(r=>{const q=n=>r.querySelector('[name='+n+']').value,x=parseFloat(q('weight'))||0,a=parseFloat(q('lo'))||0,b=parseFloat(q('hi'))||0;w+=x;if(q('kind')==='gear'&&!a&&q('grade').trim())miss+=x;else exp+=x/100*(q('kind')==='gear'?(a+b)/2:a)});
    const part=Math.max(0,100-w);exp+=part/100*(pl+ph)/2*sv;
    g$('#rpSum').innerHTML=`大奖概率合计 <b>${w.toFixed(2)}%</b>${w>99?' <b class="negative">超过 99%</b>':''}，参与奖 ${part.toFixed(2)}% · 每抽期望奖品价值 <b>${exp.toLocaleString('zh-CN',{maximumFractionDigits:3})}m</b> = 票价的 <b>${price?Math.round(exp/price*100):0}%</b>${miss?`<br>另有 ${(miss).toFixed(2)}% 概率的品阶档没填估价，没算进上面的期望；保存草稿后在卡片里看含它们的准确数字。`:''}`};
  sum();form.addEventListener('input',sum);
  form.addEventListener('click',e=>{if(e.target.closest('[data-rp-del]')){e.target.closest('[data-rp-row]').remove();sum();return}if(e.target.closest('[data-rp-add]'))g$('#rpRows').insertAdjacentHTML('beforeend',rfPoolRow({kind:'gear'}))});
  form.onsubmit=e=>{e.preventDefault();
    const prizes=[...form.querySelectorAll('[data-rp-row]')].map(r=>{const q=n=>r.querySelector('[name='+n+']').value,kind=q('kind');return {tier:q('tier'),name:q('name').trim(),kind,weight_pct:q('weight'),week_limit:+q('week_limit')||0,...(kind==='gear'?{parts:q('parts'),grade:q('grade').trim(),lo_m:q('lo'),hi_m:q('hi')}:{value_m:q('lo')})}});
    const operator=form.elements.operator.value.trim();try{localStorage.setItem('guildkit_operator',operator)}catch{}
    gRun(async()=>{await gApi('raffle-pool',{id:old?old.id:'',name:form.elements.pname.value.trim(),price_m:form.elements.price.value,week_budget_m:form.elements.week_budget.value||'0',day_budget_m:form.elements.day_budget.value||'0',pity:+form.elements.pity.value||0,part_lo:+form.elements.part_lo.value,part_hi:+form.elements.part_hi.value,prizes,operator});g$('#dialog').close();await raffleReload();gNotice('已保存为草稿，确认无误后点“开放”。')})};
}
function rfPoolFeedPanel(d){
  const rows=(d.pool_feed||[]).map(f=>`<tr><td class="muted">${gEsc(rfClock(f.at))}</td><td>${gEsc(f.who)}</td><td>${gEsc(f.tier)} ${gEsc(f.name)}</td></tr>`).join('');
  return rows?gPanel('概率池最近开奖',`<div style="overflow:auto;max-height:320px"><table><tbody>${rows}</tbody></table></div>`):'';
}
function rafflePage(){
  if(raffleError)return gPanel('抽奖',`<p class="note negative">${gEsc(raffleError)}</p>`);
  if(!raffleData)return gPanel('抽奖','<p class="note">正在读取…</p>');
  const d=raffleData;
  return `<div id="raffleRoot">${rfModePanel(d)}${rfPoolsPanel(d)}${rfPoolFeedPanel(d)}${rfBoxesPanel(d)}${rfAwardsPanel(d)}${rfBigPanel(d)}${rfGrantPanel()}${rfFeedPanel(d)}</div>`;
}
const RF_TIERS=['特等奖','一等奖','二等奖','三等奖','四等奖','五等奖','参与奖'];
const RF_MASTERY=[['iron','老手'],['bronze','专家'],['silver','大师'],['gold','宗师'],['diamond','禅师']];
const RF_PARTS=[['all','部位不限'],['weapon','武器'],['armor','防具(衣服)'],['headshoes','头盔/鞋子'],['wear','头盔/衣服/鞋子']];
const rfPartsText=p=>({wear:'头盔/衣服/鞋子',weapon:'武器',armor:'防具',headshoes:'头盔/鞋子'}[p]||'');
const RF_KINDS=[['gear','估价档位装备'],['siphon','虹吸能量(直接到账)'],['item','固定奖品(手动发)']];
function rfRowHint(kind){return kind==='gear'?['估价下限(m)','估价上限(m)']:kind==='siphon'?['最少虹吸(点)','最多虹吸(点，=最少即固定)']:kind==='potion'?['单个价值(m)','每张几瓶']:['单个价值(m)','(不用填)']}
function rfPrizeRow(p={}){
  const kind=p.kind||'gear',[h1,h2]=rfRowHint(kind);
  const lo=kind==='gear'?p.lo:kind==='siphon'?(p.energy||5):p.value,second=kind==='gear'?p.hi:kind==='siphon'?(p.energy_hi||''):kind==='potion'?(p.bottles||3):'';
  const opts=RF_KINDS.concat(kind==='potion'?[['potion','药水(旧)']]:[]).map(([k,l])=>`<option value="${k}" ${kind===k?'selected':''}>${l}</option>`).join('');
  return `<tr data-rf-row><td><select name="tier" style="width:96px"><option value="">自动</option>${RF_TIERS.map(t=>`<option value="${t}" ${p.tier===t?'selected':''}>${t}</option>`).join('')}</select></td><td><input name="name" maxlength="30" placeholder="备注名(可空)" value="${gEsc(p.name||'')}" required></td><td><select name="kind" data-rf-kind>${opts}</select></td><td><input name="count" type="number" min="1" max="2000" value="${p.count||1}" style="width:72px" required></td><td><input name="value" type="number" min="0" step="any" value="${lo??''}" style="width:96px" placeholder="${h1}" title="${h1}"></td><td><input name="extra" type="number" min="0" step="any" value="${second??''}" style="width:104px" placeholder="${h2}" title="${h2}"></td><td><input name="img" maxlength="60" placeholder="图标编号(固定奖品用)" value="${gEsc(p.img||'')}" style="width:150px"${kind==='gear'?' hidden':''}><select name="parts" style="width:150px"${kind==='gear'?'':' hidden'}>${RF_PARTS.map(([k,l])=>`<option value="${k}" ${(p.parts||'all')===k?'selected':''}>${l}</option>`).join('')}</select></td><td><input name="grade" maxlength="3" placeholder="如 8.3 或 8" value="${gEsc(p.grade||'')}" style="width:84px"${kind==='gear'?'':' hidden'} title="填了品阶就不用填估价：成本按估价簿里同品阶同部位的装备算"></td><td><button type="button" class="small danger" data-rf-del>×</button></td></tr>`;
}
function rfBoxModal(id){
  const old=id?raffleData.boxes.find(b=>b.id===id):null;
  const base=old?{name:old.name,price:old.price/1e6,limit:old.limit,cap:old.cap/1e6,prizes:old.prizes.map(p=>({tier:p.tier,name:p.name,kind:p.kind,count:p.count,value:p.value/1e6,lo:p.lo/1e6,hi:p.hi/1e6,img:p.img,parts:p.parts,grade:p.grade,bottles:p.bottles,energy:p.energy,energy_hi:p.energy_hi}))}:RF_TEMPLATES.week;
  gModal(`<h2>${old?'编辑草稿箱':'新建抽签箱'}</h2><form id="rfBoxForm"><div class="gridform"><label class="field">箱子名称<input name="boxname" required maxlength="40" value="${gEsc(base.name)}"></label><label class="field">每张价格（m）<input name="price" type="number" step="any" min="0.000001" required value="${base.price}"></label><label class="field">每人每箱最多（张）<input name="limit" type="number" min="1" max="1000" required value="${base.limit}"></label><label class="field">奖品总值上限（m，0=不限）<input name="cap" type="number" min="0" step="any" value="${base.cap??0}" title="设了上限：开放时系统把虹吸数量重抽到「装备按估价上限 + 虹吸实际数量」不超过它为止，整箱成本有硬上限"></label></div>
  ${old?'':`<p class="note">套用模板：<button type="button" class="small" data-rf-tpl="week">周箱 200 张</button> <button type="button" class="small" data-rf-tpl="big">大箱 500 张（含战坐）</button>（价值均为示例，按你实际备货改）</p>`}
  <div style="overflow:auto"><table><thead><tr><th>奖级</th><th>备注名</th><th>类型</th><th>数量</th><th>估价下限 / 单个价值(m)</th><th>估价上限(m) / 虹吸能量</th><th>部位(档位)/图标(固定奖品)</th><th>品阶(档位)</th><th></th></tr></thead><tbody id="rfRows">${base.prizes.map(rfPrizeRow).join('')}</tbody></table></div>
  <div class="actions" style="justify-content:flex-start"><button type="button" class="small" data-rf-add>+ 加一行奖品</button></div><p class="note" id="rfSum"></p>
  <label class="field">经办人<input name="operator" required maxlength="60" value="${gEsc(rfOp())}"></label><div class="actions"><button type="button" data-close>取消</button><button class="primary">保存草稿</button></div></form>`);
  const form=g$('#rfBoxForm');
  const sum=()=>{
    const price=parseFloat(form.elements.price.value)||0,cap=parseFloat(form.elements.cap.value)||0,sv=((raffleData.settings&&raffleData.settings.siphon_value)||10000)/1e6,ref=(((raffleData.attendance&&raffleData.attendance.amount)||100000)/1e6);
    let n=0,exp=0,worst=0,fixed=0,siphonMin=0,gradeRows=0;const rows=[];
    form.querySelectorAll('[data-rf-row]').forEach(r=>{const c=+r.querySelector('[name=count]').value||0,kind=r.querySelector('[name=kind]').value,a=parseFloat(r.querySelector('[name=value]').value)||0,b=parseFloat(r.querySelector('[name=extra]').value)||0;
      n+=c;
      if(kind==='gear'){if(!a&&r.querySelector('[name=grade]').value.trim()){gradeRows++}else{exp+=c*(a+b)/2;worst+=c*b;fixed+=c*b}}
      else if(kind==='siphon'){const hi=b||a;exp+=c*((a+hi)/2)*sv;worst+=c*hi*sv;siphonMin+=c*a*sv}
      else {exp+=c*a;worst+=c*a;fixed+=c*a}});
    const f=x=>x.toLocaleString('zh-CN',{maximumFractionDigits:2}),rev=n*price,strict=price?Math.ceil(exp/price-1e-9):0,relaxed=price>ref?Math.max(0,Math.ceil((exp-n*ref)/(price-ref)-1e-9)):null;
    const capNote=cap?(fixed+siphonMin>cap?`<b class="negative">上限 ${f(cap)}m 太低：装备按上限就要 ${f(fixed)}m，虹吸最少还要 ${f(siphonMin)}m，开放会失败</b>`:worst<=cap?`上限 ${f(cap)}m 够用，不需要重抽`:`上限 ${f(cap)}m：开放时会把虹吸数量重抽到「装备按估价上限 + 虹吸实际数量」不超过 ${f(cap)}m（最坏值 ${f(worst)}m 被压下来）`):`<b>没设上限</b>：最坏情况整箱要 ${f(worst)}m`;
    g$('#rfSum').innerHTML=`共 <b>${n}</b> 张签 · 全部付费收入 ${f(rev)}m · 期望奖品总值 <b>${f(exp)}m</b>（每张平均 ${n?f(exp/n):0}m = 票价的 ${price&&n?Math.round(exp/n/price*100):0}%，玩家平均返还）<br>不亏线：<b>严格</b>（只算付费收入）付费至少 <b>${strict}</b> 张（${n?Math.round(strict/n*100):0}%）${relaxed===null?'':`；<b>含免费券抵出勤 coin</b>（免费券替你省下每场 ${f(ref)}m）付费至少 <b>${relaxed}</b> 张（${n?Math.round(relaxed/n*100):0}%）`}<br>${capNote}${gradeRows?`<br><b>有 ${gradeRows} 个品阶档没填估价：</b>它们的成本保存后按估价簿算(上面的数字暂不含它们)，保存草稿后看箱子卡片里的不亏线。`:''}`;
  };
  sum();form.addEventListener('input',sum);
  form.addEventListener('change',e=>{const k=e.target.closest('[data-rf-kind]');if(!k)return;const row=k.closest('[data-rf-row]'),[h1,h2]=rfRowHint(k.value),a=row.querySelector('[name=value]'),b=row.querySelector('[name=extra]');a.placeholder=a.title=h1;b.placeholder=b.title=h2;row.querySelector('[name=parts]').hidden=k.value!=='gear';row.querySelector('[name=img]').hidden=k.value==='gear';row.querySelector('[name=grade]').hidden=k.value!=='gear';if(k.value==='siphon'&&!b.value)b.value=10;sum()});
  form.addEventListener('click',e=>{
    if(e.target.closest('[data-rf-del]')){e.target.closest('[data-rf-row]').remove();sum();return}
    if(e.target.closest('[data-rf-add]')){g$('#rfRows').insertAdjacentHTML('beforeend',rfPrizeRow());return}
    const tpl=e.target.closest('[data-rf-tpl]');if(tpl){const t=RF_TEMPLATES[tpl.dataset.rfTpl];form.elements.boxname.value=t.name;form.elements.price.value=t.price;form.elements.limit.value=t.limit;g$('#rfRows').innerHTML=t.prizes.map(rfPrizeRow).join('');sum()}
  });
  form.onsubmit=e=>{e.preventDefault();
    const prizes=[...form.querySelectorAll('[data-rf-row]')].map(r=>{const q=n=>r.querySelector('[name='+n+']').value,kind=q('kind');return {tier:q('tier'),name:q('name').trim(),kind,count:+q('count'),value_m:kind==='gear'||kind==='siphon'?'0':q('value'),img:kind==='gear'?'':q('img').trim(),...(kind==='gear'?{lo_m:q('value'),hi_m:q('extra'),parts:q('parts'),grade:q('grade').trim()}:kind==='potion'?{bottles:+q('extra')}:kind==='siphon'?{energy:+q('value'),energy_hi:q('extra')===''?0:+q('extra')}:{})}});
    const operator=form.elements.operator.value.trim();try{localStorage.setItem('guildkit_operator',operator)}catch{}
    gRun(async()=>{await gApi('raffle-box',{id:old?old.id:'',name:form.elements.boxname.value.trim(),price_m:form.elements.price.value,limit:+form.elements.limit.value,cap_m:form.elements.cap.value||'0',prizes,operator});g$('#dialog').close();await raffleReload();gNotice('已保存为草稿，确认无误后点“开放”。')})};
}
function rfGrantModal(){
  if(!GK.members().length){gNotice('请先同步成员。',true);return}
  gModal(`<h2>发券 / 扣券</h2><form id="rfGrantForm"><div class="gridform"><label class="field wide">成员${memberPicker('')}</label><label class="field">券数（正数发、负数扣）<input name="amount" type="number" step="1" min="-1000" max="1000" required value="1"></label><label class="field wide">原因<input name="reason" required maxlength="200" placeholder="例如：试玩、活动奖励、补发"></label><label class="field wide">经办人<input name="operator" required maxlength="60" value="${gEsc(rfOp())}"></label></div><div class="actions"><button type="button" data-close>取消</button><button class="primary">确认</button></div></form>`);
  const form=g$('#rfGrantForm');memberPickerBind(form);
  form.onsubmit=e=>{e.preventDefault();const f=Object.fromEntries(new FormData(form));if(!f.member){gNotice('请先输入游戏 ID，并从候选里点选一个成员。',true);return}
    try{localStorage.setItem('guildkit_operator',f.operator)}catch{}
    gRun(async()=>{await gApi('raffle-grant',{member:f.member,amount:parseInt(f.amount,10),reason:f.reason,operator:f.operator});g$('#dialog').close();await raffleReload();gNotice('抽奖券已更新。')})};
}
function raffleBind(){
  const root=g$('#raffleRoot');if(!root)return;
  const head=g$('#view');
  head.querySelectorAll('[data-rf="new"]').forEach(b=>b.onclick=()=>rfBoxModal(''));
  head.querySelectorAll('[data-rf="pnew"]').forEach(b=>b.onclick=()=>rfPoolModal(''));
  root.addEventListener('click',e=>{
    const b=e.target.closest('[data-rf]');if(!b)return;const act=b.dataset.rf,id=b.dataset.id;
    if(act==='edit')return rfBoxModal(id);
    if(act==='pedit')return rfPoolModal(id);
    if(act==='popen'){if(!confirm('开放后这个池的概率和奖品就不能再改了，成员马上可以抽。同一时间成员网站只显示最新开放的一个池。确认开放？'))return;
      return gRun(async()=>{await gApi('raffle-pool-action',{id,action:'open'});await raffleReload();gNotice('已开放。')})}
    if(act==='pclose'){if(!confirm('关闭后成员不能再抽这个池（已抽的不受影响）。确认关闭？'))return;
      return gRun(async()=>{await gApi('raffle-pool-action',{id,action:'close'});await raffleReload();gNotice('已关闭。')})}
    if(act==='pdelete'){if(!confirm('确认删除这个概率池？'))return;
      return gRun(async()=>{await gApi('raffle-pool-action',{id,action:'delete'});await raffleReload();gNotice('已删除。')})}
    if(act==='grant')return rfGrantModal();
    if(act==='mode'){const mode=root.querySelector('[name=rfMode]:checked').value;
      return gRun(async()=>{await gApi('raffle-settings',{mode,operator:rfOp()});await raffleReload();gNotice(mode==='ticket'?'以后 MASS 封存每场每人发 1 张抽奖券（不再发 coin）。':'以后 MASS 封存每场每人发 coin。')})}
    if(act==='open'){if(!confirm('开放后这个箱子的奖品和数量就不能再改了（签会洗好存下来），成员马上可以撕签。确认开放？'))return;
      return gRun(async()=>{await gApi('raffle-box-action',{id,action:'open',operator:rfOp()});await raffleReload();gNotice('已开放。')})}
    if(act==='close'){if(!confirm('收起后成员不能再撕这个箱子，没抽的签作废（已抽的不受影响）。确认收起？'))return;
      return gRun(async()=>{await gApi('raffle-box-action',{id,action:'close',operator:rfOp()});await raffleReload();gNotice('已收起。')})}
    if(act==='delete'){if(!confirm('确认删除这个箱子？'))return;
      return gRun(async()=>{await gApi('raffle-box-action',{id,action:'delete',operator:rfOp()});await raffleReload();gNotice('已删除。')})}
    if(act==='deliver'||act==='undo')return gRun(async()=>{await gApi('raffle-deliver',{id,done:act==='deliver',operator:rfOp()});await raffleReload();gNotice(act==='deliver'?'已标记发放。':'已撤回，回到待发放。')});
  });
  const form=g$('#rfSettings');
  if(form)form.onsubmit=e=>{e.preventDefault();const f=new FormData(form);
    gRun(async()=>{await gApi('raffle-settings',{big_on:f.get('big_on')==='1',big_name:f.get('big_name'),big_value_m:f.get('big_value_m'),big_days:parseInt(f.get('big_days'),10),big_count:f.get('big_count'),big_min_tier:f.get('big_min_tier'),big_ratio:parseInt(f.get('big_ratio'),10),big_img:f.get('big_img'),siphon_value_m:f.get('siphon_value_m'),operator:rfOp()});await raffleReload();gNotice('设置已保存。')})};
}

/* ---- 拍卖(管理端) ---- */
let auctionData=null,auctionError='';
async function loadAuction(){try{auctionData=await gApi('auction');auctionError=''}catch(e){auctionError=e.message}gRender()}
async function auctionReload(){auctionData=await gApi('auction');gRender()}
const auLeft=ends=>{const s=Math.max(0,Math.round(ends-Date.now()/1000));return s>=86400?Math.floor(s/86400)+'天'+Math.floor(s%86400/3600)+'小时':s>=3600?Math.floor(s/3600)+'小时'+Math.floor(s%3600/60)+'分':s>=60?Math.floor(s/60)+'分'+(s%60)+'秒':s+'秒'};
function auHist(list,open){return list.length?`<details ${open?'open':''}><summary>出价记录（共 ${list.length} 次，实名）</summary><div style="overflow:auto;max-height:260px"><table><thead><tr><th>时间</th><th>游戏ID</th><th>成员编号</th><th>出价</th></tr></thead><tbody>${list.map(h=>`<tr><td class="muted">${gEsc(rfClock(h.at))}</td><td><b>${gEsc(h.who)}</b></td><td class="muted">${gEsc(h.member)}</td><td class="num">${rfM(h.amount)}</td></tr>`).join('')}</tbody></table></div></details>`:'<span class="muted">没有出价记录</span>'}
const auPicCache={};
function auCompress(file){return new Promise((ok,no)=>{
  const reader=new FileReader();
  reader.onerror=()=>no(Error('读取截图失败，请重新复制截图或选择原图。'));
  reader.onload=()=>{
    const img=new Image();
    img.onload=()=>{try{
      const k=Math.min(1,1280/Math.max(img.width,img.height)),c=document.createElement('canvas');
      c.width=Math.max(1,Math.round(img.width*k));c.height=Math.max(1,Math.round(img.height*k));
      const x=c.getContext('2d');x.fillStyle='#fff';x.fillRect(0,0,c.width,c.height);x.drawImage(img,0,0,c.width,c.height);
      const data=c.toDataURL('image/jpeg',0.85);
      if(!data.startsWith('data:image/jpeg;base64,'))throw Error('图片转换失败，请重新复制截图。');
      ok(data);
    }catch(err){no(err)}};
    img.onerror=()=>no(Error('这张图片暂时无法解码，请重新复制微信截图后粘贴；仍失败时请保留原图供排查。'));
    img.src=reader.result;
  };
  reader.readAsDataURL(file);
})}
function auClipboardFiles(event){
  const data=event.clipboardData;if(!data)return [];
  const files=Array.from(data.items||[]).filter(x=>x.kind==='file'&&x.type.startsWith('image/')).map(x=>x.getAsFile()).filter(Boolean);
  return files.length?files:Array.from(data.files||[]).filter(x=>x.type.startsWith('image/'));
}
function auClipboardHtmlUrls(event){const h=(event.clipboardData&&event.clipboardData.getData('text/html'))||'';return [...h.matchAll(/<img[^>]+src=["'](data:image\/[^"']+)["']/gi)].map(m=>m[1])}
async function auUrlToFile(u){const b=await (await fetch(u)).blob();return new File([b],'paste.'+(b.type.split('/')[1]||'png'),{type:b.type||'image/png'})}
// 粘贴：剪贴板里有图片文件(微信/QQ/系统截图、资源管理器里复制的图片)，或网页里复制的内嵌图片，才接管；没有图片就不拦，普通文字粘贴不受影响
function auPasteTake(e){const files=auClipboardFiles(e);if(files.length){e.preventDefault();return Promise.resolve(files)}const urls=auClipboardHtmlUrls(e);if(!urls.length)return null;e.preventDefault();return Promise.all(urls.slice(0,6).map(auUrlToFile))}
let auPasteHandler=null,auHover='';
async function auCompressAll(files){const out=[];for(const f of files)out.push(await auCompress(f));return out}
async function auLoadThumbs(){for(const el of document.querySelectorAll('[data-au-img]')){const id=el.dataset.auImg;try{if(!auPicCache[id])auPicCache[id]=(await gApi('auction-image?id='+encodeURIComponent(id))).data;el.src=auPicCache[id]}catch{}}}
function auThumbs(a){return (a.images||[]).map(id=>`<img data-au-img="${gEsc(id)}" data-au-view="${gEsc(id)}" data-au-of="${gEsc(a.id)}" alt="" style="width:64px;height:64px;object-fit:cover;border-radius:6px;margin-right:6px;cursor:zoom-in;background:#ddd">`).join('')}
function auLiveCard(a){
  const hist=auHist(a.history,true);
  return `<article class="panel" data-au-card="${gEsc(a.id)}" style="margin:0 0 12px"><div class="split"><b>${rfIcon(a.img)}${gEsc(a.name)}</b><span class="tag">竞拍中 · 还剩 ${auLeft(a.ends)}</span></div>
  <p class="note">${a.top_name?`当前最高 <b>${rfM(a.top_bid)}</b>（${gEsc(a.top_name)}）· 下次至少 ${rfM(a.least)}`:`起拍价 <b>${rfM(a.start_price)}</b>，还没人出价`} · 加价幅度 ${rfM(a.step)} · 结束时间 ${gEsc(rfClock(a.ends))}${a.extend?`（最后 ${a.extend/60} 分钟内有人出价自动延时 ${a.extend/60} 分钟）`:''}${a.note?' · '+gEsc(a.note):''}</p>${hist}
  <div style="margin-top:8px">${auThumbs(a)}</div><div tabindex="0" role="group" aria-label="给 ${gEsc(a.name)} 粘贴图片" data-au-paste="${gEsc(a.id)}" style="border:1px dashed #9aa7b8;border-radius:6px;padding:10px;margin-top:8px;cursor:text">在这个页面直接按 Ctrl+V 粘贴截图就会补传到这场（有多场时先把鼠标放在这张卡片上），最多 6 张</div><div class="actions" style="justify-content:flex-start;margin-top:8px"><label class="small" style="cursor:pointer">＋补传图片<input type="file" accept="image/*" multiple hidden data-au-add="${gEsc(a.id)}"></label><button type="button" class="small danger" data-au="cancel" data-id="${gEsc(a.id)}">取消拍卖</button></div></article>`;
}
function auDoneRow(a){
  const result=a.status==='sold'?`<b>${rfM(a.final_price)}</b> · ${gEsc(a.top_name)}`:a.status==='failed'?`<span class="negative">${gEsc(a.top_name)} 出价 ${rfM(a.top_bid)} 但余额不够，没有扣款</span>`:'<span class="muted">—</span>';
  const act=a.status==='sold'?(a.delivered?`<span class="muted">${gEsc(a.deliver_op)} · ${gEsc(rfClock(a.deliver_at))}</span> <button type="button" class="small" data-au="undo" data-id="${gEsc(a.id)}">撤回</button>`:`<button type="button" class="primary small" data-au="deliver" data-id="${gEsc(a.id)}">已发放</button>`):'';
  return `<tr><td>${rfIcon(a.img)}<b>${gEsc(a.name)}</b></td><td><span class="tag">${gEsc(a.status_text)}</span></td><td>${result}</td><td class="muted">${gEsc(rfClock(a.settled||a.created))}</td><td>${act}</td></tr><tr><td colspan="5">${auHist(a.history,false)}</td></tr>`;
}
function auctionPage(){
  if(auctionError)return gPanel('拍卖',`<p class="note negative">${gEsc(auctionError)}</p>`);
  if(!auctionData)return gPanel('拍卖','<p class="note">正在读取…</p>');
  const d=auctionData,live=d.live.length?d.live.map(auLiveCard).join(''):'<p class="note">现在没有进行中的拍卖。点右上角“新建拍卖”。</p>';
  const todo=d.done.filter(a=>a.status==='sold'&&!a.delivered).length;
  return `<div id="auctionRoot">${gPanel('进行中的拍卖',`<p class="note">成员在网站“拍卖”页用⟦coin⟧出价（英式加价）。<b>出价即冻结</b>：只有当前最高出价者的 coin 被冻结，被超过自动解冻；冻结的 coin 不能再用来出价别处或抽奖。<b>成交的 coin 全部销毁</b>（只写一条流水“拍卖 · 物品名”，成员收到一条余额变动通知）。到点自动结算，每 20 秒检查一次。成交后物品在下面“待发放”，你在游戏里发给赢家再点“已发放”。累计成交 ${d.sold} 场，已回收销毁 <b>${rfM(d.burned)}</b>。</p>${live}`,'<button type="button" class="primary small" data-au="new">新建拍卖</button>')}
  ${gPanel('已结束的拍卖'+(todo?`（${todo} 件待发放）`:''),d.done.length?`<div style="overflow:auto"><table><thead><tr><th>物品</th><th>状态</th><th>成交</th><th>时间</th><th></th></tr></thead><tbody>${d.done.map(auDoneRow).join('')}</tbody></table></div>`:'<p class="note">还没有结束的拍卖。</p>')}</div>`;
}
function auctionModal(){
  gModal(`<h2>新建拍卖</h2><form id="auForm"><div class="gridform"><label class="field">物品名称<input name="name" required maxlength="40" placeholder="例如：8.3 大剑"></label><label class="field">图标编号（可空）<input name="img" maxlength="60" placeholder="例如 T8_2H_CLAYMORE@3"></label><label class="field">起拍价（m）<input name="start" type="number" min="0.000001" step="any" required value="1"></label><label class="field">加价幅度（m）<input name="step" type="number" min="0.000001" step="any" required value="0.1"></label><label class="field">拍卖时长（小时）<input name="hours" type="number" min="0.02" max="336" step="any" required value="24"></label><label class="field">末尾自动延时（分钟，默认 120 = 2 小时，0=不延时）<input name="extend" type="number" min="0" max="1440" value="120"></label><label class="field wide">图片（选文件、拖进来，或在窗口里任意位置按 Ctrl+V 粘贴截图，最多 6 张）<input type="file" id="auFiles" accept="image/*" multiple></label><div id="auPrev" class="wide"></div><label class="field wide">说明（可空）<input name="note" maxlength="200" placeholder="例如：库存装备，成交后游戏里发放"></label><label class="field wide">经办人<input name="operator" required maxlength="60" value="${gEsc(rfOp())}"></label></div><div class="actions"><button type="button" data-close>取消</button><button class="primary">开始拍卖</button></div></form>`);
  const form=g$('#auForm'),fileInput=g$('#auFiles'),submit=form.querySelector('button.primary');let pics=[],imageTask=Promise.resolve(),imageError='';
  const status=document.createElement('p');status.className='note';status.setAttribute('role','status');g$('#auPrev').before(status);
  const prev=()=>{g$('#auPrev').innerHTML=pics.map((p,i)=>`<span style="position:relative;display:inline-block;margin:0 6px 6px 0"><img src="${p}" style="width:72px;height:72px;object-fit:cover;border-radius:6px"><button type="button" data-au-rm="${i}" style="position:absolute;right:0;top:0">×</button></span>`).join('')};
  const addImages=files=>{
    if(!files.length)return;
    if(fileInput.disabled){gNotice('正在处理上一批图片，请稍候再粘贴。',true);return;}
    imageError='';submit.disabled=true;fileInput.disabled=true;status.textContent='正在处理图片，请稍候…';
    imageTask=(async()=>{try{
      if(pics.length+files.length>6)throw Error('最多上传 6 张图片，请重新选择。');
      const more=await auCompressAll(files);pics=pics.concat(more);prev();status.textContent=`已准备 ${pics.length} 张图片，开始拍卖时一并保存。`;
    }catch(err){imageError=err.message;status.textContent='图片未准备成功：'+imageError;gNotice(imageError,true)}
    finally{fileInput.value='';fileInput.disabled=false;submit.disabled=false}})();
  };
  fileInput.onchange=e=>addImages([...e.target.files]);
  // 窗口里任何位置按 Ctrl+V 都行(不用先点哪个框)；也可以直接把图片拖进来
  const onPaste=e=>{if(!g$('#auForm')){document.removeEventListener('paste',onPaste);return}const take=auPasteTake(e);if(take)take.then(addImages).catch(err=>gNotice((err&&err.message)||'粘贴失败，请改用选择文件。',true))};
  document.addEventListener('paste',onPaste);g$('#dialog').addEventListener('close',()=>document.removeEventListener('paste',onPaste),{once:true});
  form.addEventListener('dragover',e=>{if([...(e.dataTransfer&&e.dataTransfer.types||[])].includes('Files'))e.preventDefault()});
  form.addEventListener('drop',e=>{const files=[...(e.dataTransfer&&e.dataTransfer.files||[])].filter(f=>f.type.startsWith('image/'));if(!files.length)return;e.preventDefault();addImages(files)});
  g$('#auPrev').onclick=e=>{const b=e.target.closest('[data-au-rm]');if(b){pics.splice(+b.dataset.auRm,1);prev();status.textContent=pics.length?`已准备 ${pics.length} 张图片，开始拍卖时一并保存。`:''}};
  form.onsubmit=e=>{e.preventDefault();const f=Object.fromEntries(new FormData(form));try{localStorage.setItem('guildkit_operator',f.operator)}catch{}
    gRun(async()=>{await imageTask;if(imageError)throw Error('图片未准备成功，请重新选图后再发布。');
      await gApi('auction-create',{images:[...pics],name:f.name.trim(),img:f.img.trim(),note:f.note.trim(),start_price_m:f.start,step_m:f.step,minutes:Math.round(parseFloat(f.hours)*60),extend:parseInt(f.extend,10)||0,operator:f.operator});g$('#dialog').close();await auctionReload();gNotice(`拍卖已开始，${pics.length?'已保存 '+pics.length+' 张图片。':'未上传图片，可在拍卖卡片补传。'}`)})};
}
function auctionBind(){
  const root=g$('#auctionRoot');if(!root)return;
  g$('#view').querySelectorAll('[data-au="new"]').forEach(b=>b.onclick=auctionModal);
  auLoadThumbs();
  const upload=(id,files)=>{
    if(!files.length)return;
    const auction=auctionData.live.find(a=>a.id===id);if(!auction)return;
    if((auction.images||[]).length+files.length>6){gNotice('每场拍卖最多上传 6 张图片。',true);return;}
    gRun(async()=>{gNotice('正在处理并上传图片，请稍候…');const images=await auCompressAll(files);await gApi('auction-action',{id,action:'images',images,operator:rfOp()});await auctionReload();gNotice(`已补传 ${images.length} 张图片，成员前台会自动读取。`)})
  };
  root.addEventListener('change',e=>{const inp=e.target.closest('[data-au-add]');if(!inp)return;const files=[...inp.files];inp.value='';upload(inp.dataset.auAdd,files)});
  // 拍卖页上直接按 Ctrl+V：只有一场进行中的拍卖就补到这一场；有多场就补到鼠标所在的那张卡片
  root.addEventListener('mouseover',e=>{const c=e.target.closest('[data-au-card]');if(c)auHover=c.dataset.auCard});
  if(auPasteHandler)document.removeEventListener('paste',auPasteHandler);
  auPasteHandler=e=>{
    if(!g$('#auctionRoot')||g$('#dialog').open)return;
    const take=auPasteTake(e);if(!take)return;
    const live=(auctionData&&auctionData.live)||[],id=live.length===1?live[0].id:(live.some(a=>a.id===auHover)?auHover:'');
    if(!id){gNotice('现在有多场拍卖：请把鼠标放在要补图的那张卡片上，再按 Ctrl+V。',true);return}
    take.then(files=>upload(id,files)).catch(err=>gNotice((err&&err.message)||'粘贴失败，请改用“补传图片”选择文件。',true));
  };
  document.addEventListener('paste',auPasteHandler);
  root.addEventListener('click',e=>{const v=e.target.closest('[data-au-view]');if(!v)return;const id=v.dataset.auView,of=v.dataset.auOf;gModal(`<h2>查看图片</h2><p><img src="${auPicCache[id]||v.src}" style="max-width:100%;max-height:70vh"></p><div class="actions"><button type="button" class="danger" data-au-del="${gEsc(id)}">删除这张</button><button type="button" data-close>关闭</button></div>`);const d=g$('[data-au-del]');if(d)d.onclick=()=>{if(!confirm('确认删除这张图片？'))return;gRun(async()=>{await gApi('auction-action',{id:of,action:'remove-image',image:id,operator:rfOp()});g$('#dialog').close();await auctionReload();gNotice('已删除。')})}});
  root.addEventListener('click',e=>{const b=e.target.closest('[data-au]');if(!b||b.dataset.au==='new')return;const act=b.dataset.au,id=b.dataset.id;
    if(act==='cancel'){if(!confirm('取消后所有冻结的 coin 立即解冻，这场拍卖作废。确认取消？'))return;return gRun(async()=>{await gApi('auction-action',{id,action:'cancel'});await auctionReload();gNotice('已取消。')})}
    gRun(async()=>{await gApi('auction-action',{id,action:act,operator:rfOp()});await auctionReload();gNotice(act==='deliver'?'已标记发放。':'已撤回。')})});
}

/* ---- 盲盒(管理端) ---- */
let blindData=null,blindError='';const bbPicCache={},BB_RAR=[['N','普通'],['R','稀有'],['S','大奖']];
async function loadBlind(){try{blindData=await gApi('blindbox');blindError=''}catch(e){blindError=e.message}gRender()}
async function blindReload(){blindData=await gApi('blindbox');gRender()}
async function bbLoadThumbs(){for(const el of document.querySelectorAll('[data-bb-img]')){const id=el.dataset.bbImg;try{if(!bbPicCache[id])bbPicCache[id]=(await gApi('blindbox-image?id='+encodeURIComponent(id))).data;el.src=bbPicCache[id]}catch{}}}
function bbSeriesCard(s){
  const rows=s.prizes.map(p=>`<tr><td><div>${p.images.map(id=>`<img data-bb-img="${gEsc(id)}" alt="" style="width:44px;height:44px;object-fit:cover;border-radius:6px;margin-right:4px;background:#ddd">`).join('')}</div></td><td><b>${gEsc(p.name)}</b>${p.note?` <small class="muted">${gEsc(p.note)}</small>`:''}</td><td><span class="tag">${gEsc(p.rarity_text)}</span></td><td class="num">${rfM(p.value)}</td><td class="num">${p.left}/${p.count}</td></tr>`).join('');
  const acts=s.status==='draft'?`<button type="button" class="primary small" data-bb="open" data-id="${gEsc(s.id)}">开放售卖</button><button type="button" class="small" data-bb="edit" data-id="${gEsc(s.id)}">编辑</button><button type="button" class="small danger" data-bb="delete" data-id="${gEsc(s.id)}">删除</button>`
    :s.status==='open'?`<button type="button" class="small danger" data-bb="close" data-id="${gEsc(s.id)}">收起（不再卖）</button>`:(s.sold?'':`<button type="button" class="small danger" data-bb="delete" data-id="${gEsc(s.id)}">删除</button>`);
  return `<article class="panel" style="margin:0 0 12px"><div class="split"><b>${gEsc(s.name)} · 共 ${s.size} 个 · 每个 ${rfM(s.price)} · 每人每期限购 1 个</b><span class="tag">${gEsc(s.status_text)}</span></div>${s.note?`<p class="note">${gEsc(s.note)}</p>`:''}
  <p class="note">已卖 <b>${s.sold}/${s.size}</b> · 已收入 <b>${rfM(s.revenue)}</b> · 卖完共收 ${rfM(s.full_revenue)}，奖品总值 ${rfM(s.full_cost)} · ${s.margin>=0?`卖完净赚 <b class="positive">${rfM(s.margin)}</b>`:`<b class="negative">卖完要亏 ${rfM(-s.margin)}，建议提高单价或换便宜的奖品</b>`}</p>
  <div style="overflow:auto"><table><thead><tr><th></th><th>奖品</th><th>等级</th><th>价值</th><th>剩余/份数</th></tr></thead><tbody>${rows}</tbody></table></div>
  <div class="actions" style="justify-content:flex-start;margin-top:8px">${acts}</div></article>`;
}
function blindboxPage(){
  if(blindError)return gPanel('盲盒',`<p class="note negative">${gEsc(blindError)}</p>`);
  if(!blindData)return gPanel('盲盒','<p class="note">正在读取…</p>');
  const d=blindData,list=d.series.length?d.series.map(bbSeriesCard).join(''):'<p class="note">还没有盲盒。点右上角“新建一期”。</p>';
  const todo=d.exchanges.filter(x=>!x.delivered).length;
  const rows=d.exchanges.map(x=>`<tr><td>${gEsc(x.who)}</td><td><b>${gEsc(x.prize)}</b> <small class="muted">${gEsc(x.series)}</small></td><td class="muted">${gEsc(rfClock(x.at))}</td><td>${x.delivered?`<span class="muted">${gEsc(x.operator)} · ${gEsc(rfClock(x.done_at))}</span> <button type="button" class="small" data-bb="undo" data-id="${gEsc(x.id)}">撤回</button>`:`<button type="button" class="primary small" data-bb="deliver" data-id="${gEsc(x.id)}">已发放</button>`}</td></tr>`).join('');
  return `<div id="blindRoot">${gPanel('盲盒（一期一期上架，建议每期 20 个）',`<p class="note"><b>玩法</b>：每期配几种奖品（名称、等级、数量、价值、图片），数量加起来就是这一期的盲盒总数。开放时整期洗好牌，成员自己挑编号开盒，<b>每人每期限购 1 个</b>。盲盒里就是你配的公会 loot，开出后直接进下面“待发放”，你在游戏里发完点“已发放”。成员只能看到奖品清单和总数，<b>没卖完之前看不到别人开出了什么</b>，卖完后才一起公布谁开出了什么。买盲盒的 coin 全部销毁。价格每期可以不同。累计已销毁 <b>${rfM(d.burned)}</b>。</p>${list}`,'<button type="button" class="primary small" data-bb="new">新建一期</button>')}
  ${gPanel('待发放的盲盒奖品'+(todo?`（${todo} 件）`:''),rows?`<div style="overflow:auto;max-height:420px"><table><tbody>${rows}</tbody></table></div>`:'<p class="note">还没有人开盒。</p>')}</div>`;
}
let bbPid=0;
function bbPrizeRow(p={}){const pid='p'+(++bbPid);return `<tr data-bbp="${pid}"><td><input name="pname" maxlength="30" required value="${gEsc(p.name||'')}" placeholder="奖品名，如 8.3 大剑" style="width:150px"></td><td><select name="rarity">${BB_RAR.map(([k,l])=>`<option value="${k}" ${(p.rarity||'N')===k?'selected':''}>${l}</option>`).join('')}</select></td><td><input name="count" type="number" min="1" max="200" required value="${p.count||1}" style="width:64px"></td><td><input name="pvalue" type="number" min="0" step="any" value="${p.value??''}" placeholder="价值 m" style="width:84px"></td><td><input name="pnote" maxlength="120" value="${gEsc(p.note||'')}" placeholder="说明(可空)" style="width:150px"></td><td><div data-bbp-pics></div><label class="small" style="cursor:pointer">＋图片<input type="file" accept="image/*" multiple hidden data-bbp-file></label></td><td><button type="button" class="small danger" data-bbp-del>×</button></td></tr>`}
async function bbModal(id){
  const old=id?blindData.series.find(s=>s.id===id):null;
  const list=old?old.prizes.map(p=>({name:p.name,rarity:p.rarity,count:p.count,value:p.value/1e6,note:p.note,ids:p.images})):[{name:'8.3 武器',rarity:'S',count:1,value:14,note:'',ids:[]},{name:'6.3 装备',rarity:'R',count:3,value:1.5,note:'',ids:[]},{name:'虹吸能量 5 点',rarity:'N',count:16,value:0.05,note:'',ids:[]}];
  gModal(`<h2>${old?'编辑草稿':'新建一期盲盒'}</h2><form id="bbForm"><div class="gridform"><label class="field">这一期名称<input name="sname" required maxlength="40" value="${gEsc(old?old.name:'')}" placeholder="例如：第 3 期"></label><label class="field">每个盲盒价格（m，每期可以不同）<input name="price" type="number" min="0.000001" step="any" required value="${old?old.price/1e6:1}"></label><label class="field wide">说明（可空）<input name="note" maxlength="200" value="${gEsc(old?old.note:'')}"></label></div>
  <h3>这一期的奖品（数量加起来 = 盲盒总数，建议 20 个）</h3><div style="overflow:auto"><table><thead><tr><th>奖品</th><th>等级</th><th>数量</th><th>价值(m)</th><th>说明</th><th>图片（可 Ctrl+V 粘贴）</th><th></th></tr></thead><tbody id="bbPrizes">${list.map(bbPrizeRow).join('')}</tbody></table></div><div class="actions" style="justify-content:flex-start"><button type="button" class="small" data-bbp-add>+ 加一种奖品</button></div><p class="note" id="bbSum"></p>
  <label class="field">经办人<input name="operator" required maxlength="60" value="${gEsc(rfOp())}"></label><div class="actions"><button type="button" data-close>取消</button><button class="primary">保存草稿</button></div></form>`);
  const form=g$('#bbForm'),pics={};let last='';
  const rowsP=()=>[...form.querySelectorAll('[data-bbp]')];
  const drawPics=row=>{const box=row.querySelector('[data-bbp-pics]'),l=pics[row.dataset.bbp]||[];box.innerHTML=l.map((p,i)=>`<span style="position:relative;display:inline-block;margin:0 4px 4px 0"><img src="${p}" style="width:44px;height:44px;object-fit:cover;border-radius:6px"><button type="button" data-bbp-rm="${i}" style="position:absolute;right:-4px;top:-4px">×</button></span>`).join('')};
  const addPics=async(row,files)=>{const key=row.dataset.bbp;pics[key]=pics[key]||[];if(pics[key].length+files.length>3){gNotice('每个奖品最多 3 张图片。',true);return}try{pics[key]=pics[key].concat(await auCompressAll(files));drawPics(row)}catch(err){gNotice(err.message,true)}};
  if(old)for(const [i,p] of list.entries()){const row=rowsP()[i];pics[row.dataset.bbp]=[];for(const iid of p.ids){try{if(!bbPicCache[iid])bbPicCache[iid]=(await gApi('blindbox-image?id='+encodeURIComponent(iid))).data;pics[row.dataset.bbp].push(bbPicCache[iid])}catch{}}drawPics(row)}
  const sum=()=>{let n=0,cost=0;rowsP().forEach(r=>{const c=+r.querySelector('[name=count]').value||0,v=parseFloat(r.querySelector('[name=pvalue]').value)||0;n+=c;cost+=c*v});const price=parseFloat(form.elements.price.value)||0,rev=n*price,f=x=>x.toLocaleString('zh-CN',{maximumFractionDigits:3});
    g$('#bbSum').innerHTML=`盲盒总数 <b>${n}</b> 个${n===20?'':'（建议 20 个）'} · 卖完共收 <b>${f(rev)}m</b> · 奖品总值 <b>${f(cost)}m</b> · ${rev>=cost?`卖完净赚 <b class="positive">${f(rev-cost)}m</b>`:`<b class="negative">卖完要亏 ${f(cost-rev)}m</b>`}`};
  sum();form.addEventListener('input',sum);
  form.addEventListener('focusin',e=>{const r=e.target.closest('[data-bbp]');if(r)last=r.dataset.bbp});
  form.addEventListener('click',e=>{const r=e.target.closest('[data-bbp]');if(r)last=r.dataset.bbp;
    if(e.target.closest('[data-bbp-del]')){e.target.closest('[data-bbp]').remove();sum();return}
    if(e.target.closest('[data-bbp-add]')){g$('#bbPrizes').insertAdjacentHTML('beforeend',bbPrizeRow());return}
    const rm=e.target.closest('[data-bbp-rm]');if(rm){pics[r.dataset.bbp].splice(+rm.dataset.bbpRm,1);drawPics(r)}});
  form.addEventListener('change',e=>{const f=e.target.closest('[data-bbp-file]');if(!f)return;const row=f.closest('[data-bbp]'),files=[...f.files];f.value='';addPics(row,files)});
  const onPaste=e=>{if(!g$('#bbForm')){document.removeEventListener('paste',onPaste);return}const take=auPasteTake(e);if(!take)return;const row=rowsP().find(x=>x.dataset.bbp===last)||rowsP().slice(-1)[0];if(!row){gNotice('请先添加一种奖品。',true);return}take.then(files=>addPics(row,files)).catch(err=>gNotice((err&&err.message)||'粘贴失败，请改用选择文件。',true))};
  document.addEventListener('paste',onPaste);g$('#dialog').addEventListener('close',()=>document.removeEventListener('paste',onPaste),{once:true});
  form.onsubmit=e=>{e.preventDefault();
    const cards=rowsP().map(r=>{const q=n=>r.querySelector('[name='+n+']').value;return {name:q('pname').trim(),rarity:q('rarity'),count:+q('count'),value_m:q('pvalue')||'0',note:q('pnote').trim(),images:pics[r.dataset.bbp]||[]}});
    const f=form.elements,operator=f.operator.value.trim();try{localStorage.setItem('guildkit_operator',operator)}catch{}
    gRun(async()=>{await gApi('blindbox-save',{id:old?old.id:'',name:f.sname.value.trim(),note:f.note.value.trim(),price_m:f.price.value,cards,operator});g$('#dialog').close();await blindReload();gNotice('已保存为草稿，确认无误后点“开放售卖”。')})};
}
function blindboxBind(){
  const root=g$('#blindRoot');if(!root)return;
  g$('#view').querySelectorAll('[data-bb="new"]').forEach(b=>b.onclick=()=>bbModal(''));
  bbLoadThumbs();
  root.addEventListener('click',e=>{const b=e.target.closest('[data-bb]');if(!b||b.dataset.bb==='new')return;const act=b.dataset.bb,id=b.dataset.id;
    if(act==='edit')return bbModal(id);
    const ask={open:'开放后奖品和数量就不能再改了（盲盒会洗好存下来），成员马上可以买。确认开放？',close:'收起后成员不能再买，没卖出的盲盒作废（已开的不受影响）。确认收起？',delete:'确认删除这一期？'}[act];
    if(ask&&!confirm(ask))return;
    gRun(async()=>{await gApi('blindbox-action',{id,action:act,operator:rfOp()});await blindReload();gNotice({open:'已开放售卖。',close:'已收起。',delete:'已删除。',deliver:'已标记发放。',undo:'已撤回。'}[act])})});
}

/* ---- 网站抽奖(管理端，2026-12-25)：发一期抽奖，所有成员在网站免费参加，到点自动开奖 ---- */
let dwData=null,dwError='',dwReq='';const dwPics={};
async function loadDraws(){try{dwData=await gApi('draws');dwError=''}catch(e){dwError=e.message}gRender()}
async function drawsReload(){dwData=await gApi('draws');gRender()}
const dwPrize=p=>`${p.image?`<img data-dw-img="${gEsc(p.ref)}" alt="" style="width:36px;height:36px;object-fit:cover;border-radius:6px;vertical-align:middle;margin-right:6px;background:#ddd">`:''}<b>${gEsc(p.name)}</b> × ${p.count}`;
const dwRef=d=>d.prizes.forEach(p=>{p.ref=d.id+'.'+p.pos});
async function dwLoadPics(){for(const el of document.querySelectorAll('[data-dw-img]')){const id=el.dataset.dwImg;try{if(!dwPics[id])dwPics[id]=(await gApi('draws-image?id='+encodeURIComponent(id))).data;el.src=dwPics[id]}catch{}}}
function dwLive(d){
  const names=d.entries.map(e=>gEsc(e.name)).join('、');
  return `<div class="gear-block"><h4>${gEsc(d.title)}</h4>${d.note?`<p class="note">${gEsc(d.note)}</p>`:''}<p>${d.prizes.map(dwPrize).join('　')}</p><p>开奖时间 <b>${rfClock(d.ends)}</b>（还有 ${auLeft(d.ends)}） · 已参加 <b>${d.entries.length}</b> 人 · 名额 ${d.prizes.reduce((n,p)=>n+p.count,0)} · 经办 ${gEsc(d.operator)}</p>${names?`<details><summary>参加名单</summary><p class="note">${names}</p></details>`:''}<div class="actions"><button type="button" class="danger" data-dw-cancel="${gEsc(d.id)}">取消抽奖</button></div></div>`;
}
function dwDone(d){
  const by=pos=>d.wins.filter(w=>w.pos===pos).map(w=>gEsc(w.name)).join('、')||'没有人中';
  return `<tr><td class="muted">${rfClock(d.closed)}</td><td><b>${gEsc(d.title)}</b></td><td>${d.status==='cancelled'?'<span class="muted">已取消</span>':d.prizes.map(p=>`${gEsc(p.name)}：${by(p.pos)}`).join('<br>')}</td><td>${d.entries.length}</td><td>${gEsc(d.closed_by||d.operator)}</td></tr>`;
}
function drawsPage(){
  if(dwError)return gPanel('抽奖',`<p class="note negative">${gEsc(dwError)}</p>`);
  if(!dwData)return gPanel('抽奖','<p class="note">正在读取…</p>');
  dwData.draws.forEach(dwRef);
  const live=dwData.draws.filter(d=>d.status==='open'),past=dwData.draws.filter(d=>d.status!=='open'),items=past.flatMap(d=>d.wins.filter(w=>d.prizes[w.pos].kind==='item').map(w=>({...w,draw:d})));
  const wait=items.filter(w=>!w.done),done=items.filter(w=>w.done).slice(0,20),row=w=>`<tr><td><b>${gEsc(w.name)}</b></td><td>${gEsc(w.draw.prizes[w.pos].name)}</td><td>${gEsc(w.draw.title)}</td><td class="muted">${w.done?`${rfClock(w.done)} · ${gEsc(w.done_by)}`:rfClock(w.draw.closed)}</td><td><button type="button" data-dw-give="${w.done?'undo':'deliver'}" data-draw="${gEsc(w.draw.id)}" data-dw-who="${gEsc(w.member)}">${w.done?'撤回':'已发放'}</button></td></tr>`;
  const table=(head,rows)=>`<div style="overflow:auto"><table><thead><tr>${head.map(h=>`<th>${h}</th>`).join('')}</tr></thead><tbody>${rows}</tbody></table></div>`;
  return `<div id="drawsRoot">${gPanel('进行中的抽奖',`<p class="note">所有在册成员都能在网站“抽奖”页免费参加，每人一次，开奖前可以退出，每人最多中一个奖。到点自动开奖：⟦coin⟧ 自动进账本，实物进下面的待发名单。</p><div class="actions"><button type="button" class="primary" data-dw-new>发起抽奖</button></div>${live.map(dwLive).join('')||'<p class="note">现在没有进行中的抽奖。</p>'}`)}
  ${gPanel(`待发实物（${wait.length}）`,wait.length?table(['中奖人','奖品','哪一期','开奖时间',''],wait.map(row).join('')):'<p class="note">没有要发的实物。</p>')}
  ${done.length?gPanel('已发实物',table(['中奖人','奖品','哪一期','发放',''],done.map(row).join(''))):''}
  ${gPanel('历史抽奖',past.length?table(['开奖时间','标题','中奖名单','参加人数','经办'],past.map(dwDone).join('')):'<p class="note">还没有开过奖。</p>')}</div>`;
}
const dwLocal=ms=>new Date(ms+8*3600e3).toISOString().slice(0,16);      
function drawsModal(){
  dwReq=[...crypto.getRandomValues(new Uint8Array(12))].map(b=>b.toString(16).padStart(2,'0')).join('');
  const quick=[['10 分钟后',10],['1 小时后',60],['明天这时候',1440],['3 天后',4320]],rows=[];let next=0;
  gModal(`<h2>发起抽奖</h2><form id="dwForm"><div class="gridform"><label class="field">标题<input name="title" required maxlength="40" placeholder="例如：周末打赢了，抽奖"></label><label class="field">开奖时间（北京时间）<input name="ends" type="datetime-local" required value="${dwLocal(Date.now()+864e5)}"></label></div><p>${quick.map(([t,n])=>`<button type="button" data-dw-in="${n}">${t}</button>`).join(' ')}</p><h3>奖品</h3><div id="dwPrizes"></div><p><button type="button" data-dw-add="coin">加⟦coin⟧</button> <button type="button" data-dw-add="item">加实物</button></p><p class="note">排在前面的是大奖。每个人最多中一个。</p><label class="field">说明（可空）<input name="note" maxlength="200" placeholder="会显示在抽奖页上"></label><label class="field">经办人<input name="operator" required maxlength="60" value="${gEsc(rfOp())}"></label><p class="note" id="dwSum" role="status"></p><div class="actions"><button class="primary">发起</button><button type="button" data-close>取消</button></div></form>`);
  const form=g$('#dwForm'),box=g$('#dwPrizes');
  const sum=()=>{const n=rows.reduce((a,r)=>a+(Number(r.el.querySelector('[name=count]').value)||0),0),c=rows.filter(r=>r.kind==='coin').reduce((a,r)=>a+(Number(r.el.querySelector('[name=amount]').value)||0)*(Number(r.el.querySelector('[name=count]').value)||0),0);g$('#dwSum').textContent=`共 ${n} 个中奖名额，最多发出⟦coin⟧ ${Math.round(c*100)/100}m。`;return c};
  const add=kind=>{
    if(rows.length>=6)return gNotice('一期最多 6 种奖品。',true);
    const r={kind,image:'',el:document.createElement('div'),id:next++};r.el.className='gridform';r.el.style.alignItems='end';
    r.el.innerHTML=(kind==='coin'?'<label class="field">⟦coin⟧，每人多少（m）<input name="amount" type="number" min="0.1" max="1000" step="0.01" required value="5"></label>':'<label class="field">实物名称<input name="pname" required maxlength="40" placeholder="例如：8.3 大剑"></label><label class="field">图片（可空，可直接粘贴）<input type="file" accept="image/*"></label>')+`<label class="field">几个人中<input name="count" type="number" min="1" max="100" step="1" required value="1"></label><p><img alt="" hidden style="width:56px;height:56px;object-fit:cover;border-radius:6px;vertical-align:middle"> <button type="button" data-dw-rm>去掉</button></p>`;
    r.set=async file=>{try{r.image=await auCompress(file);const i=r.el.querySelector('img');i.src=r.image;i.hidden=false}catch(e){gNotice(e.message,true)}};
    const f=r.el.querySelector('[type=file]');if(f)f.onchange=()=>f.files[0]&&r.set(f.files[0]);
    r.el.querySelector('[data-dw-rm]').onclick=()=>{rows.splice(rows.indexOf(r),1);r.el.remove();sum()};
    rows.push(r);box.appendChild(r.el);sum();
  };
  add('coin');form.addEventListener('input',sum);
  form.addEventListener('click',e=>{const a=e.target.closest('[data-dw-add]'),q=e.target.closest('[data-dw-in]');if(a)add(a.dataset.dwAdd);if(q)form.elements.ends.value=dwLocal(Date.now()+q.dataset.dwIn*6e4)});
  // 粘贴截图：放进正在编辑的那一行实物，没有就放进第一个没图的实物
  const onPaste=e=>{if(!g$('#dwForm'))return document.removeEventListener('paste',onPaste);const items=rows.filter(r=>r.kind==='item'),to=items.find(r=>r.el.contains(document.activeElement))||items.find(r=>!r.image);if(!to)return;const take=auPasteTake(e);if(take)take.then(fs=>fs[0]&&to.set(fs[0])).catch(()=>gNotice('粘贴失败，请改用选择文件。',true))};
  document.addEventListener('paste',onPaste);g$('#dialog').addEventListener('close',()=>document.removeEventListener('paste',onPaste),{once:true});
  form.onsubmit=e=>{e.preventDefault();
    if(!rows.length)return gNotice('请至少加一种奖品。',true);
    const f=form.elements,ends=Date.parse(f.ends.value+':00+08:00')/1000,coins=sum();try{localStorage.setItem('guildkit_operator',f.operator.value)}catch{}
    const prizes=rows.map(r=>{const v=n=>r.el.querySelector(`[name=${n}]`).value.trim(),count=Number(v('count'));return r.kind==='coin'?{kind:'coin',amount_m:v('amount'),count}:{kind:'item',name:v('pname'),count,image:r.image}});
    if(!confirm(`发起“${f.title.value.trim()}”？\n开奖时间：${f.ends.value.replace('T',' ')}（北京时间）${coins?`\n开奖后最多自动发出⟦coin⟧ ${Math.round(coins*100)/100}m`:''}`))return;
    gRun(async()=>{await gApi('draws-create',{title:f.title.value,note:f.note.value,ends,prizes,operator:f.operator.value,request:dwReq});g$('#dialog').close();await drawsReload();gNotice('抽奖已发起，成员现在就能参加。')})};
}
function drawsBind(){
  const root=g$('#drawsRoot');if(!root)return;dwLoadPics();
  root.addEventListener('click',e=>{
    if(e.target.closest('[data-dw-new]'))return drawsModal();
    const c=e.target.closest('[data-dw-cancel]'),g=e.target.closest('[data-dw-give]');
    if(c){if(!confirm('取消后不会开奖，成员那边也看不到了。确认取消？'))return;gRun(async()=>{await gApi('draws-action',{action:'cancel',id:c.dataset.dwCancel,operator:rfOp()});await drawsReload();gNotice('抽奖已取消。')})}
    if(g)gRun(async()=>{await gApi('draws-action',{action:g.dataset.dwGive,id:g.dataset.draw,member:g.dataset.dwWho,operator:rfOp()});await drawsReload();gNotice(g.dataset.dwGive==='deliver'?'已标记发放。':'已撤回。')});
  });
}
