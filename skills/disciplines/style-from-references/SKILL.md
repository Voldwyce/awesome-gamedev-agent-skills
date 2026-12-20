---
name: style-from-references
description: >
  Builds a game's art direction from reference images the owner picked: a labelled board, the
  palette the references share, measured saturation, brightness, contrast and detail, and a
  style file recording what to take from each reference and what to avoid. Use when starting an
  art bible, when the owner says "I want it to look like these", when generated art looks
  generic or "too AI", or to check a new asset against the agreed look. Not for producing the
  assets (create-game-assets) or lighting an existing scene (game-visuals).
---

# Style from references

A look described with mood words ("cozy", "stylized", "dark fantasy") drifts toward the
average of everything a model has seen. A look tied to specific images, with what to take
from each one written down, stays the owner's. This skill turns a folder of references into
facts you can measure and a short file you can follow.

## Workflow

1. **Collect the references.** Ask the owner for three to eight images they like: screenshots
   of games, art, photos. Put them in `references/` inside the project, named for what they
   show (`hollow-knight-forest.jpg`). If you look for images yourself, ask first, say which
   pages they come from, and keep them for internal reference only.
2. **Measure them.** With the absolute path of this skill's script:

   ```bash
   pip install -r scripts/requirements.txt
   python scripts/style_refs.py build references/ --out docs/art
   ```

   It writes `reference-board.png` next to the images, `docs/art/style-references.json` and
   `docs/art/style-references.md`.
3. **Look at the board,** then ask the owner about the references one at a time: what do they
   take from this one (palette, light, shapes, amount of detail, materials, framing) and what
   do they leave? Go through the "Avoid" list with them. Write their answers in the style file
   in their own words.
4. **Write the two parts that are yours.** "In one sentence" and "For prompts" use only
   concrete things the owner said: materials, light direction, shapes, named colours. No
   catalogue adjectives.
5. **Carry it into the art direction.** Copy the palette swatches, the exclusions and the
   reference paths into the art-direction brief that `create-game-assets` keeps. The style file
   overrides default values in other skills, such as toon band counts or shadow tints.
6. **Check new assets.**

   ```bash
   python scripts/style_refs.py compare docs/art/style-references.json path/to/asset.png
   ```

   When `fits` is false, tell the owner what is off (colours outside the palette, more
   saturated, more detailed) when you show them the asset. They decide whether it matters.

Running `build` again after adding or removing references refreshes the measured block and
leaves everything the owner wrote untouched.

## Verify

Open the board and the style file. Each reference has a "take / leave" line in the owner's
words, the palette has the colours you can see on the board, and `compare` on one of the
reference images themselves reports `fits: true`.

## Gotchas

- **Screenshots with HUD or letterboxing.** Bars, menus and subtitles shift the palette and
  the detail figure. Crop to the playfield before measuring.
- **References that disagree.** A wide range (saturation 0.2 to 0.9) means the images pull in
  different directions. Ask which ones define colour and which only define shape or framing,
  and measure the colour ones alone in a subfolder.
- **`fits: false` on a good asset.** A single icon or a night scene can sit outside ranges
  taken from full daytime screenshots. Treat the result as a prompt for a second look.
- **Sprites on transparent backgrounds.** `compare` counts only visible pixels, but `build`
  flattens transparency onto grey; use full scenes as references, not cut-out sprites.
- **A living artist's name as the style.** Translate what the owner likes about the work into
  properties (palette, edges, light) and record those.

## Version notes

Last verified: 2026-12-20.

- `style_refs.py`: Python 3.10+, Pillow 10 to 13 and numpy 1.26 or later.
- Measurements use a 256-pixel copy of each image, so they do not depend on its resolution.
