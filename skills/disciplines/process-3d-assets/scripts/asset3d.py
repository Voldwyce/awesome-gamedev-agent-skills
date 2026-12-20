#!/usr/bin/env python3
"""Prepare, check and convert 3D models for a game engine by running Blender in the background.

    python asset3d.py process raw.glb --out out/crate.glb --height 0.8 --collision convex
    python asset3d.py process raw.glb --out out/crate.glb --retopo decimate --tris 2500
    python asset3d.py qa out/crate.glb --views out/qa
    python asset3d.py convert out/crate.glb --out out/crate.fbx --target unreal

`process` always cleans the mesh. Scale, retopology, collision and pivot happen only when
asked for, and no polygon count is built in: a retopology mode needs `--tris`.

Blender is found from --blender, the BLENDER environment variable or PATH. When this Python
has the `bpy` module installed, that is used instead. Standard library only on this side.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent / "blender"
MARK = "ASSET3D_RESULT "
RETOPO = ("none", "decimate", "auto", "qremeshify", "quadriflow", "voxel")


def blender_command(explicit: str | None) -> list[str]:
    """How to start a Blender Python script here: a Blender executable, or this Python with bpy."""
    exe = explicit or os.environ.get("BLENDER") or shutil.which("blender")
    if exe:
        return [exe, "-b", "--python-exit-code", "1", "--python"]
    if importlib.util.find_spec("bpy") is not None:
        return [sys.executable]
    raise SystemExit("Blender not found. Install it, put it on PATH, or pass --blender <path to blender>.")


def run_blender(script: str, args: dict, blender: str | None, timeout: int) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        args_file = Path(tmp) / "args.json"
        args_file.write_text(json.dumps(args), encoding="utf-8")
        cmd = blender_command(blender) + [str(HERE / script), "--", str(args_file)]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            raise SystemExit(f"Blender did not finish {script} in {timeout} s") from None
    for line in reversed(proc.stdout.splitlines()):
        if line.startswith(MARK):
            return json.loads(line[len(MARK):])
    tail = "\n".join((proc.stdout + "\n" + proc.stderr).strip().splitlines()[-15:])
    raise SystemExit(f"{script} produced no result (exit code {proc.returncode}):\n{tail}")


def process_args(a: argparse.Namespace) -> dict:
    """Arguments for process_mesh.py. Only what the caller chose is passed on."""
    if a.retopo != "none" and a.tris is None:
        raise SystemExit(f"--retopo {a.retopo} needs --tris: decide the triangle count for this asset "
                         "(engine, platform, how close the camera gets) and pass it.")
    if a.retopo == "none" and a.tris is not None:
        raise SystemExit("--tris has no effect with --retopo none. Pick a retopology mode or drop --tris.")
    out = Path(a.out).resolve()
    args = {"input": str(Path(a.input).resolve()), "output": str(out), "name": a.name or out.stem,
            "retopo": a.retopo, "collision": a.collision, "origin": a.origin,
            "preview": not a.no_previews, "closeups": not a.no_previews,
            "normal_bake": not a.no_normal_bake, "keep_parts": bool(a.keep_parts or a.part_names)}
    if a.height is not None:
        args["height"] = a.height
    if a.tris is not None:
        args["tris"] = a.tris
    if a.tex is not None:
        args["tex"] = a.tex
    if a.part_names:
        args["part_names"] = a.part_names
    if a.fit:
        args["fit_dims"] = a.fit
    if a.pixel_texture:
        args["psx_tex"] = a.pixel_texture
    if a.preview_dir:
        args["preview_dir"] = str(Path(a.preview_dir).resolve())
    return args


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    p.add_argument("--blender", help="path to the Blender executable")
    p.add_argument("--timeout", type=int, default=1800, help="seconds to wait for Blender")
    sub = p.add_subparsers(dest="command", required=True)

    s = sub.add_parser("process", help="clean a mesh and apply the steps you choose")
    s.add_argument("input", help="GLB, glTF, FBX or OBJ")
    s.add_argument("--out", required=True, help="output .glb")
    s.add_argument("--name", help="asset name (default: the output file name)")
    s.add_argument("--height", type=float, help="real height in metres; the model is scaled to it")
    s.add_argument("--retopo", choices=RETOPO, default="none",
                   help="none keeps the mesh (for example for Nanite); decimate suits rigid props; "
                        "auto/qremeshify/quadriflow give quads for characters; voxel for retro looks")
    s.add_argument("--tris", type=int, help="triangle count to reach; required by every retopo mode except none")
    s.add_argument("--tex", type=int, help="texture size in pixels when textures are rebaked")
    s.add_argument("--no-normal-bake", action="store_true", help="skip the normal map when rebaking")
    s.add_argument("--pixel-texture", type=int, metavar="PX",
                   help="shrink the texture to PX with nearest filtering (retro look)")
    s.add_argument("--collision", choices=("none", "convex", "trimesh"), default="none")
    s.add_argument("--origin", choices=("base", "center", "grip"), default="base",
                   help="pivot: base of the object, its centre, or the handle of a weapon")
    s.add_argument("--keep-parts", action="store_true", help="keep loose parts separate, each with its pivot")
    s.add_argument("--part-names", nargs="+", help="names for the parts, largest first")
    s.add_argument("--fit", nargs=3, type=float, metavar=("X", "Y", "Z"), help="exact size in metres (grid pieces)")
    s.add_argument("--no-previews", action="store_true", help="skip the review renders")
    s.add_argument("--preview-dir", help="where review renders go (default: next to the output)")

    s = sub.add_parser("qa", help="measure a finished model: overlaps, loose parts, normals, UVs, rig, materials")
    s.add_argument("input")
    s.add_argument("--profile", choices=("game", "render", "print"), default="game")
    s.add_argument("--max-tris", type=int, help="report the model as too heavy above this count")
    s.add_argument("--views", help="folder for renders with the problems marked")

    s = sub.add_parser("convert", help="export a processed GLB for another engine")
    s.add_argument("input")
    s.add_argument("--out", required=True, help="output .glb or .fbx")
    s.add_argument("--target", choices=("unity", "unreal", "web", "generic"), default="generic")
    s.add_argument("--colliders", choices=("ucx", "separate", "keep", "drop"),
                   help="ucx for Unreal, separate file for web physics, keep, or drop (default by target)")
    return p


def main(argv: list[str] | None = None) -> int:
    a = build_parser().parse_args(argv)
    if a.command == "process":
        script, args = "process_mesh.py", process_args(a)
    elif a.command == "qa":
        script, args = "qa_asset.py", {"input": str(Path(a.input).resolve()), "profile": a.profile}
        if a.max_tris is not None:
            args["max_tris"] = a.max_tris
        if a.views:
            args["out_dir"] = str(Path(a.views).resolve())
    else:
        default = {"unreal": "ucx", "web": "separate", "unity": "drop", "generic": "keep"}[a.target]
        script, args = "convert_model.py", {"input": str(Path(a.input).resolve()),
                                            "output": str(Path(a.out).resolve()), "target": a.target,
                                            "colliders": a.colliders or default}
    if not Path(args["input"]).is_file():
        raise SystemExit(f"{args['input']} does not exist")
    result = run_blender(script, args, a.blender, a.timeout)
    json.dump(result, sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 1 if "error" in result else 0


if __name__ == "__main__":
    raise SystemExit(main())
