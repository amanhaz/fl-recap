"""The page that asks where your projects are. It's served to this computer only and stops once the recap opens."""
import json, os, secrets, subprocess, sys, threading, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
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

def run(make, Problem, year, show):
    token, state, lock = secrets.token_urlsafe(16), {"text": ""}, threading.Lock()
    def log(s): state["text"] = s; print(s, flush=True)

    class Page(BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def reply(self, body, kind="application/json"):
            body = body.encode() if isinstance(body, str) else json.dumps(body).encode()
            self.send_response(200); self.send_header("Content-Type", kind + "; charset=utf-8"); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
        def do_GET(self):
            if self.path != "/" + token: return self.send_error(404)
            data = dict(token=token, folders=remembered(), year=year, example="D:\\Music\\FL Projects" if sys.platform == "win32" else "/Users/you/Music/FL Projects")
            self.reply((HERE / "setup.html").read_text(encoding="utf-8").replace("/*SETUP*/null", json.dumps(data).replace("<", "\\u003c")), "text/html")
        def do_POST(self):
            if not secrets.compare_digest(self.headers.get("X-Token", "").encode(), token.encode()): return self.send_error(403)
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            if self.path == "/status": return self.reply(state)
            if self.path == "/pick":
                r = subprocess.run([sys.executable, "-c", PICK], capture_output=True)
                if r.returncode: return self.reply({"error": "The folder window couldn't open here. Type or paste the path instead."})
                p = r.stdout.decode(); return self.reply({"path": os.path.normpath(p) if p else ""})
            if self.path != "/make": return self.send_error(404)
            with lock:
                try:
                    page = make(body["folders"], int(body["year"]), log)
                    SAVED.write_text(json.dumps(body["folders"]), encoding="utf-8")
                except Problem as e: return self.reply({"error": str(e)})
                except Exception as e:
                    print(f"{type(e).__name__}: {e}", file=sys.stderr)
                    return self.reply({"error": "Something went wrong while making the recap. The details are in the FL Recap window."})
                log(f"Your recap: {page}")
                if show: webbrowser.open(page.as_uri())
                self.reply({"ok": True})
                threading.Timer(1, server.shutdown).start()

    server = ThreadingHTTPServer(("127.0.0.1", 0), Page); server.daemon_threads = True
    url = f"http://127.0.0.1:{server.server_port}/{token}"
    print(f"Choose your project folders here: {url}\nPress Ctrl+C to stop.", flush=True)
    if show: webbrowser.open(url)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
