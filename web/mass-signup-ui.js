'use strict';
// MASS sign-up flow (member view). Visual/interaction only; the sign-up state and its checks are unchanged.
// Sign up:  tap "报名" on a free slot -> row highlights and the button pops; the "确认报名" bar slides up (not pinned).
// Cancel:   after signing up, tap your own ID in the list (or the button in the "my slot" card) -> the bar slides up
//           with "取消报名" (confirm) and "保留". Confirming runs the original cancel handler.
// A change is usually followed by a second re-render a few ms later (shared-state save) that replaces the DOM,
// so the motion is resumed on the fresh nodes from the time already elapsed.
(()=>{
 const still=matchMedia('(prefers-reduced-motion: reduce)');
 const DUR=560,ease='cubic-bezier(.22,1,.36,1)',spring='cubic-bezier(.34,1.56,.64,1)';
 let prevKey='',cancelOpen=false,run=null;
 const L=(...a)=>tr(...a);
 const fx=(el,frames,opts,elapsed)=>{if(!el||!el.animate)return;const a=el.animate(frames,opts);a.currentTime=elapsed};
 const openCancel=()=>{cancelOpen=true;s.draftSlot='';save();render()};
 const play=(mode,elapsed)=>{
  const bar=document.querySelector('.signup-confirm');
  if(mode==='pick'){
   const row=document.querySelector('.signup-row.picked'),btn=row&&row.querySelector('.choose-slot');
   fx(row,[{backgroundColor:'rgba(220,47,54,.34)',transform:'scale(1.025)'},{backgroundColor:'rgba(220,47,54,.10)',transform:'scale(1)'}],{duration:DUR,easing:ease},elapsed);
   fx(btn,[{transform:'scale(.7)'},{transform:'scale(1.22)',offset:.5},{transform:'scale(1)'}],{duration:DUR,easing:spring},elapsed);
   fx(btn,[{boxShadow:'0 0 0 0 rgba(220,47,54,.6)'},{boxShadow:'0 0 0 16px rgba(220,47,54,0)'}],{duration:DUR+80,easing:'ease-out'},elapsed);
  }else{
   const row=document.querySelector('.signup-row.cancelling'),id=row&&row.querySelector('.my-id-tap');
   fx(row,[{backgroundColor:'rgba(20,20,22,.22)',transform:'scale(1.025)'},{backgroundColor:'rgba(20,20,22,.07)',transform:'scale(1)'}],{duration:DUR,easing:ease},elapsed);
   fx(id,[{transform:'scale(.8)'},{transform:'scale(1.16)',offset:.5},{transform:'scale(1)'}],{duration:DUR,easing:spring},elapsed);
   fx(id,[{boxShadow:'0 0 0 0 rgba(20,20,22,.45)'},{boxShadow:'0 0 0 14px rgba(20,20,22,0)'}],{duration:DUR+80,easing:'ease-out'},elapsed);
  }
  if(run&&run.opening)fx(bar,[{transform:'translateY(150%)',opacity:0},{transform:'translateY(-8px)',opacity:1,offset:.7},{transform:'translateY(0)',opacity:1}],{duration:DUR,easing:ease},elapsed);
 };
 const base=render;
 render=function(){
  base.apply(this,arguments);
  const bar=document.querySelector('.sticky-actions');
  if(!bar||!bar.querySelector('#confirmSignup')){prevKey='';cancelOpen=false;run=null;return}
  const member=!!s.reg&&!s.sealed&&!s.admin;
  if(!member)cancelOpen=false;
  // your own ID becomes a button that opens the cancel bar; the "my slot" card gets the same entry
  if(member){
   document.querySelectorAll('.signup-person .my-id').forEach(el=>{
    el.classList.add('my-id-tap');el.setAttribute('role','button');el.tabIndex=0;
    el.onclick=openCancel;el.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();openCancel()}};
    if(cancelOpen)el.closest('.signup-row')?.classList.add('cancelling');
   });
   const assign=document.querySelector('.assignment');
   if(assign&&!assign.querySelector('.assignment-cancel')){
    assign.insertAdjacentHTML('beforeend',`<button type="button" class="assignment-cancel">${t('cancel_signup')}</button>`);
    assign.querySelector('.assignment-cancel').onclick=openCancel;
   }
  }
  const row=document.querySelector('.signup-row.picked');
  const mode=cancelOpen?'cancel':(row&&!s.sealed&&!s.admin?'pick':'');
  bar.classList.add('signup-confirm');bar.dataset.open=mode?'1':'0';bar.dataset.mode=mode;
  if(mode==='pick'){
   const team=document.querySelector('.team-switch [aria-pressed="true"] .team-letter')?.textContent||'';
   const name=row.querySelector('.signup-weapon b')?.textContent||'',role=row.querySelector('.signup-weapon small')?.textContent||'';
   bar.insertAdjacentHTML('afterbegin',`<div class="signup-confirm-info"><b>${esc(team)} · ${esc(name)}</b><small>${esc(role)}</small></div>`);
   bar.insertAdjacentHTML('beforeend',`<button type="button" id="cancelPick">${L('取消','取消','Cancel','ยกเลิก','취소','Hủy')}</button>`);
   bar.querySelector('#cancelPick').onclick=()=>{s.draftSlot='';save();render()};
  }else if(mode==='cancel'){
   const idx=Math.max(0,teams.findIndex(x=>x.id===s.reg.team));
   bar.insertAdjacentHTML('afterbegin',`<div class="signup-confirm-info"><b>${esc(teamTag(idx+1))} · ${esc(wn(s.reg.weapon))}</b><small>${esc(L('取消后这个位置会释放','取消後這個位置會釋放','Your slot will be released','ตำแหน่งนี้จะถูกปล่อยว่าง','취소하면 자리가 비워집니다','Vị trí của bạn sẽ được giải phóng'))}</small></div>`);
   bar.insertAdjacentHTML('beforeend',`<button type="button" id="confirmCancelReg">${t('cancel_signup')}</button><button type="button" id="keepReg">${L('保留','保留','Keep','เก็บไว้','유지','Giữ')}</button>`);
   bar.querySelector('#confirmCancelReg').onclick=()=>document.querySelector('#cancelSignup')?.click();
   bar.querySelector('#keepReg').onclick=()=>{cancelOpen=false;render()};
  }
  const key=mode?mode+':'+(mode==='pick'?s.draftSlot:'reg'):'',now=performance.now();
  if(key&&key!==prevKey&&!still.matches){run={key,mode,start:now,opening:!prevKey};play(mode,0)}
  else if(key&&run&&run.key===key&&now-run.start<DUR&&!still.matches)play(run.mode,now-run.start);
  prevKey=key;
 };
})();
