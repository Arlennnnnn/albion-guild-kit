"""运行全部测试：每个文件一个进程，各用临时数据目录，不联网、不碰 data/。"""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

APP = Path(__file__).resolve().parent.parent / 'app'


def go(path):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        env = {**os.environ, 'GUILDKIT_DATA': folder, 'GUILDKIT_CONFIG': str(APP.parent / 'config.example.toml'), 'PYTHONUTF8': '1'}
        code = 'import sys;sys.path.insert(0,%r);import unittest;unittest.main(module=%r,argv=["t"])' % (str(APP), path.stem)
        done = subprocess.run([sys.executable, '-c', code], cwd=folder, env=env, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=300)
    return path.stem, done.returncode, done.stderr


files = [p for p in sorted(APP.glob('test_*.py')) if p.name != 'test_scope.py']      # test_scope 是程序模块，不是测试
total = failed = 0
with ThreadPoolExecutor(min(6, os.cpu_count() or 2)) as pool:
    for name, status, output in pool.map(go, files):
        count = re.search(r'Ran (\d+) test', output)
        total += int(count[1]) if count else 0
        if status:
            failed += 1
            print('失败：' + name + '\n' + output[-1500:])
print('共 %d 项，%s' % (total, '%d 个文件有失败' % failed if failed else '全部通过'))
raise SystemExit(bool(failed))
