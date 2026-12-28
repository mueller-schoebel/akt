# Frontend Quality Checks

Automated code quality, type safety, and testing for TypeScript/React code.

## Linting (ESLint)

```bash
npm run lint
```

Enforces code style and consistency. Failures block commits.

**What it checks:**

- Code formatting (indentation, spacing, quotes)
- Import statements (unused imports, incorrect ordering)
- Naming conventions
- Style consistency

**Key rules:**

- `max-lines: 200` — Files must not exceed 200 lines. To maintain readability:
  - **Extract Components**: Separate form fields, stats, headers, and modals into sibling files.
  - **Extract Hooks**: Move stateful logic (filtering, search, queries) into custom hooks (e.g., `useDrawAssignmentsFilter.ts`).
  - **Extract Constants**: Move large configurations (e.g., table columns, tab items) to dedicated files.
- `jsdoc/require-jsdoc` — Named exported functions require JSDocs. To comply without verbose comments:
  - **Use Function Expressions**: Since `FunctionExpression: false` is configured, write local helpers, event handlers, and callbacks as standard function expressions (`const helper = function() { ... }`) instead of arrow functions.
  - **Props Parameter**: Pass `props` as a single parameter to components and destructure them inside the function body to avoid having to document every property individually in JSDoc.

**Fix lint errors:**

```bash
npx eslint . --fix   # Auto-fix formatting issues
```

> [!TIP]
> The codebase uses Prettier for frontend, configuration, and documentation formatting. You can format the entire repository (including frontend files via Prettier and backend files via Ruff) by running `make format` in the repository root. See the [Workspace Setup Guide](../../../../../guides/setup/environment/workspace-setup.md) for more details.

## Type Checking

```bash
tsc --noEmit
```

TypeScript types must be valid. No `any` types without explicit purpose.

**What it enforces:**

- Type safety across codebase
- Catch compile-time errors before runtime
- Static type validation

**Fix type errors:**

- Review TypeScript error messages and update type annotations
- Add explicit types instead of relying on inference

## Tests

```bash
npm run test:run
```

All tests must pass. Test coverage should be maintained or improved.

**What it validates:**

- Component functionality
- Utility functions
- Integration behavior
- Regression prevention

## Documentation Linting

```bash
npm run lint:docs         # Check markdown syntax + validate all links
npm run lint:docs:fix     # Auto-fix formatting issues
npm run lint:links        # Check links separately (warnings only)
```

Markdown documentation must follow style guidelines and have valid links.

**What it checks:**

- Markdown syntax consistency (markdownlint)
- Proper heading hierarchy
- Code block language specification
- Link validity (HTTP/anchor links)
- Code examples compliance

**Markdownlint rules:**

- Consistent heading hierarchy (don't skip levels)
- Blank lines around lists, headings, code blocks
- Code blocks must specify language
- Proper bracket/link formatting
- Single newline at end of file

**Link validation:**

- External HTTP/HTTPS links must not be broken
- Internal anchor references must exist
- Retry on rate-limit (429, 503)
- Ignores localhost URLs and GitHub anchors (dev environment)

**Fix violations:**

```bash
npm run lint:docs:fix     # Auto-fix spacing, formatting issues
npm run lint:links        # Check links (may take 30-60s for all docs)
```

> **Note:** Link checking is slow (~2-3s per 100 links) and runs separately. In CI, it's a warning only.

## Security Audit

```bash
npm audit
```

No critical or high-severity vulnerabilities allowed.

**What it checks:**

- Known vulnerabilities in dependencies
- Outdated packages
- License compliance warnings

**Fix vulnerabilities:**

```bash
npm audit fix                # Auto-fix where possible
npm update <package-name>    # Update specific package
```

## Workflow: Fixing Failures

If a check fails:

1. **Run the specific check** to identify the issue
2. **Fix automatically where possible:**
   - `eslint --fix` for formatting
   - `npm audit fix` for vulnerabilities
3. **Fix manually:**
   - Type errors — update type annotations
   - Linting rule violations — adjust code
   - Test failures — fix implementation or update test
   - Markdown issues — correct style
4. **Re-run the check** to verify
5. **Commit**

## Running All Checks

```bash
# Quick checks (tests & lint only)
npm run lint && npm run lint:docs && npm run test:run && tsc --noEmit && npm audit

# Full checks including link validation (slower, ~2-3 min)
npm run lint && npm run lint:docs && npm run lint:links && npm run test:run && tsc --noEmit && npm audit
```

See [Contributing Guide](../../../../../guides/contributing-guide.md) for commit message standards.
