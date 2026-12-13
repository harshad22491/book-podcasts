"""The owner's last choices, kept in one small file on this PC."""
import json
import os
from pathlib import Path

from engine import MODEL, MODELS
from studio import MOST

FILE = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "Book Podcasts" / "settings.json"
DEFAULTS = {"episodes": MODEL, "david": MODEL, "speed": MOST}


def load(file=FILE):
    """Saved choices. Anything missing or no longer offered falls back to the first-time setting."""
    try:
        saved = json.loads(file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        saved = {}
    chosen = dict(DEFAULTS)
    if isinstance(saved, dict):
        chosen |= {k: saved[k] for k in ("episodes", "david") if saved.get(k) in list(MODELS)}
        if saved.get("speed") in range(1, MOST + 1):
            chosen["speed"] = int(saved["speed"])
    return chosen


def save(chosen, file=FILE):
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps(chosen), encoding="utf-8")
