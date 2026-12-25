"""Finds and reads FL Studio projects saved in one year. Never writes to them."""
import os, re, uuid, struct, json, datetime
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
SKIP = {"windows", "program files", "program files (x86)", "programdata", "$recycle.bin", "appdata", "library", "node_modules", ".git", "system volume information"}

def walk(root, lo, hi):
    out, stack = [], [root]
    while stack:
        d = stack.pop()
        try:
            with os.scandir(d) as it:
                for e in it:
                    try:
                        if e.is_dir(follow_symlinks=False):
                            if e.name.lower() not in SKIP and e.name[0] != "." and not getattr(e, "is_junction", bool)(): stack.append(e.path)
                        elif e.name.lower().endswith(".flp"):
                            s = e.stat()
                            if lo <= s.st_mtime < hi: out.append((e.path, s.st_size, s.st_mtime))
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

def plugin_names(roots):
    """Plugin id -> name, from FL Studio's own plugin database."""
    out = {}
    for root in roots:
        d = os.path.join(root, "Documents", "Image-Line", "FL Studio", "Presets", "Plugin database", "Installed")
        for folder, _, files in os.walk(d):
            for f in files:
                if not f.lower().endswith(".nfo"): continue
                try:
                    with open(os.path.join(folder, f), encoding="utf-8", errors="ignore") as h: t = h.read()
                except OSError: continue
                ids = dict(re.findall(r"ps_file_guid_(\d+)=\{([^}]+)\}", t))
                for i, n in re.findall(r"ps_file_name_(\d+)=(.+)", t):
                    if i in ids: out[ids[i].upper()] = n.strip()
    return out

def parse(f):
    path, size, mtime = f
    r = dict(path=path, size=size, mtime=mtime, gens=[], fx=[], samples=[], notes=0, keys=[0]*12, bpm=None, created=None, spent=None, ver=None, title=None, channels=0, patterns=0)
    try:
        with open(path, "rb") as h: b = h.read()
        if b[:4] != b"FLhd": raise ValueError("not flp")
        p = 8 + struct.unpack_from("<I", b, 4)[0]
        if b[p:p+4] != b"FLdt": raise ValueError("no data")
        p += 8; n = len(b); mode = None; cur = None; major = 0; pats = set()
        def flush():
            nonlocal cur
            if cur and cur[0]: r["gens" if cur[2] == "ch" else "fx"].append([cur[0], cur[1]])
            cur = None
        while p < n:
            e = b[p]; p += 1
            if e < 64: p += 1; continue
            if e < 128:
                v = struct.unpack_from("<H", b, p)[0]; p += 2
                if e == 64: flush(); mode = "ch"; r["channels"] += 1
                elif e == 65: pats.add(v)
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
            elif e == 236: flush(); mode = "mx"
            elif e == 201:
                flush(); nm = text(d); cur = [nm if nm and nm != "Fruity Wrapper" else None, None, mode or "ch"]
            elif e == 213 and cur and cur[0] is None:
                nm, vd = wrapped(d); cur[0], cur[1] = nm, vd or "?"
            elif e == 196 and l > 2: r["samples"].append(text(d))
            elif e == 224:
                by = {}
                for o in range(0, l - 23, 24):
                    by.setdefault(struct.unpack_from("<H", d, o + 6)[0], []).append(struct.unpack_from("<H", d, o + 12)[0])
                for ks in by.values():
                    r["notes"] += len(ks)
                    if len({k % 12 for k in ks}) >= 3:  # leave drums out of the key guess
                        for k in ks: r["keys"][k % 12] += 1
        flush(); r["patterns"] = len(pats)
        if p != n: r["err"] = f"end {p}/{n}"
    except Exception as x: r["err"] = f"{type(x).__name__}: {x}"
    return r

def scan(roots, year, cache, log=print):
    """Parsed saves from `year`. A save copied into several folders counts once."""
    lo, hi = (datetime.datetime(y, 1, 1).timestamp() for y in (year, year + 1))
    with ThreadPoolExecutor(8) as ex: files = [f for l in ex.map(lambda r: walk(r, lo, hi), roots) for f in l]
    uniq = {}
    for f in files:
        k = (os.path.basename(f[0]).lower(), f[1], int(f[2]))
        if k not in uniq or (len(f[0]), f[0]) < (len(uniq[k][0]), uniq[k][0]): uniq[k] = f
    old = {}
    if os.path.exists(cache):
        with open(cache, encoding="utf-8") as h:
            for line in h:
                r = json.loads(line); old[(r["path"], r["size"], r["mtime"])] = r
    todo = [f for f in uniq.values() if f not in old]
    log(f"{len(files)} saves from {year}, {len(uniq)} unique, {len(todo)} new to read")
    done = [old[f] for f in uniq.values() if f in old]
    if todo:
        with ProcessPoolExecutor(min(6, os.cpu_count() or 2)) as ex: done += ex.map(parse, todo, chunksize=16)
    with open(cache + ".tmp", "w", encoding="utf-8") as h:
        for r in done: h.write(json.dumps(r) + "\n")
    os.replace(cache + ".tmp", cache)
    return done
