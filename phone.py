"""Shows the recap on a phone: a read-only page on your own network or through a tunnel, and the QR code that opens it."""
import ipaddress, json, mimetypes, os, re, secrets, socket, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse
from urllib.request import url2pathname

def for_web(page, prefix):
    """The recap plays songs straight from disk. Over a network they need web addresses instead."""
    songs = []
    def link(m): songs.append(url2pathname(urlparse(json.loads(m[1])).path)); return f'"src": "{prefix}{len(songs) - 1}"'
    return re.sub(r'"src": ("file:[^"]+")', link, page.read_text(encoding="utf-8")), songs

def send_song(h, path):
    """Sends audio, in pieces when asked, so the player can skip ahead."""
    try: size = os.path.getsize(path)
    except OSError: return h.send_error(404)
    m = re.fullmatch(r"bytes=(\d+)-(\d*)", h.headers.get("Range", ""))
    a = int(m[1]) if m else 0; b = min(int(m[2]) if m and m[2] else size - 1, size - 1)
    if a > b: return h.send_error(416)
    h.send_response(206 if m else 200); h.send_header("Content-Type", mimetypes.guess_type(path)[0] or "audio/mpeg")
    h.send_header("Accept-Ranges", "bytes"); h.send_header("Cache-Control", "private"); h.send_header("Content-Length", str(b - a + 1))
    if m: h.send_header("Content-Range", f"bytes {a}-{b}/{size}")
    h.end_headers(); left = b - a + 1
    with open(path, "rb") as f:
        f.seek(a)
        while left and (d := f.read(min(left, 1 << 16))):
            try: h.wfile.write(d)
            except OSError: return
            left -= len(d)

def addresses():
    """This computer's addresses on local networks, the one it normally uses first."""
    found = []
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s: s.connect(("192.0.2.1", 9)); found.append(s.getsockname()[0])   # sends nothing, only picks a route
    except OSError: pass
    try: found += socket.gethostbyname_ex(socket.gethostname())[2]
    except OSError: pass
    ok = lambda a: (i := ipaddress.ip_address(a)).is_private and not i.is_loopback and not i.is_link_local and not i.is_unspecified
    return [a for a in dict.fromkeys(found) if ok(a)]

class Share:
    """Serves one recap and its songs, and nothing else, to anyone who has the link."""
    def __init__(self, used=lambda: None, bind="0.0.0.0"):
        share, self.key, self.html, self.songs = self, secrets.token_urlsafe(12), "", []
        class Page(BaseHTTPRequestHandler):
            timeout = 60
            def log_message(self, *a): pass
            def do_GET(self):
                key, _, rest = self.path[1:].partition("/")
                if not secrets.compare_digest(key.encode(), share.key.encode()): return self.send_error(404)
                used()
                if (m := re.fullmatch(r"song/(\d{1,3})", rest)) and int(m[1]) < len(share.songs): return send_song(self, share.songs[int(m[1])])
                if rest: return self.send_error(404)
                body = share.html.encode()
                self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store"); self.send_header("Referrer-Policy", "no-referrer"); self.end_headers(); self.wfile.write(body)
        self.server = ThreadingHTTPServer((bind, 0), Page); self.server.daemon_threads = True
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
    def show(self, page): self.html, self.songs = for_web(page, f"/{self.key}/song/")
    def link(self, address): return (address if "://" in address else f"http://{address}:{self.server.server_port}") + f"/{self.key}"
    def close(self): self.server.shutdown(); self.server.server_close()

def qr(text):
    """A QR code as rows of 0s and 1s. Always size 5 with low error correction, which fits any link made here."""
    data, N = text.encode(), 37
    if len(data) > 106: raise ValueError("too long for this QR code")
    bits = "0100" + f"{len(data):08b}" + "".join(f"{b:08b}" for b in data) + "0000"
    words = [int(bits[i:i + 8], 2) for i in range(0, len(bits), 8)]
    words += [(236, 17)[i % 2] for i in range(108 - len(words))]
    # Reed-Solomon: 26 check bytes
    exp = [1]
    for _ in range(254): exp.append(exp[-1] << 1 ^ (285 if exp[-1] > 127 else 0))
    log = {v: i for i, v in enumerate(exp)}
    mul = lambda a, b: exp[(log[a] + log[b]) % 255] if a and b else 0
    gen = [1]
    for i in range(26): gen = [a ^ mul(b, exp[i]) for a, b in zip(gen + [0], [0] + gen)]
    rest = words + [0] * 26
    for i in range(108):
        lead = rest[i]
        for j, g in enumerate(gen): rest[i + j] ^= mul(lead, g)
    stream = "".join(f"{w:08b}" for w in words + rest[108:]) + "0" * 7
    # The fixed parts: three corners, the small square, the dotted lines and the format
    m = [[None] * N for _ in range(N)]
    for r0, c0 in ((0, 0), (0, N - 7), (N - 7, 0)):
        for r in range(-1, 8):
            for c in range(-1, 8):
                if 0 <= r0 + r < N and 0 <= c0 + c < N: m[r0 + r][c0 + c] = int(max(abs(r - 3), abs(c - 3)) in (0, 1, 3))
    for r in range(-2, 3):
        for c in range(-2, 3): m[30 + r][30 + c] = int(max(abs(r), abs(c)) != 1)
    for i in range(8, N - 8): m[6][i] = m[i][6] = 1 - i % 2
    first = [(8, c) for c in (0, 1, 2, 3, 4, 5, 7, 8)] + [(r, 8) for r in (7, 5, 4, 3, 2, 1, 0)]
    second = [(N - 1 - i, 8) for i in range(7)] + [(8, N - 8 + i) for i in range(8)]
    for spots in (first, second):
        for (r, c), b in zip(spots, "111011111000100"): m[r][c] = int(b)
    m[N - 8][8] = 1
    # The data, zigzagging up and down in pairs of columns from the right
    bit, up = iter(stream), True
    for right in (*range(N - 1, 6, -2), 5, 3, 1):
        for r in (range(N - 1, -1, -1) if up else range(N)):
            for c in (right, right - 1):
                if m[r][c] is None: m[r][c] = int(next(bit)) ^ ((r + c) % 2 == 0)
        up = not up
    return ["".join(str(int(v)) for v in row) for row in m]
