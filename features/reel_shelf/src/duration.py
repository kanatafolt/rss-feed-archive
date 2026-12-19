"""Read recent upload lengths from YouTube's flat uploads playlist."""
from datetime import UTC, datetime, timedelta


def upload_durations(channel):
    from yt_dlp import YoutubeDL

    playlist = "UU" + channel[2:]
    with YoutubeDL(dict(extract_flat=True, playlistend=30, quiet=True, socket_timeout=12,
                        retries=1, extractor_retries=1)) as client:
        data = client.extract_info("https://www.youtube.com/playlist?list=" + playlist,
                                   download=False)
    return durations_for_channel(data, channel)


def durations_for_channel(data, channel):
    if data.get("channel_id") != channel:
        raise ValueError("Unexpected uploads channel")
    lengths = {}
    for entry in data["entries"]:
        if not entry or not entry.get("id") or entry.get("channel_id") not in (None, channel):
            continue
        if entry.get("live_status") not in (None, "not_live", "was_live"):
            continue
        seconds = entry.get("duration")
        if type(seconds) in (int, float) and seconds > 0 and seconds == int(seconds):
            lengths[entry["id"]] = int(seconds)
    return lengths


def fill_recent_durations(channel, records, now=None):
    now = now or datetime.now(UTC)
    pending = {}
    for row in records:
        if row.get("duration_seconds"):
            continue
        stamp = row.get("published") or row.get("first_seen_at")
        if stamp and now - timedelta(hours=48) <= datetime.fromisoformat(stamp) <= now:
            pending[row["video_id"]] = row
    if not pending:
        return 0
    try:
        lengths = upload_durations(channel)
    except Exception as error:
        print(f"::warning::Durations unavailable for {channel}: {error}")
        return 0
    found = pending.keys() & lengths.keys()
    for vid in found:
        pending[vid]["duration_seconds"] = lengths[vid]
    print(f"{channel}: durations {len(found)}/{len(pending)}")
    return len(found)
