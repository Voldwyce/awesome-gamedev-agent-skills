# Characters and props

## Choose the route first

Look at the studio's setup (`studio-resources`) for the character route, then check it against
this character:

| Character | Route that usually fits |
|---|---|
| Realistic human in Unreal | MetaHuman Creator driven by its Python scripting (Unreal 5.8 or later). It arrives rigged; the cloud steps (textures, auto-rig) need the owner signed in to Epic |
| Stylised human or humanoid | Views → generated or modelled mesh → the engine's standard humanoid skeleton |
| Creature, child, very heavy build, anything not human-shaped | Own skeleton, or retargeting; decide before modelling |

**Does it fit the standard skeleton?** A character on the engine's stock humanoid skeleton
inherits its whole animation set. Height can change; proportions between body parts cannot
without retargeting. Decide early, and if it fits, tell the image generator from the first
view so it keeps those proportions.

## View-first flow (generated or modelled characters)

1. **Concept in an action pose**, only to decide whether the character is liked.
2. **Front view in A-pose**, neutral lighting, plain white background, proportions of the
   target skeleton. The owner approves this one before anything else is made.
3. **The other views:** body and head, each from the front, the side and behind. In a
   third-person game the back is what the player sees most, so give it something to look at.
4. **Save with fixed names** in one folder per character: front, side, back, face-front,
   face-side, face-back.
5. **Model as a static mesh and look at it in the level** before any rigging.
6. **Rig** on the chosen skeleton with the stock controller: walk, run, idle, jump.
7. **Iterate** with a new detail reference for each part that came out wrong.

Never model straight from the concept. The concept sells the idea; the clean views are the
specification.

## What to check on every pass

- **Hands.** Count the fingers. If they are not clearly separated in the reference they will
  not bend well, and generators add or merge fingers.
- **Baked light.** Ask for clothing and materials with no lighting in the reference. Highlights
  painted into a texture look wrong once the engine lights the model.
- **Hair.** Hair built as solid geometry reads badly. Model the bare head and put hair cards
  (flat strips with a hair texture) on top.
- **Face.** It gets the detail first; it is what makes the character recognisable.
- **Silhouette.** Overlaying the reference half-transparent on the model shows where it drifts.
- **The first version is usually poor.** Plan for several rounds on a main character, not one.

## Comparing two candidates

Put both in the game on the same skeleton, under the same light and camera, with a key to
switch between them and a close-up camera. A model that wins in a viewer can lose in the
level. Claims that a tool's output matches a human artist's are tested the same way.

## Props and weapons

- Model the prop on its own, **at the character's scale**, and inspect it standing free in
  the level before attaching it to a hand.
- When an image generator refuses a weapon, a plain ink line drawing of its proportions on
  white is enough to model from.
- For anything that will ship, use invented designs. A real car or gun, even without the
  badge, is somebody's design.
