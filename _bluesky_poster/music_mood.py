"""
Tone-aware TikTok music: pick a track whose mood matches the meme.

Each queue item can carry a "mood" (one of the moods in music_moods.json). Tracks are
tagged in music_moods.json by title. The pick is any track tagged with the meme's mood
(falling back to deadpan, the house style), and avoids the tracks used in the last few
TikTok posts so the same song doesn't play twice in a row.
"""
import json
import os
import random
import re

HERE = os.path.dirname(os.path.abspath(__file__))
MOODS_PATH = os.path.join(HERE, "music_moods.json")
DEFAULT_MOOD = "deadpan"          # the captions' house style
AVOID_RECENT = 3                  # don't reuse any of the last N TikTok tracks if there's a choice

# Fallback for queue items with no "mood": guess from hashtags, caption and alt text.
# First match wins, so the more specific moods come first.
_GUESS = [
    ("wholesome", r"#wholesome|#dogs|#cats|#bunny|#selfcare|#knitting|#crochet|\bcozy\b|\bsweet\b"),
    ("nostalgic", r"#nostalgia|#80s|#90s|#history|#medieval|#vintage|#retro|1900s|1920s|19th-century"),
    ("chaotic", r"\brage\b|\bscream|\bunhinged\b|\bangr(y|iest)\b"),
    ("sneaky", r"#truecrime|\bvillain|\bsuspect|\balibi\b|\bprank|\bsneak|\bscheme|\bsecret"),
    ("silly", r"#shitpost|#cursed|#puns|#comics|#cartoons|#dadjokes|#looneytunes|#muppets|#simpsons|#garfield"),
    ("deadpan", r"#relatable|#mentalhealth|#work|#darkhumor|#adulting"),
]


def load_moods(path=MOODS_PATH):
    with open(path, "r", encoding="utf-8-sig") as fh:
        data = json.load(fh)
    return {_norm(t): [m.lower() for m in moods] for t, moods in data.get("tracks", {}).items()}, \
        set(data.get("moods", {}))


def _norm(title):
    return re.sub(r"\s+", " ", title).strip().lower()


def track_title(name):
    """'music_19 - Lofi Hip-Hop.mp3' -> 'Lofi Hip-Hop'."""
    base = os.path.basename(name)
    if base.startswith("music_"):
        base = base[len("music_"):]
    base = os.path.splitext(base)[0]
    return re.sub(r"^\s*\d+\s*[-_.)]\s*", "", base).strip()


def meme_mood(item, known=None):
    """The item's mood, or a guess from its hashtags/caption/alt text."""
    mood = (item.get("mood") or "").strip().lower()
    if mood and (not known or mood in known):
        return mood
    text = " ".join([" ".join(item.get("hashtags") or []), item.get("caption") or "",
                     " ".join(img.get("alt", "") for img in item.get("images") or [])]).lower()
    for m, pattern in _GUESS:
        if re.search(pattern, text):
            return m
    return DEFAULT_MOOD


def recent_tracks(log_path, n=AVOID_RECENT):
    """Titles of the last n tracks the TikTok posts used, read from post_log.txt."""
    try:
        with open(log_path, "r", encoding="utf-8", errors="replace") as fh:
            lines = fh.readlines()[-400:]
    except OSError:
        return []
    found = []
    for line in reversed(lines):
        m = re.search(r"video with music \((.+?\.(?:mp3|m4a|aac|wav|ogg))", line, re.I)
        if m:
            found.append(_norm(track_title(m.group(1))))
            if len(found) >= n:
                break
    return found


def choose_track(names, item, log_path=None, rng=random):
    """Pick one of `names` (music file names) for this queue item. Returns (name, mood)."""
    if not names:
        return None, None
    try:
        tags, known = load_moods()
    except (OSError, ValueError):
        tags, known = {}, set()
    mood = meme_mood(item, known)

    def tagged(m):
        return [n for n in names if m in tags.get(_norm(track_title(n)), [])]

    pool = tagged(mood) or tagged(DEFAULT_MOOD) or list(names)

    # Skip the last few tracks if there's anything else left; at worst skip just the last one.
    recent = recent_tracks(log_path) if log_path else []
    for skip in (set(recent), set(recent[:1]), set()):
        fresh = [n for n in pool if _norm(track_title(n)) not in skip]
        if fresh:
            return rng.choice(fresh), mood
