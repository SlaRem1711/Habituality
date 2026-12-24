"""Runs each test against a fresh server with empty data.

    pip install playwright && python3 -m playwright install chromium
    python3 tests/run_all.py
"""
import os, shutil, subprocess, sys, time, urllib.request, urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PORT = os.environ.get('HB_PORT', '8099')
DATA = os.path.join(HERE, 'data')
TESTS = ['bantest.py', 'e2e.py', 'updates.py', 'social.py']


def wait_up():
    for _ in range(50):
        try:
            urllib.request.urlopen('http://127.0.0.1:%s/api/me' % PORT, timeout=1)
        except urllib.error.HTTPError:
            return True          # 401 means it's up
        except OSError:
            time.sleep(0.2)
    return False


failed = []
for test in TESTS:
    shutil.rmtree(DATA, ignore_errors=True)
    os.makedirs(DATA)
    env = dict(os.environ, HB_DATA=DATA, HB_PORT=PORT, HB_SECURE='0')
    log = open(os.path.join(DATA, 'server.log'), 'w')
    srv = subprocess.Popen([sys.executable, os.path.join(ROOT, 'server.py')], env=env, stdout=log, stderr=log)
    try:
        if not wait_up():
            print('server did not start, see tests/data/server.log')
            failed.append(test)
            continue
        print('\n=== %s ===' % test, flush=True)
        if subprocess.run([sys.executable, os.path.join(HERE, test)], env=env).returncode:
            failed.append(test)
    finally:
        srv.terminate()
        srv.wait()
print('\nAll tests passed.' if not failed else '\nFailed: ' + ', '.join(failed))
sys.exit(1 if failed else 0)
