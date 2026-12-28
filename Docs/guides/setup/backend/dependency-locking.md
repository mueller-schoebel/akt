# Backend Dependency Locking

The backend installs from hash-locked requirement files, so local setups, CI and the Docker image resolve to the same
package versions and file hashes.

| File                               | Role                                                        |
| ---------------------------------- | ----------------------------------------------------------- |
| `App/Backend/requirements.in`      | Direct runtime dependencies (edit this)                     |
| `App/Backend/requirements-dev.in`  | Direct dev/test/lint tools, includes `requirements.in`      |
| `App/Backend/requirements.txt`     | Compiled lock with hashes (generated, never edit by hand)   |
| `App/Backend/requirements-dev.txt` | Compiled dev lock, constrained by `requirements.txt`        |
| `App/Backend/requirements-release.in` / `.txt` | Release tooling only (`python-semantic-release`), used by `release.yml` |
| `App/Backend/requirements-semgrep.in` / `.txt` | Semgrep only (AT-351), installed into its own venv by `pr-dev-checks.yml` |

## Installing

```bash
pip install --require-hashes -r requirements.txt        # runtime (Docker, CI)
pip install --require-hashes -r requirements-dev.txt    # runtime + dev tools
```

`requirements-dev.txt` already contains the runtime packages, so installing it alone is enough for development.

## Where a package belongs

- `requirements.in` / `requirements.txt`: only what the app imports at runtime. The Docker image installs
  `requirements.txt` alone (`App/Backend/Dockerfile`), so anything listed here also ends up in the runtime image and in
  the Trivy and pip-audit scope.
- `requirements-dev.in` / `requirements-dev.txt`: test runners (pytest, pytest-cov), linters and formatters (ruff, flake8,
  black), type checkers and their stub packages (types-qrcode), and other dev-only tools. Dev tools do not go into
  `requirements.in` (AT-376, issue #873).

## Updating dependencies

Requires [uv](https://docs.astral.sh/uv/). From `App/Backend`:

```bash
# 1. Add or bump the dependency in requirements.in or requirements-dev.in
# 2. Re-compile both lock files
make lock
# 3. Optional: refresh all transitive pins to the latest allowed versions
make lock UPGRADE=1
```

Commit the `.in` and `.txt` files together. The lock is universal (all platforms) and targets Python 3.13, the version
used by the Docker image and CI.

## Frontend counterpart

`@lhci/cli` (Lighthouse CI) is a pinned `devDependency` of the frontend workspace, and the Lighthouse workflow uses a
plain `npm ci`. The root `package-lock.json` must be generated with Node 22 / npm 10 so that it contains the optional
platform packages (e.g. `@rollup/rollup-linux-x64-gnu`) that Linux CI needs; npm 11 can drop them.
