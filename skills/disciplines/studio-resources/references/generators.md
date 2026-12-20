# What each generator is good for

Facts here go stale. They were checked on 2026-12-20; follow the link before relying on a
price, a memory figure or a licence. "Sellable" means the output can ship in a game you sell;
"check" means the licence restricts it and the owner has to decide.

## 3D models

| Tool | Runs | Good for | Memory | Sellable |
|---|---|---|---|---|
| Meshy | paid service | hero models, auto-rig for bipeds and quadrupeds, preset animations | none | per plan |
| TRELLIS.2 | local (ComfyUI) | props and filler from one concept image, PBR materials included | check the model card | yes |
| Hunyuan3D 2.x | local | highest detail and texture resolution of the open models | high | check: licence excludes the EU, UK and South Korea |
| Blender by code | local | simple shapes, modular kit pieces, anything that must fit a grid exactly | none | yes |

## Images and concepts

| Tool | Runs | Good for | Memory | Sellable |
|---|---|---|---|---|
| Nano Banana (Gemini image) | paid service or account quota | target screenshots, concepts, reference sheets | none | per terms |
| FLUX.2 klein 9B | local (ComfyUI) | best local quality | about 14 to 16 GB quantised to FP8 | check: non-commercial licence |
| FLUX.2 klein 4B | local | fast drafts | about 13 GB | yes (Apache-2.0) |
| Z-Image Turbo | local | fast, close to klein 9B in quality | 12 GB model file | yes (Apache-2.0) |
| SVG or Canvas by code | local | icons, UI, flat shapes | none | yes |

## Pixel art

| Tool | Runs | Good for | Sellable |
|---|---|---|---|
| PixelLab | paid service | animated characters in 4 or 8 directions, tilesets, UI pieces | per plan |
| Retro Diffusion models | local (ComfyUI) | sprites and tiles in a pixel style | check: the purchase licence is personal |
| Aseprite | local | cleaning up, palette, animation frames | yes |

Generated pixel art is a draft. Enforce the grid and palette afterwards, as
`create-game-assets` describes.

## Sound, music and voices

| Tool | Runs | Good for | Memory | Sellable |
|---|---|---|---|---|
| ElevenLabs | paid service | character voices, sound effects, a main theme | none | per plan |
| ACE-Step 1.5 | local | music, unlimited retries | from 4 GB | yes (MIT) |
| Stable Audio Open | local | sound effects and ambience | check the model card | check its licence |
| Chatterbox, Qwen3-TTS | local | secondary voices | check the model card | yes (MIT, Apache-2.0) |
| Code synthesis | local | simple UI and retro effects | none | yes |

## Character animation

| Tool | Runs | Good for | Memory | Sellable |
|---|---|---|---|---|
| Meshy | paid service | rig plus a library of preset motions, also creatures | none | per plan |
| Kimodo (NVIDIA) | local | humanoid motion from text with pose and path constraints, little foot sliding | under 3 GB with `TEXT_ENCODER_DEVICE=cpu`, about 17 GB fully on GPU | yes (NVIDIA Open Model License) |
| Keyframes by code | local | doors, idles, sways, simple or very specific motions | none | yes |

Kimodo outputs its own skeleton, so its motion has to be retargeted to the character's rig. It
was developed on Linux; on Windows run it in Docker or WSL.

## Sources

- Meshy features: https://www.meshy.ai/features/ai-auto-rigging
- TRELLIS.2 and Hunyuan3D compared: https://www.3daistudio.com/blog/trellis-2-vs-hunyuan-3d-differences-explained
- FLUX.2 klein family: https://bfl.ai/models/flux-2-klein
- ACE-Step 1.5: https://github.com/ACE-Step/ACE-Step-1.5
- Kimodo: https://github.com/nv-tlabs/kimodo
