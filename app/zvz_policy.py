"""正常公会ZvZ统一口径：整场至少100人、公会去重后至少20人。"""
import brand
from brand import T as _T
from squads import own_players

MIN_TOTAL=100
MIN_OWN=20
ATTENDANCE_COIN=100000


def evaluate(data,minimum=MIN_TOTAL):
    own=own_players(data)
    total=data.get('totalPlayers')
    if type(total) is not int or total<max(MIN_TOTAL,minimum):return own,False,'整场不足100人或筛选人数'
    if len(own)<MIN_OWN:return own,False,_T('⟦guild⟧参战不足20人')
    return own,True,''
