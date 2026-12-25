"use strict";
// MASS 报名页与首页使用同一条规则：没有“已发布”的 MASS（管理员发布、未过期）时，MASS 报名页留白，只显示“尚未发布MASS”。
// 规则本身在 home-event-ui.js 的 published()；这里只在最后一层包住 mass()。
(()=>{
 const inner=mass;
 mass=()=>{
  const published=window.GUILDKIT_PUBLISHED_MASS;
  if(typeof published==='function'&&shared.ready&&!published())
   return `<p class="mass-none" role="status" style="padding:30vh 0;text-align:center;color:#75757b;font-size:17px;font-weight:700">${tr('尚未发布MASS','尚未發佈MASS','No MASS published','ยังไม่มี MASS','게시된 MASS 없음','Chưa có MASS nào được đăng')}</p>`;
  return inner();
 };
 render();
})();
