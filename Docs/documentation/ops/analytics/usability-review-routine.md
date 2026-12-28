# Usability review routine (AT-271)

How usability data turns into backlog work. Part of Epic AT-264.

Related documents:

- Event catalog, privacy and allowlist: Usability tracking concept
- How events are emitted and how to add one: [Usability tracking frontend](usability-tracking-frontend.md)
- Review template: [Usability review template](usability-review-template.md)
- Agent prompt for the data pass: [Usability review routine prompt](usability-review-routine-prompt.md)
- Audit framework (AT-300): Audit triage and
  audit reports

## Status

Tracking is implemented behind a feature flag (AT-267/268/269). Umami is not running yet (AT-266).
Until it runs, the routine has no event data. The first review uses `api_error` codes from backend logs
and user feedback only, and records that the Umami inputs are missing.

## Cadence and owner

| Item       | Value                                                                                                                       |
| ---------- | --------------------------------------------------------------------------------------------------------------------------- |
| Cadence    | Monthly, in the first week of the month. Weekly from 1 November to 24 December (event season).                              |
| Owner role | Product owner (maintainer). Runs the review, decides tickets.                                                               |
| Data pass  | Optional scheduled agent (see [Runbook](#runbook-scheduling-the-agent-data-pass)). Produces a draft; never creates tickets. |
| Duration   | 30 minutes. 60 minutes in the first session of the season.                                                                  |
| Storage    | One report per run, `Docs/documentation/ops/analytics/reviews/YYYY-MM-DD.md` (folder created with the first report).        |

## Inputs

1. **Umami dashboards** (window: since the last review):
   - Page views per admin screen.
   - Funnels: `form_opened` -> `form_submitted` -> `form_succeeded` per `form`;
     `draw_started` -> `draw_completed` / `draw_failed`; `export_started` -> `export_completed` / `export_failed`.
   - List usage: `list_searched`, `list_filtered`, `list_paginated`, empty results.
2. **Top `api_error` codes**: top 10 `error_code` by count, with `status_class`. Compare with the last review.
3. **Feedback**: support mails, notes from the maintainer, results of moderated sessions (see below).
4. **Previous report**: open findings and tickets from the last review.

Only aggregated numbers enter the report. No user IDs, no free text from users, no production customer data
(see the forbidden list in the concept, section 3.4).

## Questions to answer

1. Which form or flow has the largest drop between `opened` and `succeeded`? Is it new since the last review?
2. Which `error_code` values are new or grew the most? Are any shown without a specific translation
   (generic `validation_error`, `not_found`, HTTP fallback)?
3. Do draws fail or get re-run (`is_rerun = true`) more than before?
4. Which admin screens are never used? Which list searches return empty results often?
5. Does the feedback confirm or contradict the numbers?
6. Did the changes from earlier usability tickets move their metric? Close or re-open accordingly.

## Threshold rules

A finding becomes a ticket when at least one rule holds. Small samples (fewer than 20 starts of a flow in the
window) only produce a ticket when feedback confirms the problem.

| Rule                   | Threshold                                                                                          | Priority                                  |
| ---------------------- | -------------------------------------------------------------------------------------------------- | ----------------------------------------- |
| Funnel drop            | A flow completes below 70 %, or drops by 15 percentage points against the last review              | Medium                                    |
| Draw or export failure | Any `draw_failed` or `export_failed` without a known cause                                         | High                                      |
| New error code         | An `error_code` new in the top 10, or one that doubled                                             | Medium                                    |
| Generic error shown    | A generic code or HTTP fallback in the top 10 (missing specific `error_code`, AGENTS.md section 5) | Medium                                    |
| Confirmed feedback     | The same problem reported by two or more users, or seen in a moderated session                     | Medium                                    |
| Unused screen          | No page views for two reviews in the season                                                        | Low (question for the backlog, not a fix) |

Below threshold: record it in the report under "Watch" and check it at the next review.

## Outputs

- **Report** from the [template](usability-review-template.md), stored as described above, merged via PR.
- **Jira tickets**: project AT, type Task (Bug for a defect), label `usability`, plus `usability-review`.
  The description names the rule, the numbers, the window and links the report. Parent: Epic AT-264 until a
  follow-up usability Epic exists.
- **Duplicates**: search `labels = usability AND statusCategory != Done` first. Add a comment with the new
  numbers instead of a new ticket.
- **Event gaps**: if a question cannot be answered because an event is missing, create a ticket with label
  `usability-tracking` to add it to the catalog.

## Link to the audit rotation (AT-300, AT-307)

The monthly review and the usability major audit (AT-307) do different jobs and do not repeat each other.

|          | Usability review (this routine)                  | Usability major audit (AT-307)                                                                           |
| -------- | ------------------------------------------------ | -------------------------------------------------------------------------------------------------------- |
| Question | What do the numbers and feedback say this month? | Is the admin UI usable against a checklist (heuristics, a11y, flows)?                                    |
| Input    | Umami, `api_error`, feedback                     | Test environment, checklist, review reports                                                              |
| Rhythm   | Monthly or weekly in season                      | In the AT-300 rotation, once the test environment is ready                                               |
| Output   | Tickets with label `usability`                   | Audit Epic `Audit <YYYY-MM> usability` per audit triage |

Rules:

- The major audit reads the review reports since its last run as an input. It does not recount the metrics.
- A review finding that is already a ticket is not raised again by the audit; the audit links it.
- An audit finding that needs a metric to prove the fix gets an event or funnel added here (label
  `usability-tracking`).
- The rotation itself lives in
  major-audit-routine-prompt.md.
  This routine does not change it.

## Moderated sessions

Plan 3 to 5 sessions with real admin users per season (screen sharing, thinking aloud, 30 to 45 minutes).

- Tasks: create a prize with donor, assign winning numbers, run a draw, export the tax report.
- Record observations only, no recording of the screen without written consent, no customer data on screen
  (use the demo organisation).
- Results go into the next review report under "Feedback" and count for the "Confirmed feedback" rule.

## Runbook: scheduling the agent data pass

The data pass is optional. The human owner schedules it; agents do not create or change routines.

1. Requires Umami running (AT-266) and a read-only Umami API token stored as a routine secret.
   Without it, skip the routine and run the review by hand.
2. Create a scheduled routine with cron `0 6 2 * *` (UTC, the day after the monthly major audit).
   In season, add a second routine with `0 6 * 11,12 1` (Mondays) and disable it after 24 December.
3. Use this stub as the routine prompt:
   `Read Docs/documentation/ops/analytics/usability-review-routine-prompt.md from origin/dev and follow it.`
4. Give it read access to the repo and Jira (search only). It needs no write access to Jira.
5. Check the first run's output against the template, then keep the schedule.
6. Changing the prompt file on `dev` changes the routine. Do not edit the routine prompt itself.

## Acceptance (AT-271)

- [x] Documentation merged (this file, template, prompt, DoD line in `Docs/dods/DOD-frontend.md`).
- [ ] First review held (human; can run without Umami, see Status).
- [ ] At least one improvement ticket derived from the data.
