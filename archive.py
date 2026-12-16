import csv
import json
import re
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from urllib.parse import quote
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import URLError


NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}


def channels():
    with open("channels.csv", encoding="utf-8-sig", newline="") as f:
        rows = csv.DictReader(f)
        if rows.fieldnames != ["handle"]:
            raise ValueError("Expected one column: handle")
        seen = set()
        for row in rows:
            handle = row["handle"].strip()
            if None in row or not re.fullmatch(r"@[\w.-]+", handle) or handle.casefold() in seen:
                raise ValueError(f"Invalid or duplicate handle at line {rows.line_num}")
            seen.add(handle.casefold())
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


def collect(handle, directory):
    channel = resolve(handle, directory)
    urls = [
        f"https://www.youtube.com/feeds/videos.xml?channel_id={channel}",
        f"https://www.youtube.com/feeds/videos.xml?playlist_id=UU{channel[2:]}",
    ]
    for url in urls:
        try:
            request = Request(url, headers={"User-Agent": "rss-feed-archive/1.0",
                                            "Accept": "application/atom+xml, application/xml"})
            with urlopen(request, timeout=20) as response:
                feed = ET.parse(response).getroot()
            if feed.findtext("yt:channelId", namespaces=NS) not in (channel, channel[2:]):
                raise ValueError("Unexpected feed channel")
            break
        except (URLError, TimeoutError, ET.ParseError, ValueError) as error:
            print(f"{handle} {url}: {error}")
    else:
        raise RuntimeError("All feed requests failed")

    path = directory / f"{channel}.jsonl"
    seen = set()
    if path.exists():
        with path.open(encoding="utf-8") as f:
            seen = {json.loads(line)["video_id"] for line in f}

    records = []
    for entry in feed.findall("a:entry", NS):
        vid = entry.findtext("yt:videoId", namespaces=NS)
        if not vid or vid in seen:
            continue
        seen.add(vid)
        records.append({
            "video_id": vid, "channel_id": channel,
            "title": entry.findtext("a:title", namespaces=NS),
            "published": entry.findtext("a:published", namespaces=NS),
            "url": f"https://www.youtube.com/watch?v={vid}",
        })
    if records:
        directory.mkdir(exist_ok=True)
        with path.open("a", encoding="utf-8") as f:
            for record in sorted(records, key=lambda r: r["published"]):
                print(json.dumps(record, ensure_ascii=False), file=f)
    return len(records)


def main():
    failed = False
    for handle in list(channels()):
        try:
            count = collect(handle, Path("archive"))
            print(f"{handle}: {count} added")
        except Exception as error:
            print(f"{handle}: {error}", file=sys.stderr)
            failed = True
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
