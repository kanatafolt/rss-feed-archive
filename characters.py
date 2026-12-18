"""Game-specific character aliases. Manual video IDs take priority."""
import json
import re
import unicodedata
from pathlib import Path
from functools import lru_cache

ROOT = Path(__file__).parent
ROSTER = json.loads((ROOT / "characters.json").read_text(encoding="utf-8"))
OVERRIDES = json.loads((ROOT / "character_overrides.json").read_text(encoding="utf-8"))


def normalize(value):
    return unicodedata.normalize("NFKC", value).casefold()


@lru_cache
def matcher(handle):
    aliases = {}
    for entry in ROSTER.get(handle, []):
        name, *variants = entry.split("|")
        for alias in [name, *variants]:
            aliases[normalize(alias)] = name
    return alias_pattern(aliases), aliases


def alias_pattern(aliases):
    patterns = []
    for name in sorted(aliases, key=len, reverse=True):
        pattern = re.escape(name)
        if re.fullmatch("[ァ-ヺー]+", name):
            pattern = r"(?<![ァ-ヺー])" + pattern + r"(?=[^ァ-ヺー]|$|エピソード|キャラクター|キャラアニメ|エキシビション|ショートアニメ)"
        if len(name) == 1:
            pattern = r"(?<![一-龥])" + pattern + r"(?=[^一-龥]|$|生誕祭|役)"
        # Common nouns and verb stems also occur in unrelated subtitles.
        if name == "空":
            pattern += r"(?=$|[\s」)・&、]|役|と蛍|生誕祭)"
        if name == "照":
            pattern += r"(?!ら|る|れ)"
        patterns.append(pattern)
    return re.compile("|".join(patterns) or "(?!)")


def characters(handle, video_id, title):
    if video_id in OVERRIDES:
        return OVERRIDES[video_id]
    regex, names = matcher(handle)
    return list(dict.fromkeys(names[m[0]] for m in regex.finditer(normalize(title))))
