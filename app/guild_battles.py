"""Read-only guild battle statistics. Does not grant coins or modify archives.

Eligibility: at least 100 unique participants, at least 60 unique participants
in guild's alliance, and guild present. Weapon attribution uses the battle's
display weapon, not equipment inferred for every individual kill event.
"""
import brand
from brand import T as _T
import json
import re
import math
from datetime import datetime
from guild_weapon_labels import WEAPON_NAMES

OWN_GUILD_ID = brand.GUILD_ID


def moment(value):
    try:
        return datetime.fromisoformat(value.replace('Z', '+00:00')).timestamp()
    except (ValueError, AttributeError, TypeError):
        return 0


def weapon_id(player):
    if player.get('role') in ('battlemount', 'battle_mount'):
        return 'BATTLE_MOUNT'
    weapon = player.get('weapon') or {}
    value = str(weapon.get('type') or weapon.get('name') or '').upper().split('@')[0]
    if re.match(r'^T[1-8]_', value):
        value = value.split('_', 1)[1]
    return 'T8_' + value if value and re.fullmatch(r'[A-Z0-9_]+', value) else 'UNKNOWN'


def own(player):
    guild = player.get('guildId') or player.get('GuildId')
    return str(guild) == OWN_GUILD_ID if guild else str(player.get('guildName', '')).casefold() == _T('⟦game⟧').casefold()


def evaluate_battle(data, *, rule='history'):
    if rule not in ('history','recent'):raise ValueError('Invalid battle rule')
    guild_minimum,alliance_minimum=(20,40) if rule=='recent' else (0,60)
    players = data.get('players')
    if not isinstance(players, list):
        return None, 'missing_players'
    unique = {}
    for player in players:
        key = str(player.get('name') or '').casefold()
        if not key:
            return None, 'missing_identity'
        previous = unique.get(key)
        if previous and any(previous.get(k) != player.get(k) for k in ('guildName', 'allianceName', 'kills', 'deaths', 'weapon')):
            return None, 'conflicting_duplicates'
        unique[key] = player
    if len(unique) < 100:
        return None, 'total_below_100'
    mine = {key: player for key, player in unique.items() if own(player)}
    if not mine:
        return None, 'no_guildkit'
    if len(mine) < guild_minimum:
        return None, 'guild_below_20'
    alliances = {str(p.get('allianceName') or '').strip().casefold() for p in mine.values()}
    if len(alliances) != 1 or not next(iter(alliances)):
        return None, 'unknown_or_mixed_alliance'
    alliance = next(iter(alliances))
    allied = {key for key, player in unique.items() if str(player.get('allianceName') or '').strip().casefold() == alliance}
    if len(allied) < alliance_minimum:
        return None, 'alliance_below_'+str(alliance_minimum)
    if any(type(p.get(k)) not in (int, float) or p[k] < 0 or int(p[k]) != p[k] for p in mine.values() for k in ('kills', 'deaths')):
        return None, 'invalid_stats'
    if not moment(data.get('startedAt')):
        return None, 'missing_time'
    if type(data.get('totalPlayers')) is int and data['totalPlayers'] > len(players):
        return None, 'incomplete_players'
    return dict(players=mine, total=len(unique), allied=len(allied), alliance=alliance), ''


def metric(name='', **extra):
    return dict(name=name, kills=0, deaths=0, attendance=0, **extra)


def finish(row):
    row['kd'] = round(row['kills'] / row['deaths'], 2) if row['deaths'] else None
    row['kd_label'] = f"{row['kills'] / row['deaths']:.2f}" if row['deaths'] else ('∞' if row['kills'] else '—')
    return row


def add(target, player):
    target['kills'] += int(player['kills'])
    target['deaths'] += int(player['deaths'])
    target['attendance'] += 1


class GuildBattleStats:
    def __init__(self, db, server=''):
        self.db, self.server = db, str(server or '')
        self.tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}

    def grouping(self):
        roster = {str(n).casefold(): (str(i), n) for i, n in self.db.execute('SELECT id,name FROM roster')} if 'roster' in self.tables else {}
        teams, profiles = {}, {}
        if {'bomb_teams', 'roster'} <= self.tables:
            for _, captain, name in self.db.execute('SELECT t.id,r.id,r.name FROM bomb_teams t JOIN roster r ON r.id=t.captain'):
                teams[str(captain)] = dict(id=str(captain), name=name)
            if 'bomb_members' in self.tables:
                for name, captain, captain_name in self.db.execute('SELECT r.name,c.id,c.name FROM bomb_members m JOIN roster r ON r.id=m.member JOIN bomb_teams t ON t.id=m.team JOIN roster c ON c.id=t.captain'):
                    profiles[name.casefold()] = dict(id=str(captain), name=captain_name)
        groups, locks = {}, set()
        if 'battle_archives' in self.tables:
            for bid, raw in self.db.execute('SELECT battle,groups_data FROM battle_archives'):
                try:
                    parsed = json.loads(raw)
                    if isinstance(parsed, dict):
                        groups[str(bid)] = {k.casefold(): v for k, v in parsed.items()}
                except (ValueError, TypeError):
                    pass
        if 'group_locks' in self.tables:
            archived = set(groups)
            rows = self.db.execute('SELECT server,battle FROM group_locks').fetchall()
            servers = {str(r[0]) for r in rows}
            scope = self.server or (next(iter(servers)) if len(servers) == 1 else '')
            locks = {str(bid) for server, bid in rows if scope and str(server) == scope}
            if scope and 'squads' in self.tables:
                for bid, name, captain in self.db.execute('SELECT battle,member,captain FROM squads WHERE server=?', (scope,)):
                    if str(bid) in archived:
                        continue
                    identity, title = roster.get(captain.casefold(), ('name:' + captain.casefold(), captain))
                    groups.setdefault(str(bid), {})[name.casefold()] = dict(id=identity, name=title)
            locks -= archived
        return roster, teams, profiles, groups, locks

    def report(self, viewer, *, start=0, end=float('inf'), grouping='saved', rule='history'):
        if rule not in ('history','recent'):raise ValueError('Invalid battle rule')
        if grouping not in ('saved', 'current'):
            raise ValueError('Invalid grouping mode')
        if not math.isfinite(start) or math.isnan(end) or start < 0 or end < start:
            raise ValueError('Invalid date range')
        viewer_key = str(viewer).casefold()
        roster, team_names, profiles, groups, locks = self.grouping()
        bombs = {key: metric(value['name'], id=key, people=set(), battles=set()) for key, value in team_names.items()}
        members, weapons, battles, excluded = {}, {}, [], {}
        main, unknown = metric('Main'), metric('Unclassified')
        unique_guild, grouped_battles = set(), set()
        unverified_to_main = 0
        saved = self.db.execute('SELECT battle,data FROM squad_snapshots').fetchall() if 'squad_snapshots' in self.tables else []
        for bid, raw in saved:
            try:
                data = json.loads(raw)
                at = moment(data.get('startedAt'))
                if at and not start <= at <= end:
                    continue
                if str(data.get('albionId')) != str(bid):
                    raise ValueError('Battle identity mismatch')
                eligible, reason = evaluate_battle(data,rule=rule)
                if not eligible:
                    excluded[reason] = excluded.get(reason, 0) + 1
                    continue
            except (ValueError, TypeError, KeyError):
                excluded['invalid_record'] = excluded.get('invalid_record', 0) + 1
                continue
            own_players = eligible['players']
            battle = dict(id=str(bid), at=at, start=data['startedAt'], total=eligible['total'], alliance_players=eligible['allied'], alliance=eligible['alliance'], guild_players=len(own_players), kills=0, deaths=0, me=None, main=metric('Main'), unknown=metric('Unclassified'), bombs={})
            bid_groups = groups.get(str(bid), {})
            for key, player in own_players.items():
                person = members.setdefault(key, metric(player['name'], id=roster.get(key, ('name:' + key, ''))[0]))
                add(person, player)
                unique_guild.add(key)
                battle['kills'] += int(player['kills'])
                battle['deaths'] += int(player['deaths'])
                if grouping == 'current':
                    known, team = True, profiles.get(key)
                else:
                    known = key in bid_groups or str(bid) in locks
                    team = bid_groups.get(key)
                if known:
                    grouped_battles.add(str(bid))
                if isinstance(team, dict) and team.get('id'):
                    identity = str(team['id'])
                    bomb = bombs.setdefault(identity, metric(team.get('name') or identity, id=identity, people=set(), battles=set()))
                    add(bomb, player); bomb['people'].add(key); bomb['battles'].add(str(bid))
                    add(battle['bombs'].setdefault(identity, metric(bomb['name'], id=identity)), player)
                elif known:
                    add(main, player); add(battle['main'], player)
                else:

                    add(main, player); add(battle['main'], player); unverified_to_main += 1
                if key == viewer_key:
                    weapon = weapon_id(player)
                    title = '战争坐骑' if weapon == 'BATTLE_MOUNT' else WEAPON_NAMES.get(weapon, '未识别武器')
                    item = weapons.setdefault(weapon, metric(title, id=weapon))
                    add(item, player)
                    battle['me'] = finish(dict(weapon=weapon, kills=int(player['kills']), deaths=int(player['deaths'])))
            battle['bombs'] = [finish(row) for row in battle['bombs'].values()]
            finish(battle); finish(battle['main']); finish(battle['unknown'])
            battles.append(battle)
        battles.sort(key=lambda b: (b['at'], b['id']), reverse=True)
        for row in bombs.values():
            row['people'] = len(row['people']); row['battles'] = len(row['battles']); finish(row)
        me = finish(members.get(viewer_key, metric(str(viewer))))
        personal_weapons = sorted((finish(row) for row in weapons.values()), key=lambda r: (-r['attendance'], -r['kills'], r['id']))
        member_rows = sorted((finish(row) for row in members.values()), key=lambda r: (-r['attendance'], -r['kills'], r['name'].casefold()))
        all_totals = finish(dict(kills=sum(b['kills'] for b in battles), deaths=sum(b['deaths'] for b in battles), battles=len(battles), people=len(unique_guild)))
        indexed = {str(row[0]) for row in self.db.execute('SELECT id FROM battle_index WHERE started>=? AND started<=?', (start, end))} if 'battle_index' in self.tables else set()
        return dict(rule=dict(total_minimum=100, alliance_minimum=40 if rule=='recent' else 60, guild_minimum=20 if rule=='recent' else 0, guildkit_present=True), source='saved_battles', weapon_attribution='battle_display_weapon', grouping=grouping, viewer=str(viewer), me=me, weapons=personal_weapons, guild=all_totals, main=finish(main), unclassified=finish(unknown), bomb_teams=list(bombs.values()), members=member_rows, battles=battles, coverage=dict(saved=len(saved), eligible=len(battles), excluded=excluded, missing_details=len(indexed-{str(r[0]) for r in saved}), grouped_battles=len(grouped_battles), unverified_to_main=unverified_to_main), start=battles[-1]['start'] if battles else None, latest=battles[0]['start'] if battles else None)
