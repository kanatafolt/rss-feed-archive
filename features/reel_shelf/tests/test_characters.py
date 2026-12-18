import unittest
from unittest.mock import patch

from ..src.characters import OVERRIDES, characters


class CharacterTests(unittest.TestCase):
    def test_multiple_names_and_duplicates(self):
        self.assertEqual(characters("@Genshin_JP", "test", "リネットとリネ #リネット"), ["リネット", "リネ"])

    def test_boundaries(self):
        self.assertEqual(characters("@ZZZ_JP", "test", "シーザーエピソード ハイライト"), ["シーザー"])
        self.assertEqual(characters("@Genshin_JP", "test", "星空 #魈生誕祭"), ["魈"])
        self.assertEqual(characters("@Genshin_JP", "test", "シーザー"), [])
        self.assertEqual(characters("@Genshin_JP", "test", "空の巡回者"), [])
        self.assertEqual(characters("@Genshin_JP", "test", "空と蛍"), ["空", "蛍"])

    def test_alias_and_normalization(self):
        self.assertEqual(characters("@Genshin_JP", "test", "女性主人公役・ﾘﾈ"), ["蛍", "リネ"])

    def test_manual_replacement(self):
        with patch.dict(OVERRIDES, {"a": ["リネ"], "b": []}):
            self.assertEqual(characters("@Genshin_JP", "a", "無題"), ["リネ"])
            self.assertEqual(characters("@Genshin_JP", "b", "リネ"), [])
