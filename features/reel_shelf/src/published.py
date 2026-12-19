"""Resolve exact publication timestamps from topic-specific YouTube Atom feeds."""
import json
from datetime import UTC, datetime
from urllib.request import urlopen
from xml.etree import ElementTree as ET

from .archive import NS
from .paths import DATA

PLAYLISTS = {"video": "UULF", "short": "UUSH", "live": "UULV"}


def feed_dates(source, channel):
    dates = {}
    for entry in ET.parse(source).findall("a:entry", NS):
        if entry.findtext("yt:channelId", namespaces=NS) != channel:
            continue
        vid = entry.findtext("yt:videoId", namespaces=NS)
        raw = entry.findtext("a:published", namespaces=NS)
        if not vid or not raw:
            continue
        try:
            value = datetime.fromisoformat(raw)
        except ValueError:
            continue
        if value.tzinfo and 'T' in raw:
            dates[vid] = value.astimezone(UTC).isoformat()
    return dates


def playlist_dates(channel, prefix):
    url = f"https://www.youtube.com/feeds/videos.xml?playlist_id={prefix}{channel[2:]}"
    try:
        with urlopen(url, timeout=10) as response:
            return feed_dates(response, channel)
    except (OSError, ET.ParseError) as exc:
        print(f"Publication dates unavailable for {prefix}/{channel}: {exc}")
        return {}


def resolve_estimates(channel, records):
    """Only query relevant feeds when the normal RSS collection lacked a time."""
    pending = {r["video_id"]: r for r in records
               if r.get("published_estimated") or ("published" in r and not r["published"])}
    if not pending:
        return 0
    total = len(pending)
    history = DATA / "history" / f"{channel}.jsonl"
    if history.exists():
        with history.open(encoding="utf-8") as source:
            for old in map(json.loads, source):
                vid = old["video_id"]
                if vid in pending and old.get("published") and not old.get("published_estimated"):
                    record = pending.pop(vid)
                    record["published"] = old["published"]
                    record.pop("published_estimated", None)
                    if not pending:
                        return total
    prefixes = {PLAYLISTS.get(r.get("video_type"), "UULF") for r in pending.values()}
    if "UULF" in prefixes:
        prefixes.add("UULP")  # Popular uploads may include older videos.
    for prefix in sorted(prefixes):
        if not pending:
            break
        dates = playlist_dates(channel, prefix)
        for vid in pending.keys() & dates.keys():
            record = pending.pop(vid)
            record["published"] = dates[vid]
            record.pop("published_estimated", None)
    return total - len(pending)
