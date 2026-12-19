import unittest
from ..src.catalog import classify_channel, complete_catalog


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


class RuleTests(unittest.TestCase):
    def setUp(self):
        self.channel = {"handle": "@Genshin_JP", "videos": []}
        self.tables = complete_catalog([self.channel], {})["@Genshin_JP"]
        self.channel["tables"] = self.tables

    def classify(self, title, kind="video"):
        video = {"id": "test", "type": kind, "title": title, "characters": [], "series": None}
        self.channel["videos"] = [video]
        classify_channel(self.channel)
        return video

    def test_edit_aliases_preserves_priority_and_special_rules(self):
        t = self.tables["video"]
        t["lists"].reverse()
        t["conditions"] = {"キャラクタートレーラー": {"terms": ["ＡＢＣ", ".*"]}}
        self.assertEqual(self.classify("abc エピソード")["series"], "キャラクタートレーラー")
        self.assertEqual(self.classify("キャラクター実戦紹介")["series"], "その他")
        self.assertEqual(self.classify("Ver.5.0PV")["series"], "バージョンPV")
        t["conditions"]["バージョンPV"] = {"terms": ["新PV"], "builtin": False}
        self.assertEqual(self.classify("Ver.5.0PV")["series"], "その他")
        self.assertEqual(self.classify("新PV")["series"], "バージョンPV")
        self.assertIsNone(self.classify("新PV", "live")["series"])

    def test_custom_character_and_existing_boundaries(self):
        t = self.tables["characters"]
        t["lists"].append(["custom", "新キャラ"])
        t["conditions"] = {"custom": {"terms": ["新キャラ", "別名"]}, "リネ": {"terms": []}}
        self.assertEqual(self.classify("リネットとリネ、別名と新キャラ", "short")["characters"],
                         ["リネット", "custom"])
        self.assertEqual(self.classify("空の巡回者")["characters"], [])
        self.assertEqual(self.classify("新キャラエピソード", "live")["characters"], ["custom"])

    def test_deleted_series_cannot_capture_custom_terms(self):
        table = self.tables["video"]
        rows = table["lists"]
        rows.append(["custom", "キャスト企画"])
        table["conditions"] = {"custom": {"terms": ["テイワット放送局", "原神キャストゲーム部"]},
                               "原神キャストゲーム部": {"terms": ["原神キャストゲーム部"]}}
        for row in rows:
            if row[0] in ("テイワット放送局", "原神キャストゲーム部"):
                row[1] = None
        for title in table["conditions"]["custom"]["terms"]:
            self.assertEqual(self.classify(title)["series"], "custom")

    def test_delete_without_editing_conditions(self):
        table = self.tables["video"]
        next(row for row in table["lists"] if row[0] == "エピソード")[1] = None
        self.assertEqual(self.classify("エピソード ショートアニメ")["series"], "ショートアニメ")
        self.assertEqual(self.classify("エピソード")["series"], "その他")
