# Deciding a triangle budget

There is no number here on purpose. A figure heard elsewhere ("characters are 100k") is a data
point about another game on another machine. The budget is decided per game, with the owner,
and written in the decisions file with the reason.

## Before comparing numbers

- **Triangles, not polygons.** The GPU draws triangles and a quad is two. "100,000 polygons"
  in quads is about 200,000 triangles; say which one a figure means.
- **A quoted figure is the highest level of detail.** Shipped games carry lighter versions for
  distance.
- **Published figures are ceilings for hero assets seen up close,** not averages. A far-camera
  game can use a hundredth of what a close third-person game spends on its lead.

## Questions that decide it

1. **Target platform.** Strong PC, average laptop, handheld, which console, phone. This sets
   the ceiling for everything else.
2. **Target performance.** Frame rate and resolution.
3. **Camera.** First person, close third person, top-down, far. The closer an asset is seen,
   the more it deserves.
4. **How many at once.** One lead alone is a different problem from fifty characters on screen.
5. **Art style.** A stylised look can settle the budget by itself.
6. **Engine technology.** Virtualised geometry such as Nanite changes the sums for static
   meshes; for skinned and animated meshes, check what the engine version in use supports.
7. **Production cost.** More triangles means more retopology, UV and rigging work and bigger
   files. Generated models arrive far too dense and reducing them is work as well.
8. **What this game is about.** The asset the game exists to show can take more than the rest.

## Then

Record the budget per asset class (lead, other characters, large props, small props, scenery)
with the answers that led to it. `process-3d-assets` takes the triangle target as an explicit
argument and never guesses one.
