#!/usr/bin/env python3
"""Pace tracker for weekly / 5-hour Claude usage limits. Stdlib only.

Claude cannot see real limits, so you record readings from /usage:
  pace.py init --reset-weekday 3 --reset-hour 14      # weekday: 0=Mon..6=Sun, local time
  pace.py set --weekly 23 [--session 40 --session-minutes 75]
  pace.py status [--brief]
Data lives in ~/.claude/token-management/state.json
"""
import argparse, json, os, sys
from datetime import datetime, timedelta

DIR = os.path.join(os.path.expanduser("~"), ".claude", "token-management")
FILE = os.path.join(DIR, "state.json")
SESSION_H = 5.0


def load():
    try:
        with open(FILE, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save(s):
    os.makedirs(DIR, exist_ok=True)
    with open(FILE, "w", encoding="utf-8") as f:
        json.dump(s, f, indent=2)


def last_reset(now, weekday, hour):
    d = now.replace(hour=hour, minute=0, second=0, microsecond=0)
    d -= timedelta(days=(d.weekday() - weekday) % 7)
    return d - timedelta(days=7) if d > now else d


def ideal_fraction(now, start, weights):
    """Share of the weekly budget that should be spent by `now` (hourly integration)."""
    total = sum(weights) * 24.0
    acc, t = 0.0, start
    while t < now:
        step = min(timedelta(hours=1), now - t)
        acc += weights[t.weekday()] * step.total_seconds() / 3600.0
        t += step
    return acc / total


def cmd_init(a, s):
    s["reset_weekday"], s["reset_hour"] = a.reset_weekday, a.reset_hour
    s.setdefault("weights", [1, 1, 1, 1, 1, 1, 1])
    if a.weights:
        w = [float(x) for x in a.weights.split(",")]
        if len(w) != 7 or sum(w) <= 0:
            sys.exit("--weights needs 7 comma-separated numbers (Mon..Sun)")
        s["weights"] = w
    save(s)
    print("saved:", {k: s[k] for k in ("reset_weekday", "reset_hour", "weights")})


def cmd_set(a, s):
    now = datetime.now()
    r = {"ts": now.isoformat(timespec="minutes"), "weekly": a.weekly}
    if a.session is not None:
        r["session"] = a.session
        r["session_minutes"] = a.session_minutes
    s["last"] = r
    save(s)
    print("recorded:", r)


def cmd_status(a, s):
    if "reset_weekday" not in s:
        print("token-management: not configured. Run: pace.py init --reset-weekday N --reset-hour H")
        return
    last = s.get("last")
    if not last:
        print("token-management: no reading yet. Ask the user for weekly % from /usage, then run pace.py set --weekly X")
        return
    now = datetime.now()
    start = last_reset(now, s["reset_weekday"], s["reset_hour"])
    w = s["weights"]
    rd = datetime.fromisoformat(last["ts"])
    age_h = (now - rd).total_seconds() / 3600.0
    if rd < start:
        print("token-management: last reading is from BEFORE the weekly reset. Ask the user for a fresh /usage value.")
        return
    ideal = ideal_fraction(rd, start, w) * 100  # compare at the time of the reading
    used = last["weekly"]
    diff = used - ideal
    days_left = max((start + timedelta(days=7) - now).total_seconds() / 86400.0, 0.01)
    per_day = (100 - used) / days_left
    if diff > 10:
        verdict = "AHEAD of pace: slow down (cheaper model, shorter outputs, no big agent fan-outs)"
    elif diff < -15 and now - start > timedelta(days=1):
        verdict = "BEHIND pace: budget is going unused, you can spend more on valuable work"
    else:
        verdict = "ON TRACK"
    lines = [
        f"week: {used:.0f}% used at reading (ideal {ideal:.0f}%, diff {diff:+.0f}); {days_left:.1f} days left, ~{per_day:.1f}%/day available",
        f"verdict: {verdict}",
    ]
    if age_h > 6:
        lines.append(f"note: reading is {age_h:.0f}h old, ask the user for a fresh /usage value")
    if "session" in last and age_h < SESSION_H:
        sm = last.get("session_minutes") or 0
        elapsed = min(sm + age_h * 60, SESSION_H * 60)
        share = elapsed / (SESSION_H * 60) * 100
        if last["session"] > share + 20:
            lines.append(f"5h session: {last['session']:.0f}% used after ~{elapsed:.0f} min (even pace {share:.0f}%). Burning fast.")
        else:
            lines.append(f"5h session: {last['session']:.0f}% used after ~{elapsed:.0f} min, OK")
    print("\n".join(lines[:2] if a.brief and "AHEAD" not in verdict and "BEHIND" not in verdict else lines))


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("init")
    i.add_argument("--reset-weekday", type=int, required=True)
    i.add_argument("--reset-hour", type=int, required=True)
    i.add_argument("--weights")
    st = sub.add_parser("set")
    st.add_argument("--weekly", type=float, required=True)
    st.add_argument("--session", type=float)
    st.add_argument("--session-minutes", type=float, default=0)
    q = sub.add_parser("status")
    q.add_argument("--brief", action="store_true")
    a = p.parse_args()
    {"init": cmd_init, "set": cmd_set, "status": cmd_status}[a.cmd](a, load())


if __name__ == "__main__":
    main()
