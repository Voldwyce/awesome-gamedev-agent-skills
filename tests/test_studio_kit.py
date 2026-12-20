"""Tests for the studio-kit helpers: resources, style references, asset search, 3D processing,
Godot and desktop playtest runners, and the release check."""

from __future__ import annotations

import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DISC = ROOT / "skills" / "disciplines"
WORK = ROOT / "skills" / "workflows"

try:
    import numpy  # noqa: F401
    from PIL import Image, ImageDraw

    IMAGING = True
except ModuleNotFoundError:  # pragma: no cover - machines without the optional packages
    Image = ImageDraw = None
    IMAGING = False


def load(path: Path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[path.stem] = module
    spec.loader.exec_module(module)
    return module


def run_main(module, argv: list[str]) -> tuple[int, dict]:
    out = io.StringIO()
    with redirect_stdout(out):
        code = module.main(argv)
    return code, json.loads(out.getvalue())


class TempDirCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)


class StudioSetupTests(TempDirCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.mod = load(WORK / "studio-setup" / "scripts" / "studio_setup.py")
        cls.example = WORK / "studio-setup" / "assets" / "answers.example.json"

    def _write(self, *extra: str) -> tuple[Path, dict]:
        target = self.tmp / "studio-resources.md"
        code, report = run_main(self.mod, ["--write", "--file", str(target), "--comfy-url", "http://127.0.0.1:9", *extra])
        self.assertEqual(code, 0)
        return target, report

    def test_keys_report_presence_only(self) -> None:
        found = self.mod.keys({"MESHY_API_KEY": "secret-value", "ELEVEN_API_KEY": "x"})
        self.assertTrue(found["meshy"] and found["elevenlabs"])
        self.assertFalse(found["pixellab"])
        self.assertNotIn("secret-value", json.dumps(found))
        listed = self.mod.keys({"MY_KEY": "v"}, [{"name": "A", "key_env": "MY_KEY"}, {"name": "B", "key_env": "OTHER"},
                                                 {"name": "C"}])
        self.assertEqual(listed, {"A": True, "B": False})

    def test_detection_alone_writes_nothing(self) -> None:
        target = self.tmp / "studio-resources.md"
        code, report = run_main(self.mod, ["--file", str(target), "--comfy-url", "http://127.0.0.1:9"])
        self.assertEqual(code, 0)
        self.assertFalse(report["setup_done"])
        self.assertFalse(target.exists())

    def test_setup_records_answers_and_refresh_keeps_everything(self) -> None:
        target, report = self._write("--setup", str(self.example))
        self.assertEqual(report["file_state"], "created")
        self.assertTrue(report["setup_done"])
        text = target.read_text(encoding="utf-8")
        for part in ("## Paid services", "| Meshy |", "MESHY_API_KEY", "## Which tool for which asset",
                     "| Music | ACE-Step 1.5 (local) |", "## Local models", "Godot 4, Unreal 5", "## Rules"):
            self.assertIn(part, text)
        self.assertLess(text.index(self.mod.SETUP_START), text.index(self.mod.START))
        self.assertTrue(target.with_suffix(".json").is_file())
        target.write_text(text.replace("## Notes\n", "## Notes\n\n- my own note\n"), encoding="utf-8")
        _, report = self._write()                       # refresh without answers
        self.assertEqual(report["file_state"], "updated")
        self.assertEqual(set(report["api_keys_set"]), {"Meshy", "PixelLab", "ElevenLabs"})
        self.assertIn("blender", report["tools"])
        text = target.read_text(encoding="utf-8")
        self.assertIn("- my own note", text)
        self.assertIn("| Meshy |", text)
        self.assertEqual(text.count(self.mod.SETUP_START), 1)
        self.assertEqual(text.count(self.mod.START), 1)

    def test_changed_answers_replace_the_setup_block(self) -> None:
        target, _ = self._write("--setup", str(self.example))
        changed = self.tmp / "answers.json"
        changed.write_text(json.dumps({"services": [{"name": "Only One", "use": "music", "key_env": "ONE_KEY",
                                                     "ask_before_spending": False}]}), encoding="utf-8")
        self._write("--setup", str(changed))
        text = target.read_text(encoding="utf-8")
        self.assertIn("| Only One | music | ONE_KEY | go ahead |", text)
        self.assertNotIn("| Meshy |", text)
        self.assertIn("API keys missing for: Only One", text)

    def test_credentials_are_refused(self) -> None:
        for bad in ({"services": [{"name": "X", "key_env": "sk-abcdefghijklmnopqrstuvwx"}]},
                    {"rules": ["my key is sk-abcdefghijklmnopqrstuvwx"]},
                    {"services": [{"name": "X", "use": "0123456789abcdef0123456789abcdef"}]}):
            path = self.tmp / "bad.json"
            path.write_text(json.dumps(bad), encoding="utf-8")
            with self.assertRaises(SystemExit):
                self.mod.main(["--setup", str(path), "--write", "--file", str(self.tmp / "x.md")])
            self.assertFalse((self.tmp / "x.md").exists())

    def test_setup_needs_write(self) -> None:
        with self.assertRaises(SystemExit):
            self.mod.main(["--setup", str(self.example), "--file", str(self.tmp / "x.md"), "--comfy-url", "http://127.0.0.1:9"])

    def test_local_models_are_grouped_by_folder(self) -> None:
        (self.tmp / "checkpoints").mkdir()
        (self.tmp / "checkpoints" / "a.safetensors").write_bytes(b"0")
        (self.tmp / "checkpoints" / "notes.txt").write_text("x", encoding="utf-8")
        self.assertEqual(self.mod.local_models(self.tmp), {"checkpoints": ["a.safetensors"]})
        self.assertEqual(self.mod.local_models(self.tmp / "missing"), {})

    def test_unreachable_comfy_is_not_running(self) -> None:
        self.assertFalse(self.mod.comfy("http://127.0.0.1:9", timeout=0.5)["running"])


FOREST, OCHRE, NIGHT = (52, 92, 60), (196, 150, 70), (24, 28, 44)


@unittest.skipUnless(IMAGING, "Pillow and numpy are not installed")
class StyleReferencesTests(TempDirCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.mod = load(DISC / "style-from-references" / "scripts" / "style_refs.py")

    def _image(self, path: Path, colors, stripes: bool = False) -> None:
        im = Image.new("RGB", (320, 200), colors[0])
        draw = ImageDraw.Draw(im)
        for i, c in enumerate(colors[1:]):
            draw.rectangle((40 + i * 100, 40, 120 + i * 100, 160), fill=c)
        if stripes:
            for x in range(0, 320, 8):
                draw.line((x, 0, x, 200), fill=colors[-1])
        im.save(path)

    def _build(self) -> dict:
        refs = self.tmp / "references"
        refs.mkdir(exist_ok=True)
        self._image(refs / "forest.png", [FOREST, OCHRE, NIGHT])
        self._image(refs / "night.jpg", [NIGHT, FOREST, OCHRE])
        _, result = run_main(self.mod, ["build", str(refs), "--out", str(self.tmp / "art"), "--colors", "6"])
        return result

    def test_build_writes_board_palette_and_file(self) -> None:
        result = self._build()
        self.assertEqual(result["state"], "created")
        self.assertTrue(Path(result["board"]).is_file())
        text = Path(result["style"]).read_text(encoding="utf-8")
        for part in ("**forest.png**", "**night.jpg**", "## Avoid", "## For prompts", "Shared palette"):
            self.assertIn(part, text)
        palette = [tuple(int(h[i:i + 2], 16) for i in (1, 3, 5)) for h in result["palette"]]
        for wanted in (FOREST, OCHRE, NIGHT):
            nearest = min(sum((a - b) ** 2 for a, b in zip(wanted, p)) ** 0.5 for p in palette)
            self.assertLess(nearest, 20, wanted)

    def test_rebuild_keeps_owner_notes_and_skips_the_board(self) -> None:
        result = self._build()
        md = Path(result["style"])
        md.write_text(md.read_text(encoding="utf-8").replace("## In one sentence\n\n…", "## In one sentence\n\ndamp forest at night"),
                      encoding="utf-8")
        result = self._build()
        self.assertEqual(result["state"], "measurements refreshed")
        text = md.read_text(encoding="utf-8")
        self.assertIn("damp forest at night", text)
        self.assertEqual(text.count(self.mod.START), 1)
        self.assertNotIn("reference-board.png**", text)

    def test_compare_passes_matching_and_flags_off_style(self) -> None:
        data = self._build()["data"]
        good = self.tmp / "good.png"
        self._image(good, [FOREST, NIGHT, OCHRE])
        _, result = run_main(self.mod, ["compare", data, str(good)])
        self.assertTrue(result["fits"])
        bad = self.tmp / "bad.png"
        self._image(bad, [(255, 0, 200), (0, 255, 255), (255, 255, 0)], stripes=True)
        _, result = run_main(self.mod, ["compare", data, str(bad)])
        self.assertFalse(result["fits"])
        self.assertLess(result["in_palette"], 0.2)

    def test_compare_counts_only_visible_pixels(self) -> None:
        data = self._build()["data"]
        sprite = Image.new("RGBA", (64, 64), (255, 0, 255, 0))
        ImageDraw.Draw(sprite).rectangle((16, 16, 48, 48), fill=(*OCHRE, 255))
        sprite.save(self.tmp / "sprite.png")
        _, result = run_main(self.mod, ["compare", data, str(self.tmp / "sprite.png")])
        self.assertEqual(result["in_palette"], 1.0)

    def test_errors_are_plain(self) -> None:
        (self.tmp / "empty").mkdir()
        with self.assertRaises(SystemExit) as ctx:
            self.mod.main(["build", str(self.tmp / "empty")])
        self.assertIn("No images", str(ctx.exception))
        with self.assertRaises(SystemExit) as ctx:
            self.mod.main(["compare", str(self.tmp / "none.json"), str(self.tmp / "x.png")])
        self.assertIn("build", str(ctx.exception))


class AssetLibrarySearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.mod = load(DISC / "asset-library-search" / "scripts" / "find_assets.py")

    def test_licence_classes(self) -> None:
        cases = {"CC0": (True, False), "Creative Commons 0": (True, False), "CC-BY-4.0": (True, True),
                 "Attribution": (True, True), "CC BY-NC 4.0": (False, True), "Attribution NonCommercial": (False, True),
                 "CC-BY-SA": (False, True), "CC BY-ND": (False, True), "something odd": (False, True), "": (False, True)}
        for label, (sellable, credit) in cases.items():
            info = self.mod.licence_class(label)
            self.assertEqual((info["sellable"], info["credit"]), (sellable, credit), label)

    def _fake(self, url, headers=None, timeout=60):
        if "polyhaven" in url:
            return {"crate_01": {"name": "Wooden Crate", "tags": ["crate", "wood"], "categories": [],
                                 "download_count": 5, "authors": {"Ann": "All"}},
                    "rock_02": {"name": "Rock", "tags": [], "categories": []}}
        if "ambientcg" in url:
            return {"foundAssets": [{"assetId": "Crate001", "displayName": "Crate 001"}]}
        if "sketchfab" in url:
            label = "CC Attribution" if "license=by" in url else "CC0 Public Domain"
            return {"results": [{"uid": "u1", "name": "Crate", "license": {"label": label},
                                 "user": {"username": "bob"}, "likeCount": 3, "faceCount": 900},
                                {"uid": "u2", "name": "Other", "license": {"label": "CC Attribution-NonCommercial"}}]}
        raise self.mod.SourceError("unreachable")

    def test_search_merges_sources_and_reports_skipped(self) -> None:
        old = os.environ.pop("POLYPIZZA_API_KEY", None)
        try:
            result = self.mod.search("wooden crate", "model", get=self._fake)
        finally:
            if old is not None:
                os.environ["POLYPIZZA_API_KEY"] = old
        self.assertEqual([(r["source"], r["licence"]) for r in result["results"]],
                         [("polyhaven", "CC0"), ("ambientcg", "CC0"), ("sketchfab", "CC0"), ("sketchfab", "CC-BY")])
        self.assertIn("POLYPIZZA_API_KEY", result["skipped"]["polypizza"])
        self.assertTrue(all(r["sellable"] for r in result["results"]))

    def test_cc0_only_drops_attribution_results(self) -> None:
        result = self.mod.search("crate", "model", ["sketchfab"], cc0_only=True, get=self._fake)
        self.assertEqual([r["licence"] for r in result["results"]], ["CC0"])
        self.assertEqual(result["dropped_for_licence"], 1)

    def test_sources_are_limited_to_the_kind(self) -> None:
        result = self.mod.search("rain", "sound", ["polyhaven"], get=self._fake)
        self.assertEqual(result["results"], [])
        self.assertEqual(result["skipped"], {})

    def test_credit_line_and_manifest_block(self) -> None:
        out = self.mod.credit_line("Crate", "bob", "CC Attribution", "https://example.test/crate", "sketchfab")
        self.assertEqual(out["credit"], '"Crate" by bob (sketchfab), CC-BY, https://example.test/crate')
        self.assertTrue(out["must_credit"] and out["sellable"])
        self.assertEqual(out["manifest"]["kind"], "licensed")
        self.assertEqual(self.mod.credit_line("Rock", "", "CC0", "https://example.test/r")["manifest"]["attribution"], "")


class Process3DArgumentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.mod = load(DISC / "process-3d-assets" / "scripts" / "asset3d.py")

    def _args(self, *argv: str) -> dict:
        return self.mod.process_args(self.mod.build_parser().parse_args(["process", "in.glb", "--out", "out/a.glb", *argv]))

    def test_nothing_is_reduced_by_default(self) -> None:
        args = self._args()
        self.assertEqual(args["retopo"], "none")
        self.assertNotIn("tris", args)
        self.assertNotIn("height", args)
        self.assertEqual((args["collision"], args["origin"], args["name"]), ("none", "base", "a"))

    def test_retopology_needs_an_explicit_triangle_count(self) -> None:
        with self.assertRaises(SystemExit) as ctx:
            self._args("--retopo", "decimate")
        self.assertIn("--tris", str(ctx.exception))
        with self.assertRaises(SystemExit):
            self._args("--tris", "500")
        self.assertEqual(self._args("--retopo", "decimate", "--tris", "500")["tris"], 500)

    def test_part_names_keep_parts(self) -> None:
        args = self._args("--part-names", "body", "wheel_1")
        self.assertTrue(args["keep_parts"])
        self.assertEqual(args["part_names"], ["body", "wheel_1"])

    def test_missing_input_is_reported(self) -> None:
        with self.assertRaises(SystemExit) as ctx:
            self.mod.main(["qa", "does-not-exist.glb"])
        self.assertIn("does not exist", str(ctx.exception))


BLENDER = importlib.util.find_spec("bpy") is not None or shutil.which("blender") or os.environ.get("BLENDER")


@unittest.skipUnless(BLENDER, "Blender (or the bpy module) is not available")
class Process3DBlenderTests(TempDirCase):
    """Runs the real Blender scripts on a generated sphere."""

    script = DISC / "process-3d-assets" / "scripts" / "asset3d.py"

    def _run(self, *argv: str) -> dict:
        p = subprocess.run([sys.executable, str(self.script), *argv], capture_output=True, text=True, timeout=900)
        self.assertEqual(p.returncode, 0, p.stdout[-800:] + p.stderr[-800:])
        return json.loads(p.stdout)

    def _sphere(self) -> Path:
        raw = self.tmp / "raw.glb"
        maker = self.tmp / "make.py"
        maker.write_text(
            "import bpy\n"
            "bpy.ops.wm.read_factory_settings(use_empty=True)\n"
            "bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5, radius=1.0)\n"
            "bpy.context.object.data.materials.append(bpy.data.materials.new('paint'))\n"
            f"bpy.ops.export_scene.gltf(filepath={str(raw)!r}, export_format='GLB')\n", encoding="utf-8")
        cmd = ([sys.executable, str(maker)] if importlib.util.find_spec("bpy") is not None
               else [os.environ.get("BLENDER") or shutil.which("blender"), "-b", "--python", str(maker)])
        subprocess.run(cmd, capture_output=True, timeout=300, check=True)
        return raw

    def test_process_qa_and_convert(self) -> None:
        raw = self._sphere()
        kept = self._run("process", str(raw), "--out", str(self.tmp / "a" / "ball.glb"), "--height", "0.5",
                         "--collision", "convex", "--no-previews")
        self.assertEqual(kept["retopo"], "none")
        self.assertEqual(kept["result"]["tris"], kept["input"]["tris"])
        self.assertAlmostEqual(kept["result"]["dims_m"][2], 0.5, places=2)
        reduced = self._run("process", str(raw), "--out", str(self.tmp / "b" / "ball.glb"), "--retopo", "decimate",
                            "--tris", "400", "--no-previews")
        self.assertLessEqual(reduced["result"]["tris"], 420)
        qa = self._run("qa", str(self.tmp / "a" / "ball.glb"))
        self.assertTrue(qa["ok"], qa)
        fbx = self._run("convert", str(self.tmp / "a" / "ball.glb"), "--out", str(self.tmp / "a" / "ball.fbx"),
                        "--target", "unreal")
        self.assertEqual(fbx["ucx"], ["UCX_ball_01"])
        self.assertTrue((self.tmp / "a" / "ball.fbx").is_file())


PROJECT = """config_version=5

[application]

config/name="playtest"
run/main_scene="res://main.tscn"
"""


class GodotPlaytestTests(TempDirCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.mod = load(WORK / "game-playtest" / "scripts" / "godot_playtest.py")

    def test_install_registers_once_and_uninstall_removes(self) -> None:
        (self.tmp / "project.godot").write_text(PROJECT, encoding="utf-8")
        self.assertTrue(self.mod.install(self.tmp))
        self.assertFalse(self.mod.install(self.tmp))
        text = (self.tmp / "project.godot").read_text(encoding="utf-8")
        self.assertEqual(text.count("GamePlaytest="), 1)
        self.assertIn("[autoload]", text)
        self.assertTrue((self.tmp / "addons" / "game_playtest" / "game_playtest.gd").is_file())
        self.assertTrue(self.mod.uninstall(self.tmp))
        self.assertNotIn("GamePlaytest", (self.tmp / "project.godot").read_text(encoding="utf-8"))
        self.assertFalse((self.tmp / "addons" / "game_playtest").exists())

    def test_install_keeps_an_existing_autoload_section(self) -> None:
        (self.tmp / "project.godot").write_text(PROJECT + '\n[autoload]\n\nGame="*res://game.gd"\n', encoding="utf-8")
        self.mod.install(self.tmp)
        text = (self.tmp / "project.godot").read_text(encoding="utf-8")
        self.assertEqual(text.count("[autoload]"), 1)
        self.assertIn('Game="*res://game.gd"', text)

    def test_not_a_godot_project(self) -> None:
        with self.assertRaises(SystemExit):
            self.mod.install(self.tmp)

    def test_smoke_scenario_and_scene(self) -> None:
        steps = self.mod.load_scenario(None, "res://a.tscn", 2)["steps"]
        self.assertEqual(steps[0], {"scene": "res://a.tscn"})
        self.assertEqual([s for s in steps if "screenshot" in s], [{"screenshot": "t01"}, {"screenshot": "t02"}])

    def test_log_parsing_separates_driver_noise(self) -> None:
        log = ("ERROR: Parse Error: bad token\n   at: res://main.gd:3\n"
               "ERROR: no device (drivers/alsa/audio_driver_alsa.cpp:41)\n"
               "WARNING: slow thing\nERROR: Parse Error: bad token\n   at: res://main.gd:3\n")
        parsed = self.mod.parse_log(log)
        self.assertEqual(parsed["errors"], ["Parse Error: bad token at: res://main.gd:3"])
        self.assertEqual(len(parsed["warnings"]), 2)

    def test_budget(self) -> None:
        perf = {"fps_min": 41, "hitches": 5}
        self.assertEqual(len(self.mod.over_budget(perf, {"fps_min": 50, "hitches_max": 3})), 2)
        self.assertEqual(self.mod.over_budget(perf, {"fps_min": 30}), [])
        self.assertEqual(self.mod.over_budget({}, {"fps_min": 30}), [])


GODOT = os.environ.get("GODOT") or shutil.which("godot") or shutil.which("godot4")


@unittest.skipUnless(GODOT, "Godot is not available (set GODOT to its path)")
class GodotPlaytestRealTests(TempDirCase):
    """Runs a real Godot project headless: scripted presses, a method check and a failing check."""

    def test_scripted_route(self) -> None:
        (self.tmp / "project.godot").write_text(
            PROJECT + '\n[input]\n\njump={\n"deadzone": 0.5,\n"events": []\n}\n', encoding="utf-8")
        (self.tmp / "main.gd").write_text(
            "extends Node\nvar jumps := 0\n"
            "func _process(_d: float) -> void:\n\tif Input.is_action_just_pressed(\"jump\"):\n\t\tjumps += 1\n"
            "func count() -> int:\n\treturn jumps\n", encoding="utf-8")
        (self.tmp / "main.tscn").write_text(
            '[gd_scene load_steps=2 format=3]\n\n[ext_resource type="Script" path="res://main.gd" id="1"]\n\n'
            '[node name="Main" type="Node"]\nscript = ExtResource("1")\n', encoding="utf-8")
        scenario = self.tmp / "route.json"
        scenario.write_text(json.dumps({"steps": [
            {"wait": 0.3}, {"expect": "/root/Main"},
            {"action": "jump", "hold": 0.1}, {"wait": 0.2}, {"action": "jump", "hold": 0.1}, {"wait": 0.2},
            {"call": "/root/Main", "method": "count", "equals": 2},
            {"expect": "/root/Main/Missing"}]}), encoding="utf-8")
        script = WORK / "game-playtest" / "scripts" / "godot_playtest.py"
        p = subprocess.run([sys.executable, str(script), str(self.tmp), "--scenario", str(scenario), "--headless",
                            "--godot", GODOT, "--timeout", "120"], capture_output=True, text=True, timeout=300)
        report = json.loads(p.stdout)
        self.assertEqual([f["msg"] for f in report["failures"]], ["no such node /root/Main/Missing"], report)
        self.assertEqual(report["engine_errors"], [])
        self.assertEqual(p.returncode, 1)


class DesktopPlaytestTests(TempDirCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.mod = load(WORK / "game-playtest" / "scripts" / "desktop_playtest.py")

    def test_smoke_scenario_ends_by_checking_the_process(self) -> None:
        steps = self.mod.load_scenario(None, 2)
        self.assertEqual(steps[-1], {"expect_running": True})
        self.assertEqual(len([s for s in steps if "screenshot" in s]), 2)

    def test_log_scan_and_ignore(self) -> None:
        log = "all fine\nLogCore: Error: missing asset\nALSA lib error: no card\nLogCore: Error: missing asset\n"
        self.assertEqual(self.mod.scan_log(log, self.mod.DEFAULT_ERRORS),
                         ["LogCore: Error: missing asset", "ALSA lib error: no card"])
        self.assertEqual(self.mod.scan_log(log, self.mod.DEFAULT_ERRORS, "ALSA"), ["LogCore: Error: missing asset"])

    def test_game_command_is_required(self) -> None:
        with self.assertRaises(SystemExit):
            self.mod.main(["--seconds", "1"])
        with self.assertRaises(SystemExit):
            self.mod.main(["--seconds", "1", "--"])


class ReleaseCheckTests(TempDirCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.mod = load(WORK / "release-check" / "scripts" / "release_check.py")

    def _project(self) -> Path:
        root = self.tmp / "game"
        (root / "addons" / "game_playtest").mkdir(parents=True)
        (root / "docs").mkdir()
        (root / "node_modules" / "x").mkdir(parents=True)
        (root / "config.py").write_text('KEY = "sk-ant-' + "a" * 30 + '"\n', encoding="utf-8")
        (root / "node_modules" / "x" / "leak.js").write_text('k = "sk-ant-' + "b" * 30 + '"\n', encoding="utf-8")
        (root / ".env").write_text("A=1\n", encoding="utf-8")
        (root / "addons" / "game_playtest" / "game_playtest.gd").write_text("extends Node\n", encoding="utf-8")
        (root / "CREDITS.md").write_text("Crate by Bob\n", encoding="utf-8")
        (root / "docs" / "manifest.json").write_text(json.dumps({"assets": [
            {"id": "crate", "source": {"kind": "licensed", "url_or_tool": "https://example.test/crate",
                                       "creator": "bob", "license": "CC-BY"}},
            {"id": "rock", "source": {"kind": "licensed", "url_or_tool": "https://example.test/rock",
                                      "creator": "ann", "license": "CC-BY-4.0"}},
            {"id": "tree", "source": {"kind": "licensed", "url_or_tool": "https://example.test/tree",
                                      "creator": "zed", "license": "CC BY-NC 4.0"}},
            {"id": "hero", "source": {"kind": "generated", "url_or_tool": "FLUX.2 klein 9B via ComfyUI"}},
            {"id": "song", "source": {"kind": "generated", "url_or_tool": "ACE-Step 1.5"}},
            {"id": "ui", "source": {}},
            {"id": "later", "status": "planned", "source": {}}]}), encoding="utf-8")
        return root

    def test_finds_every_planted_problem_without_echoing_secrets(self) -> None:
        root = self._project()
        code, report = run_main(self.mod, [str(root), "--manifest", str(root / "docs" / "manifest.json"),
                                           "--credits", str(root / "CREDITS.md"), "--selling"])
        self.assertEqual(code, 1)
        self.assertFalse(report["ok"])
        self.assertEqual(report["secrets"], [{"file": "config.py", "kind": "OpenAI or Anthropic key"}])
        self.assertNotIn("aaaa", json.dumps(report))
        self.assertEqual({s["file"] for s in report["stray_files"]}, {".env", "addons/game_playtest/game_playtest.gd"})
        m = report["manifest"]
        self.assertEqual(m["missing_source"], ["ui"])
        self.assertEqual([b["id"] for b in m["licence_blocked"]], ["tree"])
        self.assertEqual([c["id"] for c in m["credit_missing"]], ["rock"])
        self.assertEqual([g["id"] for g in m["ai_generated"]], ["hero", "song"])
        self.assertEqual([r["id"] for r in m["restricted_generators"]], ["hero"])
        self.assertEqual(len(report["failures"]), 6)

    def test_not_selling_reviews_instead_of_blocking(self) -> None:
        root = self._project()
        _, report = run_main(self.mod, [str(root), "--manifest", str(root / "docs" / "manifest.json")])
        m = report["manifest"]
        self.assertEqual(m["licence_blocked"], [])
        self.assertEqual([b["id"] for b in m["licence_review"]], ["tree"])
        self.assertTrue(any("credits" in n for n in report["notes"]))

    def test_clean_folder_passes_and_says_what_was_not_audited(self) -> None:
        clean = self.tmp / "clean"
        clean.mkdir()
        (clean / "main.gd").write_text("extends Node\n", encoding="utf-8")
        code, report = run_main(self.mod, [str(clean)])
        self.assertEqual(code, 0)
        self.assertTrue(report["ok"])
        self.assertIn("no asset manifest", report["notes"][0])

    def test_licence_classes(self) -> None:
        self.assertTrue(self.mod.licence_class("MIT")["sellable"])
        self.assertFalse(self.mod.licence_class("GPL-3.0")["sellable"])
        self.assertTrue(self.mod.licence_class("mystery")["unknown"])
        self.assertEqual(self.mod.licence_class("")["licence"], "missing")


if __name__ == "__main__":
    unittest.main()
