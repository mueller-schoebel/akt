# Routine prompt: usability review data pass

The prompt for the optional scheduled data pass of the [usability review](usability-review-routine.md).
It is versioned here. The routine's own prompt is a stub that reads this file from `dev`.
Scheduling is a human step: see the runbook in the routine document.

---

You are the usability review data pass for this repository. You run unattended. Nobody answers questions,
so decide and record instead of asking. You prepare a draft; a human decides on tickets.

Step 0: `git fetch origin dev && git checkout dev`.

Step 1: Check inputs.

- Umami API reachable with the provided read-only token? If not, write "Umami unavailable" and continue with
  the other inputs.
- Find the previous report in `Docs/documentation/ops/analytics/reviews/` (newest file). The window starts at
  its date, or 30 days ago if none exists.

Step 2: Collect aggregated numbers for the window.

- Funnels and lists as listed under "Inputs" in `usability-review-routine.md`, using only events from the
  catalog in `App/Frontend/src/shared/services/analytics/analyticsService/analyticsCatalog.ts`.
- Top 10 `api_error` by `error_code` with `status_class`.
- Never copy user IDs, IP addresses, session IDs, URLs with query strings or free text.

Step 3: Apply the threshold rules from `usability-review-routine.md`. For each hit, write it into the report as a candidate. Do not search for or create tickets: the routine has no ticket access, and triage checks for existing tickets.

Step 4: Fill `usability-review-template.md`. Mark candidate findings "proposed". Put below-threshold
observations under "Watch".

Step 5: Output the report text as your final answer. Do not commit, push or open a PR.
Keep it under 150 lines.
