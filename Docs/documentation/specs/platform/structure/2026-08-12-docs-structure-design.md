# Docs Structure Formalization & Enforcement — Design

**Date:** 2026-08-12
**Branch:** `chore/formalize-project-structure` (continuation of the code
structure work)
**Status:** Approved design, pending implementation plan

## Purpose

`Docs/` (215 markdown files) has grown inconsistently: some topics are grouped
by domain, others by tech layer, others flat; folder naming mixes PascalCase
(top level: `Architecture/`, `DevOps/`, `Guides/`) with kebab-case (everywhere
else: `ci-cd-optimization/`, `component-refactoring/`); several directories
have grown past the point of being scannable at a glance (`Guides/` has 12
subfolders, `Documentation/Specs/` has 15 files).

This formalizes a small set of structural rules — sibling-count limits and a
single naming convention — and enforces them with a new CI-gating check
script, mirroring the code-structure work
([2026-08-08-project-structure-design.md](2026-08-08-project-structure-design.md)).

**Non-goal:** content cleanup (deduplication, staleness, merging near-duplicate
topics) is explicitly out of scope. This is a structure-only pass; content
issues surfaced along the way are noted for a separate follow-up, not fixed
here.

## Precedent and why this differs from the code decision

The frontend code-structure design deliberately *rejected* a sibling-count
limit, because canonical type-grouped folders (`shared/services/` with 13
domains, `screens/` with 8) are natural flat collections that a count gate
would force into artificial buckets.

`Docs/` is different: it isn't type-grouped by a fixed, bounded set of
categories — it's topic-grouped, and topics accumulate without bound over
time. A sibling limit here isn't fighting a natural flat collection; it's the
mechanism that forces topic drift to get organized into sub-topics before it
becomes unscannable. Hence the two projects reach opposite conclusions by
design, not inconsistently.

## Structure rules

- **DOC-1 — File limit.** A directory under `Docs/` contains at most 5 `.md`
  files directly inside it (not counting files in subdirectories).
- **DOC-2 — Folder limit.** A directory under `Docs/` contains at most 5
  direct subdirectories.
- **DOC-3 — Naming.** All directory and file names under `Docs/` are
  kebab-case (lowercase, hyphen-separated). This includes today's PascalCase
  top-level folders (`Architecture/` → `architecture/`, `DevOps/` → `devops/`,
  `DoDs/` → `dods/`, etc.) and any PascalCase filenames.
- **Exception marker.** A `.docs-structure-ignore` file placed directly in a
  directory exempts that directory from DOC-1/DOC-2 (not DOC-3). Its contents
  must state the reason (free text), analogous to frontend's
  `.structure-ignore`. Expected to be rare — a last resort, not a routine
  escape hatch.

DOC-1/DOC-2 apply per-directory, independently (a directory can have up to 5
files *and* up to 5 subfolders at the same time — 10 total entries).

## Scope

All of `Docs/` (`Docs/Documentation/`, `Docs/Guides/`, `Docs/DoDs/`,
`Docs/Licensing/`). Does not touch `ProjectPraktikum/` (separate team's
process docs, explicitly out of bounds per `.agents/AGENTS.md` §7) or docs
living outside `Docs/` (e.g. root `README.md`, `.agents/AGENTS.md`,
`.github/agents/**`).

## The checker (tooling)

**`App/Frontend/scripts/check-docs-structure.js`** — new script, styled after
the existing `check-markdown-lengths.js` (which already walks `Docs/` from
this location): grouped `❌` output, non-zero exit on any violation, honors
`.docs-structure-ignore`.

**Wiring:** a new step in `App/Frontend/package.json`'s `lint:docs` script and
a corresponding CI step in `.github/workflows/tests.yml`, alongside the
existing `lint:docs` / `lint:docs:links` steps. Hard gate, like the code
structure checkers.

## Current violations (inventory to fix)

**DOC-1 (files):**

| Directory | Files |
|---|---|
| `Documentation/Specs` | 15 |
| `Documentation/DevOps/github-actions/troubleshooting` | 7 |
| `Documentation/Architecture` | 7 |
| `Guides/Testing/fundamentals` | 6 |

**DOC-2 (folders):**

| Directory | Subfolders |
|---|---|
| `Guides` | 12 |
| `Documentation/Strategy` | 8 |
| `Documentation` | 7 |
| `Documentation/Specs/donator` | 6 |

**DOC-3 (naming):** all top-level `Docs/Documentation/*` and `Docs/*` folders
are PascalCase; fixing DOC-3 is a repo-wide rename pass.

One noted (non-duplicate) finding for the implementation phase: `Guides/setup/`
(per-stack setup + troubleshooting) and `Guides/setup-and-deploy/`
(workspace/deployment/auth) are topically distinct despite the confusingly
similar names — not a content merge, but their naming should be disambiguated
as part of resolving `Guides`' folder-count violation.

## Rollout

Same two-phase sequencing as the code-structure work:

1. **Commit 1 (checker):** add `check-docs-structure.js`, wire it into
   `lint:docs` + CI. Intentionally red against the current tree.
2. **Fix commits:** resolve each violation via thematic subgrouping (e.g.
   `Documentation/`'s 7 folders absorb `devops/` + `security/` +
   `configuration/` under a new `ops/` grouping folder) and the DOC-3 rename
   pass. Exact groupings/names for each violator are decided per-task during
   implementation, not pre-committed here. Every path change requires
   re-running the markdown link checker (`lint:docs:links`) — expect many
   cross-doc links to need updating, including references from
   `.agents/AGENTS.md`, `.github/agents/**`, and other `Docs/` files pointing
   at moved paths.

Verified locally after each step: `check-docs-structure.js` (progressively
fewer violations), `markdownlint`, `lint:docs:links`. Full CI green before
merge.

## Risks / notes

- Renaming ~13+ top-level/nested directories for DOC-3 will break many
  cross-references; the link checker must run after every batch of renames,
  not just once at the end.
- Grouping folders under a new umbrella (e.g. `ops/`) changes the mental model
  slightly — pick umbrella names that read naturally, not just numerically
  convenient buckets.
- No content is deleted, merged, or rewritten as part of this — pure moves and
  renames. Any duplicate/stale content spotted along the way goes into a
  follow-up ticket, not fixed inline.
