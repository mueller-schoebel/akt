# Backend Testing Troubleshooting

This document provides common issue patterns and fixes.

## Common issues

### `ModuleNotFoundError: No module named 'app'`

- Ensure `PYTHONPATH` includes project root:

```bash
export PYTHONPATH="${PYTHONPATH}:$(pwd)"
```

- Use helper scripts (`run_tests.sh`) that set path.

### `SECRET_KEY not set`

- Set test secrets in env:

```bash
export SECRET_KEY=test-secret-key
export JWT_SECRET_KEY=test-jwt-secret-key
```

### Database table missing

- Ensure migrations and db setup ran:

```bash
flask db upgrade
```

- For tests ensure in-memory DB creation in `conftest.py`.

### `worker 'gwN' crashed` / `node down: Not properly terminated`

Usually a test ran past the 60 s limit in `pytest.ini`, not a crash of Python or a lack
of memory. The `thread` timeout method ends the whole process, and pytest-xdist loses
the stack dump that would say so. The limit includes fixtures: the first test of a
worker pays for the session setup, the last one for the session teardown.

- Repeat the run with `--timeout=0`. If no worker crashes, the time limit was the cause.
- Find the slow part with `--durations=20`.
- Make the setup cheaper, or build it once per run like the staging template in
  `app/core/anonymize/template_db_fixture.py`. If it has to be slow, give the affected
  tests their own `@pytest.mark.timeout(...)`.
- If workers still crash with `--timeout=0`, look at memory and use fewer workers
  (`BACKEND_TEST_WORKERS=4`).

## Performance

- Use quick mode:

```bash
./run_tests.sh --quick
```

- Use parallel pytest:

```bash
pytest tests/ -n auto
```

## CI-only failures

- Validate Python versions match local and CI
- Clear caches and `.pyc`
- Ensure no hardcoded absolute paths
