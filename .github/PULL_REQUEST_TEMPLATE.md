## Title

Use Conventional Commits: `type(scope): summary` (the title becomes the squash commit and the changelog entry).

## Issue

Refs #<!-- issue number -->

## Goal and context

<!-- What changes and why? Link the acceptance criteria from the issue. -->

## Scope of changes

-

## Test evidence

<!-- Which commands did you run, and what was the result? e.g. `make test`, `make lint`, `make agent-run TARGET=...` -->

Report every gate as pass or fail and paste the relevant output for failures. Name gates you skipped or did not run, and why. Tick a box only if the gate really passed.

- [ ] `make lint` passes
- [ ] `make test` passes (new behaviour and bug fixes have tests)
- [ ] Documentation updated where behaviour, setup or contributor workflow changed

## Definition of Done

- [ ] Global DoD ([DOD-global](Docs/dods/DOD-global.md)) reviewed
- [ ] Backend / frontend DoD reviewed (if affected)
- [ ] Security DoD reviewed: no secrets, validated inputs, auth checked (if affected)
- [ ] PR and release DoD ([DOD-pr-release](Docs/dods/DOD-pr-release.md)) reviewed

## AI involvement

- **Written by an agent** (code, tests, docs, PR text; or "none"):
- **Checked by a human** (what exactly; or "nothing yet"):
- **Gates, thresholds or rules loosened** (what and why; or "none"):

## Open risks and known limitations

<!-- Anything reviewers should know, or write "none". -->

## Personal data

- [ ] No personal data of customers, donors or other people in code, tests, fixtures, logs or screenshots
