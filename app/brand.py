"""公会信息的唯一来源：读 config.toml，把代码和网页里的 ⟦标记⟧ 换成你的公会名、机器人名和货币名。"""
import html
import os
from pathlib import Path
import re
import tomllib

ROOT = Path(__file__).resolve().parent.parent
CONFIG = Path(os.environ.get('GUILDKIT_CONFIG') or ROOT / 'config.toml')
DATA = Path(os.environ.get('GUILDKIT_DATA') or ROOT / 'data')
REGIONS = {      # 游戏服务器 -> 官方战绩接口、AlbionBB 区域、市场数据子域名、AlbionDB。目前只有 asia 经过长期实际使用
    'asia': ('https://gameinfo-sgp.albiononline.com', 'asia', 'east', 'https://east.albiondb.net'),
    'europe': ('https://gameinfo-ams.albiononline.com', 'eu', 'europe', 'https://europe.albiondb.net'),
    'americas': ('https://gameinfo.albiononline.com', 'us', 'west', 'https://albiondb.net'),
}


def load():
    try:
        with CONFIG.open('rb') as file:
            return tomllib.load(file)
    except FileNotFoundError:
        return {}


SETTINGS = load()
_guild = SETTINGS.get('guild', {})
_brand = SETTINGS.get('brand', {})
GAME_NAME = _guild.get('name', 'ExampleGuild')      # 游戏里的公会名，大小写要一致
GUILD_ID = _guild.get('id', 'ExampleGuildId00000000')
REGION = _guild.get('region', 'asia')
if REGION not in REGIONS:
    raise SystemExit('config.toml 里 guild.region 只能是：' + '、'.join(REGIONS))
GAMEINFO, BB_REGION, SUBDOMAIN, ALBIONDB = REGIONS[REGION]
REGION_LABEL = {'asia': '亚服', 'europe': '欧服', 'americas': '美服'}[REGION]
VALUES = {
    'region': REGION_LABEL,
    'game': GAME_NAME,
    'guild': _brand.get('guild_zh', '晨星'),
    'guild_en': _brand.get('guild_en', 'Morningstar'),
    'bot': _brand.get('bot_zh', '小助手'),
    'bot_en': _brand.get('bot_en', 'Guild Bot'),
    'coin': _brand.get('coin_zh', '公会币'),
    'coin_en': _brand.get('coin_en', 'Guild Coin'),
}
VALUES['initial'] = VALUES['guild_en'].strip()[:1].upper()      # 后台左上角的字母标志
for _key, _value in VALUES.items():
    if not isinstance(_value, str) or not _value.strip() or re.search(r'[<>"\'`\\&{}\r\n]', _value):      # 会写进网页和脚本，不允许特殊符号
        raise SystemExit('config.toml 里的名称不能为空，也不能含引号、反斜杠或尖括号：' + _key)
_MARK = re.compile('⟦(' + '|'.join(VALUES) + ')⟧')


def T(text):
    return _MARK.sub(lambda m: VALUES[m.group(1)], text)


def footer():
    """成员站页脚：site.footer 写什么就显示什么（比如备案号），可带一个 site.footer_link。"""
    site = SETTINGS.get('site', {})
    text, link = html.escape(str(site.get('footer', ''))), str(site.get('footer_link', ''))
    if not text:
        return ''
    if link.startswith('https://'):
        text = '<a href="%s" target="_blank" rel="noopener noreferrer">%s</a>' % (html.escape(link), text)
    return '<footer class="site-footer">%s</footer>' % text


def data(name):
    DATA.mkdir(parents=True, exist_ok=True)
    return DATA / name
