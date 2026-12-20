---
name: fresh-eyes-review
description: >
  Gets a second opinion on game work from a reviewer that did not make it: a QA pass that
  plays the build cold, an art-direction pass that compares assets with the agreed style, or
  a code pass on a large change, each run as a separate agent with only the brief and the
  result. Use after a milestone, before showing work to the owner, when "it works for me" needs
  checking, or when asked for an independent review. Not for running the playtest itself
  (game-playtest, web-game-playtest) or the pre-release audit (release-check).
---

# Fresh-eyes review

Whoever built something knows how it is meant to work, and tests it that way. A reviewer that
starts from the player's side finds what the builder walks around. This skill sets up that
second reviewer and keeps it independent.

## Workflow

1. **Pick the review that fits.** One is usually enough.

   | Review | Reviewer gets | Reviewer answers |
   |---|---|---|
   | QA | The build, how to start it, the one-paragraph pitch | Can a new player start, understand the goal and reach an ending? What broke? |
   | Art direction | The style file and art-direction brief, the new assets, an in-game screenshot | Which assets fit, which drift, and how |
   | Code | The diff, the feature's intent, how to run the tests | Bugs, risky edge cases, anything untested |

2. **Start a separate agent** with the host's subagent or delegation tool. Without one, open
   a new session, or ask the owner to. A reviewer that shares your conversation is not fresh.
3. **Give it only what a newcomer would have.** The brief, the result and how to run it. Leave
   out your plan, your reasoning, what you already fixed and what you expect it to find.
   Copy this and fill the brackets:

   ```text
   You are reviewing a game you did not make. Do not fix anything.
   Game: [one-paragraph pitch]. Start it with: [command].
   Review: [QA | art direction | code].
   Use [game-playtest or web-game-playtest | the style file at docs/art | the diff at ...].
   Report: what you did, what you saw, each problem with steps to reproduce and a
   screenshot or file and line, ordered by how much it hurts a player. Say what you could
   not check.
   ```

4. **Read the report as evidence.** Reproduce each problem before acting on it. A reviewer can
   misread a feature as a bug; when that happens the feature was not clear enough, which is
   also a finding.
5. **Tell the owner what the review found,** including what you decided not to change and why.
   Then fix, and replay the reviewer's route yourself.

## Verify

The reviewer's report names things you did not tell it, each problem you acted on was
reproduced first, and the owner has seen the findings you set aside.

## Gotchas

- **The reviewer praises everything.** Its prompt asked for an opinion. Ask for problems with
  reproduction steps, and for what it could not check.
- **It "reviewed" without running the game.** A QA report with no screenshots or steps was
  written from the code. Send it back with the playtest skill named.
- **You briefed it on the tricky part.** Then it tested the part you already worried about.
  Brief it like a player who just downloaded the game.
- **Reviewing every small change.** A second agent costs time and tokens. Use it at
  milestones and before the owner sees the work.
- **Acting on a finding without reproducing it.** Fixes for a bug that does not exist add
  real ones.

## Version notes

Last verified: 2026-12-20.

- Subagent support differs by host. Codex and Claude Code both delegate to subagents; in a
  host without them, a new session with the prompt above does the same job.
