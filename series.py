"""First matching title rule wins, independently for each game and format."""
import re
import unicodedata

VERSION = ("バージョンPV", r"(?:Ver\.?\s*\d+(?:\.\d+)*\s*(?:公式)?|バージョン)PV")
TRAILER = ("キャラクタートレーラー", "キャラクタートレーラー|キャラクター実戦紹介")
CHARACTER = ("キャラクターPV", "キャラクターPV")
EP = ("EP", r"(?<![a-z])EP(?![a-z])")
CAST = ("キャストインタビュー", "キャストインタビュー")
STORY = ("ストーリームービー", "ストーリームービー")

# A string is a literal series name. A pair gives a display name and aliases.
VIDEOS = {
    "@Genshin_JP": [
        TRAILER, "エピソード", VERSION, CAST, STORY, "テイワット放送局",
        "イベントまとめ", "チュートリアル動画", "ショートアニメ",
    ],
    "@Houkaistarrail_jp": [
        VERSION, "イッテ星穹", CHARACTER, "刹那の星旅", "千の星を巡る紀行",
        "ショートアニメ", "声優列車の旅", EP, "予告番組",
    ],
    "@ZZZ_JP": [
        VERSION, "エキシビション", "ショートアニメ", "ZTALK", "声優発表",
        "予告番組", "ハイライト", EP, "エージェント戦闘情報",
    ],
    "@arknightsendfieldJP": [
        VERSION, "バージョン更新情報", "オペレーターファイル", "オペレーター戦闘紹介",
        "オペレーターフィルム", ("タロⅡ地理誌", "タロII地理誌"), "メタルスカーラジオ", "カットシーン", EP,
    ],
    "@NevernesstoEvernessJP": [
        VERSION, "キャラ実戦紹介", "キャラPV", "キャラアニメ", "ヘテロシティ実録",
        "異能者の群像", EP,
    ],
    "@AzurPromilia_JP": [
        VERSION, CHARACTER, "キャラクターEP", "アニメーション", "キボ百景",
        ("CM", r"プロミリア\s*(?:TV)?CM"),
    ],
    "@SilverPalace_JA": [VERSION, "隠されたページ", CHARACTER, "キャラクター紹介", "プレイ映像"],
    "@PetitPlanet_JP": [
        "イベントPV", "シーズンPV", "テレビCM", ("コーデ紹介", "コーデPV|コーデプレビュー"),
        "テーマ家具PV",
    ],
    "@ChaosZeroNightmare_JP": [
        CHARACTER, "戦闘モーション", ("シーズンPV", "シーズン.*PV"),
        ("リミックス", "Remix"), "運営前田",
    ],
    "@HoukaiNA": [CHARACTER, STORY, "次元界シグナル", "実機映像", "ネクサスリンクPV", "ネクサス奇縁PV"],
    "@Ananta_JPN": [("プレイ映像", "実機プレイ|ゲームプレイ"), "トレーラー"],
    "@Asora_JP": ["ピックアップPV", ("プロローグ", "プロローグ(?:アニメ|ダイジェスト)PV")],
    "@Fareidolia_JP": ["アニマ市復興活動"],
}

SHORTS = {
    "@Genshin_JP": [TRAILER, CAST],
    "@Houkaistarrail_jp": ["キャラクタープレビュー", "名もなき宇宙の幻想", "ステラ美学", "予告番組速報"],
    "@ZZZ_JP": ["コスチューム", ("メイキング映像", "メイキン[グプ]映像"), "独占スクープ"],
    "@NevernesstoEvernessJP": ["キャラアニメ", ("キャラクターについて", "について\\s*[|丨]"), "コスチュームショット"],
    "@AzurPromilia_JP": ["声優発表"],
    "@PetitPlanet_JP": ["ご近所さん観察日記", "星の海からのシグナル"],
    "@ChaosZeroNightmare_JP": ["非公開カウンセリング記録"],
    "@HoukaiNA": ["相棒手記", "レジェンド映像"],
    "@Asora_JP": ["アスオラ Daily Film", "特区庁映像記録", "ピックアップPV"],
}


def category(handle, video_type, title):
    rules = {"video": VIDEOS, "short": SHORTS}.get(video_type)
    if rules is None:
        return None
    title = unicodedata.normalize("NFKC", title)
    for rule in rules.get(handle, []):
        name, pattern = (rule, re.escape(rule)) if isinstance(rule, str) else rule
        if re.search(pattern, title, re.IGNORECASE):
            return name
    return "その他"
