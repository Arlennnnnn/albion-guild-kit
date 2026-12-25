"""ZvZ岗位补贴：一人一场一个位置，自动识别候选，管理员审核后发500k。"""
import brand
from brand import T as _T
import hashlib
import json
import re
import time
import uuid
import secrets
from datetime import datetime, timezone, timedelta
from albion import timestamp
from squads import OWN_GUILD_ID
from zvz_policy import evaluate
from khl import api

AMOUNT=500000
POSITIONS={'locus':'虚无轨迹','battlemount':'战争坐骑'}


def detect(player):
    role=str(player.get('role') or '').casefold()
    weapon=player.get('weapon') or {}
    item=str(weapon.get('type') or weapon.get('name') or '').upper()
    base=re.sub(r'^T\d+_','',item.split('@',1)[0])
    if role=='battlemount':
        return dict(position='battlemount',weapon=item,mount=str(player.get('mount') or ''),role=role,
            caution='战争坐骑位置标签及装备记录不能证明骑乘时长，请管理员核实。')
    if base=='2H_ENIGMATICORB_MORGANA':
        return dict(position='locus',weapon=item,mount=str(player.get('mount') or ''),role=role,
            caution='战报装备记录不能证明全场使用时长，请管理员核实。')
    return None


class DutySubsidies:
    def __init__(self,engine):
        self.e=engine;self.db=engine.db
        self.db.execute('CREATE TABLE IF NOT EXISTS duty_subsidy_config (id INTEGER PRIMARY KEY,activated REAL)')
        self.db.execute('INSERT OR IGNORE INTO duty_subsidy_config VALUES(1,?)',(time.time(),))
        self.db.execute('CREATE TABLE IF NOT EXISTS duty_subsidy_claims (id TEXT PRIMARY KEY,battle TEXT,member TEXT,name TEXT,guild TEXT,channel TEXT,data TEXT,status TEXT,note TEXT,operator TEXT,created REAL,reviewed REAL,UNIQUE(battle,member))')
        self.db.execute("CREATE TABLE IF NOT EXISTS duty_picker (token TEXT PRIMARY KEY,user TEXT,member TEXT,guild TEXT,channel TEXT,message TEXT,action TEXT,expires REAL)")
        self.db.execute("CREATE TABLE IF NOT EXISTS duty_application_window (id INTEGER PRIMARY KEY,rollout REAL NOT NULL)")
        self.db.execute("INSERT OR IGNORE INTO duty_application_window VALUES(1,?)",(time.time(),))
        self.db.commit()

    def guild(self):
        """申请岗位补贴所属的服务器：KOOK 进程用 KOOK 公会（虹吸配置里的服务器），Discord 进程用自己的服务器。"""
        if getattr(self.e,'platform','kook')=='discord':return str(getattr(self.e,'guild_scope',None) or '')
        return str(self.e.siphon.config().get('guild') or getattr(self.e,'guild_scope',None) or '')

    def member_of(self,user):
        owner=self.e.accounts.member_for_user(user)
        row=self.db.execute('SELECT id,name FROM roster WHERE id=?',(owner,)).fetchone() if owner else None
        return [row] if row else []

    @staticmethod
    def preview(data):
        own,valid,reason=evaluate(data)
        if not valid:return {'valid':False,'reason':reason,'people':[],'amount':0}
        people=[]
        for player in own.values():
            evidence=detect(player)
            if evidence:people.append({'name':player['name'],'position':POSITIONS[evidence['position']],'amount':AMOUNT})
        return {'valid':True,'reason':'','people':people,'amount':len(people)*AMOUNT}

    def collect(self,data,official):
        activated=self.db.execute('SELECT activated FROM duty_subsidy_config WHERE id=1').fetchone()[0]
        if timestamp(data.get('startedAt'))<activated:return 0
        own,valid,_=evaluate(data)
        if not valid:return 0
        candidates={key:detect(p) for key,p in own.items() if detect(p)}
        if not candidates:return 0
        bid=str(data['albionId'])
        if str(official.get('id'))!=bid or not isinstance(official.get('players'),dict):raise ValueError('岗位补贴角色身份资料缺失')
        actors={}
        for member,p in official['players'].items():
            key=str(p.get('name') or '').casefold()
            if key not in candidates or str(p.get('guildId'))!=OWN_GUILD_ID:continue
            if key in actors or not re.fullmatch('[A-Za-z0-9_-]{16,40}',str(member)):raise ValueError('岗位补贴角色ID冲突')
            actors[key]=str(member)
        if set(actors)!=set(candidates):raise ValueError('岗位补贴角色身份未完全对应')
        guild=str(self.e.siphon.config().get('guild') or getattr(self.e,'guild_scope',None) or '')
        if not guild:raise ValueError('岗位补贴尚未设置所属KOOK服务器')
        configured=self.db.execute('SELECT channel FROM approval_channels WHERE guild=?',(guild,)).fetchone()
        channel=configured[0] if configured else '';created=0
        with self.db:
            for key,evidence in candidates.items():
                member=actors[key];name=own[key]['name']
                if not self.db.execute('SELECT 1 FROM roster WHERE id=?',(member,)).fetchone():raise ValueError('岗位补贴账户尚未核实')
                evidence.update(position_name=POSITIONS[evidence['position']],amount=AMOUNT,battle=bid)
                old=self.db.execute('SELECT id,status,data FROM duty_subsidy_claims WHERE battle=? AND member=?',(bid,member)).fetchone()
                if old:
                    if old[1]=='pending' and json.loads(old[2]).get('source')!='self_request':self.db.execute('UPDATE duty_subsidy_claims SET data=? WHERE id=?',(json.dumps(evidence,ensure_ascii=False),old[0]))
                    continue
                identifier=hashlib.sha256(('duty:'+bid+':'+member).encode()).hexdigest()[:16]
                self.db.execute('INSERT INTO duty_subsidy_claims VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',
                    (identifier,bid,member,name,guild,channel,json.dumps(evidence,ensure_ascii=False),'pending','','',time.time(),None))
                created+=1
        return created

    def application_open(self,started,now=None):
        now=time.time() if now is None else now
        rollout=self.db.execute('SELECT rollout FROM duty_application_window WHERE id=1').fetchone()[0]
        if started>now:return False
        return started>=now-48*3600 or (now<rollout+48*3600 and rollout-7*86400<=started<=rollout)

    def request_mount(self,bid,user,guild,channel):
        """本人已审批绑定提供角色ID；岗位及缺失出勤由管理员确认。"""
        if not re.fullmatch(r'\d{1,18}',bid):raise ValueError('用法：/战坐补贴 战报编号，不需要截图。')
        configured=self.guild()
        if not configured or str(guild)!=configured:raise ValueError('请在本公会服务器申请战坐补贴。')
        bound=self.member_of(user)
        if len(bound)!=1:raise ValueError('请先 /绑定 游戏角色名，并等待审批通过。')
        member,name=bound[0]
        row=self.db.execute('SELECT data FROM squad_snapshots WHERE battle=?',(bid,)).fetchone()
        if not row:raise ValueError('这场战报尚未保存，请管理员先录入战报后再申请。')
        snapshot=json.loads(row[0]);own,valid,reason=evaluate(snapshot)
        if not valid:raise ValueError('这场不是有效ZvZ：'+reason)
        old=self.db.execute('SELECT id,status FROM duty_subsidy_claims WHERE battle=? AND member=?',(bid,member)).fetchone()
        if old:return {'id':old[0],'status':old[1],'existing':True}
        if not self.application_open(timestamp(snapshot.get('startedAt'))):raise ValueError('这场已超过申请期限：通常限最近48小时；本次过去7天历史补申请窗口也已结束或不适用。')
        player=own.get(name.casefold(),{})
        # 以已核实的游戏ID对应的出勤流水为凭；未对应时明确交由管理员核实。
        attended=bool(self.db.execute('SELECT 1 FROM attendance_payouts WHERE battle=? AND member=?',(bid,member)).fetchone())
        evidence=dict(source='self_request',applicant=str(user),position='battlemount',position_name=POSITIONS['battlemount'],
            amount=AMOUNT,battle=bid,attendance_verified=attended,weapon=str((player.get('weapon') or {}).get('type') or ''),
            mount=str(player.get('mount') or ''),role=str(player.get('role') or ''),
            caution='本人申请，无需截图。'+('角色ID已对应本场出勤。' if attended else '出勤待核实：尚无该角色ID的本场出勤记录。')+'管理员通过即确认本人参战并担任战坐。')
        identifier=hashlib.sha256(('duty:'+bid+':'+member).encode()).hexdigest()[:16]
        with self.db:
            self.db.execute('INSERT INTO duty_subsidy_claims VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',
                (identifier,bid,member,name,str(guild),str(channel),json.dumps(evidence,ensure_ascii=False),'pending','','',time.time(),None))
        return {'id':identifier,'status':'pending','existing':False}

    def claims(self):
        names=('id','battle','member','name','guild','channel','data','status','note','operator','created','reviewed')
        rows=[]
        for row in self.db.execute('SELECT id,battle,member,name,guild,channel,data,status,note,operator,created,reviewed FROM duty_subsidy_claims ORDER BY created DESC'):
            item=dict(zip(names,row));item['data']=json.loads(item['data']);rows.append(item)
        return rows

    def review(self,identifier,approve,operator,note='',guild=None):
        if type(approve) is not bool or not isinstance(operator,str) or not operator.strip() or len(operator)>60 or len(note)>300:raise ValueError('岗位补贴审批信息无效')
        with self.db:
            row=self.db.execute('SELECT battle,member,guild,data,status,name FROM duty_subsidy_claims WHERE id=?',(identifier,)).fetchone()
            if not row or (guild and str(row[2])!=str(guild)):raise ValueError('未找到本服务器的岗位补贴')
            bid,member,_,raw,status,name=row;target='approved' if approve else 'rejected'
            if status==target:return status
            if status!='pending':raise ValueError('岗位补贴已处理，不能重复变更')
            data=json.loads(raw)
            if approve:
                if data.get('position') not in POSITIONS or data.get('amount')!=AMOUNT:raise ValueError('岗位补贴金额或位置无效')
                snapshot=self.db.execute('SELECT data FROM squad_snapshots WHERE battle=?',(bid,)).fetchone()
                if not snapshot:raise ValueError('战报详情缺失，暂不批准')
                own,valid,_=evaluate(json.loads(snapshot[0]))
                evidence=detect(own.get(name.casefold(),{}))
                manual=data.get('source')=='self_request' and data['position']=='battlemount'
                if not valid or (not manual and (not evidence or evidence['position']!=data['position'])):raise ValueError('战报位置已变化或不满足有效ZvZ规则，请刷新后核对')
                if not self.db.execute('SELECT 1 FROM roster WHERE id=?',(member,)).fetchone():raise ValueError('岗位补贴账户不存在')
                self.db.execute('INSERT INTO journal VALUES(?,?,?,?,?,?,?,?,?)',(uuid.uuid4().hex,member,'coin',AMOUNT,
                    'ZvZ岗位补贴 · '+POSITIONS[data['position']]+' · #'+bid,operator,time.time(),None,'duty:'+bid+':'+member))
            self.db.execute('UPDATE duty_subsidy_claims SET status=?,note=?,operator=?,reviewed=? WHERE id=?',(target,note,operator,time.time(),identifier))
        return target

    async def picker(self,user,guild,channel,all_battles=False,page=0):
        configured=self.guild()
        if not configured or str(guild)!=configured:raise ValueError('请在本公会服务器申请。')
        bound=self.member_of(user)
        if len(bound)!=1:raise ValueError('请先 /绑定 游戏角色名，并等待审批通过。')
        member,name=bound[0];now=time.time()
        rollout=self.db.execute('SELECT rollout FROM duty_application_window WHERE id=1').fetchone()[0]
        window='最近48小时'
        if now<rollout+48*3600:
            deadline=datetime.fromtimestamp(rollout+48*3600,timezone(timedelta(hours=8))).strftime('%m月%d日 %H:%M')
            window='最近48小时＋本次历史7天（补申请截止'+deadline+'）'
        entries=[]
        for bid,raw in self.db.execute('SELECT battle,data FROM squad_snapshots'):
            data=json.loads(raw);started=timestamp(data.get('startedAt'))
            if not self.application_open(started,now):continue
            own,valid,_=evaluate(data)
            if not valid:continue
            linked=self.db.execute('SELECT 1 FROM attendance_payouts WHERE battle=? AND member=?',(bid,member)).fetchone()
            if not all_battles and not linked and name.casefold() not in own:continue
            state=self.db.execute('SELECT status FROM duty_subsidy_claims WHERE battle=? AND member=?',(bid,member)).fetchone()
            entries.append((started,bid,len(own),state[0] if state else ''))
        entries.sort(reverse=True);page=max(0,min(page,max(0,(len(entries)-1)//5)))
        modules=[{'type':'header','text':{'type':'plain-text','content':'选择战斗 · 战坐补贴'}},
            {'type':'section','text':{'type':'plain-text','content':name+' · '+window+' · '+('公会有效战报' if all_battles else '与你关联的战报')+' · 北京时间'}}]
        tokens=[]
        def button(label,action):
            token=secrets.token_hex(16);tokens.append((token,user,member,guild,channel,'',action,now+1800))
            return {'type':'button','theme':'primary','click':'return-val','value':'jmduty:'+token,'text':{'type':'plain-text','content':label}}
        for started,bid,count,status in entries[page*5:page*5+5]:
            label=datetime.fromtimestamp(started,timezone(timedelta(hours=8))).strftime('%m月%d日 %H:%M')+_T(' · ⟦guild⟧')+str(count)+'人'
            section={'type':'section','text':{'type':'plain-text','content':label}}
            if status:section['text']['content']+=' · '+{'pending':'待审核','approved':'已领取','rejected':'已拒绝'}[status]
            else:section.update(mode='right',accessory=button('申请本场','apply:'+bid))
            modules.append(section)
        if not entries:modules.append({'type':'section','text':{'type':'plain-text','content':'暂无可选战报；新战报保存后可重新查询。'}})
        actions=[]
        if page:actions.append(button('上一页','page:'+str(int(all_battles))+':'+str(page-1)))
        if (page+1)*5<len(entries):actions.append(button('下一页','page:'+str(int(all_battles))+':'+str(page+1)))
        actions.append(button('返回我的战斗' if all_battles else '找不到我的战斗','page:'+str(int(not all_battles))+':0'))
        modules.append({'type':'action-group','elements':actions})
        modules.append({'type':'context','elements':[{'type':'plain-text','content':'无需截图 · 管理员核实后发放0.5m · 按钮30分钟有效'}]})
        response=await self.e.send(api.Message.create(type=10,target_id=channel,temp_target_id=user,content=json.dumps([{'type':'card','theme':'primary','size':'lg','modules':modules}],ensure_ascii=False)))
        message=str(response.get('msg_id') or '')
        if not message:raise ValueError('选择卡片未发送成功，请重新输入 /战坐补贴。')
        with self.db:
            self.db.execute('DELETE FROM duty_picker WHERE expires<?',(now,))
            self.db.executemany('INSERT INTO duty_picker VALUES(?,?,?,?,?,?,?,?)',[r[:5]+(message,)+r[6:] for r in tokens])

    async def click(self,event):
        body=event.body;value=str(body.get('value',''))
        if not value.startswith('jmduty:'):return
        user=str(body.get('user_id',''));channel=str(body.get('target_id',''))
        row=self.db.execute('SELECT user,member,guild,channel,message,action,expires FROM duty_picker WHERE token=?',(value[7:],)).fetchone()
        if not row or row[0]!=user or row[3]!=channel or row[4]!=str(body.get('msg_id','')):return
        async def feedback(text):await self.e.send(api.Message.create(type=1,target_id=channel,temp_target_id=user,content=text))
        try:
            if row[6]<time.time():raise ValueError('按钮已过期，请重新输入 /战坐补贴。')
            bound=[(r[0],) for r in self.member_of(user)]
            if bound!=[(row[1],)]:raise ValueError('角色绑定已变化，请重新输入 /战坐补贴。')
            scope=getattr(self.e,'guild_scope',None)
            if scope and str(scope)!=row[2]:raise ValueError('请在对应公会申请。')
            parts=row[5].split(':')
            if parts[0]=='page':await self.picker(user,row[2],channel,bool(int(parts[1])),int(parts[2]));return
            result=self.request_mount(parts[1],user,row[2],channel)
            await feedback({'pending':'申请已提交，等待管理员审核。','approved':'本场补贴已领取，无需重复申请。','rejected':'本场申请已拒绝，请联系管理员。'}[result['status']])
        except ValueError as error:await feedback(str(error))
        except Exception:await feedback('操作未能确认完成，请用 /我的补贴 查看状态。')

    async def handle(self,msg):
        command,_,argument=(msg.content or '').strip().partition(' ')
        if command not in ('/补贴规则','/我的补贴','/补贴试算','/战坐补贴'):return False
        try:
            if command=='/战坐补贴':
                if not argument.strip():
                    await self.picker(str(msg.author_id),str(msg.extra.get('guild_id') or ''),str(msg.target_id));return True
                result=self.request_mount(argument.strip(),str(msg.author_id),str(msg.extra.get('guild_id') or ''),str(msg.target_id))
                status={'pending':'待管理员审核','approved':'已发放0.5m，无需重复申请','rejected':'已被拒绝，请联系管理员'}[result['status']]
                await msg.reply(('已有本场岗位补贴记录，' if result['existing'] else '战坐补贴申请成功，')+status+'。')
            elif command=='/补贴规则':
                await msg.reply(_T('有效ZvZ：整场≥100人、⟦guild⟧≥20人。\n虚无轨迹或战争坐骑每场补贴500k＝0.5m，一人一场一个位置，不叠加。基础出勤100k另算。\n漏识别战坐可发送 /战坐补贴，点击选择战斗，无需截图，自动关联已绑定角色。管理员核实后审批入账。通常限最近48小时；本次历史7天补申请截止时间见选择卡片。'))
            elif command=='/补贴试算':
                if not await self.e.admin(msg):raise ValueError('仅服主或管理员可以试算。')
                bid=argument.strip()
                if not re.fullmatch(r'\d{1,18}',bid):raise ValueError('用法：/补贴试算 战报编号。只试算，不发放。')
                row=self.db.execute('SELECT data FROM squad_snapshots WHERE battle=?',(bid,)).fetchone()
                data=json.loads(row[0]) if row else await self.e.source.get('/bb/battles/'+bid,ttl=60)
                if str(data.get('albionId'))!=bid:raise ValueError('战报编号不一致。')
                result=self.preview(data)
                content='岗位补贴试算 · #'+bid+'\n'+('\n'.join(p['name']+' · '+p['position']+' · 0.5m' for p in result['people']) or result['reason'] or '没有识别到符合的岗位')
                content+='\n合计 '+str(result['amount']/1000000).rstrip('0').rstrip('.')+'m。仅试算，不生成申请、不入账。'
                await self.e.send(api.Message.create(type=1,target_id=msg.target_id,temp_target_id=str(msg.author_id),content=content))
            else:
                bound=(self.member_of(msg.author_id) or [None])[0]
                if not bound:raise ValueError('请先 /绑定 游戏角色名，并等待审批通过。')
                rows=[r for r in self.claims() if r['member']==bound[0]][:10]
                labels={'pending':'待审批','approved':'已入账','rejected':'已拒绝'}
                content=bound[1]+' · 岗位补贴\n'+('\n'.join('#'+r['battle']+' · '+r['data']['position_name']+' · 0.5m · '+labels[r['status']] for r in rows) or '暂无岗位补贴记录。')
                await self.e.send(api.Message.create(type=1,target_id=msg.target_id,temp_target_id=str(msg.author_id),content=content))
        except ValueError as error:await msg.reply(str(error))
        except Exception:await msg.reply('岗位补贴资料暂未读取完成，请稍后重试。')
        return True
