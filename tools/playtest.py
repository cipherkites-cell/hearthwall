"""Headless play-through of the word wall preview: trace every stroke, read the word, screenshot each phase."""
import json, sys, random
from playwright.sync_api import sync_playwright

page_path, runes_path, outdir = sys.argv[1:4]
R = json.load(open(runes_path))
DIG = ['AA', 'EI', 'II', 'AH', 'UU', 'UR', 'IR', 'OO', 'EY']


def spell(w):
    o, i = [], 0
    while i < len(w):
        if w[i:i + 2] in DIG:
            o.append(w[i:i + 2]); i += 2
        else:
            o.append(w[i]); i += 1
    return o


def layout(word):
    ids = spell(word)
    gap = .26
    tw = sum(R[i]['w'] for i in ids) + gap * (len(ids) - 1)
    hp = min(300, 1180 / tw)
    top = 395 - hp / 2
    x = 960 - tw * hp / 2
    out = []
    for i in ids:
        ox = x + R[i]['w'] * hp / 2
        x += (R[i]['w'] + gap) * hp
        out.append((i, ox, top, hp))
    return out


errs = []
loaded = []
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 1600, 'height': 960})
    pg.on('console', lambda m: m.type in ('error', 'warning') and errs.append(m.text))
    pg.on('pageerror', lambda e: errs.append('PAGEERROR ' + str(e)))
    vox = []
    pg.goto(page_path); pg.on('requestfinished', lambda r: '/sfx/' in r.url and (loaded.append(r.url.split('/')[-1]), '/vox/' in r.url and vox.append('/'.join(r.url.split('/')[-2:]))))
    pg.wait_for_timeout(1200)
    pg.screenshot(path=f'{outdir}/01_start.png')
    box = pg.locator('#cv').bounding_box()
    sx = lambda x: box['x'] + x / 1920 * box['width']
    sy = lambda y: box['y'] + y / 1080 * box['height']

    def trace(word, wobble=2.0, stop_after=None):
        rng = random.Random(7)
        for n, (rid, ox, top, hp) in enumerate(layout(word)):
            for s in R[rid]['s']:
                if s['t'] == 'd':
                    cx, cy = ox + s['c'][0] * hp, top + s['c'][1] * hp
                    pg.mouse.click(sx(cx), sy(cy))
                    pg.wait_for_timeout(60)
                    continue
                pts = [(ox + s['p'][i] * hp, top + s['p'][i + 1] * hp) for i in range(0, len(s['p']), 2)]
                pg.mouse.move(sx(pts[0][0]), sy(pts[0][1]))
                pg.mouse.down()
                for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
                    for k in range(1, 5):
                        f = k / 4
                        pg.mouse.move(sx(x1 + (x2 - x1) * f + rng.uniform(-wobble, wobble)),
                                      sy(y1 + (y2 - y1) * f + rng.uniform(-wobble, wobble)))
                        pg.wait_for_timeout(8)
                pg.mouse.up()
                pg.wait_for_timeout(60)
            if stop_after is not None and n == stop_after:
                return

    # wall 1: FUS. Trace first rune only, mid-trace screenshot with a half-raked stroke
    trace('FUS', stop_after=0)
    pg.wait_for_timeout(300)
    rid, ox, top, hp = layout('FUS')[1]
    s = [s for s in R[rid]['s'] if s['t'] == 'c'][0]
    pts = [(ox + s['p'][i] * hp, top + s['p'][i + 1] * hp) for i in range(0, len(s['p']), 2)]
    pg.mouse.move(sx(pts[0][0]), sy(pts[0][1])); pg.mouse.down()
    for q in pts[:len(pts) // 2]:
        pg.mouse.move(sx(q[0]), sy(q[1])); pg.wait_for_timeout(10)
    pg.screenshot(path=f'{outdir}/02_tracing.png')
    pg.mouse.up()
    pg.wait_for_timeout(200)
    trace('FUS')
    pg.wait_for_timeout(2600)
    pg.screenshot(path=f'{outdir}/03_read.png')
    # read: a wrong guess first (swap), then the right one
    tiles = pg.locator('.tile')
    texts = [tiles.nth(i).inner_text() for i in range(tiles.count())]
    print('tiles', texts)
    for want in ['U', 'F', 'S']:
        pg.locator('.tile:not([disabled])', has_text=want).first.click()
    pg.click('#speak'); pg.wait_for_timeout(700)
    pg.screenshot(path=f'{outdir}/04_feedback.png')
    for i in range(3):
        sl = pg.locator(f'.slot[data-s="{i}"]')
        if 'lock' not in (sl.get_attribute('class') or ''):
            want = spell('FUS')[i]
            pg.locator('.tile:not([disabled])', has_text=want).first.click()
    pg.click('#speak')
    pg.wait_for_timeout(350)
    pg.screenshot(path=f'{outdir}/05a_window.png')
    pg.wait_for_timeout(500)
    pg.screenshot(path=f'{outdir}/05b_shout.png')
    pg.wait_for_timeout(2100)
    pg.screenshot(path=f'{outdir}/05c_absorb.png')
    pg.wait_for_timeout(2800)
    pg.screenshot(path=f'{outdir}/06_result.png')
    # next wall: WULD shares U, L? (L unknown yet) — shows a pre-filled known rune
    pg.click('#next'); pg.wait_for_timeout(900)
    pg.screenshot(path=f'{outdir}/07_next.png')
    # jump to STRUN (Forelhost, wall 20) and Dark Brotherhood Sanctuary (wall 51) to check layout and long titles
    for wi, name, voice, race in ((19, '08_strun', 'female', 'kha'), (50, '08b_longname', 'male', 'arg')):
        pg.evaluate("([wi, v, r]) => { const d = JSON.parse(localStorage.getItem('wordwall.v1')); d.wi = wi; d.opts.voice = v; d.opts.race = r; localStorage.setItem('wordwall.v1', JSON.stringify(d)) }", [wi, voice, race])
        pg.reload(); pg.wait_for_timeout(1500)
        pg.screenshot(path=f'{outdir}/{name}.png')
    pg.click('#sndBtn'); pg.wait_for_timeout(400); pg.screenshot(path=f'{outdir}/10_sound.png')
    pg.locator('#snd .dd-seg[data-o="race"] button', has_text='Orc').click(); pg.wait_for_timeout(800)
    pg.set_viewport_size({'width': 420, 'height': 820}); pg.wait_for_timeout(600)
    pg.screenshot(path=f'{outdir}/09_narrow.png')
    b.close()
print('errors:', errs); print('sfx loaded', len(set(loaded))); print('vox loaded', sorted(u for u in set(loaded) if '/' not in u and u in ()) or [u for u in vox])
