import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from build_site import ROOT, build_site
from ..src.channels import channel_rows
from ..src.paths import DATA


class SiteTests(unittest.TestCase):
    def test_published_paths_and_catalog(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            build_site(home)
            reel = home / "reel-shelf"
            self.assertIn('href="./reel-shelf/"', (home / "index.html").read_text())
            self.assertIn("location.replace(", (home / "index.html").read_text())
            html = (reel / "index.html").read_text()
            self.assertIn('id="site-menu"', html)
            self.assertIn('href="../reel-shelf/"', html)
            self.assertIn('href="https://github.com/kanatafolt/rss-feed-archive"', html)
            for asset in ("menu.js", "menu.css"):
                self.assertIn(f"../{asset}?v=", html)
                self.assertTrue((home / asset).is_file())
            for file in ["feed.json", "short.json", "live.json", "editor.js", "app.js"]:
                self.assertTrue((reel / file).is_file())
                self.assertFalse((home / file).exists())
            self.assertFalse((reel / "data").exists())
            catalog = DATA / "catalog.json"
            path = catalog.relative_to(ROOT).as_posix()
            self.assertIn("/contents/" + path, (reel / "editor.js").read_text())
            raw = catalog.read_bytes()
            sha = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
            feed = json.loads((reel / "feed.json").read_text())
            self.assertEqual([c["handle"] for c in feed], [h for h, _ in channel_rows()])
            self.assertTrue(all(c["catalogSha"] == sha for c in feed))
            versions = json.loads((reel / "versions.json").read_text())
            self.assertEqual(versions["catalog"], sha)
            for key in ("feed", "short", "live"):
                digest = hashlib.sha256((reel / f"{key}.json").read_bytes()).hexdigest()[:16]
                self.assertEqual(versions[key], digest)
