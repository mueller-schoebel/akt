# Backend Dependency Locking

The backend installs from hash-locked requirement files, so local setups, CI and the Docker image resolve to the same
package versions and file hashes.

| File                               | Role                                                        |
| ---------------------------------- | ----------------------------------------------------------- |
| `App/Backend/requirements.in`      | Direct runtime dependencies (edit this)                     |
| `App/Backend/requirements-dev.in`  | Direct dev/test/lint tools, includes `requirements.in`      |
| `App/Backend/requirements.txt`     | Compiled lock with hashes (generated, never edit by hand)   |
| `App/Backend/requirements-dev.txt` | Compiled dev lock, constrained by `requirements.txt`        |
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

## Dependabot

`.github/dependabot.yml` updates the backend with the `uv` ecosystem. Its pull requests change the `.in` files and
regenerate the locks with `uv pip compile`, so they install with `--require-hashes` like a local `make lock`.

This works only while three things hold (`scripts/ci/dependency_lock_test.py` checks them):

- The ecosystem is `uv`, not `pip`. The `pip` updater runs pip-compile, which resolves for one platform and drops the
  environment markers. The install then fails on a dependency that is missing from the lock (issue #69).
- Each `.txt` file keeps the header that uv writes. Dependabot reads `--universal` and `--python-version` from it, so
  do not add `--no-header` to `LOCK_FLAGS`.
- The dev constraint is the line `-c requirements.txt` in `requirements-dev.in`. A command-line `-c` would be lost.

Dependabot reads its configuration from the default branch (`main`), so a change to `dependabot.yml` takes effect after
the next release.

Security updates (as opposed to the monthly version updates) always target the default branch and ignore an entry that
sets `target-branch`. This configuration therefore does not control them; check their locks with the CI result.

Not covered by Dependabot: the `ruff==` and other pins in `[dependency-groups]` of `pyproject.toml`. Nothing installs
from them; bump them together with `requirements-dev.in` if you keep them in step.

If a Dependabot pull request still fails on the lock, check out its branch, run `make lock` in `App/Backend` and commit
the result.

## Frontend counterpart

`@lhci/cli` (Lighthouse CI) is a pinned `devDependency` of the frontend workspace, and the Lighthouse workflow uses a
plain `npm ci`. Generate the root `package-lock.json` with Node 24 / npm 11 (the versions of `.nvmrc`, CI and the
Docker images). After a regeneration, check in the diff that the optional platform packages (e.g.
`@rollup/rollup-linux-x64-gnu`) that Linux CI needs are still there.
