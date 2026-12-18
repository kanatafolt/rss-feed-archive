"""Build the public feed from local archive files without network access."""
import csv
import json
import re
import shutil
from series import category
from datetime import datetime
from pathlib import Path

NAMES = {
    "@Genshin_JP": "原神",
    "@Houkaistarrail_jp": "崩壊：スターレイル",
    "@ZZZ_JP": "ゼンレスゾーンゼロ",
    "@arknightsendfieldJP": "アークナイツ：エンドフィールド",
    "@NevernesstoEvernessJP": "NTE",
    "@AzurPromilia_JP": "アズールプロミリア",
    "@SilverPalace_JA": "白銀の城",
    "@Asora_JP": "アストラエ・オラティオ",
    "@Fareidolia_JP": "ファレイドリア",
    "@PetitPlanet_JP": "プチプラネット",
    "@HoukaiNA": "崩壊：ネクサスアニマ",
    "@Ananta_JPN": "無限大ANANTA",
    "@ChaosZeroNightmare_JP": "カオスゼロナイトメア",
}


def videos(handle):
    if not re.fullmatch(r"@[\w.-]+", handle):
        raise ValueError(handle)
    root = Path("archive")
    try:
        channel = (root / f"{handle}.txt").read_text().strip()
        if not re.fullmatch(r"UC[\w-]{22}", channel):
            raise ValueError(channel)
        lines = (root / f"{channel}.jsonl").read_text().splitlines()
    except FileNotFoundError:
        return []
    records = []
    for line in lines:
        video = json.loads(line)
        records.append(dict(id=video["video_id"], title=video["title"],
                            date=video["published"],
                            series=category(handle, video.get("video_type"), video["title"]),
                            type=video.get("video_type", "unknown"),
                            estimated=video.get("published_estimated", False)))
    # Keep feed order when multiple estimated timestamps coincide.
    return sorted(records, key=lambda v: datetime.fromisoformat(v["date"]), reverse=True)


if __name__ == "__main__":
    with open("channels.csv", encoding="utf-8-sig") as source:
        handles = [row["handle"].strip() for row in csv.DictReader(source)]
    feed = [dict(handle=h, name=NAMES.get(h, h), videos=videos(h)) for h in handles]
    shutil.copytree("web", "_site", dirs_exist_ok=True)
    Path("_site/feed.json").write_text(json.dumps(feed, ensure_ascii=False))
