---
name: process-3d-assets
description: >
  Makes a generated or downloaded 3D model usable in a game engine with Blender run in the
  background: cleans the mesh, sets real-world scale, optionally reduces or retopologises it,
  rebakes textures, adds collision, sets the pivot, measures problems and exports for Godot,
  Unreal, Unity or the web. Use for a Meshy, TRELLIS or Sketchfab model that is too heavy, the
  wrong size, has floating bits, no collision or a bad pivot, or to run QA on a GLB or FBX. Not
  for choosing how to generate the model (studio-resources), art direction
  (create-game-assets) or loading it in three.js (threejs-gltf-loading).
---

# Process 3D assets

A generated mesh is not a game asset yet. It usually arrives at an arbitrary size, with
hundreds of thousands of unordered triangles, stray fragments, no collision and its pivot
wherever the generator left it. This skill fixes only what the asset in front of you needs.

Nothing here fixes a polygon count. Decide it per asset from the engine, the platform, how
close the camera gets and the project's art direction, and ask the owner when it is unclear.

## Workflow

1. **Look at what you have.** Run QA on the raw file first, with the absolute path of this
   skill's script:

   ```bash
   python scripts/asset3d.py qa raw.glb --views out/raw-qa
   ```

   Read the triangle count, loose parts and errors. Open the renders.
2. **Decide the steps for this asset and engine.** Read
   [engine decisions](references/engines.md). In short:
   - *Clean, scale, pivot:* almost always.
   - *Reduce or retopologise:* when the engine draws every triangle you give it. Skip it for
     static meshes going to Unreal with Nanite. Characters that deform need ordered topology
     in any engine.
   - *Collision:* `convex` for things that move or get picked up, `trimesh` for static
     level geometry, `none` when the engine or a hand-made shape will handle it.
3. **Process.** Pass only the steps you chose:

   ```bash
   # keep the mesh as it is; fix size, pivot and collision
   python scripts/asset3d.py process raw.glb --out out/crate.glb --height 0.8 --collision convex

   # rigid prop with a triangle count you decided
   python scripts/asset3d.py process raw.glb --out out/crate.glb --height 0.8 \
       --retopo decimate --tris 2500 --collision convex

   # character: quads for deformation
   python scripts/asset3d.py process raw.glb --out out/hero.glb --height 1.75 --retopo auto --tris 9000

   # weapon held in a hand; vehicle with separate wheels
   python scripts/asset3d.py process raw.glb --out out/axe.glb --origin grip
   python scripts/asset3d.py process raw.glb --out out/car.glb --part-names body wheel_1 wheel_2 wheel_3 wheel_4
   ```

   `--retopo decimate` keeps the UVs and reuses the source texture. The other modes unwrap
   again and rebake colour and normals from the original onto the new mesh.
4. **Review.** Open the renders next to the output: four angles and a wireframe, then five
   close-ups at roughly the distance a player sees. Run `qa` on the result. Fix `errors`;
   weigh `warnings`. Compare `result.dims_m` with the size you intended.
5. **Export for the engine.** The processed file is a GLB with Godot-style collider names.
   For another engine:

   ```bash
   python scripts/asset3d.py convert out/crate.glb --out out/crate.fbx --target unreal
   python scripts/asset3d.py convert out/crate.glb --out out/crate_web.glb --target web
   ```

   Then import with the engine's own skill and record the source and licence in the asset
   manifest.

Blender is found from `--blender`, the `BLENDER` environment variable or PATH. Run
`python scripts/asset3d.py --help` and `process --help` for every option.

## Verify

The `qa` report on the final file has no errors, the measured size matches the intended
size, the close-up renders show no black patches, seams or smeared texture, and the model
loads in the engine at the right scale with its collision where you expect it.

## Gotchas

- **`--retopo ... needs --tris`.** Deliberate: there is no default count. Pick one for this
  asset, or use `--retopo none`.
- **Baked texture almost black.** The bake missed the source surface, usually because normals
  point inward on a generated mesh. The script retries once with a larger cage and warns;
  if it still fails, use `--retopo decimate`, which reuses the source texture.
- **Wheels fused to the body.** Parts are split by loose geometry. A generator that welded
  everything into one shell cannot be split here; generate again or separate it by hand.
- **Grip pivot lands on the blade.** `--origin grip` looks for the thinnest long section. On
  unusual weapons check `grip_point`, and fall back to `--origin center`.
- **Duplicate-vertex warnings on glTF.** Expected: glTF splits vertices at UV and normal
  seams. Do not weld them.
- **QRemeshify missing.** `--retopo auto` falls back to QuadriFlow and says so in `retopo`.
  Spiral or twisted quads mean the fallback struggled; try `--retopo quadriflow` or
  `decimate` and compare the renders.
- **Rigging and animation are separate.** This skill stops at a clean static or
  deformation-ready mesh.

## Version notes

Last verified: 2026-12-20 with Blender 5.3.1 (the `bpy` 5.3.1 module on Python 3.13).

- `asset3d.py`: Python 3.10+, standard library only; needs Blender or the `bpy` module. Older Blender versions are untested.
- `third_party/blender-asset-qa` is from
  blender-skills by EL4CTEO (MIT, licence included).
- Quad retopology with QRemeshify needs that add-on installed in Blender.
