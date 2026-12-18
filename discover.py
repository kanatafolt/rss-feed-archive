"""Register individual character PVs from the rolling YouTube archive."""
import json
import re
import unicodedata
from pathlib import Path

from characters import ROSTER, normalize

# NFKC folds full-width spaces, brackets, colons, pipes and ampersands.
# Require each channel's own series marker and title structure, not just "PV".
PATTERNS = {
    "@Genshin_JP": r"(?:【原神】)?\s*キャラクター(?:トレーラー|実戦紹介(?:動画)?)\s*(?:「公子」)?(.+?)\s*(?=\(|「)",
    "@Houkaistarrail_jp": r"(?:【崩壊:スターレイル】)?\s*(.+?)\s*キャラクターPV\s*[—―-]*\s*(?=[「『]|$)",
    "@ZZZ_JP": r"(.+?)\s*エキシビション\s*(?=[「『]|$)",
    "@arknightsendfieldJP": r"(?:『アークナイツ:エンドフィールド』)?\s*オペレーターファイル\s*\[([^:\]]+):[^\]]+\]",
    "@NevernesstoEvernessJP": r"(?:【NTE】)?\s*(.+?)\s*キャラPV\s*(?=[|丨│]|$)",
    "@AzurPromilia_JP": r"(?:【アズールプロミリア】)?\s*キャラクターPV\s*(.+?)(?=\s*[「|]|$)",
    "@SilverPalace_JA": r"(?:\d+月\d+日リリース\s*\|\s*)?(?:『白銀の城』)?\s*キャラクターPV\s*\|\s*「([^」]+)」",
    "@ChaosZeroNightmare_JP": r"(?:【カオスゼロナイトメア】)?\s*(.+?)\s*キャラクターPV\s*$",
}

# Non-solo releases, item showcases and compilations are not character names.
EXCLUDED = {"群像", "音動機", "妄想エンジェル", "総集編", "まとめ", "全員", "その他", "未分類"}
NAME = re.compile(r"[一-龥々ぁ-ゖァ-ヺーA-Za-z0-9]+(?:[・.★][一-龥々ぁ-ゖァ-ヺーA-Za-z0-9]+)*")


def pv_name(handle, title):
    if handle not in PATTERNS:
        return None
    title = unicodedata.normalize("NFKC", title).strip()
    match = re.match(PATTERNS[handle], title, re.I)
    if not match:
        return None
    name = match[1].strip()
    if name.startswith("「") and name.endswith("」"):
        name = name[1:-1].strip()
    if name in EXCLUDED or len(name) > 40 or name.isdecimal() or not NAME.fullmatch(name):
        return None
    return name


def known_names(handle, table):
    # Include original keys, renamed lists, deleted rows and edited aliases.
    names = {part for entry in ROSTER.get(handle, []) for part in entry.split("|")}
    for key, label in table["lists"]:
        names.add(key)
        if label:
            names.add(label)
    for rule in table.get("conditions", {}).values():
        names.update(rule["terms"])
    return {normalize(n) for n in names}


def discover(handle, records, table):
    known = known_names(handle, table)
    added = []
    for video in records:
        if video.get("video_type") != "video":
            continue
        name = pv_name(handle, video["title"])
        if not name or video["video_id"] in table["overrides"]:
            continue
        value = normalize(name)
        if value in known:
            continue
        if handle in ("@Houkaistarrail_jp", "@ZZZ_JP"):
            # Forms such as 丹恒・飲月, マダム・ヘルタ and 銀狼LV.999.
            parts = re.sub(r"lv\.\d+$", "", value).split("・")
            if any(part in known for part in parts):
                continue
        # Stable original name survives a display rename or deletion. Keep
        # the PV ID so subsequent scans cannot recreate edited entries.
        if video["video_id"] in table.get("pvSources", {}):
            continue
        table["lists"].append([name, name])
        table.setdefault("conditions", {})[name] = {"terms": [name]}
        table.setdefault("pvSources", {})[video["video_id"]] = name
        known.add(value)
        added.append((video["video_id"], name))
    return added


def update(root):
    path = root / "catalog.json"
    catalog = json.loads(path.read_text(encoding="utf-8"))
    total = 0
    for handle in PATTERNS:
        channel = root / "archive" / (handle + ".txt")
        if not channel.exists() or handle not in catalog:
            continue
        archive = channel.with_name(channel.read_text().strip() + ".jsonl")
        if not archive.exists():
            continue
        with archive.open(encoding="utf-8") as source:
            added = discover(handle, (json.loads(line) for line in source if line.strip()),
                             catalog[handle]["characters"])
        for vid, name in added:
            print(f"New character: {handle} {name} ({vid})")
        total += len(added)
    if total:
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp.replace(path)
    return total


if __name__ == "__main__":
    print(f"::notice::New characters: {update(Path('.'))}")
