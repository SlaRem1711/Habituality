"""The 24 Dec 2026 update: replies to comments, the laughing reaction, notifications, install as an app.
Run through run_all.py, which starts a fresh server first."""
import json, os, re, struct, sys, time, http.cookiejar, urllib.request, urllib.error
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

def get(path):
    try:
        with urllib.request.urlopen(BASE + path) as r: return r.status, r.headers.get('Content-Type', ''), r.read()
    except urllib.error.HTTPError as e: return e.code, '', b''

# --- install as an app: what a phone fetches, without being signed in ---------------------------
st, ct, body = get('manifest.webmanifest')
man = json.loads(body)
ok('manifest is served without signing in', st == 200 and 'manifest+json' in ct)
ok('manifest has what Android needs', man['name'] == 'habituality' and man['display'] == 'standalone' and man['start_url'] == '/' and {'192x192', '512x512'} <= {i['sizes'] for i in man['icons']})
sizes = []
for i in man['icons'] + [{'src': '/icons/apple-touch-icon.png', 'sizes': '180x180'}]:
    st, ct, png = get(i['src'].lstrip('/'))
    sizes.append(st == 200 and ct == 'image/png' and '%dx%d' % struct.unpack('>II', png[16:24]) == i['sizes'])
ok('every icon exists in the size it claims', all(sizes), sizes)
ok('nothing else is served from the icons folder', get('icons/../server.py')[0] == 404 and get('icons/%2e%2e/server.py')[0] == 404 and get('icons/x.png')[0] == 404)
page = get('')[2].decode()
ok('page links manifest and iPhone icon', 'rel="manifest"' in page and 'rel="apple-touch-icon"' in page and 'apple-mobile-web-app-title' in page)

# --- three people -------------------------------------------------------------------------------
code = open(os.path.join(DATA, 'setup-code.txt')).read().strip()
a, acj = client(); a('POST', 'api/signup', {'name': 'Wail', 'username': 'wail', 'password': 'blue-kettle-rides-north', 'code': code})
people = {}
for nm, un in (('Lina', 'lina'), ('John', 'john')):
    c, cj = client(); c('POST', 'api/signup', {'name': nm, 'username': un, 'password': 'green-lamp-walks-east', 'code': a('POST', 'api/invites', {})[1]['code']})
    people[nm] = (c, cj, c('GET', 'api/me')[1]['id'])
b, bcj, B = people['Lina']; j, jcj, J = people['John']; A = a('GET', 'api/me')[1]['id']
now = datetime.now().astimezone()
live = lambda: datetime.now().astimezone()
day = lambda n: (now - timedelta(days=n)).strftime('%Y-%m-%d')
eve = lambda n: (now - timedelta(days=n)).replace(hour=20, minute=0, second=0, microsecond=0)
def months_back(n):
    y, m = now.year, now.month - n
    while m < 1: y, m = y - 1, m + 12
    return '%04d-%02d-%02d' % (y, m, min(now.day, 28))
OLD = months_back(6)
T, Y, Y2 = day(0), day(1), day(2)
long_ago = (now - timedelta(days=200)).isoformat()
for c, uid in ((a, A), (b, B), (j, J)):
    seen = {} if c is a else {'notifSeen': long_ago}
    c('PUT', 'api/doc?path=people/' + uid, dict({'joined': '2026-01-01T09:00:00Z', 'habits': ['smoking']}, **seen))
def entry(c, uid, date, text, at):
    c('PUT', 'api/doc?path=entries/%s/days/%s' % (uid, date), {'date': date, 'habits': {'smoking': 'clean'}, 'habitNames': {'smoking': 'Smoking'}, 'mood': 7, 'tags': [], 'html': '<p>%s</p>' % text, 'photos': [], 'at': at.isoformat(), 'updatedAt': at.isoformat()})
def reply(c, uid, rid, to, date, text, at, **more):
    return c('PUT', 'api/doc?path=entries/%s/replies/%s' % (uid, rid), dict({'to': to, 'date': date, 'text': text, 'at': at.isoformat()}, **more))[0]
def react(c, uid, to, date, kind, at):
    c('PUT', 'api/doc?path=entries/%s/reactions/%s~%s~%s' % (uid, to, date, kind), {'to': to, 'date': date, 'kind': kind, 'at': at.isoformat()})
entry(a, A, OLD, 'Wail half a year ago', now - timedelta(days=180))
entry(a, A, Y, 'Wail yesterday', eve(1)); entry(a, A, T, 'Wail today', now - timedelta(hours=1))
entry(b, B, Y, 'Lina yesterday', eve(1)); entry(b, B, T, 'Lina today', now - timedelta(hours=1))
entry(j, J, Y2, 'John two days ago', eve(2))
reply(b, B, 'c1', A, Y, 'The after-lunch one is the worst', eve(1) + timedelta(minutes=5))

with sync_playwright() as p:
    br = p.chromium.launch(executable_path=os.environ.get('HB_CHROME') or None)
    errs = []
    def page_for(cj, ua=None, width=390):
        c = br.new_context(viewport={'width': width, 'height': 844}, bypass_csp=True, user_agent=ua, has_touch=True)
        c.route('https://fonts.googleapis.com/**', lambda r: r.fulfill(status=200, content_type='text/css', body=''))
        c.add_cookies([{'name': k.name, 'value': k.value, 'url': BASE} for k in cj])
        pg = c.new_page()
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.on('console', lambda m: m.type == 'error' and 'Failed to load resource' not in m.text and errs.append(m.text))
        pg.goto(BASE); pg.wait_for_selector('.dbtn')
        pg.wait_for_function("!document.querySelector('.empty') || !/Opening/.test(document.querySelector('.empty').textContent)")
        return pg
    def open_day(pg, date):
        pg.goto(BASE + '#month'); pg.wait_for_selector('.mh')
        if pg.query_selector('.mh .btn'): pg.click('.mh .btn')   # "Today": back from an older month
        for _ in range(8):
            if pg.query_selector('.cell[data-date="%s"]' % date): break
            pg.click('.mh .round[aria-label="Previous month"]'); time.sleep(0.05)
        if pg.get_attribute('.cell[data-date="%s"]' % date, 'aria-pressed') != 'true': pg.click('.cell[data-date="%s"]' % date)
        pg.wait_for_selector('.expand .thread'); time.sleep(0.25)
    def settle(pg, js, t=8000): pg.wait_for_function(js, timeout=t)
    badge = lambda pg: pg.evaluate("(document.querySelector('#acct .n')||{}).textContent || ''")

    # first open after the update: history is listed, but doesn't count as new
    pa = page_for(acj)
    time.sleep(0.8)
    ok('first open after the update: no pile of old notifications', badge(pa) == '', badge(pa))
    ok('that moment is remembered on the server', any(d['path'] == 'people/' + A and d['data'].get('notifSeen') for d in a('GET', 'api/docs')[1]['docs']))

    # --- replies to comments
    open_day(pa, Y)
    mine = '.expand .entry[data-e="%s~%s"]' % (A, Y)
    pa.click(mine + ' .ract button')
    ok('Reply aims the box at that person', 'Replying to Lina' in pa.text_content(mine + ' .rc-re') and pa.evaluate("document.activeElement.tagName") == 'TEXTAREA')
    pa.click(mine + ' .rc-re button')
    ok('the x goes back to a normal comment', pa.is_hidden(mine + ' .rc-re'))
    pa.click(mine + ' .ract button'); pa.fill(mine + ' textarea', 'Same, I went for a walk'); pa.click(mine + ' .send', delay=160)
    settle(pa, "document.querySelectorAll('.kid').length === 1")
    docs = {d['path']: d['data'] for d in a('GET', 'api/docs')[1]['docs']}
    sent = [d for q, d in docs.items() if q.startswith('entries/%s/replies/' % A)]
    ok('the reply is stored under Lina’s comment', len(sent) == 1 and sent[0].get('parent') == B + '~c1' and sent[0].get('re') == B, sent)
    ok('it sits indented under the comment', pa.evaluate("document.querySelector('.kid .rb').getBoundingClientRect().left - document.querySelector('.top-c .rb').getBoundingClientRect().left") >= 30)
    ok('thread opens after sending, and offers to hide', pa.text_content(mine + ' .fold') == 'Hide reply')
    pa.click(mine + ' .fold')
    ok('folded: dash line says how many', pa.text_content(mine + ' .fold') == 'View 1 reply' and pa.query_selector('.kid') is None)

    # John answers Wail's reply: stays under the same comment, starts with @Wail
    pj = page_for(jcj); open_day(pj, Y)
    ok('John hasn’t written since: the whole day is locked', pj.query_selector('.lockcard') is not None and pj.query_selector('.ract') is None)
    entry(j, J, T, 'John today', now); settle(pj, "document.querySelector('.fold')")
    ok('threads start folded', pj.text_content(mine + ' .fold') == 'View 1 reply')
    pj.click(mine + ' .fold'); pj.click(mine + ' .kid .ract button'); pj.fill(mine + ' textarea', 'Take me with you'); pj.click(mine + ' .send')
    settle(pj, "document.querySelectorAll('.kid').length === 2")
    ok('answering a reply stays one level deep and names the person', pj.text_content('.kid:last-child .rb p') == '@Wail Take me with you', pj.text_content('.kid:last-child .rb p'))
    settle(pa, "/View 2 replies/.test((document.querySelector('.fold')||{}).textContent)")
    ok('Wail’s page updates live to “View 2 replies”', True)
    pj.screenshot(path=os.path.join(OUT, 'n1-thread.png'), full_page=True)

    # --- notifications
    settle(pa, "document.querySelector('#acct .n')")
    ok('Wail’s letter shows 1', badge(pa) == '1', badge(pa))
    reply(b, B, 'c2', A, OLD, 'Look how far you came', live()); react(b, B, A, Y, 'haha', live())
    react(j, J, A, Y, 'haha', live()); react(j, J, A, Y, 'proud', live()); react(j, J, A, Y, 'same', live())
    reply(j, J, 'c3', B, Y, 'Not for Wail', live()); react(j, J, B, Y, 'hug', live())
    settle(pa, "(document.querySelector('#acct .n')||{}).textContent === '4'")
    ok('two or more reactions from one person count once', True)
    pa.click('#acct'); pa.wait_for_selector('#nList li button')
    lines = [re.sub(r'\s+', ' ', x.text_content()).strip() for x in pa.query_selector_all('#nList li button > span:nth-child(2)')]
    has = lambda t: any(t in x for x in lines)
    ok('“replied to your comment on your post from yesterday”', has('John replied to your comment on your post from yesterday'), lines)
    ok('“commented on your post from 6 months ago”', has('Lina commented on your post from 6 months ago'))
    ok('one reaction is named', has('Lina reacted HHHHHHHHHHHH to your post from yesterday'))
    ok('several are “Multiple reactions from John”', has('Multiple reactions from John to your post from yesterday') and sum('John' in x and 'reaction' in x.lower() for x in lines) == 1)
    ok('other people’s business isn’t listed', not has('Not for Wail') and not has('Lina’s post'))
    ok('new ones have a dot, old ones don’t', pa.evaluate("document.querySelectorAll('#nList .d').length") == 4 and len(lines) == 5, len(lines))
    pa.screenshot(path=os.path.join(OUT, 'n2-list.png'))
    ok('count disappears once you look', badge(pa) == '')
    time.sleep(0.5); pa.reload(); pa.wait_for_selector('.cell'); time.sleep(0.8)
    pa2 = page_for(acj); time.sleep(0.8)
    ok('and stays gone, also on another device', badge(pa) == '' and badge(pa2) == '')
    pa2.context.close()

    # tapping goes to the exact comment
    pa.click('#acct'); pa.click('#nList button:has-text("replied to your comment")')
    settle(pa, "document.querySelector('.kid .hit')")
    ok('tapping a reply opens its thread and shows it', 'Take me with you' in pa.text_content('.kid .hit') and pa.evaluate("(()=>{const r=document.querySelector('.kid .hit').getBoundingClientRect(); return r.top>0 && r.bottom<innerHeight})()"))
    ok('menu closed', pa.is_hidden('#acctPop'))
    pa.evaluate('window.scrollTo(0,0)'); pa.click('#acct'); pa.click('#nList button:has-text("6 months ago")'); pa.wait_for_selector('.expand .hit')
    ok('tapping an old one jumps to that month', pa.evaluate("document.querySelector('.cell[aria-pressed=true]').dataset.date") == OLD and 'Look how far you came' in pa.text_content('.expand .hit'))

    # a comment that arrives while you're typing still shows up in the count, and your text stays
    open_day(pa, Y); pa.click(mine + ' textarea'); pa.keyboard.type('half a tho')
    reply(b, B, 'c5', A, Y, 'Ping', live()); settle(pa, "(document.querySelector('#acct .n')||{}).textContent === '1'")
    ok('typing isn’t interrupted by a new comment', pa.input_value(mine + ' textarea') == 'half a tho' and pa.evaluate("document.activeElement.tagName") == 'TEXTAREA')

    # locked: Lina's text must not leak through the list
    c, ccj = client(); c('POST', 'api/signup', {'name': 'Sam', 'username': 'samy', 'password': 'green-lamp-walks-east', 'code': a('POST', 'api/invites', {})[1]['code']})
    C = c('GET', 'api/me')[1]['id']
    c('PUT', 'api/doc?path=people/' + C, {'joined': '2026-01-01T09:00:00Z', 'habits': ['smoking'], 'notifSeen': long_ago})
    entry(c, C, Y2, 'Sam two days ago', eve(2)); reply(b, B, 'c4', C, Y2, 'Secret words', live())
    ps = page_for(ccj); ps.wait_for_selector('#acct .n'); ps.click('#acct'); ps.wait_for_selector('#nList button')
    t = re.sub(r'\s+', ' ', ps.text_content('#nList'))
    ok('locked comment: you see who, not what', 'Lina commented on your post from 2 days ago' in t and 'Secret words' not in t and 'Write today’s entry' in t, t)
    ps.click('#nList button'); ps.wait_for_selector('.rb-lock')
    ok('a locked comment has no Reply button', ps.query_selector('.ract') is None)
    ps.context.close()

    # deleting a comment keeps the answers
    b('DELETE', 'api/doc?path=entries/%s/replies/c1' % B); open_day(pj, Y)
    settle(pj, "document.querySelector('.rb-gone')")
    ok('deleted comment: the answers stay', 'This comment was deleted' in pj.text_content(mine) and pj.evaluate("document.querySelectorAll('.kid').length") == 2)
    ok('nobody can write a reply in someone else’s name', reply(b, A, 'fake', A, Y, 'x', now) == 403)

    # --- laughing reaction
    lina = '.expand .entry[data-e="%s~%s"]' % (B, Y)
    pj.click(lina + ' .rbtn[aria-label^="Laughing"]'); pj.wait_for_selector(lina + ' .rbtn[aria-label^="Laughing"][aria-pressed=true]')
    ok('laughing reaction works', pj.text_content(lina + ' .rbtn[aria-label^="Laughing"]') == 'HHHHHHHHHHHH1', pj.text_content(lina + ' .rbtn[aria-label^="Laughing"]'))
    ok('reactions stay inside the card at 390px', pj.evaluate("document.documentElement.scrollWidth") <= 390)

    # --- install button
    for name, ua, want in (('iPhone', 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_5 like Mac OS X) AppleWebKit/605.1.15 Version/18.5 Mobile/15E148 Safari/604.1', 'Add to Home Screen'),
                           ('Android', 'Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 Chrome/140.0.0.0 Mobile Safari/537.36', 'Install app')):
        q = page_for(acj, ua); q.click('#acct'); q.click('#installBtn')
        ok('%s gets its own install steps' % name, want in q.text_content('.isteps'), q.text_content('.isteps')[:60])
        q.screenshot(path=os.path.join(OUT, 'n3-install-%s.png' % name.lower())); q.context.close()
    q = page_for(acj); q.evaluate("(()=>{const e=new Event('beforeinstallprompt'); e.prompt=()=>{window.__asked=true; return Promise.resolve()}; window.dispatchEvent(e)})()")
    q.click('#acct'); q.click('#installBtn')
    ok('where the browser offers it, one tap opens the install window', q.evaluate('window.__asked') is True and q.is_hidden('.isteps'))
    q.click('#themeMenu'); before = q.evaluate("[...document.querySelectorAll('meta[name=theme-color]')].map(m=>m.content)")
    ok('phone status bar follows night mode', len(set(before)) == 1, before)
    q.context.close()
    q = br.new_context(viewport={'width': 320, 'height': 640}, bypass_csp=True); q.add_cookies([{'name': k.name, 'value': k.value, 'url': BASE} for k in bcj])
    q = q.new_page(); q.goto(BASE); q.wait_for_selector('#acct .n'); q.click('#acct'); q.wait_for_selector('#nList button')
    ok('list fits a 320px phone', q.evaluate('document.documentElement.scrollWidth') <= 320); q.screenshot(path=os.path.join(OUT, 'n4-320.png'))
    ok('no page errors', not errs, errs[:5])
    br.close()

fails = [r for r in results if not r[1]]
print('\n%d passed, %d failed' % (len(results) - len(fails), len(fails)))
sys.exit(1 if fails else 0)
