/* 战报人数取玩家集合；战绩按互不重复的战报累加。纯函数，可独立验证。 */
function mergeBattleReports(input) {
  const reports=[...new Map(input.map(b=>[String(b.id),b])).values()].sort((a,b)=>String(a.start).localeCompare(String(b.start)));
  if(reports.length<2)throw Error('请至少选择两场不同战报。');
  const lower=v=>String(v||'').trim().toLowerCase(), number=v=>Number(v)||0;
  const aliases=new Map();
  for(const b of reports){
    if(!Array.isArray(b.all_players)||(number(b.total_players)>0&&!b.all_players.length))throw Error('战报 '+b.id+' 缺少玩家名单，无法准确去重，请补齐后合并。');
    for(const p of b.all_players)if(p.albionId||p.id)aliases.set(lower(p.name),String(p.albionId||p.id));
  }
  const playerKey=p=>aliases.get(lower(p.name))||String(p.albionId||p.id||lower(p.name));
  const guildAlias=new Map(),allianceAlias=new Map();
  for(const b of reports){
    for(const g of b.guilds||[])if(g.albionId)guildAlias.set(lower(g.name),String(g.albionId));
    for(const a of b.alliances||[])if(a.albionId)allianceAlias.set(lower(a.name),String(a.albionId));
  }
  const guilds=new Map(),alliances=new Map(),players=new Map(),members=new Map(),squads=new Map();
  const stats={main:{n:0,k:0,d:0,f:0,appearances:0,people:new Set()},bomb:{n:0,k:0,d:0,f:0,appearances:0,people:new Set()}};
  function entity(map,alias,name,metadata={}){
    const key=String(metadata.albionId||alias.get(lower(name))||lower(name));
    if(!map.has(key))map.set(key,{...metadata,name,kills:0,deaths:0,killFame:0,people:new Set(),ips:new Map()});
    return map.get(key);
  }
  function sumInto(target,source,keys){for(const key of keys)target[key]=number(target[key])+number(source[key]);}
  for(const b of reports){
    const seenGuilds=new Set(),seenAlliances=new Set();
    for(const g of b.guilds||[]){
      const row=entity(guilds,guildAlias,g.name,g);
      if(!seenGuilds.has(row)){sumInto(row,g,['kills','deaths','killFame']);seenGuilds.add(row);}
      row.alliance=g.alliance;
    }
    for(const a of b.alliances||[]){
      const row=entity(alliances,allianceAlias,a.name,a);
      if(!seenAlliances.has(row)){sumInto(row,a,['kills','deaths','killFame']);seenAlliances.add(row);}
    }
    const seenPlayers=new Set();
    for(const p of b.all_players){
      const key=playerKey(p);
      if(!key)throw Error('战报 '+b.id+' 中有缺少身份的玩家，无法准确去重。');
      if(seenPlayers.has(key))continue;
      seenPlayers.add(key);
      const old=players.get(key)||{kills:0,deaths:0,killFame:0,damage:null,heal:null};
      const next={...old,...p};
      for(const field of ['kills','deaths','killFame'])next[field]=number(old[field])+number(p[field]);
      for(const field of ['damage','heal'])next[field]=old[field]==null&&p[field]==null?null:number(old[field])+number(p[field]);
      next.guildNames=[...new Set([...(old.guildNames||[]),p.guildName].filter(Boolean))];
      players.set(key,next);
      for(const [map,alias,name] of [[guilds,guildAlias,p.guildName],[alliances,allianceAlias,p.allianceName]]){
        if(!name)continue;
        const row=entity(map,alias,name);
        row.people.add(key);
        if(Number.isFinite(p.ip)&&p.ip>0)row.ips.set(key,p.ip);
        // 没有汇总行时，用实际玩家战绩补全，不捏造人数。
        if(!(map===guilds?seenGuilds:seenAlliances).has(row))sumInto(row,p,['kills','deaths','killFame']);
      }
    }
    const seenMembers=new Set();
    for(const m of b.members||[]){
      const key=playerKey(m);
      if(seenMembers.has(key))continue;
      seenMembers.add(key);
      const s=stats[m.team?'bomb':'main'];
      s.people.add(key);s.appearances++;s.k+=number(m.kills);s.d+=number(m.deaths);s.f+=number(m.fame);
      if(m.team){
        if(!squads.has(m.team))squads.set(m.team,{name:m.team,people:new Set(),kills:0,deaths:0,fame:0});
        const squad=squads.get(m.team);squad.people.add(key);sumInto(squad,m,['kills','deaths','fame']);
      }
      const old=members.get(key);
      if(!old)members.set(key,{...m,attendance:1});
      else{
        if(old.team!==m.team)old.team='跨场不同分组';
        sumInto(old,m,['kills','deaths','fame']);old.attendance++;
        for(const field of ['damage','heal'])old[field]=old[field]==null&&m[field]==null?null:number(old[field])+number(m[field]);
        old.kd=old.deaths?(old.kills/old.deaths).toFixed(2):'零死亡';
      }
    }
  }
  const entities=map=>[...map.values()].map(({people,ips,...row})=>({...row,players:people.size,ip:ips.size?Math.round([...ips.values()].reduce((n,v)=>n+v,0)/ips.size):null}));
  for(const s of Object.values(stats)){s.n=s.people.size;delete s.people;}
  return {id:reports.map(b=>b.id).join(','),merged:true,battleIds:reports.map(b=>b.id),start:reports[0].start,
    end:reports.map(b=>b.end).filter(Boolean).sort().at(-1),total_players:players.size,
    total_kills:reports.reduce((n,b)=>n+number(b.total_kills),0),total_fame:reports.reduce((n,b)=>n+number(b.total_fame),0),
    guilds:entities(guilds),alliances:entities(alliances),all_players:[...players.values()],members:[...members.values()],groups_override:stats,
    squads_override:[...squads.values()].map(({people,...s})=>({...s,players:people.size}))};
}
if(typeof module!=='undefined')module.exports={mergeBattleReports};

/* 截图认名单(由 ⟦guild⟧成员网站Demo/_补装原型/merge_extras.py 生成，请改 reward-ocr.js) */
window.GUILDKIT_ADMIN_OCR=true;
// 从截图里认队友：先找游戏队伍面板的红色名字条逐条识别，认不到几个时再整图识别。识别库在 /ocr/，全部在成员自己的浏览器里跑，结果只用来预填队友。
(()=>{
 if(!window.GUILDKIT_CLOUD_MODE&&!window.GUILDKIT_ADMIN_OCR)return;
 let ready=null,queue=Promise.resolve();
 const url=p=>new URL('ocr/'+p,location.origin+'/').href;
 const script=src=>new Promise((ok,no)=>{const t=document.createElement('script');t.src=src;t.onload=ok;t.onerror=()=>{t.remove();no(Error('load'))};document.head.appendChild(t)});
 function worker(){
  if(!ready)ready=(async()=>{if(!window.Tesseract)await script(url('tesseract.min.js?v=5.1.1'));
   return Tesseract.createWorker('eng',1,{workerPath:url('worker.min.js?v=5.1.1'),corePath:url('').replace(/\/$/,''),langPath:url('').replace(/\/$/,''),workerBlobURL:false})})().catch(e=>{ready=null;throw e});
  return ready;
 }
 function canvas(img,sx,sy,sw,sh,scale){
  const c=document.createElement('canvas');c.width=Math.max(1,Math.round(sw*scale));c.height=Math.max(1,Math.round(sh*scale));
  const x=c.getContext('2d',{willReadFrequently:true});x.fillStyle='#000';x.fillRect(0,0,c.width,c.height);x.imageSmoothingQuality='high';x.drawImage(img,sx,sy,sw,sh,0,0,c.width,c.height);return c;
 }
 // 浅色字(白色或橙色)变黑、其余变白，四周留白边；soft 保留灰度过渡，小字和压缩过的图认得更好
 function ink(c,soft){
  const x=c.getContext('2d'),d=x.getImageData(0,0,c.width,c.height),p=d.data;let white=0,orange=0;
  for(let i=0;i<p.length;i+=4){const on=p[i]>165&&p[i+1]>115;if(on){if(p[i+2]>150)white++;else if(p[i+1]<205)orange++}p[i]=p[i+1]=p[i+2]=soft?255-Math.max(0,Math.min(255,(p[i+1]-60)*1.6)):on?0:255}
  x.putImageData(d,0,0);
  const o=document.createElement('canvas');o.width=c.width+40;o.height=c.height+40;const y=o.getContext('2d');y.fillStyle='#fff';y.fillRect(0,0,o.width,o.height);y.drawImage(c,20,20);
  return {image:o,orange:orange>white};
 }
 // 红色连通块里尺寸像名字条的
 function bars(img,w,h){
  const p=canvas(img,0,0,w,h,1).getContext('2d').getImageData(0,0,w,h).data,red=new Uint8Array(w*h);
  for(let i=0;i<w*h;i++){const r=p[i*4],g=p[i*4+1],b=p[i*4+2];red[i]=r>90&&g<95&&b<80&&r>g*1.7?1:0}
  const out=[],stack=new Int32Array(w*h);
  for(let s=0;s<w*h;s++){
   if(red[s]!==1)continue;let x0=w,y0=h,x1=0,y1=0,n=0,top=0;stack[top++]=s;red[s]=2;
   const push=k=>{if(red[k]===1){red[k]=2;stack[top++]=k}};
   while(top){const k=stack[--top],x=k%w,y=(k/w)|0;n++;if(x<x0)x0=x;if(x>x1)x1=x;if(y<y0)y0=y;if(y>y1)y1=y;
    if(x+1<w)push(k+1);if(x>0)push(k-1);if(y+1<h)push(k+w);if(y>0)push(k-w)}
   const bw=x1-x0+1,bh=y1-y0+1;
   if(bw>=55&&bw<=520&&bh>=10&&bh<=90&&bw/bh>2.4&&n/(bw*bh)>0.3)out.push({x:x0,y:y0,w:bw,h:bh});
  }
  return out.sort((a,b)=>a.y-b.y||a.x-b.x).slice(0,60);
 }
 const norm=s=>String(s||'').toLowerCase().replace(/[^a-z0-9]/g,'').replace(/[il1]/g,'l').replace(/0/g,'o');
 function distance(a,b){const d=Array.from({length:b.length+1},(_,i)=>i);for(let i=1;i<=a.length;i++){let p=d[0];d[0]=i;for(let j=1;j<=b.length;j++){const t=d[j];d[j]=Math.min(d[j]+1,d[j-1]+1,p+(a[i-1]===b[j-1]?0:1));p=t}}return d[b.length]}
 // 只认唯一且足够接近的在会成员；名字越短要求越严
 function match(token,list){
  const t=norm(token);if(t.length<3)return null;let best=null,bd=99,tie=false;
  for(const m of list){const d=distance(t,m.key);if(d<bd){best=m;bd=d;tie=false}else if(d===bd)tie=true}
  if(!best||tie||bd>(best.key.length>=8?2:best.key.length>=5?1:0))return null;
  return {id:best.id,sure:bd===0};
 }
 const words=text=>String(text||'').split(/[^A-Za-z0-9_]+/).filter(x=>x.length>=3);
 async function scan(src,members){
  const w=await worker();
  const img=await new Promise((ok,no)=>{const i=new Image();i.onload=()=>ok(i);i.onerror=()=>no(Error('decode'));i.src=src});
  const k=Math.min(1,2600/Math.max(img.naturalWidth,img.naturalHeight)),base=k<1?canvas(img,0,0,img.naturalWidth,img.naturalHeight,k):img;
  const W=base.width||img.naturalWidth,H=base.height||img.naturalHeight;
  const list=members.map(m=>({id:m.id,key:norm(m.name)})).filter(m=>m.key.length>=3);
  const hits=new Map(),unread=[],boxes=[];
  const add=(h,out,sure)=>{const old=hits.get(h.id);if(!old)hits.set(h.id,{id:h.id,sure:sure&&h.sure,out});else{old.sure=old.sure||(sure&&h.sure)}};
  const found=bars(base,W,H);
  for(const r of found){
   const cut=()=>canvas(base,r.x,r.y-1,r.w,r.h+2,Math.min(6,Math.max(2,90/r.h))),c=ink(cut());let gray=null;
   let seen=[],hit=null;
   // 依次尝试，认到能确认的就停；只对得上近似名字时继续试，看有没有一字不差的
   for(const [mode,soft] of [['7',false],['7',true],['6',false],['6',true]]){
    await w.setParameters({tessedit_pageseg_mode:mode});
    const now=words((await w.recognize(soft?(gray||(gray=ink(cut(),true))).image:c.image)).data.text);seen=seen.concat(now);
    for(const t of now){const h=match(t,list);if(h&&(!hit||h.sure))hit=h}
    if(hit?.sure)break;
   }
   if(hit){add(hit,c.orange,true);boxes.push(r)}else{const t=seen.sort((a,b)=>b.length-a.length)[0];if(t&&t.length>=5)unread.push(t)}
  }
  const panel=hits.size>=3;
  // 再整块扫一遍补漏，结果都标成请核对：找到队伍面板就只扫面板周围(免得把聊天里的名字认进来)，否则扫整张图
  let area={x:0,y:0,w:W,h:H};
  if(panel){
   const bw=Math.max(...boxes.map(r=>r.w)),bh=Math.max(...boxes.map(r=>r.h));
   const x=Math.max(0,Math.min(...boxes.map(r=>r.x))-bw*.2),y=Math.max(0,Math.min(...boxes.map(r=>r.y))-bh*3);
   area={x,y,w:Math.min(W,Math.max(...boxes.map(r=>r.x+r.w))+bw*.2)-x,h:Math.min(H,Math.max(...boxes.map(r=>r.y+r.h))+bh*3)-y};
  }
  const scale=Math.min(4,Math.max(1,2400/Math.max(area.w,area.h)));
  await w.setParameters({tessedit_pageseg_mode:'11'});
  for(const soft of panel?[false,true]:[false]){
   for(const t of words((await w.recognize(ink(canvas(base,area.x,area.y,area.w,area.h,scale),soft).image)).data.text)){const h=match(t,list);if(h){const old=hits.get(h.id);if(!old)add(h,false,panel);else if(panel&&h.sure)old.sure=true}}
  }
  // 认出的人数已经不少于名字条数时，剩下的读不通的字多半是重复或杂讯，不提示
  return {hits:[...hits.values()],unread:panel&&hits.size<boxes.length+unread.length?unread:[]};
 }
 // 一次只识别一张；超过 90 秒算失败，免得一直卡着不能提交
 window.rewardOcr={read(src,members){
  const job=queue.then(()=>Promise.race([scan(src,members),new Promise((_,no)=>setTimeout(()=>no(Error('timeout')),90000))]));
  queue=job.catch(()=>{});return job;
 }};
})();
