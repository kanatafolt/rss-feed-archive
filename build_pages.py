"""Build the public feed from local archive files without network access."""
import csv
import hashlib
import json
import re
import shutil
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from catalog import classify_channel, complete_catalog
from series import category
from characters import OVERRIDES, characters

NAMES = {
    "@Genshin_JP": "原神",
    "@Houkaistarrail_jp": "崩壊：スターレイル",
    "@ZZZ_JP": "ゼンレスゾーンゼロ",
    "@arknightsendfieldJP": "アークナイツ：エンドフィールド",
    "@NevernesstoEvernessJP": "NTE",
    "@AzurPromilia_JP": "アズールプロミリア",
    "@SilverPalace_JA": "白銀の城",
    "@Asora_JP": "アストラエ・オラティオ",
    "@Fareidolia_JP": "ファレイドリア",
    "@PetitPlanet_JP": "プチプラネット",
    "@HoukaiNA": "崩壊：ネクサスアニマ",
    "@Ananta_JPN": "無限大ANANTA",
    "@ChaosZeroNightmare_JP": "カオスゼロナイトメア",
}


def history_order(rows):
    """Keep YouTube upload order between exact timestamps, including same-day ties.

    The day-level keys are for merging lists only, never displayed as dates.
    """
    pacific = ZoneInfo("America/Los_Angeles")
    order = [None] * len(rows)
    previous = float("inf")
    for i, row in enumerate(rows):
        if row.get("published"):
            previous = datetime.fromisoformat(row["published"]).timestamp()
            order[i] = previous
        elif row.get("published_day"):
            day = datetime.fromisoformat(row["published_day"])
            noon = day.replace(hour=12, tzinfo=pacific).timestamp()
            previous = min(previous, noon)
            order[i] = previous

    # Keep each known time. Interpolate only the cross-channel sorting key
    # for undated uploads between two anchors, preserving the playlist order.
    following = 0
    for i in reversed(range(len(rows))):
        if order[i] is not None:
            if not rows[i].get("published"):
                order[i] = max(order[i], following)
            following = order[i]
    left = -1
    for right, end in enumerate(order):
        if end is None:
            continue
        start = order[left] if left >= 0 else end
        for i in range(left + 1, right):
            order[i] = start + (end - start) * (i - left) / (right - left)
        left = right
    for i in range(left + 1, len(rows)):
        order[i] = order[left] if left >= 0 else 0
    return order


def period_labels(rows):
    """Show only the month range supported by adjacent uploads, in Japan time."""
    japan = ZoneInfo("Asia/Tokyo")
    pacific = ZoneInfo("America/Los_Angeles")
    labels = [None] * len(rows)
    newer = None
    left = -1
    for i, row in enumerate(rows):
        if row.get("published"):
            first = last = datetime.fromisoformat(row["published"])
        elif row.get("published_day"):
            first = datetime.fromisoformat(row["published_day"]).replace(tzinfo=pacific)
            last = first + timedelta(days=1, seconds=-1)
        else:
            continue
        older = first.astimezone(japan).strftime("%Y.%m")
        if newer and older <= newer:
            labels[left+1:i] = [older if older == newer else f"{older}〜{newer}"] * (i-left-1)
        newer = last.astimezone(japan).strftime("%Y.%m")
        left = i
    return labels


def videos(handle):
    if not re.fullmatch(r"@[\w.-]+", handle):
        raise ValueError(handle)
    root = Path("archive")
    try:
        channel = (root / f"{handle}.txt").read_text().strip()
        if not re.fullmatch(r"UC[\w-]{22}", channel):
            raise ValueError(channel)
        lines = (root / f"{channel}.jsonl").read_text().splitlines()
    except FileNotFoundError:
        return []
    current = [json.loads(line) for line in lines]
    ids = {v["video_id"] for v in current}
    path = Path("history") / f"{channel}.jsonl"
    past = []
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            if row["video_id"] not in ids:
                past.append(row)
                ids.add(row["video_id"])

    records = []
    for video in current + past:
        kind = video.get("video_type", "unknown")
        item = dict(id=video["video_id"], title=video["title"], type=kind,
                    characters=characters(handle, video["video_id"], video["title"]),
                    series=category(handle, kind, video["title"]),
                    date=video.get("published"))
        if video.get("published_day"):
            item["day"] = video["published_day"]
        if video.get("published_estimated"):
            item["estimated"] = True
        records.append(item)
    order = [datetime.fromisoformat(r["published"]).timestamp() for r in current]
    order.extend(history_order(past))
    for item, period in zip(records[len(current):], period_labels(past)):
        if period:
            item["period"] = period
    for item, value in zip(records, order):
        item["order"] = int(value)
    return sorted(records, key=lambda v: v["order"], reverse=True)


def version_assets(site):
    """Invalidate browser caches when a script or stylesheet changes."""
    index = site / "index.html"
    html = index.read_text(encoding="utf-8")
    for asset in ("app.js", "editor.js", "style.css"):
        digest = hashlib.sha256((site / asset).read_bytes()).hexdigest()[:16]
        html = html.replace(f'"{asset}"', f'"{asset}?v={digest}"')
    index.write_text(html, encoding="utf-8")


if __name__ == "__main__":
    with open("channels.csv", encoding="utf-8-sig") as source:
        handles = [row["handle"].strip() for row in csv.DictReader(source)]
    feed = [dict(handle=h, name=NAMES.get(h, h), videos=videos(h)) for h in handles]
    raw = Path("catalog.json").read_bytes()
    sha = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
    catalog = complete_catalog(feed, json.loads(raw))
    for channel in feed:
        channel["tables"] = catalog[channel["handle"]]
        channel["catalogSha"] = sha
        classify_channel(channel)
        for v in channel["videos"]:
            if v["id"] in OVERRIDES:
                v["fixedCharacters"] = True
    shutil.copytree("web", "_site", dirs_exist_ok=True)
    version_assets(Path("_site"))
    # Fetch other formats only when the visitor switches to them.
    for kind in ("short", "live"):
        groups = {c["handle"]: [v for v in c["videos"] if v["type"] == kind] for c in feed}
        Path(f"_site/{kind}.json").write_text(json.dumps(groups, ensure_ascii=False, separators=(",", ":")))
    for channel in feed:
        channel["videos"] = [v for v in channel["videos"] if v["type"] not in ("short", "live")]
    Path("_site/feed.json").write_text(json.dumps(feed, ensure_ascii=False, separators=(",", ":")))
