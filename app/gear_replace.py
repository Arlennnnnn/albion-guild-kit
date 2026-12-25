"""补装申请：成员在机器人里发 /补装（可带“死了几套”），机器人读取他绑定角色最近的死亡记录，
用一张卡片列出每次死亡掉的装备（带缩略图），成员点选要补的几次，提交管理员核验；
管理员在审批卡片/后台看到每次死亡该补哪几件、什么品阶和附魔，自己发实物（不入公会币）。

补装范围：
- 输出（DPS）：十字架 = 头盔、衣服、鞋子、主手、副手。
- 坦克 / 辅助 / 治疗：十字架 + 披风（OC 由管理员自行判断，系统不统计）。
位置按死者当时的主手武器判断：优先用我们自己的组队配置（和战报一致），没有配置时退回按武器名的粗略判断。
死亡记录来自官方接口（每人最近 10 条），接口漏记的死亡看不到，需要成员联系管理员手动处理。
补装归属哪个位置（DPS/辅助/奶妈/坦克/T10）完全看成员是在哪个补装频道提交的，不按装备自动判断；没绑定任何补装频道时按死者主手武器的位置归类。
申请里还会存下击杀者的装备、死者身上的全部装备和死亡时背包里的物品，给管理员核对。官方接口不提供击杀地点（Location 为空），只有“野外/小队战”这类区域。

缩略图：KOOK 的卡片只稳定显示自家服务器上的图片，所以先把官方图标下载后上传到 KOOK 并缓存；上传失败就退回官方外链，
外链也被拒绝才退回纯文字。Discord 的卡片可以直接用外链，但一条消息的图片太多会被截断，所以每次死亡只放主手武器一张。
"""
import brand
from brand import T as _T
import asyncio
import hashlib
import io
import json
import re
import secrets
import time
import sqlite3
import uuid
from datetime import datetime, timezone, timedelta
import aiohttp
from khl import api
import gear_image
from gear_videos import GRADE_LABEL as GRADE_NAMES
from albion import AlbionError
from gear_names import NAMES
from guild_watch import display_role

PRICE_CITIES = 'Caerleon,Bridgewatch,Lymhurst,Martlock,Thetford,FortSterling,Brecilien'
PRICE_URL = 'https://' + brand.SUBDOMAIN + '.albion-online-data.com/api/v2/stats/prices/%s.json?locations=' + PRICE_CITIES
PRICE_TTL = 6 * 3600           # 行情缓存 6 小时
PRICE_FRESH = 3 * 86400        # 3 天内的报价算新鲜
PRICE_STALE = 30 * 86400       # 超过 30 天的报价不用
HISTORY_URL = 'https://' + brand.SUBDOMAIN + '.albion-online-data.com/api/v2/stats/history/%s.json?time-scale=24&date=%s&locations=' + PRICE_CITIES
HISTORY_DAYS = 28              # 当前没有挂单时，用这么多天内的成交均价
PRICE_BACKOFF = 600            # 行情接口限流(429)后停这么久再查
REPRICE_EVERY = 6 * 3600       # 同一条申请缺价时，隔这么久重查一次
REPRICE_DAYS = 45              # 提交超过这么久的申请不再重查


def average_price(rows):
    """成交历史(各城市按天)按成交量加权的均价；没有成交返回 0。"""
    total = count = 0
    for row in rows or []:
        for point in row.get('data') or []:
            price, n = int(point.get('avg_price') or 0), int(point.get('item_count') or 0)
            if price > 0 and n > 0:
                total += price * n
                count += n
    return total // count if count else 0


def pick_price(rows, now=None):
    """社区行情接口返回的若干城市报价里挑一个价：优先 3 天内的取最低出售价；没有新鲜的，用 30 天内的最低价。返回 (价格, 报价时间戳)，没有就 (0, None)。"""
    now = now or time.time()
    fresh, old = [], []
    for row in rows or []:
        price = int(row.get('sell_price_min') or 0)
        if price <= 0:
            continue
        try:
            seen = datetime.fromisoformat(str(row.get('sell_price_min_date')).split('.')[0].replace('Z', '') + '+00:00').timestamp()
        except ValueError:
            continue
        age = now - seen
        if age > PRICE_STALE:
            continue
        (fresh if age <= PRICE_FRESH else old).append((price, seen))
    pool = fresh or old
    return min(pool) if pool else (0, None)


CROSS = (('MainHand', '主手'), ('OffHand', '副手'), ('Head', '头盔'), ('Armor', '衣服'), ('Shoes', '鞋子'))
CAPE = ('Cape', '披风')
ALL_SLOTS = (('MainHand', '主手'), ('OffHand', '副手'), ('Head', '头盔'), ('Armor', '衣服'), ('Shoes', '鞋子'), ('Cape', '披风'), ('Bag', '背包'), ('Mount', '坐骑'), ('Potion', '药水'), ('Food', '食物'))
ROLE_LABEL = {'tank': '坦克', 'support': '辅助', 'healer': '治疗', 'dps': '输出', 'battle_mount': '战坐', 'unknown': '未识别'}
EXTRA_CAPE_ROLES = ('tank', 'support', 'healer')
WINDOW = 7 * 86400          # 只受理最近 7 天的死亡
PAGE = 5                    # 选择卡片每页显示几次死亡
MAX_INVENTORY = 60          # 每次死亡最多记多少种背包物品
BJ = timezone(timedelta(hours=8))
DEFAULT_CUTOFF = datetime(2026, 11, 20, tzinfo=BJ).timestamp()
WITHDRAWN = '本人撤回'      # 成员自己撤回：状态记成 rejected（死亡记录/截图可重新提交，后台不再审核），经办人写这个
STATUS = {'pending': '待核验', 'approved': '已核验，等待补装', 'done': '补装完成', 'rejected': '已拒绝'}
CATEGORIES = (('dps', 'DPS'), ('support', '辅助'), ('healer', '奶妈'), ('tank', '坦克'), ('t10', 'T10'))
CATEGORY_LABEL = dict(CATEGORIES)
CHANNEL_KEYWORDS = (('t10', ('t10',)), ('tank', ('坦克', 'tank')), ('healer', ('奶妈', '治疗', 'healer')), ('support', ('辅助', 'support')), ('dps', ('dps', '输出')))      # 频道名里出现这些词就算对应位置（T10 优先）
CATEGORY_ALIASES = {'dps': 'dps', '输出': 'dps', '辅助': 'support', '奶妈': 'healer', '治疗': 'healer', '坦克': 'tank', 't10': 't10'}
AREAS = {'OPEN_WORLD': '野外', 'ARENA': '竞技场', 'HELLGATE': '地狱之门', 'EXPEDITION': '远征', 'CORRUPTED_DUNGEON': '堕落地牢', 'GVG_SEASON': '公会战', 'GVG_TOURNAMENT': '公会战'}


def parse_type(item_type):
    match = re.fullmatch(r'T(\d)_(.+?)(?:@(\d))?', str(item_type or ''))
    if not match:
        return None
    return int(match.group(1)), match.group(2), int(match.group(3) or 0)


def thumbnail(item_type, quality=1):
    return 'https://render.albiononline.com/v1/item/%s.png?size=64&quality=%d' % (item_type, max(1, min(5, int(quality or 1))))


def item_row(slot, label, item):
    if not isinstance(item, dict) or not item.get('Type'):
        return None
    parsed = parse_type(item['Type'])
    if not parsed:
        return None
    tier, base, ench = parsed
    return dict(slot=slot, label=label, type=item['Type'], tier=tier, ench=ench, quality=int(item.get('Quality') or 1),
                count=int(item.get('Count') or 1), name=NAMES.get(base, base))


def role_of(main_type, team=None):
    parsed = parse_type(main_type)
    if not parsed:
        return 'unknown'
    return display_role({'weapon': {'type': main_type}}, team)


def category_of(role, main_type=None):
    """没有绑定补装频道时，按死者的位置归类（战坐、未识别归到 DPS）。绑定了频道时，以成员提交时所在的频道为准（T10 只能靠频道，不按装等自动分）。"""
    return {'support': 'support', 'healer': 'healer', 'tank': 'tank'}.get(role, 'dps')


def category_from_name(name):
    """按频道名称判断补装位置：名称里含 T10/坦克/奶妈(治疗)/辅助/DPS(输出)。认不出返回 None。"""
    lowered = str(name or '').lower()
    for category, words in CHANNEL_KEYWORDS:
        if any(w in lowered for w in words):
            return category
    return None


def build_items(equipment, role):
    """这一次死亡里要补的装备（按角色决定要不要披风）。没穿的位置跳过。"""
    equipment = equipment if isinstance(equipment, dict) else {}
    slots = list(CROSS) + ([CAPE] if role in EXTRA_CAPE_ROLES else [])
    return [row for row in (item_row(slot, label, equipment.get(slot)) for slot, label in slots) if row]


STANDARD_SLOTS = ('MainHand', 'OffHand', 'Head', 'Armor', 'Shoes', 'Cape')


def cap_row(row, cap):
    """按补装标准降级。等级 = 品阶 + 附魔：8.1、7.2、6.3 是同一等级(都是 9)，超过标准等级才降，并且尽量保持原来的品阶只降附魔：
    标准 8.1(等级 9)：穿 8.3 -> 8.1，穿 7.4 -> 7.2，穿 6.4 -> 6.3；穿 8.0、7.2、6.3 都不超标，不动；标准等级比品阶还低(标准 7.0 穿 T8)就直接降到 T7.0。
    降级的件带 capped=True 和 orig(原来的品阶.附魔)。"""
    if not cap:
        return row
    grade = int(cap['tier']) + int(cap['ench'])
    tier, ench = row['tier'], row['ench']
    if tier + ench <= grade:
        return row
    parsed = parse_type(row['type'])
    if not parsed:
        return row
    new_tier, new_ench = (tier, grade - tier) if tier <= grade else (grade, 0)
    out = dict(row)
    out['tier'], out['ench'] = new_tier, new_ench
    out['type'] = 'T%d_%s%s' % (new_tier, parsed[1], '@%d' % new_ench if new_ench else '')
    out['capped'], out['orig'] = True, 'T%d.%d' % (tier, ench)
    return out


def items_for_category(entry, category, caps=None):
    """补装清单按成员选的位置(补装频道)算：坦克/辅助/奶妈 = 十字架 + 披风，输出/T10 = 只有十字架。
    entry 里要有 detail.victim_items(死者身上全部装备)；没有时保留原来的 items。"""
    victims = (entry.get('detail') or {}).get('victim_items')
    if not victims:
        rows = entry.get('items', [])
    else:
        wanted = [slot for slot, _ in CROSS] + ([CAPE[0]] if category in EXTRA_CAPE_ROLES else [])
        by = {r['slot']: r for r in victims}
        rows = [by[s] for s in wanted if s in by]
    caps = caps or {}
    return [cap_row(r, caps.get(r['slot'])) for r in rows]


def rows_all(equipment):
    """身上全部 10 个位置（给管理员核对用，不是补装范围）。"""
    equipment = equipment if isinstance(equipment, dict) else {}
    return [row for row in (item_row(slot, label, equipment.get(slot)) for slot, label in ALL_SLOTS) if row]


def inventory_rows(inventory):
    rows = []
    for item in inventory if isinstance(inventory, list) else []:
        row = item_row('Inventory', '背包物品', item)
        if row:
            rows.append(row)
        if len(rows) >= MAX_INVENTORY:
            break
    return rows


def tier_text(row):
    return 'T%d.%d' % (row['tier'], row['ench'])


def item_text(row):
    return '%s %s %s%s' % (row['label'], tier_text(row), row['name'], (' ×%d' % row['count']) if row['count'] > 1 else '')


def bj(value):
    try:
        text = str(value).replace('Z', '+00:00').split('.')[0]
        stamp = datetime.fromisoformat(text if '+' in text else text + '+00:00')
        return stamp.astimezone(BJ).strftime('%m-%d %H:%M'), stamp.timestamp()
    except Exception:
        return str(value or '未知'), 0.0


def summarize(claims):
    """把若干条补装申请汇总成管理员要拿的清单：[{部位, 品阶, 附魔, 名称, 数量}]，按部位→品阶→附魔排序。"""
    total = {}
    for claim in claims:
        for row in claim['data'].get('items', []):
            key = (row['label'], row['tier'], row['ench'], row['name'])
            total[key] = total.get(key, 0) + row.get('count', 1)
    order = {label: i for i, (_, label) in enumerate(list(CROSS) + [CAPE])}
    return [dict(label=k[0], tier=k[1], ench=k[2], name=k[3], count=v) for k, v in sorted(total.items(), key=lambda kv: (order.get(kv[0][0], 9), -kv[0][1], kv[0][2], kv[0][3]))]


class GearReplace:
    def __init__(self, engine):
        self.e = engine
        self.db = engine.db
        self.team_provider = None      # 后台启动后可设置成“组队配置里的武器->位置”，没设置就按武器名粗略判断
        self.http = None
        self.channel_names = {}      # 频道编号 -> (时间, 名称)，缓存 10 分钟，避免每次点按钮都去问平台
        self.icons = {}          # 装备图标(32×32 RGBA)的内存缓存，磁盘缓存在 gear_icons 表
        self.background = set()  # 后台还在拼的缩略条，别让它们被回收
        self.db.execute('CREATE TABLE IF NOT EXISTS gear_claims (id TEXT PRIMARY KEY,event TEXT NOT NULL,member TEXT NOT NULL,name TEXT NOT NULL,guild TEXT NOT NULL,channel TEXT,'
                        'data TEXT NOT NULL,status TEXT NOT NULL,note TEXT,operator TEXT,created REAL NOT NULL,reviewed REAL,UNIQUE(event))')
        self.db.execute('CREATE TABLE IF NOT EXISTS gear_picker (token TEXT PRIMARY KEY,user TEXT,member TEXT,guild TEXT,channel TEXT,message TEXT,action TEXT,expires REAL)')
        self.db.execute('CREATE TABLE IF NOT EXISTS gear_settings (key TEXT PRIMARY KEY,value TEXT NOT NULL)')
        self.db.execute('CREATE TABLE IF NOT EXISTS gear_icons (type TEXT PRIMARY KEY,rgba BLOB NOT NULL)')
        self.db.execute('CREATE TABLE IF NOT EXISTS gear_assets (type TEXT PRIMARY KEY,url TEXT NOT NULL,created REAL NOT NULL)')
        self.db.execute('CREATE TABLE IF NOT EXISTS item_prices (type TEXT PRIMARY KEY,price INTEGER NOT NULL,seen REAL,fetched REAL NOT NULL)')
        if 'source' not in {r[1] for r in self.db.execute('PRAGMA table_info(item_prices)')}:      # sell=当前挂单 history=成交均价 none=两样都没有
            self.db.execute("ALTER TABLE item_prices ADD COLUMN source TEXT NOT NULL DEFAULT ''")
        self.db.execute('CREATE TABLE IF NOT EXISTS item_price_manual (type TEXT PRIMARY KEY,price INTEGER NOT NULL,operator TEXT NOT NULL,updated REAL NOT NULL)')      # 管理员手动修正的单价，优先于行情，行情刷新不会覆盖
        self.db.execute('CREATE TABLE IF NOT EXISTS gear_standard (category TEXT NOT NULL,slot TEXT NOT NULL,tier INTEGER NOT NULL,ench INTEGER NOT NULL,PRIMARY KEY(category,slot))')
        self.db.execute('CREATE TABLE IF NOT EXISTS gear_shots (id TEXT PRIMARY KEY,claim TEXT NOT NULL,member TEXT NOT NULL,sha TEXT NOT NULL,mime TEXT NOT NULL,data BLOB NOT NULL,created REAL NOT NULL)')
        self.db.execute('CREATE INDEX IF NOT EXISTS gear_shots_sha ON gear_shots(sha)')
        self.db.execute('CREATE TABLE IF NOT EXISTS gear_channels (guild TEXT NOT NULL,category TEXT NOT NULL,channel TEXT NOT NULL,PRIMARY KEY(guild,category))')
        columns = {r[1] for r in self.db.execute('PRAGMA table_info(gear_claims)')}
        if 'done' not in columns:
            self.db.execute('ALTER TABLE gear_claims ADD COLUMN done REAL')
        if 'done_by' not in columns:
            self.db.execute('ALTER TABLE gear_claims ADD COLUMN done_by TEXT')
        self.db.execute('CREATE INDEX IF NOT EXISTS gear_claims_status ON gear_claims(status,created)')
        self.db.commit()
        from gear_videos import GearVideos
        self.videos = GearVideos(self.db, CATEGORIES, first_mass=self.first_mass, in_bomb=self.in_bomb)      # 补装视频：按位置要求先交视频（审核中临时开放、新人和上线有开放期）
        from gear_notice import GearNotice
        self.notice = GearNotice(self.db)                  # 补装公告：规则文字 + 补装箱位置图

    def video_rewards(self, vid, operator, oc=None):
        """视频审核通过后的奖励：
        - 后台勾选的位置（默认坦克/辅助/奶妈），每通过 per_ticket 条视频送 1 张抽卡券（每条视频只算一次，之后驳回也不收回）；
        - 按评分档位另发 OC（后台设置，默认 6 分 10、8 分 30、9 分 50），写进这个成员的虹吸库存（每条视频只发一次，之后改分不补不扣）。
        oc 不传就按评分自动算；传了必须等于档位算出来的数（旧接口兼容）。"""
        import card_packs
        rows = self.videos._rows('SELECT * FROM gear_videos WHERE id=?', (str(vid),))
        if not rows:
            raise ValueError('找不到这条视频。')
        v = rows[0]
        out = dict(ticket=None, oc=self.video_oc(vid))
        if v['status'] != 'approved':
            return out
        oc = self.videos.oc_for(v['grade'])
        per = self.videos.num('per_ticket')
        card_packs.tables(self.db)
        ref = 'gvideo-' + str(vid)
        if per and self.videos.reward_cats().get(v['category']) and not self.db.execute('SELECT 1 FROM cp_tickets WHERE ref=?', (ref,)).fetchone():
            if self.db.execute('SELECT 1 FROM roster WHERE id=?', (v['member'],)).fetchone():
                with self.db:
                    n = self.db.execute("SELECT COUNT(*) FROM cp_tickets WHERE member=? AND ref LIKE 'gvideo-%'", (v['member'],)).fetchone()[0] + 1
                    got = 1 if n % per == 0 else 0
                    self.db.execute('INSERT INTO cp_tickets VALUES(?,?,?,?,?,?,?,?)', (uuid.uuid4().hex, v['member'], got, '复盘视频 · %s' % self.videos.labels.get(v['category'], v['category']),
                                                                                    ref, operator, time.time(), json.dumps(dict(video=str(vid), count=n, per=per), ensure_ascii=False)))
                out['ticket'] = dict(got=got, count=n, per=per)
        if oc and not out['oc']:
            row = self.db.execute('SELECT name FROM roster WHERE id=?', (v['member'],)).fetchone()
            name = row[0] if row else v['name']
            weapon = self.videos.weapons().get(v['weapon'], '')
            reason = '复盘奖励 · %s%s · %s' % (self.videos.labels.get(v['category'], v['category']), (' · ' + weapon) if weapon else '', GRADE_NAMES.get(v['grade'], v['grade']))
            self.e.siphon.adjust(name, oc, reason, operator, 'gvoc-' + str(vid))
            out['oc'] = oc
        return out

    def video_oc_check(self, vid, action, grade, oc=None):
        """OC 现在按评分档位自动发，这里不再需要检查（保留给旧调用）。"""
        return None

    def video_oc(self, vid):
        row = self.db.execute("SELECT e.amount FROM siphon_batches b JOIN siphon_entries e ON e.batch=b.id WHERE b.request=? AND b.state='active'", ('adjust-gvoc-' + str(vid),)).fetchone()
        return row[0] if row else 0

    def bomb_sessions(self):
        """各场 MASS 里被排进炸弹队的人：[(开始时间戳, {名字小写})]。名单在 mass.sqlite3 的 rowEdits/rowPick，炸弹队的位置编号以 bomb- 开头。"""
        import limited_cards
        raw = limited_cards.mass_raw(self.db)
        if not raw:
            return []
        if getattr(self, '_bomb_cache', (None,))[0] == raw:
            return self._bomb_cache[1]
        out = []
        try:
            acts = (json.loads(raw).get('activities') or {}).values()
        except ValueError:
            acts = []
        for a in acts:
            st = a.get('state') or {}
            names = set()
            for key, v in (st.get('rowEdits') or {}).items():
                if str(key).startswith('bomb-') and v:
                    names.add(str(v).strip().casefold())
            for key, v in (st.get('rowPick') or {}).items():
                if str(key).startswith('bomb-') and isinstance(v, dict) and v.get('name'):
                    names.add(str(v['name']).strip().casefold())
            for b in (st.get('massConfig') or {}).get('bombs') or []:
                cap = (b.get('captain') or {}).get('name')
                if cap:
                    names.add(str(cap).strip().casefold())
            try:
                start = datetime.strptime(str(a.get('start', ''))[:16], '%Y-%m-%dT%H:%M').replace(tzinfo=BJ).timestamp()
            except ValueError:
                continue
            if names:
                out.append((start, names))
        self._bomb_cache = (raw, out)
        return out

    def in_bomb(self, member, stamp):
        """这次死亡（时间戳）是否落在他被排进炸弹队的那场 MASS 里（开场前 1 小时到开场后 5 小时）。"""
        row = self.db.execute('SELECT name FROM roster WHERE id=?', (str(member),)).fetchone()
        if not row:
            return False
        name = str(row[0]).strip().casefold()
        return any(start - 3600 <= stamp <= start + 5 * 3600 and name in names for start, names in self.bomb_sessions())

    def first_mass(self, member):
        """第一次参加 MASS 的时间：MASS 出勤记录（拆卡券表里每场一行）里最早那条。"""
        try:
            row = self.db.execute("SELECT MIN(at) FROM cp_tickets WHERE member=? AND ref LIKE 'mass-%'", (str(member),)).fetchone()
        except sqlite3.OperationalError:
            return None
        return row[0] if row and row[0] else None

    def video_candidates(self, category, since):
        """最近在这个位置活动过的人：MASS 名单里报的这个岗位，或申请过这个位置的补装。"""
        out = set()
        try:
            for member, data in self.db.execute("SELECT member,data FROM cp_tickets WHERE ref LIKE 'mass-%' AND at>=?", (since,)):
                try:
                    if json.loads(data or '{}').get('role') == category:
                        out.add(str(member))
                except ValueError:
                    pass
        except sqlite3.OperationalError:
            pass
        for member, data in self.db.execute('SELECT member,data FROM gear_claims WHERE created>=?', (since,)):
            try:
                if json.loads(data).get('category') == category:
                    out.add(str(member))
            except ValueError:
                pass
        return out

    async def video_reminders(self, now=None):
        """补装视频到期前私信提醒（KOOK 私信；没绑定 KOOK 的跳过，发不出去也只记一次，不重复打扰）。"""
        from khl import api
        due = self.videos.due_reminders(self.video_candidates, now)
        for member, category, until, source in due[:40]:
            kook = dict(self.e.accounts.user_ids(member)).get('kook')
            if kook:
                try:
                    await asyncio.wait_for(self.e.send(api.DirectMessage.create(type=1, target_id=str(kook), content=self.videos.reminder_text(category, until, source))), 25)
                except Exception:
                    pass
                await asyncio.sleep(0.3)
            self.videos.mark_reminded(member, category, until, now)
        return len(due[:40])


    # MASS 打完大家同时开补装页，每人都要向官方查一次死亡记录，排队等到十几秒。
    # 开场后 45 分钟到 4 小时内，每 2 分钟（与 fresh() 的缓存周期一致）把报名这场的人挨个查一遍放进缓存；一次只查 1 个人，不和成员抢请求。
    PREFETCH_FROM, PREFETCH_TO = 45 * 60, 4 * 3600

    def mass_signups(self, now=None):
        """正在“打完补装”时段里的 MASS 报名者：[(名字, 成员编号)]。"""
        import limited_cards
        now = time.time() if now is None else now
        raw = limited_cards.mass_raw(self.db)
        if not raw:
            return []
        try:
            acts = (json.loads(raw).get('activities') or {}).values()
        except ValueError:
            return []
        names = set()
        for a in acts:
            try:
                start = datetime.strptime(str(a.get('start', ''))[:16], '%Y-%m-%dT%H:%M').replace(tzinfo=BJ).timestamp()
            except ValueError:
                continue
            if not start + self.PREFETCH_FROM <= now <= start + self.PREFETCH_TO:
                continue
            st = a.get('state') or {}
            for v in (st.get('rowEdits') or {}).values():
                if isinstance(v, str) and v.strip():
                    names.add(v.strip().casefold())
            for v in (st.get('rowPick') or {}).values():
                if isinstance(v, dict) and v.get('name'):
                    names.add(str(v['name']).strip().casefold())
        if not names:
            return []
        out = []
        for mid, name in self.db.execute('SELECT id,name FROM roster'):
            if str(name).strip().casefold() in names and re.fullmatch(r'[A-Za-z0-9_-]{16,40}', str(mid)):
                out.append((name, str(mid)))
        return out

    def prefetch_tick(self, now=None):
        """由每分钟的后台循环调用：到了新的 2 分钟周期、上一轮已跑完，就在后台开一轮（不等它）。"""
        now = time.time() if now is None else now
        bucket = int(now // 120)
        task = getattr(self, '_prefetch_task', None)
        if getattr(self, '_prefetch_bucket', None) == bucket or (task and not task.done()):
            return None
        source = self.e.source
        if getattr(source, 'blocked_until', 0) > time.monotonic() or getattr(source, 'slow_until', 0) > time.monotonic():
            return None
        people = self.mass_signups(now)
        if not people:
            return None
        self._prefetch_bucket = bucket
        self._prefetch_task = asyncio.get_running_loop().create_task(self._prefetch(people))
        return self._prefetch_task

    async def _prefetch(self, people):
        done = 0
        for name, mid in people:
            source = self.e.source
            if getattr(source, 'blocked_until', 0) > time.monotonic():
                break
            try:
                await self.deaths(name, mid)
                done += 1
            except asyncio.CancelledError:
                raise
            except Exception:
                pass
        return done

    async def close(self):
        task = getattr(self, '_prefetch_task', None)
        if task and not task.done():
            task.cancel()
        if self.http is not None:
            await self.http.close()

    # ---- 基础 ----
    def team(self):
        try:
            return self.team_provider() if self.team_provider else None
        except Exception:
            return None

    def guild(self):
        return self.e.duties.guild()

    def member_of(self, user):
        return self.e.duties.member_of(user)

    @staticmethod
    def claim_category(data):
        if data.get('category') in CATEGORY_LABEL:
            return data['category']
        main = next((r['type'] for r in data.get('items', []) if r.get('slot') == 'MainHand'), None)
        return category_of(data.get('role'), main)

    # ---- 补装起算时间（拦截）----
    def cutoff(self):
        """这个时间之前的死亡不会出现在 /补装 里，也不能申请；0 = 不拦截。"""
        row = self.db.execute("SELECT value FROM gear_settings WHERE key='cutoff'").fetchone()
        try:
            return float(row[0]) if row else DEFAULT_CUTOFF
        except ValueError:
            return DEFAULT_CUTOFF

    def set_cutoff(self, value):
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO gear_settings VALUES('cutoff',?)", (str(float(value or 0)),))

    def cutoff_text(self):
        value = self.cutoff()
        return '不限制' if value <= 0 else datetime.fromtimestamp(value, BJ).strftime('%Y-%m-%d %H:%M') + '（北京时间）'

    @staticmethod
    def parse_cutoff(text):
        """'2026-11-20'、'11-20'、'2026-11-20 20:00'、'11-20 20:00'（北京时间）-> 时间戳；认不出抛 ValueError。"""
        text = str(text or '').strip().replace('/', '-')
        for pattern in ('%Y-%m-%d %H:%M', '%Y-%m-%d', '%m-%d %H:%M', '%m-%d'):
            try:
                parsed = datetime.strptime(text, pattern)
            except ValueError:
                continue
            if '%Y' not in pattern:
                parsed = parsed.replace(year=datetime.now(BJ).year)
            return parsed.replace(tzinfo=BJ).timestamp()
        raise ValueError('日期格式不对，例如：/补装起算 2026-11-20 或 /补装起算 11-20 20:00（北京时间）。')

    def search(self, query, limit=60):
        """后台按游戏 ID 查补装记录：名字包含关键字（不分大小写）或成员号完全相同；不管状态和日期，按提交时间从新到旧，最多 limit 条。"""
        q = str(query or '').strip()
        if not q:
            return []
        like = '%' + q.lower().replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_') + '%'
        return self.claims(where=("(lower(name) LIKE ? ESCAPE '\\' OR member=?)", (like, q)), limit=max(1, min(int(limit), 200)))

    def names(self, query, limit=10):
        """搜索框联想：提交过补装的游戏 ID 里包含关键字的（不分大小写），开头匹配的排前面，其次最近提交的；返回名字和条数。"""
        q = str(query or '').strip().lower()
        if not q:
            return []
        like = '%' + q.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_') + '%'
        rows = self.db.execute("SELECT name,COUNT(*),MAX(created) FROM gear_claims WHERE lower(name) LIKE ? ESCAPE '\\' GROUP BY name", (like,)).fetchall()
        rows.sort(key=lambda r: (not str(r[0]).lower().startswith(q), -(r[2] or 0)))
        return [{'name': r[0], 'count': r[1]} for r in rows[:max(1, min(int(limit), 30))]]

    def claims(self, done_days=None, where=None, limit=None):
        """所有补装申请；done_days 不为空时，已封存的只保留最近几天（后台默认只读最近 14 天，省得越来越大）。"""
        sql, args = 'SELECT id,event,member,name,guild,channel,data,status,note,operator,created,reviewed,done,done_by FROM gear_claims', ()
        if where:
            sql, args = sql + ' WHERE ' + where[0], tuple(where[1])
        sql += ' ORDER BY created DESC' + (' LIMIT %d' % int(limit) if limit else '')
        rows = self.db.execute(sql, args).fetchall()
        manual = self.manual_prices()
        market = {k: v for k, v in self.db.execute('SELECT type,price FROM item_prices WHERE price>0')}
        out = []
        for r in rows:
            if done_days and r[7] == 'done' and (r[12] or 0) < time.time() - done_days * 86400:
                continue
            data = json.loads(r[6])
            data['category'] = self.claim_category(data)
            if r[7] in ('pending', 'approved'):      # 还没存下估价的件：给后台一个参考价（手动价优先，其次本机行情缓存），折 coin 时自动填；不写库
                for i in data.get('items', []):
                    if not i.get('price') and i.get('type'):
                        hint = manual.get(i['type']) or market.get(i['type'])
                        if hint:
                            i['price_hint'] = hint
            out.append(dict(id=r[0], event=r[1], member=r[2], name=r[3], guild=r[4], channel=r[5], data=data, status=r[7], note=r[8] or '', operator=r[9] or '', created=r[10], reviewed=r[11], done=r[12], done_by=r[13] or ''))
        return out

    def channel_map(self, guild):
        return {r[0]: r[1] for r in self.db.execute('SELECT category,channel FROM gear_channels WHERE guild=?', (str(guild),))}

    def channel_category(self, guild, channel):
        """这个频道是哪个补装频道；这个服务器还没绑定任何补装频道时返回 None（不限制）。"""
        return next((c for c, ch in self.channel_map(guild).items() if str(ch) == str(channel)), None)

    async def channel_name(self, channel):
        cached = self.channel_names.get(str(channel))
        if cached and time.time() - cached[0] < 600:
            return cached[1]
        try:
            info = await self.e.send(api.Channel.view(target_id=str(channel)))
            name = str((info or {}).get('name') or '')
        except Exception as error:
            print('补装读不到频道名称，只能按武器位置归类：' + type(error).__name__, flush=True)
            return ''
        self.channel_names[str(channel)] = (time.time(), name)
        return name

    async def classify_channel(self, guild, channel):
        """成员在哪个补装频道提交，就归到哪个位置：先看管理员用 /补装频道 绑定的，没绑定再看频道名称（含“坦克”等词），都认不出返回 None（那时按死者主手武器的位置归类）。
        返回 (位置或 None, 依据 bound/name/weapon, 频道名称)，依据和频道名称会存进申请里，管理员能看到为什么归到这个位置。"""
        name = await self.channel_name(channel)
        bound = self.channel_category(guild, channel)
        if bound:
            return bound, 'bound', name
        named = category_from_name(name)
        if named:
            return named, 'name', name
        return None, 'weapon', name

    async def category_for_channel(self, guild, channel):
        return (await self.classify_channel(guild, channel))[0]

    async def channel_text(self, channel):
        """给人看的频道名：优先用名称（纯文字回复里 KOOK 的频道提及标记会显示成一串乱码，所以不用 (chn)）。"""
        name = await self.channel_name(channel)
        return '#' + name if name else '频道 ' + str(channel)

    def mention(self, channel):
        return '<#%s>' % channel if getattr(self.e, 'platform', 'kook') == 'discord' else '(chn)%s(chn)' % channel

    def event_state(self):
        return {r[0]: r[1] for r in self.db.execute('SELECT event,status FROM gear_claims')}

    # ---- 读取死亡记录 ----
    @staticmethod
    def fresh():
        """官方同一地址会给旧缓存（新死亡要很久才出现），带一个每 2 分钟变一次的参数；同一个 2 分钟内的重复刷新走本机缓存，不多占官方请求（2026-12-21 从 20 秒放宽到 2 分钟：MASS 后几十人同时刷补装页）。"""
        return {'_': int(time.time() // 120)}

    async def deaths(self, name, player_id=None):
        """读取死亡记录。名册里的成员编号就是游戏角色编号，优先直接用它查（同名角色、大小写、重名都不会认错）；编号查不到再按名字搜索。"""
        events = None
        if player_id and re.fullmatch(r'[A-Za-z0-9_-]{16,40}', str(player_id)):
            found = {'Id': str(player_id), 'Name': name}
            try:
                events = await self.e.source.get('/players/%s/deaths' % found['Id'], self.fresh(), ttl=120)
            except AlbionError:
                events = None
        if events is None:
            found = await self.e.source.resolve(name, 'players')
            events = await self.e.source.get('/players/%s/deaths' % found['Id'], self.fresh(), ttl=120)
        if not isinstance(events, list):
            raise ValueError('死亡记录暂时读取失败，请稍后再试。')
        out = []
        for event in events[:10]:
            victim = event.get('Victim') or {}
            if str(victim.get('Id')) != str(found['Id']):
                continue
            killer = event.get('Killer') or {}
            when, stamp = bj(event.get('TimeStamp'))
            main = (victim.get('Equipment') or {}).get('MainHand') or {}
            role = role_of(main.get('Type'), self.team())
            detail = dict(killer_ip=int(killer.get('AverageItemPower') or 0), killer_items=rows_all(killer.get('Equipment')), victim_items=rows_all(victim.get('Equipment')),
                          inventory=inventory_rows(victim.get('Inventory')), area=str(event.get('KillArea') or ''), battle=str(event.get('BattleId') or ''),
                          fame=int(event.get('TotalVictimKillFame') or 0), participants=int(event.get('numberOfParticipants') or 0))
            out.append(dict(event=str(event.get('EventId')), when=when, stamp=stamp, killer=killer.get('Name') or '未知', killer_guild=killer.get('GuildName') or '',
                            ip=int(victim.get('AverageItemPower') or 0), role=role, category=category_of(role, main.get('Type')), items=build_items(victim.get('Equipment'), role), detail=detail))
        return found, out

    # ---- 缩略图 ----
    async def kook_image(self, item_type):
        """把官方图标传到 KOOK 并缓存，卡片里用 KOOK 自己的图片地址；任何一步失败都返回 None（调用方再退回外链）。"""
        row = self.db.execute('SELECT url FROM gear_assets WHERE type=?', (item_type,)).fetchone()
        if row:
            return row[0]
        try:
            if self.http is None:
                self.http = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15))
            async with self.http.get('https://render.albiononline.com/v1/item/%s.png?size=64' % item_type) as response:
                if response.status != 200:
                    return None
                data = await response.read()
            if not data or len(data) > 300000:
                return None
            upload = io.BytesIO(data)
            upload.name = 'item.png'      # 带上文件名，KOOK 才认得是图片
            reply = await self.e.send(api.Asset.create(file=upload))
            url = str((reply or {}).get('url') or '')
            if not url.startswith('http'):
                return None
            with self.db:
                self.db.execute('INSERT OR REPLACE INTO gear_assets VALUES(?,?,?)', (item_type, url, time.time()))
            return url
        except Exception:
            return None

    async def icon(self, item_type):
        """装备图标 32×32 RGBA：内存→磁盘→官方接口（解码后缩小一半再存），失败返回 None。"""
        if item_type in self.icons:
            return self.icons[item_type]
        row = self.db.execute('SELECT rgba FROM gear_icons WHERE type=?', (item_type,)).fetchone()
        if row and len(row[0]) == 32 * 32 * 4:
            self.icons[item_type] = (32, 32, bytes(row[0]))
            return self.icons[item_type]
        try:
            if self.http is None:
                self.http = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15))
            async with self.http.get('https://render.albiononline.com/v1/item/%s.png?size=64' % item_type) as response:
                if response.status != 200:
                    return None
                data = await response.read()
            width, height, rgba = gear_image.decode_png(data)
            small = gear_image.half_size(width, height, rgba)
            if small[:2] != (32, 32):
                return None
            self.icons[item_type] = small
            with self.db:
                self.db.execute('INSERT OR REPLACE INTO gear_icons VALUES(?,?)', (item_type, small[2]))
            return small
        except Exception:
            return None

    async def death_strip(self, entry):
        """击杀者和死者各 10 个位置装备拼成的一张扁图，传到 KOOK 后返回图片地址；缓存按装备内容算，同样的装备不会重复传。"""
        detail = entry.get('detail') or {}
        killer = {r['slot']: r for r in detail.get('killer_items', [])}
        victim = {r['slot']: r for r in detail.get('victim_items', [])}
        marks = sorted(r['slot'] for r in entry['items'])
        key = 'strip:' + hashlib.sha1(json.dumps([sorted((s, r['type'], r['count']) for s, r in killer.items()), sorted((s, r['type'], r['count']) for s, r in victim.items()), marks]).encode()).hexdigest()
        row = self.db.execute('SELECT url FROM gear_assets WHERE type=?', (key,)).fetchone()
        if row:
            return row[0]
        types = {r['type'] for r in list(killer.values()) + list(victim.values())}
        gate = asyncio.Semaphore(6)

        async def one(item_type):
            async with gate:
                return item_type, await self.icon(item_type)
        icons = dict(await asyncio.gather(*[one(t) for t in types]))
        if not types or any(v is None for v in icons.values()):
            return None      # 有图标没拿到：不拼残缺的图，也不缓存，下次再试
        png = gear_image.compose(killer, victim, set(marks), icons)
        upload = io.BytesIO(png)
        upload.name = 'strip.png'
        reply = await self.e.send(api.Asset.create(file=upload))
        url = str((reply or {}).get('url') or '')
        if not url.startswith('http'):
            return None
        with self.db:
            self.db.execute('INSERT OR REPLACE INTO gear_assets VALUES(?,?,?)', (key, url, time.time()))
        return url

    async def thumbs(self, entries):
        """给这一页的每次死亡准备缩略图：KOOK 先拼“击杀详情”扁图（最多等 14 秒，拼不完的先用单件图标，后台继续拼好供下次用）；Discord 只放主手一张。"""
        platform = getattr(self.e, 'platform', 'kook')
        gate = asyncio.Semaphore(4)

        async def one(row):
            if platform != 'kook':
                return thumbnail(row['type'], row['quality'])
            async with gate:
                return (await self.kook_image(row['type'])) or thumbnail(row['type'], row['quality'])
        tasks = {}
        if platform == 'kook':
            for entry in entries:
                entry['strip'] = None
                task = asyncio.ensure_future(self.death_strip(entry))
                tasks[task] = entry
                self.background.add(task)
                task.add_done_callback(self.background.discard)
            if tasks:
                done, _ = await asyncio.wait(list(tasks), timeout=14)
                for task in done:
                    if not task.cancelled() and task.exception() is None:
                        tasks[task]['strip'] = task.result()
        for entry in entries:
            if entry.get('strip'):
                entry['thumbs'] = []
                continue
            rows = entry['items'][:9] if platform == 'kook' else entry['items'][:1]
            try:
                entry['thumbs'] = [u for u in await asyncio.wait_for(asyncio.gather(*[one(r) for r in rows]), 30) if u]
            except Exception:
                entry['thumbs'] = [thumbnail(r['type'], r['quality']) for r in rows]

    # ---- 选择卡片（手机上一屏至少看到 3 次死亡：一行文字 + 右边小按钮 + 一张扁图）----
    def card(self, name, entries, states, page, want, buttons, label='', older=0, cutoff_note=''):
        modules = [{'type': 'header', 'text': {'type': 'plain-text', 'content': '补装 · ' + name + ((' · ' + label) if label else '')}}]
        for entry in entries[page * PAGE:(page + 1) * PAGE]:
            head = '%s · %s%s · %d · %s' % (entry['when'], entry['killer'], ('（' + entry['killer_guild'] + '）') if entry['killer_guild'] else '', entry['ip'], ROLE_LABEL.get(entry['role'], '未识别'))
            if not entry.get('strip'):
                head += '\n' + ' | '.join('%s %s %s' % (r['label'], tier_text(r), r['name']) for r in entry['items'])
            section = {'type': 'section', 'text': {'type': 'plain-text', 'content': head}}
            state = states.get(entry['event'])
            if state and state != 'rejected':
                section['text']['content'] += ' · ' + STATUS.get(state, state)
            elif entry['items']:
                section.update(mode='right', accessory=buttons('补装', 'apply:' + entry['event']))
            modules.append(section)
            if entry.get('strip'):
                modules.append({'type': 'container', 'elements': [{'type': 'image', 'src': entry['strip']}]})
            elif entry.get('thumbs'):
                modules.append({'type': 'image-group', 'elements': [{'type': 'image', 'src': url} for url in entry['thumbs']]})
        if not entries:
            modules.append({'type': 'section', 'text': {'type': 'plain-text', 'content': '官方接口里暂时没有你的死亡记录。刚死的要等约 6~7 分钟才会出现，请稍后再发 /补装；也可能被接口漏记，漏记的请联系管理员。'}})
        actions = []
        if page:
            actions.append(buttons('上一页', 'page:%d:%d' % (page - 1, want)))
        if (page + 1) * PAGE < len(entries):
            actions.append(buttons('下一页', 'page:%d:%d' % (page + 1, want)))
        if want:
            actions.append(buttons('提交最近 %d 条' % want, 'last:%d' % want))
        if actions:
            modules.append({'type': 'action-group', 'elements': actions})
        note = '图：左击杀者、右死者，红框是补装范围' + ('；提交的会归到 ' + label.replace(' 频道', '') if label else '') + cutoff_note + ' · 刚死的记录官方接口要约 6~7 分钟才会出现 · 接口最近 10 条' + ('，另有 %d 条超过 %d 天没有列出' % (older, WINDOW // 86400) if older else '') + ' · 管理员在后台核验，装备自行发放'
        modules.append({'type': 'context', 'elements': [{'type': 'plain-text', 'content': note}]})
        return json.dumps([{'type': 'card', 'theme': 'primary', 'size': 'lg', 'modules': modules}], ensure_ascii=False)

    async def picker(self, user, guild, channel, page=0, want=0):
        if not self.guild() or str(guild) != self.guild():
            raise ValueError('请在本公会服务器申请。')
        bound = self.member_of(user)
        if len(bound) != 1:
            raise ValueError('请先 /绑定 游戏角色名，并等待审批通过。')
        member, name = bound[0]
        mapped = self.channel_map(guild)
        category = await self.category_for_channel(guild, channel)
        if mapped and category is None:
            where = [(c, await self.channel_text(ch)) for c, ch in sorted(mapped.items(), key=lambda kv: [k for k, _ in CATEGORIES].index(kv[0]))]
            raise ValueError('这个频道不是补装频道，请到对应的补装频道提交：' + '　'.join('%s → %s' % (CATEGORY_LABEL[c], text) for c, text in where))
        _, entries = await self.deaths(name, member)
        now = time.time()
        cutoff = self.cutoff()
        before = len([e for e in entries if e['stamp'] < cutoff]) if cutoff > 0 else 0
        entries = [e for e in entries if e['stamp'] >= cutoff]      # 补装起算时间之前的死亡：不推送
        cutoff_note = ('；只列 %s 之后的死亡' % self.cutoff_text() + ('（此前还有 %d 条不在补装范围）' % before if before else '')) if cutoff > 0 else ''
        total = len(entries)
        entries = [e for e in entries if now - e['stamp'] <= WINDOW]
        older = total - len(entries)
        page = max(0, min(page, max(0, (len(entries) - 1) // PAGE)))
        tokens = []

        def buttons(label, action):
            token = secrets.token_hex(16)
            tokens.append((token, user, member, guild, channel, '', action, now + 1800))
            return {'type': 'button', 'theme': 'primary', 'click': 'return-val', 'value': 'jmgear:' + token, 'text': {'type': 'plain-text', 'content': label}}

        await self.thumbs(entries[page * PAGE:(page + 1) * PAGE])
        states = self.event_state()
        label = (CATEGORY_LABEL[category] + ' 频道') if category else ''
        try:      # 先带缩略图发；平台不接受图片就退回纯文字，功能不受影响
            content = self.card(name, entries, states, page, want, buttons, label, older, cutoff_note)
            response = await self.e.send(api.Message.create(type=10, target_id=channel, temp_target_id=user, content=content))
        except Exception:
            tokens.clear()
            for entry in entries:
                entry['thumbs'] = []
            content = self.card(name, entries, states, page, want, buttons, label, older, cutoff_note)
            response = await self.e.send(api.Message.create(type=10, target_id=channel, temp_target_id=user, content=content))
        message = str((response or {}).get('msg_id') or '')
        with self.db:
            self.db.execute('DELETE FROM gear_picker WHERE expires<?', (now,))
            self.db.executemany('INSERT INTO gear_picker VALUES(?,?,?,?,?,?,?,?)', [r[:5] + (message,) + r[6:] for r in tokens])

    # ---- 提交 ----
    async def request(self, event_ids, user, guild, channel):
        if not self.guild() or str(guild) != self.guild():
            raise ValueError('请在本公会服务器申请。')
        bound = self.member_of(user)
        if len(bound) != 1:
            raise ValueError('请先 /绑定 游戏角色名，并等待审批通过。')
        member, name = bound[0]
        _, entries = await self.deaths(name, member)
        by_id = {e['event']: e for e in entries}
        now = time.time()
        category, via, channel_label = await self.classify_channel(guild, channel)
        cutoff = self.cutoff()
        made, existing, missing = 0, 0, 0
        with self.db:
            for event_id in event_ids:
                entry = by_id.get(str(event_id))
                if not entry or now - entry['stamp'] > WINDOW or entry['stamp'] < cutoff or not entry['items']:
                    missing += 1
                    continue
                old = self.db.execute('SELECT id,status FROM gear_claims WHERE event=?', (entry['event'],)).fetchone()
                if old and old[1] != 'rejected':
                    existing += 1
                    continue
                data = json.dumps(dict(event=entry['event'], when=entry['when'], stamp=entry['stamp'], killer=entry['killer'], killer_guild=entry['killer_guild'],
                                       ip=entry['ip'], role=entry['role'], category=category or entry['category'], items=self.items_for(entry, category or entry['category']), detail=entry['detail'],
                                       channel=str(channel), channel_name=channel_label, via=via if category else 'weapon'), ensure_ascii=False)
                configured = self.db.execute('SELECT channel FROM approval_channels WHERE guild=?', (guild,)).fetchone()
                if old:
                    self.db.execute("UPDATE gear_claims SET member=?,name=?,guild=?,channel=?,data=?,status='pending',note='',operator='',created=?,reviewed=NULL,done=NULL,done_by=NULL WHERE id=?",
                                    (member, name, guild, configured[0] if configured else channel, data, now, old[0]))
                else:
                    self.db.execute("INSERT INTO gear_claims(id,event,member,name,guild,channel,data,status,note,operator,created,reviewed) VALUES(?,?,?,?,?,?,?,'pending','','',?,NULL)",
                                    ('G' + secrets.token_hex(4).upper(), entry['event'], member, name, guild, configured[0] if configured else channel, data, now))
                made += 1
        return dict(made=made, existing=existing, missing=missing)

    # ---- 补装标准：超过标准的装备降到标准补（后台设置，默认关闭）----
    def standard(self):
        on = self.db.execute("SELECT value FROM gear_settings WHERE key='standard_on'").fetchone()
        caps = {}
        for category, slot, tier, ench in self.db.execute('SELECT category,slot,tier,ench FROM gear_standard'):
            caps.setdefault(category, {})[slot] = dict(tier=tier, ench=ench, grade=tier + ench)
        return dict(enabled=bool(on and on[0] == '1'), caps=caps, categories=[dict(id=k, name=v) for k, v in CATEGORIES], slots=[dict(id=s, name=n) for s, n in list(CROSS) + [CAPE]])

    def caps_for(self, category):
        """这个位置当前生效的每部位上限 {slot: {tier, ench}}；标准没启用或没设就是空。"""
        state = self.standard()
        return state['caps'].get(category, {}) if state['enabled'] else {}

    def items_for(self, entry, category):
        return items_for_category(entry, category, self.caps_for(category))

    def set_standard(self, enabled, caps, operator):
        if not str(operator or '').strip():
            raise ValueError('请填写经办人。')
        clean = []
        for category, slots in (caps or {}).items():
            if category not in CATEGORY_LABEL:
                raise ValueError('位置不正确。')
            for slot, cap in (slots or {}).items():
                if slot not in STANDARD_SLOTS:
                    raise ValueError('部位不正确。')
                if not cap:
                    continue
                try:
                    if cap.get('grade') is not None:      # 直接给等级(品阶+附魔)：4~12，内部拆成 品阶/附魔 存
                        grade = int(cap['grade'])
                        tier, ench = min(8, grade), max(0, grade - 8)
                    else:
                        tier, ench = int(cap.get('tier')), int(cap.get('ench'))
                except (TypeError, ValueError, AttributeError):
                    raise ValueError('等级不正确。')
                if not 4 <= tier <= 8 or not 0 <= ench <= 4:
                    raise ValueError('等级应为 4~12（T4.0 = 4，T8.4 = 12）。')
                clean.append((category, slot, tier, ench))
        with self.db:
            self.db.execute('DELETE FROM gear_standard')
            self.db.executemany('INSERT INTO gear_standard VALUES(?,?,?,?)', clean)
            self.db.execute("INSERT OR REPLACE INTO gear_settings VALUES('standard_on',?)", ('1' if enabled else '0',))
        return dict(updated=self.reapply_standard())

    def reapply_standard(self):
        """标准改了以后，还没核验的死亡申请按新标准重算清单（已核验/已封存的不动，因为管理员可能已经按旧清单备了装备）。"""
        changed = 0
        with self.db:
            for claim_id, raw in self.db.execute("SELECT id,data FROM gear_claims WHERE status='pending'").fetchall():
                data = json.loads(raw)
                if data.get('via') == 'siphon' or not (data.get('detail') or {}).get('victim_items'):
                    continue
                items = self.items_for(data, self.claim_category(data))
                if items != data.get('items'):
                    data['items'] = items
                    data.pop('priced_at', None)
                    self.db.execute('UPDATE gear_claims SET data=? WHERE id=?', (json.dumps(data, ensure_ascii=False), claim_id))
                    changed += 1
        return changed

    # ---- 成员网站：补装板块（身份只取自登录会话）----
    async def member_board(self, member, name):
        """最近死亡 + 击杀详情 + 每次死亡的申请状态，给成员网站的补装板块。"""
        _, entries = await self.deaths(name, member)
        now, cutoff = time.time(), self.cutoff()
        claims = {r[0]: r[1:] for r in self.db.execute('SELECT event,id,status,note,created,data,operator FROM gear_claims WHERE member=?', (str(member),))}
        out = []
        for e in entries:
            claim = claims.get(e['event'])
            if claim:
                state, note, cat = claim[1], claim[2] or '', self.claim_category(json.loads(claim[4]))
            else:
                state, note, cat = '', '', ''
            expired = now - e['stamp'] > WINDOW or e['stamp'] < cutoff or not e['items']
            out.append(dict(event=e['event'], when=e['when'], stamp=e['stamp'], killer=e['killer'], killer_guild=e['killer_guild'], ip=e['ip'], role=e['role'],
                            category=e['category'], items=e['items'], detail=e['detail'], claim=claim[0] if claim else '', state=state, note=note, claimed_category=cat, withdrawn=bool(claim and claim[5] == WITHDRAWN),
                            can_claim=(not expired) and (not claim or state == 'rejected')))
        history = []
        for r in self.db.execute('SELECT id,event,status,note,created,data,operator FROM gear_claims WHERE member=? ORDER BY created DESC LIMIT 30', (str(member),)):
            data = json.loads(r[5])
            history.append(dict(id=r[0], event=r[1], withdrawn=r[6] == WITHDRAWN, kind='siphon' if data.get('via') == 'siphon' else 'raffle' if data.get('via') == 'raffle' else 'death', status=r[2], note=r[3] or '', created=r[4], when=data.get('when', ''), category=self.claim_category(data),
                                items=[dict(label=i['label'], tier=i['tier'], ench=i['ench'], name=i['name']) for i in data.get('items', [])]))
        std = self.standard()
        video = self.videos.member_view(member)
        return dict(notice=self.notice.summary(), video=dict(positions=video['positions'], days=video['days'], grace_hours=video['grace_hours'], temp_days=video['temp_days'], newbie_days=video['newbie_days'], bomb_exempt=video['bomb_exempt']), standard=dict(enabled=std['enabled'], caps=std['caps']), deaths=out, history=history, categories=[dict(id=k, name=v) for k, v in CATEGORIES], cutoff=cutoff, window_days=WINDOW // 86400,
                    status={k: v for k, v in STATUS.items()})

    def member_withdraw(self, member, claim_id):
        """成员撤回自己还没核验的补装申请。撤回后这次死亡/这张截图可以重新申请。"""
        with self.db:
            row = self.db.execute('SELECT status,member FROM gear_claims WHERE id=?', (str(claim_id),)).fetchone()
            if not row or str(row[1]) != str(member):
                raise ValueError('找不到这条补装申请。')
            if row[0] != 'pending':
                raise ValueError('管理员已经处理过这条申请，不能撤回了；有问题请联系管理员。')
            self.db.execute('UPDATE gear_claims SET status=?,note=?,operator=?,reviewed=? WHERE id=?', ('rejected', WITHDRAWN, WITHDRAWN, time.time(), str(claim_id)))
        return dict(id=str(claim_id), status='rejected', withdrawn=True)

    async def member_request(self, member, name, event_id, category):
        if category not in CATEGORY_LABEL:
            raise ValueError('请选择补装位置。')
        guild = self.guild()
        if not guild:
            raise ValueError('补装尚未配置公会。')
        _, entries = await self.deaths(name, member)
        entry = next((e for e in entries if e['event'] == str(event_id)), None)
        now = time.time()
        if not entry or now - entry['stamp'] > WINDOW or entry['stamp'] < self.cutoff() or not entry['items']:
            raise ValueError('这次死亡不能申请补装（超过 7 天、早于起算时间或没有可补装备）。')
        self.videos.check(member, category, entry['stamp'])
        with self.db:
            old = self.db.execute('SELECT id,status FROM gear_claims WHERE event=?', (entry['event'],)).fetchone()
            if old and old[1] != 'rejected':
                raise ValueError('这次死亡已经申请过了。')
            data = json.dumps(dict(event=entry['event'], when=entry['when'], stamp=entry['stamp'], killer=entry['killer'], killer_guild=entry['killer_guild'],
                                   ip=entry['ip'], role=entry['role'], category=category, items=self.items_for(entry, category), detail=entry['detail'],
                                   channel='', channel_name='成员网站', via='web'), ensure_ascii=False)
            configured = self.db.execute('SELECT channel FROM approval_channels WHERE guild=?', (guild,)).fetchone()
            channel = configured[0] if configured else ''
            if old:
                self.db.execute("UPDATE gear_claims SET member=?,name=?,guild=?,channel=?,data=?,status='pending',note='',operator='',created=?,reviewed=NULL,done=NULL,done_by=NULL WHERE id=?",
                                (str(member), name, guild, channel, data, now, old[0]))
                claim_id = old[0]
            else:
                claim_id = 'G' + secrets.token_hex(4).upper()
                self.db.execute("INSERT INTO gear_claims(id,event,member,name,guild,channel,data,status,note,operator,created,reviewed) VALUES(?,?,?,?,?,?,?,'pending','','',?,NULL)",
                                (claim_id, entry['event'], str(member), name, guild, channel, data, now))
        return dict(id=claim_id, status='pending')

    # ---- 虹吸碎装：成员上传截图 + 按装备库选出碎掉的装备（1 张截图每个位置最多 1 件）----
    SIPHON_SLOTS = {'MainHand': ('MAIN_', '2H_'), 'OffHand': ('OFF_',), 'Head': ('HEAD_',), 'Armor': ('ARMOR_',), 'Shoes': ('SHOES_',)}
    MAX_SHOT = 900 * 1024
    MAX_OPEN_SIPHON = 30

    @staticmethod
    def image_kind(raw):
        if raw[:3] == b'\xff\xd8\xff':
            return 'image/jpeg'
        if raw[:8] == b'\x89PNG\r\n\x1a\n':
            return 'image/png'
        if raw[:4] == b'RIFF' and raw[8:12] == b'WEBP':
            return 'image/webp'
        return None

    def member_siphon(self, member, name, category, image, items):
        import base64
        if category not in CATEGORY_LABEL:
            raise ValueError('请选择补装位置。')
        guild = self.guild()
        if not guild:
            raise ValueError('补装尚未配置公会。')
        text = str(image or '')
        if ',' in text[:80]:
            text = text.split(',', 1)[1]
        try:
            raw = base64.b64decode(text, validate=True)
        except Exception:
            raise ValueError('截图格式不正确。')
        if not raw or len(raw) > self.MAX_SHOT:
            raise ValueError('截图太大（服务器收到的超过 900KB）。请刷新页面后重新选图；如果还是这样，请先截取游戏里的装备界面再上传。')
        mime = self.image_kind(raw)
        if not mime:
            raise ValueError('只支持 JPG、PNG、WebP 截图。')
        if not isinstance(items, list) or not items:
            raise ValueError('请至少选择 1 件碎掉的装备。')
        rows, seen = [], set()
        for entry in items:
            if not isinstance(entry, dict):
                raise ValueError('装备选择格式不正确。')
            slot, base = str(entry.get('slot', '')), str(entry.get('id', ''))
            if slot not in self.SIPHON_SLOTS:
                raise ValueError('装备位置不正确。')
            if slot in seen:
                raise ValueError('1 张截图每个位置只能提交 1 件装备。')
            seen.add(slot)
            if base not in NAMES or not base.startswith(self.SIPHON_SLOTS[slot]):
                raise ValueError('装备和位置对不上，请重新选择。')
            try:
                tier, ench = int(entry.get('tier')), int(entry.get('ench'))
            except (TypeError, ValueError):
                raise ValueError('请选择装等和附魔。')
            if not 4 <= tier <= 8 or not 0 <= ench <= 4:
                raise ValueError('装等或附魔超出范围。')
            label = dict(CROSS)[slot]
            rows.append(item_row(slot, label, {'Type': 'T%d_%s%s' % (tier, base, '@%d' % ench if ench else ''), 'Count': 1, 'Quality': 1}))
        sha = hashlib.sha256(raw).hexdigest()
        now = time.time()
        with self.db:
            if self.db.execute("SELECT COUNT(*) FROM gear_claims WHERE member=? AND event LIKE 'S%' AND status='pending'", (str(member),)).fetchone()[0] >= self.MAX_OPEN_SIPHON:
                raise ValueError('待核验的虹吸碎装申请太多了，请等管理员处理后再提交。')
            if self.db.execute("SELECT COUNT(*) FROM gear_claims WHERE member=? AND event LIKE 'S%' AND created>?", (str(member), now - 86400)).fetchone()[0] >= self.MAX_OPEN_SIPHON * 2:
                raise ValueError('今天提交太多了，请明天再来。')
            if self.db.execute("SELECT 1 FROM gear_shots s JOIN gear_claims c ON c.id=s.claim WHERE s.sha=? AND c.status!='rejected'", (sha,)).fetchone():
                raise ValueError('这张截图已经提交过了。')
            claim_id, shot_id = 'G' + secrets.token_hex(4).upper(), 'P' + secrets.token_hex(8)
            when = datetime.fromtimestamp(now, BJ).strftime('%m-%d %H:%M')
            data = json.dumps(dict(event='S' + claim_id, when=when, stamp=now, killer='', killer_guild='', ip=0, role='unknown', category=category, items=rows,
                                   detail=None, channel='', channel_name='成员网站·虹吸碎装', via='siphon', shot=shot_id), ensure_ascii=False)
            configured = self.db.execute('SELECT channel FROM approval_channels WHERE guild=?', (guild,)).fetchone()
            self.db.execute("INSERT INTO gear_claims(id,event,member,name,guild,channel,data,status,note,operator,created,reviewed) VALUES(?,?,?,?,?,?,?,'pending','','',?,NULL)",
                            (claim_id, 'S' + claim_id, str(member), name, guild, configured[0] if configured else '', data, now))
            self.db.execute('INSERT INTO gear_shots VALUES(?,?,?,?,?,?,?)', (shot_id, claim_id, str(member), sha, mime, raw, now))
        return dict(id=claim_id, status='pending')

    def shot(self, shot_id):
        row = self.db.execute('SELECT mime,data FROM gear_shots WHERE id=?', (str(shot_id),)).fetchone()
        return (row[0], bytes(row[1])) if row else None

    # ---- 装备估价（社区行情，只作参考）：核验时把每件装备当时的价格存进申请，之后统计补装金额不随行情变化 ----
    @staticmethod
    def lower_types(item_type):
        parsed = parse_type(item_type)
        if not parsed:
            return []
        tier, base, ench = parsed
        return ['T%d_%s%s' % (tier, base, '@%d' % e if e else '') for e in range(ench - 1, -1, -1)]

    price_wait_until = 0      # 被限流后，这个时间之前不再发请求
    price_gap = 1.0           # 连续请求之间歇一下

    async def _price_rows(self, url):
        """请求行情接口；失败返回 None(不缓存，下次再查)。"""
        if time.time() < self.price_wait_until:
            return None
        try:
            if self.http is None:
                self.http = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15))
            async with self.http.get(url, headers={'User-Agent': 'guildkit-guild-bot'}) as response:
                if response.status == 429:
                    self.price_wait_until = time.time() + PRICE_BACKOFF
                    print('装备行情接口限流，稍后再查。', flush=True)
                if response.status != 200:
                    return None
                rows = await response.json(content_type=None)
        except Exception:
            return None
        return rows if isinstance(rows, list) else None

    async def _price_batches(self, items, url, store):
        for i in range(0, len(items), 25):
            if i:
                await asyncio.sleep(self.price_gap)
            chunk = items[i:i + 25]
            rows = await self._price_rows(url(chunk))
            if rows is None:
                continue
            by = {}
            for row in rows:
                by.setdefault(row.get('item_id'), []).append(row)
            with self.db:
                for item in chunk:
                    store(item, by.get(item))

    async def prices(self, types):
        """{装备编号: dict(price, est, seen, src)}；price=0 表示查不到。
        取价顺序：当前各城市最低挂单 → 近 28 天成交均价 → 低一级附魔的价格估算(est=True)。"""
        wanted = list(dict.fromkeys(x for item in types for x in [item] + self.lower_types(item)))
        if not wanted:
            return {}
        now = time.time()
        read = lambda: {r[0]: r for r in self.db.execute('SELECT type,price,seen,fetched,source FROM item_prices WHERE type IN (%s)' % ','.join('?' * len(wanted)), wanted)}
        have = read()
        manual = self.manual_prices()
        todo = [x for x in wanted if x not in manual and (x not in have or now - have[x][3] > PRICE_TTL or (have[x][1] <= 0 and have[x][4] != 'none'))]
        missing = []

        def save(item, price, seen, source):
            self.db.execute('INSERT OR REPLACE INTO item_prices(type,price,seen,fetched,source) VALUES(?,?,?,?,?)', (item, price, seen, now, source))

        def current(item, rows):
            price, seen = pick_price(rows, now)
            if price > 0:
                save(item, price, seen, 'sell')
            else:
                missing.append(item)

        def history(item, rows):
            price = average_price(rows)
            save(item, price, None, 'history' if price else 'none')

        await self._price_batches(todo, lambda chunk: PRICE_URL % ','.join(chunk), current)
        if missing:
            since = datetime.fromtimestamp(now - HISTORY_DAYS * 86400, timezone.utc).strftime('%Y-%m-%d')
            await self._price_batches(missing, lambda chunk: HISTORY_URL % (','.join(chunk), since), history)
        have = read()
        manual = self.manual_prices()
        for item in wanted:
            if item in manual:
                have[item] = (item, manual[item], None, now, 'manual')
        out = {}
        for item in dict.fromkeys(types):
            row = have.get(item)
            if row and row[1] > 0:
                out[item] = dict(price=row[1], est=False, seen=row[2], src=row[4] or 'sell')
                continue
            low = next((have[x] for x in self.lower_types(item) if x in have and have[x][1] > 0), None)
            out[item] = dict(price=low[1], est=True, seen=low[2], src=low[4] or 'sell') if low else dict(price=0, est=False, seen=None, src='')
        return out

    # ---- 手动修正单价：导出模板 → 管理员改“手动价” → 上传预览 → 确认生效 ----
    PRICE_SLOTS = (('MAIN_', '主手'), ('2H_', '主手'), ('OFF_', '副手'), ('HEAD_', '头盔'), ('ARMOR_', '衣服'), ('SHOES_', '鞋子'), ('CAPEITEM_', '披风'), ('BAG', '背包'), ('MOUNT_', '坐骑'))
    PRICE_SOURCE = {'sell': '当前挂单', 'history': '28天成交均价', 'none': '查不到', '': '来源未记录'}
    MANUAL_MAX = 10**11      # 单件最多 100000m
    STANDARD_LEVEL = 9                                              # 补装标准：DPS 等级(品阶+附魔)≥9，8.1/7.2/6.3/5.4 都算 T9
    STANDARD_SUPPORT_LEVEL = 8                                      # 坦克、奶妈、辅助 ≥8(8.0/7.1/6.2/5.3/4.4)
    STANDARD_LOW = ('2H_AXE_AVALON', '2H_CLEAVER_HELL')              # 裂域斧、断水剑是 DPS，但也是 T8 起补
    STANDARD_SKIP = ((7, 3), (8, 3))                                 # 7.3、8.3 不补，模板里不列
    STANDARD_CAPE = (4, 3)                                           # 披风只补 4.3

    def in_standard(self, item_type, team=None):
        """这件装备够不够补装标准。等级≥9 都够；等级 8：头/衣/鞋/副手/披风都够(坦克奶妈辅助也穿)，
        主手看组队配置里这把武器放在哪个位置(坦克/奶妈/辅助才够，没进配置的按武器名判断)，裂域斧、断水剑也够。"""
        parsed = parse_type(item_type)
        if not parsed:
            return False
        tier, base, ench = parsed
        level = tier + ench
        if base.startswith('CAPE'):
            return (tier, ench) == self.STANDARD_CAPE and not base.endswith('_BP')
        if (tier, ench) in self.STANDARD_SKIP:
            return False
        if level >= self.STANDARD_LEVEL:
            return True
        if level < self.STANDARD_SUPPORT_LEVEL:
            return False
        if base in self.STANDARD_LOW or not base.startswith(('MAIN_', '2H_')):
            return True
        roles = (team or {}).get('T8_' + base.split('@')[0])
        if roles:
            return any(r in ('tank', 'healer', 'support') for r in roles)
        return role_of(item_type) in ('tank', 'healer', 'support')

    def manual_prices(self):
        return {r[0]: r[1] for r in self.db.execute('SELECT type,price FROM item_price_manual')}

    def _price_meta(self, item_type):
        parsed = parse_type(item_type)
        tier, base, ench = parsed if parsed else (0, str(item_type), 0)
        label = next((l for p, l in self.PRICE_SLOTS if base.startswith(p)), '其他')
        order = next((i for i, (p, _) in enumerate(self.PRICE_SLOTS) if base.startswith(p)), 99)
        return dict(name=NAMES.get(base, base), label=label, grade='%d.%d' % (tier, ench), order=order, tier=tier, ench=ench, base=base)

    def price_table(self, standard_only=False):
        """装备单价：行情缓存里有的 + 只设了手动价的。每行带系统价、来源、手动价。
        standard_only=True 时只列符合补装标准的(见 in_standard)；已设了手动价的照样列出，方便改回。"""
        market = {r[0]: r for r in self.db.execute('SELECT type,price,seen,fetched,source FROM item_prices')}
        manual = {r[0]: r for r in self.db.execute('SELECT type,price,operator,updated FROM item_price_manual')}
        rows = []
        team = self.team() if standard_only else None
        extra = {'T%d_%s@%d' % (self.STANDARD_CAPE[0], k, self.STANDARD_CAPE[1]) for k in NAMES if k.startswith('CAPEITEM_') and not k.endswith('_BP')} if standard_only else set()      # 4.3 披风没查过价的也列出来，方便手填
        for item in set(market) | set(manual) | extra:
            if standard_only and item not in manual and not self.in_standard(item, team):
                continue
            m, h = market.get(item), manual.get(item)
            meta = self._price_meta(item)
            rows.append(dict(type=item, name=meta['name'], label=meta['label'], grade=meta['grade'],
                             market=int(m[1]) if m else 0, source=self.PRICE_SOURCE.get(m[4] if m else '', m[4] if m else '') if m else '没查过',
                             fetched=(m[3] if m else None), manual=(h[1] if h else None), operator=(h[2] if h else ''), updated=(h[3] if h else None),
                             _key=(meta['order'], meta['name'], meta['base'], meta['tier'], meta['ench'])))
        rows.sort(key=lambda r: r.pop('_key'))
        return rows

    def price_template(self):
        """导出 Excel 模板（bytes）。只有“手动价(m)”一列需要改：填数字=用这个价，空着=用行情价。"""
        import openpyxl
        from openpyxl.styles import Alignment, Font, PatternFill
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = '装备单价'
        head = ['装备编号', '装备名称', '部位', '等级', '系统行情价(m)', '行情来源', '行情更新时间', '手动价(m)【改这一列】', '上次手动修改']
        ws.append(head)
        fill = PatternFill('solid', fgColor='FFF2CC')
        m = lambda v: round(v / 1e6, 6) if v else None
        when = lambda ts: datetime.fromtimestamp(ts, BJ).strftime('%Y-%m-%d %H:%M') if ts else ''
        for r in self.price_table(standard_only=True):
            ws.append([r['type'], r['name'], r['label'], r['grade'], m(r['market']), r['source'], when(r['fetched']), m(r['manual']) if r['manual'] else None,
                       ('%s %s' % (r['operator'], when(r['updated']))).strip() if r['manual'] else ''])
        for cell in ws[1]:
            cell.font = Font(bold=True)
            cell.alignment = Alignment(vertical='center', wrap_text=True)
        for row in ws.iter_rows(min_row=1, min_col=8, max_col=8):
            row[0].fill = fill
        for row in ws.iter_rows(min_row=2, min_col=5, max_col=5):
            row[0].number_format = '0.######'
        for row in ws.iter_rows(min_row=2, min_col=8, max_col=8):
            row[0].number_format = '0.######'
        for col, width in zip('ABCDEFGHI', (34, 18, 8, 7, 14, 13, 17, 20, 22)):
            ws.column_dimensions[col].width = width
        ws.freeze_panes = 'C2'
        ws.auto_filter.ref = ws.dimensions
        note = wb.create_sheet('说明')
        for line in ('只列符合补装标准的装备：DPS 等级(品阶+附魔)≥9，比如 8.1、7.2、6.3、5.4；坦克、奶妈、辅助≥8，比如 8.0、7.1、6.2；裂域斧、断水剑也从 8 开始。头盔/衣服/鞋子/副手/披风 8 级的都列出(坦克奶妈辅助也穿)。7.3、8.3 不列。披风只列 4.3(没查过价的也列出来，直接填手动价)。','只改“手动价(m)【改这一列】”这一列（黄色），单位 m，例如 1.25 = 125万。',
                     '填了数字：系统以后都用这个价，行情每 6 小时刷新也不会覆盖。',
                     '空着：用系统行情价。原来有手动价、你把它删空，上传后就恢复成行情价。',
                     '其他列只是参考，改了也不生效；不要改“装备编号”。可以删掉不想动的行，表里没有的装备不受影响。',
                     '可以在最后加新行：填装备编号(如 T8_2H_CLAYMORE@1)和手动价即可。',
                     '上传后先预览改动，确认后才生效；还没补装完成的申请会按新价重算估价，已封存的不改。'):
            note.append([line])
        note.column_dimensions['A'].width = 100
        out = io.BytesIO()
        wb.save(out)
        return out.getvalue()

    @staticmethod
    def _parse_m(value):
        from decimal import Decimal, InvalidOperation
        if value is None or (isinstance(value, str) and not value.strip()):
            return None
        try:
            n = Decimal(str(value).strip().lower().removesuffix('m').replace(',', '')) * 1000000
        except InvalidOperation:
            raise ValueError('金额看不懂：%s' % value) from None
        if not n.is_finite() or n < 0:
            raise ValueError('金额看不懂：%s' % value)
        return int(n.to_integral_value())

    def price_upload(self, raw):
        """读上传的模板，返回和当前手动价比较后的改动预览：{changes:[{type,name,label,grade,old,new,market}], errors:[...], rows}。不写库。"""
        import openpyxl
        import zipfile
        try:
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                if sum(i.file_size for i in z.infolist()) > 60 * 1024 * 1024:
                    raise ValueError('展开过大')
            wb = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
        except Exception:
            raise ValueError('读不了这个文件，请上传从后台下载的 .xlsx 模板。') from None
        ws = wb['装备单价'] if '装备单价' in wb.sheetnames else wb.worksheets[0]
        it = ws.iter_rows(values_only=True)
        head = None
        for _ in range(5):
            row = next(it, None)
            if row is None:
                break
            cells = [str(c or '').strip() for c in row]
            if '装备编号' in cells and any(c.startswith('手动价') for c in cells):
                head = cells
                break
        if not head:
            raise ValueError('表头里没找到“装备编号”和“手动价(m)”两列，请用后台下载的模板。')
        ci, cp = head.index('装备编号'), next(i for i, c in enumerate(head) if c.startswith('手动价'))
        current = self.manual_prices()
        market = {r[0]: r[1] for r in self.db.execute('SELECT type,price FROM item_prices')}
        changes, errors, seen, rows = [], [], set(), 0
        for n, row in enumerate(it, start=2):
            item = str(row[ci] or '').strip() if ci < len(row) else ''
            value = row[cp] if cp < len(row) else None
            if not item:
                if value not in (None, ''):
                    errors.append('第 %d 行填了手动价但没有装备编号' % n)
                continue
            rows += 1
            if not parse_type(item):
                errors.append('第 %d 行装备编号不对：%s' % (n, item))
                continue
            if item in seen:
                errors.append('第 %d 行装备编号重复：%s' % (n, item))
                continue
            seen.add(item)
            try:
                price = self._parse_m(value)
            except ValueError as error:
                errors.append('第 %d 行 %s' % (n, error))
                continue
            if price == 0:
                price = None
            if price is not None and price > self.MANUAL_MAX:
                errors.append('第 %d 行手动价太大（单件最多 100000m）' % n)
                continue
            old = current.get(item)
            if old == price:
                continue
            meta = self._price_meta(item)
            changes.append(dict(type=item, name=meta['name'], label=meta['label'], grade=meta['grade'], old=old, new=price, market=market.get(item, 0)))
            if len(changes) > 3000:
                raise ValueError('一次改动太多（超过 3000 条），请分批上传。')
        return dict(changes=changes, errors=errors[:50], error_count=len(errors), rows=rows)

    def set_manual_prices(self, changes, operator):
        """changes=[{type, price(整数或 None=清除)}]。写手动价，再把还没补装完成(待核验/已核验)的申请里这些装备按新价重算。返回 dict(set, cleared, claims)。"""
        operator = str(operator or '').strip()
        if not operator or len(operator) > 60:
            raise ValueError('请填写经办人。')
        if not isinstance(changes, list) or not changes or len(changes) > 3000:
            raise ValueError('没有要改的单价。')
        clean = {}
        for c in changes:
            item, price = str((c or {}).get('type') or ''), (c or {}).get('price')
            if not parse_type(item):
                raise ValueError('装备编号不对：%s' % item)
            if price is not None and (type(price) is not int or not 0 < price <= self.MANUAL_MAX):
                raise ValueError('%s 的手动价不对。' % item)
            clean[item] = price
        now = time.time()
        touched = 0
        if not self.db.in_transaction:
            self.db.execute('BEGIN IMMEDIATE')
        with self.db:
            for item, price in clean.items():
                if price is None:
                    self.db.execute('DELETE FROM item_price_manual WHERE type=?', (item,))
                else:
                    self.db.execute('INSERT OR REPLACE INTO item_price_manual VALUES(?,?,?,?)', (item, price, operator, now))
            manual = self.manual_prices()
            market = {r[0]: r[1] for r in self.db.execute('SELECT type,price FROM item_prices WHERE price>0')}

            def lookup(item):
                if item in manual:
                    return manual[item], False, True
                if item in market:
                    return market[item], False, False
                low = next((x for x in self.lower_types(item) if x in manual or x in market), None)
                return ((manual.get(low) or market.get(low)), True, False) if low else (0, False, False)

            for claim_id, raw in self.db.execute("SELECT id,data FROM gear_claims WHERE status IN ('pending','approved')").fetchall():
                data = json.loads(raw)
                if not any(i.get('type') in clean for i in data.get('items', [])):      # 估价没存下(行情限流/查不到)的申请也按新手动价补上这几件
                    continue
                value = unpriced = estimated = 0
                for i in data.get('items', []):
                    if i.get('type') in clean:
                        i['price'], i['price_est'], manual_hit = lookup(i['type'])
                        if manual_hit:
                            i['price_manual'] = True
                        else:
                            i.pop('price_manual', None)
                    n = i.get('count', 1)
                    price = i.get('price') or 0
                    value += price * n
                    unpriced += 0 if price else n
                    estimated += n if price and i.get('price_est') else 0
                data.update(value=value, unpriced=unpriced, estimated=estimated)
                self.db.execute('UPDATE gear_claims SET data=? WHERE id=?', (json.dumps(data, ensure_ascii=False), claim_id))
                touched += 1
        return dict(set=sum(1 for p in clean.values() if p is not None), cleared=sum(1 for p in clean.values() if p is None), claims=touched)

    async def reprice(self, limit=15, now=None):
        """已核验/已补装但还缺价的申请：只给没价的装备补价，已经存下的价格不改。返回这次补上价格的件数。"""
        now = time.time() if now is None else now
        due = []
        for claim_id, raw, created in self.db.execute("SELECT id,data,created FROM gear_claims WHERE status IN ('approved','done') AND created>?", (now - REPRICE_DAYS * 86400,)).fetchall():
            data = json.loads(raw)
            last = data.get('repriced_at') or data.get('priced_at') or 0
            if not data.get('priced_at') or (data.get('unpriced') and now - last >= REPRICE_EVERY):
                due.append((last, created, claim_id))
        filled = 0
        for _, _, claim_id in sorted(due)[:limit]:
            if time.time() < self.price_wait_until:
                break
            data = json.loads(self.db.execute('SELECT data FROM gear_claims WHERE id=?', (claim_id,)).fetchone()[0])
            if not data.get('priced_at'):
                data = await self.snapshot(claim_id)
                filled += sum(i.get('count', 1) for i in data.get('items', []) if i.get('price'))
                data = json.loads(self.db.execute('SELECT data FROM gear_claims WHERE id=?', (claim_id,)).fetchone()[0])
                data['priced_late'] = True
                with self.db:
                    self.db.execute('UPDATE gear_claims SET data=? WHERE id=?', (json.dumps(data, ensure_ascii=False), claim_id))
                continue
            prices = await self.prices([i['type'] for i in data.get('items', []) if i.get('type') and not i.get('price')])
            if time.time() < self.price_wait_until:
                break
            data = json.loads(self.db.execute('SELECT data FROM gear_claims WHERE id=?', (claim_id,)).fetchone()[0])      # 查价期间可能被改过
            value = unpriced = estimated = 0
            for i in data.get('items', []):
                n = i.get('count', 1)
                p = prices.get(i.get('type'))
                if not i.get('price') and p and p['price'] > 0:
                    i['price'], i['price_est'], i['price_late'] = p['price'], bool(p['est']), True
                    filled += n
                price = i.get('price') or 0
                value += price * n
                unpriced += 0 if price else n
                estimated += n if price and i.get('price_est') else 0
            data.update(value=value, unpriced=unpriced, estimated=estimated, repriced_at=now)
            with self.db:
                self.db.execute('UPDATE gear_claims SET data=? WHERE id=?', (json.dumps(data, ensure_ascii=False), claim_id))
        return filled

    async def snapshot(self, claim_id):
        """给一条申请存下当时的装备估价：data.value / unpriced / estimated / priced_at，每件装备带 price。已经存过的不重复。"""
        row = self.db.execute('SELECT data FROM gear_claims WHERE id=?', (claim_id,)).fetchone()
        if not row:
            return None
        data = json.loads(row[0])
        if data.get('priced_at'):
            return data
        prices = await self.prices([i['type'] for i in data.get('items', []) if i.get('type')])
        with self.db:
            row = self.db.execute('SELECT data FROM gear_claims WHERE id=?', (claim_id,)).fetchone()      # 查价要好几秒，期间可能被折 coin、改位置：重读后只写入价格
            if not row:
                return None
            data = json.loads(row[0])
            if data.get('priced_at'):
                return data
            value = unpriced = estimated = 0
            for i in data.get('items', []):
                p = prices.get(i.get('type')) or dict(price=0, est=False)
                n = i.get('count', 1)
                value += p['price'] * n
                unpriced += n if p['price'] <= 0 else 0
                estimated += n if p['price'] > 0 and p['est'] else 0
                i['price'], i['price_est'] = p['price'], bool(p['est'])
            data.update(value=value, unpriced=unpriced, estimated=estimated, priced_at=time.time())
            data.pop('repriced_at', None)
            self.db.execute('UPDATE gear_claims SET data=? WHERE id=?', (json.dumps(data, ensure_ascii=False), claim_id))
        return data

    async def snapshot_missing(self, limit=40):
        """给还没存估价的已核验/已补装申请补存（用现在的行情，data.priced_late=True）。"""
        done = 0
        for claim_id, raw in self.db.execute("SELECT id,data FROM gear_claims WHERE status IN ('approved','done') ORDER BY created DESC").fetchall():
            if '"priced_at"' in raw:
                continue
            data = await self.snapshot(claim_id)
            if data is not None:
                data['priced_late'] = True
                with self.db:
                    self.db.execute('UPDATE gear_claims SET data=? WHERE id=?', (json.dumps(data, ensure_ascii=False), claim_id))
            done += 1
            if done >= limit:
                break
        return done

    def value_stats(self, start=0, end=None):
        """每个成员在时间段(按申请提交时间)内已核验/已补装申请的补装金额汇总。"""
        end = end or time.time() + 1
        out = {}
        for r in self.db.execute("SELECT member,name,data FROM gear_claims WHERE status IN ('approved','done') AND created>=? AND created<?", (start, end)):
            data = json.loads(r[2])
            if data.get('via') == 'raffle':      # 抽奖奖品不算“死亡补装金额”
                continue
            row = out.setdefault(r[0], dict(member=r[0], name=r[1], claims=0, pieces=0, value=0, unpriced=0, estimated=0, unpriced_claims=0))
            row['claims'] += 1
            row['pieces'] += sum(i.get('count', 1) for i in data.get('items', []))
            row['value'] += int(data.get('value') or 0)
            row['unpriced'] += int(data.get('unpriced') or 0)
            row['estimated'] += int(data.get('estimated') or 0)
            row['unpriced_claims'] += 0 if data.get('priced_at') else 1
        return sorted(out.values(), key=lambda x: -x['value'])

    def review(self, identifier, approve, operator, note='', guild=None):
        operator = str(operator or '').strip()
        if not operator:
            raise ValueError('请填写经办人。')
        with self.db:
            row = self.db.execute('SELECT status,guild FROM gear_claims WHERE id=?', (identifier,)).fetchone()
            if not row:
                raise ValueError('未找到这条补装申请。')
            if guild and str(row[1]) != str(guild):
                raise ValueError('未找到本服务器的申请。')
            if row[0] != 'pending':
                raise ValueError('这条申请已处理。')
            status = 'approved' if approve else 'rejected'
            self.db.execute('UPDATE gear_claims SET status=?,note=?,operator=?,reviewed=? WHERE id=?', (status, str(note or '')[:200], operator, time.time(), identifier))
        return status

    def set_category(self, identifier, category, operator, guild=None):
        """管理员把一条还没封存的申请改到另一个位置（比如成员发错了频道）。"""
        if not str(operator or '').strip():
            raise ValueError('请填写经办人。')
        if category not in CATEGORY_LABEL:
            raise ValueError('位置不正确。')
        with self.db:
            row = self.db.execute('SELECT status,guild,data FROM gear_claims WHERE id=?', (identifier,)).fetchone()
            if not row or (guild and str(row[1]) != str(guild)):
                raise ValueError('未找到这条补装申请。')
            if row[0] not in ('pending', 'approved'):
                raise ValueError('已封存或已拒绝的申请不能改位置。')
            data = json.loads(row[2])
            data['category'] = category
            if data.get('via') != 'siphon' and row[0] == 'pending':      # 还没核验的死亡申请：换位置后按新位置重算(坦克/辅助/奶妈带披风)；已核验的不动
                data['items'] = self.items_for(data, category)
            self.db.execute('UPDATE gear_claims SET data=? WHERE id=?', (json.dumps(data, ensure_ascii=False), identifier))
        return category

    def complete(self, member, category, operator, guild=None, ids=None):
        """管理员确认这个成员这个位置已核验的补装都发完了：封存这些记录（待核验汇总里的件数随之减少）。返回被封存的申请号。
        ids 不为空时只封存其中的申请（后台按死亡日期筛选时，只封存当天显示的那几条）。"""
        only = {str(i) for i in ids} if ids else None
        operator = str(operator or '').strip()
        if not operator:
            raise ValueError('请填写经办人。')
        if category not in CATEGORY_LABEL:
            raise ValueError('位置不正确。')
        sealed = []
        with self.db:
            for row in self.db.execute('SELECT id,guild,data FROM gear_claims WHERE member=? AND status=?', (str(member), 'approved')).fetchall():
                if guild and str(row[1]) != str(guild):
                    continue
                if self.claim_category(json.loads(row[2])) != category:
                    continue
                if only is not None and row[0] not in only:
                    continue
                sealed.append(row[0])
            for identifier in sealed:
                self.db.execute('UPDATE gear_claims SET status=?,done=?,done_by=? WHERE id=?', ('done', time.time(), operator, identifier))
        if not sealed:
            raise ValueError('这个成员在该位置没有已核验、待补装的记录。')
        return sealed

    def compensate(self, member, category, picks, operator):
        """没配件补装时，管理员在补装名单里选中这个成员已核验申请里的几件装备，改发公会币。
        picks = [{claim, index, amount}]，amount 是整数(银币)。选中的装备记上 comp(金额/经办人/时间)，不再计入补装汇总；
        合计金额记一条公会币流水(request_id 前缀 regear-coin-，经济看板归“补装折现”)。一条申请的装备全部折现后自动封存。
        和流水在同一个事务里写，重复提交同一批会被拒绝(已折现的件不能再折)。返回 dict(amount, pieces, sealed, request_id)。"""
        operator = str(operator or '').strip()
        if not operator or len(operator) > 60:
            raise ValueError('请填写经办人。')
        if category not in CATEGORY_LABEL:
            raise ValueError('位置不正确。')
        if not isinstance(picks, list) or not picks or len(picks) > 60:
            raise ValueError('请至少选一件装备。')
        wanted = {}
        for p in picks:
            try:
                claim, index, amount = str(p['claim']), int(p['index']), p['amount']
            except (KeyError, TypeError, ValueError):
                raise ValueError('选中的装备不正确，请刷新重试。') from None
            if type(amount) is not int or not 0 < amount <= 10**10:
                raise ValueError('每件折现金额要大于 0，单件不超过 10000m。')
            if (claim, index) in wanted:
                raise ValueError('同一件装备选了两次。')
            wanted[(claim, index)] = amount
        now = time.time()
        units = {}
        if not self.db.in_transaction:
            self.db.execute('BEGIN IMMEDIATE')
        with self.db:
            if not self.db.execute('SELECT 1 FROM roster WHERE id=?', (str(member),)).fetchone():
                raise ValueError('成员不存在，请先同步名册。')
            claims, names = {}, []
            for claim in sorted({c for c, _ in wanted}):
                row = self.db.execute('SELECT member,status,data FROM gear_claims WHERE id=?', (claim,)).fetchone()
                if not row or row[0] != str(member):
                    raise ValueError('申请不属于这个成员，请刷新重试。')
                if row[1] != 'approved':
                    raise ValueError('只有已核验、待补装的申请可以折现，请刷新重试。')
                data = json.loads(row[2])
                if self.claim_category(data) != category:
                    raise ValueError('申请已经换了位置，请刷新重试。')
                claims[claim] = data
            for (claim, index), amount in sorted(wanted.items()):
                items = claims[claim].get('items') or []
                if not 0 <= index < len(items):
                    raise ValueError('选中的装备不存在，请刷新重试。')
                item = items[index]
                if item.get('comp'):
                    raise ValueError(_T('%s 已经折过⟦coin⟧了，请刷新。') % item.get('name', '这件装备'))
                item['comp'] = dict(amount=amount, by=operator, at=now)
                if parse_type(str(item.get('type') or '')):
                    units[str(item['type'])] = amount
                names.append('%s %s.%s %s' % (item.get('label', ''), item.get('tier', '?'), item.get('ench', 0), item.get('name', '')))
            total = sum(wanted.values())
            key = 'regear-coin-' + hashlib.sha1(('%s|%s|%s' % (member, sorted(wanted), now)).encode()).hexdigest()[:20]
            reason = '补装缺件折现 · ' + '、'.join(names)
            if len(reason) > 290:
                reason = reason[:286] + '…'
            sealed = []
            for claim, data in claims.items():
                done = all(i.get('comp') for i in data.get('items') or [])
                self.db.execute('UPDATE gear_claims SET data=? WHERE id=?', (json.dumps(data, ensure_ascii=False), claim))
                if done:
                    self.db.execute('UPDATE gear_claims SET status=?,done=?,done_by=? WHERE id=?', ('done', now, operator, claim))
                    sealed.append(claim)
            self.db.execute('INSERT INTO journal VALUES(?,?,?,?,?,?,?,?,?)', (uuid.uuid4().hex, str(member), 'coin', total, reason, operator, now, None, key))
        return dict(amount=total, pieces=len(wanted), sealed=sealed, request_id=key, remembered=self.remember_prices(units, operator))

    def remember_prices(self, units, operator):
        """折 coin 时管理员填的单价记成这件装备的手动价：以后核验、估价、折 coin 都自动用它，直到管理员改掉（在折 coin 里填别的价，或在“装备单价”里改/清除）。
        和当前生效的价（手动价优先，其次行情价）一样就不记，免得把行情价冻住。折现本身已经入账，这一步失败不影响折现。返回记下的种数。"""
        if not units:
            return 0
        manual = self.manual_prices()
        market = {r[0]: r[1] for r in self.db.execute('SELECT type,price FROM item_prices WHERE price>0')}
        changes = [dict(type=t, price=a) for t, a in units.items() if 0 < a <= self.MANUAL_MAX and manual.get(t, market.get(t)) != a]
        if not changes:
            return 0
        try:
            self.set_manual_prices(changes, operator)
        except Exception as error:
            print('折coin单价未能记住：', type(error).__name__, str(error)[:120], flush=True)
            return 0
        return len(changes)

    # ---- 抽奖奖品：抽中的装备直接记成一条“已核验”的补装申请，补装管理在补装名单里发放(补装完成) ----
    RAFFLE_SLOTS = (('MAIN_', 'MainHand'), ('2H_', 'MainHand'), ('OFF_', 'OffHand'), ('HEAD_', 'Head'), ('ARMOR_', 'Armor'), ('SHOES_', 'Shoes'), ('CAPEITEM_', 'Cape'))

    def raffle_claim(self, member, name, item_type, source, price=0):
        """返回补装申请号。同一个 source(箱号#签号)只建一条。位置沿用成员最近一次补装申请的位置，没有就按主手武器判断，再没有算 DPS。
        申请里带 via='raffle'，补装金额统计、经济看板和补装估价重算都不算它(它是奖品，不是死亡补装)。"""
        parsed = parse_type(item_type)
        if not parsed:
            raise ValueError('装备编号不正确。')
        base = parsed[1]
        slot = next((s for prefix, s in self.RAFFLE_SLOTS if base.startswith(prefix)), None)
        if not slot:
            raise ValueError('这件装备不在补装范围内。')
        label = dict(ALL_SLOTS)[slot]
        row = item_row(slot, label, {'Type': item_type, 'Count': 1, 'Quality': 1})
        row['price'] = int(price or 0)
        event = 'R' + str(source)
        old = self.db.execute('SELECT id FROM gear_claims WHERE event=?', (event,)).fetchone()
        if old:
            return old[0]
        last = self.db.execute("SELECT data FROM gear_claims WHERE member=? AND data NOT LIKE '%\"via\": \"raffle\"%' ORDER BY created DESC LIMIT 1", (str(member),)).fetchone()
        if last:
            category = self.claim_category(json.loads(last[0]))
        elif slot == 'MainHand':
            category = category_of(role_of(item_type, self.team()), item_type)
        else:
            category = 'dps'
        now = time.time()
        claim_id = 'G' + secrets.token_hex(4).upper()
        data = json.dumps(dict(event=event, when=datetime.fromtimestamp(now, BJ).strftime('%m-%d %H:%M'), stamp=now, killer='', killer_guild='', ip=0, role='unknown', category=category, items=[row],
                               detail=None, channel='', channel_name='抽奖奖品', via='raffle', source=str(source), value=row['price'], unpriced=0, estimated=0, priced_at=now), ensure_ascii=False)
        self.db.execute("INSERT INTO gear_claims(id,event,member,name,guild,channel,data,status,note,operator,created,reviewed) VALUES(?,?,?,?,?,?,?,'approved','抽奖奖品','抽奖',?,?)",
                        (claim_id, event, str(member), name, self.guild() or '', '', data, now, now))
        return claim_id

    # ---- 事件与命令 ----
    async def click(self, event):
        body = event.body
        value = str(body.get('value', ''))
        if not value.startswith('jmgear:'):
            return
        user = str(body.get('user_id', ''))
        channel = str(body.get('target_id', ''))
        row = self.db.execute('SELECT user,member,guild,channel,message,action,expires FROM gear_picker WHERE token=?', (value[7:],)).fetchone()
        if not row or row[0] != user or row[3] != channel or row[4] != str(body.get('msg_id', '')):
            return

        async def feedback(text):
            await self.e.send(api.Message.create(type=1, target_id=channel, temp_target_id=user, content=text))
        try:
            if row[6] < time.time():
                raise ValueError('按钮已过期，请重新输入 /补装。')
            if [(r[0],) for r in self.member_of(user)] != [(row[1],)]:
                raise ValueError('角色绑定已变化，请重新输入 /补装。')
            scope = getattr(self.e, 'guild_scope', None)
            if scope and str(scope) != row[2]:
                raise ValueError('请在对应公会申请。')
            parts = row[5].split(':')
            if parts[0] == 'page':
                await self.picker(user, row[2], channel, int(parts[1]), int(parts[2]))
                return
            if parts[0] == 'last':
                want = max(1, min(10, int(parts[1])))
                _, entries = await self.deaths(self.member_of(user)[0][1], self.member_of(user)[0][0])
                states = self.event_state()
                pick = [e['event'] for e in entries if states.get(e['event'], 'rejected') == 'rejected' and e['items']][:want]
                result = await self.request(pick, user, row[2], channel)
            else:
                result = await self.request([parts[1]], user, row[2], channel)
            text = '已提交 %d 条补装申请，等待管理员核验。' % result['made'] if result['made'] else '没有新的申请被提交。'
            if result['existing']:
                text += ' 其中 %d 条之前已经提交过。' % result['existing']
            if result['missing']:
                text += ' %d 条没在最近的死亡记录里找到。' % result['missing']
            await feedback(text)
        except (ValueError, AlbionError) as error:
            await feedback(str(error))
        except Exception as error:
            print('补装按钮未完成：' + type(error).__name__ + ' ' + str(error)[:120], flush=True)
            await feedback('操作未能确认完成，请用 /我的补装 查看状态，勿重复提交。（' + type(error).__name__ + '）')

    async def channel_command(self, msg, argument):
        """/补装频道 DPS|辅助|奶妈|坦克|T10 ：把当前频道设为该位置的补装申请频道；/补装频道 关闭 DPS ；/补装频道 状态。"""
        guild = str(msg.extra.get('guild_id') or '')
        if not guild or guild != self.guild() or not await self.e.admin(msg):
            raise ValueError('仅本公会服务器的服主或管理员可以设置补装频道。')
        usage = '用法：在对应频道发送 /补装频道 DPS（或 辅助、奶妈、坦克、T10）；/补装频道 关闭 DPS；/补装频道 状态。'
        if argument in ('', '状态'):
            mapped = self.channel_map(guild)
            category, via, name = await self.classify_channel(guild, str(msg.target_id))
            here = ('当前频道 #%s：' % name if name else '当前频道：') + ({'bound': '管理员绑定为 %s 补装频道', 'name': '按频道名称归为 %s 补装频道'}[via] % CATEGORY_LABEL[category] if category else '没有识别出位置，在这里提交会按死者主手武器归类')
            lines = [here, '各位置绑定的频道（没绑定的会按频道名称识别）：']
            for key, label in CATEGORIES:
                lines.append('%s：%s' % (label, await self.channel_text(mapped[key]) if key in mapped else '未绑定'))
            lines.append('补装起算时间：%s（这之前的死亡不推送、不能申请）' % self.cutoff_text())
            lines.append(usage)
            await msg.reply('\n'.join(lines))
            return
        close = argument.startswith('关闭')
        category = CATEGORY_ALIASES.get((argument[2:] if close else argument).strip().lower())
        if not category:
            raise ValueError(usage)
        with self.db:
            if close:
                self.db.execute('DELETE FROM gear_channels WHERE guild=? AND category=?', (guild, category))
            else:
                self.db.execute('INSERT OR REPLACE INTO gear_channels VALUES(?,?,?)', (guild, category, str(msg.target_id)))
        await msg.reply('已关闭 %s 补装频道。' % CATEGORY_LABEL[category] if close else '此频道已设为 %s 补装频道：只能在这里提交 %s 位置的补装。' % (CATEGORY_LABEL[category], CATEGORY_LABEL[category]))

    async def cutoff_command(self, msg, argument):
        """/补装起算 [日期|关闭]：管理员查看或设置“补装起算时间”，这个时间之前的死亡不会推送给任何成员。"""
        guild = str(msg.extra.get('guild_id') or '')
        if not guild or guild != self.guild() or not await self.e.admin(msg):
            raise ValueError('仅本公会服务器的服主或管理员可以设置补装起算时间。')
        if argument in ('', '状态'):
            await msg.reply('补装起算时间：%s。这之前的死亡不会推送给成员，也不能申请。修改：/补装起算 2026-11-20（北京时间，也可带时间 11-20 20:00），关闭：/补装起算 关闭。' % self.cutoff_text())
            return
        if argument in ('关闭', '取消'):
            self.set_cutoff(0)
            await msg.reply('已关闭补装起算限制：官方接口里 7 天内的死亡都可以申请。')
            return
        self.set_cutoff(self.parse_cutoff(argument))
        await msg.reply('已设置补装起算时间：%s。这之前的死亡不会推送给成员，也不能申请。' % self.cutoff_text())

    async def say(self, msg, text):
        """回复成员；发不出去（多半是机器人在该频道没有“查看频道/发送消息”权限）就写一行日志，不让它悄悄吞掉。"""
        try:
            await msg.reply(text)
        except Exception as error:
            print(_T('补装回复发不出去（请检查⟦bot⟧在该频道的查看频道、发送消息权限）：') + type(error).__name__, flush=True)

    async def handle(self, msg):
        raw = re.sub(r'^(?:\(met\)[\w:]+\(met\)[\s\u200b]*)+(?=/)', '', (msg.content or '').strip())      # 成员 @机器人 再发命令也认
        command, _, argument = raw.partition(' ')
        if command not in ('/补装', '/我的补装', '/补装频道', '/补装起算'):
            return False
        try:
            if command == '/补装频道':
                await self.channel_command(msg, argument.strip())
            elif command == '/补装起算':
                await self.cutoff_command(msg, argument.strip())
            elif command == '/补装':
                argument = argument.strip()
                if argument and not (argument.isdecimal() and 1 <= int(argument) <= 10):
                    raise ValueError('用法：/补装 或 /补装 3（3 = 今晚死了几套，最多 10）。')
                await self.picker(str(msg.author_id), str(msg.extra.get('guild_id') or ''), str(msg.target_id), 0, int(argument or 0))
            else:
                bound = (self.member_of(msg.author_id) or [None])[0]
                if not bound:
                    raise ValueError('请先 /绑定 游戏角色名，并等待审批通过。')
                rows = [c for c in self.claims() if c['member'] == bound[0]][:10]
                content = bound[1] + ' · 补装申请\n' + ('\n'.join('%s · %s · %d 件 · %s' % (c['data']['when'], c['data'].get('killer', ''), len(c['data'].get('items', [])), STATUS[c['status']]) for c in rows) or '暂无补装申请。')
                await self.e.send(api.Message.create(type=1, target_id=msg.target_id, temp_target_id=str(msg.author_id), content=content))
        except (ValueError, AlbionError) as error:
            await self.say(msg, str(error))
        except Exception as error:
            print('补装命令未完成：' + type(error).__name__ + ' ' + str(error)[:120], flush=True)
            await self.say(msg, '死亡记录暂未读取完成，请稍后重试。（' + type(error).__name__ + '）')
        return True
