import unittest
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from ..src.duration import durations_for_channel, fill_recent_durations


class DurationTests(unittest.TestCase):
    def test_uploads_match_channel_and_require_finished_video(self):
        data = dict(channel_id="UCtest", entries=[
            dict(id="short", duration=8),
            dict(id="archive", duration=7650.0, live_status="was_live"),
            dict(id="now", duration=42, live_status="is_live"),
            dict(id="before", duration=61, live_status="is_upcoming"),
            dict(id="wrong", duration=50, channel_id="UCother"),
            dict(id="empty", duration=0), dict(id="missing"), None])
        self.assertEqual(durations_for_channel(data, "UCtest"), {"short": 8, "archive": 7650})
        with self.assertRaises(ValueError):
            durations_for_channel(data, "UCother")

    @patch("features.reel_shelf.src.duration.upload_durations")
    def test_only_missing_recent_uploads_are_retried(self, fetch):
        now = datetime(2026, 12, 19, tzinfo=UTC)
        rows = [dict(video_id="new", published=now.isoformat()),
                dict(video_id="seen", published=None, first_seen_at=now.isoformat()),
                dict(video_id="old", published=(now - timedelta(days=3)).isoformat()),
                dict(video_id="future", published=(now + timedelta(hours=1)).isoformat()),
                dict(video_id="saved", published=now.isoformat(), duration_seconds=5)]
        fetch.side_effect = [OSError("temporary"), {r["video_id"]: 9 for r in rows}]
        self.assertEqual(fill_recent_durations("UCtest", rows, now), 0)
        self.assertEqual(fill_recent_durations("UCtest", rows, now), 2)
        self.assertEqual(fill_recent_durations("UCtest", rows, now), 0)
        self.assertEqual(fetch.call_count, 2)
        self.assertEqual([r.get("duration_seconds") for r in rows], [9, 9, None, None, 5])
