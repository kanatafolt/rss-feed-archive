"""Best-effort channel avatars for the Pages artifact only."""
import json
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from .paths import DATA


class ChannelPage(HTMLParser):
    image = None

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        if tag == "meta" and fields.get("property") == "og:image":
            self.image = fields.get("content")


def download(url, limit):
    request = Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urlopen(request, timeout=8) as response:
        return response.read(limit)


def icon(channel, site):
    handle = channel["handle"]
    try:
        key = (DATA / "archive" / (handle + ".txt")).read_text().strip()
        page = ChannelPage()
        page.feed(download("https://www.youtube.com/channel/" + key, 4000000).decode("utf8", "ignore"))
        url = urlsplit(page.image or "")
        if url.scheme != "https" or url.hostname not in {"yt3.ggpht.com", "yt3.googleusercontent.com"}:
            raise ValueError("no channel image")
        data = download(page.image, 1500001)
        if len(data) > 1500000:
            raise ValueError("image too large")
        for signature, ext in [(b"\xff\xd8\xff", "jpg"), (b"\x89PNG", "png"), (b"RIFF", "webp")]:
            if data.startswith(signature):
                name = f"{key}.{ext}"
                (site / name).write_bytes(data)
                channel["icon"] = name
                return
        raise ValueError("unknown image format")
    except (OSError, ValueError) as error:
        print(handle, error)


def add_icons(site):
    path = site / "feed.json"
    feed = json.loads(path.read_text())
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda channel: icon(channel, site), feed))
    print("Channel icons:", sum("icon" in c for c in feed), "/", len(feed))
    path.write_text(json.dumps(feed, ensure_ascii=False))
