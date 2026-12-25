"""补装箱：每个房间（A、B、C…）14 个箱子（1~14），一个箱子只放一个成员 ID。

- 后台“补装箱”页按位图表格显示、编辑；输入 ID 支持近似匹配（大小写、空格、少打/打错一两个字母都能找到）。
- 自动分箱只针对导入位图之后“新入会”的成员，并且要等他在机器人网站注册（激活账号）之后才分：成员退会 -> 箱子自动清空；
  新成员入会并注册机器人网站 -> 自动分到最靠前的空箱子；只有所有房间的 14 个箱子都被占用时，才自动开新房间（A~Z 之后是 AA、AB…）。导入位图时已经在会但位图里没有的成员，不会被自动塞箱子，在页面里列出来由管理员手动安排。
- 箱子里填了名字但名册里匹配不上（拼写对不上、已退会）的格子保留原文字并标成“未匹配”，等管理员处理，不会被自动清掉。
- 成员网站和后台成员名册会在 ID 右边写“（补装箱编号 A4）”。
"""
import brand
from brand import T as _T
import difflib
import re
import time
import unicodedata

ROOM_SIZE = 14


SEED = {'A': [''] * ROOM_SIZE}

AUTO_ACCEPT = 0.85      # 近似匹配：最高分达到这个值，并且比第二名高出 GAP，才自动采用
GAP = 0.06
SUGGEST_MIN = 0.5


def norm(text):
    """比较用的写法：全角转半角、转小写、去掉空格和零宽字符、去掉 _ - . 之类的符号。"""
    value = unicodedata.normalize('NFKC', str(text or ''))
    value = re.sub(r'[\s​-‏⁠﻿]', '', value).casefold()
    return re.sub(r'[_\-.·•]', '', value)


def similarity(query, name):
    a, b = norm(query), norm(name)
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    if a in b or b in a:
        shorter, longer = sorted((len(a), len(b)))
        return max(0.7, 0.95 - 0.25 * (longer - shorter) / longer)
    return difflib.SequenceMatcher(None, a, b).ratio()


def room_names(count):
    """A、B、…、Z、AA、AB…"""
    out = []
    for i in range(count):
        n, label = i, ''
        while True:
            label = chr(65 + n % 26) + label
            n = n // 26 - 1
            if n < 0:
                break
        out.append(label)
    return out


def room_index(room):
    value = 0
    for ch in room:
        value = value * 26 + (ord(ch) - 64)
    return value - 1


class RepairBoxes:
    def __init__(self, accounts):
        self.accounts = accounts
        self.db = accounts.db
        self.db.execute('CREATE TABLE IF NOT EXISTS repair_boxes (room TEXT NOT NULL,slot INTEGER NOT NULL,member TEXT,label TEXT,PRIMARY KEY(room,slot))')
        self.db.execute('CREATE INDEX IF NOT EXISTS repair_boxes_member ON repair_boxes(member)')
        self.db.execute('CREATE TABLE IF NOT EXISTS repair_box_notes (id INTEGER PRIMARY KEY AUTOINCREMENT,text TEXT NOT NULL,created REAL NOT NULL)')
        self.db.execute('CREATE TABLE IF NOT EXISTS repair_box_log (id INTEGER PRIMARY KEY AUTOINCREMENT,at REAL NOT NULL,action TEXT NOT NULL,box TEXT,member TEXT,name TEXT,detail TEXT,operator TEXT)')      # 编号调整记录：谁在什么时候放进/搬走/清空了哪个箱子
        self.db.execute('CREATE TABLE IF NOT EXISTS repair_box_known (member TEXT PRIMARY KEY)')      # 已经处理过的在会成员；不在里面的在会成员才算“新入会”
        self.db.commit()
        listeners = getattr(accounts, 'listeners', None)
        if isinstance(listeners, list):
            listeners.append(self.reconcile)      # 同步公会名册后自动退箱/分箱

    # ---- 名册 ----
    def roster(self, active_only=True):
        rows = self.db.execute('SELECT id,name,active FROM roster' + (' WHERE active=1' if active_only else '') + ' ORDER BY name COLLATE NOCASE').fetchall()
        return [dict(id=r[0], name=r[1], active=bool(r[2])) for r in rows]

    def candidates(self, text, limit=8, active_only=True):
        """近似匹配：返回 [{id,name,active,score}]，分数高的在前；同分在会的优先。"""
        if not norm(text):
            return []
        scored = []
        for m in self.roster(active_only):
            score = similarity(text, m['name'])
            if score >= SUGGEST_MIN:
                scored.append(dict(m, score=round(score, 3)))
        scored.sort(key=lambda m: (-m['score'], not m['active'], m['name'].casefold()))
        return scored[:limit]

    def resolve(self, text):
        """能确定是谁就返回成员，否则返回 None（调用方再把候选给管理员选）。"""
        found = self.candidates(text, 3)
        if not found:
            return None
        top = found[0]
        if top['score'] >= 0.999:
            return top
        if top['score'] >= AUTO_ACCEPT and (len(found) == 1 or found[1]['score'] <= top['score'] - GAP):
            return top
        return None

    # ---- 编号调整记录 ----
    ACTIONS = {'auto_assign': '自动分箱', 'auto_free': '退会清箱', 'assign': '放入', 'move': '搬箱', 'clear': '清空', 'seed': '导入位图'}

    def _log(self, action, box='', member='', name='', detail='', operator='自动'):
        self.db.execute('INSERT INTO repair_box_log(at,action,box,member,name,detail,operator) VALUES(?,?,?,?,?,?,?)',
                        (time.time(), action, box or '', member or '', name or '', detail or '', operator or ''))

    def log(self, limit=300):
        rows = self.db.execute('SELECT at,action,box,member,name,detail,operator FROM repair_box_log ORDER BY id DESC LIMIT ?', (int(limit),)).fetchall()
        return [dict(at=r[0], action=r[1], label=self.ACTIONS.get(r[1], r[1]), box=r[2], member=r[3], name=r[4], detail=r[5], operator=r[6]) for r in rows]

    # ---- 查询 ----
    def view(self):
        rows = self.db.execute('SELECT b.room,b.slot,b.member,b.label,r.name,COALESCE(r.active,0) FROM repair_boxes b LEFT JOIN roster r ON r.id=b.member ORDER BY b.room,b.slot').fetchall()
        rooms = {}
        for room, slot, member, label, name, active in rows:
            rooms.setdefault(room, {})[slot] = dict(slot=slot, member=member or '', name=name or '', label=label or '', active=bool(active))
        ordered = sorted(rooms, key=lambda r: (len(r), r))
        out = []
        for room in ordered:
            cells = []
            for slot in range(1, ROOM_SIZE + 1):
                cell = rooms[room].get(slot) or dict(slot=slot, member='', name='', label='', active=False)
                cell['state'] = 'member' if cell['member'] else ('unmatched' if cell['label'] else 'empty')
                cells.append(cell)
            out.append(dict(room=room, cells=cells))
        notes = [dict(id=r[0], text=r[1]) for r in self.db.execute('SELECT id,text FROM repair_box_notes ORDER BY id')]
        used = sum(1 for r in out for c in r['cells'] if c['state'] != 'empty')
        boxed = {c['member'] for r in out for c in r['cells'] if c['member']}
        unboxed = [m for m in self.roster() if m['id'] not in boxed]
        return dict(rooms=out, notes=notes, size=ROOM_SIZE, used=used, total=len(out) * ROOM_SIZE, unboxed=unboxed, log=self.log())

    def box_map(self):
        """{成员编号: 'A4'}"""
        return {m: '%s%d' % (r, s) for r, s, m in self.db.execute('SELECT room,slot,member FROM repair_boxes WHERE member IS NOT NULL')}

    def label_for(self, member):
        row = self.db.execute('SELECT room,slot FROM repair_boxes WHERE member=?', (member,)).fetchone()
        return '%s%d' % row if row else ''

    # ---- 编辑 ----
    def _check_cell(self, room, slot):
        if not self.db.execute('SELECT 1 FROM repair_boxes WHERE room=? AND slot=?', (room, slot)).fetchone():
            raise ValueError('没有这个箱子。')

    def set_member(self, room, slot, member, force=False, operator='管理员'):
        """把成员放进某个箱子。成员已经在别的箱子里时，force=True 才会把他搬过来。返回 {'moved_from': 旧箱号或 ''}。"""
        room, slot = str(room).upper(), int(slot)
        self._check_cell(room, slot)
        row = self.db.execute('SELECT name,active FROM roster WHERE id=?', (member,)).fetchone()
        if not row:
            raise ValueError('名册里没有这个成员。')
        if not row[1]:
            raise ValueError('这个成员已经不在会，不能分配补装箱。')
        with self.db:
            old = self.db.execute('SELECT room,slot FROM repair_boxes WHERE member=?', (member,)).fetchone()
            if old and (old[0], old[1]) != (room, slot):
                if not force:
                    raise ValueError('%s 已经在 %s%d 号箱，确认后才能搬到 %s%d。' % (row[0], old[0], old[1], room, slot))
                self.db.execute('UPDATE repair_boxes SET member=NULL,label=NULL WHERE room=? AND slot=?', old)
            before = self.db.execute('SELECT member,label FROM repair_boxes WHERE room=? AND slot=?', (room, slot)).fetchone()
            self.db.execute('UPDATE repair_boxes SET member=?,label=? WHERE room=? AND slot=?', (member, row[0], room, slot))
            if not old or (old[0], old[1]) == (room, slot):
                if not before or before[0] != member:
                    self._log('assign', '%s%d' % (room, slot), member, row[0], ('原来是 ' + before[1]) if before and before[1] else '', operator)
            else:
                self._log('move', '%s%d' % (room, slot), member, row[0], '从 %s%d 搬来' % old, operator)
        return dict(moved_from=('%s%d' % old) if old and (old[0], old[1]) != (room, slot) else '')

    def set_text(self, room, slot, text, operator='管理员'):
        """输入一个名字：能唯一确定就放进去；否则返回候选让管理员选。{ok, member|candidates}"""
        room, slot = str(room).upper(), int(slot)
        self._check_cell(room, slot)
        text = str(text or '').strip()
        if not text:
            self.clear(room, slot, operator)
            return dict(ok=True, cleared=True)
        if len(text) > 60:
            raise ValueError('名字太长。')
        found = self.resolve(text)
        if found:
            result = self.set_member(room, slot, found['id'], operator=operator)
            return dict(ok=True, member=found, **result)
        return dict(ok=False, candidates=self.candidates(text, 8))

    def clear_notes(self):
        with self.db:
            self.db.execute('DELETE FROM repair_box_notes')

    def clear(self, room, slot, operator='管理员'):
        room, slot = str(room).upper(), int(slot)
        self._check_cell(room, slot)
        with self.db:
            before = self.db.execute('SELECT member,label FROM repair_boxes WHERE room=? AND slot=?', (room, slot)).fetchone()
            self.db.execute('UPDATE repair_boxes SET member=NULL,label=NULL WHERE room=? AND slot=?', (room, slot))
            if before and (before[0] or before[1]):
                self._log('clear', '%s%d' % (room, slot), before[0], before[1], '', operator)

    # ---- 自动分配 ----
    def _add_room(self):
        existing = {r[0] for r in self.db.execute('SELECT DISTINCT room FROM repair_boxes')}
        k = 0
        while room_names(k + 1)[-1] in existing:
            k += 1
        room = room_names(k + 1)[-1]
        self.db.executemany('INSERT OR IGNORE INTO repair_boxes(room,slot,member,label) VALUES(?,?,NULL,NULL)', [(room, s) for s in range(1, ROOM_SIZE + 1)])
        return room

    def registered(self):
        """已经在机器人网站注册（激活了账号）的成员编号。"""
        if not self.db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='member_accounts'").fetchone():
            return set()
        return {r[0] for r in self.db.execute('SELECT member FROM member_accounts')}

    def reconcile(self):
        """退会的成员清空箱子；导入位图之后新入会、并且已在机器人网站注册的成员，按名字顺序分到最靠前的空箱子，没有空箱子才开新房间。还没注册的新成员先不分，等他注册时再分。"""
        freed, assigned = [], []
        with self.db:
            if not self.db.execute('SELECT 1 FROM repair_boxes LIMIT 1').fetchone():
                return dict(freed=freed, assigned=assigned, skipped='还没有导入位图。')
            roster = self.roster()
            active = {m['id'] for m in roster}
            for (member,) in self.db.execute('SELECT member FROM repair_box_known').fetchall():
                if member not in active:      # 退会了：以后再入会就算新成员
                    self.db.execute('DELETE FROM repair_box_known WHERE member=?', (member,))
            for room, slot, member, label in self.db.execute('SELECT room,slot,member,label FROM repair_boxes WHERE member IS NOT NULL').fetchall():
                if member not in active:
                    self.db.execute('UPDATE repair_boxes SET member=NULL,label=NULL WHERE room=? AND slot=?', (room, slot))
                    freed.append('%s%d' % (room, slot))
                    self._log('auto_free', '%s%d' % (room, slot), member, label, '成员已退会，箱子自动清空')
            known = {r[0] for r in self.db.execute('SELECT member FROM repair_box_known')}
            boxed = {r[0] for r in self.db.execute('SELECT member FROM repair_boxes WHERE member IS NOT NULL')}
            registered = self.registered()
            for m in roster:
                if m['id'] in known or m['id'] not in registered:      # 已处理过的跳过；还没注册机器人网站的新成员先不分
                    continue
                self.db.execute('INSERT OR IGNORE INTO repair_box_known(member) VALUES(?)', (m['id'],))
                if m['id'] in boxed:
                    continue
                empties = self.db.execute('SELECT room,slot FROM repair_boxes WHERE member IS NULL AND label IS NULL ORDER BY length(room),room,slot').fetchall()
                room, slot = empties[0] if empties else (self._add_room(), 1)
                self.db.execute('UPDATE repair_boxes SET member=?,label=? WHERE room=? AND slot=?', (m['id'], m['name'], room, slot))
                assigned.append((m['name'], '%s%d' % (room, slot)))
                self._log('auto_assign', '%s%d' % (room, slot), m['id'], m['name'], _T('新成员注册⟦bot⟧网站后自动分到最靠前的空箱子') + ('（自动开了新房间 %s）' % room if not empties else ''))
        return dict(freed=freed, assigned=assigned)

    # ---- 按位图导入 ----
    def seed(self, layout=None, rebuild=False):
        """把位图写进补装箱表（表里已经有箱子时不重复导入，除非 rebuild）。能唯一匹配成员的直接放进去，匹配不上的保留原文字并标“未匹配”。"""
        layout = layout or SEED
        if not rebuild and self.db.execute('SELECT 1 FROM repair_boxes LIMIT 1').fetchone():
            return dict(seeded=False)
        extra, unmatched = [], []
        with self.db:
            if rebuild:
                self.db.execute('DELETE FROM repair_boxes')
                self.db.execute('DELETE FROM repair_box_notes')
            used = set()
            for room in sorted(layout, key=lambda r: (len(r), r)):
                for slot in range(1, ROOM_SIZE + 1):
                    raw = (layout[room][slot - 1] if slot <= len(layout[room]) else '') or ''
                    names = [n.strip() for n in re.split(r'[/、,，\n]+', raw) if n.strip()]
                    member = label = None
                    if names:
                        found = self.resolve(names[0])
                        gone = next((m for m in self.roster(active_only=False) if not m['active'] and similarity(names[0], m['name']) >= 0.999), None)
                        if found and found['id'] not in used:
                            member, label = found['id'], found['name']
                            used.add(found['id'])
                        elif gone:
                            unmatched.append('%s%d %s 已经退会，箱子已清空' % (room, slot, gone['name']))      # 位图里写的人已不在会：按“退会清箱”处理
                        else:
                            label = names[0]
                            unmatched.append('%s%d %s' % (room, slot, names[0]))
                        extra.extend(names[1:])
                    self.db.execute('INSERT OR REPLACE INTO repair_boxes(room,slot,member,label) VALUES(?,?,?,?)', (room, slot, member, label))
            for name in extra:      # 同一格里的第二个名字：这个格子只能放一个 ID，第二个不放，记下来让管理员给他安排
                found = self.resolve(name)
                unmatched.append('同格第二个名字 %s%s' % (name, '（名册里有，请给他安排一个箱子）' if found else ''))
            for text in unmatched:
                self.db.execute('INSERT INTO repair_box_notes(text,created) VALUES(?,?)', ('导入时需要处理：' + text, time.time()))
            self._log('seed', '', '', '', '导入位图：%d 个箱子待处理' % len(unmatched), '管理员')
            self.db.execute('DELETE FROM repair_box_known')
            self.db.executemany('INSERT INTO repair_box_known(member) VALUES(?)', [(m['id'],) for m in self.roster()])      # 导入时在会的人都算“已处理”，只给之后新入会的人自动分箱
        return dict(seeded=True, unmatched=unmatched)
