'use strict';
// Sliding, draggable segmented switch for every .seg-switch group (home leaderboard, accounts page).
// Visual only: choosing a segment clicks the original button, so the existing handlers (data-rank, data-account)
// keep doing the real work. Tap a segment, or press and drag the dark thumb sideways and let go.
// Re-renders replace the DOM, so the slide is replayed on the fresh thumb from where the old one was, and resumed
// if a second re-render lands within the animation window.
(()=>{
 const still=matchMedia('(prefers-reduced-motion: reduce)');
 const DUR=440,spring='cubic-bezier(.34,1.3,.64,1)';
 const state=new Map();
 let startOverride=null;
 const buttons=sw=>[...sw.querySelectorAll(':scope>button')];
 const play=(thumb,btns,idx,r,elapsed)=>{
  const t=thumb.animate([{transform:`translateX(${r.from}px)`},{transform:'translateX(0px)'}],{duration:DUR,easing:spring});t.currentTime=elapsed;
  const on=btns[idx],off=btns[r.prevIdx];
  if(on&&on.animate){const c=on.animate([{color:'#141416'},{color:'#ffffff'}],{duration:DUR,easing:'ease-out'});c.currentTime=elapsed}
  if(off&&off!==on&&off.animate){const c=off.animate([{color:'#ffffff'},{color:getComputedStyle(off).color}],{duration:DUR,easing:'ease-out'});c.currentTime=elapsed}
 };
 const wire=(sw,thumb,btns,idx,id)=>{
  let drag=null;
  sw.addEventListener('pointerdown',e=>{
   if(e.pointerType==='mouse'&&e.button!==0)return;
   drag={x:e.clientX,idx,w:thumb.getBoundingClientRect().width,n:btns.length,moved:false,dx:0,pid:e.pointerId};
  });
  sw.addEventListener('pointermove',e=>{
   if(!drag)return;
   const dx=e.clientX-drag.x;
   if(!drag.moved&&Math.abs(dx)>6){drag.moved=true;try{sw.setPointerCapture(drag.pid)}catch{}sw.classList.add('dragging')}
   if(drag.moved){
    const min=-drag.idx*drag.w,max=(drag.n-1-drag.idx)*drag.w;
    drag.dx=Math.max(min,Math.min(max,dx));thumb.style.transform=`translateX(${drag.dx}px)`;
   }
  });
  const end=()=>{
   if(!drag)return;
   const d=drag;drag=null;sw.classList.remove('dragging');
   if(!d.moved)return;
   const target=Math.min(d.n-1,Math.max(0,Math.round(d.idx+d.dx/d.w)));
   if(target!==d.idx){startOverride={id,px:d.dx-(target-d.idx)*d.w};btns[target].click()}
   else if(thumb.animate){thumb.style.transform='';thumb.animate([{transform:`translateX(${d.dx}px)`},{transform:'translateX(0px)'}],{duration:260,easing:'ease-out'})}
  };
  sw.addEventListener('pointerup',end);sw.addEventListener('pointercancel',end);
 };
 const enhance=()=>{
  document.querySelectorAll('.seg-switch').forEach(sw=>{
   const id=sw.dataset.switch||'switch',btns=buttons(sw),n=btns.length;
   const idx=Math.max(0,btns.findIndex(b=>b.getAttribute('aria-pressed')==='true'));
   sw.style.setProperty('--n',n);sw.style.setProperty('--i',idx);
   let thumb=sw.querySelector(':scope>.seg-thumb');
   if(!thumb){thumb=document.createElement('i');thumb.className='seg-thumb';thumb.setAttribute('aria-hidden','true');sw.prepend(thumb)}
   const st=state.get(id),now=performance.now();
   if(!still.matches&&thumb.animate){
    if(st&&st.idx!==idx){
     const w=thumb.getBoundingClientRect().width;
     const from=startOverride&&startOverride.id===id?startOverride.px:(st.idx-idx)*w;
     startOverride=null;
     const r={from,start:now,prevIdx:st.idx};
     state.set(id,{idx,run:r});play(thumb,btns,idx,r,0);
    }else if(st&&st.run&&now-st.run.start<DUR){
     play(thumb,btns,idx,st.run,now-st.run.start);
    }else state.set(id,{idx,run:null});
   }else state.set(id,{idx,run:null});
   wire(sw,thumb,btns,idx,id);
  });
 };
 const base=render;
 render=function(){base.apply(this,arguments);enhance()};
 enhance();
})();
