# Security Architecture

Security principles for safe data handling and operation.

1. Least privilege
   - Services, processes and users have only the permissions they need.
   - Do not hardcode secrets in code; use env-protected vaults.

2. Input sanitization and output encoding
   - Validate every external input (API request, file contained data).
   - Escape output where needed to prevent injection issues.

3. Authentication and authorization
   - Apply strong authentication to all protected endpoints.
   - Enforce role-based access controls for management versus end-user activities.
   - Session tokens: access token in memory only, refresh token in a rotated HttpOnly SameSite cookie with
     double-submit CSRF protection; no tokens in web storage (details: `specs/platform/auth/authentication.md`).

4. Data protection
   - Use HTTPS for transport-level security.
   - Protect PII at rest and in motion with encryption when required by law.

5. Security testing
   - Include static code analysis and dependency vulnerability scans in CI.
   - Treat security reviews as part of the definition of done.

6. Detection
   - Threat model, detection cases, existing log signals and gaps:
     `ops/security/security-practices/detection/README.md` (#941, #1067).
