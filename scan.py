"""Finds and reads FL Studio projects saved in one year. Never writes to them."""
import os, re, uuid, struct, json, datetime
import music, places, rules
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
VERSION = 10  # raise when parse() changes, so old caches are read again

def walk(root, hi):
    """Every project last saved before `hi`."""
    out, stack = [], [root]
    while stack:
        d = stack.pop()
        try:
            with os.scandir(d) as it:
                for e in it:
                    try:
                        if e.is_dir(follow_symlinks=False):
                            if e.name.lower() not in rules.SKIP_FOLDERS and e.name[0] != "." and not getattr(e, "is_junction", bool)(): stack.append(e.path)
                        elif e.name.lower().endswith(".flp"):
                            s = e.stat()
                            if s.st_mtime < hi: out.append((e.path, s.st_size, s.st_mtime, bool(getattr(s, "st_file_attributes", 0) & 0x400000)))   # last: only in the cloud
                    except OSError: pass
        except OSError: pass
    return out

def text(b):
    if len(b) > 1 and b[1] == 0 or b[-2:] == b"\0\0": return b.decode("utf-16-le", "ignore").rstrip("\0")
    return b.decode("latin-1").rstrip("\0")

def wrapped(b):
    """Name and vendor of a third-party plugin (event 213)."""
    p, r = 4, {}
    while p + 12 <= len(b):
        i, n = struct.unpack_from("<IQ", b, p); p += 12
        if n > len(b) - p: break
        if i == 52 and n == 16: r[i] = str(uuid.UUID(bytes_le=b[p:p+n])).upper()
        elif i in (54, 56): r[i] = b[p:p+n].decode("utf-8", "ignore").rstrip("\0")
        p += n
    name = r.get(54)
    if name and name.startswith("WaveShell"): name = "waves:" + r.get(52, "")  # every Waves plugin shares this name
    return name, r.get(56)

def plugin_names():
    """Plugin id -> name, from FL Studio's own plugin database."""
    out = {}
    for folder, _, files in os.walk(os.path.join(places.user_data(), "Presets", "Plugin database", "Installed")):
        for f in files:
            if not f.lower().endswith(".nfo"): continue
            try:
                with open(os.path.join(folder, f), encoding="utf-8", errors="ignore") as h: t = h.read()
            except OSError: continue
            ids = dict(re.findall(r"ps_file_guid_(\d+)=\{([^}]+)\}", t))
            for i, n in re.findall(r"ps_file_name_(\d+)=(.+)", t):
                if i in ids: out[ids[i].upper()] = n.strip()
    return out

def templates():
    """FL's templates and the person's own, so a project isn't credited with what its template loaded."""
    out = [dict(created=None, samples=t["samples"], gens=[[n, None] for n in t["instruments"]], fx=[[n, None] for n in t["effects"]], stock=True) for t in rules.DEFAULT_PROJECTS]
    for f in places.template_files():
        try: s = os.stat(f)
        except OSError: continue
        r = parse((f, s.st_size, s.st_mtime))
        if "err" not in r: out.append(dict(r, stock=not places.inside(f, places.user_data())))
    return out

def parse(f):
    path, size, mtime = f
    r = dict(v=VERSION, path=path, size=size, mtime=mtime, gens=[], fx=[], samples=[], notes=0, keys=[0]*12, bpm=None, created=None, spent=None, ver=None, title=None, channels=0, patterns=0, secs=0, chords=[], bass=[])
    try:
        with open(path, "rb") as h: b = h.read()
        if b[:4] != b"FLhd": raise ValueError("not flp")
        p = 8 + struct.unpack_from("<I", b, 4)[0]
        if b[p:p+4] != b"FLdt": raise ValueError("no data")
        p += 8; n = len(b); mode = None; cur = None; major = 0; pats = set(); pat = ch = None
        ppq = struct.unpack_from("<H", b, 12)[0]; kind, cname, plug, plays, parts = {}, {}, {}, [], {}
        def flush():
            nonlocal cur
            if cur and cur[0]: r["gens" if cur[2] == "ch" else "fx"].append([cur[0], cur[1]])
            cur = None
        while p < n:
            e = b[p]; p += 1
            if e < 64:
                if e == 21 and ch is not None: kind[ch] = b[p]
                p += 1; continue
            if e < 128:
                v = struct.unpack_from("<H", b, p)[0]; p += 2
                if e == 64: flush(); mode = "ch"; ch = v; kind[v] = 0
                elif e == 65: pat = v; pats.add(v)
                elif e == 66 and not r["bpm"]: r["bpm"] = v
                continue
            if e < 192:
                if e == 172 and major >= 26: p += 3; continue
                v = struct.unpack_from("<I", b, p)[0]; p += 4
                if e == 156: r["bpm"] = v / 1000
                continue
            l = s = 0
            while True:
                c = b[p]; p += 1; l |= (c & 127) << s; s += 7
                if c < 128: break
            d = b[p:p+l]; p += l
            if e == 199:
                r["ver"] = d.decode("latin-1").rstrip("\0"); major = int(r["ver"].split(".")[0])
            elif e == 194: r["title"] = text(d)
            elif e == 237 and l >= 16: r["created"], r["spent"] = struct.unpack_from("<dd", d)
            elif e == 236: flush(); mode = "mx"; ch = None
            elif e == 203 and ch is not None: cname[ch] = text(d)
            elif e == 233 and l: plays.append(d)
            elif e == 201:
                flush(); nm = text(d); cur = [nm if nm and nm != "Fruity Wrapper" else None, None, mode or "ch"]
                if ch is not None: plug[ch] = cur[0]
            elif e == 213 and cur and cur[0] is None:
                nm, vd = wrapped(d); cur[0], cur[1] = nm, vd or "?"
                if ch is not None: plug[ch] = nm
            elif e == 196 and l > 2:
                r["samples"].append(text(d))
                if ch is not None: cname.setdefault(ch, re.split(r"[\\/]", text(d))[-1])
            elif e == 224:
                for o in range(0, l - 23, 24):
                    pos, _, c, ln, k = struct.unpack_from("<IHHIH", d, o)
                    parts.setdefault((pat, c), []).append((pos, ln, k))
        flush(); r["patterns"] = len(pats); r["channels"] = sum(k != 5 for k in kind.values())  # 5 = automation
        for (_, c), ns in parts.items():
            r["notes"] += len(ns)
        ends = [0]; tracks = []
        for d in plays:
            # clips grew from 32 to 60 to 88 bytes over the years, so measure them: each has 20480 at byte 4
            size = next((z for z in range(32, 257, 4) if len(d) % z == 0 and all(d[o + 4:o + 6] == b"\x00\x50" for o in range(0, len(d), z))), 0)
            tracks.append([])
            for o in range(0, len(d), size) if size else ():
                pos, base, item, ln = struct.unpack_from("<IHHI", d, o)
                if item > base or kind.get(item) != 5: ends.append(pos + ln)
                if item > base and not struct.unpack_from("<H", d, o + 18)[0] & 0x2000:   # a pattern that isn't muted
                    skip = struct.unpack_from("<I", d, o + 24)[0]; tracks[-1].append((pos, item - base, ln, skip if skip < 1 << 30 else 0))
        def drums(c): return re.search(rules.NOT_LOW, cname.get(c, ""), re.I) or re.search(rules.DRUM_PLUGINS, plug.get(c) or "", re.I)
        pitches = {}
        for (_, c), ns in parts.items(): pitches.setdefault(c, set()).update(k % 12 for _, _, k in ns)
        tuned = {c for c, ks in pitches.items() if (len(ks) >= 3 or music.low_part(cname.get(c, ""))) and not drums(c)}
        used = {q for t in tracks for _, q, _, _ in t}
        for every in (False, True):     # the key comes from patterns in the playlist, or from all of them when those have too few notes
            if sum(r["keys"]) >= rules.KEY_NOTES: break
            r["keys"] = [0] * 12
            for (q, _), ns in parts.items():
                if (every or q in used) and len({k % 12 for _, _, k in ns}) >= 3:  # leave drums out of the key guess
                    for _, _, k in ns: r["keys"][k % 12] += 1
        song = max(tracks, key=len, default=[]); time = {}     # the fullest arrangement
        for _, q, ln, _ in song: time[q] = time.get(q, 0) + ln
        for (q, c), ns in sorted(parts.items(), key=lambda x: -time.get(x[0][0], 0)):     # most heard first, and only patterns that are used
            if (q in time or not time) and c in tuned and music.low_part(cname.get(c, "")) and (x := music.bassline(ns, ppq)): r["bass"].append(x)
        if tuned:
            r["chords"] = music.progression(music.chords(song, parts, tuned, ppq))
            if not r["chords"]:     # not laid out yet, or never repeated: the longest loop inside one pattern
                for q in sorted({q for q, _ in parts}):
                    end = max(a + n for (z, _), ns in parts.items() if z == q for a, n, _ in ns)
                    x = music.progression(music.chords([(0, q, min(end, ppq * 4 * 64), 0)], parts, tuned, ppq), 1)
                    if len(x) > len(r["chords"]): r["chords"] = x
        if r["bpm"]: r["secs"] = max(ends) / ppq * 60 / r["bpm"]
        if p != n: r["err"] = f"end {p}/{n}"
    except Exception as x: r["err"] = f"{type(x).__name__}: {x}"
    return r

def created(path):
    """Only a project's creation time, which is near the start of the file, so thousands of old projects can be checked quickly."""
    try:
        with open(path, "rb") as h: b = h.read(4096)
        if b[:4] != b"FLhd": return None
        p = 16 + struct.unpack_from("<I", b, 4)[0]
        major = 0
        while True:
            e = b[p]; p += 1
            if e < 192: p += 1 if e < 64 else 2 if e < 128 else 3 if e == 172 and major >= 26 else 4; continue
            l = s = 0
            while True:
                c = b[p]; p += 1; l |= (c & 127) << s; s += 7
                if c < 128: break
            if e == 199: major = int(b[p:p + l].split(b".")[0])
            if e == 237: return struct.unpack_from("<d", b, p)[0]
            p += l
    except (OSError, IndexError, ValueError, struct.error): return None

def scan(roots, year, cache, log=print, progress=lambda part, text=None: None):
    """Parsed saves from `year`, and older ones of the same projects, to tell which hours are new. A save copied into several folders counts once."""
    lo, hi = (datetime.datetime(y, 1, 1).timestamp() for y in (year, year + 1))
    with ThreadPoolExecutor(8) as ex: files = [f for l in ex.map(lambda r: walk(r, hi), roots) for f in l]
    skip = [os.path.dirname(cache)] + [t for t in places.template_files()]
    uniq, older = {}, {}
    for *f, cloud in files:
        f = tuple(f); to = uniq if f[2] >= lo else older
        if to is older and cloud: continue   # reading it would download it
        if any(places.inside(f[0], s) for s in skip): continue
        k = (os.path.basename(f[0]).lower(), f[1], int(f[2]))
        if k not in to or (len(f[0]), f[0]) < (len(to[k][0]), to[k][0]): to[k] = f
    old = {}
    if os.path.exists(cache):
        with open(cache, encoding="utf-8") as h:
            for line in h:
                r = json.loads(line)
                if r.get("v") == VERSION: old[(r["path"], r["size"], r["mtime"])] = r
    todo = [f for f in uniq.values() if f not in old]
    log(f"Found {len(uniq)} saves from {year}. Reading {len(todo)} new ones...")
    done = [old[f] for f in uniq.values() if f in old]
    def read(todo, a, b, what):     # moves the loading bar from a to b
        if not todo: return []
        out = []
        with ProcessPoolExecutor(min(6, os.cpu_count() or 2)) as ex:
            for r in ex.map(parse, todo, chunksize=16):
                out.append(r)
                if len(out) % 16 == 0 or len(out) == len(todo): progress(a + (b - a) * len(out) / len(todo), f"Read {len(out):,} of {len(todo):,} {what}")
        return out
    done += read(todo, 0, .85, "saves")
    progress(.85, "Checking older projects...")
    stamps = {r["created"] for r in done if r["created"]}
    with ThreadPoolExecutor(8) as ex: born = list(ex.map(lambda f: created(f[0]), older.values()))
    same = [f for f, c in zip(older.values(), born) if c in stamps]
    done += [old[f] for f in same if f in old] + [r for r in read([f for f in same if f not in old], .9, .97, "older saves") if "err" not in r]
    with open(cache + ".tmp", "w", encoding="utf-8") as h:
        for r in done: h.write(json.dumps(r) + "\n")
    os.replace(cache + ".tmp", cache)
    return done
