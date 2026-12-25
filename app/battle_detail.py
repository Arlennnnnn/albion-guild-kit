"""Single archived battle, public game fields only; never refreshes or writes source."""
import json,re
from guild_battles import evaluate_battle,weapon_id,own,moment,GuildBattleStats


def report(db,identifier,viewer='player001',_archive=None):
    if not isinstance(identifier,str) or not re.fullmatch(r'\d{1,30}',identifier):raise ValueError('战报编号无效。')
    row=db.execute('SELECT data FROM squad_snapshots WHERE battle=?',(identifier,)).fetchone()
    if not row:raise ValueError('这份战报尚未保存。')
    data=json.loads(row[0]);eligible,reason=evaluate_battle(data)
    if str(data.get('albionId'))!=identifier or not eligible:raise ValueError('这份记录不是可用的有效战报。')
    players={};guilds={};alliances={}
    def number(value):return value if type(value) in (int,float) and value>=0 else None
    for raw in data['players']:
        key=raw['name'].casefold()
        if key in players:continue
        p=dict(name=raw['name'],guild=raw.get('guildName') or '',alliance=raw.get('allianceName') or '',kills=raw['kills'],deaths=raw['deaths'],weapon=weapon_id(raw),kill_fame=number(raw.get('killFame')),death_fame=number(raw.get('deathFame')),guildkit=own(raw),mine=key==viewer.casefold())
        players[key]=p
        for collection,field in ((guilds,'guild'),(alliances,'alliance')):
            g=collection.setdefault(p[field].casefold(),dict(name=p[field],players=0,kills=0,deaths=0,kill_fame=None))
            g['players']+=1;g['kills']+=p['kills'];g['deaths']+=p['deaths']
            if p['kill_fame'] is not None:g['kill_fame']=(g['kill_fame'] or 0)+p['kill_fame']
    archive=_archive if _archive is not None else GuildBattleStats(db).report(viewer)
    detail=next((b for b in archive['battles'] if b['id']==identifier),None)
    return dict(id=identifier,start=moment(data['startedAt']),end=moment(data.get('finishedAt')),players=sorted(players.values(),key=lambda p:(-p['kills'],p['name'].casefold())),guilds=sorted(guilds.values(),key=lambda g:(-g['players'],g['name'])),alliances=sorted(alliances.values(),key=lambda g:(-g['players'],g['name'])),total=len(players),kills=sum(p['kills'] for p in players.values()),deaths=sum(p['deaths'] for p in players.values()),guildkit_kills=sum(p['kills'] for p in players.values() if p['guildkit']),guildkit_deaths=sum(p['deaths'] for p in players.values() if p['guildkit']),groups=dict(main=detail['main'],bombs=detail['bombs']) if detail else None,source='saved_battle',weapon_attribution='battle_display_weapon')


def combined(db,identifiers,viewer='player001'):
    """Read-only union of participants, sums battle statistics once per saved ID."""
    if not isinstance(identifiers,str):raise ValueError('战报编号无效。')
    ids=list(dict.fromkeys(identifiers.split(',')))
    if not 1<=len(ids)<=50 or any(not re.fullmatch(r'\d{1,30}',i) for i in ids):
        raise ValueError('请选择1至50份有效战报。')
    if len(ids)==1:return report(db,ids[0],viewer)
    archive=GuildBattleStats(db).report(viewer)
    reports=sorted((report(db,i,viewer,archive) for i in ids),key=lambda r:(r['start'],r['id']))
    players={};guilds={};alliances={};teams={}
    def add_fame(target,source,key):
        if source.get(key) is not None:target[key]=(target.get(key) or 0)+source[key]
    def add_team(key,team):
        target=teams.setdefault(key,dict(name=team.get('name',''),kills=0,deaths=0))
        for field in ('kills','deaths'):target[field]+=team[field]
    for r in reports:
        if r['groups']:
            add_team('__main__',r['groups']['main'])
            for team in r['groups']['bombs']:add_team('bomb:'+str(team.get('id') or team['name']).casefold(),team)
        for p in r['players']:
            key=p['name'].casefold()
            target=players.setdefault(key,dict(name=p['name'],guild=p['guild'],alliance=p['alliance'],weapon=p['weapon'],kills=0,deaths=0,kill_fame=None,death_fame=None,guildkit=False,mine=p['mine'],battles=0,weapons={}))
            target.update(guild=p['guild'],alliance=p['alliance'],weapon=p['weapon'])
            target['guildkit']=target['guildkit'] or p['guildkit'];target['battles']+=1
            for field in ('kills','deaths'):target[field]+=p[field]
            for field in ('kill_fame','death_fame'):add_fame(target,p,field)
            w=target['weapons'].setdefault(p['weapon'],dict(weapon=p['weapon'],battles=0,kills=0,deaths=0))
            for field in ('kills','deaths'):w[field]+=p[field]
            w['battles']+=1
            for collection,field in ((guilds,'guild'),(alliances,'alliance')):
                group=collection.setdefault(p[field].casefold(),dict(name=p[field],members=set(),kills=0,deaths=0,kill_fame=None))
                group['members'].add(key)
                for stat in ('kills','deaths'):group[stat]+=p[stat]
                add_fame(group,p,'kill_fame')
    for p in players.values():p['weapons']=list(p['weapons'].values())
    def groups(collection):
        for g in collection.values():g['players']=len(g.pop('members'))
        return sorted(collection.values(),key=lambda g:(-g['players'],g['name']))
    for team in teams.values():team['kd_label']=f"{team['kills']/team['deaths']:.2f}" if team['deaths'] else ('∞' if team['kills'] else '0.00')
    return dict(id=','.join(ids),battle_ids=[r['id'] for r in reports],battle_count=len(reports),start=min(r['start'] for r in reports),end=max(r['end'] or r['start'] for r in reports),players=sorted(players.values(),key=lambda p:(-p['kills'],p['name'].casefold())),guilds=groups(guilds),alliances=groups(alliances),total=len(players),kills=sum(r['kills'] for r in reports),deaths=sum(r['deaths'] for r in reports),guildkit_kills=sum(r['guildkit_kills'] for r in reports),guildkit_deaths=sum(r['guildkit_deaths'] for r in reports),groups=dict(main=teams.get('__main__',dict(kills=0,deaths=0,kd_label='0.00')),bombs=[t for k,t in teams.items() if k!='__main__']),source='saved_battle',weapon_attribution='battle_display_weapon')
