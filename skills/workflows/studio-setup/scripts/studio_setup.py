#!/usr/bin/env python3
"""Set up and refresh the studio-resources file: what this machine and its owner can use for game assets.

    python studio_setup.py                                # JSON report of what is detected, writes nothing
    python studio_setup.py --write                        # refresh the detected block of the file
    python studio_setup.py --setup answers.json --write   # record the owner's answers, then refresh

Detection covers the GPU and memory, creative tools on PATH (or at paths given in the answers),
whether a local ComfyUI answers, local model files, and which service API keys are set (names
only, never values).

The file has three parts: free notes, which this script never edits; a setup block rendered
from the owner's answers; and a detected block rewritten on every --write. The answers are
also kept as JSON next to the file, so a later refresh remembers tool paths and the ComfyUI
address. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

START = "<!-- studio-resources:detected -->"
END = "<!-- /studio-resources:detected -->"
SETUP_START = "<!-- studio-resources:setup -->"
SETUP_END = "<!-- /studio-resources:setup -->"
ENV_NAME = re.compile(r"^[A-Z][A-Z0-9_]{2,}$")
# Anything shaped like a credential. The answers file must hold names of variables, never values.
SECRET_SHAPES = re.compile(r"\b(sk-[A-Za-z0-9_\-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|hf_[A-Za-z0-9]{20,}|AIza[0-9A-Za-z_\-]{30,}"
                           r"|[A-Fa-f0-9]{32,}|[A-Za-z0-9+/_\-]{40,})\b")

# Tool -> executable names to look for. First hit wins.
TOOLS = {
    "blender": ["blender"],
    "godot": ["godot", "godot4", "Godot"],
    "node": ["node"],
    "ffmpeg": ["ffmpeg"],
    "aseprite": ["aseprite", "Aseprite"],
    "git": ["git"],
    "docker": ["docker"],
    "butler": ["butler"],
    "steamcmd": ["steamcmd"],
}

# Service -> environment variables that mean it is configured.
KEYS = {
    "meshy": ["MESHY_API_KEY"],
    "pixellab": ["PIXELLAB_API_KEY", "PIXELLAB_SECRET"],
    "elevenlabs": ["ELEVENLABS_API_KEY", "ELEVEN_API_KEY"],
    "gemini": ["GEMINI_API_KEY", "GOOGLE_API_KEY"],
    "openai": ["OPENAI_API_KEY"],
    "fal": ["FAL_KEY"],
}

MODEL_SUFFIXES = {".safetensors", ".ckpt", ".gguf", ".pt", ".pth", ".bin", ".onnx"}


def _run(cmd: list[str], timeout: float = 8.0) -> str | None:
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return out.stdout.strip() if out.returncode == 0 else None


def gpus() -> list[dict]:
    """NVIDIA cards with their memory in MiB. Empty when nvidia-smi is missing."""
    if not shutil.which("nvidia-smi"):
        return []
    out = _run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"])
    cards = []
    for line in (out or "").splitlines():
        name, _, mem = line.rpartition(",")
        try:
            cards.append({"name": name.strip(), "vram_mib": int(mem.strip())})
        except ValueError:
            continue
    return cards


def ram_gib() -> float | None:
    try:
        if hasattr(os, "sysconf") and "SC_PHYS_PAGES" in os.sysconf_names:
            return round(os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") / 2**30, 1)
    except (ValueError, OSError):
        pass
    if platform.system() == "Windows":
        out = _run(["powershell", "-NoProfile", "-Command",
                    "(Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory"])
        try:
            return round(int(out or "") / 2**30, 1)
        except ValueError:
            return None
    return None


def tools(extra: dict[str, str] | None = None) -> dict[str, str | None]:
    found: dict[str, str | None] = {}
    for tool, names in TOOLS.items():
        found[tool] = next((p for p in (shutil.which(n) for n in names) if p), None)
    for tool, path in (extra or {}).items():
        found[tool] = path if Path(path).exists() else None
    return found


def keys(env: dict[str, str] | None = None, services: list[dict] | None = None) -> dict[str, bool]:
    """Which services have their key variable set. With setup answers, exactly the services the owner listed."""
    env = os.environ if env is None else env
    if services:
        return {s.get("name", "?"): bool(env.get(s["key_env"])) for s in services if s.get("key_env")}
    return {service: any(env.get(v) for v in names) for service, names in KEYS.items()}


def comfy(url: str, timeout: float = 3.0) -> dict:
    """Whether a ComfyUI server answers at url. Only loopback and private hosts make sense here."""
    try:
        with urllib.request.urlopen(url.rstrip("/") + "/system_stats", timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8"))
    except (urllib.error.URLError, OSError, ValueError):
        return {"url": url, "running": False}
    system = data.get("system", {}) if isinstance(data, dict) else {}
    return {"url": url, "running": True, "version": system.get("comfyui_version")}


def local_models(root: Path | None, limit: int = 200) -> dict[str, list[str]]:
    """Model files under a ComfyUI-style models folder, grouped by subfolder."""
    if root is None or not root.is_dir():
        return {}
    groups: dict[str, list[str]] = {}
    count = 0
    for f in sorted(root.rglob("*")):
        if f.is_file() and f.suffix.lower() in MODEL_SUFFIXES:
            rel = f.relative_to(root)
            groups.setdefault(rel.parts[0] if len(rel.parts) > 1 else ".", []).append(rel.name)
            count += 1
            if count >= limit:
                break
    return groups


def detect(comfy_url: str, models_dir: Path | None, extra_tools: dict[str, str] | None = None,
           services: list[dict] | None = None) -> dict:
    return {
        "os": f"{platform.system()} {platform.release()}",
        "python": platform.python_version(),
        "gpus": gpus(),
        "ram_gib": ram_gib(),
        "tools": tools(extra_tools),
        "comfyui": comfy(comfy_url),
        "local_models": local_models(models_dir),
        "api_keys_set": keys(services=services),
    }


def detected_block(report: dict) -> str:
    lines = [START, "", "## Detected on this machine", "",
             "Rewritten by `studio_setup.py --write`. Do not edit this block.", ""]
    cards = report["gpus"]
    gpu = ", ".join(f"{c['name']} ({round(c['vram_mib'] / 1024)} GB)" for c in cards) or "no NVIDIA GPU found"
    ram = f"{report['ram_gib']} GB" if report["ram_gib"] else "unknown"
    lines += [f"- System: {report['os']}, Python {report['python']}", f"- GPU: {gpu}", f"- RAM: {ram}", ""]
    lines += ["| Tool | Found |", "|---|---|"]
    lines += [f"| {tool} | {'yes' if path else 'no'} |" for tool, path in report["tools"].items()]
    c = report["comfyui"]
    lines += ["", f"- ComfyUI at {c['url']}: {'running' if c['running'] else 'not answering'}"]
    if report["local_models"]:
        lines += ["", "Local model files:", ""]
        lines += [f"- {group}: {', '.join(names)}" for group, names in report["local_models"].items()]
    set_keys = [s for s, ok in report["api_keys_set"].items() if ok]
    missing = [s for s, ok in report["api_keys_set"].items() if not ok]
    lines += ["", f"- API keys set in this shell: {', '.join(set_keys) or 'none'}"]
    if report.get("setup_done") and missing:
        lines += [f"- API keys missing for: {', '.join(missing)}"]
    lines += ["", END]
    return "\n".join(lines)


def default_file() -> Path:
    base = os.environ.get("APPDATA") if platform.system() == "Windows" else os.environ.get("XDG_CONFIG_HOME")
    return (Path(base) if base else Path.home() / ".config") / "gamedev" / "studio-resources.md"


def _strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for v in value.values():
            yield from _strings(v)
    elif isinstance(value, list):
        for v in value:
            yield from _strings(v)


def check_answers(answers: dict) -> None:
    """Refuse answers that carry a credential or a malformed variable name."""
    for service in answers.get("services", []):
        env = service.get("key_env", "")
        if env and not ENV_NAME.match(env):
            raise SystemExit(f"{service.get('name', '?')}: key_env must be the NAME of an environment variable "
                             f"such as MESHY_API_KEY, not {env[:12]!r}...")
    paths = {v for v in (answers.get("tools") or {}).values()} | {answers.get("models_dir", ""), answers.get("comfy_url", "")}
    for text in _strings(answers):
        if text not in paths and SECRET_SHAPES.search(text):
            raise SystemExit("The answers look like they contain a key or token. Record only the name of the "
                             "environment variable; the owner sets its value in their own shell.")


def _cell(text) -> str:
    return str(text or "").replace("|", "/").replace("\n", " ").strip()


def setup_block(answers: dict) -> str:
    lines = [SETUP_START, "", "## Paid services", ""]
    services = answers.get("services", [])
    if services:
        lines += ["| Service | Used for | Key variable | Before spending |", "|---|---|---|---|"]
        for s in services:
            lines.append(f"| {_cell(s.get('name'))} | {_cell(s.get('use'))} | {_cell(s.get('key_env')) or 'none'} | "
                         f"{'ask first' if s.get('ask_before_spending', True) else 'go ahead'} |")
    else:
        lines.append("None.")
    lines += ["", "## Which tool for which asset", ""]
    routes = answers.get("routes", [])
    if routes:
        lines += ["| Asset | First choice | Fallback |", "|---|---|---|"]
        lines += [f"| {_cell(r.get('asset'))} | {_cell(r.get('first'))} | {_cell(r.get('fallback')) or 'ask'} |" for r in routes]
    else:
        lines.append("Not decided. Propose a route for each asset and say why.")
    lines += ["", "## Local models", ""]
    models = answers.get("local_models", [])
    lines += [f"- **{_cell(m.get('name'))}**: {_cell(m.get('use'))}"
              + (f" (runs in {_cell(m['runs_in'])})" if m.get("runs_in") else "") for m in models] or ["None recorded."]
    engines = answers.get("engines", [])
    if engines:
        lines += ["", "## Engines", "", ", ".join(_cell(e) for e in engines)]
    lines += ["", "## Rules", ""]
    lines += [f"- {_cell(r)}" for r in answers.get("rules", [])] or ["- Tell the owner the cost and wait for a yes before any paid call."]
    lines += ["", SETUP_END]
    return "\n".join(lines)


def _swap(text: str, start: str, end: str, block: str, before_marker: str | None = None) -> str:
    """Replace the block between two markers, or insert it (before another marker when given, else at the end)."""
    if start in text and end in text:
        head, rest = text.split(start, 1)
        return head + block + rest.split(end, 1)[1]
    if before_marker and before_marker in text:
        head, rest = text.split(before_marker, 1)
        return head.rstrip("\n") + "\n\n" + block + "\n\n" + before_marker + rest
    return text.rstrip("\n") + "\n\n" + block + "\n"


def write(report: dict, target: Path, template: Path, answers: dict | None = None) -> str:
    """Create the file, or replace only its generated blocks. Free notes are never touched."""
    target.parent.mkdir(parents=True, exist_ok=True)
    existed = target.is_file()
    text = target.read_text(encoding="utf-8") if existed else (
        template.read_text(encoding="utf-8") if template.is_file() else "# Studio resources\n")
    if answers is not None:
        text = _swap(text, SETUP_START, SETUP_END, setup_block(answers), before_marker=START)
    text = _swap(text, START, END, detected_block(report))
    target.write_text(text.rstrip("\n") + "\n", encoding="utf-8")
    return "updated" if existed else "created"


def answers_file(target: Path) -> Path:
    return target.with_suffix(".json")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    p.add_argument("--comfy-url", help="local ComfyUI address (default: the saved one, or http://127.0.0.1:8188)")
    p.add_argument("--models-dir", type=Path, help="ComfyUI models folder to list")
    p.add_argument("--tool", action="append", default=[], metavar="NAME=PATH",
                   help="a tool that is not on PATH, for example blender=C:/Blender/blender.exe")
    p.add_argument("--setup", type=Path, metavar="ANSWERS.json", help="the owner's answers from the setup interview")
    p.add_argument("--write", action="store_true", help="write or refresh the resources file")
    p.add_argument("--file", type=Path, help="resources file (default: the per-user one)")
    a = p.parse_args(argv)
    target = a.file or default_file()
    saved = answers_file(target)
    answers = None
    if a.setup:
        answers = json.loads(a.setup.read_text(encoding="utf-8"))
        check_answers(answers)
    known = answers if answers is not None else (
        json.loads(saved.read_text(encoding="utf-8")) if saved.is_file() else {})
    extra = {**(known.get("tools") or {}), **dict(t.split("=", 1) for t in a.tool if "=" in t)}
    models_dir = a.models_dir or (Path(known["models_dir"]) if known.get("models_dir") else None)
    report = detect(a.comfy_url or known.get("comfy_url") or "http://127.0.0.1:8188", models_dir, extra,
                    known.get("services"))
    report["setup_done"] = bool(known) or (target.is_file() and SETUP_START in target.read_text(encoding="utf-8"))
    if a.write:
        template = Path(__file__).resolve().parent.parent / "assets" / "studio-resources.template.md"
        report["file"] = str(target)
        report["file_state"] = write(report, target, template, answers)
        if answers is not None:
            saved.write_text(json.dumps(answers, indent=2) + "\n", encoding="utf-8")
            report["answers_saved"] = str(saved)
            report["setup_done"] = True
    elif a.setup:
        raise SystemExit("--setup needs --write")
    json.dump(report, sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
