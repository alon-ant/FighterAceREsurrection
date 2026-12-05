#!/usr/bin/env python3
"""fa_watermap.py - where is the sea?  Builds mapdata/water_trnNN.bin for the server from the game's own files.

    python fa_watermap.py "C:\\games\\FA"            every terrain that has a TypeMap.sft in the archives
  (fa_mapdata.py does this and the scene tables, production and railways in one go)
    python fa_watermap.py "C:\\games\\FA" 6 2        only these terrains
    python fa_watermap.py "C:\\games\\FA" --png      also a picture per terrain (needs Pillow), ports marked

Source: TrnNN\\TypeMap.sft in the client's Data0N.all (the highest archive that has the file wins) - the game's
'LandTypesMapFile' (GRND\\Trn.cpp, class in TRN_SURF, ctor FUN_00695110). Layout, read off that ctor and checked against
the map (the English Channel comes out as the English Channel, every port on a coast):
    header 0x6c bytes: [0x6c][nPoints][nNodes][W][H] then floats x0, x1, y0, y1; a cell is (x1 - x0) / W wide
                   (512 m on the English Channel, 1024 m on the small maps)
    W*H bytes      one per cell, row = y, column = x: < 0x80 the whole cell is that surface type,
                   >= 0x80 the cell is mixed and (byte & 0x7f) is its number inside its block of 128 cells
    nPoints * 8    points (x, y) as fractions 0..1 of the WHOLE map (not of the cell)
    nNodes * 16    BSP nodes [point a, point b, child, child]
    u32 K          number of mixed cells
    (W*H/128 + 1) u32   first mixed-cell number of every 128-cell block
    K * 16         the root node of every mixed cell
  a child is 0x80000000 | type (a leaf) or the index of a node; a point to the LEFT of a -> b takes the SECOND child.
  Proof of the reading: just inside every edge of a mixed cell that borders a one-type cell the tree gives that cell's
  type in 55,635 of 55,653 samples on the English Channel map (with the other three readings: 50 - 75 %).
  Surface type 1 = water on the terrains checked (2 = land; 4 and 5 are small land features).

Output mapdata/water_trnNN.bin (read by server.py, v968f11i):
    'FAWM1\\0\\0\\0'  double x0, y0, fine cell (m)   u32 nx, ny, coarse factor, len(fine blob), len(coarse blob)
    zlib(fine)    nx*ny bits, row = y upward, bit (x & 7) of byte (x >> 3), 1 = water
    zlib(coarse)  (nx/f)*(ny/f) bytes, 0 = not all of the cell is water, else the number of the connected water it belongs
                  to: 1 = the biggest (the sea), 2, 3 .. the smaller ones, 255 = all the tiny ones
MARKER fa_watermap_e"""
import struct, sys, os, json, zlib, glob

KEY = 0x499602d2
SUB = 4                     # fine cells per 512 m cell side -> 128 m (sub() below: always about 128 m, whatever the map's cell)
FINE_M = 128.0
COARSE_F = 4                # the server's open-water cells are 4 x 4 fine cells = 512 m

def sub(M):
    """Fine cells per map cell side: 4 on a 512 m map, 8 on a 1024 m one, 16 on a 2048 m one."""
    return max(COARSE_F, int(round(M['cell'] / FINE_M)))
WATER_TYPE = 1

def _unscramble(buf):
    out = bytearray(buf)
    for i in range(0, len(buf) // 4 * 4, 4):
        x = struct.unpack_from('<I', buf, i)[0] ^ KEY
        x = (x & 0xffff0000) | ((x & 0xff) << 8) | ((x >> 8) & 0xff)
        x = ((x >> 13) | (x << 19)) & 0xffffffff
        struct.pack_into('<I', out, i, x)
    return bytes(out)

def archive_files(path):
    data = open(path, 'rb').read()
    magic, dlen, flen, _tm = struct.unpack_from('<4sIII', data, 0)
    if magic != b'PRF\x03':
        return data, {}
    tail = _unscramble(data[len(data) - dlen - flen:])
    dirs = ['']; p = 0
    while p < dlen:
        parent = struct.unpack_from('<H', tail, p)[0]; p += 2
        e = tail.index(b'\0', p); name = tail[p:e].decode('latin-1'); p = e + 1
        dirs.append((dirs[parent] + '\\' + name) if dirs[parent] else name)
    files = {}
    while p < dlen + flen:
        off, size, parent = struct.unpack_from('<IIH', tail, p); p += 10
        e = tail.index(b'\0', p); name = tail[p:e].decode('latin-1'); p = e + 1
        files[((dirs[parent] + '\\' + name) if dirs[parent] else name).lower()] = (off, size)
    return data, files

def find_typemap(game_dir, trn):
    """The TypeMap.sft body of terrain trn from the highest Data0N.all that has it, or None."""
    want = ('trn%02d\\typemap.sft' % trn).lower()
    for arc in sorted(glob.glob(os.path.join(game_dir, 'Data0*.all')), reverse=True):
        data, files = archive_files(arc)
        if want in files:
            off, size = files[want]
            if size == 0xffffffff:                          # a deletion mark: the file is gone from here down
                return None, None
            body = data[off:off + size]
            for cand in (body, _unscramble(body)):          # these bodies lie in the archive as they are
                if len(cand) > 0x6c and struct.unpack_from('<I', cand, 0)[0] == 0x6c:
                    return cand, os.path.basename(arc)
    return None, None

def parse_typemap(d):
    _hs, n1, n2, W, H = struct.unpack_from('<5I', d, 0)
    x0, x1, y0, y1 = struct.unpack_from('<4f', d, 20)
    cell = (x1 - x0) / float(W)                           # the float at +40 is NOT the cell size (512 on a 1024 m map, 2500 on a 512 m one)
    o = 0x6c; g = d[o:o + W * H]; o += W * H
    pts = struct.unpack_from('<%df' % (n1 * 2), d, o); o += n1 * 8
    nodes = struct.unpack_from('<%dI' % (n2 * 4), d, o); o += n2 * 16
    K = struct.unpack_from('<I', d, o)[0]; o += 4
    nS = ((W * H + 127) >> 7) + 1
    S = struct.unpack_from('<%dI' % nS, d, o); o += nS * 4
    roots = struct.unpack_from('<%dI' % (K * 4), d, o); o += K * 16
    if o != len(d):
        raise ValueError('TypeMap.sft: %d bytes read, the file has %d' % (o, len(d)))
    return dict(W=W, H=H, x0=x0, y0=y0, cell=cell, g=g, pts=pts, nodes=nodes, S=S, roots=roots)

def cell_type(M, i, j, u, w):
    """Surface type at (u, w) in 0..1 inside cell column i, row j."""
    v = M['g'][j * M['W'] + i]
    if v < 0x80:
        return v
    r = M['S'][(j * M['W'] + i) >> 7] + (v & 0x7f)
    rec = M['roots'][r * 4:r * 4 + 4]; pts = M['pts']; nodes = M['nodes']
    gx = (i + u) / M['W']; gy = (j + w) / M['H']           # the points are fractions of the whole map
    for _ in range(96):
        p0, p1, ca, cb = rec
        ax, ay = pts[p0 * 2], pts[p0 * 2 + 1]
        s = (pts[p1 * 2] - ax) * (gy - ay) - (pts[p1 * 2 + 1] - ay) * (gx - ax)
        c = cb if s > 0 else ca
        if c & 0x80000000:
            return c & 0xff
        rec = nodes[c * 4:c * 4 + 4]
    return 0

def build(M, water_type=WATER_TYPE):
    SUB = sub(M)
    W, H = M['W'], M['H']; nx, ny = W * SUB, H * SUB
    fine = bytearray((nx * ny + 7) // 8); g = M['g']
    row = bytes([0xff]) * (SUB // 8) if SUB % 8 == 0 else None
    for j in range(H):
        for i in range(W):
            v = g[j * W + i]
            if v < 0x80:
                if v != water_type:
                    continue
                for a in range(SUB):
                    base = (j * SUB + a) * nx + i * SUB
                    if row is not None and base % 8 == 0:
                        fine[base >> 3:(base >> 3) + len(row)] = row
                        continue
                    for b in range(SUB):
                        fine[(base + b) >> 3] |= 1 << ((base + b) & 7)
            else:
                for a in range(SUB):
                    base = (j * SUB + a) * nx + i * SUB
                    for b in range(SUB):
                        if cell_type(M, i, j, (b + 0.5) / SUB, (a + 0.5) / SUB) == water_type:
                            fine[(base + b) >> 3] |= 1 << ((base + b) & 7)
    # open water = every fine cell of a COARSE_F x COARSE_F block is water (rows as integers)
    cw, ch = nx // COARSE_F, ny // COARSE_F; coarse = bytearray(cw * ch)
    full = (1 << COARSE_F) - 1
    for cj in range(ch):
        rows = [int.from_bytes(fine[((cj * COARSE_F + a) * nx) >> 3:((cj * COARSE_F + a) * nx + nx + 7) >> 3], 'little') for a in range(COARSE_F)]
        r = rows[0]
        for x in rows[1:]:
            r &= x
        for ci in range(cw):
            if (r >> (ci * COARSE_F)) & full == full:
                coarse[cj * cw + ci] = 1
    # number the separate waters by size: 1 = the biggest (the sea), 2 .. 254, 255 = all the rest (same neighbour rule as the
    # server's search: 8 neighbours, no cutting of a corner of land)
    lab = [0] * (cw * ch); comps = []
    for k0 in range(cw * ch):
        if coarse[k0] and not lab[k0]:
            cid = len(comps) + 1; lab[k0] = cid; st = [k0]; cells = []
            while st:
                k = st.pop(); cells.append(k); ci = k % cw; cj = k // cw
                for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
                    i = ci + di; j = cj + dj
                    if 0 <= i < cw and 0 <= j < ch:
                        q = j * cw + i
                        if coarse[q] and not lab[q] and (not (di and dj) or (coarse[cj * cw + i] and coarse[j * cw + ci])):
                            lab[q] = cid; st.append(q)
            comps.append(cells)
    for rank, cells in enumerate(sorted(comps, key=len, reverse=True)):
        v = min(255, rank + 1)
        for k in cells:
            coarse[k] = v
    return bytes(fine), bytes(coarse), nx, ny

def write_bin(path, M, fine, coarse, nx, ny):
    zf = zlib.compress(fine, 9); zc = zlib.compress(coarse, 9)
    with open(path, 'wb') as f:
        f.write(b'FAWM1\0\0\0' + struct.pack('<dddIIIII', M['x0'], M['y0'], M['cell'] / sub(M), nx, ny, COARSE_F, len(zf), len(zc)) + zf + zc)
    return os.path.getsize(path)

def is_water(M, fine, nx, x, y):
    c = M['cell'] / sub(M); ix = int((x - M['x0']) // c); iy = int((y - M['y0']) // c)
    if not (0 <= ix < nx and 0 <= iy < nx):
        return False
    k = iy * nx + ix
    return bool(fine[k >> 3] >> (k & 7) & 1)

def sanity(M, fine, nx, tables):
    """(scenes, scenes standing on water, ports, ports with water within 700 m)."""
    gsi = (tables or {}).get('gsi') or []
    on_water = ports = ports_ok = n = 0
    import math
    for sc in gsi:
        try:
            x, y = float(sc['x']), float(sc['y'])
        except Exception:
            continue
        if x == 0.0 and y == 0.0:
            continue
        if str(sc.get('type_name') or '').strip().lower() == 'port':
            ports += 1
            if any(is_water(M, fine, nx, x + math.sin(a / 8.0 * 6.2832) * r, y + math.cos(a / 8.0 * 6.2832) * r) for r in (200.0, 450.0, 700.0) for a in range(8)):
                ports_ok += 1
            continue
        n += 1
        if is_water(M, fine, nx, x, y):
            on_water += 1
    return n, on_water, ports, ports_ok

def picture(path, M, fine, nx, ny, tables):
    from PIL import Image, ImageDraw
    st = max(1, nx // 2048)                                   # a picture of 2048 px at most
    w, h = nx // st, ny // st
    im = Image.new('RGB', (w, h), (90, 160, 80)); px = im.load()
    for iy in range(h):
        for ix in range(w):
            k = iy * st * nx + ix * st
            if fine[k >> 3] >> (k & 7) & 1:
                px[ix, h - 1 - iy] = (40, 90, 200)
    dr = ImageDraw.Draw(im); c = M['cell'] / sub(M) * st; ny = h
    for sc in (tables or {}).get('gsi') or []:
        if str(sc.get('type_name') or '').strip().lower() == 'port':
            X = (sc['x'] - M['x0']) / c; Y = ny - 1 - (sc['y'] - M['y0']) / c
            dr.ellipse((X - 9, Y - 9, X + 9, Y + 9), outline=(255, 40, 40), width=3); dr.text((X + 12, Y - 6), str(sc.get('i')), fill=(255, 255, 255))
    im.save(path)

def main(argv):
    args = [a for a in argv if not a.startswith('--')]; png = '--png' in argv
    if not args:
        print(__doc__); return 2
    game = args[0]; here = os.path.dirname(os.path.abspath(__file__)); md = os.path.join(here, 'mapdata')
    trns = [int(a) for a in args[1:]]
    if not trns:                                              # every terrain with a TypeMap.sft in force
        seen = {}
        for arc in sorted(glob.glob(os.path.join(game, 'Data0*.all'))):
            for name, (off, size) in archive_files(arc)[1].items():
                if name.startswith('trn') and name.endswith('\\typemap.sft'):
                    seen[int(name[3:name.index('\\')])] = size != 0xffffffff
        trns = sorted(t for t, ok in seen.items() if ok)
    rc = 0
    for trn in trns:
        body, arc = find_typemap(game, trn)
        if body is None:
            print('trn%02d: no Trn%02d\\TypeMap.sft in %s' % (trn, trn, game)); rc = 1; continue
        M = parse_typemap(body)
        tables = None
        tp = os.path.join(md, 'trn_tables_trn%02d.json' % trn)
        if os.path.exists(tp):
            try:
                tables = json.load(open(tp))
            except Exception:
                tables = None
        fine, coarse, nx, ny = build(M)
        n, on_water, ports, ports_ok = sanity(M, fine, nx, tables)
        water = sum(bin(b).count('1') for b in fine) * 100.0 / (nx * ny)
        out = os.path.join(md, 'water_trn%02d.bin' % trn)
        size = write_bin(out, M, fine, coarse, nx, ny)
        verdict = 'OK' if (tables is None or (on_water * 20 <= max(1, n) and ports_ok == ports)) else 'CHECK THIS ONE'
        print('trn%02d (%s): %d x %d cells of %g m from (%g, %g), %.1f%% water, %d open-water cells of %g m; %s -> %s (%d bytes)'
              % (trn, arc, nx, ny, M['cell'] / sub(M), M['x0'], M['y0'], water, len(coarse) - coarse.count(0), M['cell'] / sub(M) * COARSE_F, verdict, os.path.relpath(out, here), size))
        if tables is not None:
            print('        check against the scene table: %d of %d land scenes stand on water, %d of %d ports have water within 700 m' % (on_water, n, ports_ok, ports))
        if png:
            try:
                p = os.path.join(md, 'water_trn%02d.png' % trn); picture(p, M, fine, nx, ny, tables); print('        picture: ' + os.path.relpath(p, here))
            except ImportError:
                print('        no picture: Pillow is not installed (pip install pillow)')
    return rc

if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
