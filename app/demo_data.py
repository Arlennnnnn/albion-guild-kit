"""演示模式的虚构公会：成员、绑定和几场战报全部是编的。"""
from datetime import datetime, timedelta, timezone
import json
import random
import secrets
import time

import brand
import card_packs
import mass_assets
from member_portal import password_hash

NAMES = ('Aria Bram Cedar Dorian Elowen Fenn Garrick Hazel Idris Juniper Kestrel Lark Maren Nolan Orla Perrin Quill Rowan Sable Tamsin '
         'Ulric Vesper Wren Xander Yarrow Zephyr Alder Briar Corin Dahlia Ember Flint').split()


def seed(dash):
    """每次启动补齐成员和战报，返回 Aria 的随机登录密码。"""
    db, rng = dash.albion.db, random.Random(7)
    with db:
        db.executemany('INSERT INTO roster(id,name,active,kook) VALUES(?,?,1,?) ON CONFLICT(id) DO UPDATE SET active=1',
                       [('demo-%02d' % i, n, str(1000 + i)) for i, n in enumerate(NAMES)])
        weapons = [w['id'] for w in mass_assets.EQUIPMENT if w.get('id', '').startswith('T8_')]
        now, battles = time.time(), []
        for n in range(6):
            players = []
            for i, name in enumerate(NAMES):
                players.append(dict(id='demo-%02d' % i, name=name, guildId=brand.GUILD_ID, guildName=brand.GAME_NAME, allianceName='DEMO', kills=rng.randrange(6),
                                    deaths=rng.randrange(3), killFame=rng.randrange(20, 900) * 1000, deathFame=rng.randrange(300) * 1000, averageIp=1400 + rng.randrange(200),
                                    role=('tank', 'healer', 'support', 'melee', 'ranged')[i % 5], weapon={'type': weapons[(i * 7) % len(weapons)]}))
            for i in range(45):
                players.append(dict(id='ally-%d' % i, name='Ally%02d' % i, guildId='AllyGuildId00000000000', guildName='Allies', allianceName='DEMO', kills=rng.randrange(4),
                                    deaths=rng.randrange(3), killFame=rng.randrange(400) * 1000, deathFame=rng.randrange(300) * 1000, averageIp=1400, role='melee',
                                    weapon={'type': weapons[(i * 3) % len(weapons)]}))
            for i in range(80):
                players.append(dict(id='foe-%d' % i, name='Rival%02d' % i, guildId='RivalGuildId0000000000', guildName='Rivals', allianceName='FOES', kills=rng.randrange(4),
                                    deaths=rng.randrange(3), killFame=rng.randrange(400) * 1000, deathFame=rng.randrange(300) * 1000, averageIp=1400, role='melee',
                                    weapon={'type': weapons[(i * 5) % len(weapons)]}))
            when = time.strftime('%Y-%m-%dT%H:%M:%S.000Z', time.gmtime(now - 86400 * (n + 1)))
            total = lambda g, k: sum(p[k] for p in players if p['guildName'] == g)
            guilds = [dict(albionId=i, name=g, alliance=a, killFame=total(g, 'killFame'), kills=total(g, 'kills'), deaths=total(g, 'deaths'), players=c)
                      for i, g, a, c in ((brand.GUILD_ID, brand.GAME_NAME, 'DEMO', len(NAMES)), ('AllyGuildId00000000000', 'Allies', 'DEMO', 45), ('RivalGuildId0000000000', 'Rivals', 'FOES', 80))]
            battle = dict(albionId=str(10000001 + n), startedAt=when, finishedAt=when, totalPlayers=len(players), totalKills=sum(p['kills'] for p in players),
                          totalFame=sum(p['killFame'] for p in players), players=players, guilds=guilds,
                          alliances=[dict(name='DEMO', players=len(NAMES) + 45), dict(name='FOES', players=80)])
            db.execute('INSERT OR REPLACE INTO squad_snapshots VALUES(?,?)', (battle['albionId'], json.dumps(battle, ensure_ascii=False)))
            battles.append(battle)
        password = ''.join(secrets.choice('0123456789') for _ in range(6))
        salt = secrets.token_hex(16)
        db.execute('INSERT OR REPLACE INTO member_accounts VALUES(?,?,?,?,?)', ('demo-00', '1000', salt, password_hash(password, salt), now))
    for battle in battles:
        dash.albion.archive.capture(battle)
        dash.albion.history.index(battle)
    card_packs.save_settings(db, 2_000_000, 5, True, staff_only=False)      # 战卡默认只给管理员看，演示里打开
    signup(dash.mass)
    return password


def signup(mass):
    """没有开放中的 MASS 时，发一场明晚的（两个场次），让一部分虚构成员先报上名。"""
    now = datetime.now(timezone(timedelta(hours=8)))      # 活动的开始时间按北京时间存
    if any(a['start'] > now.strftime('%Y-%m-%dT%H:%M') for a in mass.overview()['activities']):
        return
    day = now + timedelta(days=1)
    made = mass.publish(day.month, day.day, '21:00', 'builtin', 2, '集合点', second_time='22:30')
    keys = [row['key'] for row in mass.activity(made['ids'][0])['rows'] if not row['member']]
    for name, key in list(zip(NAMES[1:], keys[::2])):      # Aria 不报，留给试用的人自己点
        mass.member_signup_multi(made['ids'], key, name)
