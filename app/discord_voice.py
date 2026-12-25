"""Discord 语音在线：Discord 机器人进程把"谁在哪个语音频道"写进共用数据库，后台（KOOK 进程）排位时读出来，和 KOOK 状态合并。

只记语音频道里的人（Discord 默认权限就能看到）；"在线绿点"要开 Presence 特权，不做。
快照每 30 秒刷新一次、有人进出语音时立刻刷新；超过 MAX_AGE 秒没刷新（机器人掉线）就当作读不到，不拿旧名单误导排位。
"""
import json
import time

MAX_AGE = 120


def ensure(db):
    db.execute('CREATE TABLE IF NOT EXISTS discord_voice(id INTEGER PRIMARY KEY CHECK(id=1),data TEXT NOT NULL,at REAL NOT NULL)')
    db.commit()


def snapshot(guild):
    """{Discord 用户ID: 语音频道名}。用频道自带的 voice_states，不依赖成员缓存（不需要 Members 特权）。"""
    out = {}
    channels = list(getattr(guild, 'voice_channels', []) or []) + list(getattr(guild, 'stage_channels', []) or [])
    for channel in channels:
        for uid in (getattr(channel, 'voice_states', None) or {}):
            out[str(uid)] = str(getattr(channel, 'name', '') or '')
    return out


def save(db, mapping, now=None):
    ensure(db)
    with db:
        db.execute('INSERT OR REPLACE INTO discord_voice(id,data,at) VALUES(1,?,?)',
                   (json.dumps({str(k): str(v) for k, v in mapping.items()}, ensure_ascii=False), time.time() if now is None else now))


def load(db, now=None):
    """读快照：{Discord 用户ID: 频道名}；表不存在、没写过或超过 MAX_AGE 秒没刷新就返回 None。"""
    try:
        row = db.execute('SELECT data,at FROM discord_voice WHERE id=1').fetchone()
    except Exception:
        return None
    now = time.time() if now is None else now
    if not row or now - row[1] > MAX_AGE:
        return None
    try:
        data = json.loads(row[0])
    except ValueError:
        return None
    return {str(k): str(v) for k, v in data.items()} if isinstance(data, dict) else None
