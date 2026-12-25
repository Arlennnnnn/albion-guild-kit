'use strict';
// Bottom-nav motion. Visual only: it never changes routes, state or data.
// Moving between two normal tabs slides the highlighted icon across; entering a tab pops its icon and label;
// the raised Home button pulses once. Disabled when the system asks for reduced motion.
(()=>{
 const still=matchMedia('(prefers-reduced-motion: reduce)');
 let prev=null;
 const read=()=>{
  const a=document.querySelector('#nav a.active');if(!a)return null;
  const r=a.querySelector('i').getBoundingClientRect();
  return {href:a.getAttribute('href'),cx:r.left+r.width/2,home:a.classList.contains('main-home')};
 };
 const play=(now)=>{
  const a=document.querySelector('#nav a.active');if(!a||!now)return;
  const icon=a.querySelector('i'),label=a.querySelector('span');
  if(!icon||!icon.animate)return;
  const ease='cubic-bezier(.22,1,.36,1)',spring='cubic-bezier(.34,1.56,.64,1)';
  if(!now.home&&prev&&!prev.home){
   const dx=prev.cx-now.cx;
   icon.animate([{transform:`translateX(${dx}px) scale(.88)`},{transform:'translateX(0) scale(1.14)',offset:.62},{transform:'translateX(0) scale(1)'}],{duration:560,easing:'cubic-bezier(.45,.1,.25,1)'});
  }else{
   icon.animate([{transform:'translateY(4px) scale(.72)'},{transform:'translateY(-4px) scale(1.16)',offset:.55},{transform:'translateY(0) scale(1)'}],{duration:440,easing:spring});
  }
  if(label)label.animate([{opacity:0,transform:'translateY(6px)'},{opacity:1,transform:'translateY(0)'}],{duration:300,easing:ease});
  if(now.home){a.classList.add('ping');setTimeout(()=>a.classList.remove('ping'),600)}
 };
 // render() 在一次点击里会连续跑 2–3 次（保存同步、数据到达）。每次都会重建底栏，正在播放的图标动画被打断，
 // 手机上就表现为一闪一闪。所以：底栏内容没变时，保留上一次的节点（动画继续播放），只有真的变了才换新并播放。
 const norm=h=>h.replace(/\s*\bping\b/g,'');
 const base=render;
 render=function(){
  const bar=document.querySelector('#nav'),before=bar?norm(bar.innerHTML):null,kept=bar?[...bar.childNodes]:[];
  base.apply(this,arguments);
  const bar2=document.querySelector('#nav');
  const unchanged=bar2&&before!==null&&norm(bar2.innerHTML)===before&&kept.length;
  if(unchanged)bar2.replaceChildren(...kept);
  const now=read();
  
  void play;
  if(now)prev=now;
 };
 prev=read();
})();
