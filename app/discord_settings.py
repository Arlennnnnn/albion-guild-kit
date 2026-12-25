"""Discord 机器人的启动设置（只读环境变量，Token 绝不打印、不写入任何文件）。

  GUILDKIT_DISCORD_TOKEN        机器人 Token（直接放环境变量）
  GUILDKIT_DISCORD_TOKEN_FILE   或者：存放 Token 的文件路径（文件放在项目目录之外，权限只给运行用户）；两者都设置时优先用 TOKEN
  GUILDKIT_DISCORD_GUILD        Discord 服务器 ID（只处理这个服务器）
  GUILDKIT_DISCORD_PRIVATE      dm（默认，私信优先）或 channel（频道里发自动删除的回复）
  GUILDKIT_DISCORD_DB           可选：数据库路径。联调时指向“正式库的副本”，不碰正式账本；留空就用默认的 albion.sqlite3
  GUILDKIT_DISCORD_GIVEAWAY_DB  可选：抽奖库路径。联调时指向副本；留空就用默认的 giveaways.sqlite3
  GUILDKIT_DB_WAL=1             可选：数据库切到 WAL 模式（KOOK/Discord 两个进程都读到同一个设置才有意义）
  GUILDKIT_DISCORD_CHANNELS     可选：只响应这些频道 ID（逗号分隔）。联调时填一个专用频道，其他频道的消息一律不理；留空=不按频道限制
  GUILDKIT_DISCORD_CATEGORY_NAMES 可选：按分类名称放行（逗号分隔，不区分大小写），和分类 ID 取并集；不设置时默认放行名叫 regear 的分类，设成空表示不按名称放行
  GUILDKIT_DISCORD_CATEGORIES   可选：只响应这些分类（频道分组）ID 下面的所有频道（逗号分隔）。和 CHANNELS 同时设置时取并集；两者都留空=服务器里所有频道
"""
from pathlib import Path


class SettingsError(ValueError):
    pass


def mask(token):
    return '%d 个字符，开头 %s…' % (len(token), token[:4]) if len(token) >= 12 else '（太短，看起来不对）'


def read_settings(env):
    token = (env.get('GUILDKIT_DISCORD_TOKEN') or '').strip()
    source = 'GUILDKIT_DISCORD_TOKEN'
    if not token and env.get('GUILDKIT_DISCORD_TOKEN_FILE'):
        path = Path(env['GUILDKIT_DISCORD_TOKEN_FILE'])
        try:
            token = path.read_text(encoding='utf-8').strip()
        except OSError:
            raise SettingsError('无法读取 GUILDKIT_DISCORD_TOKEN_FILE 指向的文件。') from None
        source = 'GUILDKIT_DISCORD_TOKEN_FILE'
    if not token:
        raise SettingsError('请设置 GUILDKIT_DISCORD_TOKEN（或 GUILDKIT_DISCORD_TOKEN_FILE）。')
    if any(c.isspace() for c in token) or len(token) < 30:
        raise SettingsError('Token 里有空白字符或太短，请重新完整复制（不要带引号和空格）。')
    guild = (env.get('GUILDKIT_DISCORD_GUILD') or '').strip()
    if not (guild.isdecimal() and 15 <= len(guild) <= 22):
        raise SettingsError('请设置 GUILDKIT_DISCORD_GUILD 为 Discord 服务器 ID（15–22 位数字）。')
    private = (env.get('GUILDKIT_DISCORD_PRIVATE') or 'dm').strip().lower()
    if private not in ('dm', 'channel'):
        raise SettingsError('GUILDKIT_DISCORD_PRIVATE 只能是 dm 或 channel。')
    channels = [c.strip() for c in (env.get('GUILDKIT_DISCORD_CHANNELS') or '').split(',') if c.strip()]
    if any(not (c.isdecimal() and 15 <= len(c) <= 22) for c in channels):
        raise SettingsError('GUILDKIT_DISCORD_CHANNELS 里应是频道 ID（15–22 位数字），多个用逗号分隔。')
    categories = [c.strip() for c in (env.get('GUILDKIT_DISCORD_CATEGORIES') or '').split(',') if c.strip()]
    if any(not (c.isdecimal() and 15 <= len(c) <= 22) for c in categories):
        raise SettingsError('GUILDKIT_DISCORD_CATEGORIES 里应是分类 ID（15–22 位数字），多个用逗号分隔。')
    # 按分类名称放行（不区分大小写），默认放行名叫 regear 的分类；设成空字符串表示不按名称放行
    names_raw = env.get('GUILDKIT_DISCORD_CATEGORY_NAMES')
    category_names = [n.strip() for n in (('regear' if names_raw is None else names_raw)).split(',') if n.strip()]
    return {'channels': channels, 'categories': categories, 'category_names': category_names, 'token': token, 'token_source': source, 'guild': guild, 'private': private,
            'db': (env.get('GUILDKIT_DISCORD_DB') or '').strip() or None,
            'giveaway_db': (env.get('GUILDKIT_DISCORD_GIVEAWAY_DB') or '').strip() or None,
            'wal': env.get('GUILDKIT_DB_WAL') == '1'}
