'use strict';
// MASS team switch motion. Visual only: when the selected team changes, the new black bar grows to its wide size
// while the old one shrinks back, colours cross-fade, and the new team's count pops. Disabled for reduced motion.
// A change is usually followed by a second re-render within a few milliseconds (shared-state save), which replaces the
// DOM; the motion is therefore resumed on the fresh nodes from the time already elapsed.
(()=>{
 const still=matchMedia('(prefers-reduced-motion: reduce)');
 const GROW=3.6,DARK='#141416',IDLE='rgba(20,20,22,0)',MUTED='#55555b',DUR=460;
 const ease='cubic-bezier(.22,1,.36,1)',spring='cubic-bezier(.34,1.56,.64,1)';
 let prev=null,run=null;
 const play=(sw,cur,old,elapsed)=>{
  const nb=sw.querySelector(`[data-team-select="${cur}"]`),ob=sw.querySelector(`[data-team-select="${old}"]`);
  if(!nb||!ob||!nb.animate)return;
  const go=(el,frames,opts)=>{const a=el.animate(frames,opts);a.currentTime=elapsed;return a};
  go(nb,[{flexGrow:1,backgroundColor:IDLE,color:MUTED},{flexGrow:GROW,backgroundColor:DARK,color:'#fff'}],{duration:DUR,easing:ease});
  go(ob,[{flexGrow:GROW,backgroundColor:DARK,color:'#fff'},{flexGrow:1,backgroundColor:IDLE,color:MUTED}],{duration:DUR,easing:ease});
  const count=nb.querySelector('b');
  if(count)go(count,[{transform:'scale(.6)'},{transform:'scale(1.18)',offset:.55},{transform:'scale(1)'}],{duration:DUR+120,easing:spring});
  const fill=nb.querySelector('.team-prog i');
  if(fill){const w=fill.style.width;go(fill,[{width:'0%'},{width:w}],{duration:DUR+200,easing:ease})}
 };
 const base=render;
 render=function(){
  base.apply(this,arguments);
  const sw=document.querySelector('.team-switch');
  if(!sw){prev=null;run=null;return}
  const cur=sw.querySelector('[aria-pressed="true"]')?.dataset.teamSelect||null;
  const now=performance.now();
  if(prev&&cur&&prev!==cur&&!still.matches){
   run={cur,old:prev,start:now};
   play(sw,cur,prev,0);
  }else if(run&&run.cur===cur&&now-run.start<DUR&&!still.matches){
   play(sw,cur,run.old,now-run.start);
  }
  prev=cur;
 };
 prev=document.querySelector('.team-switch [aria-pressed="true"]')?.dataset.teamSelect||null;
})();
