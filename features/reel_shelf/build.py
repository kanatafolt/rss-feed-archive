"""Build Reel Shelf from the archive, optionally fetching public channel icons."""
import hashlib
import json
import re
import shutil
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from shared.games import GAMES
from .src.catalog import classify_channel, complete_catalog
from .src.channels import channel_rows
from .src.characters import OVERRIDES, characters
from .src.paths import DATA, WEB
from .src.series import category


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
    root = DATA / "archive"
    try:
        channel = (root / f"{handle}.txt").read_text().strip()
        if not re.fullmatch(r"UC[\w-]{22}", channel):
            raise ValueError(channel)
        lines = (root / f"{channel}.jsonl").read_text().splitlines()
    except FileNotFoundError:
        return []
    current = {row["video_id"]: row for row in map(json.loads, lines)}
    for row in current.values():
        if row.get("published_estimated"):
            row["published"] = None
    path = DATA / "history" / f"{channel}.jsonl"
    past = []
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            recent = current.get(row["video_id"])
            if recent and recent.get("published"):
                continue
            if recent:
                if recent.get("duration_seconds"):
                    row["duration_seconds"] = recent["duration_seconds"]
                # Keep the historical date or playlist position during RSS outages.
                current.pop(row["video_id"])
                row["title"] = recent.get("title") or row["title"]
                if recent.get("video_type") in ("video", "short", "live"):
                    row["video_type"] = recent["video_type"]
            past.append(row)
    current = list(current.values())

    records = []
    for video in current + past:
        kind = video.get("video_type", "unknown")
        item = dict(id=video["video_id"], title=video["title"], type=kind,
                    characters=characters(handle, video["video_id"], video["title"]),
                    series=category(handle, kind, video["title"]),
                    date=video.get("published"))
        if video.get("duration_seconds"):
            item["duration"] = video["duration_seconds"]
        if video.get("published_day"):
            item["day"] = video["published_day"]
        records.append(item)
    # Keep undated uploads available without putting them at the top of the feed.
    order = [datetime.fromisoformat(r["published"]).timestamp() if r.get("published") else 0
             for r in current]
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


def build(site, *, online=False):
    feed = [dict(handle=h, name=GAMES.get(game, h), videos=videos(h))
            for h, game in channel_rows()]
    raw = (DATA / "catalog.json").read_bytes()
    sha = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
    catalog = complete_catalog(feed, json.loads(raw))
    for channel in feed:
        channel["tables"] = catalog[channel["handle"]]
        channel["catalogSha"] = sha
        classify_channel(channel)
        for v in channel["videos"]:
            if v["id"] in OVERRIDES:
                v["fixedCharacters"] = True
    shutil.copytree(WEB, site, dirs_exist_ok=True)
    version_assets(site)
    # Fetch other formats only when the visitor switches to them.
    for kind in ("short", "live"):
        groups = {c["handle"]: [v for v in c["videos"] if v["type"] == kind] for c in feed}
        (site / f"{kind}.json").write_text(json.dumps(groups, ensure_ascii=False, separators=(",", ":")))
    for channel in feed:
        channel["videos"] = [v for v in channel["videos"] if v["type"] not in ("short", "live")]
    (site / "feed.json").write_text(json.dumps(feed, ensure_ascii=False, separators=(",", ":")))

    if online:
        from .src.channel_icons import add_icons
        add_icons(site)

    # Icons can rewrite feed.json, so fingerprint the final published files.
    revisions = {name: hashlib.sha256((site / f"{name}.json").read_bytes()).hexdigest()[:16]
                 for name in ("feed", "short", "live")}
    (site / "versions.json").write_text(json.dumps(dict(revisions, catalog=sha)), encoding="utf-8")
