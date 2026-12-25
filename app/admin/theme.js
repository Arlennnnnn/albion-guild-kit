/* ⟦coin⟧账本、虹吸库存：把每一块做成"大卡片"（深色标题条 + 右上角条数 + 限高滚动的紧凑列表）。
   只加 class 和条数标签，不改任何数据与事件。 */
(function(){
'use strict';
const PAGES=['ledger','siphon'];
function scan(){
  const page=document.body.dataset.page;
  if(!PAGES.includes(page))return;
  document.querySelectorAll('#view .panel').forEach(p=>{
    const table=p.querySelector('table');
    const head=p.querySelector(':scope > .panelhead');
    if(!table||!head)return;
    p.classList.add('bigcard');
    const title=head.querySelector('h2')?.textContent||'';
    if(page==='siphon'&&/成员库存|存取流水/.test(title))p.classList.add('bc-half');
    const rows=table.tBodies[0]?.rows.length||0;
    const old=head.querySelector('.tag');
    if(old)old.classList.add('bc-count');
    else if(!head.querySelector('.bc-count')){
      const chip=document.createElement('span');chip.className='bc-count';chip.textContent=rows+' 条';head.append(chip);
    }
  });
}
let queued=false;
function schedule(){if(queued)return;queued=true;requestAnimationFrame(()=>{queued=false;scan()})}
function start(){
  const view=document.getElementById('view');
  if(view)new MutationObserver(schedule).observe(view,{childList:true,subtree:true});
  scan();
}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',start);else start();
})();
