# Security Policy

## Supported versions

Only the **latest release** (the newest tag on `main`, see [Releases](https://github.com/mueller-schoebel/akt/releases)) receives security fixes. The `dev` branch is a pre-release integration branch and is not supported for production use.

Older releases are not patched; please upgrade to the latest release first and check whether the issue still applies.

## Reporting a vulnerability

**Please do not report security vulnerabilities through public GitHub issues, pull requests or discussions.**

Use one of these private channels:

1. **Preferred:** GitHub Private Vulnerability Reporting: open the repository's **Security** tab and choose **Report a vulnerability** (direct link: <https://github.com/mueller-schoebel/akt/security/advisories/new>).
2. **Fallback, if you cannot use GitHub:** e-mail `kontakt@mueller-schoebel.de`.

Please include, where possible:

- a description of the issue and its impact,
- steps to reproduce (or a proof of concept),
- the affected version or commit,
- whether personal data (for example winner or donor data) could be exposed.

Do not include real personal data of customers or donors in your report. Use test data.

## What to expect

These are target response times for a volunteer-run project; they are not a service-level agreement:

| Step | Target |
| --- | --- |
| Acknowledgement of your report | within 7 days |
| Initial assessment (valid / not valid, severity) | within 14 days |
| Fix or mitigation for confirmed issues | depends on severity; we aim for a fix in the next release |
| Public disclosure | coordinated with you, after a fix is available |

We are happy to credit reporters in the release notes or the advisory if you wish.

## Scope

In scope: the code in this repository (backend, frontend, customer PWA, deployment configuration and scripts).

Out of scope: vulnerabilities in third-party dependencies that are not exploitable in this project (please report those upstream; we track them via Dependabot and the security audit workflows), social engineering, and denial-of-service testing against any running instance.

Please do not test against instances you do not operate or have permission to test.
