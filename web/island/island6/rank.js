
const LIVE=/^\/island(\/|$)/.test(location.pathname);
export const TR={sky:'浮空水道',sea:'环岛划船赛'};
const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
export function rank({el,$,fm}){
const DEMO=['Yunzhong','Santhes','Dornwyn','Qinglan','Mokai','Fenglin','Astera','Luoxue','Kestrel','Baiyu','Orrin','Shuangye'],DS=['d10','','E','','X','','','d5','','','',''],demo=k=>({me:null,total:12,rows:DEMO.map((n,i)=>({n:DEMO[(i*(k==='sea'?5:7)+3)%12],s:DS[(i*(k==='sea'?5:7)+3)%12],ms:Math.round((k==='sea'?88.4:73.6)*1000+i*1730+(i*i%7)*310),at:1766300000-i*40000}))});
const api=async data=>{const ac=new AbortController(),t=setTimeout(()=>ac.abort(),12000);try{const r=await fetch('/api/isle-rank',data?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data),credentials:'same-origin',signal:ac.signal}:{cache:'no-store',credentials:'same-origin',signal:ac.signal});const j=await r.json().catch(()=>null);if(!r.ok||!j||j.error)throw new Error(j&&j.error||'排行榜暂时读不到');return j}catch(e){throw new Error(/abort|fetch|network/i.test(e.name+e.message)?'网络不通，成绩没有上传':e.message)}finally{clearTimeout(t)}};
let run=null,seq=0,D=null;
const local=()=>{const o={};for(const k in TR){const d=demo(k);let b=null;try{b=JSON.parse(localStorage.getItem('guildkit_isle6_'+(k==='sea'?'race':'sky'))||'null')}catch{}if(b){d.rows.push({n:'我',s:'',ms:Math.round(b.t*1000),me:true});d.rows.sort((a,b)=>a.ms-b.ms);d.total++;d.me={rank:d.rows.findIndex(r=>r.me)+1,ms:Math.round(b.t*1000)}}o[k]=d}return{demo:true,tracks:o}};
// 开局先向服务器要一张号，完赛凭号交成绩
const start=k=>{const q=++seq;run=LIVE?api({op:'start',track:k}).then(r=>r.run).catch(e=>({err:e.message})):null;return q};
async function finish(k,ms){if(!LIVE)return D=local();const r=await run;run=null;if(!r||r.err)throw new Error(r&&r.err||'这一局没有登记，成绩没有上传');return D=await api({op:'finish',run:r,ms:Math.round(ms)})}
const load=async()=>D=LIVE?await api():local();
const plate=r=>`<b class="slot-id" style="--sc:#c9a14a"><span class="slot-name jns${r.s&&r.s!=='bubble'?' ns-'+esc(r.s):''}">${esc(r.n)}</span></b>`;
const list=(k,max)=>{const d=D&&D.tracks[k];if(!d)return'';if(!d.rows.length)return'<p class="rk0">还没有人完赛，第一名等你来拿</p>';const R=d.rows.slice(0,max),my=d.me&&d.me.rank>max?d.rows.find(r=>r.me)||{n:'我',ms:d.me.ms,me:true}:null;
 return`<ol class="rkl">${R.map((r,i)=>`<li class="${r.me?'me':''} r${i+1}"><i>${i+1}</i>${plate(r)}<u>${fm(r.ms/1000,2)}</u></li>`).join('')}${my?`<li class="me gap"><i>${d.me.rank}</i>${plate(my)}<u>${fm(my.ms/1000,2)}</u></li>`:''}</ol>`};
const foot=k=>{const d=D&&D.tracks[k];return(D&&D.demo?'<p class="rkn">本机预览，名字是演示数据</p>':'')+(d&&d.total?`<p class="rkn">共 ${d.total} 人完赛</p>`:'')};
/* 岛上的排行榜面板 */
const st=document.createElement('style');st.textContent=`
#rkP{position:fixed;inset:0;z-index:30;display:none;place-items:center;background:rgba(10,24,40,.46)}#rkP.on{display:grid}#rkP .bx{width:560px;max-height:calc(100vh - 90px);display:flex;flex-direction:column;background:rgba(17,34,52,.96);color:var(--iv);border-radius:8px;box-shadow:0 30px 80px rgba(6,18,34,.5);padding:24px 28px 18px}
#rkP h3{margin:0;font-size:24px;letter-spacing:.04em;display:flex;justify-content:space-between;align-items:center}#rkP h3 button{font:inherit;font-size:15px;color:var(--iv);background:rgba(255,246,226,.10);border:0;border-radius:4px;padding:8px 14px;cursor:pointer}#rkP h3 button:hover{background:var(--red)}
#rkP .tb{display:flex;gap:8px;margin:16px 0 12px}#rkP .tb button{flex:1;font:inherit;font-weight:700;font-size:16px;color:var(--iv);background:rgba(255,246,226,.08);border:0;border-radius:4px;padding:11px 8px;cursor:pointer}#rkP .tb button.on{background:var(--red)}
#rkB{overflow:auto;min-height:200px;scrollbar-width:thin}.rkl{list-style:none;margin:0;padding:0;display:grid;gap:4px}.rkl li{display:grid;grid-template-columns:34px 1fr auto;align-items:center;gap:12px;min-height:38px;padding:2px 12px 2px 6px;border-radius:4px;background:rgba(255,246,226,.055)}.rkl li.me{background:rgba(233,184,74,.22);box-shadow:inset 3px 0 0 var(--gold)}.rkl li.gap{margin-top:8px}
.rkl i{font:italic 900 19px/1 system-ui;text-align:center;opacity:.72}.rkl .r1 i,.rkl .r2 i,.rkl .r3 i{opacity:1;color:#ffd76a;font-size:23px}.rkl .r2 i{color:#dfe6ee}.rkl .r3 i{color:#eab081}.rkl u{text-decoration:none;font-weight:800;font-size:17px;font-variant-numeric:tabular-nums}.rkl .slot-id{justify-self:start;max-width:100%;min-width:0}.rk0{padding:34px 10px;text-align:center;opacity:.8}.rkn{margin:10px 0 0;font-size:13px;opacity:.66}`;document.head.appendChild(st);
const P=el('<div id="rkP" role="dialog" aria-label="公会排行榜"><div class="bx"><h3><span>公会排行榜</span><button data-rk="x">关闭</button></h3><div class="tb"></div><div id="rkB"></div><div id="rkF"></div></div></div>');document.body.appendChild(P);let tab='sky';
const draw=(m)=>{P.querySelector('.tb').innerHTML=Object.entries(TR).map(([k,n])=>`<button data-rk="${k}" class="${k===tab?'on':''}">${n}</button>`).join('');$('rkB').innerHTML=m?`<p class="rk0">${esc(m)}</p>`:list(tab,30);$('rkF').innerHTML=m?'':foot(tab)};
const close=()=>P.classList.remove('on');async function open(k){tab=TR[k]?k:tab;P.classList.add('on');draw('正在读取排行榜…');try{await load();draw()}catch(e){draw(e.message)}}
P.addEventListener('click',e=>{e.stopPropagation();const b=e.target.closest('[data-rk]');if(e.target===P||b&&b.dataset.rk==='x')return close();if(b){tab=b.dataset.rk;D?draw():open(tab)}});P.addEventListener('wheel',e=>e.stopPropagation(),{passive:true});
addEventListener('keydown',e=>{if(e.key==='Escape'&&P.classList.contains('on')){e.stopImmediatePropagation();close()}},true);
return{start,finish,load,open,close,list,foot,LIVE,get data(){return D},get seq(){return seq}}}
