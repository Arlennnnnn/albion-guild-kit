import sqlite3
import unittest
from types import SimpleNamespace

import discord_voice


class DiscordVoice(unittest.TestCase):
    def test_snapshot_save_load_and_expiry(self):
        guild = SimpleNamespace(voice_channels=[SimpleNamespace(name='作战语音', voice_states={111: object(), 222: object()})],
                                stage_channels=[SimpleNamespace(name='舞台', voice_states={333: object()})])
        snap = discord_voice.snapshot(guild)
        self.assertEqual(snap, {'111': '作战语音', '222': '作战语音', '333': '舞台'})
        db = sqlite3.connect(':memory:')
        self.assertIsNone(discord_voice.load(db))                      # 表还没有
        discord_voice.save(db, snap, now=1000)
        self.assertEqual(discord_voice.load(db, now=1050), snap)
        self.assertIsNone(discord_voice.load(db, now=1000 + discord_voice.MAX_AGE + 1))     # 机器人掉线太久：当作读不到


if __name__ == '__main__':
    unittest.main()
