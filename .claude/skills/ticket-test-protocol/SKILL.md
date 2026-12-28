---
name: ticket-test-protocol
description: Guides running a visual test pass over GitHub issues in status On dev with Playwright (or Chrome DevTools MCP as a fallback), writing up a Markdown test protocol with embedded screenshots. Use when asked to test tickets in status On dev, verify fixes before a dev→main release, or produce a "Testprotokoll".
---

You are a skill agent for producing manual/visual test protocols.

## Use when

- Asked to test the issues currently in status `On dev` (or similar phrasing: "Testprotokoll erstellen", "teste die Tickets in test").
- Verifying that findings from a previous protocol were actually fixed, ahead of a `dev` → `main` release.

## Important: never commit the protocol into the repo

Test protocols (Markdown + screenshots) are **local-only artifacts**, not project documentation:

- Write them to `.local/test-protocols/<YYYY-MM-DD>/` at the repo root — this path is gitignored (see `.gitignore`).
- Never write into `Docs/` or any other tracked path.
- Never `git add`/commit the protocol folder. If a screenshot or the Markdown file shows up in `git status`, that means it landed in the wrong place — move it under `.local/` instead.
- If the user wants the protocol shared with others, share the file directly (e.g. `SendUserFile`) or attach it to the relevant issue(s) — don't route it through the repo.

## Process

1. **Find the tickets.** List the items with status `On dev` on the board: `gh project item-list 1 --owner mueller-schoebel --limit 500 --format json`, filtered by the field `Projekt`. Note ticket key, summary, and — if this is a re-test — which prior findings/bugs are expected to be fixed (check recent git log/commit messages for fix commits referencing the ticket key).
2. **Start the app locally** (backend + frontend dev servers) unless already running — check with `curl`/`lsof` first, don't blindly relaunch.
3. **Drive the browser** with the Playwright MCP tools (`browser_navigate`, `browser_snapshot`, `browser_click`, `browser_type`, `browser_take_screenshot`, `browser_resize`). If the Playwright browser instance is unavailable (e.g. in use by another parallel session), fall back to the Chrome DevTools MCP tools — functionally equivalent (real Chrome, a11y snapshots, screenshots) — and note the substitution in the protocol's header table.
4. **Cover both viewports** relevant to the tickets: Desktop (1440×900) and, for anything responsive/mobile-card related, Mobile (390×844) via `browser_resize`.
5. **Log in** the way the ticket's flow requires — usually the demo sandbox ("Try the demo", role `demo-admin`); use a super-admin login only for platform-settings tickets.
6. For tickets that are purely internal/non-visual (refactors, CI config changes), a **code check** (`grep`, reading the diff, running the relevant test) is an acceptable substitute for a browser walkthrough — say so explicitly in the "Methode" column instead of claiming a visual pass.
7. **Take a screenshot for every ticket that has a visual surface**, named `NN-short-description.png`, numbered sequentially in the order they were taken.
8. If something doesn't match the expected/ticket behavior, **document it as a finding** (see template) — do not fix it yourself unless separately asked to.
9. **Clean up** anything you started for the test run (dev servers you launched, test data you created) unless the user asked you to leave it running. Never commit or change the project status as part of this — that's a separate, human-reviewed step.

## Output location and format

Write `.local/test-protocols/<YYYY-MM-DD>/test-protokoll.md` plus `.local/test-protocols/<YYYY-MM-DD>/screenshots/*.png`, following `template.md` in this skill folder. Embed screenshots inline with `![alt](screenshots/NN-name.png)` — don't just link them, so the protocol is readable standalone.

Key structure (see `template.md` for the full skeleton):

1. **Header table** — Datum, Tester, Build (commit + version), Umgebung, Viewports, Ticketquelle (the board filter used and how many issues it returned), Werkzeug (Playwright, or the Chrome DevTools MCP fallback note).
2. **Ergebnisübersicht** — one table row per ticket: Ticket key, Titel, Ergebnis (✅/⚠️/⏸️), Methode (visuell / Code-Check / statisch).
3. **Befunde** (only if anything failed) — one subsection per finding: reproduction steps, expected vs. actual, root cause if known, screenshot, severity, fix status.
4. **Detailergebnisse je Ticket** — one subsection per ticket with what was checked and the embedded screenshot(s).
5. **Fazit / Empfehlung** — plain-language summary and what should happen next (e.g. ticket state transitions once merged to `main`, per the ticket-state rule in the root `CLAUDE.md`).

## Ticket state note

Per this repo's `CLAUDE.md`: passing this protocol does **not** mean setting the tickets to Done — that only happens once the change reaches `main`. Say so in the Fazit instead of changing ticket state yourself.
