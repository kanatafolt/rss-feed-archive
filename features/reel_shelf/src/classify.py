"""Enrich the archive after collection using YouTube channel tab membership."""
import json
import re
from urllib.request import urlopen
from collections import Counter
from .paths import DATA
from .duration import fill_recent_durations
from .published import resolve_estimates

TABS = {"shorts": "short", "streams": "live", "videos": "video"}


def tab_ids(channel, tab):
    from yt_dlp import YoutubeDL

    options = dict(extract_flat=True, playlistend=90, quiet=True,
                   socket_timeout=12, retries=1, extractor_retries=1)
    with YoutubeDL(options) as client:
        data = client.extract_info(
            f"https://www.youtube.com/channel/{channel}/{tab}", download=False)
    if data.get("channel_id") != channel:
        raise ValueError("Unexpected channel")
    return {entry["id"] for entry in data["entries"] if entry}


def live_metadata(vid):
    """Check only the requested player, never related videos or title keywords."""
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", vid):
        return False
    try:
        with urlopen(f"https://www.youtube.com/watch?v={vid}", timeout=8) as response:
            page = response.read().decode("utf-8", "replace")
    except OSError:
        return False
    return player_is_live(page, vid)


def player_is_live(page, vid):
    for match in re.finditer(r'"videoDetails"\s*:\s*', page):
        try:
            data, _ = json.JSONDecoder().raw_decode(page, match.end())
        except ValueError:
            continue
        if isinstance(data, dict) and data.get("videoId") == vid and data.get("isLiveContent") is True:
            return True
    return False


def classify(path):
    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    pending = {r["video_id"]: r for r in records if r.get("video_type") not in TABS.values()}
    changed = False
    for tab, kind in TABS.items():
        if not pending:
            break
        try:
            ids = tab_ids(path.stem, tab)
        except Exception as error:
            # Some channels have no Shorts or Live tab.
            print(f"{path.stem}/{tab}: {error}")
            continue
        for vid in pending.keys() & ids:
            pending.pop(vid)["video_type"] = kind
            changed = True
    for vid, record in pending.items():
        kind = "live" if live_metadata(vid) else "unknown"
        if record.get("video_type") != kind:
            record["video_type"] = kind
            changed = True
    if resolve_estimates(path.stem, records):
        changed = True
    if fill_recent_durations(path.stem, records):
        changed = True
    if changed:
        temp = path.with_suffix(".tmp")
        with temp.open("w", encoding="utf-8") as out:
            for record in records:
                print(json.dumps(record, ensure_ascii=False), file=out)
        temp.replace(path)
    return Counter(r["video_type"] for r in records)


if __name__ == "__main__":
    counts = Counter()
    for path in sorted((DATA / "archive").glob("UC*.jsonl")):
        counts.update(classify(path))
    print(f"::notice::Video types: {dict(counts)}")
