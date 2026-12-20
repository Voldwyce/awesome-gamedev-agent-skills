#!/usr/bin/env python3
"""Check a game project or build folder before release: secrets, stray files, licences and credits.

    python release_check.py path/to/project
    python release_check.py path/to/build --manifest docs/asset-manifest.json --credits CREDITS.md --selling

Reports leaked keys and tokens, files that should not ship, very large files, assets without a
recorded source or licence, licences that do not allow selling, credits that are owed but
missing, and which assets were AI-generated (for a store's AI disclosure).

It reads files and changes nothing. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SECRETS = [
    ("OpenAI or Anthropic key", re.compile(r"\bsk-(?:ant-)?[A-Za-z0-9_\-]{20,}")),
    ("AWS access key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("GitHub token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}")),
    ("Hugging Face token", re.compile(r"\bhf_[A-Za-z0-9]{30,}")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b")),
    ("Discord token", re.compile(r"[MN][A-Za-z\d]{23,}\.[\w-]{6}\.[\w-]{27}")),
    ("private key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    ("Discord webhook", re.compile(r"discord(?:app)?\.com/api/webhooks/\d+/")),
    ("Steam Web API key", re.compile(r"(?i)steam[_-]?(?:web[_-]?)?api[_-]?key\s*[:=]\s*['\"]?[0-9A-F]{32}")),
]
STRAY = [
    (re.compile(r"(^|/)\.env(\..*)?$"), ".env file (secrets)"),
    (re.compile(r"\.(pem|key|p12|pfx|keystore|jks)$"), "key or certificate"),
    (re.compile(r"(^|/)export_credentials\.cfg$"), "Godot export credentials"),
    (re.compile(r"\.blend\d+$"), "Blender backup"),
    (re.compile(r"(^|/)(Thumbs\.db|\.DS_Store)$"), "operating-system clutter"),
    (re.compile(r"(^|/)addons/game_playtest/"), "playtest autoload (remove with godot_playtest.py --uninstall)"),
    (re.compile(r"(^|/)studio-resources\.(md|json)$"), "studio resources file (personal setup)"),
]
SKIP_DIRS = {".git", ".godot", ".import", "node_modules", "__pycache__", ".venv", "venv", "Library",
             "Intermediate", "Saved", "DerivedDataCache", "Binaries", "target", "obj"}
TEXT_EXT = {".gd", ".cs", ".py", ".js", ".ts", ".json", ".cfg", ".toml", ".yaml", ".yml", ".txt", ".md", ".tres",
            ".tscn", ".ini", ".lua", ".rs", ".cpp", ".h", ".html", ".xml", ".sh", ".ps1", ".bat", ".env", ".godot"}
# Generators whose licence restricts shipping in a sold game: substring of the recorded tool -> why.
RESTRICTED_TOOLS = [
    ("klein-9b", "FLUX.2 klein 9B: non-commercial licence"), ("klein 9b", "FLUX.2 klein 9B: non-commercial licence"),
    ("flux.2 dev", "FLUX.2 dev: non-commercial licence"), ("flux2-dev", "FLUX.2 dev: non-commercial licence"),
    ("flux.1 dev", "FLUX.1 dev: non-commercial licence"), ("flux1-dev", "FLUX.1 dev: non-commercial licence"),
    ("hunyuan", "Tencent Hunyuan community licence: excludes the EU, UK and South Korea"),
    ("hy-motion", "Tencent HY-Motion community licence: excludes the EU, UK and South Korea"),
    ("musicgen", "MusicGen weights: CC-BY-NC"), ("audiogen", "AudioGen weights: CC-BY-NC"),
    ("xtts", "XTTS v2: non-commercial model licence"),
    ("retro diffusion", "Retro Diffusion models: check that your purchase licence covers commercial use"),
    ("retrodiffusion", "Retro Diffusion models: check that your purchase licence covers commercial use"),
]
AI_KINDS = ("generated", "ai")


def walk(root: Path):
    for f in root.rglob("*"):
        if f.is_file() and not (set(f.relative_to(root).parts[:-1]) & SKIP_DIRS):
            yield f


def licence_class(licence: str) -> dict:
    """What a licence label allows. Unknown labels are not sellable until someone reads the terms."""
    t = (licence or "").upper().replace("_", "-").replace(" ", "-")
    parts = re.split(r"[-/]", t)
    if not t:
        return {"licence": "missing", "sellable": False, "credit": False}
    if "CC0" in t or "PUBLIC-DOMAIN" in t or "PUBLICDOMAIN" in t:
        return {"licence": "CC0", "sellable": True, "credit": False}
    if "NC" in parts or "NONCOMMERCIAL" in t or "NON-COMMERCIAL" in t:
        return {"licence": licence, "sellable": False, "credit": True}
    if "ND" in parts or "SA" in parts:
        return {"licence": licence, "sellable": False, "credit": True}
    if "BY" in parts or "ATTRIBUTION" in t:
        return {"licence": licence, "sellable": True, "credit": True}
    if any(k in t for k in ("MIT", "APACHE", "BSD", "ZLIB", "MPL", "OFL", "UNLICENSE", "OWN", "ORIGINAL", "PROPRIETARY")):
        return {"licence": licence, "sellable": True, "credit": any(k in t for k in ("MIT", "APACHE", "BSD", "OFL"))}
    if "GPL" in t:
        return {"licence": licence, "sellable": False, "credit": True}
    return {"licence": licence, "sellable": False, "credit": True, "unknown": True}


def scan_files(root: Path, big_mb: float) -> dict:
    secrets, stray, big = [], [], []
    for f in walk(root):
        rel = f.relative_to(root).as_posix()
        for rx, why in STRAY:
            if rx.search(rel):
                stray.append({"file": rel, "why": why})
        size = f.stat().st_size
        if size > big_mb * 2**20:
            big.append({"file": rel, "mb": round(size / 2**20, 1)})
        if f.suffix.lower() in TEXT_EXT and size < 2 * 2**20:
            try:
                text = f.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            for label, rx in SECRETS:
                if rx.search(text):
                    secrets.append({"file": rel, "kind": label})   # never echo the value
    return {"secrets": secrets, "stray_files": stray, "big_files": big}


def audit_manifest(manifest: Path, credits_text: str | None, selling: bool) -> dict:
    data = json.loads(manifest.read_text(encoding="utf-8"))
    assets = data.get("assets", []) if isinstance(data, dict) else []
    missing, blocked, uncredited, generated, restricted = [], [], [], [], []
    for a in assets:
        ident = a.get("id") or a.get("path") or "?"
        if a.get("status") in ("planned", "placeholder", "cut"):
            continue
        src = a.get("source") or {}
        kind = str(src.get("kind", "")).lower()
        tool = str(src.get("url_or_tool", ""))
        licence = str(src.get("license", "") or src.get("licence", ""))
        if not tool and not licence:
            missing.append(ident)
            continue
        if any(k in kind for k in AI_KINDS):
            generated.append({"id": ident, "tool": tool})
            for needle, why in RESTRICTED_TOOLS:
                if needle in tool.lower():
                    restricted.append({"id": ident, "tool": tool, "why": why})
                    break
            continue
        info = licence_class(licence)
        if not info["sellable"]:
            blocked.append({"id": ident, "licence": info["licence"],
                            "why": "unknown licence: read its terms" if info.get("unknown") else "does not allow selling"})
        elif info["credit"] and credits_text is not None:
            names = [str(src.get("creator", "")), str(src.get("attribution", "")), tool]
            if not any(n and n.lower() in credits_text for n in names):
                uncredited.append({"id": ident, "creator": src.get("creator", ""), "licence": info["licence"]})
    return {"assets": len(assets), "missing_source": missing, "licence_blocked": blocked if selling else [],
            "licence_review": [] if selling else blocked, "credit_missing": uncredited,
            "ai_generated": generated, "restricted_generators": restricted}


def check(root: Path, manifest: Path | None, credits: Path | None, selling: bool, big_mb: float) -> dict:
    report = scan_files(root, big_mb)
    credits_text = credits.read_text(encoding="utf-8", errors="ignore").lower() if credits and credits.is_file() else None
    if manifest and manifest.is_file():
        report["manifest"] = audit_manifest(manifest, credits_text, selling)
    else:
        report["manifest"] = None
    m = report["manifest"] or {}
    failures = []
    if report["secrets"]:
        failures.append(f"{len(report['secrets'])} file(s) contain what looks like a key or token")
    if report["stray_files"]:
        failures.append(f"{len(report['stray_files'])} file(s) should not ship")
    if m.get("missing_source"):
        failures.append(f"{len(m['missing_source'])} asset(s) have no recorded source or licence")
    if m.get("licence_blocked"):
        failures.append(f"{len(m['licence_blocked'])} asset(s) have a licence that does not allow selling")
    if m.get("credit_missing"):
        failures.append(f"{len(m['credit_missing'])} asset(s) need a credit that is not in the credits file")
    if selling and m.get("restricted_generators"):
        failures.append(f"{len(m['restricted_generators'])} asset(s) come from a generator with a restricted licence")
    notes = []
    if report["manifest"] is None:
        notes.append("no asset manifest checked: licences and credits were not audited")
    elif credits_text is None:
        notes.append("no credits file given: owed credits were not checked")
    if m.get("ai_generated"):
        notes.append(f"{len(m['ai_generated'])} asset(s) are AI-generated: declare them in the store's AI disclosure")
    if report["big_files"]:
        notes.append(f"{len(report['big_files'])} file(s) over {big_mb:g} MB")
    return {"ok": not failures, "failures": failures, "notes": notes, **report}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    p.add_argument("root", type=Path, help="project or build folder")
    p.add_argument("--manifest", type=Path, help="asset manifest JSON (the create-game-assets format)")
    p.add_argument("--credits", type=Path, help="credits file to look for owed attributions in")
    p.add_argument("--selling", action="store_true", help="the game will be sold: restrictive licences fail the check")
    p.add_argument("--big-mb", type=float, default=100, help="report files larger than this")
    a = p.parse_args(argv)
    if not a.root.is_dir():
        raise SystemExit(f"{a.root} is not a folder")
    result = check(a.root.resolve(), a.manifest, a.credits, a.selling, a.big_mb)
    json.dump(result, sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
