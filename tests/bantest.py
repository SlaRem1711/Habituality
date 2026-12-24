"""Password rules and IP blocking, by sending requests the way Tailscale forwards them.
Run through run_all.py, which starts a fresh server first."""
import json, os, subprocess, sys, urllib.request, urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.environ.get('HB_DATA', os.path.join(HERE, 'data'))
OUT = os.path.join(DATA, 'shots')
os.makedirs(OUT, exist_ok=True)
BASE = 'http://127.0.0.1:%s/' % os.environ.get('HB_PORT', '8099')
APP = os.path.join(ROOT, 'server.py')
ENV = dict(os.environ, HB_DATA=DATA)
res = []
def ok(name, cond, extra=''):
    res.append(bool(cond)); print(('PASS ' if cond else 'FAIL ') + name + (('  ' + str(extra)) if extra != '' else ''), flush=True)

def call(path, body, ip=None, xff=None):
    h = {'X-HB': '1', 'Content-Type': 'application/json'}
    if ip: h['X-Forwarded-For'] = ip
    if xff: h['X-Forwarded-For'] = xff
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode(), headers=h, method='POST')
    try:
        with urllib.request.urlopen(req) as r: return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())

def cli(*args):
    return subprocess.run([sys.executable, APP] + list(args), env=ENV, capture_output=True, text=True).stdout.strip()

code = open(os.path.join(DATA, 'setup-code.txt')).read().strip()
# password rules
for pw, want in [('short pass', 'at least 12'), ('password1234', 'common'), ('aaaaaaaaaaaaaa', 'repeats'),
                 ('1234567890123', 'sequence'), ('qwertzuiopasd', 'sequence'), ('wail-the-great-one', 'name'),
                 ('iloveyou1234!', 'common')]:
    st, j = call('api/signup', {'name': 'Wail', 'username': 'wail', 'password': pw, 'code': code}, ip='198.51.100.1')
    ok('weak password rejected: %-20s' % pw, st == 400 and want in j['message'].lower(), j['message'])
st, j = call('api/signup', {'name': 'Wail', 'username': 'wail', 'password': 'blue-kettle-rides-north', 'code': code}, ip='198.51.100.1')
ok('strong password accepted', st == 200, j)

# success resets the count
C = '192.0.2.77'
for i in range(5): call('api/login', {'username': 'wail', 'password': 'nope-nope-%d-xx' % i}, ip=C)
call('api/login', {'username': 'wail', 'password': 'blue-kettle-rides-north'}, ip=C)
ok('a correct login resets the count', C not in cli('bans'), cli('bans'))

# 10 wrong tries in a row from one address -> blocked
A = '203.0.113.7'
msgs = []
for i in range(10):
    st, j = call('api/login', {'username': 'wail2', 'password': 'guess-%d-aaaaaaa' % i}, ip=A)
    msgs.append((st, j['message']))
ok('tries 1-6 plain message', all(s == 400 and 'left' not in m for s, m in msgs[:6]), msgs[5])
ok('tries 7-9 warn how many are left', all('left before' in m for s, m in msgs[6:9]), msgs[8])
ok('10th try blocks', msgs[9][0] == 403 and A in msgs[9][1], msgs[9])
st, j = call('api/login', {'username': 'wail', 'password': 'blue-kettle-rides-north'}, ip=A)
ok('right password from blocked address still refused', st == 403, j['message'])
st, j = call('api/signup', {'name': 'X', 'username': 'xyz', 'password': 'green-lamp-walks-east', 'code': 'AAAAA-BBBBB'}, ip=A)
ok('signup from blocked address refused', st == 403)
st, j = call('api/login', {'username': 'wail', 'password': 'blue-kettle-rides-north'}, ip='192.0.2.50')
ok('other (clean) address can still log in', st == 200, j)
for i in range(3): st, j = call('api/login', {'username': 'wail2', 'password': 'other-%d-xxxxxxx' % i}, ip='192.0.2.51')
ok('name under attack: an address that already failed must wait', st == 429, j)

# spoofing: the visitor adds their own X-Forwarded-For; Tailscale overwrites it, but even appended we use the last one
st, j = call('api/login', {'username': 'wail', 'password': 'blue-kettle-rides-north'}, xff='192.0.2.99, ' + A)
ok('fake header in front does not help', st == 403)


# IPv6: two addresses in the same /64 share one count
for i in range(10):
    st, j = call('api/login', {'username': 'ghost6', 'password': 'v6-guess-%d-xxxx' % i}, ip='2001:db8:1:2::%x' % (i + 1))
ok('IPv6 neighbours in one /64 get blocked together', st == 403 and '2001:db8:1:2::/64' in j['message'], j['message'])

# wrong invite codes count too
D = '192.0.2.88'
for i in range(10):
    st, j = call('api/signup', {'name': 'Bot', 'username': 'bot%d' % i, 'password': 'green-lamp-walks-east', 'code': 'ZZZZZ-ZZZZ%d' % i}, ip=D)
ok('10 wrong invite codes block too', st == 403)

# direct local requests (no proxy header) are never blocked
for i in range(12): st, j = call('api/login', {'username': 'ghostlocal', 'password': 'local-%d-xxxxxxx' % i})
ok('no header (inside the container) never blocks', st in (400, 429), st)

# an address that keeps trying while told to wait ends up blocked too
for i in range(12): st, j = call('api/login', {'username': 'wail2', 'password': 'keep-%d-xxxxxxx' % i}, ip='192.0.2.52')
ok('trying on while told to wait leads to a block', st == 403, j['message'])
out = cli('bans'); print(out)
ok('bans lists the blocked addresses', 'BLOCKED' in out and A in out and '2001:db8:1:2::/64' in out)
print(cli('unban', A))
st, j = call('api/login', {'username': 'wail', 'password': 'blue-kettle-rides-north'}, ip=A)
ok('unban works right away', st == 200)
print(cli('unban', '2001:db8:1:2::abcd'))
st, j = call('api/login', {'username': 'wail', 'password': 'blue-kettle-rides-north'}, ip='2001:db8:1:2::5')
ok('unban by any address in the /64', st == 200)
print(cli('unban', 'all'))
ok('unban all clears the list', 'Nobody is blocked' in cli('bans'))
print('\n%d passed, %d failed' % (sum(res), len(res) - sum(res)))
sys.exit(1 if len(res) - sum(res) else 0)
