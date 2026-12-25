'use strict';
// Home layout: today's MASS entry on the left of the first screen, one compact leaderboard on the right
// (attendance / kills switch at its top-right corner), then the member's own achievements underneath.
// Display only; data comes from the same sources as before (hero(), rankingPeople(), rankMembers(), primary()).
// The switch reuses the existing [data-rank] buttons, so the choice is the same state the old leaderboard used.
(()=>{
 const placeLabel=p=>p.place<=3?`<i class="top${p.place}">${p.place}</i>`:`<i>${p.place}</i>`;
 const miniRank=()=>{
  const key=s.rank==='kills'?'kills':'attendance';
  const toggle=`<div class="tabs mini-tabs seg-switch" data-switch="home-rank" role="group" aria-label="${t('leaderboard')}"><button data-rank="attendance" aria-pressed="${key==='attendance'}">${t('attendance')}</button><button data-rank="kills" aria-pressed="${key==='kills'}">${t('kills')}</button></div>`;
  const head=`<div class="mini-rank-head"><h3>${t('leaderboard')}<small>${t('all_time')}</small></h3>${toggle}</div>`;
  if(!realProfile)return `<section class="card mini-rank">${head}<p class="hint">${profileError?st('loadFailed'):bt('loading')}</p></section>`;
  const result=rankMembers(rankingPeople(),key);
  const rows=result.rows.slice(0,document.documentElement.hasAttribute('data-pc')?10:5).map(p=>`<li class="${p.id===realProfile.viewer.id?'mine':''}">${placeLabel(p)}<span>${esc(p.n)}</span><b>${p.value}</b></li>`).join('');
  const me=result.me?`<div class="mini-self"><span>${esc(realProfile.viewer.name)}</span><b>#${result.me.place}<small> / ${result.total}</small></b></div>`:'';
  return `<section class="card mini-rank">${head}<ol>${rows}</ol>${me}</section>`;
 };
 home=()=>welcomeCard()
  +`<div class="home-top"><div class="home-mass">${hero()}<div class="home-shortcuts"><a href="#history">${t('mass_history')} ${navIcon('mass')}</a><a href="#accounts">${t('accounts')} ${navIcon('accounts')}</a></div></div>`
  +`<div class="home-ranks">${miniRank()}</div></div>`
  +`<div class="home-achv"><div class="home-achv-card">${primary()}</div></div>`;   // 成就徽章/徽章外观/公会徽章三个入口已从首页移除（仍可在“我的”里查看）
 render();
})();

/* ===== PC 新版布局开关与侧栏动效：?pc=new 打开（记在本机浏览器），?pc=old 关闭 ===== */
(()=>{
  // 电脑新版现在是默认；想回到旧版：网址后加 ?pc=old（记在本机浏览器），?pc=new 再切回来
  let on=true;
  try{const q=new URLSearchParams(location.search).get('pc');if(q==='old')localStorage.setItem('jg-pc','old');if(q==='new')localStorage.removeItem('jg-pc');on=localStorage.getItem('jg-pc')!=='old'}catch{}
  if(!on)return;
  const mq=matchMedia('(min-width:1024px)');
  const make=(id,html,cls)=>{const e=document.createElement('div');e.id=id;if(cls)e.className=cls;if(html)e.innerHTML=html;document.body.appendChild(e);return e};
  const sb=make('pcSb','<div style="font-size:'+Math.min(52,Math.max(15,Math.floor(290/'⟦guild_en⟧'.length)))+'px" class="pc-logo notranslate" translate="no" lang="en" aria-label="⟦guild_en⟧">⟦guild_en⟧</div><div class="pc-sub">GUILD</div><div class="pc-me" id="pcMe"></div>');
  const slab=make('pcSlab'),sweep=make('pcSweep'),ret=make('pcRet','<i></i><i></i><i></i><i></i>');
  let lastHref=null;
  const place=()=>{
    const nav=document.getElementById('nav'),logged=!!nav&&!nav.hidden&&mq.matches;      // 没登录（登录页）时不启用新布局
    document.documentElement.toggleAttribute('data-pc',logged);
    const active=logged?nav.querySelector('a.active'):null;
    const show=logged;sb.style.display=show?'':'none';slab.style.opacity=active?'1':'0';ret.style.display=active?'':'none';
    const me=document.getElementById('pcMe');
    if(me){const name=typeof viewerName==='function'?viewerName():'';me.innerHTML=name?`<b>${String(name).replace(/[<>&]/g,'')}</b>${typeof viewerBoxTag==='function'?viewerBoxTag():''}`:''}
    if(!active)return;
    const r=active.getBoundingClientRect();
    [slab,ret,sweep].forEach(e=>{e.style.top=r.top+'px'});
    const href=active.getAttribute('href');
    if(href!==lastHref){
      lastHref=href;
      [ret,sweep].forEach(e=>{e.classList.remove('go');void e.offsetWidth;e.classList.add('go')});      // 切换页面时：瞄准框锁定 + 白光扫过
    }
  };
  const start=()=>{
    const nav=document.getElementById('nav');
    if(nav)new MutationObserver(place).observe(nav,{childList:true,attributes:true,attributeFilter:['hidden']});
    // 账目页：公会成员、全部明细、虹吸流水这几块在电脑版始终展开（不用再点开）
    const view=document.getElementById('view'),keepOpen=()=>{if(document.documentElement.hasAttribute('data-pc')&&view)view.querySelectorAll('.acct-members,.acct-more,.acct-siphon-history,.profile-accordion').forEach(d=>{if(!d.open)d.open=true})};
    if(view){new MutationObserver(keepOpen).observe(view,{childList:true});keepOpen()}
    mq.addEventListener?.('change',place);addEventListener('resize',place);addEventListener('hashchange',()=>setTimeout(place,0));
    place();
  };
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',start);else start();
})();
