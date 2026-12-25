"""Finds audio people already exported, to play behind the recap."""
import os
from rules import AUDIO_TYPES

def short(path):
    """A WAV under 20 seconds is a bounce of a part, not the song."""
    if not path.lower().endswith(".wav"): return False
    try:
        with open(path, "rb") as h: head = h.read(4096)
        i = head.find(b"fmt "); rate = int.from_bytes(head[i + 16:i + 20], "little")
        return i < 0 or not rate or os.path.getsize(path) / rate < 20
    except OSError: return True

def exported(paths, names):
    """The newest export sitting next to the project with the same name."""
    names, hits = {n.lower() for n in names}, []
    folders = {os.path.dirname(p) for p in paths}
    for d in {os.path.dirname(d) if os.path.basename(d).lower() == "backup" else d for d in folders}:
        try: files = list(os.scandir(d))
        except OSError: continue
        for f in files:
            stem, ext = os.path.splitext(f.name)
            if ext.lower() in AUDIO_TYPES and stem.lower().strip() in names and not short(f.path): hits.append(f)
    return max(hits, key=lambda f: f.stat().st_mtime).path if hits else None
