"""成员本人发起账号绑定，管理员在本机后台审核；不移动角色账目。"""
import brand
from brand import T as _T
import sqlite3
import time
import uuid
import re
from khl import api

HELP='账号绑定\n/绑定 游戏角色名：申请绑定当前账号\n例：/绑定 player002\n/绑定状态：查看自己的审批结果\n/解绑：解除自己账号和游戏角色的绑定（会先让你确认，再发 /解绑 确认 才生效）\n管理员可直接点击KOOK申请卡片通过或拒绝，后台也可处理。\nEnglish: /bind, /bindstatus, /unbind'
HELP_EN='Account linking\n/bind <character name>: ask to link this account to your Albion character\nExample: /bind player002\n/bindstatus: check your request\n/unbind: remove your link (asks you to confirm with /unbind confirm)\nAn officer approves each request.\nAfter approval: /website opens the member site, /activate or /resetpassword sets a new site password.'
# 英文命令：和中文命令走同一套逻辑，只是回复改成英文（给不读中文的 Discord 成员用）
ENGLISH={'/bind':'/绑定','/bindstatus':'/绑定状态','/bindhelp':'/绑定帮助','/unbind':'/解绑'}
_EN_ERRORS=(
    (r'请发送 /绑定 你的完整游戏角色名.*','Send /bind followed by your full in-game character name, e.g. /bind player002.'),
    (r'申请编号冲突.*','Request ID conflict. Please send the command again.'),
    (_T(r'⟦guild⟧名册中未找到这个完整角色名.*'),_T('This character name is not in the ⟦guild_en⟧ roster. Check the spelling (use the full name), or ask an officer to sync the guild roster and try again.')),
    (r'该游戏角色已绑定(KOOK|Discord)账号，同一个角色只能绑定一个平台.*',r'This character is already linked to a \1 account. A character can only be linked on one platform; to switch, ask an officer to remove the old link first.'),
    (_T(r'这个角色目前不在已同步的⟦guild⟧在会名单中.*'),_T('This character is not on the synced ⟦guild_en⟧ member list. Ask an officer to check and sync the roster.')),
    (r'该游戏角色已绑定其他(\w+)账号.*',r'This character is already linked to another \1 account. Please contact an officer.'),
    (r'你的(\w+)账号已绑定其他游戏角色.*',r'Your \1 account is already linked to another character. Contact an officer to change it.'),
    (r'你已有另一条待审批的绑定申请.*','You already have another pending link request. Please contact an officer first.'),
    (r'这个角色已有待审批的绑定申请.*','This character already has a pending link request. Please contact an officer.'),
    (_T(r'请在⟦bot⟧所在服务器的文字频道发送绑定命令.*'),_T('Please send this command in a text channel of the server ⟦bot_en⟧ is in.')),
    (r'你的(\w+)账号还没有绑定游戏角色.*',r'Your \1 account is not linked to a character yet.'),
    (r'无法识别你的账号.*','Could not identify your account.'),
)


def english_error(text):
    for pattern,replacement in _EN_ERRORS:
        if re.fullmatch(pattern,text,re.S):return re.sub(pattern,replacement,text,flags=re.S)
    return text


class Bindings:
    def __init__(self,accounts,rewards):
        self.accounts=accounts
        self.rewards=rewards
        self.db=accounts.db
        self.db.execute('CREATE TABLE IF NOT EXISTS binding_requests (id TEXT PRIMARY KEY,guild TEXT NOT NULL,channel TEXT NOT NULL,message TEXT UNIQUE NOT NULL,user TEXT NOT NULL,member TEXT NOT NULL,name TEXT NOT NULL,kook_name TEXT NOT NULL,status TEXT NOT NULL,note TEXT NOT NULL,operator TEXT NOT NULL,created REAL NOT NULL,reviewed REAL)')
        self.db.execute("CREATE UNIQUE INDEX IF NOT EXISTS pending_binding_user ON binding_requests(user) WHERE status='pending'")
        self.db.execute("CREATE UNIQUE INDEX IF NOT EXISTS pending_binding_member ON binding_requests(member) WHERE status='pending'")
        self.db.execute('CREATE INDEX IF NOT EXISTS binding_requests_user ON binding_requests(user)')
        self.db.execute('CREATE TABLE IF NOT EXISTS unbind_log (id INTEGER PRIMARY KEY AUTOINCREMENT,member TEXT NOT NULL,name TEXT NOT NULL,platform TEXT NOT NULL,user TEXT NOT NULL,created REAL NOT NULL)')
        self.db.commit()

    def request(self,guild,channel,message,user,name,kook_name=''):
        user=str(user);name=name.strip()
        if not self.accounts.valid_user(user) or not message or not guild or not name or len(name)>100:
            raise ValueError('请发送 /绑定 你的完整游戏角色名，例如 /绑定 player002。')
        column,value=self.accounts.split_user(user);platform=self.accounts.platform_name(user)   # KOOK 与 Discord 账号分别记在名册的 kook / discord 列
        with self.db:
            old=self.db.execute('SELECT id,user,member,status FROM binding_requests WHERE message=?',(message,)).fetchone()
            if old:
                if old[1]!=user:raise ValueError('申请编号冲突，请重新发送命令。')
                return {'id':old[0],'status':old[3]}
            matches=[r for r in self.db.execute('SELECT id,name,%s,active FROM roster'%column) if r[1].casefold()==name.casefold()]
            if len(matches)!=1:raise ValueError(_T('⟦guild⟧名册中未找到这个完整角色名。请检查拼写，或请管理员同步公会成员后重试。'))
            member,role,bound,active=matches[0]
            other_column='kook' if column=='discord' else 'discord'      # 同一个角色只能绑定一个平台
            if self.db.execute('SELECT COALESCE(%s,"") FROM roster WHERE id=?'%other_column,(member,)).fetchone()[0]:
                raise ValueError('该游戏角色已绑定%s账号，同一个角色只能绑定一个平台，不能再绑定%s。如需换平台，请联系管理员先解除原绑定。'%('KOOK' if other_column=='kook' else 'Discord',platform))
            if not active:raise ValueError(_T('这个角色目前不在已同步的⟦guild⟧在会名单中，请管理员先核对并同步名册。'))
            if bound and str(bound)!=value:raise ValueError('该游戏角色已绑定其他%s账号，请联系管理员核实，不能直接覆盖。'%platform)
            existing=self.db.execute('SELECT id FROM roster WHERE %s=? AND %s<>""'%(column,column),(value,)).fetchone()
            if existing:
                if existing[0]!=member:raise ValueError('你的%s账号已绑定其他游戏角色，改绑请联系管理员处理。'%platform)
                return {'id':None,'status':'bound','name':role}
            pending=self.db.execute("SELECT id,member FROM binding_requests WHERE user=? AND status='pending'",(user,)).fetchone()
            if pending:
                if pending[1]!=member:raise ValueError('你已有另一条待审批的绑定申请，请先联系管理员处理。')
                return {'id':pending[0],'status':'pending'}
            if self.db.execute("SELECT 1 FROM binding_requests WHERE member=? AND status='pending'",(member,)).fetchone():
                raise ValueError('这个角色已有待审批的绑定申请，请联系管理员核对。')
            identifier=uuid.uuid4().hex[:12]
            self.db.execute('INSERT INTO binding_requests VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',(identifier,str(guild),str(channel),str(message),user,member,role,str(kook_name)[:100],'pending','','',time.time(),None))
            return {'id':identifier,'status':'pending'}

    def requests(self,user=None):
        where,args=(' WHERE user=?',(str(user),)) if user is not None else ('',())
        rows=self.db.execute('SELECT id,guild,channel,user,member,name,kook_name,status,note,operator,created,reviewed FROM binding_requests'+where+' ORDER BY created DESC',args).fetchall()
        keys=('id','guild','channel','user','member','name','kook_name','status','note','operator','created','reviewed')
        return [dict(zip(keys,r)) for r in rows]

    def review(self,identifier,approve,operator,note=''):
        if type(approve) is not bool or not operator.strip() or len(operator)>60 or len(note)>300:
            raise ValueError('请填写有效审批结果、审批人和说明。')
        with self.db:
            row=self.db.execute('SELECT user,member,status FROM binding_requests WHERE id=?',(identifier,)).fetchone()
            if not row:raise ValueError('绑定申请不存在，请刷新列表。')
            user,member,status=row
            target='approved' if approve else 'rejected'
            if status==target:return status
            if status!='pending':raise ValueError('该申请已处理，不能再次更改。改绑请在成员资料中核对后处理。')
            if approve:
                column,value=self.accounts.split_user(user)
                current=self.db.execute('SELECT %s,active FROM roster WHERE id=?'%column,(member,)).fetchone()
                if not current or not current[1]:raise ValueError('申请角色已不在当前公会名单，请先核对并同步成员。')
                other='kook' if column=='discord' else 'discord'
                if self.db.execute('SELECT COALESCE(%s,"") FROM roster WHERE id=?'%other,(member,)).fetchone()[0]:raise ValueError('该角色已绑定另一个平台的账号，同一个角色只能绑定一个平台，审批未通过。')
                if current[0] and str(current[0])!=value:raise ValueError('该角色已被绑定，审批未通过，不能覆盖。')
                conflict=self.db.execute('SELECT id FROM roster WHERE %s=? AND id<>?'%column,(value,member)).fetchone()
                if conflict:raise ValueError('申请人的%s账号已绑定其他角色，审批未通过。'%self.accounts.platform_name(user))
                self.db.execute('UPDATE roster SET %s=? WHERE id=?'%column,(value,member))
                # 绑定和补入待领取抽奖奖励在同一个事务中完成。
                self.rewards._reconcile()
            self.db.execute('UPDATE binding_requests SET status=?,operator=?,note=?,reviewed=? WHERE id=?',(target,operator,note,time.time(),identifier))
        return target

    def unbind(self,user):
        """成员自己解除当前平台账号和游戏角色的绑定：只清空这个平台的用户ID，不动公会币账本、补装和奖励记录，另一个平台的绑定也不受影响。"""
        platform,value=self.accounts.split_user(user)
        if not value:raise ValueError('无法识别你的账号。')
        column='discord' if platform=='discord' else 'kook'
        with self.db:
            row=self.db.execute('SELECT id,name FROM roster WHERE %s=?'%column,(value,)).fetchone()
            if not row:raise ValueError('你的'+self.accounts.platform_name(user)+'账号还没有绑定游戏角色。')
            self.db.execute('UPDATE roster SET %s=\'\' WHERE id=?'%column,(row[0],))
            self.db.execute('INSERT INTO unbind_log(member,name,platform,user,created) VALUES(?,?,?,?,?)',(row[0],row[1],platform,str(user),time.time()))
        return row[1]

    async def handle(self,msg,call):
        raw=re.sub(r'^(?:\(met\)[\w:]+\(met\)[\s\u200b]*)+(?=/)','',(msg.content or '').strip())
        parts=raw.split(maxsplit=1);command=parts[0] if parts else '';arg=parts[1] if len(parts)>1 else ''
        en=command.casefold() in ENGLISH
        if en:command=ENGLISH[command.casefold()]
        if command not in ('/绑定','/绑定状态','/绑定帮助','/解绑'):return False
        def say(zh,english):return english if en else zh
        try:
            guild=msg.extra.get('guild_id')
            if not guild:raise ValueError(_T('请在⟦bot⟧所在服务器的文字频道发送绑定命令。'))
            if command=='/解绑':
                owner=self.accounts.member_for_user(msg.author_id)
                bound=self.db.execute('SELECT name FROM roster WHERE id=?',(owner,)).fetchone() if owner else None
                platform=self.accounts.platform_name(msg.author_id)
                if not bound:raise ValueError('你的'+platform+'账号还没有绑定游戏角色。')
                if arg.strip().casefold() not in ('确认','confirm'):
                    await msg.reply(say('你的'+platform+'账号当前绑定 '+bound[0]+_T('。解绑后需要重新发送 /绑定 并等待管理员审批，才能继续使用 /⟦coin⟧、/奖励提交、/补装 等功能；账本和已提交的申请都会保留。\n确认要解绑，请发送：/解绑 确认'),
                        'Your '+platform+' account is linked to '+bound[0]+'. After unlinking you must send /bind again and wait for an officer to approve before you can use member features again; your ledger and submitted requests are kept.\nTo unlink, send: /unbind confirm'))
                else:
                    name=self.unbind(msg.author_id)
                    print('成员已自行解绑：'+name+'（'+platform+'）',flush=True)
                    await msg.reply(say('已解除 '+platform+' 账号和 '+name+' 的绑定。需要时发送 /绑定 游戏角色名 重新申请。','Your '+platform+' account is no longer linked to '+name+'. Send /bind <character name> to link again.'))
            elif command=='/绑定帮助' or (command=='/绑定' and not arg):await msg.reply(say(HELP,HELP_EN))
            elif command=='/绑定':
                author=msg.extra.get('author') or {}
                result=self.request(guild,msg.target_id,msg.id,msg.author_id,arg,author.get('nickname') or author.get('username') or '')
                if result['status']=='bound':await msg.reply(say('你的'+self.accounts.platform_name(msg.author_id)+'账号已绑定 '+result['name']+'，无需重复申请。','Your '+self.accounts.platform_name(msg.author_id)+' account is already linked to '+result['name']+'.'))
                elif result['status']=='pending':await msg.reply(say('绑定申请 '+result['id']+' 已提交，等待管理员审批。可发送 /绑定状态 查询。','Link request '+result['id']+' submitted. An officer will review it; send /bindstatus to check.'))
                else:await msg.reply(say('这条绑定申请已处理，请发送 /绑定状态 查看结果。','This link request has already been handled. Send /bindstatus to see the result.'))
            else:
                owner=self.accounts.member_for_user(msg.author_id)
                bound=self.db.execute('SELECT name FROM roster WHERE id=?',(owner,)).fetchone() if owner else None
                requests=self.requests(msg.author_id)
                if bound:body=say('已绑定游戏角色：'+bound[0]+_T('。可以使用 /⟦coin⟧ 和 /奖励提交。'),'Linked to character: '+bound[0]+'.')
                elif requests:
                    r=requests[0]
                    if en:body='Link request for '+r['name']+' · '+{'pending':'waiting for officer approval','approved':'was approved, but the link has changed since; please contact an officer','rejected':'rejected'}[r['status']]+('\nNote: '+r['note'] if r['note'] else '')
                    else:
                        body='绑定 '+r['name']+' · '+{'pending':'等待管理员审批','approved':'申请曾通过，当前绑定已变更，请联系管理员','rejected':'申请已驳回'}[r['status']]
                        if r['note']:body+='\n说明：'+r['note']
                else:body=say('尚未绑定。请发送 /绑定 你的游戏角色名，等待管理员审批。','Not linked yet. Send /bind <your character name> and wait for an officer to approve.')
                await call(api.Message.create(type=1,target_id=msg.target_id,temp_target_id=str(msg.author_id),content=body))
        except ValueError as error:await msg.reply(english_error(str(error)) if en else str(error))
        except Exception:
            await msg.reply(say('绑定操作未能确认完成，请先发送 /绑定状态 查询，避免重复申请。','Could not confirm the link request. Send /bindstatus first to check, so you do not submit it twice.'))
        return True
