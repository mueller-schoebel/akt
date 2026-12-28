# Testing in CI/CD Pipelines

Configure and run automated tests in GitHub Actions.

## Overview

AdventskalenderTombola uses **GitHub Actions** for automated testing:

- Runs on every push to `main`, `dev`, `authentication`
- Runs on pull requests to `main` and `dev`
- Two workflows: tests.yml + security.yml
- Frontend + backend tests with Codecov coverage tracking

## Test Workflow Timeline

```text
Push Code
    ↓
Workflow Triggered (2 parallel jobs)
├─ Backend Tests (5-10 min)     ├─ Frontend Tests (3-5 min)
│  ├─ Setup Python              │  ├─ Setup Node
│  ├─ Install deps              │  ├─ Install npm
│  ├─ Database setup            │  ├─ Lint + Type check
│  ├─ Run pytest                │  └─ Run tests
│  └─ Upload coverage           └─ Upload coverage
    ↓
Results (~10 min parallel total)
```

## Backend Tests (Python)

```yaml
backend-tests:
  runs-on: ubuntu-latest
  steps:
    - uses: actions/checkout@v4

    - uses: actions/setup-python@v5
      with:
        python-version: '3.13'
        cache: 'pip' # Cache pip packages for speed

    - name: Install dependencies
      working-directory: App/Backend
      run: pip install -r requirements-dev.txt

    - name: Database migrations
      working-directory: App/Backend
      run: flask db upgrade
      env:
        FLASK_ENV: testing
        DATABASE_URL: sqlite:///test.db

    - name: Run tests with coverage
      working-directory: App/Backend
      run: pytest app/ -v --cov=app --cov-report=xml

    - uses: codecov/codecov-action@v4
      with:
        files: ./App/Backend/coverage.xml
```

## Frontend Tests (TypeScript)

In `tests.yml` the tests run in three parallel `frontend-shards` jobs (`vitest --shard`). Each
uploads a blob report. `frontend-tests` merges the reports, checks the coverage thresholds on the
merged result, and runs lint and type check. To change the number of shards, edit the `shard` list
of the matrix. The same steps locally, in `App/Frontend`:

```bash
npm run test:coverage:shard -- --shard=1/3   # also 2/3 and 3/3
npm run test:coverage:merge
```

The example below shows the basic steps without shards.

```yaml
frontend-tests:
  runs-on: ubuntu-latest
  steps:
    - uses: actions/checkout@v4

    - uses: actions/setup-node@v4
      with:
        node-version: '22'
        cache: 'npm' # Cache npm packages

    - name: Install dependencies
      working-directory: App/Frontend
      run: npm ci

    - name: Lint
      working-directory: App/Frontend
      run: npm run lint

    - name: Type check
      working-directory: App/Frontend
      run: npx tsc --noEmit

    - name: Tests
      working-directory: App/Frontend
      run: npm run test:run

    - uses: codecov/codecov-action@v4
      with:
        files: ./App/Frontend/coverage/coverage-final.json
```

## Environment Variables

**Secrets (in GitHub settings):**

```yaml
env:
  SECRET_KEY: ${{ secrets.SECRET_KEY }}
  JWT_SECRET_KEY: ${{ secrets.JWT_SECRET_KEY }}
```

**Per-run unique values:**

```yaml
DATABASE_URL: sqlite:///test_${{ github.run_id }}.db
```

## Viewing Results

After push/PR, go to **Actions** tab to see:

- ✅ Passed jobs (green checkmark)
- ❌ Failed jobs (red X) with error details
- Coverage reports from Codecov
- Test counts (passed/failed)

Click failed job to see detailed error logs and stack traces.

## Coverage Tracking

Codecov comments on PRs showing:

- Coverage percentage per component
- Coverage change (↑ ↓ ↔)
- Historical trends
- Lines that need coverage

## Debugging Failed Tests

### View Failures Locally

```bash
# Match CI Python/Node versions
python3.13 -m venv venv && source venv/bin/activate
pytest app/ --cov=app

cd App/Frontend
npm run test:run
```

### Common Issues

**Tests pass locally but fail in CI:**

- Different Python/Node versions
- Missing environment variables
- Timing issues (timeouts too short)
- Hard-coded absolute paths

**Flaky tests (fail randomly):**

```python
# ✅ Add explicit waits
await screen.findByText('Loaded', { timeout: 5000 })

# ✅ Use unique test data
user_id = random.randint(1000, 99999)

# ✅ Ensure test isolation (function scope)
@pytest.fixture(scope='function')
def app():
    db.create_all()
    yield
    db.drop_all()
```

## Optimization

**Speed improvements:**

- Caching (pip/npm): saves 2-5 minutes
- Parallel jobs: runs backend + frontend together
- Only run necessary steps (skip on tags)

**Save output for debugging:**

```yaml
- uses: actions/upload-artifact@v4
  if: failure()
  with:
    name: test-results
    path: App/Backend/htmlcov/
```

Then download from Actions UI.

## Related Documentation

- [Testing Philosophy](../../strategy/testing/testing-philosophy.md) — Why we test
- [Unit Testing](../../../guides/testing/fundamentals/unit-testing.md) — Individual tests
- [Backend Integration Testing](../../../guides/testing/fundamentals/integration/backend-integration-testing.md) — API integration tests
- [Frontend Integration Testing](../../../guides/testing/fundamentals/integration/frontend-integration-testing.md) — UI component integration tests
- [E2E Testing](../../../guides/testing/fundamentals/e2e-testing.md) — Full user journeys
- [Testing Best Practices](../../../guides/testing/fundamentals/testing-best-practices.md) — Conventions & debugging
