"""FL Recap: your year in FL Studio, read from your own project files.

    python recap.py                     this year, projects in your home folder
    python recap.py --year 2025
    python recap.py --folder D:\\Music   look here instead (repeat for more folders)
    python recap.py --demo              made-up data
"""
import argparse, datetime, json, os, random, sys, webbrowser
from pathlib import Path
from scan import scan, plugin_names
from stats import build

HERE = Path(__file__).resolve().parent

def demo(year):
    r = random.Random(7)
    days = {}
    d = datetime.date(year, 1, 1)
    while d.year == year:
        if r.random() < .25 + .3 * (d.month in (3, 7, 8, 11)) or datetime.date(year, 8, 3) <= d <= datetime.date(year, 8, 15): days[d.isoformat()] = r.randint(1, 20)
        d += datetime.timedelta(days=1)
    return dict(year=year, through=max(days), hours=214.5, session_hours=160, saves=3120, projects=96, started=88, untitled=9,
        top_projects=[dict(name=n, hours=h, saves=s, days=x) for n, h, s, x in [("night bus", 21.4, 212, 14), ("glass garden v3", 16.2, 180, 9), ("untitled banger", 12.8, 121, 8), ("rain on the 38", 9.1, 90, 5), ("last one i swear", 7.7, 71, 6)]],
        gens=[["Serum", 51], ["FLEX", 44], ["Vital", 30], ["Sytrus", 17], ["3x Osc", 12]],
        fx=[["Fruity Limiter", 80], ["Fruity Parametric EQ 2", 74], ["Fruity Reeverb 2", 52], ["OTT", 47], ["Gross Beat", 21]],
        n_plugins=64, samples=[["dusty kick 04.wav", 38], ["snap layered.wav", 29], ["open hat bright.wav", 27], ["vinyl loop.wav", 14], ["sub C.wav", 11]], n_samples=812,
        keys=[["F minor", 14], ["A minor", 11], ["C# minor", 8]], bpms=[["140", 22], ["150", 17], ["128", 12]], notes=18342,
        hour=[60, 44, 25, 9, 3, 1, 0, 0, 2, 5, 9, 12, 15, 18, 22, 26, 31, 34, 38, 47, 63, 80, 92, 78], wday=[90, 84, 99, 101, 130, 160, 142],
        days=days, streak=13, streak_end=f"{year}-08-15", longest=6.5, longest_day=f"{year}-11-21")

def main():
    a = argparse.ArgumentParser(description="Your year in FL Studio, read from your own project files.")
    a.add_argument("--year", type=int, default=datetime.date.today().year)
    a.add_argument("--folder", action="append", help="folder to search (default: your home folder)")
    a.add_argument("--demo", action="store_true", help="use made-up data")
    a.add_argument("--no-open", action="store_true", help="don't open the browser")
    a = a.parse_args()
    out = HERE / "output"; out.mkdir(exist_ok=True)
    if a.demo: data = demo(a.year)
    else:
        home = os.path.expanduser("~")
        for f in a.folder or []:
            if not os.path.isdir(f): sys.exit(f"Folder not found: {f}")
        print("Looking for FL Studio projects...")
        saves = scan(a.folder or [home], a.year, str(out / f"cache-{a.year}.jsonl"))
        bad = sum("err" in s for s in saves)
        if bad: print(f"Skipped {bad} files that couldn't be read")
        data = build(saves, a.year, plugin_names([home]))
        if not data: sys.exit(f"No FL Studio projects saved in {a.year}. Use --folder to point at where you keep them.")
    page = out / ("demo.html" if a.demo else f"recap-{a.year}.html")
    html = (HERE / "template.html").read_text(encoding="utf-8")
    page.write_text(html.replace("/*DATA*/null", json.dumps(data).replace("<", "\\u003c")), encoding="utf-8")
    print(f"Your recap: {page}")
    if not a.no_open: webbrowser.open(page.as_uri())

if __name__ == "__main__": main()
