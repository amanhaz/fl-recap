"""Turns a year of parsed saves into the numbers shown in the recap."""
import re, collections, datetime as dt
from pathlib import PureWindowsPath

GAP = 45 * 60      # saves closer together than this belong to one session
MAX_DAY = 16       # FL's own timer is ignored when it claims more hours a day than this
NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
MAJ = [6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88]
MIN = [6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17]
UNNAMED = re.compile(r"^(untitled|new project|project_?\d*|)$", re.I)

def base(path):
    n = PureWindowsPath(path).stem if "\\" in path else path.rsplit("/", 1)[-1].rsplit(".", 1)[0]
    return re.sub(r"(\s*\((autosaved|overwritten|backup)[^)]*\)(_\d+)?)+$", "", n, flags=re.I).strip()

def key_of(h):
    if sum(h) < 24: return None
    def corr(a, b):
        ma, mb = sum(a) / 12, sum(b) / 12
        d = (sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b)) ** .5
        return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / d if d else 0
    return max((corr(h[t:] + h[:t], prof), f"{NAMES[t]} {m}") for t in range(12) for prof, m in ((MAJ, "major"), (MIN, "minor")))[1]

def top(counter, n=5): return [list(x) for x in sorted(counter.items(), key=lambda x: (-x[1], x[0].lower()))[:n]]

def clean(name, ids):
    if name.startswith("waves:"): name = re.sub(r"\s+(mono|stereo|mono/stereo)$", "", ids.get(name[6:], "Other Waves plugins"), flags=re.I)
    return re.sub(r"\s*[(_]?x64\)?$", "", name).strip()

def build(saves, year, ids={}):
    saves = sorted((s for s in saves if "err" not in s), key=lambda s: s["mtime"])
    if not saves: return None
    groups = collections.defaultdict(list)
    for s in saves: groups[s["created"] or base(s["path"]).lower()].append(s)

    C = collections.Counter
    gens, fx, samples, keys, bpms = C(), C(), C(), C(), C()
    projects, notes, started = [], 0, 0
    for g in groups.values():
        last = g[-1]
        born = dt.datetime(1899, 12, 30) + dt.timedelta(days=last["created"]) if last["created"] and 0 < last["created"] < 80000 else None
        new = born is None or born.year == year
        started += new
        days = {dt.date.fromtimestamp(s["mtime"]) for s in g}
        clock = [(s["spent"] or 0) * 24 for s in g]
        hours = max(clock) - (0 if new else min(clock))
        if not 0 <= hours <= MAX_DAY * len(days): hours = 0
        names = C(n for s in g if not UNNAMED.match(n := base(s["path"])))
        name = names.most_common(1)[0][0] if names else "untitled"
        projects.append(dict(name=name, hours=hours, saves=len(g), days=len(days)))
        notes += last["notes"]
        for n in {clean(x[0], ids) for x in last["gens"]}: gens[n] += 1
        for n in {clean(x[0], ids) for x in last["fx"]}: fx[n] += 1
        for n in {re.split(r"[\\/]", x)[-1] for x in last["samples"]}:
            if not n.startswith("Basic 808 "): samples[n] += 1  # FL's default template
        if last["bpm"]: bpms[round(last["bpm"])] += 1
        if k := key_of(last["keys"]): keys[k] += 1

    # sessions from save times
    sessions, a = [], None
    for s in saves:
        t = s["mtime"]
        if a and t - b <= GAP: b = t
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
    projects.sort(key=lambda p: (-p["hours"], -p["saves"], p["name"].lower()))
    named = [p for p in projects if p["name"] != "untitled"]
    return dict(year=year, through=ds[-1].isoformat(), hours=round(sum(p["hours"] for p in projects), 1),
        session_hours=round(sum(b - a for a, b in sessions) / 3600, 1),
        saves=len(saves), projects=len(projects), started=started, untitled=len(projects) - len(named),
        top_projects=[dict(p, hours=round(p["hours"], 1)) for p in named[:5]],
        gens=top(gens), fx=top(fx), n_plugins=len(set(gens) | set(fx)), samples=top(samples), n_samples=len(samples),
        keys=top(keys), bpms=top(C({str(k): v for k, v in bpms.items()})), notes=notes,
        hour=hour, wday=wday, days={d.isoformat(): n for d, n in sorted(day.items())}, streak=best, streak_end=end.isoformat(),
        longest=round((long[1] - long[0]) / 3600, 1), longest_day=dt.date.fromtimestamp(long[0]).isoformat())
