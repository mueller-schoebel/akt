# Definition of Done - PR and Release

## 1. CI/CD gates from current pipeline

Required before merge:

- [ ] Quick checks (secret scan) pass.
- [ ] Frontend lint, typecheck, and tests pass.
- [ ] Backend tests including coverage >= 70% pass.
- [ ] Security audit passes (npm audit, pip-audit, bandit).

Required for push/release flows:

- [ ] Integration tests pass.
- [ ] CI status is green.

## 2. Error handling and operations

- [ ] Health checks exist and respond correctly.
- [ ] Critical failures cause clear failures, not silent success.
- [ ] Logs/artifacts for incident analysis are available.

## 3. Security approval

- [ ] New risks are fixed before merge or documented and approved.
- [ ] Temporary vulnerability ignores are justified and timebound.
- [ ] No secrets in code, config, or build output.

## 4. UX/A11y approval (CI supplement)

- [ ] Visual review of core user flows is completed.
- [ ] Accessibility basics (keyboard, focus, labels, contrast) are checked.
- [ ] Remaining UX/A11y risks are transparently documented in the PR.
