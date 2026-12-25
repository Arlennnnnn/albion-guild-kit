"""按名字查游戏公会 ID：python tools/find_guild.py 公会名 [asia|europe|americas]"""
import json
from pathlib import Path
import sys
from urllib.parse import quote
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'app'))
from brand import REGIONS  # noqa: E402

if len(sys.argv) < 2:
    raise SystemExit(__doc__)
region = sys.argv[2] if len(sys.argv) > 2 else 'asia'
if region not in REGIONS:
    raise SystemExit('区服只能是：' + '、'.join(REGIONS))
url = REGIONS[region][0] + '/api/gameinfo/search?q=' + quote(sys.argv[1])
request = urllib.request.Request(url, headers={'User-Agent': 'albion-guild-kit/1.0'})
with urllib.request.urlopen(request, timeout=30) as response:
    found = json.load(response).get('guilds') or []
for guild in found[:20]:
    print(guild.get('Id'), guild.get('Name'), guild.get('AllianceName') or '')
if not found:
    print('没有找到，请检查名字和区服。')
