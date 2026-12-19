import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from html.parser import HTMLParser
from urllib.parse import quote
from urllib.request import Request, urlopen
from urllib.error import URLError

from .channels import channel_rows
from .paths import DATA


NS = {"media": "http://search.yahoo.com/mrss/",
      "a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}


def channels():
    for handle, _ in channel_rows():
        yield handle


class ChannelPage(HTMLParser):
    channel = None

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        if tag == "meta" and fields.get("itemprop") == "channelId":
            self.channel = fields.get("content")
        if tag == "link" and fields.get("rel") == "canonical":
            prefix = "https://www.youtube.com/channel/"
            href = fields.get("href", "")
            if href.startswith(prefix):
                self.channel = href[len(prefix):]


def resolve(handle, directory):
    cache = directory / f"{handle}.txt"
    if cache.exists():
        channel = cache.read_text().strip()
    else:
        with urlopen(f"https://www.youtube.com/@{quote(handle[1:])}", timeout=20) as response:
            page = response.read().decode("utf-8")
        parser = ChannelPage()
        parser.feed(page)
        channel = parser.channel
        if not channel:
            match = re.search(r'"externalId"\s*:\s*"(UC[\w-]{22})"', page)
            channel = match.group(1) if match else None
    if not channel or not re.fullmatch(r"UC[\w-]{22}", channel, re.ASCII):
        raise ValueError("Invalid channel ID")
    if not cache.exists():
        directory.mkdir(exist_ok=True)
        cache.write_text(channel + "\n")
    return channel


def preview(text):
    lines = (line.strip() for line in (text or "").splitlines())
    body = " ".join(line for line in lines if line.strip("-=━─－ー_＿＊*◆◇・～~"))
    return body[:120].rstrip() or None


class DescriptionMeta(HTMLParser):
    description = None

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        if tag == "meta" and fields.get("name") == "description":
            self.description = preview(fields.get("content"))


def page_preview(page, vid):
    decoder = json.JSONDecoder()
    for key in ("videoDetails", "attributedDescription"):
        for match in re.finditer(r'"' + key + r'"\s*:\s*', page):
            try:
                data, _ = decoder.raw_decode(page, match.end())
            except ValueError:
                continue
            if not isinstance(data, dict):
                continue
            if key == "videoDetails" and data.get("videoId") != vid:
                continue
            snippet = preview(data.get("shortDescription" if key == "videoDetails" else "content"))
            if snippet:
                return snippet
    parser = DescriptionMeta()
    parser.feed(page.partition("</head>")[0])
    if parser.description and not parser.description.startswith(("Enjoy the videos", "YouTube でお気に入り")):
        return parser.description
    return None


def watch_preview(vid):
    try:
        request = Request(f"https://www.youtube.com/watch?v={quote(vid)}&hl=ja&gl=JP",
                          headers={"Accept-Language": "ja-JP,ja;q=0.9"})
        with urlopen(request, timeout=10) as response:
            page = response.read().decode("utf-8")
        return page_preview(page, vid)
    except (OSError, ValueError) as error:
        print(f"Description unavailable for {vid}: {error}")
    return None


def publication_time(raw):
    if not raw or "T" not in raw:
        return None
    try:
        return raw if datetime.fromisoformat(raw).tzinfo else None
    except ValueError:
        return None


def read_feed(channel, handle):
    urls = [
        f"https://www.youtube.com/feeds/videos.xml?channel_id={channel}",
        f"https://www.youtube.com/feeds/videos.xml?playlist_id=UU{channel[2:]}",
    ]
    for url in urls:
        try:
            request = Request(url, headers={"User-Agent": "rss-feed-archive/1.0",
                                            "Accept-Language": "ja-JP,ja;q=0.9",
                                            "Accept": "application/atom+xml, application/xml"})
            with urlopen(request, timeout=20) as response:
                feed = ET.parse(response).getroot()
            if feed.findtext("yt:channelId", namespaces=NS) not in (channel, channel[2:]):
                raise ValueError("Unexpected feed channel")
            break
        except (URLError, TimeoutError, ET.ParseError, ValueError) as error:
            print(f"{handle} {url}: {error}")
    else:
        return None

    return [{"video_id": entry.findtext("yt:videoId", namespaces=NS),
             "title": entry.findtext("a:title", namespaces=NS),
             "description_preview": preview(entry.findtext("media:group/media:description", namespaces=NS)),
             "published": publication_time(entry.findtext("a:published", namespaces=NS))}
            for entry in reversed(feed.findall("a:entry", NS))
            if entry.findtext("yt:channelId", namespaces=NS) in (None, channel, channel[2:])]


def read_video_tab(channel):
    from yt_dlp import YoutubeDL

    with YoutubeDL({"extract_flat": True, "playlistend": 15, "quiet": True,
                    "extractor_args": {"youtube": {"lang": ["ja"]}},
                    "socket_timeout": 20}) as ydl:
        tab = ydl.extract_info(f"https://www.youtube.com/channel/{channel}/videos",
                               download=False)
    if tab.get("channel_id") != channel or not tab.get("entries"):
        raise ValueError("Missing or unexpected Videos tab")
    return [{"video_id": v["id"], "title": v["title"], "published": None,
             "description_preview": preview(v.get("description"))}
            for v in reversed(tab["entries"])
            if v.get("live_status") in (None, "not_live")]


def prefer_title(current, candidate):
    if not candidate:
        return current
    if not current or re.search(r"[ぁ-ヿ一-鿿]", candidate):
        return candidate
    return current


def collect(handle, directory):
    channel = resolve(handle, directory)
    path = directory / f"{channel}.jsonl"
    records = {}
    if path.exists():
        with path.open(encoding="utf-8") as f:
            for line in f:
                record = json.loads(line)
                records[record["video_id"]] = record

    initial = len(records)
    new_ids = set()
    changed = False
    items = read_feed(channel, handle)
    seen_at = datetime.now(UTC).isoformat(timespec="seconds")
    if items is None:
        print(f"::warning::RSS unavailable for {channel}, using Videos tab")
        items = read_video_tab(channel)
    elif any(r.get("title") and not re.search(r"[ぁ-ヿ一-鿿]", r["title"])
             for r in [*records.values(), *items]):
        try:
            titles = {v["video_id"]: v["title"] for v in read_video_tab(channel)}
        except Exception as error:
            print(f"::warning::Japanese title lookup failed for {channel}: {error}")
            titles = {}
        for entry in [*records.values(), *items]:
            title = prefer_title(entry.get("title"), titles.get(entry["video_id"]))
            if title != entry.get("title"):
                entry["title"] = title
                changed = True

    for item in items:
        vid = item["video_id"]
        if not vid:
            continue
        previous = records.get(vid)
        if not previous:
            new_ids.add(vid)
        if previous:
            title = prefer_title(previous.get("title"), item.get("title"))
            if title != previous.get("title"):
                previous["title"] = title
                changed = True
            snippet = item.get("description_preview")
            if snippet and not previous.get("description_preview"):
                previous["description_preview"] = snippet
                changed = True
            item = {**item, "title": title,
                    "description_preview": previous.get("description_preview")}
        if previous and (not item.get("published") or
                         (previous.get("published") and not previous.get("published_estimated"))):
            continue
        # A newly encountered ID can be an upload from months ago.
        if not item.get("published"):
            item = {**item, "published": None, "first_seen_at": seen_at}
        elif previous and previous.get("first_seen_at"):
            item = {**item, "first_seen_at": previous["first_seen_at"]}
        if previous and "video_type" in previous:
            item["video_type"] = previous["video_type"]
        records[vid] = {**item, "channel_id": channel,
                        "url": f"https://www.youtube.com/watch?v={vid}"}
        changed = True
    for vid, record in records.items():
        thumbnail = f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
        if record.get("thumbnail_url") != thumbnail:
            record["thumbnail_url"] = thumbnail
            changed = True

    refresh = os.getenv("REFRESH_PREVIEWS") == "true"
    pending = [vid for vid, row in records.items()
               if refresh or (not row.get("description_preview")
                              and ("description_preview" not in row or vid in new_ids))]
    if pending:
        with ThreadPoolExecutor(max_workers=2) as pool:
            for vid, snippet in zip(pending, pool.map(watch_preview, pending)):
                records[vid]["description_preview"] = snippet or records[vid].get("description_preview")
        changed = True
    if changed:
        temp = path.with_suffix(".tmp")
        with temp.open("w", encoding="utf-8") as f:
            for record in records.values():
                print(json.dumps(record, ensure_ascii=False), file=f)
        temp.replace(path)
    return len(records) - initial


def main():
    failed = False
    for handle in list(channels()):
        try:
            count = collect(handle, DATA / "archive")
            print(f"{handle}: {count} added")
        except Exception as error:
            print(f"{handle}: {error}", file=sys.stderr)
            failed = True
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
