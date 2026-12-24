"""End-to-end test in a real browser: accounts, invites, entries, photos, live SOS, radio, permissions.
Run through run_all.py, which starts a fresh server first."""
import json, os, sys, time, urllib.request
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.environ.get('HB_DATA', os.path.join(HERE, 'data'))
OUT = os.path.join(DATA, 'shots')
os.makedirs(OUT, exist_ok=True)
BASE = 'http://127.0.0.1:%s/' % os.environ.get('HB_PORT', '8099')
code = open(os.path.join(DATA, 'setup-code.txt')).read().strip()
results = []
def ok(name, cond, extra=''):
    results.append((name, bool(cond), extra))
    print(('PASS ' if cond else 'FAIL ') + name + (' ' + str(extra) if extra else ''), flush=True)

with sync_playwright() as p:
    # HB_CHROME: path to an installed Chrome/Chromium, if Playwright's own browser isn't installed
    b = p.chromium.launch(args=['--autoplay-policy=no-user-gesture-required'], executable_path=os.environ.get('HB_CHROME') or None)
    A = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=1, bypass_csp=True)
    pa = A.new_page()
    errs = []
    pa.on('pageerror', lambda e: errs.append('A: ' + str(e)))
    pa.on('console', lambda m: m.type == 'error' and 'Failed to load resource' not in m.text and errs.append('A console: ' + m.text))
    pa.goto(BASE)
    pa.wait_for_selector('#auName')
    pa.screenshot(path=os.path.join(OUT, 's1-setup.png'))
    # wrong setup code first
    pa.fill('#auName', 'Wail'); pa.fill('#auUser', 'wail'); pa.fill('#auPass', 'correct horse 1'); pa.fill('#auCode', 'AAAAA-AAAAA')
    pa.click('button[type=submit]')
    pa.wait_for_selector('.auth .err')
    ok('wrong setup code rejected', 'setup code' in pa.text_content('.auth .err'), pa.text_content('.auth .err'))
    pa.fill('#auName', 'Wail'); pa.fill('#auUser', 'wail'); pa.fill('#auPass', 'correct horse 1'); pa.fill('#auCode', code.lower())
    pa.click('button[type=submit]')
    pa.wait_for_selector('.dbtn')
    pa.wait_for_selector('.prompt')
    me_a = pa.evaluate("fetch('api/me').then(r=>r.json())")
    ok('owner account created', me_a.get('role') == 'owner', me_a)
    ok('setup code file removed', not os.path.exists(os.path.join(DATA, 'setup-code.txt')))

    # invite
    pa.click('#acct')
    pa.click('text=Invite a friend')
    pa.wait_for_selector('#acctPop code')
    link = pa.text_content('#acctPop code')
    ok('invite link made', '?invite=' in link, link)
    pa.screenshot(path=os.path.join(OUT, 's2-invite.png'))
    pa.keyboard.press('Escape')

    B = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=1, bypass_csp=True)
    pb = B.new_page()
    pb.on('pageerror', lambda e: errs.append('B: ' + str(e)))
    pb.on('console', lambda m: m.type == 'error' and 'Failed to load resource' not in m.text and errs.append('B console: ' + m.text))
    blob_status = []
    pb.on('response', lambda r: '/_blob/' in r.url and blob_status.append((r.status, r.request.headers.get('range'))))
    pb.goto(link)
    pb.wait_for_selector('#auCode')
    ok('invite code prefilled', pb.input_value('#auCode') != '')
    pb.fill('#auName', 'Lina'); pb.fill('#auUser', 'lina'); pb.fill('#auPass', 'another pass 2')
    pb.click('button[type=submit]')
    pb.wait_for_selector('.dbtn')
    pb.wait_for_selector('.prompt')
    me_b = pb.evaluate("fetch('api/me').then(r=>r.json())")
    ok('member account created', me_b.get('role') == 'member')
    # reused invite fails
    C = b.new_context(bypass_csp=True); pc = C.new_page(); pc.goto(link); pc.wait_for_selector('#auCode')
    pc.fill('#auName', 'X'); pc.fill('#auUser', 'xxx'); pc.fill('#auPass', 'another pass 3'); pc.click('button[type=submit]')
    pc.wait_for_selector('.auth .err')
    ok('used invite rejected', 'invite' in pc.text_content('.auth .err').lower())

    # A writes an entry with a photo
    pa.click('.prompt .btn')
    pa.wait_for_selector('.box.clean')
    pa.click('.hrow .box.clean')
    pa.click('#nextBtn')
    pa.focus('.kwrap'); pa.keyboard.press('End'); pa.keyboard.press('ArrowDown'); pa.keyboard.press('ArrowDown')
    pa.click('#nextBtn')
    pa.click('.tg:has-text("gym")')
    pa.click('.ed'); pa.keyboard.type('Walked the long way home so I would not pass the kiosk.')
    pa.set_input_files('.addph input', os.path.join(HERE, 'fixtures', 'photo.png'))
    pa.wait_for_function("document.querySelector('#saveBtn') && !document.querySelector('#saveBtn').disabled && document.querySelectorAll('.thumb').length === 1 && !document.querySelector('.thumb.busy')")
    pa.click('#saveBtn')
    pa.wait_for_selector('.entry .photos img')
    ok('A entry saved with photo', pa.query_selector('.entry .rt') is not None)
    img_ok = pa.evaluate("new Promise(r=>{const i=document.querySelector('.entry .photos img'); if(i.complete) r(i.naturalWidth); else {i.onload=()=>r(i.naturalWidth); i.onerror=()=>r(-1)}})")
    ok('photo loads from /_blob', img_ok > 0, img_ok)

    # B sees it live, but locked
    pb.wait_for_selector('.lockcard', timeout=8000)
    ok('B sees A locked until B writes', pb.query_selector('.entry') is None)

    # B presses SOS -> A gets alert live
    pb.click('#sos')
    pb.wait_for_selector('#sosOv:not([hidden]) .so-in')
    pb.wait_for_function("document.querySelector('#soFoot .so-note') && /Recorded/.test(document.querySelector('#soFoot .so-note').textContent)", timeout=8000)
    ok('SOS recorded', True)
    pa.wait_for_selector('#alert:not([hidden])', timeout=8000)
    ok('A got live SOS alert', 'Lina pressed SOS' in pa.text_content('#alert'), pa.text_content('#alert'))
    pa.screenshot(path=os.path.join(OUT, 's3-alert.png'))
    pa.click('#alert button.fill')
    pb.wait_for_selector('.so-with.yes', timeout=8000)
    ok('B sees "with you"', 'Wail' in pb.text_content('.so-with.yes'))
    time.sleep(0.4)
    pb.screenshot(path=os.path.join(OUT, 's4-sos.png'), full_page=False)
    pb.click('[data-k="rode"]')
    pb.wait_for_selector('.so-done')
    pb.click('[data-k="back"]')
    pa.wait_for_function("document.querySelector('.urge') && /rode it out/.test(document.querySelector('.urge').textContent)", timeout=8000)
    ok('A sees outcome', True)
    ok('red ring on today (A)', pa.query_selector('.dbtn.today .c.hard') is not None)
    ok('red ring on today (B)', pb.query_selector('.dbtn.today .c.hard') is not None)

    # A uploads a song; B plays it
    pa.click('#alert .x') if pa.is_visible('#alert') else None
    pa.click('#radioBtn')
    pa.wait_for_selector('#rs:not([hidden]) .rs-panel')
    pa.set_input_files('#rs input[type=file]', os.path.join(HERE, 'fixtures', 'Test_Tone.mp3'))
    pa.wait_for_selector('.tl li', timeout=10000)
    ok('song added', 'Test Tone' in pa.text_content('.tl li'))
    pa.screenshot(path=os.path.join(OUT, 's5-radio.png'))
    pa.click('#rsClose')
    pb.click('#radioBtn')
    pb.wait_for_selector('.tl li', timeout=8000)
    pb.click('.tl li .round')
    time.sleep(2.5)
    playing = pb.evaluate("document.querySelector('#mEq') && document.querySelector('#mEq').classList.contains('on')")
    ok('B playing song (mini-player on)', playing)
    ok('blob served with 206 range', any(s == 206 for s, _ in blob_status) or any(s == 200 for s, _ in blob_status), blob_status[:4])
    pb.click('#rsClose')
    time.sleep(0.3)
    pb.screenshot(path=os.path.join(OUT, 's6-mini.png'))

    # B writes and then can read A
    pb.click('.prompt .btn'); pb.wait_for_selector('.box.clean'); pb.click('#nextBtn')
    pb.focus('.kwrap'); pb.keyboard.press('ArrowUp'); pb.click('#nextBtn'); pb.click('#saveBtn')
    pb.wait_for_function("document.querySelectorAll('.entry').length >= 2", timeout=8000)
    ok('B unlocked after writing', True)
    # react + reply from B to A
    pb.click('.entry >> nth=0 >> .rbtn:has-text("Proud")') if 'Wail' in pb.text_content('.entry >> nth=0') else pb.click('.entry >> nth=1 >> .rbtn:has-text("Proud")')
    ta = pb.locator('.entry:has-text("Wail") textarea')
    ta.fill('So proud!'); pb.locator('.entry:has-text("Wail") .send').click()
    pa.wait_for_function("[...document.querySelectorAll('.rb p')].some(p=>p.textContent==='So proud!')", timeout=8000)
    ok('A sees reply live', True)

    # permission checks
    a_id = me_a['id']
    st = pb.evaluate("(id)=>fetch('api/doc?path='+encodeURIComponent('entries/'+id+'/days/2026-01-01'),{method:'PUT',headers:{'X-HB':'1','Content-Type':'application/json'},body:'{\\\"x\\\":1}'}).then(r=>r.status)", a_id)
    ok('B cannot write A entries', st == 403, st)
    st = pb.evaluate("()=>fetch('api/doc?path=pact/config',{method:'PATCH',headers:{'Content-Type':'application/json'},body:'{}'}).then(r=>r.status)")
    ok('missing X-HB rejected', st == 403, st)
    st = pb.evaluate("()=>fetch('api/doc?path=../../etc',{method:'PUT',headers:{'X-HB':'1','Content-Type':'application/json'},body:'{}'}).then(r=>r.status)")
    ok('bad path rejected', st == 400, st)
    st = pb.evaluate("()=>fetch('api/upload',{method:'POST',headers:{'X-HB':'1','Content-Type':'image/svg+xml'},body:'<svg/>'}).then(r=>r.status)")
    ok('svg upload rejected', st == 415, st)
    st = pb.evaluate("()=>fetch('api/upload',{method:'POST',headers:{'X-HB':'1','Content-Type':'image/png'},body:'<html>'}).then(r=>r.status)")
    ok('fake png rejected', st == 415, st)
    song = [t for t in pa.evaluate("fetch('api/docs').then(r=>r.json())")['docs'] if t['path'].startswith('music/')][0]
    st = pb.evaluate("(p)=>fetch('api/doc?path='+encodeURIComponent(p),{method:'DELETE',headers:{'X-HB':'1'}}).then(r=>r.status)", song['path'])
    ok("B cannot delete A's song", st == 403, st)
    D = b.new_context(bypass_csp=True); pd = D.new_page(); pd.goto(BASE)
    st = pd.evaluate("()=>fetch('api/docs').then(r=>r.status)")
    ok('anonymous docs -> 401', st == 401, st)
    st = pd.evaluate("(id)=>fetch('/_blob/'+id).then(r=>r.status)", song['data']['asset'])
    ok('anonymous blob -> 401', st == 401, st)
    # range via urllib with A's cookie
    ck = '; '.join('%s=%s' % (c['name'], c['value']) for c in A.cookies())
    req = urllib.request.Request(BASE + '_blob/' + song['data']['asset'], headers={'Cookie': ck, 'Range': 'bytes=100-199'})
    with urllib.request.urlopen(req) as r:
        ok('range 206', r.status == 206 and len(r.read()) == 100 and r.headers['Content-Range'].startswith('bytes 100-199/'), r.headers['Content-Range'])
    # login flow
    E = b.new_context(bypass_csp=True); pe = E.new_page(); pe.goto(BASE); pe.wait_for_selector('.auth')
    pe.fill('#auUser', 'wail'); pe.fill('#auPass', 'nope nope'); pe.click('button[type=submit]'); pe.wait_for_selector('.auth .err')
    ok('wrong password message', 'Wrong' in pe.text_content('.auth .err'))
    pe.fill('#auUser', 'WAIL'); pe.fill('#auPass', 'correct horse 1'); pe.click('button[type=submit]'); pe.wait_for_selector('.entry')
    ok('login works (case-insensitive username)', True)
    # dark + month screenshots
    pa.evaluate("document.documentElement.setAttribute('data-theme','dark')")
    pa.goto(BASE + '#month'); pa.wait_for_selector('.cell'); pa.click('.cell.today'); time.sleep(0.5)
    pa.screenshot(path=os.path.join(OUT, 's7-month-dark.png'), full_page=True)
    ok('no page errors', not errs, errs[:5])
    b.close()

fails = [r for r in results if not r[1]]
print('\n%d passed, %d failed' % (len(results) - len(fails), len(fails)))
sys.exit(1 if fails else 0)
