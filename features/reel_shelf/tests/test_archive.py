import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ..src import archive


class ArchiveTest(unittest.TestCase):
    def setUp(self):
        self.watch = self.enterContext(patch("features.reel_shelf.src.archive.watch_preview", return_value=None))

    @patch("features.reel_shelf.src.archive.urlopen")
    def test_cache_and_deduplication(self, fetch):
        channel = "UC" + "a" * 22
        page = f'<link rel="canonical" href="https://www.youtube.com/channel/{channel}">'
        feed = f"""<feed xmlns="{archive.NS['a']}" xmlns:yt="{archive.NS['yt']}">
          <yt:channelId>{channel}</yt:channelId>
          <entry><media:group xmlns:media="http://search.yahoo.com/mrss/"><media:description>概要
次の行</media:description></media:group><yt:videoId>abc</yt:videoId><title>ライブ配信</title>
          <published>2026-01-01T00:00:00Z</published></entry></feed>"""
        fetch.side_effect = [io.BytesIO(s.encode()) for s in (page, feed, feed)]
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            self.assertEqual(archive.collect("@test", directory), 1)
            self.assertEqual(archive.collect("@test", directory), 0)
            record = json.loads((directory / f"{channel}.jsonl").read_text())
            self.assertEqual(record["title"], "ライブ配信")
            self.assertEqual(record["description_preview"], "概要 次の行")
            self.watch.assert_not_called()
            self.assertEqual(record["url"], "https://www.youtube.com/watch?v=abc")
            self.assertEqual(record["thumbnail_url"], "https://i.ytimg.com/vi/abc/hqdefault.jpg")
            self.assertEqual(fetch.call_count, 3)

    @patch("features.reel_shelf.src.archive.channels", return_value=["@a", "@b"])
    @patch("features.reel_shelf.src.archive.collect", side_effect=[TimeoutError("timeout"), 1])
    def test_continue_after_failure(self, collect, channels):
        self.assertEqual(archive.main(), 1)
        self.assertEqual(collect.call_count, 2)

    @patch("features.reel_shelf.src.archive.read_feed")
    def test_backfill_after_outage(self, feed):
        video = {"video_id": "abc", "title": "動画", "published": None}
        dated = dict(video, published="2026-01-01T00:00:00Z")
        feed.side_effect = [[video], [dated], [video]]
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            channel = "UC" + "b" * 22
            (directory / "@test.txt").write_text(channel)
            for expected in (1, 0, 0):
                self.assertEqual(archive.collect("@test", directory), expected)
            record = json.loads((directory / f"{channel}.jsonl").read_text())
            self.assertEqual(record["published"], dated["published"])
            self.assertNotIn("published_estimated", record)

    @patch("features.reel_shelf.src.archive.read_feed")
    def test_revised_publication_time_keeps_metadata(self, feed):
        video = {"video_id": "abc", "title": "動画", "published": "2026-01-01T00:00:00Z"}
        revised = dict(video, published="2026-01-02T03:00:00Z")
        feed.side_effect = [[video], [revised], [dict(video, published=None)]]
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            channel = "UC" + "b" * 22
            (directory / "@test.txt").write_text(channel)
            path = directory / f"{channel}.jsonl"
            archive.collect("@test", directory)
            before = dict(json.loads(path.read_text()), video_type="video")
            path.write_text(json.dumps(before))
            for _ in range(2):
                self.assertEqual(archive.collect("@test", directory), 0)
                self.assertEqual(json.loads(path.read_text()), dict(before, published=revised["published"]))

    @patch("features.reel_shelf.src.archive.read_feed", return_value=[{"video_id": "abc", "published": None}])
    @patch("features.reel_shelf.src.archive.datetime")
    def test_first_seen_is_never_a_publication_date(self, clock, feed):
        from datetime import datetime, UTC
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            channel = "UC" + "c" * 22
            (directory / "@test.txt").write_text(channel)
            for hour in (7, 8):
                clock.now.return_value = datetime(2026, 12, 16, hour, 59, 59, tzinfo=UTC)
                archive.collect("@test", directory)
                record = json.loads((directory / f"{channel}.jsonl").read_text())
                self.assertIsNone(record["published"])
                self.assertEqual(record["first_seen_at"], "2026-12-16T07:59:59+00:00")

    @patch("features.reel_shelf.src.archive.read_video_tab")
    @patch("features.reel_shelf.src.archive.read_feed")
    def test_localized_title_preserves_date(self, feed, tab):
        video = {"video_id": "abc", "title": "Trailer", "published": "2026-01-01T00:00:00Z"}
        feed.side_effect = [[video.copy()], [video.copy()], [video.copy()]]
        tab.side_effect = [[], [dict(video, title="予告編", published=None)], []]
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            channel = "UC" + "d" * 22
            (directory / "@test.txt").write_text(channel)
            for title in ("Trailer", "予告編", "予告編"):
                archive.collect("@test", directory)
                record = json.loads((directory / f"{channel}.jsonl").read_text())
                self.assertEqual(record["title"], title)
                self.assertEqual(record["published"], video["published"])

    def test_preview(self):
        self.assertEqual(archive.preview("-----\n本文"), "本文")
        self.assertEqual(archive.preview("  \r\n 一行目  \n二行目"), "一行目 二行目")
        self.assertEqual(archive.preview("あ" * 118 + "\r\n\n---\nいろ"), "あ" * 118 + " い")
        self.assertEqual(archive.preview("字" * 130), "字" * 120)
        self.assertIsNone(archive.preview(" \n"))

    @patch("features.reel_shelf.src.archive.read_feed")
    def test_preview_survives_date_update(self, feed):
        self.watch.return_value = "冒頭"
        video = {"video_id": "abc", "title": "動画", "published": None}
        feed.side_effect = [[video], [dict(video, published="2026-01-01T00:00:00Z")]]
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            channel = "UC" + "e" * 22
            (directory / "@test.txt").write_text(channel)
            archive.collect("@test", directory)
            archive.collect("@test", directory)
            record = json.loads((directory / f"{channel}.jsonl").read_text())
            self.assertEqual(record["description_preview"], "冒頭")
            self.watch.assert_called_once_with("abc")

    def test_page_preview(self):
        page = '<meta name="description" content="短縮版 &amp; 説明">'
        self.assertEqual(archive.page_preview(page, "abc"), "短縮版 & 説明")
        page += r'{"attributedDescription":{"content":"本文\n次の行"}}'
        self.assertEqual(archive.page_preview(page, "abc"), "本文 次の行")

    def test_require_explicit_publication_time(self):
        for invalid in (None, "2026-12-19", "2026-12-19T16:30:00", "not-a-time"):
            self.assertIsNone(archive.publication_time(invalid))
        exact = "2026-12-19T04:00:00+00:00"
        self.assertEqual(archive.publication_time(exact), exact)
