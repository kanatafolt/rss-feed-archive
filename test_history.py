import json
import unittest
from datetime import datetime
from pathlib import Path

from build_pages import history_order, videos


class HistoryTest(unittest.TestCase):
    def test_keep_upload_order_without_fabricating_dates(self):
        records = [{"published": "2025-06-10T18:00:00Z"},
                   {"published_day": "2025-06-10"}, {},
                   {"published": "2025-06-10T16:00:00Z"},
                   {"published_day": "2025-06-09"},
                   {"published": "2025-06-09T20:00:00Z"}]
        keys = history_order(records)
        self.assertEqual(keys, sorted(keys, reverse=True))
        for key, record in zip(keys, records):
            if "published" in record:
                self.assertEqual(key, datetime.fromisoformat(record["published"]).timestamp())
        self.assertEqual(records[2], {})

    def test_all_channels(self):
        for handle in Path("channels.csv").read_text().splitlines()[1:]:
            channel = Path("archive", handle + ".txt").read_text().strip()
            ids = set()
            for root in ("archive", "history"):
                path = Path(root, channel + ".jsonl")
                if path.exists():
                    ids.update(json.loads(line)["video_id"] for line in path.read_text().splitlines())
            records = videos(handle)
            self.assertEqual(len(records), len(ids))
            self.assertEqual({v["id"] for v in records}, ids)
            self.assertTrue(all(v["series"] for v in records if v["type"] in ("video", "short")))
            order = [v["order"] for v in records]
            self.assertEqual(order, sorted(order, reverse=True))
