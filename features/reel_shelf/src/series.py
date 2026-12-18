"""First matching title rule wins, independently for each game and format."""
import re
import unicodedata

VERSION = ("バージョンPV", r"(?:Ver\.?\s*\d+(?:\.\d+)*\s*(?:公式)?|バージョン(?:「[^」]+」)?|「空月の歌・[^」]+」公式)PV")
TRAILER = ("キャラクタートレーラー", "キャラクタートレーラー|キャラクター実戦紹介")
CHARACTER = ("キャラクターPV", "キャラクターPV")
EP = ("EP", r"(?<![a-z])EP(?![a-z])")
CAST = ("キャストインタビュー", "キャストインタビュー")
STORY = ("ストーリームービー", "ストーリームービー")

# A string is a literal series name. A pair gives a display name and aliases.
VIDEOS = {
    "@Genshin_JP": [
        TRAILER, "エピソード", VERSION, CAST, STORY, "テイワット放送局",
        "イベントまとめ", ("チュートリアル動画", "チュートリアル"), "ショートアニメ",
        "キャストコメント", "周年記念インタビュー", "原神キャストゲーム部",
        "キャラアニメ", "グルメの旅", "流光拾遺の旅", "OST selection", "真珠の歌", ("サウンドトラック", r"Disc\s*\d+"), "コスチュームPV",
        "プレビュー動画", "TVCM", "開発チーム座談会", "風物紹介", "予告番組",
    ],
    "@Houkaistarrail_jp": [
        VERSION, "イッテ星穹", CHARACTER, "刹那の星旅", "千の星を巡る紀行",
        "ショートアニメ", "声優列車の旅", "声優お祝いメッセージ", "即興芝居PV", "星穹講座", "列車周遊記", "TGA出展動画", "開発者インタビュー", EP, "予告番組",
    ],
    "@ZZZ_JP": [
        VERSION, "実戦紹介", "エピソード", ("声優お祝いメッセージ", "声優さんからの.*お祝いメッセージ"),
        ("ムービー", "ゼンレスゾーンゼロ』ムービー"), "エキシビション", "ショートアニメ", "ZTALK", "声優発表",
        "予告番組", "ハイライト", EP, "エージェント戦闘情報", "振り返り映像", "デザイナー対談",
    ],
    "@arknightsendfieldJP": [
        VERSION, ("バージョン更新情報", "バージョン(?:「[^」]+」)?(?:更新|アップデート)情報"),
        "仮面ジップライダー", "予告番組", "オペレーターファイル", "オペレーター戦闘紹介",
        "オペレーターフィルム", ("タロⅡ地理誌", "タロII地理誌"), "メタルスカーラジオ", "カットシーン", "特別PV", "開発者日誌", "ゲームプレイ", "ティザーPV", EP,
    ],
    "@NevernesstoEvernessJP": [
        VERSION, "キャラ実戦紹介", "キャラPV", "キャラアニメ", "ヘテロシティ実録",
        "異能者の群像", "声優インタビュー", "事前登録声優メッセージ", "キャラコスチュームプレビュー", STORY, "振り返り動画", "短編ストーリー", EP,
    ],
    "@AzurPromilia_JP": [
        VERSION, CHARACTER, "キャラクターEP", "アニメーション", "キボ百景",
        ("CM", r"プロミリア\s*(?:TV)?CM"),
    ],
    "@SilverPalace_JA": [VERSION, "隠されたページ", CHARACTER, "キャラクター紹介", "プレイ映像", "ゲームプレイ"],
    "@PetitPlanet_JP": [
        "イベントPV", "シーズンPV", "テレビCM", ("コーデ紹介", "コーデPV|コーデプレビュー"),
        "テーマ家具PV", "公式まったり", "作業用BGM",
    ],
    "@ChaosZeroNightmare_JP": [
        CHARACTER, "戦闘モーション", ("シーズンPV", "シーズン.*PV"),
        ("リミックス", "Remix"), "運営前田", "WebCM", "正式サービス開始まで", "声優お祝いメッセージ", "記念メッセージ",
    ],
    "@HoukaiNA": [CHARACTER, STORY, "次元界シグナル", "実機映像", "ネクサスリンクPV", "ネクサス奇縁PV"],
    "@Ananta_JPN": [("プレイ映像", "実機プレイ|ゲームプレイ"), "トレーラー"],
    "@Asora_JP": ["ピックアップPV", ("プロローグ", "プロローグ(?:アニメ|ダイジェスト)PV")],
    "@Fareidolia_JP": ["アニマ市復興活動"],
}

SHORTS = {
    "@Genshin_JP": [TRAILER, CAST, "エピソード", "生誕祭", "イベント祈願", "ショートアニメ", "コスチュームPV", VERSION],
    "@Houkaistarrail_jp": ["キャラクタープレビュー", "名もなき宇宙の幻想", "ステラ美学", "予告番組速報", "星旅の記念", "ファンアート", "天外衛星通信", "特別ミニ劇場", "アッハタイム"],
    "@ZZZ_JP": ["コスチューム", ("メイキング映像", "メイキン[グプ]映像"), "独占スクープ", "独占チャンネル",
                "ラミネート", "声優発表", "音動機エキシビション", "非売品ビデオ"],
    "@arknightsendfieldJP": ["オペレーター実演", "オペレーターファイル", "オペレーターギャラリー", "オペレーター戦闘紹介"],
    "@SilverPalace_JA": ["キャラクター"],
    "@NevernesstoEvernessJP": ["キャラアニメ", ("キャラクターについて", "について\\s*[|丨]"), "コスチュームショット",
        "初コンタクト", "収容レッスン", "ヘテロシティクローゼット", "ヘテロシティスペシャル情報", "瞬刻フィルム", "キャラPV"],
    "@AzurPromilia_JP": ["声優発表"],
    "@PetitPlanet_JP": ["ご近所さん観察日記", "星の海からのシグナル", "Hi!マイ", "幸せは"],
    "@ChaosZeroNightmare_JP": ["非公開カウンセリング記録", "ウェブコミック", "キャラクターPV"],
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
