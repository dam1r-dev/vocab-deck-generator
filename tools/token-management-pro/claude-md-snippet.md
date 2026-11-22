<!-- token-management-pro:start -->
## Token management (global, every session)

- Weekly limit is the main constraint: spend it evenly (~1/7 per day), end the week near 100%, never burn most of it in the first days, never leave a large remainder.
- At the start of every session, use the `token-management-pro` skill: run its `pace.py status --brief`, ask for a fresh `/usage` reading if it is missing or stale, and report the verdict in ONE line.
- If AHEAD of pace: work cheaper (concise answers, targeted file reads, no needless parallel agents, ask before expensive tasks).
- If BEHIND pace or tokens are left over: remind me once per session and suggest valuable heavier work.
- In long sessions give a short heads-up when the 5-hour window is being burned fast. Be brief, never block me.
<!-- token-management-pro:end -->
