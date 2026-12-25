import datetime as dt, os, struct, tempfile, unittest, uuid
from scan import parse, scan
from stats import base, build, clean, key_of

def var(e, d):
    n, out = len(d), bytes([e])
    while True:
        out += bytes([n & 127 | (128 if n > 127 else 0)]); n >>= 7
        if not n: return out + d
def u16(s): return (s + "\0").encode("utf-16-le")
def rec(i, d): return struct.pack("<IQ", i, len(d)) + d
def flp(created, spent, notes=(60, 64, 67)):
    days = (created - dt.datetime(1899, 12, 30)).total_seconds() / 86400
    wid = uuid.UUID("56535454-3337-4D6A-3337-206D6F6E6F00")
    shell = b"\x0a\0\0\0" + rec(52, wid.bytes_le) + rec(54, b"WaveShell1-VST3") + rec(56, b"Waves")
    b = var(199, b"26.1.0.1\0") + bytes([172, 0, 0, 0]) + bytes([156]) + struct.pack("<I", 140000)
    b += var(237, struct.pack("<dd", days, spent / 24))
    b += bytes([65, 1, 0]) + var(224, b"".join(struct.pack("<IHHIHH8x", i, 0, 0, 48, k, 0) for i, k in enumerate(notes)))
    b += bytes([64, 0, 0]) + var(201, u16("Sytrus")) + var(196, u16("C:\\packs\\kick.wav"))
    b += var(236, b"\0" * 12) + var(201, u16("Fruity Limiter")) + var(201, u16("Fruity Wrapper")) + var(213, shell)
    return b"FLhd" + struct.pack("<IHHH", 6, 0, 1, 96) + b"FLdt" + struct.pack("<I", len(b)) + b

class T(unittest.TestCase):
    def setUp(self): self.t = tempfile.TemporaryDirectory(); self.d = self.t.name
    def tearDown(self): self.t.cleanup()
    def put(self, name, data, when):
        p = os.path.join(self.d, name); os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as h: h.write(data)
        os.utime(p, (when.timestamp(),) * 2); return p
    def test_all(self):
        c = dt.datetime(2026, 3, 1, 22)
        self.put("song/song.flp", flp(c, 2), dt.datetime(2026, 3, 2, 0, 10))
        self.put("song/Backup/song (autosaved at 23h50).flp", flp(c, 1.5), dt.datetime(2026, 3, 1, 23, 50))
        self.put("copy/song.flp", flp(c, 2), dt.datetime(2026, 3, 2, 0, 10))
        self.put("old.flp", flp(dt.datetime(2020, 1, 1), 9), dt.datetime(2020, 1, 1))
        self.put("broken.flp", b"nope", dt.datetime(2026, 5, 1))
        cache = os.path.join(self.d, "c.jsonl")
        saves = scan([self.d], 2026, cache, log=lambda s: None)
        self.assertEqual(len(saves), 3)
        self.assertEqual(sum("err" in s for s in saves), 1)
        self.assertEqual(len(scan([self.d], 2026, cache, log=lambda s: None)), 3)
        r = build(saves, 2026, {"56535454-3337-4D6A-3337-206D6F6E6F00": "J37 Tape Mono"})
        self.assertEqual((r["projects"], r["hours"], r["streak"], r["notes"]), (1, 2.0, 2, 3))
        self.assertEqual(r["top_projects"][0]["name"], "song")
        self.assertEqual(r["gens"], [["Sytrus", 1]])
        self.assertEqual(r["fx"], [["Fruity Limiter", 1], ["J37 Tape", 1]])
        self.assertEqual(r["samples"], [["kick.wav", 1]])
        self.assertEqual(r["bpms"], [["140", 1]])
    def test_bad_timer_ignored(self):
        p = self.put("x.flp", flp(dt.datetime(2026, 1, 1), 1163), dt.datetime(2026, 9, 1))
        s = os.stat(p); self.assertEqual(build([parse((p, s.st_size, s.st_mtime))], 2026)["hours"], 0)
    def test_names(self):
        self.assertEqual(base("C:\\a\\beat 2 (autosaved at 14h07)_2.flp"), "beat 2")
        self.assertEqual(base("/a/beat (autosaved on 12-25-2026 at 6h09).flp"), "beat")
        self.assertEqual(clean("TyrellN6(x64)", {}), "TyrellN6")
        self.assertEqual(key_of([20, 0, 8, 12, 0, 10, 0, 16, 6, 0, 8, 0]), "C minor")
    def test_empty(self): self.assertIsNone(build([], 2026))

if __name__ == "__main__": unittest.main()
