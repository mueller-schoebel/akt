# Multi-Org-Readiness Epic Planning (AT-66)

This document captures the epic-level sequencing, scope, and delivery decisions for AT-66 "Multi-Organization-Readyness", agreed on 2026-07-23. It does **not** cover the technical design of any individual story — those (schema naming, org bootstrapping, DSGVO enforcement, JWT structure, etc.) are deferred to dedicated sparring sessions per story, listed in "Open Items" below.

## Background

AT-66 turns the product from single-tenant into a multi-organization SaaS: an Org Admin manages their own organization's data, and a role-less, org-independent Super Admin manages organizations at an aggregate level without DSGVO-relevant access to individual org data.

A prior implementation attempt (PR #267, #268) was discarded on 2026-07-23 for quality reasons. This epic is a clean restart — no code reuse from that attempt, though its phase sequencing (engine factory & org-context middleware → organization model & migration → `organization_id` on business models) is being carried forward as the starting point for AT-149's sub-tasks.

## Sub-Stories & Dependencies

| Story | Scope | Depends on |
|---|---|---|
| AT-149 — DB | Hybrid DB model: shared schema for Org/User metadata, separate schema per org for business data | Foundation |
| AT-150 — Auth | Multi-org login + org selection (Super Admin vs. Org Admin) | AT-149 |
| AT-151 — Admin | Super Admin dashboard (org statistics, DSGVO-compliant) | AT-149, AT-150 |
| AT-152 — Demo | Template demo org, auto-delete after 30 days | AT-149, AT-151 |

## Decisions

### 1. Sequencing stays linear, no re-prioritization

The four stories are executed strictly in order (AT-149 → AT-150 → AT-151 → AT-152), as already documented in the epic. A split into a "critical path" (AT-149+150, to unblock the separate Auth-overhaul initiative that is the actual driver of this epic's urgency) versus a deferred remainder (AT-151+152) was considered and explicitly rejected — all four stories are delivered as one unit before the Auth-overhaul work begins.

### 2. No production data migration risk

The system currently runs with test/demo data only — there is no live single-tenant production org whose data must be preserved. This downgrades AT-149's open question on "migration strategy for existing data" from *production-safe migration* to *clean schema rebuild; existing test data does not need to survive the cut*. This should reduce AT-149's estimated effort and risk compared to the original assessment, and the story description should be updated to reflect this simplification.

### 3. Delivery workflow

One feature branch for the whole epic (e.g. `feature/AT-66-multi-org`), with one commit per completed story (AT-149, AT-150, AT-151, AT-152), merged via a single PR against `dev` at the end. No intermediate merges of individual stories into `dev`.

**Known trade-off, accepted deliberately:** at an estimated 1-2 weeks per story (4 stories), this branch may live for 4-8 weeks before merging, risking drift against `dev` and a large final review. This is accepted in exchange for keeping `dev` free of a half-finished multi-org data model (schema changes without usable Auth/Admin UI on top) during the epic's development.

## Open Items (deferred to per-story sparring)

- **AT-149**: exact schema naming convention; org bootstrapping flow (first Org Admin when Super Admin creates an org); technical enforcement of the DSGVO boundary (DB-level rights vs. application-level logic only).
- **AT-150**: 1:1 vs. n:m org membership per user; invite flow mechanics (email invite link, token expiry); JWT structure encoding `org_id` (or its absence for Super Admin).
- **AT-151**: technical enforcement of the DSGVO boundary (UI-only restriction vs. Super Admin DB role without SELECT rights on org schemas); hard-delete vs. soft-delete with retention period when deleting an org; live-computed vs. materialized aggregate statistics.
- **AT-152**: auto-delete mechanism (scheduled job vs. lazy check on access); warning before deletion for demo org users; template data maintained statically vs. generated from a real snapshot.
