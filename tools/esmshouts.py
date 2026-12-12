"""List the shout voice INFOs (VoicePowers / DLC2Init) with their conditions, resolving formIDs to EDIDs."""
import struct, zlib, sys, json

def records(buf, off, end, want_groups):
    while off < end:
        typ = buf[off:off+4]; size = struct.unpack_from('<I', buf, off+4)[0]
        if typ == b'GRUP':
            label = buf[off+8:off+12]; gtype = struct.unpack_from('<i', buf, off+12)[0]
            if gtype != 0 or label in want_groups:
                yield from records(buf, off+24, off+size, want_groups)
            off += size
        else:
            flags, fid = struct.unpack_from('<II', buf, off+8)
            data = buf[off+24:off+24+size]
            if flags & 0x40000: data = zlib.decompress(data[4:])
            yield typ, fid, data
            off += 24 + size

def subs(data):
    o = 0; big = None
    while o < len(data):
        t = data[o:o+4]; n = struct.unpack_from('<H', data, o+4)[0]; o += 6
        if t == b'XXXX': big = struct.unpack_from('<I', data, o)[0]; o += n; continue
        if big is not None: n = big; big = None
        yield t, data[o:o+n]; o += n

out = {}
for path in sys.argv[1:]:
    buf = open(path, 'rb').read()
    # header record TES4
    hsize = struct.unpack_from('<I', buf, 4)[0]
    masters = [d[:-1].decode() for t, d in subs(buf[24:24+hsize]) if t == b'MAST']
    own = len(masters)
    edid, info, dial_q, cur = {}, [], {}, None
    for typ, fid, data in records(buf, 24 + hsize, len(buf), {b'DIAL', b'SHOU', b'WOOP', b'QUST', b'SPEL', b'VTYP'}):
        sd = list(subs(data))
        e = next((d[:-1].decode('latin1') for t, d in sd if t == b'EDID'), None)
        if e: edid[fid] = e
        if typ == b'DIAL':
            cur = fid; dial_q[fid] = next((struct.unpack('<I', d[:4])[0] for t, d in sd if t == b'QNAM'), None)
        elif typ == b'INFO':
            conds = []
            for t, d in sd:
                if t == b'CTDA':
                    op = d[0]; comp = struct.unpack_from('<f', d, 4)[0]; func = struct.unpack_from('<H', d, 8)[0]
                    p1, p2, runon, ref = struct.unpack_from('<IIII', d, 12)
                    conds.append((func, p1, p2, comp))
            info.append((cur, fid, conds))
    out[path] = (masters, edid, info, dial_q)
    print(path, 'masters', masters, 'infos', len(info))

# merge edids by plugin-independent key: (plugin name, low 24 bits)
def name_of(plugin_masters, fid, path):
    idx = fid >> 24; names = plugin_masters + [path.split('/')[-1]]
    return names[idx] if idx < len(names) else '?', fid & 0xFFFFFF
gl = {}
for path, (masters, edid, info, dq) in out.items():
    for fid, e in edid.items(): gl[name_of(masters, fid, path)] = e
res = []
for path, (masters, edid, info, dq) in out.items():
    for dial, fid, conds in info:
        q = dq.get(dial); qe = gl.get(name_of(masters, q, path)) if q is not None else None
        if qe not in ('VoicePowers', 'DLC2Init', 'DLC1VoicePowers'): continue
        de = gl.get(name_of(masters, dial, path))
        cs = [(c[0], gl.get(name_of(masters, c[1], path), hex(c[1])), c[3]) for c in conds]
        res.append({'plugin': path.split('/')[-1], 'quest': qe, 'topic': de, 'info': '%08x' % (fid & 0xFFFFFF), 'conds': cs})
json.dump(res, open('/home/claude/work/shoutinfos.json', 'w'), indent=1)
for r in res: print(r['plugin'][:9], r['topic'], r['info'], r['conds'])
