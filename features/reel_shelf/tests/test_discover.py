import json
import tempfile
import unittest
from pathlib import Path

from ..src.catalog import classify_channel, complete_catalog
from ..src.discover import discover, pv_name, update


def video(title, kind="video", vid="pv"):
    return {"video_id": vid, "title": title, "video_type": kind}


class DiscoveryTests(unittest.TestCase):
    def test_formats(self):
        examples = [
            ("@Genshin_JP", "【原神】キャラクタートレーラー ダニカ（CV：原由実）「旋回する錨」", "ダニカ"),
            ("@Genshin_JP", "【原神】キャラクター実戦紹介　「公子」タルタリヤ(CV：木村良平)", "タルタリヤ"),
            ("@Houkaistarrail_jp", "【崩壊：スターレイル】Dr.レイシオ キャラクターPV「例」", "Dr.レイシオ"),
            ("@ZZZ_JP", "「シード」 エキシビション「白い悪霊」 | ゼンレスゾーンゼロ", "シード"),
            ("@arknightsendfieldJP", "オペレーターファイル [ゾアン・ファンイ：例]", "ゾアン・ファンイ"),
            ("@NevernesstoEvernessJP", "【NTE】明音凛 キャラPV丨Letters to me", "明音凛"),
            ("@AzurPromilia_JP", "【アズールプロミリア】キャラクターPV 源千代", "源千代"),
            ("@SilverPalace_JA", "12月14日リリース|『白銀の城』キャラクターPV |「クラティ」：愚者と勇者", "クラティ"),
            ("@ChaosZeroNightmare_JP", "【カオスゼロナイトメア】「ダリア」キャラクターPV", "ダリア"),
            ("@ChaosZeroNightmare_JP", "【カオスゼロナイトメア】ユキ キャラクターPV", "ユキ"),
        ]
        for handle, title, expected in examples:
            with self.subTest(title=title):
                self.assertEqual(pv_name(handle, title), expected)

    def test_exclusions(self):
        for handle, title in [
            ("@ZZZ_JP", "オルペウス＆「鬼火」 エキシビション「例」"),
            ("@ZZZ_JP", "「装備」音動機エキシビション「例」"),
            ("@arknightsendfieldJP", "オペレーターファイル [群像：例]"),
            ("@arknightsendfieldJP", "オペレーターフィルム [新キャラ：例]"),
            ("@Genshin_JP", "【原神】エピソード 新キャラ「例」"),
            ("@PetitPlanet_JP", "新キャラ キャラクターPV「例」"),
            ("@HoukaiNA", "キャラクターPV・新キャラ「例」"),
        ]:
            self.assertIsNone(pv_name(handle, title))
        for kind in ("short", "live", "unknown"):
            self.assertFalse(discover("@ZZZ_JP", [video("新人 エキシビション「例」", kind)],
                                      {"lists": [], "overrides": {}}))

    def test_known_variants_aliases_and_deletions(self):
        table = {"lists": [["削除済み", None], ["id", "登録済み"]],
                 "conditions": {"id": {"terms": ["別名"]}}, "overrides": {"manual": []}}
        rows = [video(name + " キャラクターPV「例」", vid=name) for name in
                ["削除済み", "登録済み", "別名", "丹恒・飲月", "銀狼LV.999", "千冶・刃"]]
        rows.append(video("例外 キャラクターPV「例」", vid="manual"))
        self.assertFalse(discover("@Houkaistarrail_jp", rows, table))

    def test_forms_across_all_channels(self):
        formats = {
            "@Genshin_JP": "【原神】キャラクタートレーラー {}（CV：例）",
            "@Houkaistarrail_jp": "【崩壊：スターレイル】{} キャラクターPV「例」",
            "@ZZZ_JP": "{} エキシビション「例」",
            "@arknightsendfieldJP": "オペレーターファイル [全角★{}：例]",
            "@NevernesstoEvernessJP": "【NTE】{} キャラPV｜例",
            "@AzurPromilia_JP": "【アズールプロミリア】キャラクターPV {}",
            "@SilverPalace_JA": "『白銀の城』キャラクターPV |「{}」：例",
            "@ChaosZeroNightmare_JP": "【カオスゼロナイトメア】「{}」キャラクターPV",
        }
        for handle, fmt in formats.items():
            for name in ("春・登録名", "別名－夏", "冬 — 登録名", "秋★登録名☆冬", "新／登録名", "登録名．祭"):
                with self.subTest(handle=handle, name=name):
                    title = fmt.format(name)
                    self.assertIsNotNone(pv_name(handle, title))
                    table = {"lists": [["id", "登録名"]], "overrides": {},
                             "conditions": {"id": {"terms": ["別名"]}}}
                    self.assertFalse(discover(handle, [video(title)], table))

    def test_full_name_and_word_boundaries(self):
        table = {"lists": [["a", "リネ"], ["b", "ルアン・メェイ"]], "overrides": {}}
        titles = ["夏・ルアン・メェイ", "リネット・夏", "ミ・フ", "Dr.レイシオ"]
        rows = [video(n + " エキシビション「例」", vid=str(i)) for i, n in enumerate(titles)]
        self.assertEqual([name for _, name in discover("@ZZZ_JP", rows, table)], titles[1:])

    def test_archive_to_page(self):
        handle = "@ZZZ_JP"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = root / "archive"
            archive.mkdir()
            (archive / (handle + ".txt")).write_text("UCtest\n")
            pv = video("ナツハ エキシビション「例」")
            (archive / "UCtest.jsonl").write_text(json.dumps(pv) + "\n")
            path = root / "catalog.json"
            table = {"lists": [], "overrides": {"manual": []}}
            path.write_text(json.dumps({handle: {"characters": table}}))
            self.assertEqual(update(root), 1)
            saved = path.read_bytes()
            self.assertEqual(update(root), 0)
            self.assertEqual(path.read_bytes(), saved)
            channel = {"handle": handle, "videos": [
                {"id": vid, "title": title, "characters": [], "type": kind, "series": "その他"}
                for vid, title, kind in [("old", "ナツハの休日", "video"), ("old2", "#ナツハ", "short"),
                                         ("pv", pv["title"], "video"), ("manual", "ナツハ", "video")]]}
            catalog = complete_catalog([channel], json.loads(saved))
            channel["tables"] = catalog[handle]
            classify_channel(channel)
            for v in channel["videos"][:3]:
                self.assertEqual(v["characters"], ["ナツハ"])
            t = catalog[handle]["characters"]
            self.assertEqual(t["overrides"], {"manual": []})
            self.assertEqual(t["pvSources"], {"pv": "ナツハ"})
            t["lists"][0][1] = None
            self.assertFalse(discover(handle, [pv], t))
