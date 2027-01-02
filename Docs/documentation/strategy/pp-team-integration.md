# Design: Integrating a Projektpraktikum Team for the Customer PWA

**Date**: 2026-07-28
**Status**: Approved (design), implementation pending
**Context**: A new team is joining as part of the university "Projektpraktikum" module to build a customer-facing PWA for AdventskalenderTombola. This document defines how the team is kept cleanly separated from the mainline project — technically, organizationally, and in documentation — while the PWA feels seamlessly integrated to end users.

## Starting Point

- AdventskalenderTombola is an actively developed, working repository (Flask backend, React/Vite frontend, extensive DoDs/specs/conventions under `.agents/AGENTS.md` and `Docs/`).
- There is no real "prod" in the sense of critical end-customer availability — the deployment is primarily a development/demo target. Changes can therefore be merged to `main` and deployed continuously with low risk.
- The Projektpraktikum team will build a **customer PWA**, growing in stages:
  1. **Stage 1 (MVP)**: winning-number lookup — buyers enter their number and see whether/when they've won. No login required, read-only.
  2. **Stage 2 (if time allows)**: customer self-service (registration/login, viewing own numbers/prizes, managing contact details, pickup status).
- Besides the software itself, the module requires documenting the team's collaboration process (sprints, retrospectives, roles) — a university requirement that is content-wise distinct from technical product documentation and must be clearly separated.

## Architecture

- **Backend**: no separate service. A new, additive endpoint module in the existing Flask backend under `App/Backend/app/features/customer_portal/` (follows the existing `app/features/<domain>/<subfeature>/{api,domain}` structure, see e.g. `app/features/membership/customer/`), unauthenticated for Stage 1. There is no existing pattern for unauthenticated endpoints in the mainline code yet (no rate-limiting package is currently installed) — the PP team introduces this pattern (the `/api/demo/start` endpoint added by AT-152 is the other unauthenticated precedent and already brought in `Flask-Limiter` for this — reuse it rather than adding a second rate-limiting dependency). The new endpoints reuse the same service layer as the organizer UI (e.g. `CustomerService.get_customer_by_winning_number`) instead of duplicating domain logic. This ensures changes to core models (e.g. winning numbers) immediately surface as a conflict/CI failure, rather than the PWA silently running against stale assumptions.
- **Org resolution (consequence of AT-66)**: every tenant's data lives in its own Postgres schema, resolved per-request via `get_current_org_session()` (see `Docs/documentation/specs/`, AT-149/AT-150). An unauthenticated lookup has no JWT to read `organization_id` from, so it cannot skip org resolution — the winning number alone is only unique *within* an org, not platform-wide. The Stage 1 lookup therefore also needs an org identifier, most naturally the same `org_slug` the organizer login already uses (e.g. as a required field alongside the winning number, or as a path segment carried through from the `/kunde/<org_slug>/...` URL a customer reaches via their event-specific link/QR code). This resolves to the right schema the same way the org-scoped login does, just without a JWT — a small, new "resolve org by slug, no auth" helper, not a variant of `admin_required`/`login_required`. This must be nailed down in `Docs/documentation/specs/customer/customer-pwa.md` before Stage 1 API work starts; it's a hard requirement, not a nice-to-have.
- **Frontend**: standalone Vite/React PWA package under `App/CustomerPWA/` — own service worker, own manifest, own `package.json`. Shared artifacts (API types, design tokens) are imported/generated, not copy-pasted.
- **Deployment**: own build, served under a sub-path of the same domain (`/kunde`), via the same deploy pipeline (`deploy.yml`) as the main app. For end users it feels like a seamless part of the overall application, even though it's technically a standalone frontend artifact. The org slug lives in this sub-path (`/kunde/<org_slug>`, see above) rather than being a distinct routing concern. Sub-path (not a `customer.<domain>` subdomain) is a final decision, not a placeholder — see [ADR 0001](../architecture/decisions/0001-customer-pwa-routing-subpath.md) (HAP-40) for the reasoning.

**HAP-38 status (2026-09-03)**: the container/build/serve side of this is now wired up — `App/CustomerPWA/Dockerfile` builds the app and `App/CustomerPWA/nginx.conf` serves it as its own static site on its own port (5174 locally), added as a `customer-pwa` service in `App/docker-compose.yml` and started by `.github/deploy.yml.template` alongside `frontend`, on the same external `proxy` network. The reverse proxy in front of this network is **Nginx Proxy Manager (NPM)**, configured manually via its own UI (not from this repo, not via Docker labels) — proxy hosts there target containers by their Docker name over the shared network. Until an NPM entry for `/kunde` exists, the container is reachable only directly on its own port, not at `https://<domain>/kunde`.

To wire it up in NPM: on the existing Proxy Host for the main domain, add a **Custom Location** with path `/kunde`, then in its **Advanced** tab paste:

```nginx
location /kunde/ {
    proxy_pass http://customer-pwa:80/;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
}
location = /kunde {
    return 301 /kunde/;
}
```

The trailing slash on both `location /kunde/` and `proxy_pass http://customer-pwa:80/` is what makes nginx strip the `/kunde` prefix before forwarding — the container's nginx serves its own document root at `/` (not under a `/kunde/` location block) while the built asset URLs assume the `/kunde/` prefix (see `App/CustomerPWA/vite.config.ts`'s `base: '/kunde/'`), so forwarding the path unchanged would 404 on every asset. The second block redirects a bare `/kunde` (no trailing slash) to `/kunde/` so the PWA's `base` always matches. `customer-pwa` is the compose service name — `advent-customer-pwa` (the `container_name`) also resolves on the same network if that matches how other proxy hosts here are already named.

## Code Organization

```text
App/
  Backend/
    app/features/customer_portal/  # NEW, additive — owned by the PP team
  Frontend/                # Mainline organizer UI, untouched
  CustomerPWA/             # NEW — fully owned by the PP team, own package
```

The PP team follows the same base rules as mainline (`.agents/AGENTS.md`, DoDs under `Docs/dods/`, i18n conventions, the `error_code`/`translateApiError` error-handling pattern). There's no separate, laxer rulebook for code quality — just a separate, clearly bounded folder.

## Git Workflow: Trunk-Based Instead of a Long-Lived Feature Branch

Since there's no real prod risk, the team works **trunk-based**, not on a long-lived collector branch:

- Short, small branches directly off `main` (e.g. `feat/pwa-lookup-form`, `feat/pwa-customer-endpoint`), PRs directly against `main`.
- Every merged PR runs through the same DoD gates (`tests.yml`) as any other mainline PR and automatically triggers the existing deploy — the team sees its work live continuously instead of only at the end of the practicum.
- No sync/drift problem, because nothing diverges long-term.
- Since `/kunde` and `App/CustomerPWA/` are entirely new, previously nonexistent paths, unfinished code doesn't endanger the existing organizer UI — no feature flag is needed as long as PRs are cut reasonably small. Which organizations get the finished PWA is a separate question: see [Feature rollout](process/workflows/feature-rollout.md).

## Commit Convention for PP-Team Work

All PP commits use the scope `pwa` (e.g. `feat(pwa): add winning-number lookup form`), regardless of whether the frontend or backend part is affected. This is already unambiguous, since `App/CustomerPWA/` and `App/Backend/app/features/customer_portal/` are exclusively owned by the PP team — an additional marker in the header (e.g. a double scope like `feat(frontend)(pp):`) isn't needed and would also break the existing `commitlint`/`semantic-release` pipeline, since it parses the header strictly as `type(scope): subject` with exactly one scope block. This follows the same existing rule as ticket references: extra information belongs in the body/footer, not the scope.

## Enforcing the Boundary

1. **`CODEOWNERS` file** (informational, no enforced branch protection): documents that `App/CustomerPWA/**` and `App/Backend/app/features/customer_portal/**` belong to the PP team — visible in the GitHub UI. No merge gate; what matters is traceability of what was built as part of the project, not a review gate.
2. **Documentation** (`ProjectPraktikum/README.md`, see below) explains the boundary to humans in plain language.
3. **`AGENTS.md`/`CLAUDE.md` entry**, so AI coding agents also respect the boundary automatically, regardless of which team they're currently working for.

## Documentation Split

- **`Docs/`** stays exclusively mainline product documentation (architecture, specs, DoDs, guides). The customer PWA gets a regular spec document here — like any other feature — once it's specified: `Docs/documentation/specs/customer/customer-pwa.md`.
- **`ProjectPraktikum/`** (new top-level folder) holds everything the university needs to grade the collaboration process: sprint protocols, retrospectives, role assignments, team organization, individual contribution records. Clearly recognizable as a university deliverable, not part of the product.
- A short note in `AGENTS.md` states that `ProjectPraktikum/` is pure process documentation and should not be used by coding agents as a source for architecture or code decisions.

## Post-Practicum Consolidation Plan

Documented as a checklist in `ProjectPraktikum/README.md` so it isn't forgotten at handoff time:

1. **Decide**: does the customer PWA become a permanently adopted product feature, or does it stay as-is / get dropped?
2. **If adopted** (expected default case):
   - `App/CustomerPWA` loses its special status and becomes a normal part of mainline — PP-specific `CODEOWNERS` entries are removed, ownership reverts fully to the mainline maintainer.
   - If not already present, a proper feature spec is written at `Docs/documentation/specs/customer/customer-pwa.md` — from then on the feature runs like any other mainline feature, with no special rules.
3. **`ProjectPraktikum/` is not deleted** (it's the university deliverable), but moved out of the active root to `Docs/Archive/ProjectPraktikum-2026/` — keeps the root clean while fully preserving content and git history.
4. The reference to `ProjectPraktikum/` in `AGENTS.md`/`CLAUDE.md` is removed or updated to point at the archive path.

## Open Items / Not Part of This Design

- Concrete design of Stage 2 (self-service) — deliberately unspecified, depends on the team's progress.
- Detailed API contracts for the new `app/features/customer_portal/` endpoints — part of implementation planning, not this structural design.
- Content/format of sprint protocols in `ProjectPraktikum/` — depends on the team and university requirements.
