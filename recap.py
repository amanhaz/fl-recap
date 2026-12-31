"""FL Recap: your year in FL Studio, read from your own project files.

    python recap.py                      asks where your projects are, in your browser
    python recap.py --folder D:\\Music    skip the question (repeat for more folders)
    python recap.py --year 2025
    python recap.py --demo               made-up data
"""
import sys
if sys.version_info < (3, 9): sys.exit("FL Recap needs Python 3.9 or newer: https://www.python.org/downloads/")
import argparse, datetime, json, multiprocessing, os, webbrowser
from pathlib import Path
import places
from demo import demo
from exports import exported
from scan import scan, plugin_names, templates
from stats import build

HERE = Path(places.assets())
OUT = Path(places.data_folder())

class Problem(Exception): """Something the person can fix, in words they can read."""

def songs(audio, want=5):
    found = []
    for a in audio:
        if f := exported(a["paths"], a["names"]): found.append(dict(name=a["name"], src=Path(f).as_uri()))
        if len(found) == want: break
    return found

def write(data, name):
    OUT.mkdir(parents=True, exist_ok=True); page = OUT / name
    html = (HERE / "template.html").read_text(encoding="utf-8")
    page.write_text(html.replace("/*DATA*/null", json.dumps(data).replace("<", "\\u003c")), encoding="utf-8")
    return page

def make(folders, year, log=print, progress=lambda part, text=None: None):
    folders = [os.path.abspath(os.path.expanduser(os.path.expandvars(f))) for f in folders]
    if not folders: raise Problem("Add at least one folder.")
    if missing := [f for f in folders if not os.path.isdir(f)]: raise Problem("These folders don't exist:\n" + "\n".join(missing))
    folders = [f for i, f in enumerate(folders) if not any(places.inside(f, g) and (f != g or j < i) for j, g in enumerate(folders) if j != i)]
    OUT.mkdir(parents=True, exist_ok=True)
    log("Looking for projects...")
    saves = scan(folders, year, str(OUT / f"cache-{year}.jsonl"), log, progress)
    if bad := sum("err" in s for s in saves): log(f"Skipped {bad} files that couldn't be read")
    log("Adding it all up..."); progress(.97)
    data = build(saves, year, plugin_names(), templates())
    if not data: raise Problem(f"No FL Studio projects saved in {year} were found there. Try another folder or year.")
    data["songs_audio"] = songs(data.pop("_audio"))
    return write(data, f"recap-{year}.html")

def main():
    a = argparse.ArgumentParser(description="Your year in FL Studio, read from your own project files.")
    a.add_argument("--year", type=int, default=datetime.date.today().year)
    a.add_argument("--folder", action="append", help="search this folder without asking (repeat for more)")
    a.add_argument("--demo", action="store_true", help="use made-up data")
    a.add_argument("--serve", type=int, metavar="PORT", help="keep running as a web page on this port (used by Docker)")
    a.add_argument("--no-open", action="store_true", help="don't open the browser")
    a.add_argument("--pick", help=argparse.SUPPRESS)
    a.add_argument("--check", metavar="FILE", help=argparse.SUPPRESS)
    a = a.parse_args()
    if a.check:   # used when building the app: can it make a recap, and get and start the tunnel program?
        import subprocess, tunnel
        page = write(demo(a.year), "demo.html"); said = subprocess.run([str(tunnel.program(OUT)), "--version"], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60, check=True, **tunnel.HIDE).stdout
        return Path(a.check).write_text(f"{page.stat().st_size} bytes, {said}", encoding="utf-8")
    if a.pick:
        import setup_page
        return setup_page.pick(a.pick)
    if not a.demo and not a.folder:
        import setup_page
        return setup_page.run(make, Problem, a.year, not a.no_open and not a.serve, a.serve)
    try: page = write(demo(a.year), "demo.html") if a.demo else make(a.folder, a.year)
    except Problem as e: sys.exit(str(e))
    print(f"Your recap: {page}")
    if not a.no_open: webbrowser.open(page.as_uri())

if __name__ == "__main__":
    multiprocessing.freeze_support()   # lets the app start its helper processes
    main()
