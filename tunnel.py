"""A temporary public https link to a page on this computer.

Cloudflare's free tunnel program (cloudflared) comes first. If Cloudflare says no, localtunnel.me is the backup: it needs
no program, but asks each visitor for a password.

cloudflared is only downloaded when someone asks for a link. The version and its fingerprints are fixed here, so nothing else can run in its place.
To update: change VERSION and copy the new fingerprints from https://github.com/cloudflare/cloudflared/releases
"""
import atexit, hashlib, io, ipaddress, json, os, platform, re, socket, subprocess, sys, tarfile, threading, time
from pathlib import Path
from urllib.request import Request, urlopen

VERSION = "2026.12.2"
FILES = {
    ("win32", "x86"): ("cloudflared-windows-amd64.exe", "6957105acaf646bd45a85f651057bde93738a7124dc41d6324f8abfe530a7264"),
    ("darwin", "arm"): ("cloudflared-darwin-arm64.tgz", "9a01239dc2fbdb1af4b7ea7230db612069ae2e6a2ca4466ee70e18b04b7156e3"),
    ("darwin", "x86"): ("cloudflared-darwin-amd64.tgz", "f64432dc7b116f78f70853900cc2bb2fd8bc2d9b38acd704b23dcdce2cacfa97"),
    ("linux", "x86"): ("cloudflared-linux-amd64", "758796d8fdea3c095a6899865e50a7a80b99d12d63a6e0e881ac14dcb1da51c2"),
    ("linux", "arm"): ("cloudflared-linux-arm64", "4dcab96c353485a9b7f3919c2762f2875560553469460c821a696b6f16e2d947"),
}
HIDE = {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}

class Trouble(Exception): """Something went wrong, in words the person can read."""

def fetch(url, accept="*/*"):
    try:
        with urlopen(Request(url, headers={"Accept": accept}), timeout=30) as r: return r.read()
    except OSError:   # Python on a Mac can lack the certificates that curl has
        try: return subprocess.run(["curl", "-fsSL", "--max-time", "300", "-H", f"Accept: {accept}", url], capture_output=True, check=True, stdin=subprocess.DEVNULL, **HIDE).stdout
        except (OSError, subprocess.CalledProcessError): raise Trouble("Cloudflare's tunnel program couldn't be downloaded. Check your internet and try again.")

def program(folder):
    """The tunnel program, downloaded the first time and checked every time."""
    chip = "arm" if platform.machine().lower() in ("arm64", "aarch64") and sys.platform != "win32" else "x86"
    if (sys.platform, chip) not in FILES: raise Trouble("Opening over the internet isn't available on this computer.")
    name, want = FILES[sys.platform, chip]
    kept = Path(folder) / f"{VERSION}-{name}"
    ok = lambda b: hashlib.sha256(b).hexdigest() == want
    data = kept.read_bytes() if kept.exists() else b""
    if not ok(data):
        data = fetch(f"https://github.com/cloudflare/cloudflared/releases/download/{VERSION}/{name}")
        if not ok(data): raise Trouble("The downloaded tunnel program didn't match Cloudflare's, so it wasn't used. Try again later.")
        kept.parent.mkdir(parents=True, exist_ok=True); kept.write_bytes(data)
    if not name.endswith(".tgz"): kept.chmod(0o755); return kept
    exe = kept.with_suffix("")
    with tarfile.open(fileobj=io.BytesIO(data)) as t: exe.write_bytes(t.extractfile("cloudflared").read())
    exe.chmod(0o755); return exe

def settle(name, wait=20):
    """A new link takes a few seconds to exist. A phone that asks too early is told there's no such site, and its
    network remembers that for a while. So this asks Cloudflare directly, where asking early does no harm."""
    end = time.time() + wait
    while time.time() < end:
        try: live = "Answer" in json.loads(fetch(f"https://1.1.1.1/dns-query?name={name}&type=A", "application/dns-json"))
        except (Trouble, ValueError): time.sleep(8); return   # can't ask from here, so just allow time
        time.sleep(4 if live else 1)   # other lookup services can be a little behind
        if live: return

def tie(process):
    """On Windows, ends the tunnel even if this app is closed by force."""
    if sys.platform != "win32": return
    import ctypes
    from ctypes import wintypes as w
    k = ctypes.WinDLL("kernel32"); k.CreateJobObjectW.restype = w.HANDLE; k.CreateJobObjectW.argtypes = [ctypes.c_void_p, w.LPCWSTR]
    k.SetInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD]; k.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
    class Limits(ctypes.Structure):
        _fields_ = [("a", ctypes.c_int64 * 2), ("flags", w.DWORD), ("b", ctypes.c_size_t * 2), ("c", w.DWORD), ("d", ctypes.c_size_t), ("e", w.DWORD * 2), ("io", ctypes.c_uint64 * 6), ("f", ctypes.c_size_t * 4)]
    job, limits = k.CreateJobObjectW(None, None), Limits(flags=0x2000)   # end everything in the job when this app ends
    k.SetInformationJobObject(job, 9, ctypes.byref(limits), ctypes.sizeof(limits)); k.AssignProcessToJobObject(job, int(process._handle))
    return job

class Tunnel:
    password = None
    def __init__(self, port, folder, wait=45):
        exe = program(folder); blank = Path(folder) / "empty.yml"; blank.write_text("", encoding="utf-8")   # so a person's own Cloudflare settings aren't used
        try: self.process = subprocess.Popen([str(exe), "tunnel", "--config", str(blank), "--no-autoupdate", "--url", f"http://127.0.0.1:{port}"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, **HIDE)
        except OSError: raise Trouble("Cloudflare's tunnel program couldn't start. Your antivirus may have blocked it.")
        self.job = tie(self.process); atexit.register(self.close)
        self.address, self.busy, ready = None, False, threading.Event()
        def read():
            for line in self.process.stderr:
                if not self.address and (m := re.search(rb"https://(?!api\.)[a-z0-9-]+\.trycloudflare\.com", line)): self.address = m[0].decode()
                if b"status 429" in line or b"429 Too Many" in line: self.busy = True
                if self.address and b"Registered tunnel connection" in line: ready.set()
            ready.set()
        threading.Thread(target=read, daemon=True).start()
        if not ready.wait(wait) or not self.alive(): self.close(); raise Trouble("Cloudflare has given this network too many links for now. Try again in a few minutes." if self.busy else "Cloudflare didn't give out a link. Your network may block it. Try again in a minute.")
        settle(self.address[8:])
    def alive(self): return bool(self.address) and self.process.poll() is None
    def close(self):
        if self.process.poll() is None: self.process.terminate()

def dial(host, port):
    s = socket.create_connection((host, port), timeout=15); s.settimeout(None); s.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1); return s

def pour(a, b):
    """Copies everything from one connection to the other, then ends both."""
    try:
        while d := a.recv(1 << 16): b.sendall(d)
    except OSError: pass
    for s in (a, b):
        try: s.shutdown(socket.SHUT_RDWR)
        except OSError: pass

class Backup:
    """A link from localtunnel.me. It hands visitors over connections that this computer opens and keeps waiting."""
    def __init__(self, port):
        no = Trouble("The backup link didn't work either. Try again in a few minutes.")
        try:
            got = json.loads(fetch("https://localtunnel.me/?new", "application/json")); self.address = got["url"]; there = int(got["port"])
            lines = max(1, min(int(got.get("max_conn_count") or 1), 10))
            self.password = str(ipaddress.ip_address(fetch("https://loca.lt/mytunnelpassword", "text/plain").decode().strip()))   # what its warning page asks for
        except (Trouble, ValueError, KeyError, TypeError): raise no
        if not re.fullmatch(r"https://[a-z0-9-]+\.loca\.lt", self.address): raise no
        self.port, self.there, self.open, self.fails, self.lines = port, (self.address[8:], there), True, 0, set()
        for _ in range(lines): threading.Thread(target=self.wait, daemon=True).start()
    def wait(self):
        while self.open and self.fails < 30:
            far = near = None
            try:
                far = dial(*self.there); self.lines.add(far); first = far.recv(1 << 16)
                if first:
                    self.fails = 0; near = dial("127.0.0.1", self.port); near.sendall(first)
                    threading.Thread(target=pour, args=(far, near), daemon=True).start(); pour(near, far)
                else: time.sleep(.5)
            except OSError: self.fails += 1; time.sleep(1)
            finally:
                self.lines.discard(far)
                for s in (far, near):
                    if s: s.close()
    def alive(self): return self.open and self.fails < 30
    def close(self):
        self.open = False
        for s in list(self.lines):
            try: s.shutdown(socket.SHUT_RDWR)
            except OSError: pass

def link(port, folder):
    try: return Tunnel(port, folder)
    except Trouble as first:
        try: return Backup(port)
        except Trouble: raise first
