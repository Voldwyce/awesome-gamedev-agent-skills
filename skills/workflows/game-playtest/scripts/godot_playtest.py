#!/usr/bin/env python3
"""Play a Godot 4 project through scripted steps and report what happened.

    python godot_playtest.py path/to/project --seconds 5
    python godot_playtest.py path/to/project --scenario steps.json --out playtest/run1
    python godot_playtest.py path/to/project --uninstall

Copies a small autoload into the project (addons/game_playtest), registers it in project.godot,
starts the game with a scenario and collects screenshots, failed steps, engine errors and frame
timings into JSON. The autoload does nothing unless the game is started with --playtest=...,
and --uninstall removes it again.

Godot is found from --godot, the GODOT environment variable or PATH. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent / "godot"
ADDON = "addons/game_playtest"
NAME = "GamePlaytest"
AUTOLOAD = f'{NAME}="*res://{ADDON}/game_playtest.gd"'
ERROR_RE = re.compile(r"^(?:USER )?(?:SCRIPT )?(ERROR|WARNING):\s*(.*)$")
# Driver and dummy-renderer noise that says nothing about the game.
NOISE_RE = re.compile(r"\(drivers/(vulkan|alsa|pulseaudio|wasapi|xaudio2|coreaudio|d3d12)/|servers/rendering/dummy/"
                      r"|RendererDummy")


def find_godot(explicit: str | None) -> str:
    exe = explicit or os.environ.get("GODOT") or next(
        (p for p in (shutil.which(n) for n in ("godot", "godot4", "Godot")) if p), None)
    if not exe or not (shutil.which(exe) or Path(exe).is_file()):
        raise SystemExit("Godot not found. Put it on PATH, set GODOT, or pass --godot <path>.")
    return exe


def install(project: Path) -> bool:
    """Copy the autoload and register it. Returns True when project.godot changed."""
    project_file = project / "project.godot"
    if not project_file.is_file():
        raise SystemExit(f"{project} is not a Godot project (no project.godot)")
    dest = project / ADDON
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copy2(HERE / "game_playtest.gd", dest / "game_playtest.gd")
    text = project_file.read_text(encoding="utf-8")
    if f"{NAME}=" in text:
        return False
    if re.search(r"^\[autoload\]\s*$", text, re.M):
        text = re.sub(r"^(\[autoload\]\s*\n)", lambda m: m.group(1) + "\n" + AUTOLOAD + "\n", text, count=1, flags=re.M)
    else:
        text = text.rstrip("\n") + "\n\n[autoload]\n\n" + AUTOLOAD + "\n"
    project_file.write_text(text, encoding="utf-8")
    return True


def uninstall(project: Path) -> bool:
    project_file = project / "project.godot"
    text = project_file.read_text(encoding="utf-8") if project_file.is_file() else ""
    new = re.sub(rf"^{NAME}=.*\n\n?", "", text, flags=re.M)
    if new != text:
        project_file.write_text(new, encoding="utf-8")
    shutil.rmtree(project / ADDON, ignore_errors=True)
    return new != text


def load_scenario(path: Path | None, scene: str | None, seconds: float) -> dict:
    """A JSON file with "steps", or a smoke run: start, wait and take a screenshot every second."""
    if path:
        data = json.loads(path.read_text(encoding="utf-8"))
        steps = list(data.get("steps", []))
    else:
        data, steps = {}, []
        for i in range(max(1, int(seconds))):
            steps += [{"wait": 1.0}, {"screenshot": f"t{i + 1:02d}"}]
    if scene:
        steps = [{"scene": scene}] + steps
    return {**{k: v for k, v in data.items() if k != "steps"}, "steps": steps}


def parse_log(text: str) -> dict:
    errors, warnings = [], []
    lines = text.splitlines()
    for i, line in enumerate(lines):
        m = ERROR_RE.match(line.strip())
        if not m:
            continue
        where = lines[i + 1].strip() if i + 1 < len(lines) and lines[i + 1].strip().startswith("at:") else ""
        item = (m.group(2) + (" " + where if where else "")).strip()
        (errors if m.group(1) == "ERROR" and not NOISE_RE.search(item) else warnings).append(item)
    return {"errors": list(dict.fromkeys(errors))[:50], "warnings": list(dict.fromkeys(warnings))[:50]}


def over_budget(perf: dict, budget: dict) -> list[str]:
    """Compare measured frame timings with the scenario's optional "budget" (fps_min, hitches_max)."""
    out = []
    if "fps_min" in budget and perf.get("fps_min") is not None and perf["fps_min"] < budget["fps_min"]:
        out.append(f"lowest FPS in a second was {perf['fps_min']}, budget is {budget['fps_min']}")
    if "hitches_max" in budget and perf.get("hitches", 0) > budget["hitches_max"]:
        out.append(f"{perf['hitches']} hitches over 33 ms, budget is {budget['hitches_max']}")
    return out


def needs_import(project: Path) -> bool:
    return not (project / ".godot" / "imported").is_dir()


def run(exe: str, project: Path, scenario: dict, out: Path, resolution: str = "1280x720",
        timeout: float = 300, headless: bool = False, extra: list[str] | None = None) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    changed = install(project)
    imported = False
    if needs_import(project):   # first run: let Godot import the assets, or scenes fail to load
        subprocess.run([exe, "--headless", "--path", str(project), "--import"], capture_output=True, timeout=600)
        imported = True
    scenario = {**scenario, "out_dir": str(out.resolve())}
    scenario_file = out / "scenario.json"
    scenario_file.write_text(json.dumps(scenario, indent=2), encoding="utf-8")
    cmd = [exe, "--path", str(project), "--resolution", resolution]
    if headless:
        cmd.append("--headless")
    cmd += (extra or []) + ["--", f"--playtest={scenario_file.resolve()}"]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, errors="replace")
        log, code, timed_out = p.stdout + "\n" + p.stderr, p.returncode, False
    except subprocess.TimeoutExpired as e:
        dec = lambda b: b.decode(errors="replace") if isinstance(b, bytes) else (b or "")  # noqa: E731
        log, code, timed_out = dec(e.stdout) + "\n" + dec(e.stderr), -1, True
    (out / "godot.log").write_text(log, encoding="utf-8")
    report_file = out / "report.json"
    report = json.loads(report_file.read_text(encoding="utf-8")) if report_file.is_file() else {}
    parsed = parse_log(log)
    perf = report.get("performance", {})
    failures = list(report.get("failures", []))
    failures += [{"msg": m, "budget": True} for m in over_budget(perf, scenario.get("budget", {}))]
    if not report_file.is_file() and not timed_out:
        tail = " | ".join(line for line in log.strip().splitlines()[-3:])
        failures.insert(0, {"msg": "Godot exited before running the scenario: " + tail})
    return {"ok": code == 0 and not parsed["errors"] and not failures and not timed_out,
            "exit_code": code, "timed_out": timed_out, "failures": failures,
            "engine_errors": parsed["errors"], "engine_warnings": parsed["warnings"],
            "performance": {k: v for k, v in perf.items() if k != "hitch_list"},
            "first_hitches": perf.get("hitch_list", [])[:10], "sounds": report.get("sounds", [])[:40],
            "screenshots": report.get("screenshots", []), "steps": report.get("steps", []),
            "log": str(out / "godot.log"), "autoload_added": changed, "imported_first": imported,
            "command": cmd}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    p.add_argument("project", type=Path, help="folder with project.godot")
    p.add_argument("--scenario", type=Path, help="JSON file with a \"steps\" list")
    p.add_argument("--scene", help="res:// scene to open first")
    p.add_argument("--seconds", type=float, default=5, help="length of the smoke run when there is no scenario")
    p.add_argument("--out", type=Path, help="where screenshots and the report go (default: <project>/playtest/latest)")
    p.add_argument("--resolution", default="1280x720")
    p.add_argument("--timeout", type=float, default=300)
    p.add_argument("--headless", action="store_true", help="no window: logic and errors only, screenshots are blank")
    p.add_argument("--godot", help="path to the Godot executable")
    p.add_argument("--godot-arg", action="append", default=[], help="extra engine argument, repeatable")
    p.add_argument("--uninstall", action="store_true", help="remove the playtest autoload from the project")
    a = p.parse_args(argv)
    project = a.project.resolve()
    if a.uninstall:
        result = {"removed": uninstall(project)}
    else:
        scenario = load_scenario(a.scenario, a.scene, a.seconds)
        out = (a.out or project / "playtest" / "latest").resolve()
        result = run(find_godot(a.godot), project, scenario, out, a.resolution, a.timeout, a.headless, a.godot_arg)
    json.dump(result, sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0 if result.get("ok", True) else 1


if __name__ == "__main__":
    raise SystemExit(main())
