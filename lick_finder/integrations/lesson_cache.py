"""The cached lessons (data/lessons.json), read with no network calls.

The fetch step writes this file; everything else only reads it.
"""

import json
from pathlib import Path

from ..paths import DATA_PATH


def read_cache(path=DATA_PATH):
    """The cached lessons, with no network calls (unlike load_lessons)."""
    return json.loads(Path(path).read_text())
