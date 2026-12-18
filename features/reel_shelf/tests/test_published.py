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
