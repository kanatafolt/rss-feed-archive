import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ..src.classify import classify


class ClassificationTest(unittest.TestCase):
    @patch("features.reel_shelf.src.classify.tab_ids")
    def test_backfill_retry_and_cache(self, tabs):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "UCtest.jsonl"
            path.write_text(''.join(json.dumps(dict(video_id=i, title="shorts")) + '\n'
                                    for i in "abcd"))
            tabs.side_effect = [{"a"}, OSError(), {"b"}]
            self.assertEqual(classify(path), dict(short=1, video=1, unknown=2))
            tabs.side_effect = [{"b"}, {"c"}, {"d"}]
            self.assertEqual(classify(path), dict(short=1, video=2, live=1))
            tabs.reset_mock()
            classify(path)
            tabs.assert_not_called()
            rows = list(map(json.loads, path.read_text().splitlines()))
            self.assertEqual([r["video_type"] for r in rows], ["short", "video", "live", "video"])

    def test_player_metadata_requires_matching_id(self):
        from ..src.classify import player_is_live
        page = '{"videoDetails":{"videoId":"abc","isLiveContent":true}}'
        self.assertTrue(player_is_live(page, "abc"))
        self.assertFalse(player_is_live(page, "other"))
        self.assertFalse(player_is_live(page.replace("true", "false"), "abc"))
