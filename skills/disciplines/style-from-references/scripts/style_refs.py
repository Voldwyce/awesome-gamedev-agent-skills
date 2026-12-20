#!/usr/bin/env python3
"""Turn a folder of reference images into measurable style facts, and check assets against them.

    python style_refs.py build references/ --out docs/art
    python style_refs.py compare docs/art/style-references.json path/to/asset.png

`build` writes a labelled reference board, the palette the references share, and the range of
saturation, brightness, contrast and edge detail they cover. It also creates a Markdown file
with room for what only the owner can say: what to take from each reference, what to leave,
and what to avoid. Running it again refreshes the measurements and keeps the owner's notes.

`compare` reports how much of an asset sits near that palette and which measurements fall
outside the references' range. It informs a decision; it does not make one.

Needs Pillow and numpy (see requirements.txt).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
SIDE = 256                       # measurements run on a small copy: fast and size-independent
START, END = "<!-- style-refs:measured -->", "<!-- /style-refs:measured -->"
MEASURES = ("saturation", "brightness", "contrast", "detail")
LABELS = {"saturation": "Saturation", "brightness": "Brightness", "contrast": "Contrast", "detail": "Edge detail"}
MARGIN = 0.1                     # slack around the references' range before flagging an asset
# Starting points for "Avoid": the usual tells of generated art. The owner edits the list.
AVOID = [
    "plastic sheen and studio reflections on every surface",
    "the same amount of detail everywhere, with nowhere for the eye to rest",
    "generic bokeh or fog used to hide a background",
    "perfect symmetry and catalogue poses",
    "garbled text, symbols or hands",
    "fully saturated colours with no palette tying them together",
]


def images(folder: Path, skip: Path | None = None) -> list[Path]:
    if not folder.is_dir():
        return []
    return sorted(f for f in folder.iterdir()
                  if f.suffix.lower() in EXTS and (skip is None or f.resolve() != skip.resolve()))


def _rgb(path: Path) -> Image.Image:
    im = Image.open(path)
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        im = Image.alpha_composite(Image.new("RGBA", im.size, (128, 128, 128, 255)), im)
    im = im.convert("RGB")
    im.thumbnail((SIDE, SIDE))
    return im


def _visible(path: Path) -> np.ndarray:
    """Opaque pixels only, so a sprite's transparent background does not count. N x 3 floats."""
    im = Image.open(path).convert("RGBA")
    im.thumbnail((SIDE, SIDE))
    px = np.asarray(im).reshape(-1, 4)
    return px[px[:, 3] > 127, :3].astype(float)


def measure(path: Path) -> dict:
    im = _rgb(path)
    rgb = np.asarray(im, dtype=float).reshape(-1, 3) / 255
    high, low = rgb.max(axis=1), rgb.min(axis=1)
    sat = np.where(high > 0, (high - low) / np.where(high > 0, high, 1), 0)
    lum = rgb @ np.array([0.2126, 0.7152, 0.0722]) * 255
    edges = np.asarray(im.convert("L").filter(ImageFilter.FIND_EDGES))
    return {"saturation": round(float(sat.mean()), 3), "brightness": round(float(high.mean()), 3),
            "contrast": round(min(float(lum.std()) / 128, 1.0), 3),
            "detail": round(float((edges > 40).mean()), 3)}


def palette(files: list[Path], colors: int = 12) -> list[dict]:
    """Colours shared across the references with their share of the pixels, dark to light."""
    strips = [_rgb(f) for f in files]
    joined = Image.new("RGB", (sum(s.width for s in strips), max(s.height for s in strips)))
    x = 0
    used = 0
    for s in strips:
        joined.paste(s, (x, 0))
        x += s.width
        used += s.width * s.height
    quant = joined.quantize(colors=colors, method=Image.Quantize.MEDIANCUT)
    table = quant.getpalette()
    counts = np.zeros(256, dtype=np.int64)
    x = 0
    for s in strips:             # count image area only, not the black padding of the strip
        counts += np.bincount(np.asarray(quant.crop((x, 0, x + s.width, s.height))).ravel(), minlength=256)
        x += s.width
    out = []
    for i in np.nonzero(counts)[0]:
        r, g, b = table[3 * i: 3 * i + 3]
        out.append({"hex": f"#{r:02x}{g:02x}{b:02x}", "share": round(int(counts[i]) / used, 3),
                    "_lum": 0.2126 * r + 0.7152 * g + 0.0722 * b})
    out.sort(key=lambda c: c.pop("_lum"))
    return [c for c in out if c["share"] >= 0.005]


def analyse(files: list[Path], colors: int = 12) -> dict:
    per_file = {f.name: measure(f) for f in files}
    span = {k: [min(m[k] for m in per_file.values()), max(m[k] for m in per_file.values())] for k in MEASURES}
    return {"references": per_file, "range": span, "palette": palette(files, colors)}


def board(files: list[Path], out: Path, cols: int = 3, cell: int = 256) -> Path:
    """One sheet with every reference and its file name, for looking at them together."""
    cols = max(1, min(cols, len(files)))
    rows = (len(files) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * cell, rows * (cell + 18)), (40, 40, 46))
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    for k, f in enumerate(files):
        im = _rgb(f)
        im.thumbnail((cell, cell))
        x, y = (k % cols) * cell, (k // cols) * (cell + 18)
        sheet.paste(im, (x + (cell - im.width) // 2, y + (cell - im.height) // 2))
        draw.text((x + 4, y + cell + 3), f.name[:40], fill=(230, 230, 230), font=font)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    return out


def _measured_block(data: dict, board_path: str | None) -> str:
    lines = [START, "", "## Measured from the references", "",
             "Written by `style_refs.py build`. Run it again after changing the images; only this block is rewritten.", ""]
    if board_path:
        lines += [f"Board: `{board_path}`", ""]
    lines += ["**Shared palette** (dark to light, with each colour's share):", "",
              " ".join(f"`{c['hex']}` {round(c['share'] * 100)}%" for c in data["palette"]), "",
              "| Measure | Range across the references |", "|---|---|"]
    lines += [f"| {LABELS[k]} | {data['range'][k][0]} to {data['range'][k][1]} |" for k in MEASURES]
    lines += ["", END]
    return "\n".join(lines)


def _template(files: list[Path], data: dict, board_path: str | None) -> str:
    refs = "\n".join(f"- **{f.name}**: take … / leave …" for f in files)
    avoid = "\n".join(f"- {a}" for a in AVOID)
    return f"""# Style from references

The game's look comes from the references its owner chose, not from a preset. What this file
says overrides default values in any skill. The "take / leave" lines and the "Avoid" list are
the owner's: ask, then write down their words.

## In one sentence

…

## References

{refs}

## Avoid

Starting points (the usual tells of generated art). The owner removes, changes or adds:

{avoid}

## For prompts

- Concept and 3D (concrete materials, light, shapes, named colours): …
- Pixel art: …
- Sound: …
- Music: …

{_measured_block(data, board_path)}
"""


def write_markdown(md: Path, files: list[Path], data: dict, board_path: str | None) -> str:
    """Create the file, or refresh only its measured block when it already exists."""
    md.parent.mkdir(parents=True, exist_ok=True)
    if not md.is_file():
        md.write_text(_template(files, data, board_path), encoding="utf-8")
        return "created"
    text = md.read_text(encoding="utf-8")
    block = _measured_block(data, board_path)
    if START in text and END in text:
        before, rest = text.split(START, 1)
        text = before + block + rest.split(END, 1)[1]
    else:
        text = text.rstrip("\n") + "\n\n" + block + "\n"
    md.write_text(text, encoding="utf-8")
    return "measurements refreshed"


def compare(asset: Path, data: dict, threshold: float = 48.0) -> dict:
    pal = np.array([[int(c["hex"][i:i + 2], 16) for i in (1, 3, 5)] for c in data["palette"]], dtype=float)
    px = _visible(asset)
    if not len(px) or not len(pal):
        raise SystemExit(f"{asset}: no visible pixels, or the reference data has no palette")
    nearest = np.sqrt(((px[:, None, :] - pal[None, :, :]) ** 2).sum(axis=2)).min(axis=1)
    in_palette = round(float((nearest <= threshold).mean()), 3)
    m = measure(asset)
    outside = {}
    for k in MEASURES:
        low, high = data["range"][k]
        if m[k] < low - MARGIN:
            outside[k] = f"{m[k]} (below {low})"
        elif m[k] > high + MARGIN:
            outside[k] = f"{m[k]} (above {high})"
    return {"asset": str(asset), "in_palette": in_palette, "measures": m, "outside_range": outside,
            "fits": in_palette >= 0.6 and not outside}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    sub = p.add_subparsers(dest="command", required=True)
    b = sub.add_parser("build", help="measure a folder of references")
    b.add_argument("folder", type=Path)
    b.add_argument("--out", type=Path, default=Path("docs/art"), help="where the style files go")
    b.add_argument("--colors", type=int, default=12, help="size of the shared palette")
    c = sub.add_parser("compare", help="check one asset against the references")
    c.add_argument("data", type=Path, help="style-references.json written by build")
    c.add_argument("asset", type=Path)
    a = p.parse_args(argv)

    if a.command == "build":
        board_path = a.folder / "reference-board.png"
        files = images(a.folder, skip=board_path)
        if not files:
            raise SystemExit(f"No images in {a.folder}: put the references the owner likes there")
        board(files, board_path)
        data = analyse(files, a.colors)
        data_path = a.out / "style-references.json"
        data_path.parent.mkdir(parents=True, exist_ok=True)
        data_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        md = a.out / "style-references.md"
        state = write_markdown(md, files, data, board_path.as_posix())
        result = {"style": str(md), "state": state, "board": str(board_path), "data": str(data_path),
                  "palette": [c["hex"] for c in data["palette"]], "range": data["range"]}
    else:
        if not a.data.is_file():
            raise SystemExit(f"{a.data} not found: run `style_refs.py build <folder>` first")
        result = compare(a.asset, json.loads(a.data.read_text(encoding="utf-8")))
    json.dump(result, sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
