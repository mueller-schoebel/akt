# ADR 0001: Customer PWA reachability — sub-path, not subdomain

**Date**: 2026-09-03
**Status**: Accepted
**Ticket**: HAP-40

## Context

`Docs/documentation/strategy/pp-team-integration.md` proposed serving the
Customer PWA under a sub-path of the main domain (`/kunde/<org_slug>`), while
noting a subdomain (`customer.<domain>`) was a possible alternative with
better UX/separation at the cost of more infra (DNS, certificate, proxy
routing). HAP-40 asked for that choice to be made explicit and documented.

By the time this decision was written down, the sub-path option had already
been implemented, not merely proposed:

- `App/CustomerPWA/vite.config.ts` bakes `base: '/kunde/'` into the
  production build, and the PWA manifest's `start_url`/`scope` are both
  `/kunde/`.
- `App/CustomerPWA/src/App.tsx` nests every route under `/kunde/:orgSlug`
  (`/kunde/:orgSlug`, `/register`, `/login`, `/claim/:secret`,
  `/meine-preise`, `/konto`).
- `App/CustomerPWA/src/utils/getOrgSlugFromPath/` parses the org slug out of
  `window.location.pathname` via `/\/kunde\/([^/]+)/`.
- The backend's unauthenticated org resolution
  (`get_public_org_session(org_slug)` in
  `App/Backend/app/core/shared/db/org_context.py`) takes `org_slug` as a URL
  path segment, and every `customer_portal` route
  (`/calendar/<org_slug>`, `/calendar-clock/<org_slug>`,
  `/delivery-methods/<org_slug>/<year>`) follows the same convention.
- HAP-38 added the `customer-pwa` container to `App/docker-compose.yml` and
  `deploy.yml`; a Nginx Proxy Manager custom-location entry forwards
  `/kunde` (with the prefix stripped) to that container on the same
  public domain, configured manually via NPM's own UI.

Switching to a subdomain at this point would mean discarding this working
routing/org-resolution code, standing up new DNS and TLS certificate
management, and adding a second reverse-proxy vhost — for a UX/separation
benefit that doesn't offset the cost given this project's actual scale (a
single shared demo/dev deployment, not a multi-region production service).

## Decision

Keep the sub-path approach: the Customer PWA is reached at
`https://<domain>/kunde/<org_slug>`, on the same origin as the organizer
app. No subdomain is introduced.

## Consequences

- No DNS, certificate, or new-vhost work is needed beyond what HAP-38
  already set up.
- The reverse proxy (Nginx Proxy Manager, external to this repo) needs
  exactly one additional custom location: forward `/kunde/*` to the
  `customer-pwa` container's port 80, stripping the `/kunde` prefix
  first (see `Docs/documentation/strategy/pp-team-integration.md`'s
  HAP-38 note for the exact config to paste into NPM's Advanced tab).
- `pp-team-integration.md`'s "most naturally" hedge on sub-path vs.
  subdomain is superseded by this ADR — sub-path is final, not tentative.
- If the Customer PWA is later adopted as a permanent mainline feature (see
  `pp-team-integration.md`'s Post-Practicum Consolidation Plan), this
  routing decision carries forward unchanged; it was never PP-team-specific
  scaffolding.
