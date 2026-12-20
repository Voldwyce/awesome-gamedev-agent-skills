---
name: game-playtest
description: >
  Plays a desktop game build and reports what happened, with screenshots: scripted steps inside
  a Godot 4 project (inputs, node checks, method calls, frame timings, overlaps, lighting,
  sounds), an outside-in runner for any executable (Unity, Unreal, Bevy, custom), and the
  Unreal Editor over MCP. Use to check a build starts and responds, replay a route after a
  change, catch engine errors, or measure hitches. Not for browser games (web-game-playtest),
  Godot unit tests without a window (godot-gdscript-headless-testing) or building the game
  (game-loop).
---

# Game playtest

Code that compiles is not a game that plays. Run the build, press what a player presses and
look at what appears. Choose the runner by what the project is:

| Project | Runner | What it can see |
|---|---|---|
| Godot 4 | `scripts/godot_playtest.py` | Everything: nodes, properties, methods, frame timings, screenshots |
| Unreal, in the editor | The editor's MCP server, see [Unreal](references/unreal.md) | Screenshots, the log, automation tests |
| Any built executable | `scripts/desktop_playtest.py` | The screen, the process and its log |
| Browser game | `web-game-playtest` | Use that skill |

## Workflow

1. **Write the route first.** A short **before, input, after** that a player would do: the
   score reads 0, walk right into a pickup, the score reads 1. Add one awkward case (press
   the button twice, restart) and one check that should fail if the feature broke.
2. **Run it.** Use the absolute path of this skill's scripts.

   Godot:

   ```bash
   python scripts/godot_playtest.py path/to/project --seconds 5              # smoke run
   python scripts/godot_playtest.py path/to/project --scenario route.json
   ```

   The runner copies an autoload into `addons/game_playtest`, registers it and starts the
   game. The autoload stays idle unless the game is launched with `--playtest=`. Remove it
   with `--uninstall` before shipping. Steps are listed in [scenarios](references/scenarios.md).

   Any executable:

   ```bash
   pip install -r scripts/requirements.txt
   python scripts/desktop_playtest.py --scenario route.json --log-file path/to/Game.log -- path/to/Game.exe -windowed
   ```

   Run the game windowed and in front, and leave the keyboard and mouse alone during the run.
3. **Look at the screenshots.** Open each one. A passing report with a black or frozen
   screenshot is a failed playtest. Check the whole frame: clipped text, a HUD covering the
   player, a missing texture.
4. **Read the report.** `failures` are steps whose check did not hold. `engine_errors` (Godot)
   or `log_errors` (desktop) are errors the game printed. `performance` gives average and
   lowest FPS and hitches over 33 ms, each with the step it happened in.
5. **Report in the player's terms.** What you did, what you saw, what broke and how to
   reproduce it. When asked to fix something, replay the same route on the changed build.

## Verify

The run you describe is one you made: the report file and screenshots exist, the screenshots
show the states the route names, and a deliberately wrong check (expect a node that does not
exist) fails, which proves the checks are live.

## Gotchas

- **Screenshots are blank with `--headless`.** Headless Godot has no renderer. Use it for
  logic and errors only; drop it when you need to see the game.
- **`performance` shows `frames: 0`.** Timing starts after a warm-up (3 s by default) so
  loading does not count. Make the route longer, or set `"budget": {"warmup": 0}` in the
  scenario.
- **A JSON number is a float.** `{"equals": 2}` matches an integer 2 returned by the game;
  numbers are compared by value. Strings and other types are compared by their text form.
- **The desktop runner pressed keys into the wrong window.** Input goes to whatever has
  focus. Start the game in front, and click its window as the first step if needed.
- **`log_errors` full of driver noise.** Pass `--ignore-pattern` with a regular expression
  for lines that are known noise on this machine, and say that you did.
- **Mouse capture in first-person games.** Add `"free_mouse": true` to a Godot scenario so
  the test does not take the mouse away from someone using the computer.
- **A timeout is not a pass.** `timed_out: true` means the game never reached the end of the
  route. Look at the last screenshot and the log.

## Version notes

Last verified: 2026-12-20 with Godot 4.8 stable on Linux (OpenGL renderer) and Python 3.13.

- `godot_playtest.py`: Python 3.10+, standard library only. The autoload is GDScript for
  Godot 4; Godot 3 is not supported.
- `desktop_playtest.py`: mss 9+ and pynput 1.7+. Verified on Linux under X11. Windows and
  macOS use the same libraries but were not run here; macOS needs screen-recording and
  accessibility permission for the terminal.
