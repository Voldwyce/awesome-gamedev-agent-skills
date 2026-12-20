# Engine decisions for a 3D asset

What to do with a model depends on where it is going. These are starting points; the
project's art direction and the owner's word come first.

| Engine | Reduce the mesh? | LOD | Collision | Export |
|---|---|---|---|---|
| Godot 4 | Yes, to what the scene can afford | Made on import | Colliders named `-convcolonly` / `-colonly` become shapes on import | GLB as processed |
| Unreal 5 with Nanite | No for static meshes: keep the dense mesh (`--retopo none`) | Not needed with Nanite | `convert --target unreal` renames convex colliders to `UCX_<mesh>_NN` | FBX |
| Unreal 5 without Nanite, or skeletal meshes | Yes | Engine tools | as above | FBX |
| Unity | Yes | Set up a LODGroup in the editor if needed | `convert --target unity` drops the collider meshes; add a collider component | FBX |
| three.js, Babylon, PlayCanvas | Yes, strictly: download size and draw calls matter | Optional | `convert --target web` writes the colliders to `<name>_collision.glb` for the physics library | GLB |
| Bevy, raylib, Defold | Yes | Manual | as for web | GLB |

## Choosing a triangle count

There is no table to copy. Work it out for the asset:

1. How large is it on screen at the closest the camera gets? A background prop needs a
   fraction of what a held item needs.
2. How many of them are visible at once?
3. What does the art direction want? A low-poly or retro look sets its own ceiling.
4. What does the target device afford? Measure a test scene with the engine's profiler
   instead of trusting a rule of thumb.

Start low, look at the close-up renders, and raise the count only where the silhouette breaks.

## Retopology modes

| Mode | Result | Use for |
|---|---|---|
| `none` | Mesh untouched | Nanite static meshes, models that already have good topology |
| `decimate` | Triangles, UVs and texture kept | Rigid props, weapons, buildings |
| `auto` | Quads with QRemeshify, or QuadriFlow when it is missing | Characters and creatures |
| `quadriflow` | Quads | When QRemeshify twists the flow |
| `voxel` | Remeshed blocky surface, then reduced | Deliberately crude retro models |

## Pivot

- `base`: bottom centre. Props, buildings, characters.
- `center`: things that spin or are thrown.
- `grip`: the handle, for weapons attached to a hand bone.
- Parts kept separate (`--part-names`) each get their own centre pivot, so wheels and doors
  rotate in place.
