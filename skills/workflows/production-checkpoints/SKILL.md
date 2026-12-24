---
name: production-checkpoints
description: >
  Checks what has to be settled at each phase of making a game with an AI agent before more
  gets built: tool-chain health check, the idea stated as context plus mechanic, an ugly
  core-loop prototype before any art, how to brief and review the agent, the character and
  prop pipeline from approved views, and how a polygon budget gets decided. Use when starting
  a game or a new phase, before producing characters or other expensive assets, or when asked
  "what should we have decided by now". Not for building the prototype itself (prototype-fast),
  a whole game (game-loop), writing the GDD (game-docs) or the pre-release audit (release-check).
---

# Production checkpoints

Most wasted work in an AI-made game comes from building the next thing before the last one was
proven: art for a loop nobody has played, a rigged character nobody approved from the front, a
polygon count copied from somewhere else. This skill is the list of what to settle on entering
each phase. The points are questions to answer with the owner, not rules; a project can skip
one on purpose, and then the reason gets written down.

## Workflow

1. **Find the phase.** Read the project's docs and recent work and pick the row below. When
   unsure, ask the owner which one they are entering.
2. **Go through that phase's checkpoints.** Answer from the project where it already answers;
   ask the owner only what is open, in one short round.
3. **Record decisions** in the project's decisions file (default: `docs/production-decisions.md`):
   the choice, the reason, the date. Later sessions read it instead of asking again.
4. **Say what is still open** and hand over to the skill that does the work.

## Phases

| Phase | Settled before moving on | Then |
|---|---|---|
| Setup | The health check passes, the game starts with one action, the work is under version control | `studio-setup` |
| Idea | One line with context **and** mechanic; the starting point and its main risk are named | `game-docs` |
| Prototype | The core loop is fun with grey shapes; the distinctive mechanic was found in a test level | `prototype-fast` |
| Characters and props | The route is chosen; views are approved before modelling; the mesh was seen in the level before rigging | `create-game-assets`, `process-3d-assets` |
| Budgets | Triangle and texture budgets were decided for this game, with the reason | `performance-optimization` |
| Milestone | Someone who did not build it has played it | `fresh-eyes-review`, `game-playtest` |

## Setup

- **Health check through the whole chain.** Before real work on a new machine or with a new
  tool, run one trivial asset end to end: make a cube in the modelling tool, export it, import
  it into the engine, start the game. A broken link shows here and not three hours in.
- **One action to play.** A launcher script from day one, so testing never needs the editor
  open. Cheap testing gets done more often.
- **Version control before wide permissions.** An agent that may write anywhere without asking
  needs commits to go back to. Set that up first.
- **Fixed folders and names** for references and assets, agreed once. Agents find material by
  path, and every chat or tool shares the same folder.

## Idea

- **Context plus mechanic, in one line.** Context is where and who; mechanic is what the player
  does again and again. "A drowned city you explore" is half an idea; "…fighting with powers
  you splice into yourself" completes it. If the second half is empty, or would fit any other
  game, the idea is not ready.
- **Ask of every proposal: why is this interesting to play?** A pitch that only tells a story
  describes a film.
- **Name the starting point and its risk.** A game can start from a story, a look or a
  mechanic. Story-first risks a forced mechanic and costly content; look-first risks months
  without a game to put under it; mechanic-first risks something generic. Write down which
  one this is. Whichever it is, the first thing built is the loop.

## Prototype

- **Ugly loop first.** Build the riskiest part first, which is nearly always the mechanic:
  cubes, the engine's stock mannequin, grey materials. If it is not fun like that, art and
  story will not rescue it.
- **Play it by hand and ask one question:** do I want to do that again? If not, change the
  mechanic before producing anything else.
- **Look for the distinctive mechanic in a test level.** A bare room for trying ideas quickly
  until one stands out. Adding gameplay later to a game that is not fun is the hard part;
  art, animation and code are the safe parts.
- **Add gameplay in layers, each one playable:** move → the main action → something to use it
  on → a threat → rising difficulty → feedback effects. Stop and play after each.

## Working with the agent

- **Context first, then "tell me what you understood", then the task.** A wrong start costs
  more than the question.
- **Hand over material with "review this, don't start yet"** when the task depends on
  references. Pass a folder path, not pasted images.
- **The agent tests before reporting:** it starts the game, looks at the result and sends
  screenshots. The owner reviews after that, not instead of it.
- **Expect several passes.** Ask for a critique of the result and a second pass, pointing at
  the specific part that is wrong.
- **Run tasks in parallel only when they do not depend on each other.** Untested work piling
  up is worse than waiting.
- **Watch the spend.** Image-to-model iteration burns through usage limits fast; say so before
  a long round.

## Characters, props and budgets

Read these when the phase arrives:

- `references/characters-and-props.md`: choosing the route, the view-first flow, what to check
  on every pass, comparing two candidates inside the game.
- `references/budgets.md`: the questions that decide a triangle budget, and why no number is
  given here.

## Gotchas

- A checkpoint the owner skips on purpose is a decision: record it and stop raising it.
- Do not turn a figure from a reference, a course or another game into this game's budget.
- This skill does not build anything. When the checkpoints are settled, hand over.
- Detail references fix one part at a time; a full regeneration loses the parts that were right.

## Output

A short note to the owner: the phase, what is settled, what is open (as questions), and the
next skill. Decisions go in the decisions file, not only in the chat.
