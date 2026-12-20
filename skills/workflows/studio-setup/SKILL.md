---
name: studio-setup
description: >
  First-run setup interview for making game assets: asks the owner which paid services they
  have (Meshy, PixelLab, ElevenLabs and others), finds installed tools and local models,
  agrees which tool to use for each kind of asset and the spending rules, checks API keys
  are set without ever seeing them, and writes the studio-resources file. Use when asked to
  "set up", "configure my tools" or "run setup", the first time asset work starts with no
  resources file, or when a subscription, model or GPU changes. Not for choosing a tool for
  one asset once set up (studio-resources) or installing game skills (see the install guide).
---

# Studio setup

Agents make better choices when they know what the owner pays for, what is installed and how
the owner likes it used. This skill asks once, writes it down, and keeps the detected part
current. Everything it records can be changed by running it again.

## Workflow

1. **Detect first, so you ask less.** With the absolute path of this skill's script:

   ```bash
   python scripts/studio_setup.py
   ```

   It writes nothing. Read the GPU and memory, which tools were found, whether ComfyUI
   answers, and `setup_done`. If setup was already done, tell the owner what is recorded and
   ask what changed; do not start over.
2. **Interview the owner in short rounds.** Use the host's question tool with options when
   there is one, otherwise plain questions. Two or three questions per round, and skip what
   detection already answered.
   - *Services:* which paid services do they have, and what do they use each for? Offer the
     common ones (Meshy, PixelLab, ElevenLabs, an image service) and "other".
   - *Tools:* confirm what was found. For anything missing that they do have (Blender,
     Godot, Aseprite, ComfyUI), ask for the path or address.
   - *Local models:* run detection with `--models-dir <ComfyUI>/models` and show the model
     files found. Ask which ones they actually use and for what. Suggest only models that
     fit the GPU memory; the generator notes in `studio-resources` list rough figures.
   - *Routes:* for each kind of asset the game needs (3D hero, 3D props, pixel art, concept
     art, voices, sound effects, music, animation), which tool first and what as fallback?
     Propose a table from their answers and let them correct it.
   - *Rules:* ask before every paid call, or only above some amount? Search free libraries
     first? Do licences matter now, or only for a game they sell? Which engines?
3. **Deal with keys without seeing them.** For each service that needs an API key, record
   only the name of its environment variable. If detection shows it is not set, tell the
   owner how to set it themselves in their shell or system settings, then check again.
   Never ask for a key in chat, and if one is pasted, tell them to rotate it and do not
   write it anywhere.
4. **Write the answers** to a JSON file shaped like `assets/answers.example.json`, then:

   ```bash
   python scripts/studio_setup.py --setup answers.json --write
   ```

   This creates or updates the per-user file (`~/.config/gamedev/studio-resources.md`, or
   `%APPDATA%\gamedev\studio-resources.md` on Windows) and keeps the answers beside it. Use
   `--file studio-resources.md` for a file inside one project instead.
5. **Show the result** in under ten lines: services, the route table, anything still
   missing. Ask the owner to confirm or correct, and apply corrections by editing the answers
   and running the command again.
6. **Refresh later** with `python scripts/studio_setup.py --write`. It re-detects tools,
   models and keys, and leaves the answers and the owner's notes alone.

## Verify

The file exists, its setup block matches what the owner said, the detected block lists no
missing key for a service they expect to use today, and the owner has seen the summary.

## Gotchas

- **Asking twenty questions.** The owner wants to make a game. Detect, propose defaults and
  ask them to correct, instead of asking everything from scratch.
- **A key in the answers.** The script refuses anything shaped like a credential and any
  `key_env` that is not a variable name. That is deliberate; record the name only.
- **Key set in one terminal, missing in another.** Environment variables set for one session
  vanish. On Windows the owner needs `setx` or the system settings, then a new terminal.
- **Recommending a model that does not fit.** A 16 GB card runs one large model at a time.
  Do not record two as "always on".
- **Setup inside a public repository.** The per-user file is the default because a project
  file may be committed. If the owner wants a project file, add it to `.gitignore`.
- **Running setup when the owner only asked for one asset.** Offer it in one line the first
  time ("I can set up your tools once so I stop asking; two minutes"), and carry on with
  detection alone if they say no.

## Version notes

Last verified: 2026-12-20.

- `studio_setup.py`: Python 3.10+, standard library only. GPU detection needs `nvidia-smi`;
  the ComfyUI check uses its `/system_stats` endpoint.
