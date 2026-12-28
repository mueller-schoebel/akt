# Documentation Strategy Overview

## 🎯 Objectives

This documentation strategy defines **how and where** documentation in the AdventskalenderTombola project is created, maintained, and structured. It is specifically optimized for **collaboration with AI assistants** (GitHub Copilot, ChatGPT, etc.).

## 📚 Reference Documents

### Always available in Docs

1. **PROJECT_VISION.md** - What and Why
2. **ARCHITECTURE.md** - How (technically)
3. **TESTING_STRATEGY.md** - Quality assurance
4. **Documentation Strategy** - This document (in `/Docs/documentation/strategy/`)
5. **SECURITY.md** - Security guidelines
6. **Database Migrations** - Database migration workflow (in `/Docs/documentation/ops/devops/database/migrations/`)

### Optional (as needed)

- TECH_STACK.md - Technology stack overview
- SETUP_GUIDE.md - Setup instructions
- TROUBLESHOOTING.md - Known issues
- CONTRIBUTING.md - Contribution guidelines (exists at repo root; see also `Docs/guides/contributing-guide.md`)
- CODE_OF_CONDUCT.md - Community standards (exists at repo root)

## 📞 Responsibilities

### Developers (Humans)

- Keep code docstrings current
- Update README.md when setup changes
- Update wiki when architecture changes

### AI Assistants

- Read documentation **first**, then write code
- Update docstrings when changing code
- Suggest README.md updates for major changes
- Report documentation inconsistencies
