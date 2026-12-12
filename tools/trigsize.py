"""Word wall triggers: the trigger box's size and where its look targets sit in it (how far each is from the box's edge)."""
import struct, zlib, sys, math, json
def records(buf, off, end):
    while off < end:
        typ = buf[off:off+4]; size = struct.unpack_from('<I', buf, off+4)[0]
        if typ == b'GRUP':
            yield from records(buf, off+24, off+size); off += size
        else:
            flags, fid = struct.unpack_from('<II', buf, off+8); data = buf[off+24:off+24+size]
            if flags & 0x40000: data = zlib.decompress(data[4:])
            yield typ, fid, data; off += 24 + size
def subs(data):
    o = 0; big = None
    while o < len(data):
        t = data[o:o+4]; n = struct.unpack_from('<H', data, o+4)[0]; o += 6
        if t == b'XXXX': big = struct.unpack_from('<I', data, o)[0]; o += n; continue
        if big is not None: n = big; big = None
        yield t, data[o:o+n]; o += n
def vmad(d):
    ver, ofmt, n = struct.unpack_from('<hhH', d, 0); o = 6; scripts = []
    for _ in range(n):
        L = struct.unpack_from('<H', d, o)[0]; o += 2; name = d[o:o+L].decode('latin1'); o += L; o += 1
        pc = struct.unpack_from('<H', d, o)[0]; o += 2; props = {}
        for _ in range(pc):
            L = struct.unpack_from('<H', d, o)[0]; o += 2; pn = d[o:o+L].decode('latin1'); o += L
            pt = d[o]; o += 2
            if pt == 1:
                if ofmt == 2: _, _, fid = struct.unpack_from('<HhI', d, o)
                else: fid, _, _ = struct.unpack_from('<IhH', d, o)
                props[pn] = fid; o += 8
            elif pt == 2: L = struct.unpack_from('<H', d, o)[0]; o += 2 + L
            elif pt == 3: props[pn] = struct.unpack_from('<i', d, o)[0]; o += 4
            elif pt == 4: props[pn] = struct.unpack_from('<f', d, o)[0]; o += 4
            elif pt == 5: o += 1
            else: return scripts + [(name, props, 'stop')]
        scripts.append((name, props))
    return scripts
allpos, trig = {}, []
for path in sys.argv[1:]:
    buf = open(path, 'rb').read(); hs = struct.unpack_from('<I', buf, 4)[0]
    masters = [d[:-1].decode() for t, d in subs(buf[24:24+hs]) if t == b'MAST']; names = masters + [path.split('/')[-1]]
    key = lambda fid: (names[fid >> 24].lower() if (fid >> 24) < len(names) else '?', fid & 0xFFFFFF)
    for typ, fid, data in records(buf, 24 + hs, len(buf)):
        if typ not in (b'REFR', b'ACHR'): continue
        sd = dict((t, d) for t, d in subs(data))
        if b'DATA' in sd and len(sd[b'DATA']) >= 24: allpos[key(fid)] = struct.unpack('<6f', sd[b'DATA'][:24])
        if b'VMAD' in sd and b'WordWallTrigger' in sd[b'VMAD']:
            try: sc = vmad(sd[b'VMAD'])
            except Exception as e: sc = [('?', {}, str(e))]
            xp = sd.get(b'XPRM'); prim = struct.unpack('<3f3ffI', xp[:32]) if xp and len(xp) >= 32 else None
            scale = struct.unpack('<f', sd[b'XSCL'])[0] if b'XSCL' in sd else 1.0
            main = next((s for s in sc if 'WordWallTriggerScript' in s[0] and 'Trigger02' not in s[0]), None)
            props = main[1] if main else {}
            trig.append(dict(file=path.split('/')[-1], fid=fid, key=key(fid), scripts=[s[0] for s in sc], prim=prim, scale=scale,
                             looks=[key(props[k]) if k in props else None for k in ('lookTargetWord01', 'lookTargetWord02', 'lookTargetWord03')],
                             inner=props.get('innerRadius', 300)))
res = []
for t in trig:
    p = allpos.get(t['key']); 
    if not p or not t['prim']: res.append((t['file'], hex(t['fid']), 'no prim/pos', t['scripts'])); continue
    bx, by, bz = t['prim'][:3]; rx, ry, rz = p[3:]
    # rotate world offset into the box's frame (Skyrim: Z-up, rotation applied as Z, then Y, then X; for triggers usually just Z)
    def local(q):
        dx, dy, dz = q[0]-p[0], q[1]-p[1], q[2]-p[2]
        c, s = math.cos(-rz), math.sin(-rz); dx, dy = dx*c - dy*s, dx*s + dy*c
        return dx, dy, dz
    margins = []
    for lk in t['looks']:
        if not lk: continue
        q = allpos.get(lk)
        if not q: margins.append('?'); continue
        lx, ly, lz = local(q)
        # XPRM bounds are half extents? report both readings
        margins.append(round(min(bx - abs(lx), by - abs(ly)) , 0))
    res.append((t['file'], hex(t['fid']), [round(x) for x in (bx, by, bz)], t['scale'], t['inner'], margins, [round(math.degrees(a)) for a in (rx, ry, rz)], [s for s in t['scripts']]))
for r in res: print(r)
