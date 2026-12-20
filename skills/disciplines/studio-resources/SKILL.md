---
name: studio-resources
description: >
  Chooses how to make or source a game asset from what this studio has: reads the
  studio-resources file (paid services, local models, routes per asset type, spending rules)
  and picks between a paid service, a local model, a free library or code-made art. Use
  before generating or sourcing any asset, when asked "what should make this", "which model
  for this", or when a tool or API key seems missing. Not for the first-run interview that
  creates the file (studio-setup), the art direction (style-from-references) or the asset
  pipeline itself (create-game-assets).
---

# Studio resources

Before choosing how to make something, read what the owner already has and how they want
it used. The file is written by `studio-setup`; this skill applies it to the asset in front
of you.

## Workflow

1. **Read the resources file.** Look for `studio-resources.md` in the game project first,
   then the per-user file (`~/.config/gamedev/studio-resources.md`, or
   `%APPDATA%\gamedev\studio-resources.md` on Windows). The project file wins where they
   differ.
2. **If there is no file, offer setup once.** Open `studio-setup`: a short interview that
   records services, tools, local models and rules. If the owner would rather not, run its
   detection only and continue with what is installed.
3. **Follow the route for this asset.** The file's "Which tool for which asset" table gives
   a first choice and a fallback for each kind of asset. Use it. Where the table is silent,
   propose a route and say why:
   - an asset the player looks at for a long time (hero, main enemies, key item, title art)
     is worth a paid service or the best local model;
   - filler (props, background pieces, secondary sounds) can come from a free library, a
     local model, or code: geometry in Blender, SVG or Canvas, synthesised sound effects;
   - a library asset with a clear licence beats generating a generic one.
   Read [generators](references/generators.md) for what each service and model is good at,
   how much memory it needs and what its licence allows.
4. **Check it is usable now.** The detected block shows which tools were found and which
   keys are missing. If the first choice is unavailable, take the fallback and say so.
5. **Obey the spending rule.** For a paid call, tell the owner what you will generate, with
   which service and roughly how many credits, and wait for a yes unless the file says to go
   ahead. One approval covers the batch you described, not later ones.
6. **Record what you used.** Put the tool, model and licence of every generated or sourced
   file in the asset manifest that `create-game-assets` keeps, so `release-check` can read it.

## Verify

The route you took is the one in the file, or you told the owner why not; the tool was
reported as found and its key as set; and the asset has its source recorded.

## Gotchas

- **A key is set but the call fails.** Setup only checks the variable exists. A 401 or 402
  means the key is wrong or the plan has run out; say so and offer the fallback.
- **Two local models do not fit at once.** A 16 GB card runs one large model at a time.
  Unload ComfyUI's model, or stop the other process, before starting a second one.
- **The file is stale.** A new subscription, model or GPU means running `studio-setup`
  again, not guessing.
- **Routes are defaults.** When the owner asks for a specific tool for one asset, use it
  even if the file prefers another.
- **Secrets.** Never write key values, account emails or passwords in the resources file.

## Version notes

Last verified: 2026-12-20.

- Service and model facts in the reference change often; check the linked pages before
  relying on a price, a memory figure or a licence.
