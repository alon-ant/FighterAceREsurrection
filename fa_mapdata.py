#!/usr/bin/env python3
"""fa_mapdata.py - everything the server needs to know about a map, straight from the game's Data0N.all. No running game.

    python fa_mapdata.py "C:\\games\\FA"                 every terrain in the archives
    python fa_mapdata.py "C:\\games\\FA" 6 23 60         only these terrains
    python fa_mapdata.py "C:\\games\\FA" --overwrite     replace files that are already in mapdata\\ (default: keep and compare)
    python fa_mapdata.py "C:\\games\\FA" --png           also a picture of every water map (needs Pillow)
    python fa_mapdata.py "C:\\games\\FA" --list          only say what the archives hold

It replaces, per terrain, the round 'load the map offline, then run the dumpers':
    fa_dump_trn_tables.py                      -> mapdata\\trn_tables_trnNN.json         from TrnNN\\TABLE.GST / GOT / GSI / GOI
    fa_memdump.py + fa_build_scene_profiles.py -> mapdata\\fa_scene_profiles_trnNN.json  + TrnNN\\TABLE.PRS / PRP / PUP
    fa_dump_tank_tables.py + fa_make_rails.py  -> mapdata\\rails_trnNN.json              from TrnNN\\terramap.ai0 (the AI land map)
    fa_watermap.py                             -> mapdata\\water_trnNN.bin               from TrnNN\\TypeMap.sft
and writes mapdata\\terrains.json (name, size, counts, what was written) as an index.
NOT from here, because it is not per map: tank_tables.json (class lists and position constants, fa_dump_tank_tables.py) and
fa_memdump.json's average unit costs.

WHY THE FILES ARE ENOUGH
  * The five TABLE files are the flat arrays the terrain loader (FUN_0055f040) keeps behind its globals; fa_dump_trn_tables.py
    read those arrays out of the running game. For the English Channel the files and the memory dump are identical record
    for record (gst 37/37, got 132/132, gsi 107/107, goi 3396/3396) - this tool decodes them with the dumper's own code paths.
  * TABLE.PRS / PRP / PUP are the RESOURCE_STORAGE_DEF (8 B) / RESOURCE_PRODUCER_DEF (16 B) / UNIT_PRODUCER_DEF (24 B) arrays
    PRODUCTION::Init stashes; fa_memdump.py read them from memory.
  * The railways: the client has no road files of its own any more (the TrnNN\\ROADS\\*.RDD entries are deletion marks in
    Data03.all); FA3ROADMAPCREATORBYTERRAINNUMBER (FUN_00681350) builds the ROADMAP from terramap.ai0, read by FUN_005be600:
        7 u32  h0 .. h6          4 f32 bounds          0x1000 u32          h0 * 2 u32          (h3 / 2) * 4 u32
        h4 nodes of 6 f32 [x, y, x2, y2, z, cumulative m]      h5 u32 road index      h6 u32 station node numbers
      road i = nodes (index[i] >> 6) .. (index[i+1] >> 6) - 1, loop = index[i+1] & 1. In memory every road gets its first
      node once more at the end, at 'length' = the last cumulative + the way back measured between the middles of the two
      rails - written here the same way (the server drops that node on an open line, v729f5). Checked against the memory
      dumps of terrains 2 and 6: every node the same to the centimetre.
  * Archives: a file in a higher Data0N.all replaces the one in a lower; an entry of size 0xFFFFFFFF is a deletion.
MARKER fa_mapdata_a"""
import struct, sys, os, json, glob, math, re

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fa_watermap as WM

RES = {0: 'metal', 1: 'fuel', 2: 'ammo'}
UNIT = {0: 'plane', 1: 'tank', 2: 'ship'}
DEAD = 0xffffffff

# ------------------------------------------------------------------ the archives
class Archives:
    def __init__(self, game_dir):
        self.eff = {}                     # lower-case name -> (archive name, bytes object, offset, size); highest archive wins
        self.arcs = []
        for arc in sorted(glob.glob(os.path.join(game_dir, 'Data0*.all'))):
            data, files = WM.archive_files(arc)
            if not files:
                continue
            self.arcs.append(os.path.basename(arc))
            for name, (off, size) in files.items():
                self.eff[name] = (os.path.basename(arc), data, off, size)
    def body(self, name):
        """(bytes, archive) of the file in force, (None, 'deleted in X') for a deletion mark, (None, None) when absent."""
        e = self.eff.get(name.lower())
        if e is None:
            return None, None
        if e[3] == DEAD:
            return None, 'deleted in ' + e[0]
        return e[1][e[2]:e[2] + e[3]], e[0]
    def terrains(self):
        out = {}
        for name, e in self.eff.items():
            m = re.match(r'trn(\d+)\\(.+)$', name)
            if m and e[3] != DEAD:
                out.setdefault(int(m.group(1)), set()).add(m.group(2))
        return out

# ------------------------------------------------------------------ the five tables (decode = fa_dump_trn_tables.py)
REC = {'gst': 0x30, 'gat': 0x10, 'got': 0xc0, 'gsi': 0x18, 'goi': 0x2c}

def _name_from(rec, maxlen=48):
    out = []
    for b in rec[:maxlen]:
        if b == 0 or not (32 <= b < 127):
            break
        out.append(chr(b))
    return ''.join(out)

def build_tables(A, trn):
    """The trn_tables document, or (None, why)."""
    raw = {}; counts = {}; src = set()
    for t, rs in REC.items():
        b, arc = A.body('trn%02d\\table.%s' % (trn, t))
        if b is None:
            if t == 'gat':
                counts[t] = 0; continue
            return None, 'no TABLE.%s%s' % (t.upper(), (' (%s)' % arc) if arc else '')
        if len(b) % rs:
            return None, 'TABLE.%s is %d bytes, not a multiple of %d' % (t.upper(), len(b), rs)
        raw[t] = b; counts[t] = len(b) // rs; src.add(arc)
    gst = []
    for i in range(counts['gst']):
        r = raw['gst'][i * 0x30:(i + 1) * 0x30]
        gst.append({'i': i, 'name': _name_from(r), 'raw_tail': r[32:].hex()})
    got = []
    for i in range(counts['got']):
        r = raw['got'][i * 0xc0:(i + 1) * 0xc0]
        pn = struct.unpack_from('<i', r, 0xb8)[0]
        got.append({'i': i, 'name': _name_from(r, 64),
                    'value': struct.unpack_from('<i', r, 0xa0)[0], 'life': struct.unpack_from('<i', r, 0xa8)[0],
                    'repair': struct.unpack_from('<i', r, 0xac)[0], 'radius': struct.unpack_from('<i', r, 0xb0)[0],
                    'category': struct.unpack_from('<i', r, 0xb4)[0], 'prod_num': pn,
                    'prod_kind': (pn // 1000) if pn >= 0 else None, 'prod_index': (pn % 1000) if pn >= 0 else None,
                    'destroy_mode': r[0xbc]})
    gsi = []
    for i in range(counts['gsi']):
        r = raw['gsi'][i * 0x18:(i + 1) * 0x18]
        st, fl = struct.unpack_from('<iI', r, 0); x, y = struct.unpack_from('<ff', r, 8)
        gsi.append({'i': i, 'scene_type': st, 'camp': fl & 0xf, 'flags': fl, 'x': x, 'y': y, 'tail': r[16:].hex(),
                    'type_name': gst[st]['name'] if 0 <= st < len(gst) else None})
    goi = []
    for i in range(counts['goi']):
        r = raw['goi'][i * 0x2c:(i + 1) * 0x2c]
        ti, si = struct.unpack_from('<ii', r, 0); x, y = struct.unpack_from('<ff', r, 8)
        goi.append({'i': i, 'type': ti, 'scene': si, 'x': x, 'y': y, 'tail': r[16:].hex()})
    obj_to_scene = {}; scene_objects = {}
    for o in goi:
        t = got[o['type']] if 0 <= o['type'] < len(got) else None
        if o['scene'] is not None and o['scene'] >= 0:
            obj_to_scene[o['i']] = o['scene']
        if t and t['value'] > 0 and o['scene'] >= 0:
            scene_objects.setdefault(o['scene'], []).append({'obj': o['i'], 'type': o['type'], 'name': t['name'], 'value': t['value']})
    scene_info = {}
    for s in gsi:
        objs = scene_objects.get(s['i'], [])
        scene_info[s['i']] = {'camp': s['camp'], 'type': s['scene_type'], 'name': s['type_name'], 'x': s['x'], 'y': s['y'],
                              'total_value': sum(o['value'] for o in objs), 'n_destructible': len(objs)}
    return {'terrain': trn, 'counts': counts, 'gst': gst, 'got': got, 'gsi': gsi, 'goi': goi,
            'obj_to_scene': {str(k): v for k, v in obj_to_scene.items()},
            'scene_objects': {str(k): v for k, v in scene_objects.items()},
            'scene_info': {str(k): v for k, v in scene_info.items()}}, 'from ' + '+'.join(sorted(src))

# ------------------------------------------------------------------ production (decode = fa_memdump.py + fa_build_scene_profiles.py)
def build_profiles(A, trn, tt):
    def recs(ext, n):
        b, _arc = A.body('trn%02d\\table.%s' % (trn, ext))
        if b is None or len(b) % (4 * n):
            return None
        return [struct.unpack_from('<%dI' % n, b, i) for i in range(0, len(b), 4 * n)]
    rs, rp, up = recs('prs', 2), recs('prp', 4), recs('pup', 6)
    if rs is None or rp is None or up is None:
        return None, 'TABLE.PRS / PRP / PUP missing or of a wrong size'
    storage = [{'resource': RES.get(r[0], r[0]), 'max': int(r[1])} for r in rs]
    producer = [{'resource': RES.get(r[0], r[0]), 'max': int(r[1]), 'rate_per_min': int(r[2]), 'f3': int(r[3])} for r in rp]
    unitp = [{'unit': UNIT.get(u[0], u[0]), 'resource': RES.get(u[1], u[1]), 'max': int(u[2]), 'rate_per_min': int(u[3]), 'cost': int(u[4]), 'flags': int(u[5])} for u in up]
    got = tt['got']; scenes = {}
    for s in tt['gsi']:
        scenes[s['i']] = {'name': s.get('type_name'), 'camp': s.get('camp'), 'x': s['x'], 'y': s['y'],
                          'caps': {'metal': 0, 'fuel': 0, 'ammo': 0}, 'rates': {'metal': 0, 'fuel': 0, 'ammo': 0}, 'unit_producers': [], 'buildings': []}
    unknown = set()
    for o in tt['goi']:
        si = o.get('scene')
        if si is None or si < 0 or si not in scenes:
            continue
        g = got[o['type']] if 0 <= o['type'] < len(got) else None
        if not g:
            continue
        pk, pi = g.get('prod_kind'), g.get('prod_index')
        if pk is None:
            continue
        sc = scenes[si]
        entry = {'obj': o['i'], 'class': o['type'], 'name': g['name'], 'kind': pk, 'index': pi}
        if pk == 0 and pi < len(storage) and storage[pi]['resource'] in sc['caps']:
            d = storage[pi]; sc['caps'][d['resource']] += d['max']; entry.update(d)
        elif pk == 1 and pi < len(producer) and producer[pi]['resource'] in sc['caps']:
            d = producer[pi]; sc['caps'][d['resource']] += d['max']; sc['rates'][d['resource']] += d['rate_per_min']; entry.update(d)
        elif pk == 2 and pi < len(unitp):
            d = unitp[pi]; sc['unit_producers'].append(dict(d)); entry.update(d)
        else:
            unknown.add((pk, pi, g['name']))
        sc['buildings'].append(entry)
    note = '%d storage / %d producer / %d unit defs' % (len(storage), len(producer), len(unitp))
    if unknown:
        note += '; %d building class(es) point past the tables: %s' % (len(unknown), sorted(unknown)[:4])
    return {'terrain': trn, 'defs': {'storage': storage, 'producer': producer, 'unit': unitp}, 'scenes': {str(k): v for k, v in scenes.items()}}, note

# ------------------------------------------------------------------ railways
def build_rails(A, trn):
    b, arc = A.body('trn%02d\\terramap.ai0' % trn)
    if b is None or len(b) < 44:
        return None, 'no terramap.ai0'
    h = struct.unpack_from('<7I', b, 0)
    o = 4 * (7 + 4 + 0x1000 + 2 * h[0] + 4 * (h[3] // 2))
    if (h[3] & 1) or o + h[4] * 24 + (h[5] + h[6]) * 4 != len(b):
        return None, 'terramap.ai0 does not have the layout this tool knows (%d bytes, header %s)' % (len(b), h)
    nodes = [struct.unpack_from('<6f', b, o + i * 24) for i in range(h[4])]; o += h[4] * 24
    idx = struct.unpack_from('<%dI' % h[5], b, o); o += h[5] * 4
    sta = set(struct.unpack_from('<%dI' % h[6], b, o))
    roads = []; stations = []
    for i in range(len(idx) - 1):
        s, e = idx[i] >> 6, idx[i + 1] >> 6
        if e - s < 2 or e > len(nodes):
            continue
        nd = nodes[s:e]
        out = [[round(n[0], 3), round(n[1], 3), round(n[4], 3), round(n[5], 3)] for n in nd]
        f, l = nd[0], nd[-1]                                   # the way back, between the middles of the two rails
        back = math.hypot((f[0] + f[2]) / 2 - (l[0] + l[2]) / 2, (f[1] + f[3]) / 2 - (l[1] + l[3]) / 2)
        length = round(l[5] + back, 3)
        out.append([round(f[0], 3), round(f[1], 3), round(f[4], 3), length])
        roads.append({'index': len(roads), 'loop': int(idx[i + 1] & 1), 'length': length, 'nodes': out})
        stations += [[roads[-1]['index'], k - s, round(nodes[k][0], 1), round(nodes[k][1], 1)] for k in range(s, e) if k in sta]
    if not roads:
        return None, 'no railway on this map'
    return {'terrain': trn, 'roads': roads, 'station_nodes': stations}, \
        '%d road(s), %.0f km, %d station node(s) (%s)' % (len(roads), sum(r['length'] for r in roads) / 1000.0, len(stations), arc)

def rails_same(a, b):
    """(same?, worst node distance m, worst length difference m) between two rails documents."""
    ra, rb = a.get('roads') or [], b.get('roads') or []
    if len(ra) != len(rb):
        return False, None, None
    wd = wl = 0.0
    for x, y in zip(ra, rb):
        if len(x['nodes']) != len(y['nodes']) or int(x.get('loop') or 0) != int(y.get('loop') or 0):
            return False, None, None
        wl = max(wl, abs(x['length'] - y['length']))
        for p, q in zip(x['nodes'], y['nodes']):
            wd = max(wd, math.hypot(p[0] - q[0], p[1] - q[1]), abs(p[2] - q[2]))
    return (wd < 0.05 and wl < 1.0), wd, wl

# ------------------------------------------------------------------ one terrain
def descr(A, trn):
    b, _arc = A.body('trn%02d\\trndescr.dat' % trn)
    return _name_from(b, 32) if b else None

def write_json(path, doc, indent=None):
    tmp = path + '.tmp'
    with open(tmp, 'w') as f:
        json.dump(doc, f, indent=indent)
    os.replace(tmp, path)

def do_terrain(A, trn, md, overwrite=False, png=False):
    info = {'terrain': trn, 'name': descr(A, trn), 'files': {}}
    lines = []
    def put(fname, doc, note, same=None, indent=None):
        path = os.path.join(md, fname)
        if doc is None:
            lines.append('    %-34s -      %s' % (fname, note)); info['files'][fname] = None; return None
        if os.path.exists(path):
            try:
                old = json.load(open(path))
            except Exception:
                old = None
            eq = (same(doc, old) if same else (doc == old)) if old is not None else False
            verdict = 'the same as the file already there' if eq else 'DIFFERS from the file already there'
            if not overwrite:
                lines.append('    %-34s kept   %s; %s' % (fname, note, verdict)); info['files'][fname] = 'kept (%s)' % ('same' if eq else 'differs')
                return old if not eq else doc
            write_json(path, doc, indent); lines.append('    %-34s REPLACED %s; it was %s' % (fname, note, verdict)); info['files'][fname] = 'replaced'
            return doc
        write_json(path, doc, indent); lines.append('    %-34s written %s' % (fname, note)); info['files'][fname] = 'written'
        return doc
    tt, note = build_tables(A, trn)
    tt_used = put('trn_tables_trn%02d.json' % trn, tt, note, indent=1)
    if tt is not None:
        info.update(scenes=tt['counts']['gsi'], objects=tt['counts']['goi'], destructible=sum(len(v) for v in tt['scene_objects'].values()),
                    scene_types=sorted({s['type_name'] for s in tt['gsi'] if s['type_name']}),
                    camps=sorted({s['camp'] for s in tt['gsi']}), ports=sum(1 for s in tt['gsi'] if str(s['type_name'] or '').strip().lower() == 'port'))
        pr, note = build_profiles(A, trn, tt)
        put('fa_scene_profiles_trn%02d.json' % trn, pr, note, indent=1)
        if pr is not None:
            info['scenes_with_storage'] = sum(1 for v in pr['scenes'].values() if any(v['caps'].values()))
    else:
        lines.append('    %-34s -      needs the tables' % ('fa_scene_profiles_trn%02d.json' % trn))
    rl, note = build_rails(A, trn)
    if rl is not None:
        path = os.path.join(md, 'rails_trn%02d.json' % trn)
        if os.path.exists(path):                               # a station radius set by hand stays
            try:
                sr = json.load(open(path)).get('station_radius')
                if sr:
                    rl['station_radius'] = sr
            except Exception:
                pass
        info.update(roads=len(rl['roads']), rail_km=round(sum(r['length'] for r in rl['roads']) / 1000.0, 1))
        def _same(new, old):
            ok, wd, wl = rails_same(new, old)
            _same.note = '' if wd is None else ' (worst node %.3f m, worst length %.2f m apart)' % (wd, wl)
            return ok
        _same.note = ''
        put('rails_trn%02d.json' % trn, rl, note, same=_same)
        if _same.note:
            lines[-1] += _same.note
    else:
        lines.append('    %-34s -      %s' % ('rails_trn%02d.json' % trn, note)); info['roads'] = 0
    body, arc = A.body('trn%02d\\typemap.sft' % trn)
    if body is not None and len(body) > 0x6c and struct.unpack_from('<I', body, 0)[0] == 0x6c:
        try:
            M = WM.parse_typemap(body); fine, coarse, nx, ny = WM.build(M)
            n, on_water, ports, ports_ok = WM.sanity(M, fine, nx, tt_used)
            water = sum(bin(x).count('1') for x in fine) * 100.0 / (nx * ny)
            out = os.path.join(md, 'water_trn%02d.bin' % trn); size = WM.write_bin(out, M, fine, coarse, nx, ny)
            ok = (tt_used is None) or (on_water * 20 <= max(1, n) and ports_ok == ports)
            lines.append('    %-34s written %d x %d cells of %g m, %.1f%% water; %d of %d land scenes on water, %d of %d ports at the water%s (%d bytes)'
                         % ('water_trn%02d.bin' % trn, nx, ny, M['cell'] / WM.sub(M), water, on_water, n, ports_ok, ports, '' if ok else '  <-- CHECK', size))
            info.update(size_km=round((M['cell'] * M['W']) / 1000.0, 1), water_pct=round(water, 1), water_check='ok' if ok else 'check',
                        scenes_on_water=on_water); info['files']['water_trn%02d.bin' % trn] = 'written'
            if png:
                try:
                    WM.picture(os.path.join(md, 'water_trn%02d.png' % trn), M, fine, nx, ny, tt_used)
                except ImportError:
                    pass
        except Exception as e:
            lines.append('    %-34s -      TypeMap.sft not understood (%s)' % ('water_trn%02d.bin' % trn, e))
    else:
        lines.append('    %-34s -      no TypeMap.sft' % ('water_trn%02d.bin' % trn))
    return info, lines

def main(argv):
    flags = {a for a in argv if a.startswith('--')}; args = [a for a in argv if not a.startswith('--')]
    if not args:
        print(__doc__); return 2
    A = Archives(args[0])
    if not A.arcs:
        print('no Data0N.all archives in ' + args[0]); return 1
    md = os.path.join(HERE, 'mapdata'); os.makedirs(md, exist_ok=True)
    have = A.terrains()
    full = sorted(t for t, f in have.items() if 'table.gsi' in f or 'typemap.sft' in f)
    print('archives: %s; terrain folders: %d, with map data: %s' % (' '.join(A.arcs), len(have), ' '.join(str(t) for t in full)))
    skipped = sorted(set(have) - set(full))
    if skipped:
        print('no map data (only %s): %s' % (', '.join(sorted({f for t in skipped for f in have[t]}))[:60], ' '.join(str(t) for t in skipped)))
    if '--list' in flags:
        for t in full:
            f = have[t]
            print('  trn%02d %-22s %s' % (t, descr(A, t) or '?', ' '.join(sorted(x.replace('table.', '') for x in f if not x.startswith('roads')))))
        return 0
    todo = [int(a) for a in args[1:]] or full
    index = {}
    ipath = os.path.join(md, 'terrains.json')
    if os.path.exists(ipath):
        try:
            index = json.load(open(ipath))
        except Exception:
            index = {}
    for trn in todo:
        if trn not in have:
            print('trn%02d: not in the archives' % trn); continue
        info, lines = do_terrain(A, trn, md, overwrite='--overwrite' in flags, png='--png' in flags)
        print('trn%02d %s: %s scenes, %s objects, %s port(s), %s railway road(s)' % (trn, info.get('name') or '?', info.get('scenes', '-'), info.get('objects', '-'),
                                                                               info.get('ports', '-'), info.get('roads', '-')))
        print('\n'.join(lines))
        index[str(trn)] = info
    write_json(ipath, {k: index[k] for k in sorted(index, key=int)}, indent=1)
    print('index: mapdata\\terrains.json (%d terrains)' % len(index))
    return 0

if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
