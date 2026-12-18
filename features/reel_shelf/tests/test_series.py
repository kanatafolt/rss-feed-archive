import unittest

from ..src.series import category


class SeriesTest(unittest.TestCase):
    def test_genshin_aliases(self):
        for name in ("キャラクター実戦紹介", "キャラクタートレーラー"):
            self.assertEqual(category("@Genshin_JP", "video", "【原神】" + name + "・テスト"),
                             "キャラクタートレーラー")
        self.assertEqual(category("@Genshin_JP", "video", "Ver.７.３公式ＰＶ"), "バージョンPV")
        self.assertEqual(category("@Genshin_JP", "video", "Ver.7.3「世界」イベントまとめ"), "イベントまとめ")

    def test_game_and_type_boundaries(self):
        self.assertEqual(category("@SilverPalace_JA", "video", "隠されたページ｜謎"), "隠されたページ")
        self.assertEqual(category("@Genshin_JP", "video", "隠されたページ｜謎"), "その他")
        self.assertEqual(category("@Genshin_JP", "short", "テイワット放送局"), "その他")
        self.assertIsNone(category("@Genshin_JP", "live", "エピソード"))
        self.assertEqual(category("@new", "video", "新番組"), "その他")
