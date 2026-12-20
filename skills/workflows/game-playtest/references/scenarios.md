# Scenario steps

A scenario is a JSON file: `{"steps": [ ... ]}`. Steps run in order. A step whose check does
not hold is recorded under `failures` and the run continues.

## Godot (`godot_playtest.py`)

| Step | Does |
|---|---|
| `{"scene": "res://levels/one.tscn"}` | Change scene |
| `{"wait": 1.5}` | Wait seconds |
| `{"action": "jump", "hold": 0.2}` | Press an Input Map action |
| `{"key": "W", "hold": 1.0}` | Press a key |
| `{"click": [640, 360], "button": "left"}` | Click at window coordinates |
| `{"move": [400, 300]}` | Move the mouse |
| `{"screenshot": "start"}` | Save a PNG |
| `{"expect": "/root/Main/Player"}` | Fail unless the node exists |
| `{"call": "/root/Main", "method": "score", "equals": 1}` | Call a method; fail unless it returns that. Without `equals` the value is only recorded |
| `{"get": "/root/Main/Player", "props": ["position", "health"]}` | Read properties into the report |
| `{"actions": true}` | List the Input Map actions |
| `{"lit": [x, y, z], "min": 0.3}` | Brightness (0 to 1) where that 3D point lands on screen; also `max`, and `min_increase` since the last measurement of the same point |
| `{"overlaps": true, "margin": 0.01}` | Fail when moving physics bodies pass through others, or nodes in the `check_overlaps` group intersect |
| `{"sound": "drawer", "within": 0.5}` | Fail unless an audio stream with that name started since the previous step |
| `{"log": "text"}` | Mark the report |
| `{"quit": true}` | Finish early |

Top-level options next to `steps`:

- `"budget": {"fps_min": 50, "hitches_max": 3, "warmup": 3.0}` turns frame timings into
  failures when they are missed.
- `"free_mouse": true` releases the mouse every frame during the run.

Find node paths by opening the scene file or with a `get` step on `/root`. Find action names
with `{"actions": true}`.

## Any executable (`desktop_playtest.py`)

| Step | Does |
|---|---|
| `{"wait": 1.5}` | Wait seconds |
| `{"key": "space", "hold": 0.1}` | Press a key: a character, or a name such as `enter`, `esc`, `up`, `f5`, `shift` |
| `{"text": "hello"}` | Type text |
| `{"click": [640, 360]}` | Click at monitor coordinates; `"button": "right"` for the right button |
| `{"move": [400, 300]}` | Move the mouse |
| `{"screenshot": "menu"}` | Save a PNG of the monitor or `--region` |
| `{"expect_changed": "menu"}` | Fail when the screen still looks like that earlier screenshot |
| `{"expect_running": true}` | Fail when the game process has exited |

`expect_changed` is how this runner proves an input had an effect: take a screenshot, press,
wait, and expect the screen to differ. On a scene that animates by itself it proves nothing;
pause the game or capture a `--region` that only the input can change.
