import datetime as dt, hashlib, json, os, socket, struct, tempfile, unittest, uuid
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import phone, tunnel
from scan import parse, scan
import music
from stats import base, build, clean, key_of, tempo_facts
from collections import Counter
from unittest import mock

def var(e, d):
    n, out = len(d), bytes([e])
    while True:
        out += bytes([n & 127 | (128 if n > 127 else 0)]); n >>= 7
        if not n: return out + d
def u16(s): return (s + "\0").encode("utf-16-le")
def rec(i, d): return struct.pack("<IQ", i, len(d)) + d
def flp(created, spent, notes=(60, 64, 67), own=None, extra=(), playlist=()):
    days = (created - dt.datetime(1899, 12, 30)).total_seconds() / 86400
    wid = uuid.UUID("56535454-3337-4D6A-3337-206D6F6E6F00")
    shell = b"\x0a\0\0\0" + rec(52, wid.bytes_le) + rec(54, b"WaveShell1-VST3") + rec(56, b"Waves")
    b = var(199, b"26.1.0.1\0") + bytes([172, 0, 0, 0]) + bytes([156]) + struct.pack("<I", 140000)
    b += var(237, struct.pack("<dd", days, spent / 24))
    b += bytes([65, 1, 0]) + var(224, b"".join(struct.pack("<IHHIHH8x", i, 0, 0, 48, k, 0) for i, k in enumerate(notes)))
    if extra: b += bytes([65, 2, 0]) + var(224, b"".join(struct.pack("<IHHIHH8x", i, 0, 0, 48, k, 0) for i, k in enumerate(extra)))
    if playlist: b += var(233, b"".join(struct.pack("<IHHIHHHHIII", i * 384, 20480, 20480 + p, 384, 0, 0, 0, 0x40, 0, 0, 0) for i, p in enumerate(playlist)))
    b += bytes([64, 0, 0]) + var(201, u16("Sytrus")) + var(196, u16("C:\\packs\\kick.wav")) + (var(196, u16(own)) if own else b"")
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
        os.mkdir(os.path.join(self.d, "out")); cache = os.path.join(self.d, "out", "c.jsonl")
        bar = []; saves = scan([self.d], 2026, cache, log=lambda s: None, progress=lambda part, text=None: bar.append(part))
        self.assertEqual((bar, bar[-1] <= 1), (sorted(bar), True))     # the loading bar only moves forward
        self.assertEqual(len(saves), 3)
        self.assertEqual(sum("err" in s for s in saves), 1)
        self.assertEqual(len(scan([self.d], 2026, cache, log=lambda s: None)), 3)
        r = build(saves, 2026, {"56535454-3337-4D6A-3337-206D6F6E6F00": "J37 Tape Mono"})
        self.assertEqual((r["projects"], r["open_hours"], r["streak"], r["notes"]), (1, 1.8, 2, 3))
        self.assertEqual(r["top_projects"][0]["name"], "song")
        self.assertEqual((r["months"][2]["project"], r["months"][0]["hours"]), ("song", 0)); self.assertAlmostEqual(sum(m["hours"] for m in r["months"]), r["hours"], 1)
        self.assertEqual(r["gens"], [["Sytrus", 1]])
        self.assertEqual(r["fx"], [["Fruity Limiter", 1], ["J37 Tape", 1]])
        self.assertEqual(r["samples"], [["kick.wav", 1]])
        self.assertEqual(r["bpms"], [["140", 1]])
    def test_bad_timer_ignored(self):
        p = self.put("x.flp", flp(dt.datetime(2026, 1, 1), 1163), dt.datetime(2026, 9, 1))
        s = os.stat(p); self.assertEqual(build([parse((p, s.st_size, s.st_mtime))], 2026)["open_hours"], 0)
    def test_active_time(self):
        from stats import idle_limit, times
        def g(*xs): return [dict(mtime=m * 60, spent=t / 1440, created=None) for m, t in xs]
        steady = [g(*((i * 5, i * 5) for i in range(40)))]
        limit = idle_limit(steady); self.assertEqual(limit, 600)                       # autosaves every 5 minutes
        self.assertEqual(idle_limit([g(*((i * 30, i * 30) for i in range(40)))]), 2700)   # saves by hand every half hour
        self.assertAlmostEqual(times(g((0, 0), (5, 5), (365, 365)), True, limit)[0], .25)    # left open for six hours
        self.assertAlmostEqual(times(g((0, 0), (360, 1005), (365, 1010)), True, limit)[1], 5 / 60)   # timer jumped past real time
    def test_unseen_time_uses_own_working_share(self):
        from stats import times, working_share
        half = [g for g in [[dict(mtime=m * 60, spent=m / 1440, created=None) for m in (0, 10, 20)] for _ in range(40)]]   # always working
        self.assertAlmostEqual(working_share(half, 600), 1)
        self.assertAlmostEqual(times([dict(mtime=0, spent=4 / 24, created=None)], True, 600, .5)[0], 2)
    def test_streak_still_going(self):
        now = dt.datetime.now(); p = self.put("a.flp", flp(now - dt.timedelta(hours=1), .5), now); s = os.stat(p)
        self.assertTrue(build([parse((p, s.st_size, s.st_mtime))], now.year)["streak_live"])
    def test_names(self):
        self.assertEqual(base("C:\\a\\beat 2 (autosaved at 14h07)_2.flp"), "beat 2")
        self.assertEqual(base("/a/beat (autosaved on 12-25-2026 at 6h09).flp"), "beat")
        self.assertEqual(clean("TyrellN6(x64)", {}), "TyrellN6")
        self.assertEqual(key_of([20, 0, 8, 12, 0, 10, 0, 16, 6, 0, 8, 0]), "C minor")
    def test_key_ignores_unused_patterns(self):
        c = dt.datetime(2026, 3, 1); a_minor, other = (57, 60, 64, 57, 59, 62, 64, 57) * 4, (61, 65, 68, 61, 63, 66, 68, 61) * 12
        def read(playlist):
            p = self.put("k.flp", flp(c, 1, a_minor, extra=other, playlist=playlist), c); s = os.stat(p); r = parse((p, s.st_size, s.st_mtime))
            self.assertNotIn("err", r); return sum(r["keys"]), r["notes"], key_of(r["keys"])
        self.assertEqual(read((1, 1)), (32, 128, "A minor"))
        self.assertEqual(read(())[:2], (128, 128))     # nothing in the playlist: every pattern counts
        self.assertEqual(read((3, 3))[:2], (128, 128))     # only a pattern without notes: the same
        self.assertNotEqual(read(())[2], "A minor")
    def test_both_key_names(self):
        from stats import both_names
        self.assertEqual([both_names(k) for k in ("A minor", "C major", "F minor", "A# major")], ["Cmaj / Amin", "Cmaj / Amin", "G#maj / Fmin", "A#maj / Gmin"])
    def test_music(self):
        self.assertEqual(music.loop("a a b c d a b c d a b".split()), list("abcd"))
        self.assertEqual(music.loop("a b c a".split()), list("abc"))
        bar, song = 384, [(57, 60, 64), (53, 57, 60), (60, 64, 67), (55, 59, 62)]
        def play(parts, clips, ch={0, 1}): return music.progression(music.chords(clips, parts, ch, 96))
        block = [(i * bar, bar, k) for i, ks in enumerate(song) for k in ks]
        self.assertEqual(play({(1, 0): block}, [(0, 1, 4 * bar, 0), (4 * bar, 1, 4 * bar, 0)]), ["9:m", "5:", "0:", "7:"])
        self.assertEqual(play({(1, 0): block}, [(0, 1, 4 * bar, 0)]), [])                                            # never repeats
        roots, rest = [(i * bar, bar, ks[0] - 12) for i, ks in enumerate(song)], [(i * bar, bar, k) for i, ks in enumerate(song) for k in ks[1:]]
        for pats in ((1, 1), (1, 2)):      # split between two instruments, in one pattern or two
            clips = [(t, p, 4 * bar, 0) for t in (0, 4 * bar) for p in set(pats)]
            self.assertEqual(play({(pats[0], 0): rest, (pats[1], 1): roots}, clips), ["9:m", "5:", "0:", "7:"])
        self.assertEqual(play({(1, 0): [(i * bar, bar, k) for i, k in enumerate((57, 60, 55, 57))]}, [(0, 1, 4 * bar, 0), (4 * bar, 1, 4 * bar, 0)]), [])   # single notes aren't chords
        arp = [(i * bar + j * 96, 90, k) for i, ks in enumerate(song) for j, k in enumerate(ks)]
        twice = [(0, 1, 4 * bar, 0), (4 * bar, 1, 4 * bar, 0)]
        self.assertEqual(play({(1, 0): arp, (1, 1): roots}, twice), [])                                # a riff over a bass isn't chords
        self.assertEqual(play({(1, 0): arp}, twice), [])                                          # a line on its own is a melody
        self.assertEqual(play({(1, 0): arp, (1, 1): [(t, n, k - 24) for t, n, k in arp]}, twice), [])   # and so is one doubled by an 808
        self.assertEqual([music.roman(int(r), q, 9) for r, q in (c.split(":") for c in ("9:m", "5:", "0:", "7:"))], ["i", "VI", "III", "VII"])
        self.assertEqual([music.settle(t, ["9:m", "5:", "0:", "7:"], []) for t in (0, 5, 7)], [0, 0, 0])      # a wrong guess is put right
        self.assertEqual([music.settle(t, ["9:m", "5:", "0:"], []) for t in (0, 5)], [0, 5])                    # fits both: trust the guess
        self.assertEqual(music.turn(["8:", "3:", "0:m"]), ["0:m", "8:", "3:"])
        self.assertEqual(music.bassline([(0, 9, 36), (96, 9, 36), (192, 9, 44), (288, 9, 46)], 96), ["0", "8", "10"])
        self.assertEqual(music.bassline([(0, 9, 36), (96, 9, 43)], 96), [])
        self.assertEqual([music.low_part(n) for n in ("808 - kansas", "WV_808_x", "808 Clap", "Sub Bass", "Substance", "Bass drum kick")], ["808", "808", None, "bass", None, None])
        self.assertEqual(music.roman(7, "", 0, major=True), "V")
    def test_tempo_ignores_empty_average(self):
        t = tempo_facts([Counter({100: 10, 150: 10})])
        self.assertEqual((t["avg"], t["avg_share"], sorted(p[0] for p in t["peaks"])), (125, 0, [100, 150]))
    def test_bands_follow_the_person(self):
        from stats import tempo_bands
        for tempos in ({174: 20, 172: 5, 170: 3}, {70: 5, 82: 9, 95: 4}, {100: 9, 150: 12, 160: 3}, {126: 5}):
            b = tempo_bands(Counter(tempos)); self.assertLessEqual(len(b), 7)
            for t in tempos: self.assertEqual(sum(lo <= t <= hi for lo, hi in b), 1)
    def test_template_contents_not_credited(self):
        def save(name, gens, smp, created): return dict(path=f"/x/{name}.flp", mtime=dt.datetime(2026, 2, 1).timestamp(), created=created, spent=.1, gens=[[g, "Maker"] for g in gens], fx=[], samples=smp,
            notes=0, keys=[0] * 12, bpm=120, secs=0, channels=1, chords=[], bass=[])
        stock = dict(save("fl", [], ["fl1.wav", "fl2.wav", "fl3.wav"], 30000), stock=True)   # FL's own sounds never count, even one left behind
        r = build([save("z", ["Synth"], ["fl1.wav", "Pattern 1 (consolidated).wav", "mine.wav"], 46001)], 2026, {}, [stock])
        self.assertEqual(r["samples"], [["mine.wav", 1]])
        t = save("tpl", ["A", "B"], ["k.wav", "s.wav"], 40000)
        r = build([save("one", ["A", "B", "Lead"], ["k.wav", "s.wav", "mine.wav"], 46000), save("two", ["A", "A", "B"], ["k.wav", "s.wav"], 40000), save("three", ["A", "B"], ["k.wav", "s.wav"], 40000)], 2026, {}, [t])
        self.assertEqual((r["projects"], r["from_template"]), (3, 3))   # two and three share the template's own creation time
        self.assertEqual(r["vst_i"], [["A", 1], ["Lead", 1]]); self.assertEqual(r["samples"], [["mine.wav", 1]])
    def test_qr(self):   # this exact code was checked with two separate QR readers
        rows = phone.qr("http://192.168.1.23:54321/abcDEF123_-xyz00")
        self.assertEqual({len(r) for r in rows} | {len(rows)}, {37})
        self.assertEqual(hashlib.sha256("".join(rows).encode()).hexdigest()[:16], "51babf63f4612882")
        with self.assertRaises(ValueError): phone.qr("x" * 107)
    def test_phone_link_shows_only_the_recap(self):
        song = Path(self.d, "my song.wav"); song.write_bytes(bytes(range(100)))
        page = Path(self.d, "r.html"); page.write_text('{"src": "%s"}' % song.as_uri(), encoding="utf-8")
        s = phone.Share(); self.addCleanup(s.close); s.show(page); link = s.link(f"http://127.0.0.1:{s.server.server_port}")
        def get(u, **h):
            try:
                with urlopen(Request(u, headers=h)) as r: return r.status, r.read()
            except HTTPError as e: e.close(); return e.code, b""
        code, html = get(link)
        self.assertEqual((code, json.loads(html)["src"]), (200, f"/{s.key}/song/0"))
        self.assertEqual(get(link + "/song/0", Range="bytes=10-19"), (206, bytes(range(10, 20))))
        s.most = 4; self.assertEqual(get(link + "/song/0", Range="bytes=10-"), (206, bytes(range(10, 14))))
        root = link[:-len(s.key)]
        for bad in (root, root + "wrong", root + "song/0", link + "/song/1", link + "/../r.html", link + "/make"): self.assertEqual(get(bad)[0], 404, bad)
    def test_wrong_tunnel_program_never_runs(self):
        with mock.patch.object(tunnel, "fetch", return_value=b"something else"), mock.patch.object(tunnel.platform, "machine", return_value="x86_64"), mock.patch.object(tunnel.subprocess, "Popen") as ran:
            with self.assertRaises(tunnel.Trouble): tunnel.Tunnel(1, self.d)
        ran.assert_not_called(); self.assertEqual(os.listdir(self.d), [])
    def test_songs_made_from_an_old_project(self):
        old, day = dt.datetime(2024, 5, 1), lambda m, h=20: dt.datetime(2026, m, 1, h)
        self.put("base.flp", flp(old, 10), dt.datetime(2024, 6, 1))
        for i, n in enumerate(("night bus", "glass garden", "beat 12", "beat 13")): self.put(n + ".flp", flp(old, 14, own=n + ".wav"), day(i + 2))
        self.put("glass garden v2.flp", flp(old, 14.5, own="glass garden.wav"), day(3, 21))
        os.mkdir(os.path.join(self.d, "out")); saves = scan([self.d], 2026, os.path.join(self.d, "out", "c.jsonl"), lambda *a: None)
        d = build(saves, 2026); self.assertEqual((d["projects"], d["started"], d["hours"], d["saves"]), (4, 4, 16.5, 5))
        d = build([s for s in saves if "base" not in s["path"]], 2026); self.assertLess(d["hours"], 1)   # base is gone: never guess
    def test_song_from_last_year_only_gets_new_hours(self):
        c = dt.datetime(2025, 11, 1)
        self.put("song/Backup/song (autosaved at 20h00).flp", flp(c, 6), dt.datetime(2025, 12, 1, 20)); self.put("song/song.flp", flp(c, 9), dt.datetime(2026, 2, 1, 20))
        os.mkdir(os.path.join(self.d, "out")); d = build(scan([self.d], 2026, os.path.join(self.d, "out", "c.jsonl"), lambda *a: None), 2026)
        self.assertEqual((d["projects"], d["started"], d["hours"], d["saves"]), (1, 0, 3, 1))
    def test_songs_of(self):
        from stats import songs_of
        def n(*xs): return sorted(len(g) for g in songs_of([dict(path=f"/x/{p}.flp", mtime=m * 60, spent=t / 1440) for p, m, t in xs]))
        self.assertEqual(n(("a", 0, 0), ("a_2", 900, 9), ("a final", 1800, 20), ("a - Copy (2)", 2700, 30)), [1, 3])     # too short a name to compare
        self.assertEqual(n(("rider", 0, 0), ("rider_2", 900, 9), ("rider final", 1800, 20), ("rider - Copy (2)", 2700, 30), ("rider vComp", 3600, 40), ("riders", 4500, 50)), [1, 5])
        self.assertEqual(n(("beat 12", 0, 0), ("beat 13", 900, 9)), [1, 1])
        self.assertEqual(n(("untitled", 0, 0), ("a", 900, 9), ("b", 1800, 9)), [1, 2])
        self.assertEqual(n(("idea", 0, 0), ("night bus", 10, 10)), [2])                       # renamed while working
        self.assertEqual(n(("idea", 0, 50), ("night bus", 10, 10)), [1, 1])                   # went back to an older project
    def test_hours_count_projects_not_saves(self):
        for i in range(3): self.put("one.flp" if not i else f"one_{i}.flp", flp(dt.datetime(2026, 3, 1, 9), 1, (60, 64 + i)), dt.datetime(2026, 3, 1, 21, 10 * i))
        self.put("two.flp", flp(dt.datetime(2026, 3, 2, 9), 1), dt.datetime(2026, 3, 2, 21))
        os.mkdir(os.path.join(self.d, "out")); d = build(scan([self.d], 2026, os.path.join(self.d, "out", "c.jsonl"), lambda *a: None), 2026)
        self.assertEqual((d["projects"], d["at_hour"][21], sum(d["at_hour"])), (2, 2, 2))
    def test_backup_link(self):   # a stand-in for localtunnel's server, on this computer
        far = socket.create_server(("127.0.0.1", 0)); self.addCleanup(far.close); real = tunnel.dial
        answers = {"https://localtunnel.me/?new": b'{"url": "https://a-b.loca.lt", "port": 5, "max_conn_count": 1}', "https://loca.lt/mytunnelpassword": b"203.0.113.7"}
        s = phone.Share(); self.addCleanup(s.close); s.html = "hello"
        with mock.patch.object(tunnel, "Tunnel", side_effect=tunnel.Trouble("busy")), mock.patch.object(tunnel, "fetch", lambda u, *a: answers[u]), \
             mock.patch.object(tunnel, "dial", lambda h, p: real("127.0.0.1", far.getsockname()[1] if h == "a-b.loca.lt" else p)):
            t = tunnel.link(s.server.server_port, self.d); self.addCleanup(t.close)
            self.assertEqual((s.link(t.address), t.password), (f"https://a-b.loca.lt/{s.key}", "203.0.113.7"))
            for _ in range(2):   # one visitor after another on the same tunnel
                far.settimeout(10); c = far.accept()[0]; c.settimeout(10); c.sendall(f"GET /{s.key} HTTP/1.0\r\n\r\n".encode()); got = b""
                while d := c.recv(4096): got += d
                c.close(); self.assertTrue(got.endswith(b"hello"))
            t.close(); self.assertFalse(t.alive())
    def test_bad_backup_keeps_the_first_reason(self):
        with mock.patch.object(tunnel, "Tunnel", side_effect=tunnel.Trouble("busy")), mock.patch.object(tunnel, "fetch", return_value=b'{"url": "https://evil.example", "port": 5}'):
            with self.assertRaisesRegex(tunnel.Trouble, "busy"): tunnel.link(1, self.d)
    def test_empty(self): self.assertIsNone(build([], 2026))

if __name__ == "__main__": unittest.main()
