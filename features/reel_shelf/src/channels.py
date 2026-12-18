"""Connect the shared game directory to Reel Shelf's channel order."""
import csv
import re

from shared.games import GAMES
from .paths import DATA


def channel_rows():
    with (DATA / "channels.csv").open(encoding="utf-8-sig", newline="") as source:
        rows = csv.DictReader(source)
        if rows.fieldnames not in (["handle"], ["handle", "game_id"]):
            raise ValueError("Expected handle and optional game_id")
        seen = set()
        for row in rows:
            handle = row["handle"].strip()
            game = (row.get("game_id") or "").strip()
            if None in row or not re.fullmatch(r"@[\w.-]+", handle) or handle.casefold() in seen:
                raise ValueError(f"Invalid or duplicate handle at line {rows.line_num}")
            if game and game not in GAMES:
                raise ValueError(f"Unknown game_id at line {rows.line_num}: {game}")
            seen.add(handle.casefold())
            yield handle, game
