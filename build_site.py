"""Assemble one GitHub Pages artifact from independent feature builders."""
import argparse
import importlib
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent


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


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--online", action="store_true", help="Fetch optional assets during publication")
    build_site(ROOT / "_site", online=parser.parse_args().online)
