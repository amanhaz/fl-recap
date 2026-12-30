"""Works out the chords all instruments play together, and finds the loops in chords and basslines."""
import re
import rules
DEG = ["I","bII","II","III","#III","IV","bV","V","VI","#VI","VII","#VII"]  # in a minor key
DEG_MAJOR = ["I","bII","II","bIII","III","IV","bV","V","bVI","VI","bVII","VII"]
NUM = ["1","b2","2","b3","3","4","b5","5","b6","6","b7","7"]
def low_part(name):
    """'808', 'bass' or None, from a channel or sample name."""
    if re.search(rules.NOT_LOW, name, re.I): return None
    return next((k for k, rx in rules.LOW_PARTS.items() if re.search(rx, name, re.I)), None)

def roman(root, q, key, major=False):
    n = (DEG_MAJOR if major else DEG)[(root - key) % 12]
    minor = q.startswith(("m", "dim")) and not q.startswith("maj")
    if minor: n = re.sub("[IV]+", lambda m: m[0].lower(), n); q = q[1:] if q.startswith("m") and q != "mM7" else q
    return n + {"dim": "°", "dim7": "°7", "aug": "+", "7b5": "ø7"}.get(q, q)

def turn(seq):
    """The same loop started on a different chord is the same loop: start on the home chord when there is one."""
    return min((seq[i:] + seq[:i] for i in range(len(seq))), key=lambda s: (s[0].split(":")[0] != "0", s))

def loop(tokens):
    """Smallest repeating unit: 'a b c d a b c d a b' -> 'a b c d'."""
    s = "".join(t + " " for t in tokens)
    s = re.sub(r"(?<!\S)(\S+ )\1+", r"\1", s)                       # held or repeated
    m = re.fullmatch(r"((?:\S+ )+?)\1+((?:\S+ )*)", s)
    if m and (m[1]).startswith(m[2]): s = m[1]
    out = s.split()
    if len(out) > 2 and out[0] == out[-1]: out = out[:-1]            # lands back on the start
    return out

def onsets(notes, ppq):
    """Notes that start within a 32nd of each other, in order."""
    out = []
    for pos, length, k in sorted(notes):
        if out and pos - out[-1][0] <= ppq / 8: out[-1][1].append(k)
        else: out.append((pos, [k]))
    return out

def heard(clips, parts, channels, ppq):
    """For every half bar of the song, how long each of the 12 notes sounds and which notes are low, with all instruments together,
    and how much of it has a full chord sounding at once.
    `clips` are (position, pattern, length, start inside the pattern)."""
    half = ppq * 2; out, spans = {}, {}
    notes = {}
    for (pat, c), ns in parts.items():
        if c in channels: notes.setdefault(pat, []).extend(ns)
    for pos, pat, length, skip in clips:
        for at, ln, k in notes.get(pat, ()):
            a = max(at - skip, 0); b = min(at - skip + max(ln, ppq // 2), length)
            if b <= a: continue
            a += pos; b += pos
            for i in range(a // half, (b - 1) // half + 1):
                t = min(b, (i + 1) * half) - max(a, i * half)
                if t < ppq / 4: continue   # a note that only just spills over
                w, low = out.setdefault(i, ([0] * 12, {})); w[k % 12] += t; low[k] = low.get(k, 0) + t
                spans.setdefault(i, []).append((max(a, i * half), min(b, a + max(ln, ppq // 4), (i + 1) * half), k % 12))
    return [(*out[i], *together(spans[i])) if i in out else None for i in range(max(out) + 1)] if out else []

def together(spans):
    """(time with three or more different notes at once, time with any)"""
    edges = sorted({t for a, b, _ in spans for t in (a, b)}); full = any_ = 0
    for a, b in zip(edges, edges[1:]):
        n = len({k for x, y, k in spans if x <= a and y >= b}); full += (b - a) * (n > 2); any_ += (b - a) * (n > 0)
    return full, any_

def name(w, low, full, any_):
    """(score, chord) that explains the most of what sounds. A melody, or a riff over a bass note, isn't chords. A chord needs its third, and its fifth unless the lowest note is its root."""
    total = sum(w)
    if not total or full < any_ * .25: return 0, None
    bass = min(low) % 12; best = 0, None
    for r in range(12):
        for q, third, fifth in (("", 4, 7), ("m", 3, 7), ("dim", 3, 6)):
            a, b, c = w[r], w[(r + third) % 12], w[(r + fifth) % 12]
            if min(a, b) < total * .06 or (c < total * .06 and bass != r): continue
            s = (a + b + c - .7 * (total - a - b - c)) / total + .1 * a / total + .25 * (bass == r) - .1 * (q == "dim")
            if s > best[0]: best = s, f"{r}:{q}"
    return best

def chords(clips, parts, channels, ppq):
    """The chord in each half bar, or None. It only changes inside a bar when that fits clearly better."""
    halves = heard(clips, parts, channels, ppq); out = []; halves += [None] * (len(halves) % 2)
    for x, y in zip(halves[::2], halves[1::2]):
        (sx, cx), (sy, cy) = (name(*h) if h else (0, None) for h in (x, y))
        if x and y:
            both = {k: x[1].get(k, 0) + y[1].get(k, 0) for k in {*x[1], *y[1]}}; s, c = name([a + b for a, b in zip(x[0], y[0])], both, x[2] + y[2], x[3] + y[3])
        else: s, c = max((sx, cx), (sy, cy), key=lambda v: v[0])
        out += [cx, cy] if cx and cy and cx != cy and (sx + sy) / 2 > s + .15 else [c, c]
    return out

def progression(seq, least=2):
    """The chords of the loop that fills most of the song: 2, 4 or 8 bars, at least 3 different chords, heard `least` times."""
    best = 0, None
    for size in (4, 8, 16):
        seen = {}
        for i in range(0, len(seq) - size + 1, size):
            c = tuple(seq[i:i + size])
            if None not in c and len(set(c)) >= 3: seen.setdefault(min(c[j:] + c[:j] for j in range(size)), []).append(c)
        for same in seen.values():
            if len(same) >= least and len(same) * size > best[0] * 1.3: best = len(same) * size, same[0]
    if not best[1]: return []
    out = loop(best[1])
    return out if len(out) <= 8 and len(set(out)) >= 3 else []

def settle(tonic, chords, basslines):
    """The major key these loops fit, which is the guessed one unless another fits better. Keys nearest to the guess win ties."""
    scale = {0: "", 2: "m", 4: "m", 5: "", 7: "", 9: "m", 11: "dim"}
    def fits(t):
        n = sum(scale.get((int(r) - t) % 12) == q for r, q in (c.split(":") for c in chords))
        return n * 3 + (sum((int(k) - t) % 12 in scale for b in basslines for k in b) / sum(map(len, basslines)) if basslines else 0) * (2 if chords else 1)
    def far(t): n = (t - tonic) * 7 % 12; return min(n, 12 - n)   # steps on the circle of fifths
    return max(range(12), key=lambda t: (round(fits(t), 6), -far(t), -t))

def bassline(notes, ppq):
    """The loop a bass part plays, as notes from 0 (C) to 11 (B)."""
    out = loop([str(min(ks) % 12) for _, ks in onsets(notes, ppq)])
    return out if len(set(out)) > 2 and len(out) <= 8 else []
