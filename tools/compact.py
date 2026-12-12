"""Compact rune data for the page: DP-simplified outlines, 3-decimal coords, flat arrays."""
import json, math, sys
d = json.load(open(sys.argv[1]))

def dp(pts, eps):
    if len(pts) < 3:
        return pts
    (x1, y1), (x2, y2) = pts[0], pts[-1]
    L = math.hypot(x2 - x1, y2 - y1) or 1e-9
    i, dm = 0, -1
    for k in range(1, len(pts) - 1):
        x, y = pts[k]
        dd = abs((y2 - y1) * x - (x2 - x1) * y + x2 * y1 - y2 * x1) / L
        if dd > dm:
            i, dm = k, dd
    if dm > eps:
        return dp(pts[:i + 1], eps)[:-1] + dp(pts[i:], eps)
    return [pts[0], pts[-1]]

def ring(poly, eps=0.0022):
    # split the closed ring at its farthest point pair so DP keeps the shape
    a = poly
    j = max(range(len(a)), key=lambda k: math.dist(a[0], a[k]))
    s = dp(a[:j + 1], eps)[:-1] + dp(a[j:] + [a[0]], eps)[:-1]
    return s

out = {}
for k, v in d.items():
    st = []
    for s in v["strokes"]:
        g = [round(c, 3) for p in ring(s["poly"]) for c in p]
        if s["t"] == "dot":
            st.append({"t": "d", "c": [round(c, 3) for c in s["c"]], "r": round(s["r"], 3), "g": g})
        else:
            st.append({"t": "c", "p": [round(c, 3) for p in s["path"] for c in p], "w": round(max(s["w"]), 3), "g": g})
    out[k] = {"w": round(v["w"], 3), "s": st}
txt = json.dumps(out, separators=(",", ":"))
open(sys.argv[2], "w").write(txt)
print(len(txt), "bytes", sum(len(s["g"]) // 2 for v in out.values() for s in v["s"]), "outline points")
