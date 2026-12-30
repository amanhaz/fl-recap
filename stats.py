"""Turns a year of parsed saves into the numbers shown in the recap."""
import re, collections, statistics, datetime as dt
import music, rules
from pathlib import PureWindowsPath

NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
MAJ = [6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88]
MIN = [6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17]
SLOTS = list(rules.TIMES_OF_DAY.items())
EPOCH = dt.datetime(1899, 12, 30)   # where FL counts days from
UNNAMED, FL_MADE = re.compile(rules.UNNAMED, re.I), re.compile(rules.FL_MADE, re.I)

def kind(n):
    n = n.replace("_", " ")
    return next((k for k, rx in rules.SAMPLE_KINDS.items() if re.search(rx, n, re.I)), None)

def tidy(name, table):
    for rx, to in table.items(): name = re.sub(rx, to, name, flags=re.I)
    return name.strip()

def base(path):
    n = PureWindowsPath(path).stem if "\\" in path else path.rsplit("/", 1)[-1].rsplit(".", 1)[0]
    return re.sub(rules.SAVE_SUFFIX, "", n, flags=re.I).strip()

def key_of(h):
    if sum(h) < 24: return None
    def corr(a, b):
        ma, mb = sum(a) / 12, sum(b) / 12
        d = (sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b)) ** .5
        return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / d if d else 0
    return max((corr(h[t:] + h[:t], prof), f"{NAMES[t]} {m}") for t in range(12) for prof, m in ((MAJ, "major"), (MIN, "minor")))[1]

def both_names(key):
    """'A minor' -> 'Cmaj / Amin'. The two use the same notes, so show both."""
    t, mode = key.split(); t = (NAMES.index(t) + (3 if mode == "minor" else 0)) % 12
    return f"{NAMES[t]}maj / {NAMES[(t + 9) % 12]}min"

def top(counter, n=10): return [list(x) for x in sorted(counter.items(), key=lambda x: (-x[1], x[0].lower()))[:n]]

def clean(name, ids):
    if name.startswith("waves:"): name = re.sub(r"\s+(mono|stereo|mono/stereo)$", "", ids.get(name[6:], "Waves plugins"), flags=re.I)
    return tidy(name, rules.PLUGIN_NAMES)

def chordlist(c, major):
    out = []
    for s, n in top(c):
        parts = [(int(a), q) for a, q in (x.split(":") for x in s.split())]
        out.append([" ".join(music.roman(a, q, 0, major) for a, q in parts), n, parts])
    return out

def tempo_facts(tempo):
    """Averaging 100 and 150 gives 125, a tempo nobody used. Report the real peaks, and how empty the average is."""
    c = sum(tempo, collections.Counter()); tot = sum(c.values())
    if not tot: return None
    near = lambda b, w=3: sum(n for t, n in c.items() if abs(t - b) <= w)
    peaks = []
    for b in sorted(c, key=lambda b: (-near(b), -c[b])):
        if all(abs(b - p) > 12 for p in peaks) and near(b) >= .08 * tot: peaks.append(b)
    avg = round(sum(t * n for t, n in c.items()) / tot)
    return dict(avg=avg, avg_share=round(near(avg) / tot * 100), peaks=[[max((t for t in c if abs(t - p) <= 3), key=lambda t: c[t]), round(near(p) / tot * 100)] for p in peaks[:3]])

def items(save, ids):
    """Everything loaded in a save, as a counted bag: plugins and samples."""
    return collections.Counter([("gens", clean(n, ids)) for n, _ in save["gens"]] + [("fx", clean(n, ids)) for n, _ in save["fx"]]
        + [("smp", re.split(r"[\\/]", x)[-1]) for x in save["samples"]])

def template_of(first, bags):
    """The template a project started from: the one it shares most with, if at least half of it is there."""
    best, score = collections.Counter(), (0, 0)
    for b in bags:
        n = sum(b.values()); same = sum((b & first).values())
        if n >= 3 and same >= n / 2 and (same, -n) > score: best, score = b, (same, -n)
    return best

def songs_of(group, renames=True):
    """Splits saves with the same creation time into songs. A new song made from an old project keeps the old one's creation time."""
    def plain(n):
        while (m := re.sub(rules.VERSION_MARK, "", n, flags=re.I)) and m != n: n = m
        return n
    names = [None if UNNAMED.match(n := base(s["path"]).lower()) else plain(n) for s in group]
    there = sorted({n for n in names if n and len(n) > 2}, key=len)
    song = {n: next((k for k in there if n.startswith(k) and not n[len(k):][:1].isalpha()), n) for n in set(names) if n}
    keys = [song.get(n) for n in names]
    for order in (range(len(keys) - 2, -1, -1), range(1, len(keys))):   # saves from before it had a name belong to the name that came next
        for i in order:
            if keys[i] is None: keys[i] = keys[i + 1 if order.step < 0 else i - 1]
    out = {}
    for k, s in zip(keys, group): out.setdefault(k, []).append(s)
    out = list(out.values())
    for b in out[1:] if renames else []:      # carried on under another name, and the old name never saved again: still one song
        for a in out:
            if a is b or not a or not b: continue
            w, t = steps([a[-1], b[0]])[0]
            if 0 < w <= rules.SESSION_GAP_MINUTES * 60 and 0 <= t <= w * 1.05: b[:0] = a; a.clear(); break
    return [g for g in out if g]

def unseen(song, older, others, ids):
    """Seconds on FL's timer from before a song's first save this year that belong to it, or None if nothing older says.
    `older` are its own saves from earlier years, `others` are saves of projects it may have been made from."""
    s = song[0]; total = s["spent"] or 0
    if older: from_ = older[-1]
    else:
        can = [o for o in others if (o["spent"] or 0) <= total and o["mtime"] < s["mtime"]] or [o for o in others if (o["spent"] or 0) < total]
        if not can: return None
        mine = items(s, ids)
        def alike(o): b = items(o, ids); return 2 * sum((b & mine).values()) - sum(b.values()), o["spent"] or 0
        from_ = max(can, key=alike)
    w, t = steps([from_, s])[0]
    return max(0, min(t, w) if w > 0 else t)

def tempo_bands(tempos):
    """Up to seven equal steps across the range this person works in, whether that's 70 to 95 or 120 to 180."""
    v = sorted(t for t, n in tempos.items() for _ in range(n))
    if not v: return []
    lo, hi = v[int(len(v) * .05)], v[int(len(v) * .95)]
    for w in (2, 5, 10, 15, 20, 25, 30, 40, 60, 100):
        a = lo // w * w; n = (hi - a) // w + 1
        if n <= 7: break
    return [(a + i * w if i or lo == v[0] else 0, a + (i + 1) * w - 1 if i < n - 1 else 999) for i in range(n)]

def steps(group):
    """(real seconds, FL timer seconds) between neighbouring saves of a project."""
    return [(b["mtime"] - a["mtime"], ((b["spent"] or 0) - (a["spent"] or 0)) * 86400) for a, b in zip(group, group[1:])]

def idle_limit(groups):
    """How long someone can go without a save and still be working, in seconds. FL autosaves while you change things and
    stops when you don't, so this is read from their own rhythm: gaps where FL's timer ran the whole way."""
    lo, hi = (m * 60 for m in rules.IDLE_MINUTES)
    gaps = sorted(w for g in groups for w, t in steps(g) if 60 < w < 3 * 3600 and .95 < t / w < 1.05)
    return min(max(gaps[int(len(gaps) * .95)] * 1.5, lo), hi) if len(gaps) >= 20 else hi

def working_share(groups, limit):
    """How much of the time a project is open is spent working, judged from every stretch where the saves show it."""
    seen = [times(g, False, limit) for g in groups]; opened = sum(o for _, o in seen)
    return sum(a for a, _ in seen) / opened if opened >= 5 else 1

def times(group, new, limit, share=1):
    """(active, open) hours of a project."""
    c = credit(group, new, limit, share)
    return sum(a for _, a, _ in c) / 3600, sum(o for _, _, o in c) / 3600

def credit(group, new, limit, share=1, before=None):
    """[(when, active, open)] in seconds, one for each save. Time from before the first save that still exists can't be checked, so it counts by `share`. FL's timer runs while you're away and sometimes jumps, so it never gets more than real time.
    `before` is that earlier time in seconds, when an older save shows how much of it is this song's."""
    first = before if before is not None else (group[0]["spent"] or 0) * 86400 if new else 0
    if group[0]["created"] and first: first = min(first, max(0, group[0]["mtime"] - (EPOCH + dt.timedelta(days=group[0]["created"])).timestamp()))
    if first > rules.MAX_HOURS_A_DAY * 3600 * len({dt.date.fromtimestamp(s["mtime"]) for s in group}): first = 0   # impossible, so don't believe any of it
    out = [(group[0]["mtime"], max(min(first, limit), first * share), first)]
    for s, (w, t) in zip(group[1:], steps(group)):
        if 0 <= t <= w * 1.05: out.append((s["mtime"], min(t, w, limit), min(t, w)))
        elif w <= limit: out.append((s["mtime"], w, w))      # the timer jumped, or this save is from another version
    return out

def build(saves, year, ids={}, templates=()):
    saves = sorted((s for s in saves if "err" not in s), key=lambda s: s["mtime"])
    start = dt.datetime(year, 1, 1).timestamp(); everything, saves = saves, [s for s in saves if s["mtime"] >= start]
    if not saves: return None
    made = collections.defaultdict(list)
    stamps = {t["created"] for t in templates}     # opened a template and saved it under a new name
    for s in everything: made[s["created"] or base(s["path"]).lower()].append(s)
    groups = []     # (saves this year, saves from earlier years, seconds before the first save this year)
    for c, g in made.items():
        songs = songs_of(g, c not in stamps) if g[0]["created"] else [g]
        for song in songs:
            now, older = [s for s in song if s["mtime"] >= start], [s for s in song if s["mtime"] < start]
            if not now: continue
            others = [s for o in songs if o is not song for s in o] + [t for t in templates if t["created"] and t["created"] == c]
            groups.append((now, older, unseen(now, older, others, ids)))
    limit = idle_limit([g for g, _, _ in groups]); share = working_share([g for g, _, _ in groups], limit)
    bags = [items(t, ids) for t in templates]; from_template = 0
    stock_smp = {n for t, b in zip(templates, bags) if t.get("stock") for k, n in b if k == "smp"}   # sounds FL puts in every new project

    C = collections.Counter
    gens, fx, samples, keys, bpms = C(), C(), C(), C(), C()
    vst_i, vst_fx, fl_i, fl_fx, makers, prog, moves, bass, kinds = C(), C(), C(), C(), C(), C(), C(), C(), collections.defaultdict(C)
    monthly = [C() for _ in range(12)]
    at_hour = [0] * 24     # how many projects were worked on during each hour of the day
    tempo, bass_other, modes, loops = [C() for _ in SLOTS], C(), C(), []
    projects, notes, started, audio, chorded = [], 0, 0, {}, 0
    for g, older, before in groups:
        last = g[-1]
        born = EPOCH + dt.timedelta(days=last["created"]) if last["created"] and 0 < last["created"] < 80000 else None
        new = not older and (born is None or born.year == year or before is not None)
        started += new
        days = {dt.date.fromtimestamp(s["mtime"]) for s in g}
        spent = credit(g, new, limit, share, before); hours, opened = (sum(c[i] for c in spent) / 3600 for i in (1, 2))
        for h in {dt.datetime.fromtimestamp(s["mtime"]).hour for s in g}: at_hour[h] += 1
        names = C(n for s in g if not UNNAMED.match(n := base(s["path"])))
        name = names.most_common(1)[0][0] if names else "untitled"
        tpl = template_of(items(g[0], ids), bags); from_template += bool(tpl)
        added = {x for x in items(last, ids) - tpl if x[0] != "smp" or not (x[1] in stock_smp or re.search(rules.STOCK_SAMPLES, x[1], re.I) or FL_MADE.search(x[1]))}
        projects.append(dict(name=name, hours=hours, open=opened, saves=len(g), days=len(days), secs=last["secs"], channels=last["channels"],
            synths=len(last["gens"]), new=new, notes=last["notes"]))
        audio[len(projects) - 1] = dict(path=last["path"], mtime=last["mtime"], paths=[s["path"] for s in g], names=list(names))
        for when, active, _ in spent: monthly[dt.datetime.fromtimestamp(when).month - 1][len(projects) - 1] += active / 3600
        projects[-1]["id"] = len(projects) - 1
        both = {}
        for src, own, stock in (("gens", vst_i, fl_i), ("fx", vst_fx, fl_fx)):
            for n, v in {clean(n, ids): v for n, v in last[src]}.items():
                if (src, n) not in added: continue
                (own if v else stock)[n] += 1
                if v and v != "?": both[tidy(v, rules.MAKER_NAMES)] = 1
        for v in both: makers[v] += 1
        k0 = key_of(last["keys"]); tonic = NAMES.index(k0.split()[0]) if k0 else None
        if k0:
            modes[k0.split()[1]] += 1
            if last["chords"]:
                chorded += 1; loops.append(((tonic + 3) % 12 if k0.endswith("minor") else tonic, last["chords"]))
        for src, dst in (("b808", bass), ("bass", bass_other)):
            for x in {" ".join(b[:4]) for b in last[src] if len(set(b)) > 1}: dst[x] += 1
        if last["bpm"] and (hours * 60 >= rules.TOUCHED_MINUTES or len({int(s["mtime"] // 600) for s in g}) >= 3):
            per = [set() for _ in SLOTS]
            for s in g: per[(dt.datetime.fromtimestamp(s["mtime"]).hour // 6 - 1) % 4].add((int(s["mtime"] // 600), round(s["bpm"] or last["bpm"])))
            for i, blocks in enumerate(per):
                if not blocks: continue
                w = min(len(blocks), 12)   # one marathon project can't decide a whole time of day
                b = C(x[1] for x in blocks).most_common(1)[0][0]
                tempo[i][b] += w
            bpms[round(last["bpm"])] += 1
        notes += last["notes"]
        for k, n in added: {"gens": gens, "fx": fx, "smp": samples}[k][n] += 1
        for k, n in added:
            if k == "smp" and (kd := kind(n)): kinds[kd][n] += 1
        if k := key_of(last["keys"]): keys[both_names(k)] += 1

    # sessions from save times
    sessions, a = [], None
    for s in saves:
        t = s["mtime"]
        if a and t - b <= rules.SESSION_GAP_MINUTES * 60: b = t
        else:
            if a: sessions.append((a, b))
            a = b = t
    sessions.append((a, b))
    long = max(sessions, key=lambda x: x[1] - x[0])

    blocks = {int(s["mtime"] // 600) for s in saves}   # 10-minute blocks, so frequent autosaves don't skew the clock
    hour, wday, day = [0] * 24, [0] * 7, C()
    for b_ in blocks:
        d = dt.datetime.fromtimestamp(b_ * 600); hour[d.hour] += 1; wday[d.weekday()] += 1; day[d.date()] += 1
    ds = sorted(day); run = best = 1; end = ds[0]
    for x, y in zip(ds, ds[1:]):
        run = run + 1 if (y - x).days == 1 else 1
        if run > best: best, end = run, y
    today = max(dt.date.today(), ds[-1])
    months = []
    for m in monthly[:today.month if today.year == year else 12]:
        named_ = C({i: h for i, h in m.items() if projects[i]["name"] != "untitled" and h > 0}).most_common(1)
        months.append(dict(hours=round(sum(m.values()), 1), project=projects[named_[0][0]]["name"] if named_ else "", project_hours=round(named_[0][1], 1) if named_ else 0))
    projects.sort(key=lambda p: (-p["hours"], -p["saves"], p["name"].lower()))
    named = [p for p in projects if p["name"] != "untitled"]
    major = modes["major"] > modes["minor"]        # write chords the way this person mostly works
    for tonic, ch in loops:
        home = (tonic + 9) % 12 if not major else tonic   # tonic is always the major one of the pair
        seen, seen2 = set(), set()
        for c in ch:
            seq = music.loop([f"{(int(r) - home) % 12}:{music.triad(q)}" for r, q in (x.split(":") for x in c)])
            if len(set(seq)) >= 3 and len(seq) <= 8: seen.add(" ".join(music.turn(seq)))
            seen2 |= {" ".join(p) for p in zip(seq, seq[1:] + seq[:1]) if p[0] != p[1]}
        for x in seen: prog[x] += 1
        for x in seen2: moves[x] += 1
    bands = tempo_bands(sum(tempo, C()))
    heat = [[sum(n for b, n in t.items() if lo <= b <= hi) for lo, hi in bands] for t in tempo]
    is808 = sum(bass.values()) >= 3 or not bass_other
    timed = [p["hours"] for p in projects if p["hours"] * 60 >= 1]
    laid = [p["secs"] for p in projects if p["secs"] >= 1]
    songs = [s for s in laid if s >= 60]
    def most(k):
        p = max(projects, key=lambda p: p[k]); return dict(name=p["name"], n=p[k])
    more = dict(avg_hours=round(sum(timed) / len(timed), 2) if timed else 0, mid_hours=round(statistics.median(timed), 2) if timed else 0,
        vst_i=top(vst_i), vst_fx=top(vst_fx), fl_i=top(fl_i), fl_fx=top(fl_fx), makers=top(makers, 3),
        kinds=[[k, *kinds[k].most_common(1)[0]] for k in rules.SAMPLE_KINDS if kinds[k]],
        heat=heat, bands=bands, from_template=from_template, major=major, slots=[s for s, _ in SLOTS], slot_bpm=[t.most_common(1)[0][0] if t else None for t in tempo],
        prog=chordlist(prog, major), moves=chordlist(moves, major), chord_projects=chorded, tempo=tempo_facts(tempo), bass=top(bass if is808 else bass_other), is808=is808, laid=len(laid), songs=len(songs), song_secs=round(sum(songs) / len(songs)) if songs else 0,
        mid_secs=round(statistics.median(songs)) if songs else 0, longest_song=dict(name=(p := max(projects, key=lambda p: p["secs"]))["name"], n=round(p["secs"])),
        most_channels=most("channels"), most_synths=most("synths"), most_notes=most("notes"),
        quick=sum(p["days"] == 1 for p in projects), _audio=[dict(audio[p["id"]], name=p["name"]) for p in named[:40] if p["secs"] >= 15])
    return dict(more, months=months, year=year, through=ds[-1].isoformat(), hours=round(sum(p["hours"] for p in projects), 1), open_hours=round(sum(p["open"] for p in projects), 1), idle_minutes=round(limit / 60), working_share=round(share * 100),
        days_so_far=((min(today, dt.date(year, 12, 31)) - dt.date(year, 1, 1)).days + 1), streak_live=(today - end).days <= 1,
        session_hours=round(sum(b - a for a, b in sessions) / 3600, 1),
        saves=len(saves), projects=len(projects), started=started, untitled=len(projects) - len(named),
        top_projects=[dict(p, hours=round(p["hours"], 1)) for p in named[:10]],
        gens=top(gens), fx=top(fx), n_plugins=len(set(gens) | set(fx)), samples=top(samples), n_samples=len(samples),
        keys=top(keys), bpms=top(C({str(k): v for k, v in bpms.items()})), notes=notes,
        hour=hour, at_hour=at_hour, wday=wday, days={d.isoformat(): n for d, n in sorted(day.items())}, streak=best, streak_end=end.isoformat(),
        longest=round((long[1] - long[0]) / 3600, 1), longest_day=dt.date.fromtimestamp(long[0]).isoformat())
