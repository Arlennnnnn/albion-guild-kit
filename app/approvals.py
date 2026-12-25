"""KOOK原生审批卡片。按钮绑定持久化消息及服务器，逐次校验管理员。"""
import brand
from brand import T as _T
import asyncio
import json
import secrets
import time
import hashlib
from types import SimpleNamespace
from khl import api
from admin_store import money


class Approvals:
    def __init__(self,engine):
        self.engine=engine;self.db=engine.db;self.lock=asyncio.Lock()
        self.db.execute('CREATE TABLE IF NOT EXISTS approval_channels (guild TEXT PRIMARY KEY,channel TEXT NOT NULL)')
        self.db.execute('CREATE TABLE IF NOT EXISTS approval_cards (kind TEXT,item TEXT,guild TEXT,channel TEXT,message TEXT,token TEXT UNIQUE,status TEXT,PRIMARY KEY(kind,item))')
        self.db.execute('CREATE TABLE IF NOT EXISTS approval_card_versions (kind TEXT,item TEXT,digest TEXT,PRIMARY KEY(kind,item))')
        self.db.commit()

    def items(self):
        rows=[('binding',r) for r in self.engine.bindings.requests()]+[('reward',r) for r in self.engine.rewards.claims()]
        if getattr(self.engine,'duties',None):rows+=[('duty',r) for r in self.engine.duties.claims()]
        # 补装申请不在 KOOK/Discord 里提醒管理员，只在后台处理（所以这里不再收录 gear）
        scope=getattr(self.engine,'guild_scope',None)
        return [(kind,row) for kind,row in rows if not scope or str(row['guild'])==scope]

    def card(self,kind,row,token):
        status={'pending':'待审批','approved':'已通过','done':'补装完成','rejected':'已拒绝'}[row['status']]
        text=lambda s:{'type':'section','text':{'type':'plain-text','content':s}}
        modules=[{'type':'header','text':{'type':'plain-text','content':{'binding':'绑定申请','duty':'ZvZ岗位补贴','gear':'补装申请'}.get(kind,'奖励申请')}},text('申请号：'+row['id']+'\n当前状态：'+status)]
        if kind=='binding':
            modules+=[{'type':'section','text':{'type':'kmarkdown','content':'申请人：(met)'+row['user']+'(met)'}},text('角色：'+row['name']+_T('　公会：⟦game⟧'))]
        elif kind=='gear':
            d=row['data'];items=d.get('items',[])
            from gear_replace import item_text,ROLE_LABEL
            modules+=[text('成员：'+row['name']+'　位置：'+ROLE_LABEL.get(d.get('role'),'未识别')+'\n死亡：'+d.get('when','')+'（北京）　击杀者：'+d.get('killer','')+('（'+d['killer_guild']+'）' if d.get('killer_guild') else '')),
                text('补装清单（'+str(len(items))+' 件）：\n'+('\n'.join(item_text(r) for r in items) or '没有可补的装备')),
                text(_T('输出补十字架（头盔、衣服、鞋子、主副手）；坦克、辅助、治疗另加披风，OC 请管理员自行判断。装备由管理员自行发放，不入⟦coin⟧。'))]
        elif kind=='duty':
            d=row['data']
            modules+=[text('成员：'+row['name']+'\n角色ID：'+row['member']+'\n来源：'+('本人申请' if d.get('source')=='self_request' else '战报自动识别')+'\n战报：#'+row['battle']+'\n位置：'+d['position_name']+'\n岗位补贴：0.5m（基础出勤另计）'),
                text('武器：'+(d.get('weapon') or '缺失')+'\n坐骑：'+(d.get('mount') or '未记录')),
                text(d.get('caution','')+'\n一人一场只补贴一个位置。')]
        else:
            d=row['data'];modules+=[text(d['kind']+' × '+str(d['quantity'])+'　奖励：'+money(d['total'])),text('均分名单：\n'+'\n'.join(p['name']+'　'+money(p['amount']) for p in d['people']))]
            for url in d.get('images',[d['image']]):modules.append({'type':'container','elements':[{'type':'image','src':url}]})
        if row['status']=='pending':
            yes='确认参战及战坐，通过' if kind=='duty' and row['data'].get('source')=='self_request' else '通过'
            buttons=[{'type':'button','theme':color,'click':'return-val','value':'jmreview:'+token+':'+op,'text':{'type':'plain-text','content':label}} for op,label,color in [('yes',yes,'success'),('no','拒绝','danger'),('queue','查看待审队列','primary')]]
            modules.append({'type':'action-group','elements':buttons})
        else:modules.append(text('审批人：'+str(row.get('operator',''))+('　说明：'+row['note'] if row.get('note') else '')))
        modules.append({'type':'context','elements':[{'type':'plain-text','content':'仅服主或管理员可审批 · 结果与后台同步'}]})
        return json.dumps([{'type':'card','theme':'primary','color':'#368BBC' if kind=='binding' else '#C75465','size':'lg','modules':modules}],ensure_ascii=False)

    async def publish(self,kind,row):
        old=self.db.execute('SELECT channel,message,token,status FROM approval_cards WHERE kind=? AND item=?',(kind,row['id'])).fetchone()
        if old:
            content=self.card(kind,row,old[2]);digest=hashlib.sha256(content.encode()).hexdigest()
            previous=self.db.execute('SELECT digest FROM approval_card_versions WHERE kind=? AND item=?',(kind,row['id'])).fetchone()
            if old[3]!=row['status'] or (kind=='duty' and (not previous or previous[0]!=digest)):
                await self.engine.send(api.Message.update(msg_id=old[1],content=content))
                with self.db:
                    self.db.execute('UPDATE approval_cards SET status=? WHERE kind=? AND item=?',(row['status'],kind,row['id']))
                    self.db.execute('INSERT OR REPLACE INTO approval_card_versions VALUES(?,?,?)',(kind,row['id'],digest))
            return
        if row['status']!='pending':return
        configured=self.db.execute('SELECT channel FROM approval_channels WHERE guild=?',(row['guild'],)).fetchone()
        channel=configured[0] if configured else row['channel']
        if not channel:return
        token=secrets.token_hex(16);content=self.card(kind,row,token)
        sent=await self.engine.send(api.Message.create(type=10,target_id=channel,content=content))
        with self.db:
            self.db.execute('INSERT INTO approval_cards VALUES(?,?,?,?,?,?,?)',(kind,row['id'],row['guild'],channel,sent['msg_id'],token,row['status']))
            self.db.execute('INSERT OR REPLACE INTO approval_card_versions VALUES(?,?,?)',(kind,row['id'],hashlib.sha256(content.encode()).hexdigest()))

    async def tick(self):
        async with self.lock:
            for kind,row in self.items():
                try:await asyncio.wait_for(self.publish(kind,row),25)
                except Exception:print('审批卡片暂未同步，将稍后重试；请检查频道查看、消息历史及发送权限。',flush=True)

    async def worker(self):
        while True:
            try:await self.tick()
            except asyncio.CancelledError:raise
            except Exception:print('审批卡片同步暂缓，10 秒后重试。',flush=True)      # 读库/解析出错也不能让 worker 退出
            await asyncio.sleep(10)

    async def queue(self,guild,channel,user,page=1):
        pending=[(k,r) for k,r in self.items() if r['guild']==guild and r['status']=='pending']
        pending.sort(key=lambda x:x[1]['created'])
        if not 1<=page<=max(1,(len(pending)+19)//20):raise ValueError('页码超出范围。')
        lines=[]
        for kind,row in pending[(page-1)*20:page*20]:
            label='绑定 '+row['name'] if kind=='binding' else '补贴 '+row['name']+' '+row['data']['position_name']+' 0.5m' if kind=='duty' else '补装 '+row['name']+' '+str(len(row['data'].get('items',[])))+'件' if kind=='gear' else '奖励 '+row['data']['kind']+' '+money(row['data']['total'])
            lines.append(label+' · '+row['id'])
        body='待审队列 · '+str(len(pending))+' 条 · 第'+str(page)+'页\n'+('\n'.join(lines) or '暂无待审申请。')+'\n发送 /待审 2 可查看第2页；审批请点击对应申请卡片。'
        await self.engine.send(api.Message.create(type=1,target_id=channel,temp_target_id=user,content=body))

    async def handle(self,msg):
        import re
        raw=re.sub(r'^(?:\(met\)[\w:]+\(met\)\s*)+(?=/)','',(msg.content or '').strip());parts=raw.split(maxsplit=1)
        if not parts or parts[0] not in ('/审批频道','/待审'):return False
        try:
            guild=str(msg.extra.get('guild_id') or '')
            if not guild or not await self.engine.admin(msg):raise ValueError('仅服务器服主或管理员可操作审批。')
            if parts[0]=='/审批频道':
                with self.db:self.db.execute('INSERT OR REPLACE INTO approval_channels VALUES(?,?)',(guild,str(msg.target_id)))
                await msg.reply('此频道已设为绑定、奖励与岗位补贴审批频道。待审申请会自动发送卡片到这里。')
            else:await self.queue(guild,str(msg.target_id),str(msg.author_id),int(parts[1]) if len(parts)>1 else 1)
        except ValueError as error:await msg.reply(str(error))
        except Exception:await msg.reply('审批操作暂未完成，请稍后重试。')
        return True

    async def click(self,event):
        body=event.body;value=str(body.get('value',''));parts=value.split(':')
        if len(parts)!=3 or parts[0]!='jmreview':return
        user=str(body.get('user_id',''));channel=str(body.get('target_id',''))
        async def feedback(s):await self.engine.send(api.Message.create(type=1,target_id=channel,temp_target_id=user,content=s))
        async with self.lock:
            row=self.db.execute('SELECT kind,item,guild,channel,message FROM approval_cards WHERE token=?',(parts[1],)).fetchone()
            if not row or str(row[3])!=channel or str(row[4])!=str(body.get('msg_id')):return
            kind,identifier,guild,_,_=row
            try:
                identity=SimpleNamespace(author_id=user,extra={'guild_id':guild})
                if not await self.engine.admin(identity):await feedback('只有服主或管理员可以审批。');return
                if parts[2]=='queue':await self.queue(guild,channel,user);return
                if parts[2] not in ('yes','no'):return
                item=next((r for k,r in self.items() if k==kind and r['id']==identifier),None)
                if not item or item['guild']!=guild:raise ValueError('未找到本服务器的申请。')
                if item['status']!='pending':
                    await self.publish(kind,item);await feedback('这条申请已处理，无需重复审批。');return
                if kind=='binding':self.engine.bindings.review(identifier,parts[2]=='yes',user,'KOOK卡片审批')
                elif kind=='duty':self.engine.duties.review(identifier,parts[2]=='yes',user,'KOOK卡片审批',guild)
                elif kind=='gear':self.engine.gear.review(identifier,parts[2]=='yes',user,'KOOK卡片审批',guild)
                else:self.engine.rewards.review(identifier,parts[2]=='yes',user,'KOOK卡片审批',guild)
                updated=next(r for k,r in self.items() if k==kind and r['id']==identifier)
                try:await self.publish(kind,updated)
                except Exception:pass # 卡片更新失败不影响已经提交的审批，worker稍后补更新。
                await feedback('已通过，绑定已生效。' if kind=='binding' and parts[2]=='yes' else '已通过，请自行发放装备（不入账）。' if kind=='gear' and parts[2]=='yes' else _T('已通过，⟦coin⟧已入账。') if parts[2]=='yes' else '申请已拒绝，可重新发起申请。')
            except ValueError as error:await feedback(str(error))
            except Exception:await feedback('操作未能确认完成，请查询绑定状态或奖励申请，勿重复记账。')
