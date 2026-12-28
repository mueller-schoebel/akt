# GitHub Copilot Instructions - AdventskalenderTombola

> This file contains project-level context only. Tactical guidelines are in `.github/agents/roles` and `.github/agents/skills`.

## Project context

AdventskalenderTombola is management software for Advent calendar tombola events, including:

- Prize management (prizes, donors)
- Customer management (winning numbers)
- Draw process with domain constraints
- Year-based multi-tenancy
- Tax-compliant documentation

## Architecture

- Full-stack web app with React/TypeScript frontend and Python/Flask backend.
- Layered architecture with clear UI, API, and data access separation.
- Project focus: domain-correct draw behavior, traceable processes, maintainable codebase.

## Quality principles

- Define requirements clearly before implementation.
- Implement changes in a testable and traceable way.
- Think security and data integrity by default.
- Agent should proactively find matching `roles/` and `skills/` (or create them as needed) to solve the task.
- If no suitable role or skill exists, create a new file in `/.github/agents/roles` or `/.github/agents/skills` using the existing format.
- Keep roles/skills short, concrete, standardized, and easy to verify.
