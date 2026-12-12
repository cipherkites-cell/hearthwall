"""Extract dragon-alphabet glyph contours as polygons and render a contact sheet."""
import json, sys, math
from fontTools.ttLib import TTFont
from fontTools.pens.basePen import BasePen
import cairocffi as cairo

FONT = sys.argv[1]
OUT_JSON = sys.argv[2]
OUT_PNG = sys.argv[3]

# Dovahzul runes: letters + the nine double-vowel runes the font maps to digits
RUNES = [(c, c) for c in "ABDEFGHIJKLMNOPQRSTUVWXYZ"] + [
    ("AA", "1"), ("EI", "2"), ("II", "3"), ("AH", "4"), ("UU", "5"),
    ("UR", "6"), ("IR", "7"), ("OO", "8"), ("EY", "9")]


class PolyPen(BasePen):
    def __init__(self, gs):
        super().__init__(gs)
        self.contours, self.cur = [], []

    def _moveTo(self, p):
        self.cur = [p]

    def _lineTo(self, p):
        self.cur.append(p)

    def _curveToOne(self, p1, p2, p3):
        p0 = self.cur[-1]
        for i in range(1, 9):
            t = i / 8
            mt = 1 - t
            self.cur.append((mt**3*p0[0] + 3*mt*mt*t*p1[0] + 3*mt*t*t*p2[0] + t**3*p3[0],
                             mt**3*p0[1] + 3*mt*mt*t*p1[1] + 3*mt*t*t*p2[1] + t**3*p3[1]))

    def _qCurveToOne(self, p1, p2):
        p0 = self.cur[-1]
        for i in range(1, 7):
            t = i / 6
            mt = 1 - t
            self.cur.append((mt*mt*p0[0] + 2*mt*t*p1[0] + t*t*p2[0],
                             mt*mt*p0[1] + 2*mt*t*p1[1] + t*t*p2[1]))

    def _closePath(self):
        if len(self.cur) > 2:
            self.contours.append(self.cur)
        self.cur = []

    _endPath = _closePath


f = TTFont(FONT)
cmap = f.getBestCmap()
gs = f.getGlyphSet()
data = {}
for name, ch in RUNES:
    pen = PolyPen(gs)
    gs[cmap[ord(ch)]].draw(pen)
    data[name] = [[(round(x, 1), round(y, 1)) for x, y in c] for c in pen.contours]
json.dump(data, open(OUT_JSON, "w"))

# contact sheet: 9 columns, each cell 220px, contours in distinct colours, index at centroid
cols, cell = 9, 220
rows = math.ceil(len(RUNES) / cols)
surf = cairo.ImageSurface(cairo.FORMAT_RGB24, cols * cell, rows * cell)
cr = cairo.Context(surf)
cr.set_source_rgb(0.1, 0.1, 0.1)
cr.paint()
pal = [(1, .4, .3), (.3, .8, 1), (.5, 1, .4), (1, .85, .3), (.9, .5, 1), (1, .6, .1), (.6, .6, 1), (.4, 1, .9), (1, 1, 1)]
for i, (name, _) in enumerate(RUNES):
    ox, oy = (i % cols) * cell, (i // cols) * cell
    cr.set_source_rgb(.3, .3, .3)
    cr.rectangle(ox + 1, oy + 1, cell - 2, cell - 2)
    cr.stroke()
    cr.set_source_rgb(1, 1, 1)
    cr.select_font_face("sans")
    cr.set_font_size(18)
    cr.move_to(ox + 8, oy + 22)
    cr.show_text(name)
    s = 0.17
    for k, c in enumerate(data[name]):
        cr.set_source_rgb(*pal[k % len(pal)])
        for j, (x, y) in enumerate(c):
            px, py = ox + 20 + x * s, oy + cell - 30 - y * s
            (cr.move_to if j == 0 else cr.line_to)(px, py)
        cr.close_path()
        cr.fill()
        mx = sum(p[0] for p in c) / len(c)
        my = sum(p[1] for p in c) / len(c)
        cr.set_source_rgb(1, 1, 1)
        cr.set_font_size(11)
        cr.move_to(ox + 20 + mx * s + 4, oy + cell - 30 - my * s)
        cr.show_text(str(k))
surf.write_to_png(OUT_PNG)
print({k: len(v) for k, v in data.items()})
