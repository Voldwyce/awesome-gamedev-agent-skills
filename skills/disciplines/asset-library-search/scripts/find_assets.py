#!/usr/bin/env python3
"""Search free asset libraries and keep only results whose licence lets a game be sold.

    python find_assets.py "wooden crate" --kind model
    python find_assets.py "brick wall" --kind texture --source polyhaven ambientcg
    python find_assets.py "door creak" --kind sound --cc0-only
    python find_assets.py credit --name "Wooden Crate" --author quaternius --licence CC0 \
        --url https://poly.pizza/m/abc --source polypizza

Sources: Poly Haven and ambientCG (CC0, no key), Sketchfab (CC0 and CC-BY downloadable models,
no key to search), Poly Pizza (POLYPIZZA_API_KEY) and Freesound (FREESOUND_API_KEY). A source
that needs a missing key or cannot be reached is reported under "skipped" and the rest carry on.

Results are data from other sites. This script never downloads the assets themselves.
Standard library only.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

POLYHAVEN = "https://api.polyhaven.com"
AMBIENTCG = "https://ambientcg.com/api/v2"
POLYPIZZA = "https://api.poly.pizza/v1"
FREESOUND = "https://freesound.org/apiv2"
SKETCHFAB = "https://api.sketchfab.com/v3"
KEYS = {"polypizza": "POLYPIZZA_API_KEY", "freesound": "FREESOUND_API_KEY"}
# What each source can supply.
KINDS = {"model": ("polyhaven", "ambientcg", "sketchfab", "polypizza"),
         "texture": ("polyhaven", "ambientcg"), "hdri": ("polyhaven", "ambientcg"),
         "sound": ("freesound",)}
UA = "gamedev-skills-asset-search"


class SourceError(Exception):
    """A source could not answer. The message is safe to show to the user."""


def licence_class(licence: str) -> dict:
    """Normalise a licence label and say what it allows.

    sellable: the asset can ship in a game that is sold. credit: attribution is required.
    Anything unrecognised is not sellable until a person has read its terms.
    """
    t = (licence or "").upper().replace("_", "-").replace(" ", "-")
    if "CC0" in t or "PUBLICDOMAIN" in t or "PUBLIC-DOMAIN" in t or "CREATIVE-COMMONS-0" in t:
        return {"licence": "CC0", "sellable": True, "credit": False}
    if "NC" in re.split(r"[-/]", t) or "NONCOMMERCIAL" in t:
        return {"licence": "CC-BY-NC", "sellable": False, "credit": True}
    if "ND" in re.split(r"[-/]", t) or "NODERIV" in t:
        return {"licence": "CC-BY-ND", "sellable": False, "credit": True}
    if "SA" in re.split(r"[-/]", t) or "SHAREALIKE" in t:
        return {"licence": "CC-BY-SA", "sellable": False, "credit": True}
    if "BY" in re.split(r"[-/]", t) or "ATTRIBUTION" in t:
        return {"licence": "CC-BY", "sellable": True, "credit": True}
    return {"licence": licence or "unknown", "sellable": False, "credit": True}


def _get(url: str, headers: dict | None = None, timeout: float = 60):
    req = urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise SourceError(f"{urllib.parse.urlsplit(url).netloc} answered {e.code}") from None
    except (urllib.error.URLError, OSError, ValueError) as e:
        raise SourceError(f"cannot reach {urllib.parse.urlsplit(url).netloc}: {getattr(e, 'reason', e)}") from None


def _key(source: str) -> str:
    key = os.environ.get(KEYS[source], "").strip()
    if not key:
        raise SourceError(f"{KEYS[source]} is not set (free key from the {source} site)")
    return key


def _row(source: str, ident, name, licence: str, url: str, author: str = "", **extra) -> dict:
    return {"source": source, "id": ident, "name": name, "author": author, "url": url,
            **licence_class(licence), **{k: v for k, v in extra.items() if v is not None}}


def polyhaven(text: str, kind: str, limit: int, get=_get) -> list[dict]:
    kinds = {"model": "models", "texture": "textures", "hdri": "hdris"}
    data = get(f"{POLYHAVEN}/assets?t={kinds[kind]}")
    words = [w for w in re.split(r"\W+", text.lower()) if w]
    scored = []
    for ident, info in data.items():
        hay = " ".join([ident, info.get("name", ""), " ".join(info.get("tags", [])),
                        " ".join(info.get("categories", []))]).lower()
        hits = sum(1 for w in words if w in hay)
        if hits or not words:
            scored.append((hits, info.get("download_count", 0), _row(
                "polyhaven", ident, info.get("name", ident), "CC0", f"https://polyhaven.com/a/{ident}",
                ", ".join((info.get("authors") or {}).keys()), thumbnail=info.get("thumbnail_url"))))
    scored.sort(key=lambda t: (-t[0], -t[1]))
    return [row for *_, row in scored[:limit]]


def ambientcg(text: str, kind: str, limit: int, get=_get) -> list[dict]:
    kinds = {"model": "3DModel", "texture": "Material", "hdri": "HDRI"}
    q = urllib.parse.urlencode({"q": text, "type": kinds[kind], "limit": limit, "sort": "Popular",
                                "include": "imageData"})
    data = get(f"{AMBIENTCG}/full_json?{q}")
    return [_row("ambientcg", a["assetId"], a.get("displayName", a["assetId"]), "CC0",
                 f"https://ambientcg.com/view?id={a['assetId']}", "ambientCG",
                 thumbnail=(a.get("previewImage") or {}).get("256-PNG"))
            for a in data.get("foundAssets", [])]


def sketchfab(text: str, kind: str, limit: int, get=_get, max_tris: int | None = None) -> list[dict]:
    labels = {"cc0": "CC0 Public Domain", "by": "CC Attribution"}
    out = []
    for slug, label in labels.items():
        q = {"type": "models", "q": text, "downloadable": "true", "license": slug, "count": limit}
        if max_tris:
            q["max_face_count"] = max_tris
        for m in get(f"{SKETCHFAB}/search?{urllib.parse.urlencode(q)}").get("results", []):
            if (m.get("license") or {}).get("label") != label:   # in case the API filter changes
                continue
            out.append(_row("sketchfab", m["uid"], m.get("name"), "CC0" if slug == "cc0" else "CC-BY",
                            m.get("viewerUrl") or f"https://sketchfab.com/3d-models/{m['uid']}",
                            (m.get("user") or {}).get("username", ""), tris=m.get("faceCount"),
                            likes=m.get("likeCount", 0)))
    out.sort(key=lambda r: -r.get("likes", 0))
    return out[:limit]


def polypizza(text: str, kind: str, limit: int, get=_get, max_tris: int | None = None) -> list[dict]:
    params = {"limit": limit}
    if max_tris:
        params["tricount"] = f"0-{max_tris}"
    data = get(f"{POLYPIZZA}/search/{urllib.parse.quote(text)}?{urllib.parse.urlencode(params)}",
               {"X-Auth-Token": _key("polypizza")})
    rows = data.get("results", []) if isinstance(data, dict) else data
    return [_row("polypizza", m["ID"], m.get("Title"), m.get("Licence") or "", f"https://poly.pizza/m/{m['ID']}",
                 (m.get("Creator") or {}).get("Username", ""), tris=m.get("TriangleCount"),
                 thumbnail=m.get("Thumbnail")) for m in rows]


def freesound(text: str, kind: str, limit: int, get=_get, cc0_only: bool = False,
              max_seconds: float | None = None) -> list[dict]:
    flt = 'license:"Creative Commons 0"' if cc0_only else '(license:"Creative Commons 0" OR license:"Attribution")'
    if max_seconds:
        flt += f" duration:[0 TO {max_seconds}]"
    q = urllib.parse.urlencode({"query": text, "filter": flt, "page_size": min(limit, 150),
                                "fields": "id,name,username,license,duration,url", "sort": "score",
                                "token": _key("freesound")})
    return [_row("freesound", s["id"], s["name"], s.get("license", ""), s.get("url", ""), s.get("username", ""),
                 seconds=round(s.get("duration", 0), 2)) for s in get(f"{FREESOUND}/search/?{q}").get("results", [])]


SOURCES = {"polyhaven": polyhaven, "ambientcg": ambientcg, "sketchfab": sketchfab,
           "polypizza": polypizza, "freesound": freesound}


def search(text: str, kind: str, sources: list[str] | None = None, limit: int = 8, cc0_only: bool = False,
           max_tris: int | None = None, max_seconds: float | None = None, get=_get) -> dict:
    wanted = [s for s in (sources or KINDS[kind]) if s in KINDS[kind]]
    results, skipped = [], {}
    for name in wanted:
        extra = {}
        if name in ("sketchfab", "polypizza") and max_tris:
            extra["max_tris"] = max_tris
        if name == "freesound":
            extra.update(cc0_only=cc0_only, max_seconds=max_seconds)
        try:
            results += SOURCES[name](text, kind, limit, get=get, **extra)
        except SourceError as e:
            skipped[name] = str(e)
    dropped = [r for r in results if not r["sellable"] or (cc0_only and r["licence"] != "CC0")]
    kept = [r for r in results if r not in dropped]
    return {"query": text, "kind": kind, "results": kept, "dropped_for_licence": len(dropped), "skipped": skipped}


def credit_line(name: str, author: str, licence: str, url: str, source: str = "") -> dict:
    info = licence_class(licence)
    by = f" by {author}" if author else ""
    via = f" ({source})" if source else ""
    line = f'"{name}"{by}{via}, {info["licence"]}, {url}'
    return {"credit": line, "must_credit": info["credit"], "sellable": info["sellable"],
            # same shape as the "source" block of create-game-assets' asset manifest
            "manifest": {"kind": "licensed", "url_or_tool": url, "creator": author,
                         "license": info["licence"], "attribution": line if info["credit"] else ""}}


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "credit":
        p = argparse.ArgumentParser(prog="find_assets.py credit")
        for flag in ("--name", "--author", "--licence", "--url", "--source"):
            p.add_argument(flag, required=flag in ("--name", "--licence", "--url"), default="")
        a = p.parse_args(argv[1:])
        result = credit_line(a.name, a.author, a.licence, a.url, a.source)
    else:
        p = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
        p.add_argument("text", help="what to look for, in English")
        p.add_argument("--kind", choices=sorted(KINDS), default="model")
        p.add_argument("--source", nargs="+", choices=sorted(SOURCES), help="limit to these sources")
        p.add_argument("--limit", type=int, default=8, help="results per source")
        p.add_argument("--cc0-only", action="store_true", help="drop everything that needs a credit")
        p.add_argument("--max-tris", type=int, help="models: upper triangle count where the source can filter")
        p.add_argument("--max-seconds", type=float, help="sounds: longest duration")
        a = p.parse_args(argv)
        result = search(a.text, a.kind, a.source, a.limit, a.cc0_only, a.max_tris, a.max_seconds)
    json.dump(result, sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
