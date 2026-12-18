"""Populate missing automatic lists without changing saved order or tombstones."""
from characters import ROSTER


def complete_catalog(feed, catalog):
    for channel in feed:
        handle = channel["handle"]
        tables = catalog.setdefault(handle, {})
        for kind in ("video", "short", "characters"):
            table = tables.setdefault(kind, {"lists": [], "overrides": {}})
            rows = table["lists"]
            if kind == "characters":
                sources = [entry.split("|")[0] for entry in ROSTER.get(handle, [])]
                sources.extend(n for v in channel["videos"] for n in v["characters"])
            else:
                sources = [v["series"] for v in channel["videos"] if v["type"] == kind]
                sources = [s for s in sources if s != "その他"] + ["その他"]
            known = {key for key, name in rows}
            for source in dict.fromkeys(sources):
                if source not in known:
                    rows.append([source, source])
            keys = [key for key, name in rows]
            names = [name for key, name in rows if name is not None]
            if len(set(keys)) != len(keys) or len(set(names)) != len(names):
                raise ValueError(f"Duplicate list in {handle}/{kind}")
            if kind != "characters" and dict(rows)["その他"] != "その他":
                raise ValueError("Missing default series")
            if kind == "characters" and "未分類" in names:
                raise ValueError("Reserved character name")
            for ids in table["overrides"].values():
                if not isinstance(ids, list) or not set(ids).issubset(keys) or (
                        kind != "characters" and len(ids) != 1):
                    raise ValueError("Invalid video assignment")
    return catalog
