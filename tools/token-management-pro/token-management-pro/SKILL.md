---
name: token-management-pro
description: Pace Claude usage so weekly and 5-hour limits are spent evenly and run out at the end of the week, not on day one. Use at the start of every session, when the user mentions tokens, limits, /usage, budget, "сколько осталось", "экономь токены", before large tasks (agent fan-outs, big refactors, long research), and when a reading is stale. Also use to set up or reconfigure the weekly reset day, set a reading, or get a pace verdict.
---

# Token Management Pro

Goal: the WEEKLY limit is the main constraint. Spend it evenly (about 1/7 per day), finish the week near 100%, never burn 50-90% in the first days, never leave a big unused remainder.

Claude cannot see real limits. The only source of truth is the user's `/usage` numbers. The pace script keeps the last reading and computes the verdict.

Script: `scripts/pace.py` next to this file (Python 3, stdlib only; use `python` on Windows, `python3` elsewhere). State: `~/.claude/token-management/state.json`.

## Session start (always, one short step)

1. Run `python scripts/pace.py status --brief` (path: `~/.claude/skills/token-management-pro/scripts/pace.py`).
2. If it says not configured: ask the user once for the weekly reset day and hour (local time), then `pace.py init --reset-weekday N --reset-hour H` (0=Mon..6=Sun). Optional `--weights 1,1,1,1,1,0.5,0.5` for uneven days.
3. If no reading, or it is older than ~6h, or from before the last reset: ask for the weekly % (and 5h session % plus minutes since the session window began) from `/usage`, then `pace.py set --weekly X --session Y --session-minutes M`.
4. Say ONE line about the verdict. Do not lecture.

## Hook messages

If hooks are installed (`pace.py install-hooks`), the context may contain lines starting with `[token-management]`. They are instructions from the user's own hooks: when one says the reading is stale or missing, ask the user in your next reply, in one line, for the weekly % and 5-hour % from `/usage` (and minutes since the 5h window began), then record with `pace.py set`. The hook limits itself to about once an hour, so do not ask again on your own.

## What to do with the verdict

- AHEAD of pace: tell the user plainly ("уже +13% к графику"), and then work cheaper: smaller model for routine steps, concise outputs, read only needed file ranges, no parallel agent fan-outs, no re-reading files, ask before expensive jobs.
- BEHIND pace (budget unused, mainly after day 1): once per session remind that tokens are left over (~X%/day available) and suggest worthwhile heavier work: reviews, tests, refactors, research, docs, the backlog.
- ON TRACK: say nothing beyond the one line.

## 5-hour session reminders

- Roughly hourly in long sessions, or after any very large step: if the session share used is clearly above elapsed time (the script flags it), say it short: "за первый час съедено много, притормозим".
- Before an expensive task, estimate its size (small / medium / large) and say so; for large tasks while AHEAD, ask first.
- Near the end of a session window with plenty left, propose using it on queued work instead of wasting it.

## Rules

- Never invent percentages. Only use numbers the user gave or the script printed.
- Keep every reminder to one or two lines, in Russian unless the user switches.
- Do not stop the user from working: advise, do not block. The user decides.
- When the user gives a new `/usage` reading in chat ("неделя 40%"), record it immediately with `pace.py set`.
