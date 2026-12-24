"""The 23 Nov 2026 update: what's new, days that stay open, locked replies, "12h ago" times, night mode in the menu.
Run through run_all.py, which starts a fresh server first."""
import json, os, re, sys, time, http.cookiejar, urllib.request, urllib.error
from datetime import datetime, timedelta
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.environ.get('HB_DATA', os.path.join(HERE, 'data'))
OUT = os.path.join(DATA, 'shots')
os.makedirs(OUT, exist_ok=True)
BASE = 'http://127.0.0.1:%s/' % os.environ.get('HB_PORT', '8099')
results = []
def ok(name, cond, extra=''):
    results.append((name, bool(cond), extra))
    print(('PASS ' if cond else 'FAIL ') + name + (' ' + str(extra) if extra else ''), flush=True)

def client():
    cj = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    def call(method, path, body=None):
        req = urllib.request.Request(BASE + path, data=None if body is None else json.dumps(body).encode(), method=method,
                                     headers={'X-HB': '1', 'Content-Type': 'application/json'})
        try:
            with op.open(req) as r: return r.status, json.loads(r.read() or b'{}')
        except urllib.error.HTTPError as e: return e.code, json.loads(e.read() or b'{}')
    return call, cj

# --- two people, set up through the API -------------------------------------------------------
code = open(os.path.join(DATA, 'setup-code.txt')).read().strip()
a, acj = client()
a('POST', 'api/signup', {'name': 'Wail', 'username': 'wail', 'password': 'blue-kettle-rides-north', 'code': code})
inv = a('POST', 'api/invites', {})[1]['code']
b, bcj = client()
b('POST', 'api/signup', {'name': 'Lina', 'username': 'lina', 'password': 'green-lamp-walks-east', 'code': inv})
A = a('GET', 'api/me')[1]['id']; B = b('GET', 'api/me')[1]['id']
a('PUT', 'api/doc?path=people/' + A, {'joined': '2026-11-01T09:00:00Z', 'habits': ['smoking']})
b('PUT', 'api/doc?path=people/' + B, {'joined': '2026-11-01T10:00:00Z', 'habits': ['smoking']})

now = datetime.now().astimezone()
iso = lambda d: d.isoformat()
day = lambda n: (now - timedelta(days=n)).strftime('%Y-%m-%d')
at_evening = lambda n: (now - timedelta(days=n)).replace(hour=20, minute=0, second=0, microsecond=0)
T, Y, Y2 = day(0), day(1), day(2)

def entry(call, uid, date, text, at):
    st, _ = call('PUT', 'api/doc?path=entries/%s/days/%s' % (uid, date), {
        'date': date, 'habits': {'smoking': 'clean'}, 'habitNames': {'smoking': 'Smoking'}, 'mood': 7, 'tags': [],
        'html': '<p>%s</p>' % text, 'photos': [], 'at': iso(at), 'updatedAt': iso(at)})
    return st
def reply(call, uid, rid, to, date, text, at):
    return call('PUT', 'api/doc?path=entries/%s/replies/%s' % (uid, rid), {'to': to, 'date': date, 'text': text, 'at': iso(at)})[0]

# Wail last wrote two days ago. Lina wrote two days ago, yesterday and today.
entry(a, A, Y2, 'Wail two days ago', at_evening(2))
entry(b, B, Y2, 'Lina two days ago', at_evening(2) + timedelta(minutes=20))
entry(b, B, Y, 'Lina yesterday', at_evening(1))
entry(b, B, T, 'Lina today', now - timedelta(minutes=30))
# Lina's replies on Wail's entry from two days ago: one sent that evening, one sent just now
reply(b, B, 'old', A, Y2, 'Sent the same evening', at_evening(2) + timedelta(hours=1))
reply(b, B, 'new', A, Y2, 'Sent just now', now - timedelta(seconds=20))

def fonts_blocked(route): route.fulfill(status=200, content_type='text/css', body='')

with sync_playwright() as p:
    br = p.chromium.launch(executable_path=os.environ.get('HB_CHROME') or None)
    errs = []
    def page(cj, width=390):
        c = br.new_context(viewport={'width': width, 'height': 844}, device_scale_factor=1, bypass_csp=True)
        c.route('https://fonts.googleapis.com/**', fonts_blocked)
        c.add_cookies([{'name': k.name, 'value': k.value, 'url': BASE} for k in cj])
        pg = c.new_page()
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.on('console', lambda m: m.type == 'error' and 'Failed to load resource' not in m.text and errs.append(m.text))
        pg.goto(BASE); pg.wait_for_selector('.dbtn')
        pg.wait_for_function("!document.querySelector('.empty') || !/Opening/.test(document.querySelector('.empty').textContent)")
        return pg
    def open_day(pg, date):
        pg.goto(BASE + '#month'); pg.wait_for_selector('.cell')
        if not pg.query_selector('.cell[data-date="%s"]' % date):
            pg.click('.mh .round[aria-label="Previous month"]'); pg.wait_for_selector('.cell[data-date="%s"]' % date)
        if pg.get_attribute('.cell[data-date="%s"]' % date, 'aria-pressed') != 'true':
            pg.click('.cell[data-date="%s"]' % date)
        pg.wait_for_selector('.expand .thread')
        time.sleep(0.2)
        return pg.query_selector('.expand')

    pa = page(acj)

    # 1. what's new
    ok('what’s new button sits left of the radio', pa.evaluate("document.querySelector('#newsBtn').nextElementSibling.id") == 'radioBtn')
    ok('unread dot before opening', pa.query_selector('#newsBtn .dot') is not None)
    pa.click('#newsBtn'); pa.wait_for_selector('#cl:not([hidden]) .cl')
    txt = pa.text_content('#cl')
    ok('what’s new lists the newest update first', pa.text_content('#cl .cl .cl-h').startswith('24 December'), pa.text_content('#cl .cl .cl-h'))
    ok('technical changes appear only as “QOL update”', 'QOL update' in txt and not re.search(r'server|CSS|API|SQLite|localStorage|bug', txt, re.I))
    pa.screenshot(path=os.path.join(OUT, 'u1-news.png'))
    pa.keyboard.press('Escape')
    ok('Escape closes it', pa.is_hidden('#cl'))
    ok('dot gone after opening', pa.query_selector('#newsBtn .dot') is None)
    pa.reload(); pa.wait_for_selector('.dbtn')
    ok('dot stays gone after reload', pa.query_selector('#newsBtn .dot') is None)

    # night mode moved into the account menu once signed in
    ok('night mode not in the header when signed in', pa.is_hidden('#theme'))
    pa.click('#acct'); pa.wait_for_selector('#themeMenu')
    before = pa.evaluate("getComputedStyle(document.body).backgroundColor")
    pa.click('#themeMenu'); time.sleep(0.2)
    ok('night mode switch in the menu changes the theme', pa.evaluate("getComputedStyle(document.body).backgroundColor") != before)
    pa.click('#themeMenu svg')
    ok('menu stays open after switching (tap on the icon)', pa.is_visible('#acctPop'))
    pa.keyboard.press('Escape')

    # header fits on small phones
    for w in (390, 360, 320):
        pw = page(acj, w)
        gap = pw.evaluate("(()=>{const b=document.querySelector('.brand'); const first=[...document.querySelectorAll('.htools > *')].find(e=>!e.hidden); return first.getBoundingClientRect().left - (b.getBoundingClientRect().left + b.scrollWidth)})()")
        ok('header fits at %dpx (no overlap with the name)' % w, gap >= 4 and pw.evaluate('document.documentElement.scrollWidth') <= w, round(gap))
        pw.context.close()

    # 2. days up to my last entry stay open, later days stay locked
    ex = open_day(pa, Y2)
    ok('two days ago (my last entry): Lina’s entry is open', 'Lina two days ago' in ex.text_content() and ex.query_selector('.lockcard') is None)
    ex = open_day(pa, Y)
    ok('yesterday (after my last entry): Lina’s entry is locked', ex.query_selector('.lockcard') is not None and 'Lina yesterday' not in ex.text_content())
    ex = open_day(pa, T)
    ok('today: Lina’s entry is locked', ex.query_selector('.lockcard') is not None and 'Lina today' not in ex.text_content())
    ok('lock line keeps the icon beside the words', pa.evaluate("(()=>{const l=document.querySelector('.expand .lockline'); const i=l.querySelector('svg').getBoundingClientRect(), t=l.querySelector('.ll-t').getBoundingClientRect(); return i.right <= t.left && i.top < t.bottom && t.top < i.bottom})()"))

    # 3. replies are locked by the day they were sent
    ex = open_day(pa, Y2)
    txt = ex.text_content()
    ok('reply sent that evening is readable', 'Sent the same evening' in txt)
    ok('reply sent today is hidden', 'Sent just now' not in txt and ex.query_selector('.rb-lock') is not None)
    ok('hidden reply shows who and when, plus a lock line', 'Lina' in ex.query_selector('.rb-lock').text_content() and '1 new reply' in ex.text_content())
    pa.screenshot(path=os.path.join(OUT, 'u2-locked-reply.png'), full_page=True)

    # Lina always sees her own reply
    pb = page(bcj)
    ex = open_day(pb, Y2)
    ok('the sender always sees her own reply', 'Sent just now' in ex.text_content())
    pb.context.close()

    # Wail writes today: everything opens
    entry(a, A, T, 'Wail today', now)
    pa.reload(); pa.wait_for_selector('.cell')
    ex = open_day(pa, Y)
    ok('after writing today, yesterday opens', 'Lina yesterday' in ex.text_content() and ex.query_selector('.lockcard') is None)
    ex = open_day(pa, Y2)
    ok('after writing today, the new reply opens', 'Sent just now' in ex.text_content() and ex.query_selector('.rb-lock') is None)

    # 4. "ago" times on replies
    agos = [t.text_content() for t in ex.query_selector_all('.rb-h time')]
    ok('replies show “… ago” instead of a clock time', len(agos) == 2 and all(re.fullmatch(r'just now|\d+(m|h|d|w|mo|y) ago', t) for t in agos) and not any(re.search(r'\d\d:\d\d', t) for t in agos), agos)
    ok('reply sent seconds ago says “just now”', 'just now' in agos, agos)
    ok('older reply counts days or hours', any(re.fullmatch(r'\d+[hd] ago', t) for t in agos), agos)
    ok('exact time on hover', all(re.search(r'\d\d:\d\d', t.get_attribute('title') or '') for t in ex.query_selector_all('.rb-h time')))
    ok('entries keep their clock time', re.search(r'wrote .*\d\d:\d\d', ex.text_content()) is not None)
    pa.screenshot(path=os.path.join(OUT, 'u3-open.png'), full_page=True)
    ok('no page errors', not errs, errs[:5])
    br.close()

fails = [r for r in results if not r[1]]
print('\n%d passed, %d failed' % (len(results) - len(fails), len(fails)))
sys.exit(1 if fails else 0)
