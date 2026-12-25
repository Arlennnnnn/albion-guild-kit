'use strict';
// 成员站不再有管理员视角：管理员功能已并入公会后台（后台 → MASS管理）。
// 这里把右上角按钮改成登出，并确保任何残留的管理员状态都被关掉；原管理员代码保留但不可达。
const memberLogoutText=['登出','登出','Log out','ออกจากระบบ','로그아웃','Đăng xuất'];
const memberAdminRoutes=['manage','mass-create','templates'];
// 一次点击里 render() 会连续跑 2–3 次（保存同步、数据到达）。内容没变时保留上一次的页面节点，不重建，
// 避免手机上切页时整页被反复替换而一闪一闪。路由变了、或内容真的变了才换成新的。
let keptRoute=null;
const renderBeforeMemberOnly=render;
render=()=>{
  s.admin=false;
  if(memberAdminRoutes.includes(location.hash.slice(1)))location.hash='home';
  const view=document.querySelector('#view'),route=location.hash,before=view.innerHTML,nodes=[...view.childNodes];
  renderBeforeMemberOnly();
  const view2=document.querySelector('#view');
  if(keptRoute===route&&nodes.length&&view2.innerHTML===before)view2.replaceChildren(...nodes);
  keptRoute=route;
};
const bindBeforeMemberOnly=bind;
bind=()=>{
  bindBeforeMemberOnly();
  const old=$('#mode');
  if(!old)return;
  const text=memberLogoutText[languages.indexOf(lang)]||memberLogoutText[0];
  if(old.dataset.memberOnly){old.hidden=!s.logged;if(old.textContent!==text){old.textContent=text;old.setAttribute('aria-label',text)}return} // 已处理过，不重建
  const button=old.cloneNode(false); // 丢弃旧的“切换管理员”监听
  button.id='mode';button.className='logout-button';button.hidden=old.hidden;button.dataset.memberOnly='1';
  button.textContent=text;button.setAttribute('aria-label',text);
  button.onclick=()=>{if(window.memberLogout)window.memberLogout();else{s.logged=false;render()}};
  old.replaceWith(button);
};
// 手机上点底部栏会让页面整页重新加载（用 ?debug=1 看到 loads 在涨、秒数归零）。某些手机浏览器/内置浏览器遇到地址里 # 变化就会重载，
// 所以站内的 #链接改成不触发浏览器导航：拦截点击，用 history.pushState 改地址，再自己渲染。返回键（popstate）同样自己渲染。
document.addEventListener('click',e=>{
  const link=e.target.closest?.('a[href^="#"]');
  if(!link||e.defaultPrevented||e.button||e.metaKey||e.ctrlKey||e.shiftKey||e.altKey)return;
  const target=link.getAttribute('href');
  if(target.length<2)return;
  e.preventDefault();
  const changed=location.hash!==target;
  if(changed)history.pushState(null,'',location.pathname+location.search+target);
  render();
  if(changed){window.scrollTo(0,0);announceRoute()}
});
// 2026-12-18 审查：pushState 不会触发 hashchange，首页/MASS/战报/捐精等模块挂在 hashchange 上的刷新全都失效了。
// 站内跳转后补发一次 hashchange（不会让浏览器导航），各模块原来的监听照常工作。返回键时浏览器自己会发，不重复。
function announceRoute(){try{dispatchEvent(new HashChangeEvent('hashchange'))}catch{dispatchEvent(new Event('hashchange'))}}
window.guildkitGo=target=>{if(location.hash===target)return;history.pushState(null,'',location.pathname+location.search+target);render();window.scrollTo(0,0);announceRoute()};
addEventListener('popstate',()=>render());
render();
