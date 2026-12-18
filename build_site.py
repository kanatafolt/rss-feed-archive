"""Assemble one GitHub Pages artifact from independent feature builders."""
import argparse
import hashlib
import importlib
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def add_menu(index):
    html = index.read_text(encoding="utf-8")
    if "<!-- site-menu -->" not in html:
        return
    menu = (ROOT / "shared/menu.html").read_text(encoding="utf-8")
    for asset in ("menu.css", "menu.js"):
        digest = hashlib.sha256((ROOT / "site" / asset).read_bytes()).hexdigest()[:16]
        url = f"../{asset}?v={digest}"
        tag = (f'<link rel="stylesheet" href="{url}">' if asset.endswith(".css")
               else f'<script defer src="{url}"></script>')
        html = html.replace("</title>", "</title>\n" + tag, 1)
    index.write_text(html.replace("<!-- site-menu -->", menu), encoding="utf-8")


def build_site(output, *, online=False):
    shutil.copytree(ROOT / "site", output, dirs_exist_ok=True)
    for module in sorted((ROOT / "features").glob("*/build.py")):
        name = module.parent.name
        if not name.isidentifier():
            raise ValueError(f"Invalid feature directory: {name}")
        target = output / name.replace("_", "-")
        builder = importlib.import_module(f"features.{name}.build")
        builder.build(target, online=online)
        if not (target / "index.html").is_file():
            raise ValueError(f"Missing index.html: {target}")
        add_menu(target / "index.html")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--online", action="store_true", help="Fetch optional assets during publication")
    build_site(ROOT / "_site", online=parser.parse_args().online)
