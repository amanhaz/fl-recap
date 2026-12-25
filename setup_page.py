"""The page that asks where your projects are. It stops once the recap opens, unless it's started with --serve."""
import json, mimetypes, os, re, time, zoneinfo, secrets, subprocess, sys, threading, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import url2pathname
import places

HERE = Path(__file__).resolve().parent
SAVED = HERE / "output" / "folders.json"
PICK = ("import tkinter as t;from tkinter import filedialog as f;r=t.Tk();r.withdraw();r.attributes('-topmost',True);"
        "import sys;sys.stdout.buffer.write(f.askdirectory(title='Choose a folder with FL Studio projects').encode())")

def remembered():
    try:
        got = [f for f in json.loads(SAVED.read_text(encoding="utf-8")) if isinstance(f, str)]
        if got: return got
    except (OSError, ValueError): pass
    return places.project_folders()

def use_timezone(name):
    """A container runs on UTC, so take the browser's time zone. Otherwise midnight sessions land at the wrong hour."""
    if name and hasattr(time, "tzset"):
        try: zoneinfo.ZoneInfo(name)
        except (ValueError, OSError, zoneinfo.ZoneInfoNotFoundError): return
        os.environ["TZ"] = name; time.tzset()

def run(make, Problem, year, show, serve=None):
    token, state, lock = secrets.token_urlsafe(16), {"text": ""}, threading.Lock()
    home, recap = "/" if serve else "/" + token, {"html": None, "songs": []}
    def log(s): state["text"] = s; print(s, flush=True)

    class Page(BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def reply(self, body, kind="application/json"):
            body = body.encode() if isinstance(body, str) else json.dumps(body).encode()
            self.send_response(200); self.send_header("Content-Type", kind + "; charset=utf-8"); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
        def local(self):   # stops other websites from reaching this page through your browser
            return re.fullmatch(r"(localhost|127\.0\.0\.1)(:\d+)?", self.headers.get("Host", ""))
        def song(self, path):
            """Sends audio, in pieces when asked, so the player can skip ahead."""
            size = os.path.getsize(path); m = re.fullmatch(r"bytes=(\d+)-(\d*)", self.headers.get("Range", ""))
            a = int(m[1]) if m else 0; b = min(int(m[2]) if m and m[2] else size - 1, size - 1)
            if a > b: return self.send_error(416)
            self.send_response(206 if m else 200); self.send_header("Content-Type", mimetypes.guess_type(path)[0] or "audio/mpeg")
            self.send_header("Accept-Ranges", "bytes"); self.send_header("Content-Length", str(b - a + 1))
            if m: self.send_header("Content-Range", f"bytes {a}-{b}/{size}")
            self.end_headers(); left = b - a + 1
            with open(path, "rb") as h:
                h.seek(a)
                while left and (d := h.read(min(left, 1 << 16))):
                    try: self.wfile.write(d)
                    except OSError: return
                    left -= len(d)
        def do_GET(self):
            if not self.local(): return self.send_error(403)
            if serve and self.path == "/recap" and recap["html"]: return self.reply(recap["html"], "text/html")
            if serve and (m := re.fullmatch(r"/song/(\d+)", self.path)) and int(m[1]) < len(recap["songs"]): return self.song(recap["songs"][int(m[1])])
            if self.path != home: return self.send_error(404)
            data = dict(token=token, pick=not serve, folders=remembered(), year=year, example="D:\\Music\\FL Projects" if sys.platform == "win32" else "/Users/you/Music/FL Projects")
            self.reply((HERE / "setup.html").read_text(encoding="utf-8").replace("/*SETUP*/null", json.dumps(data).replace("<", "\\u003c")), "text/html")
        def do_POST(self):
            if not self.local(): return self.send_error(403)
            if not secrets.compare_digest(self.headers.get("X-Token", "").encode(), token.encode()): return self.send_error(403)
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            if self.path == "/status": return self.reply(state)
            if self.path == "/pick" and not serve:
                r = subprocess.run([sys.executable, "-c", PICK], capture_output=True)
                if r.returncode: return self.reply({"error": "The folder window couldn't open here. Type or paste the path instead."})
                p = r.stdout.decode(); return self.reply({"path": os.path.normpath(p) if p else ""})
            if self.path != "/make": return self.send_error(404)
            with lock:
                try:
                    if serve: use_timezone(body.get("zone"))
                    page = make(body["folders"], int(body["year"]), log)
                    SAVED.write_text(json.dumps(body["folders"]), encoding="utf-8")
                except Problem as e: return self.reply({"error": str(e)})
                except Exception as e:
                    print(f"{type(e).__name__}: {e}", file=sys.stderr)
                    return self.reply({"error": "Something went wrong while making the recap. The details are in the FL Recap window."})
                if serve:
                    songs = []
                    def link(m): songs.append(url2pathname(urlparse(json.loads(m[1])).path)); return f'"src": "/song/{len(songs) - 1}"'
                    recap["html"] = re.sub(r'"src": ("file:[^"]+")', link, page.read_text(encoding="utf-8")); recap["songs"] = songs
                    log("Your recap is ready"); return self.reply({"go": "/recap"})
                log(f"Your recap: {page}")
                if show: webbrowser.open(page.as_uri())
                self.reply({"ok": True})
                threading.Timer(1, server.shutdown).start()

    server = ThreadingHTTPServer(("0.0.0.0" if os.environ.get("FL_RECAP_FOLDERS") else "127.0.0.1", serve or 0), Page)   # Docker needs 0.0.0.0; server.daemon_threads = True
    url = f"http://127.0.0.1:{server.server_port}{home}"
    print(f"Choose your project folders here: {url}\nPress Ctrl+C to stop.", flush=True)
    if show: webbrowser.open(url)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
