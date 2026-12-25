"""guild 单场主团/炸弹小队分组，沿用 AlbionBB 的职业标签。"""
import brand
from brand import T as _T
import json
import re
import asyncio
from albion import AlbionError, card, fields, number, text, local_time

OWN_GUILD_ID = brand.GUILD_ID
ROLES = {'tank': '坦克', 'healer': '治疗', 'support': '辅助', 'melee': '近战',
         'range': '远程', 'battlemount': '战斗坐骑'}
HELP = (_T('⟦guild⟧专属战报（⟦region⟧）\n'
        '/⟦guild⟧战报 战斗编号 | 页码：分组汇总及成员数据，每页15人\n'
        '/BS设置 战斗编号 | 队长角色名 | 成员1,成员2\n'
        '/BS删除 战斗编号 | 队长角色名\n'
        '设置/删除仅管理员可操作。每场最多两支BS；队长自动入队，未分组的⟦guild⟧成员归主团。\n'
        '职业沿用 AlbionBB 标签；缺失则未知。KD=击杀÷死亡，零死亡单列。'))


def kd(kills, deaths):
    return f'{kills:.0f}/0（零死亡）' if deaths == 0 else f'{kills / deaths:.2f}'


def own_players(data):
    players = data.get('players')
    if not isinstance(players, list):
        raise AlbionError(_T('AlbionBB 未返回成员资料，暂时无法生成⟦guild⟧分组战报。'))
    result = {}
    for player in players:
        if str(player.get('guildName', '')).casefold() != _T('⟦game⟧').casefold():
            continue
        key = str(player.get('name', '')).casefold()
        if not key or key in result:
            raise AlbionError('战报成员名称缺失或重复，无法安全分组。')
        if any(not isinstance(player.get(k), (int, float)) or player[k] < 0 for k in ('kills', 'deaths', 'killFame')):
            raise AlbionError('战报成员统计缺失，暂不计算分组KD。')
        result[key] = player
    if not result:
        raise AlbionError(_T('这份战报中没有⟦guild⟧成员，请核对⟦region⟧战斗编号。'))
    return result


class Squads:
    def __init__(self, parent):
        self.parent = parent
        self.db = parent.db
        self.lock = asyncio.Lock()
        self.db.execute('CREATE TABLE IF NOT EXISTS squad_snapshots (battle TEXT PRIMARY KEY, data TEXT)')
        self.db.execute('CREATE TABLE IF NOT EXISTS squads (server TEXT, battle TEXT, captain TEXT, member TEXT, PRIMARY KEY(server,battle,member))')
        self.db.execute('CREATE TABLE IF NOT EXISTS group_locks (server TEXT,battle TEXT,PRIMARY KEY(server,battle))')
        self.db.commit()

    def assignments(self,server,bid,players,rebuild=False):
        if not server:return {}
        if rebuild:
            with self.db:
                self.db.execute('DELETE FROM squads WHERE server=? AND battle=?',(server,bid))
                self.db.execute('DELETE FROM group_locks WHERE server=? AND battle=?',(server,bid))
        rows=self.db.execute('SELECT member,captain FROM squads WHERE server=? AND battle=?',(server,bid)).fetchall()
        locked=self.db.execute('SELECT 1 FROM group_locks WHERE server=? AND battle=?',(server,bid)).fetchone()
        if rows or locked:return dict(rows)
        if not self.db.execute('SELECT 1 FROM sqlite_master WHERE type="table" AND name="bomb_members"').fetchone():return {}
        profiles=self.db.execute('SELECT r.name,c.name FROM bomb_members m JOIN roster r ON r.id=m.member JOIN bomb_teams t ON t.id=m.team JOIN roster c ON c.id=t.captain').fetchall()
        mappings={name.casefold():captain.casefold() for name,captain in profiles if name.casefold() in players}
        with self.db:
            self.db.executemany('INSERT OR REPLACE INTO squads VALUES(?,?,?,?)',[(server,bid,c,m) for m,c in mappings.items()])
            self.db.execute('INSERT OR IGNORE INTO group_locks VALUES(?,?)',(server,bid))
        return mappings

    def captain_name(self,captain,players):
        if captain in players:return players[captain]['name']
        if self.db.execute('SELECT 1 FROM sqlite_master WHERE name="roster"').fetchone():
            for name, in self.db.execute('SELECT name FROM roster'):
                if name.casefold()==captain:return name
        return captain

    async def snapshot(self, bid,refresh=False):
        archive=getattr(self.parent,'archive',None)
        row = self.db.execute('SELECT data FROM squad_snapshots WHERE battle=?', (bid,)).fetchone()
        if row and (not refresh or (archive and archive.frozen(bid))):
            return json.loads(row[0])
        data = await self.parent.source.get('/bb/battles/' + bid, ttl=60)
        if not isinstance(data, dict) or str(data.get('albionId')) != bid:
            raise AlbionError('AlbionBB 战报编号不匹配，请稍后重试。')
        if row and data.get('equipment_complete') is False:
            saved=json.loads(row[0])
            if saved.get('equipment_complete') is not False:data=saved      # 官方备用数据不带武器：已经存过带装备的版本就保留原来的，不覆盖
            else:
                from battle_archive import carry_equipment
                data=carry_equipment(saved,data)      # 之前从击杀事件补到的武器不能被这次刷新清掉
        own_players(data)
        with self.db:
            self.db.execute('INSERT OR REPLACE INTO squad_snapshots VALUES (?,?)', (bid, json.dumps(data, ensure_ascii=False)))
        history=getattr(self.parent,'history',None)
        if history:history.index(data)
        if archive:
            if row and not archive.frozen(bid):
                with self.db:self.db.execute('UPDATE battle_kill_cache SET updated=0 WHERE battle=?',(bid,))
            archive.capture(data)
        attendance=getattr(self.parent,'attendance',None)
        if attendance:await attendance.process(data,refresh=False)
        return data

    async def set_team(self, server, bid, captain, members):
        if not server or not re.fullmatch(r'[0-9]{1,18}', bid):
            raise AlbionError('服务器或战斗编号无效。')
        async with self.lock:
            snapshot=await self.snapshot(bid)
            players = own_players(snapshot)
            captain = captain.strip().casefold()
            members = {m.strip().casefold() for m in members if m.strip()} | {captain}
            unknown = members - players.keys()
            if unknown:
                raise AlbionError(_T('以下角色不在本场⟦guild⟧名单中：') + '、'.join(sorted(unknown)))
            rows = self.db.execute('SELECT captain,member FROM squads WHERE server=? AND battle=?',(server,bid)).fetchall()
            if captain not in {c for c,m in rows} and len({c for c,m in rows})>=2:
                raise AlbionError('每场最多两支炸弹小队。')
            if any(c!=captain and m in members for c,m in rows):
                raise AlbionError('所选成员已在另一支BS，请先调整原小队。')
            with self.db:
                self.db.execute('DELETE FROM squads WHERE server=? AND battle=? AND captain=?',(server,bid,captain))
                self.db.executemany('INSERT INTO squads VALUES(?,?,?,?)',[(server,bid,captain,m) for m in sorted(members)])
            archive=getattr(self.parent,'archive',None)
            if archive:archive.capture(snapshot,force_groups=True,server=server)

    async def handle(self, msg):
        command, _, argument = (msg.content or '').strip().partition(' ')
        if command not in (_T('/⟦guild⟧战报'), '/BS设置', '/BS删除', '/BS帮助'):
            return False
        try:
            if command == '/BS帮助':
                await msg.reply(HELP)
                return True
            server = str(msg.extra.get('guild_id') or '')
            if not server:
                raise AlbionError('请在服务器文字频道使用。')
            server = getattr(self.parent, 'home_server', lambda s: s)(server)
            parts = [p.strip() for p in argument.split('|')]
            bid = parts[0]
            if not re.fullmatch(r'[0-9]{1,18}', bid):
                raise AlbionError(_T('请提供战斗编号，例如 /⟦guild⟧战报 528526223；/BS帮助 查看用法。'))
            async with self.lock:
                if command != _T('/⟦guild⟧战报') and not await self.parent.admin(msg):
                    raise AlbionError('仅管理员或服主可以标注炸弹小队。')
                data = await self.snapshot(bid)
                players = own_players(data)
                if command == '/BS设置':
                    if len(parts) != 3 or not parts[1]:
                        raise AlbionError('用法：/BS设置 战斗编号 | 队长角色名 | 成员1,成员2')
                    captain = parts[1].casefold()
                    members = {p.strip().casefold() for p in re.split(r'[,，、\n]', parts[2]) if p.strip()} | {captain}
                    unknown = members - players.keys()
                    if unknown:
                        raise AlbionError(_T('以下角色不在本场⟦guild⟧参战名单中：') + '、'.join(sorted(unknown)))
                    rows = self.db.execute('SELECT captain,member FROM squads WHERE server=? AND battle=?', (server, bid)).fetchall()
                    captains = {r[0] for r in rows}
                    if captain not in captains and len(captains) >= 2:
                        raise AlbionError('本场已设置两支炸弹小队，请先删除一支。')
                    conflicts = [m for c, m in rows if c != captain and m in members]
                    if conflicts:
                        raise AlbionError('成员已属于另一支BS，请先调整原小队：' + '、'.join(conflicts))
                    with self.db:
                        self.db.execute('DELETE FROM squads WHERE server=? AND battle=? AND captain=?', (server, bid, captain))
                        self.db.executemany('INSERT INTO squads VALUES (?,?,?,?)', [(server, bid, captain, m) for m in sorted(members)])
                    await msg.reply(f'本场 BS · {players[captain]["name"]} 已保存，共 {len(members)} 人（含队长）。')
                elif command == '/BS删除':
                    if len(parts) != 2:
                        raise AlbionError('用法：/BS删除 战斗编号 | 队长角色名')
                    with self.db:
                        cursor = self.db.execute('DELETE FROM squads WHERE server=? AND battle=? AND captain=?', (server, bid, parts[1].casefold()))
                    await msg.reply('小队已删除，成员归回主团。' if cursor.rowcount else '未找到这支小队。')
                else:
                    page = parts[1] if len(parts) == 2 else '1'
                    if len(parts) > 2 or not page.isdecimal() or int(page) < 1:
                        raise AlbionError(_T('用法：/⟦guild⟧战报 战斗编号 | 页码'))
                    await self.parent.post(msg.target_id, self.report(server, bid, data, int(page)))
                if command in ('/BS设置','/BS删除'):
                    archive=getattr(self.parent,'archive',None)
                    if archive:archive.capture(data,force_groups=True,server=server)
        except AlbionError as error:
            await msg.reply(str(error))
        except Exception as error:
            print(_T(f'⟦guild⟧分组战报失败：{type(error).__name__}'), flush=True)
            await msg.reply(_T('⟦guild⟧战报暂未完成，请稍后重试。'))
        return True

    def report(self, server, bid, data, page):
        players = own_players(data)
        assignments=self.assignments(server,bid,players)
        grouped = {'主团': []}
        for key, player in players.items():
            captain = assignments.get(key)
            team = 'BS · ' + self.captain_name(captain,players) if captain else '主团'
            grouped.setdefault(team, []).append(player)
        modules = [text(f'{local_time(data.get("startedAt"))}（北京） · 战斗 {bid}')]
        from zvz_policy import evaluate
        _,qualified,reason=evaluate(data)
        if not qualified:modules.append(text(reason+'；本页为原始战报，不计正常ZvZ出勤、KD排行和奖励。'))
        for team, members in grouped.items():
            k = sum(p['kills'] for p in members)
            d = sum(p['deaths'] for p in members)
            fame = sum(p['killFame'] for p in members)
            modules.append(text(f'{team} · {len(members)} 人\n击杀 {number(k)} · 死亡 {number(d)} · KD {kd(k,d)} · Fame {number(fame)}'))
        ranked = sorted(players.items(), key=lambda entry: (-entry[1]['killFame'], entry[1]['name'].casefold()))
        pages = max(1, (len(ranked)+14)//15)
        if page > pages:
            raise AlbionError(f'本场成员名单只有 {pages} 页。')
        for label, key in [('击杀榜', 'kills'), ('死亡榜', 'deaths'), ('Fame榜', 'killFame')]:
            top = sorted(players.values(), key=lambda p: (-p[key], p['name'].casefold()))[:3]
            modules.append(text(label + '：' + ' / '.join(f'{p["name"]} {number(p[key])}' for p in top)))
        lines = []
        for key, p in ranked[(page-1)*15:page*15]:
            captain = assignments.get(key)
            team = 'BS·' + self.captain_name(captain,players) if captain else '主团'
            role = ROLES.get(p.get('role'), '未知')
            weapon = (p.get('weapon') or {}).get('name') or '未知武器'
            lines.append(f'[{team}] {p["name"]} · {role}\nK {number(p["kills"])} / D {number(p["deaths"])} · KD {kd(p["kills"],p["deaths"])} · Fame {number(p["killFame"])}\n{weapon}')
        modules.append(text('\n\n'.join(lines)))
        modules.append(text(_T(f'成员第 {page}/{pages} 页 · 数据/职业：AlbionBB 快照\n未标BS的⟦guild⟧成员归主团。自动职业不等同指挥分工。')))
        return card(_T('⟦game⟧ · 主团与炸弹小队'), modules)
