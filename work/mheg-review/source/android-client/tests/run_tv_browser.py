"""Run TV adapter behaviour in desktop Chromium; not an Android device test."""
import html
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

chrome = os.environ.get('CHROME_BIN') or shutil.which('google-chrome') or shutil.which('chromium')
if not chrome:
    raise SystemExit('SKIP: Chrome/Chromium unavailable (browser checks not run)')
total = 0
for name in ('tv_adapter.html', 'tv_login.html'):
    page = Path(__file__).with_name(name).as_uri()
    result = subprocess.run([chrome, '--headless', '--no-sandbox', '--disable-gpu',
                             '--dump-dom', '--virtual-time-budget=3000', page],
                            capture_output=True, text=True, timeout=30, check=True)
    reports = re.findall(r'<pre id="result">(.*?)</pre>', result.stdout)
    assert reports, f'{name} did not finish'
    report = json.loads(html.unescape(reports[-1]))
    assert not report['errors'], (name, report)
    total += report['checks']
    print(f"{name}: {report['checks']} assertions passed")
print(f"TV adapter browser fixtures: {total} assertions passed")
