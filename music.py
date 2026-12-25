"""Names chords and finds the loops in chord and 808 parts."""
import re
import rules
DEG = ["I","bII","II","III","#III","IV","bV","V","VI","#VI","VII","#VII"]  # in a minor key
DEG_MAJOR = ["I","bII","II","bIII","III","IV","bV","V","bVI","VI","bVII","VII"]
NUM = ["1","b2","2","b3","3","4","b5","5","b6","6","b7","7"]
def low_part(name):
    """'808', 'bass' or None, from a channel or sample name."""
    if re.search(rules.NOT_LOW, name, re.I): return None
    return next((k for k, rx in rules.LOW_PARTS.items() if re.search(rx, name, re.I)), None)

def chord(pitches):
    """(root, quality) of a set of MIDI notes, preferring the lowest note as root."""
    low, pcs = min(pitches) % 12, {p % 12 for p in pitches}
    for root in [low] + sorted(pcs - {low}):
        shape = tuple(sorted((p - root) % 12 for p in pcs))
        q = rules.CHORDS.get(shape)
        if q is not None and not (root != low and q.startswith("sus")): return root, q
    return None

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

def chords(notes, ppq):
    got = []
    for _, ks in onsets(notes, ppq):
        if len({k % 12 for k in ks}) >= 3 and (c := chord(ks)): got.append(f"{c[0]}:{c[1]}")
    out = loop(got)
    if len(set(out)) > 1: return out
    end = max(p + n for p, n, _ in notes)
    if end > ppq * 4 * 64: return []
    for bar in (ppq * 4, ppq * 2):                                   # held or arpeggiated: everything sounding in a bar
        got = []
        for t in range(0, end, bar):
            ks = {k for p, n, k in notes if p < t + bar and max(p + n, p + 1) > t + ppq / 8}
            if len({k % 12 for k in ks}) >= 3 and (c := chord(ks)): got.append(f"{c[0]}:{c[1]}")
        out = loop(got)
        if len(set(out)) > 1: return out
    return []

def triad(q):
    """Plain major, minor, dim or aug, so C7 and Cmaj9 count as the same step."""
    return "m" if q.startswith("m") and not q.startswith("maj") else q[:3] if q.startswith(("dim", "aug")) else ""

def bassline(notes, ppq):
    seq = [min(ks) for _, ks in onsets(notes, ppq)]
    out = loop([NUM[(k - seq[0]) % 12] for k in seq]) if seq else []
    return out if len(out) > 1 else []
