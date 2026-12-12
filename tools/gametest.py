"""Plays the in-game page (assets/magelight/Hearthwall/views/wall) headless with a stand-in for Magelight UI:
the plugin's side of the bridge is faked (window.magelight.send records what the page asks of Hearthwall.dll).
python3 tools/gametest.py http://localhost:PORT/assets/magelight/Hearthwall/views/wall/index.html OUTDIR"""
import json, re, sys, random
from playwright.sync_api import sync_playwright
sys.path.insert(0, __file__.rsplit('/', 1)[0])
url, outdir = sys.argv[1:3]
R = json.load(open(__file__.rsplit('/', 2)[0] + '/data/runes.min.json'))
DIG = ['AA', 'EI', 'II', 'AH', 'UU', 'UR', 'IR', 'OO', 'EY']
def spell(w):
    o, i = [], 0
    while i < len(w):
        if w[i:i + 2] in DIG: o.append(w[i:i + 2]); i += 2
        else: o.append(w[i]); i += 1
    return o
def layout(word):
    ids = spell(word); gap = .26; tw = sum(R[i]['w'] for i in ids) + gap * (len(ids) - 1)
    hp = min(300, 1180 / tw); top = 395 - hp / 2; x = 960 - tw * hp / 2; out = []
    for i in ids: ox = x + R[i]['w'] * hp / 2; x += (R[i]['w'] + gap) * hp; out.append((i, ox, top, hp))
    return out
errs = []
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 1600, 'height': 900})
    pg.on('console', lambda m: m.type in ('error', 'warning') and errs.append(m.text)); pg.on('pageerror', lambda e: errs.append('PAGEERROR ' + str(e)))
    pg.add_init_script("window.__m=[];window.magelight={send:(n,t)=>window.__m.push([n,JSON.parse(t)])};")
    pg.goto(url); pg.wait_for_timeout(700)
    msgs = lambda: pg.evaluate("window.__m.splice(0)")
    print('on load', msgs())
    pg.evaluate("hwStart(%s)" % json.dumps({'wall': {'loc': 'Bleak Falls Barrow', 'w': 'FUS', 'm': 'Force', 's': 'Unrelenting Force', 'n': 1, 'voice': True},
        'codex': [['S', 2]], 'opts': {'guides': True, 'fill': True, 'trace': 'glow', 'amb': 'whisper'}}))
    pg.wait_for_timeout(600); print('on start', msgs()); pg.screenshot(path=f'{outdir}/g1_start.png')
    box = pg.locator('#cv').bounding_box(); sx = lambda x: box['x'] + x / 1920 * box['width']; sy = lambda y: box['y'] + y / 1080 * box['height']
    rng = random.Random(3)
    for rid, ox, top, hp in layout('FUS'):
        for s in R[rid]['s']:
            if s['t'] == 'd': pg.mouse.click(sx(ox + s['c'][0] * hp), sy(top + s['c'][1] * hp)); pg.wait_for_timeout(60); continue
            pts = [(ox + s['p'][i] * hp, top + s['p'][i + 1] * hp) for i in range(0, len(s['p']), 2)]
            pg.mouse.move(sx(pts[0][0]), sy(pts[0][1])); pg.mouse.down()
            for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
                for k in range(1, 5): pg.mouse.move(sx(x1 + (x2 - x1) * k / 4 + rng.uniform(-2, 2)), sy(y1 + (y2 - y1) * k / 4 + rng.uniform(-2, 2))); pg.wait_for_timeout(8)
            pg.mouse.up(); pg.wait_for_timeout(60)
    m = msgs(); print('tracing', [x[1]['a'] for x in m][:12], '... traceMove x', sum(1 for x in m if x[1]['a'] == 'traceMove'))
    pg.wait_for_timeout(2600); pg.screenshot(path=f'{outdir}/g2_read.png')
    for want in ['F', 'U']: pg.locator('.tile:not([disabled])').filter(has_text=re.compile('^' + want + '$')).first.click()
    pg.click('#speak'); pg.wait_for_timeout(900); pg.screenshot(path=f'{outdir}/g3_shout.png')
    pg.wait_for_timeout(4800); pg.screenshot(path=f'{outdir}/g4_result.png')
    print('read+absorb', [ (x[1]['a'], x[1].get('k')) for x in msgs()])
    print('buttons', pg.evaluate("[document.getElementById('again').hidden, document.getElementById('next').textContent]"))
    pg.click('#next'); pg.wait_for_timeout(200); print('continue', msgs())
    pg.evaluate("hwStop()"); pg.wait_for_timeout(200); pg.screenshot(path=f'{outdir}/g5_stopped.png')
    b.close()
print('errors:', errs)
