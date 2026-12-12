"""Turn each glyph contour into a traceable stroke: a claw (centreline from its deep, wide end
to its thin tail) or a dot (a tap). Writes normalised rune data + a check sheet."""
import json, math, sys
import cairocffi as cairo

src, out_json, out_png = sys.argv[1:4]
glyphs = json.load(open(src))

# shared vertical frame so all runes sit on one baseline
ys = [p[1] for g in glyphs.values() for c in g for p in c]
ymin, ymax = min(ys), max(ys)
H = ymax - ymin


def resample(poly, n=240):
    pts = poly + [poly[0]]
    seg = [math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
    tot = sum(seg)
    out, acc, i = [], 0.0, 0
    for k in range(n):
        d = tot * k / n
        while acc + seg[i] < d:
            acc += seg[i]
            i += 1
        f = (d - acc) / seg[i] if seg[i] else 0
        out.append((pts[i][0] + (pts[i + 1][0] - pts[i][0]) * f, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * f))
    return out


def area(poly):
    return abs(sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1]
                   for i in range(len(poly)))) / 2


def hull_area(poly):
    pts = sorted(set(map(tuple, poly)))
    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, hi = [], []
    for p in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(hi) >= 2 and cross(hi[-2], hi[-1], p) <= 0:
            hi.pop()
        hi.append(p)
    return area(lo[:-1] + hi[:-1])


def analyse(poly):
    pts = resample(poly)
    cx = sum(p[0] for p in pts) / len(pts)
    cy = sum(p[1] for p in pts) / len(pts)
    sxx = sum((p[0] - cx) ** 2 for p in pts)
    syy = sum((p[1] - cy) ** 2 for p in pts)
    sxy = sum((p[0] - cx) * (p[1] - cy) for p in pts)
    ang = 0.5 * math.atan2(2 * sxy, sxx - syy)
    ux, uy = math.cos(ang), math.sin(ang)
    vx, vy = -uy, ux
    proj = [((p[0] - cx) * ux + (p[1] - cy) * uy, (p[0] - cx) * vx + (p[1] - cy) * vy) for p in poly]
    ts = [a for a, _ in proj]
    tmin, tmax = min(ts), max(ts)
    L = tmax - tmin
    ws = [b for _, b in proj]
    W = max(ws) - min(ws)
    a = area(poly)
    mean_w = a / L if L else 0
    if area(poly) / hull_area(poly) > 0.93 and L < 0.3 * H:  # convex diamond: a tap
        return {"type": "dot", "c": (cx, cy), "r": max(L, W) / 2}
    if L < 0.36 * H:
        # short wedge: a flick from its head straight to its tip (the point farthest from the middle)
        # these marks hang from a head at the top down to a point: tip = lowest point (font y is up)
        tip = min(poly, key=lambda p: p[1])
        top = max(p[1] for p in poly)
        band = [p for p in resample(poly) if p[1] > top - (top - tip[1]) * 0.22]
        head = (sum(p[0] for p in band) / len(band), sum(p[1] for p in band) / len(band) - (top - tip[1]) * 0.06)
        path = [(head[0] + (tip[0] - head[0]) * k / 4, head[1] + (tip[1] - head[1]) * k / 4) for k in range(5)]
        return {"type": "claw", "path": path, "w": [W * 0.6] * 5, "len": L}
    # slices perpendicular to the main axis: centre + width of the shape at each slice
    K = 12
    cl = []
    n = len(proj)
    for k in range(K + 1):
        t = tmin + L * (0.03 + 0.94 * k / K)
        hits = []
        for i in range(n):
            (t1, s1), (t2, s2) = proj[i], proj[(i + 1) % n]
            if (t1 - t) * (t2 - t) <= 0 and t1 != t2:
                hits.append(s1 + (s2 - s1) * (t - t1) / (t2 - t1))
        if len(hits) >= 2:
            lo, hi = min(hits), max(hits)
            cl.append((t, (lo + hi) / 2, hi - lo))
    # light smoothing of the centre offset
    sm = []
    for i in range(len(cl)):
        nb = [cl[j][1] for j in range(max(0, i - 1), min(len(cl), i + 2))]
        sm.append((cl[i][0], sum(nb) / len(nb), cl[i][2]))
    q = max(2, len(sm) // 4)
    w_lo = sum(c[2] for c in sm[:q]) / q
    w_hi = sum(c[2] for c in sm[-q:]) / q
    if w_lo > w_hi:  # deep (wide) end is at tmin
        sm = sm
    else:
        sm = sm[::-1]
    path = [(cx + t * ux + s * vx, cy + t * uy + s * vy) for t, s, _ in sm]
    widths = [w for _, _, w in sm]
    return {"type": "claw", "path": path, "w": widths, "len": L}


out = {}
for name, contours in glyphs.items():
    xs = [p[0] for c in contours for p in c]
    gx = (min(xs) + max(xs)) / 2

    def N(p):  # normalise: x centred on the glyph, y down, both in units of the shared height
        return [round((p[0] - gx) / H, 4), round((ymax - p[1]) / H, 4)]

    strokes = []
    for c in contours:
        s = analyse(c)
        poly = [N(p) for p in c]
        if s["type"] == "dot":
            strokes.append({"t": "dot", "c": N(s["c"]), "r": round(s["r"] / H, 4), "poly": poly})
        else:
            strokes.append({"t": "claw", "path": [N(p) for p in s["path"]],
                            "w": [round(w / H, 4) for w in s["w"]], "poly": poly, "_len": s["len"]})
    # guide order: longest claws first, then shorter, taps last
    strokes.sort(key=lambda s: (s["t"] == "dot", -s.get("_len", 0)))
    for s in strokes:
        s.pop("_len", None)
    bw = (max(xs) - min(xs)) / H
    out[name] = {"w": round(bw, 4), "strokes": strokes}

json.dump(out, open(out_json, "w"), separators=(",", ":"))

# check sheet: glyph fill + centreline from deep end (red dot) to tail (arrow), taps as rings
cols, cell = 9, 220
names = list(out)
rows = math.ceil(len(names) / cols)
surf = cairo.ImageSurface(cairo.FORMAT_RGB24, cols * cell, rows * cell)
cr = cairo.Context(surf)
cr.set_source_rgb(.08, .08, .08)
cr.paint()
S = 170
for i, nm in enumerate(names):
    ox, oy = (i % cols) * cell + cell / 2, (i // cols) * cell + 25
    cr.set_source_rgb(1, 1, 1)
    cr.set_font_size(16)
    cr.move_to(ox - cell / 2 + 8, oy - 5)
    cr.show_text(nm)
    for k, s in enumerate(out[nm]["strokes"]):
        cr.set_source_rgb(.35, .35, .38)
        for j, (x, y) in enumerate(s["poly"]):
            (cr.move_to if j == 0 else cr.line_to)(ox + x * S, oy + y * S)
        cr.close_path()
        cr.fill()
        if s["t"] == "dot":
            cr.set_source_rgb(.3, .9, 1)
            cr.arc(ox + s["c"][0] * S, oy + s["c"][1] * S, 9, 0, 6.3)
            cr.set_line_width(2)
            cr.stroke()
        else:
            p = s["path"]
            cr.set_source_rgb(1, .8, .3)
            cr.set_line_width(2)
            for j, (x, y) in enumerate(p):
                (cr.move_to if j == 0 else cr.line_to)(ox + x * S, oy + y * S)
            cr.stroke()
            cr.set_source_rgb(1, .2, .2)
            cr.arc(ox + p[0][0] * S, oy + p[0][1] * S, 5, 0, 6.3)
            cr.fill()
            (x1, y1), (x2, y2) = p[-2], p[-1]
            a = math.atan2(y2 - y1, x2 - x1)
            ex, ey = ox + x2 * S, oy + y2 * S
            cr.move_to(ex, ey)
            cr.line_to(ex - 10 * math.cos(a - .5), ey - 10 * math.sin(a - .5))
            cr.move_to(ex, ey)
            cr.line_to(ex - 10 * math.cos(a + .5), ey - 10 * math.sin(a + .5))
            cr.stroke()
        cr.set_source_rgb(1, 1, 1)
        cr.set_font_size(11)
        q = s["c"] if s["t"] == "dot" else s["path"][0]
        cr.move_to(ox + q[0] * S + 7, oy + q[1] * S - 4)
        cr.show_text(str(k + 1))
surf.write_to_png(out_png)
print(len(out), sum(len(v["strokes"]) for v in out.values()), "strokes",
      sum(1 for v in out.values() for s in v["strokes"] if s["t"] == "dot"), "taps")
