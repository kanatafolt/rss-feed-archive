from io import BytesIO
from unittest import TestCase
from unittest.mock import patch

from ..src.published import NS, feed_dates, resolve_estimates


class PublicationTest(TestCase):
    def test_match_channel_and_require_timezone(self):
        xml = f"""<feed xmlns="{NS['a']}" xmlns:yt="{NS['yt']}">
        <entry><yt:channelId>UC1</yt:channelId><yt:videoId>a</yt:videoId>
        <published>2026-12-14T05:00:00+09:00</published></entry>
        <entry><yt:channelId>UC2</yt:channelId><yt:videoId>b</yt:videoId>
        <published>2026-12-14T10:00:00Z</published></entry>
        <entry><yt:channelId>UC1</yt:channelId><yt:videoId>c</yt:videoId>
        <published>2026-12-14</published></entry></feed>"""
        self.assertEqual(feed_dates(BytesIO(xml.encode()), "UC1"), {"a": "2026-12-13T20:00:00+00:00"})

    @patch("features.reel_shelf.src.published.playlist_dates")
    def test_supplement_and_preserve(self, fetch):
        rows = [dict(video_id="a", published="known"),
                dict(video_id="b", published="estimate", published_estimated=True)]
        fetch.side_effect = [{}, {"a": "other", "b": "exact"}]
        self.assertEqual(resolve_estimates("UC1", rows), 1)
        self.assertEqual(rows, [dict(video_id="a", published="known"),
                               dict(video_id="b", published="exact")])
        self.assertEqual(resolve_estimates("UC1", rows), 0)

    @patch("features.reel_shelf.src.published.playlist_dates")
    def test_history_before_network(self, fetch):
        from ..src.paths import DATA
        channel = (DATA / "archive/@Asora_JP.txt").read_text().strip()
        records = [dict(video_id="dIhcMLVNZ60", published=None)]
        self.assertEqual(resolve_estimates(channel, records), 1)
        self.assertEqual(records[0]["published"], "2026-05-07T03:00:40+00:00")
        fetch.assert_not_called()

    @patch("features.reel_shelf.src.published.playlist_dates")
    def test_retry_when_unavailable(self, fetch):
        records = [dict(video_id="abc", published=None, first_seen_at="2026-12-19T06:15:00Z")]
        fetch.side_effect = [{}, {}, {"abc": "2026-12-19T03:59:59Z"}]
        self.assertEqual(resolve_estimates("UCtest", records), 0)
        self.assertIsNone(records[0]["published"])
        self.assertEqual(resolve_estimates("UCtest", records), 1)
        self.assertEqual(records[0]["published"], "2026-12-19T03:59:59Z")
