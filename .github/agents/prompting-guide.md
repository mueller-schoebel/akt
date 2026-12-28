# General Prompting Guidelines

This guide provides general principles and templates for effective prompting with Copilot/LLMs in the AdventskalenderTombola repository.

## Principles

- **Context first**: Mention files, frameworks, and goals (e.g., "Flask + SQLAlchemy, File: `app/routes/auth_routes.py`")
- **Small & iterative**: Request small, verifiable changes; let them apply directly
- **Verify**: Run tests/build after changes and post error messages
- **Deterministic**: Request minimal-invasive patches, no unsolicited refactors
- **Project conventions**: Stick to existing folders, naming, and tools

## Prompt Template (Copy/Paste)

```
Context:
- Project: AdventskalenderTombola (Flask Backend, React/TS Frontend)
- Task: <brief description>
- Relevant files: <path1>, <path2> (if known)

Please:
1) Describe the plan briefly.
2) Make the change with small patches in the mentioned files.
3) Run appropriate checks after changes:
   - Backend: pytest (e.g., App/Backend/run_tests.ps1)
   - Frontend: npm test / npm run build
4) Post errors/results and iterate until green.

Acceptance criteria:
- Tests green
- Lint/typecheck pass
- No breaking changes to public APIs
```

## Do & Don't

- **Do**: Small patches, traceable diffs, adjust tests
- **Do**: Use correct project paths (Windows PowerShell compatible)
- **Don't**: Change dependencies without need
- **Don't**: Rename/move files without coordination

## Useful References

- Wiki Index: [README.md](../README.md)
- Getting Started: [getting-started.md](../../Docs/guides/getting-started.md)
- Architecture: [ARCHITECTURE.md](../ARCHITECTURE.md)
- Backend Architecture: [BACKEND_ARCHITECTURE.md](../BACKEND_ARCHITECTURE.md)
- Tests: [TESTING_STRATEGY.md](../TESTING_STRATEGY.md)
- Security: [SECURITY.md](../SECURITY.md)
