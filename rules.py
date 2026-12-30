"""Every pattern and lookup table the recap uses. Change these to fit how you name things.
Patterns are regular expressions and ignore upper and lower case."""

# Sample types: name -> pattern. The first match wins, so "808 kick" is a kick.
SAMPLE_KINDS = {
    "Kick": r"kick|\bkik\b|\bbd\b",
    "Snare": r"snare|\bsnr?\b",
    "Clap": r"clap",
    "Hi-hat": r"hi-?hat|\bhats?\b|\bhh\b",
    "Percussion": r"perc|rim|conga|bongo|shaker|tom\b|cowbell",
    "808": r"808|\bsub\b",
}

# Which channels carry the low end. Drums and vocals are ruled out first.
NOT_LOW = r"kick|clap|snare|hi-?hat|hats?\b|perc|cowbell|tom\b|rim|vocals?|cymbal|crash|clave|conga|maraca|shaker"
LOW_PARTS = {
    "808": r"(?<![a-z0-9])808(?!\d)",
    "bass": r"(?<![a-z])(sub|bass|basses|bassline|sub ?bass|reese)(?![a-z])",
}

# Audio FL makes by itself (bounces and recordings), which isn't counted as a sample.
FL_MADE = r"\(consolidated\)|_\d{4}-\d\d-\d\d \d\d-\d\d-\d\d"

# The drums in FL's default project. They're in everyone's files, so they never count.
STOCK_SAMPLES = r"^(Basic 808 (Kick|Clap|HiHat|Snare)|(Kick|Clap|Hat|Snare) Basic)\.wav$"

# What FL's default projects load, for computers where that FL version isn't installed (and for Docker).
_KIT = ["Basic 808 Kick.wav", "Basic 808 Clap.wav", "Basic 808 HiHat.wav", "Basic 808 Snare.wav"]
DEFAULT_PROJECTS = [
    {"samples": _KIT, "instruments": [], "effects": []},
    {"samples": _KIT, "instruments": [], "effects": ["Fruity Limiter"]},           # "Basic with limiter", older versions
    {"samples": _KIT, "instruments": ["FLEX"], "effects": ["Emphasizer"]},         # "Basic with limiter", FL Studio 2026
]

# What FL adds to a file name when it autosaves, removed to get the project's name.
SAVE_SUFFIX = r"(\s*\((autosaved|overwritten|backup)[^)]*\)(_\d+)?)+$"
# Endings that mark another version of the same song, like "v2", "final" or "copy (2)". Anything else added to a
# name only counts as a version when the name without it is there too: "song 2" next to "song", but not "beat 12" next to "beat 13".
VERSION_MARK = r"[\s_.\-(\[]+(v(er(sion)?)?[\s.]?\d+|final|copy|mix|master(ed)?|new|old|backup|wip|alt|edit)[\s_.()\[\]-]*\d*[\s)\]]*$"
UNNAMED = r"^(untitled|new project|project_?\d*|)$"

# Clean-up of plugin and maker names: pattern -> replacement.
PLUGIN_NAMES = {r"\s*[(_]?x64\)?$": "", r"\s+vst3?$": ""}
MAKER_NAMES = {r"[ ,]+(inc|llc|gmbh|ltd|audio)\.?$": ""}

# Chord shapes: semitones above the root -> name.
CHORDS = {
    (0, 4, 7): "", (0, 3, 7): "m", (0, 3, 6): "dim", (0, 4, 8): "aug", (0, 2, 7): "sus2", (0, 5, 7): "sus4",
    (0, 4, 7, 11): "maj7", (0, 4, 7, 10): "7", (0, 3, 7, 10): "m7", (0, 3, 7, 11): "mM7", (0, 3, 6, 10): "m7b5", (0, 3, 6, 9): "dim7",
    (0, 2, 4, 7): "add9", (0, 2, 3, 7): "madd9", (0, 2, 4, 7, 11): "maj9", (0, 2, 3, 7, 10): "m9", (0, 2, 4, 7, 10): "9",
}

# Times of day: name -> the hour it starts. Each lasts six hours.
TIMES_OF_DAY = {"Morning": 6, "Afternoon": 12, "Evening": 18, "Late night": 0}

SESSION_GAP_MINUTES = 45   # saves closer together than this are one session
IDLE_MINUTES = (10, 60)    # the longest gap between saves that still counts as working is measured per person, within these limits
MAX_HOURS_A_DAY = 16       # a project timer that claims more than this for each day it was saved is ignored
TOUCHED_MINUTES = 20       # tempo only counts projects worked on this long, so FL's default 130 BPM doesn't win

SKIP_FOLDERS = {"windows", "program files", "program files (x86)", "programdata", "$recycle.bin", "appdata", "library", "node_modules", "system volume information"}
AUDIO_TYPES = {".mp3", ".wav", ".ogg", ".flac", ".m4a"}
