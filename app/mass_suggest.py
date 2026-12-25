"""后台安排成员时的候选排序：这个位置的武器，谁在已保存战报里用它出过勤，次数多的、最近的排前面。

只读战报库（squad_snapshots）。战报沿用成员站同一条资格规则（整场 ≥100 人、公会所属联盟 ≥60 人）。
"""
import json

from guild_battles import evaluate_battle, moment, weapon_id


def weapon_history(source):
    """{姓名小写: {name, total, weapons: {武器: {n, last}}}}；同一场里同一个人只算一次。"""
    tables = {row[0] for row in source.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if 'squad_snapshots' not in tables:
        return {}
    out = {}
    for bid, raw in source.execute('SELECT battle,data FROM squad_snapshots'):
        try:
            data = json.loads(raw)
            eligible, _ = evaluate_battle(data)
            if not eligible or str(data.get('albionId')) != str(bid):
                continue
            at = moment(data.get('startedAt'))
            for key, player in eligible['players'].items():
                row = out.setdefault(key, dict(name=str(player['name']), total=0, weapons={}))
                row['total'] += 1
                w = row['weapons'].setdefault(weapon_id(player), dict(n=0, last=0))
                w['n'] += 1
                w['last'] = max(w['last'], at)
        except (ValueError, TypeError, KeyError):
            continue
    return out


def merge_presence(favourite, rest, presence):
    """把 KOOK 状态并进候选：presence = {角色名: {voice: 频道名或空, online: bool}}（在语音频道里的一律算在线）。
    返回 dict，四组按优先级：
      online_favourite  常玩这把武器 且 在线（在语音频道的排在前面，再按这把武器的出勤次数）
      online_others     没玩过这把武器 但 在线（语音频道的在前，再按总出勤）
      favourite         常玩这把武器 但不在线
      others            其他
    """
    def tag(item):
        p = presence.get(item['name']) or {}
        voice = p.get('voice', '')
        return dict(item, voice=voice, online=bool(p.get('online')) or bool(voice))

    fav, other = [tag(m) for m in favourite], [tag(m) for m in rest]

    def voice_first(items):
        return sorted(items, key=lambda m: not m['voice'])      # 稳定排序：语音频道里的靠前，其余保持原来的次数顺序

    return dict(online_favourite=voice_first([m for m in fav if m['online']]),
                online_others=voice_first([m for m in other if m['online']]),
                favourite=[m for m in fav if not m['online']],
                others=[m for m in other if not m['online']])

def rank(history, roster, weapon, busy=()):
    """roster: 在会成员名字列表。返回 (常玩此武器的, 其他成员)，各自已排好序。
    常玩：出勤次数多的在前，次数相同则最近用过的在前；其他：总出勤多的在前，没记录的按字母。"""
    busy_keys = {str(b).casefold() for b in busy}
    favourite, rest = [], []
    for name in roster:
        h = history.get(name.casefold())
        mine = (h or {}).get('weapons', {})
        if isinstance(weapon, (list, tuple, set, frozenset)):      # 自由位：这个岗位任何一把武器的出勤都算
            hits = [mine[w] for w in weapon if w in mine]
            used = dict(n=sum(x['n'] for x in hits), last=max(x['last'] for x in hits)) if hits else None
        else:
            used = mine.get(weapon)
        item = dict(name=name, busy=name.casefold() in busy_keys, total=(h or {}).get('total', 0), count=0, last=0)
        if used:
            favourite.append(dict(item, count=used['n'], last=used['last']))
        else:
            rest.append(item)
    favourite.sort(key=lambda m: (-m['count'], -m['last'], m['name'].casefold()))
    rest.sort(key=lambda m: (-m['total'], m['name'].casefold()))
    return favourite, rest
