import unittest
from catalog import complete_catalog


class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.feed = [{"handle": "@test", "videos": [
            {"type": "video", "series": "紹介", "characters": ["A", "B"]},
            {"type": "video", "series": "特集", "characters": ["A"]},
            {"type": "short", "series": "紹介", "characters": ["C"]},
        ]}]
        self.catalog = complete_catalog(self.feed, {})
        self.tables = self.catalog["@test"]

    def test_rebuild_preserves_manual_order_ids_and_assignments(self):
        rows = self.tables["video"]["lists"]
        rows[:] = [["custom", "手動"], ["特集", "特別編"], ["紹介", None], ["その他", "その他"]]
        self.tables["video"]["overrides"]["v"] = ["custom"]
        self.feed[0]["videos"].insert(0, {"type": "video", "series": "新着", "characters": ["D"]})
        for _ in range(2):
            complete_catalog(self.feed, self.catalog)
        self.assertEqual(rows, [["custom", "手動"], ["特集", "特別編"], ["紹介", None],
                                ["その他", "その他"], ["新着", "新着"]])
        self.assertEqual(self.tables["video"]["overrides"]["v"], ["custom"])
        self.assertEqual(self.tables["short"]["lists"][0], ["紹介", "紹介"])
        self.assertEqual(self.tables["characters"]["lists"][-1], ["D", "D"])

    def test_character_membership(self):
        self.tables["characters"]["overrides"] = {"v": ["A", "C"], "w": []}
        complete_catalog(self.feed, self.catalog)
        self.tables["video"]["overrides"]["v"] = ["特集", "紹介"]
        with self.assertRaises(ValueError):
            complete_catalog(self.feed, self.catalog)

    def test_duplicate_display_name(self):
        self.tables["characters"]["lists"].append(["custom", "A"])
        with self.assertRaises(ValueError):
            complete_catalog(self.feed, self.catalog)
