/* 成员卡片展示页：3D 轮转陈列台（2026-12-21 用户选 C）
   GUILDKIT_SHOWCASE.ring(host, cards, {onPick}) 在 host 里画一圈卡；host 离开页面后动画自动停。
   手感：按时间积分的临界阻尼弹簧（掉帧也一样顺）、拖动带惯性、松手吸附最近一张、
   明暗/大小按离正面角度连续变化，背面的卡渐隐后不再绘制。 */
(function(){
 const F=()=>window.GUILDKIT_FACES;
 function ring(host,cards,opt={}){
  host.innerHTML='';host.classList.add('sc-ring');
  if(!cards.length)return null;
  const small=host.clientWidth<700,N=cards.length,step=360/Math.max(N,3);
  const R=Math.max(small?200:300,Math.round((small?150:230)/Math.tan(Math.PI/Math.max(N,3))));
  host.style.setProperty('--sc-z',small?.68:1);
  const stage=document.createElement('div');stage.className='sc-stage';
  const rot=document.createElement('div');rot.className='sc-rot';
  const cap=document.createElement('p');cap.className='sc-cap';
  const nav=d=>{const b=document.createElement('button');b.type='button';b.className='sc-nav '+(d<0?'l':'r');b.textContent=d<0?'‹':'›';b.setAttribute('aria-label',d<0?'上一张':'下一张');b.onclick=e=>{e.stopPropagation();go(d)};return b};
  host.append(stage,rot,nav(-1),nav(1),cap);
  const cs=cards.map((c,i)=>{const el=document.createElement('div');el.className='sc-card';
   const j=document.createElement('div');j.className='jcell';el.append(j);el.insertAdjacentHTML('beforeend','<i class="sc-sh"></i><i class="sc-gw"></i>');rot.append(el);
   try{(opt.mount||((h,b)=>F().mount(h,b)))(j,F().build(c))}catch(e){console.error(e)}
   el._sh=el.querySelector('.sc-sh');el._gw=el.querySelector('.sc-gw');
   el.addEventListener('click',()=>{if(moved)return;const d=((i*step-snap(target))%360+540)%360-180;if(Math.abs(d)>1){target+=d;idle=performance.now()}else opt.onPick&&opt.onPick(c)});
   return el});
  let ang=0,vel=0,target=0,drag=null,moved=false,lt=performance.now(),idle=lt,shown=-1;const W=11;
  const snap=a=>Math.round(a/step)*step;
  function go(d){target=snap(target)+d*step;idle=performance.now()}
  host.addEventListener('pointerdown',e=>{if(e.target.closest('.sc-nav'))return;drag={x:e.clientX,a:ang,t:e.timeStamp,vx:0};moved=false});
  host.addEventListener('pointermove',e=>{if(!drag)return;const dx=e.clientX-drag.x;if(Math.abs(dx)>5&&!moved){moved=true;try{host.setPointerCapture(e.pointerId)}catch(_){}}
   if(!moved)return;const na=drag.a-dx*(small?.42:.28);drag.vx=(na-ang)/Math.max(1,e.timeStamp-drag.t)*16;drag.t=e.timeStamp;ang=target=na;vel=0});
  const up=()=>{if(!drag)return;if(moved){vel=drag.vx*62.5;target=snap(ang+drag.vx*12)}drag=null;idle=performance.now();setTimeout(()=>moved=false,0)};
  host.addEventListener('pointerup',up);host.addEventListener('pointercancel',up);
  host.addEventListener('wheel',e=>{if(Math.abs(e.deltaX)<Math.abs(e.deltaY)&&!e.shiftKey)return;e.preventDefault();go(Math.sign(e.deltaX||e.deltaY))},{passive:false});
  host.tabIndex=0;host.addEventListener('keydown',e=>{if(e.key==='ArrowLeft'){go(-1);e.preventDefault()}if(e.key==='ArrowRight'){go(1);e.preventDefault()}});
  function frame(t){
   if(!host.isConnected)return;
   const dt=Math.min(.05,(t-lt)/1000);lt=t;
   if(!drag){if(N>1&&t-idle>5000)target+=dt*4;for(let k=0;k<2;k++){const h=dt/2;vel+=(W*W*(target-ang)-2*W*vel)*h;ang+=vel*h}}
   rot.style.transform=`translateZ(${-R}px) rotateY(${-ang}deg)`;
   cs.forEach((c,i)=>{const d=((i*step-ang)%360+540)%360-180,f=(Math.cos(d*Math.PI/180)+1)/2,ad=Math.abs(d);
    c.style.transform=`rotateY(${i*step}deg) translateZ(${R}px) scale(${(.82+.26*f*f*f).toFixed(3)})`;
    c._sh.style.opacity=(.72*(1-f*f)).toFixed(3);c._gw.style.opacity=Math.max(0,(f-.9)/.1).toFixed(3);
    c.style.opacity=(ad<95?1:ad>125?0:1-(ad-95)/30).toFixed(3);const hid=ad>128;if(c._b!==hid){c._b=hid;c.style.visibility=hid?'hidden':''}
    c.style.zIndex=Math.round(f*100)});
   const cur=((Math.round(ang/step)%N)+N)%N;if(cur!==shown){shown=cur;cap.textContent=(opt.label?opt.label(cards[cur]):cards[cur].title)||''}
   requestAnimationFrame(frame)}
  requestAnimationFrame(frame);
  return {go};
 }
 window.GUILDKIT_SHOWCASE={ring};
})();
