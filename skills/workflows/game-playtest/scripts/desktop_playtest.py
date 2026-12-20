#!/usr/bin/env python3
"""Play any desktop game build from the outside: start it, press keys, take screenshots, read its log.

    python desktop_playtest.py --seconds 8 -- path/to/Game.exe -windowed
    python desktop_playtest.py --scenario steps.json --log-file path/to/Game.log -- path/to/Game.exe

For engines without a scripted hook (Unity, Unreal, Bevy, custom). It cannot see inside the game:
it proves the build starts, stays up, reacts on screen and logs no errors. Screenshots are of
the whole monitor (or --region), so run the game windowed and in front, and do not use the
computer during the run: the keys go to whichever window has focus.

Scenario steps (JSON, {"steps": [...]}):
    {"wait": 1.5}                      {"key": "space", "hold": 0.1}       {"text": "hello"}
    {"click": [640, 360]}              {"move": [400, 300]}                {"screenshot": "menu"}
    {"expect_running": true}           {"expect_changed": "menu"}  (screen differs from that screenshot)

Needs mss and pynput (see requirements.txt).
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

DEFAULT_ERRORS = r"(?i)\b(error|exception|assert(ion)? failed|fatal|crash|segfault|access violation)\b"


def load_scenario(path: Path | None, seconds: float) -> list[dict]:
    if path:
        return list(json.loads(path.read_text(encoding="utf-8")).get("steps", []))
    steps: list[dict] = []
    for i in range(max(1, int(seconds))):
        steps += [{"wait": 1.0}, {"screenshot": f"t{i + 1:02d}"}]
    return steps + [{"expect_running": True}]


def scan_log(text: str, pattern: str, ignore: str | None = None, limit: int = 40) -> list[str]:
    rx = re.compile(pattern)
    skip = re.compile(ignore) if ignore else None
    hits = [line.strip() for line in text.splitlines() if rx.search(line) and not (skip and skip.search(line))]
    return list(dict.fromkeys(hits))[:limit]


def _key(name: str):
    """A pynput key from a name such as "space", "enter", "f5" or a single character."""
    from pynput.keyboard import Key
    aliases = {"return": "enter", "escape": "esc", "control": "ctrl", "del": "delete"}
    name = aliases.get(name.lower(), name.lower()) if len(name) > 1 else name
    if len(name) == 1:
        return name
    if not hasattr(Key, name):
        raise ValueError(f"unknown key {name!r}")
    return getattr(Key, name)


class Screen:
    """Screenshots of one monitor or a region of it, and a cheap way to tell two apart."""

    def __init__(self, monitor: int, region: list[int] | None):
        import mss
        self.sct = mss.MSS() if hasattr(mss, "MSS") else mss.mss()
        mon = self.sct.monitors[monitor]
        self.box = ({"left": mon["left"] + region[0], "top": mon["top"] + region[1],
                     "width": region[2], "height": region[3]} if region else mon)
        self.origin = (mon["left"], mon["top"])
        self.seen: dict[str, bytes] = {}

    def grab(self, path: Path, name: str) -> None:
        import mss.tools
        shot = self.sct.grab(self.box)
        mss.tools.to_png(shot.rgb, shot.size, output=str(path))
        self.seen[name] = bytes(shot.rgb)

    def changed_since(self, name: str, tolerance: float = 0.002) -> bool:
        before = self.seen[name]
        now = bytes(self.sct.grab(self.box).rgb)
        if len(now) != len(before):
            return True
        step = max(1, len(now) // 20000)          # sample: enough to notice a moving game
        diff = sum(1 for i in range(0, len(now), step) if abs(now[i] - before[i]) > 12)
        return diff / (len(now) / step) > tolerance


def play(cmd: list[str], steps: list[dict], out: Path, monitor: int = 1, region: list[int] | None = None,
         startup: float = 3.0, cwd: Path | None = None) -> dict:
    from pynput.keyboard import Controller as Keyboard
    from pynput.mouse import Button, Controller as Mouse
    out.mkdir(parents=True, exist_ok=True)
    stdout = open(out / "game.stdout.log", "w", encoding="utf-8", errors="replace")
    proc = subprocess.Popen(cmd, stdout=stdout, stderr=subprocess.STDOUT, cwd=cwd)
    screen, keyboard, mouse = Screen(monitor, region), Keyboard(), Mouse()
    done, failures, shots = [], [], []
    try:
        time.sleep(startup)
        for step in steps:
            if proc.poll() is not None:
                failures.append({"step": step, "msg": f"the game exited with code {proc.returncode} before this step"})
                break
            ok, msg = True, ""
            try:
                if "wait" in step:
                    time.sleep(float(step["wait"]))
                elif "key" in step:
                    key = _key(str(step["key"]))
                    keyboard.press(key)
                    time.sleep(float(step.get("hold", 0.1)))
                    keyboard.release(key)
                elif "text" in step:
                    keyboard.type(str(step["text"]))
                elif "click" in step or "move" in step:
                    x, y = step.get("click") or step["move"]
                    mouse.position = (screen.origin[0] + int(x), screen.origin[1] + int(y))
                    if "click" in step:
                        time.sleep(0.05)
                        mouse.click(Button.right if step.get("button") == "right" else Button.left)
                elif "screenshot" in step:
                    name = str(step["screenshot"])
                    path = out / f"{len(shots):02d}_{name}.png"
                    screen.grab(path, name)
                    shots.append(str(path))
                    msg = str(path)
                elif "expect_changed" in step:
                    ref = str(step["expect_changed"])
                    if ref not in screen.seen:
                        ok, msg = False, f"no earlier screenshot named {ref!r}"
                    elif not screen.changed_since(ref):
                        ok, msg = False, f"the screen looks the same as at {ref!r}"
                elif "expect_running" in step:
                    ok = proc.poll() is None
                    msg = "" if ok else f"the game exited with code {proc.returncode}"
                else:
                    ok, msg = False, "unknown step"
            except (ValueError, KeyError) as e:
                ok, msg = False, str(e)
            done.append({"step": step, "ok": ok, "msg": msg})
            if not ok:
                failures.append({"step": step, "msg": msg})
        running = proc.poll() is None
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
        stdout.close()
    return {"steps": done, "failures": failures, "screenshots": shots, "still_running_at_end": running,
            "exit_code": None if running else proc.returncode, "stdout_log": str(out / "game.stdout.log")}


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--" not in argv:
        raise SystemExit("Put the game command after `--`, for example: desktop_playtest.py --seconds 5 -- Game.exe")
    split = argv.index("--")
    game = argv[split + 1:]
    p = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    p.add_argument("--scenario", type=Path, help="JSON file with a \"steps\" list")
    p.add_argument("--seconds", type=float, default=5, help="length of the smoke run when there is no scenario")
    p.add_argument("--out", type=Path, default=Path("playtest/latest"))
    p.add_argument("--startup", type=float, default=3.0, help="seconds to wait for the window before the first step")
    p.add_argument("--monitor", type=int, default=1, help="monitor number, 1 is the primary")
    p.add_argument("--region", nargs=4, type=int, metavar=("X", "Y", "W", "H"), help="part of the monitor to capture")
    p.add_argument("--log-file", type=Path, help="the game's own log, scanned for errors after the run")
    p.add_argument("--error-pattern", default=DEFAULT_ERRORS, help="regular expression that marks an error line")
    p.add_argument("--ignore-pattern", help="regular expression for error lines that are known noise")
    p.add_argument("--cwd", type=Path, help="working directory for the game")
    a = p.parse_args(argv[:split])
    if not game:
        raise SystemExit("No game command after `--`")
    out = a.out.resolve()
    result = play(game, load_scenario(a.scenario, a.seconds), out, a.monitor, a.region, a.startup, a.cwd)
    logs = Path(result["stdout_log"]).read_text(encoding="utf-8", errors="replace")
    if a.log_file and a.log_file.is_file():
        logs += "\n" + a.log_file.read_text(encoding="utf-8", errors="replace")
    result["log_errors"] = scan_log(logs, a.error_pattern, a.ignore_pattern)
    result["ok"] = not result["failures"] and not result["log_errors"]
    (out / "report.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    json.dump(result, sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
