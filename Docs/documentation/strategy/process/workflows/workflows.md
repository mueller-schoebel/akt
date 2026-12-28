# Documentation Workflows

## 📋 Documentation Checklist

### For New Features

- [ ] Concept documented in /Docs
- [ ] API endpoints documented in Swagger
- [ ] README.md updated (if setup affected)
- [ ] Code docstrings written
- [ ] Tests documented
- [ ] Architecture diagram updated (if necessary)

### For Refactoring

- [ ] Old concepts removed from documentation
- [ ] New structure documented
- [ ] Breaking changes mentioned in README.md
- [ ] Migration guide written (if necessary)

### For Bug Fixes

- [ ] Bug cause commented in code
- [ ] Test added (regression prevention)
- [ ] Known issues updated

## 🔄 Documentation Workflow

### 1. Feature Development

```text
Planning → Update Docs/ARCHITECTURE.md
    ↓
Implementation → Write docstrings
    ↓
Testing → Document tests
    ↓
Review → Check README.md
    ↓
Merge → Final documentation check
```

### 2. Bug Fix

```text
Identify bug → Create issue
    ↓
Implement fix → Add code comment
    ↓
Write test → Document test
    ↓
Merge → Update known issues
```

### 3. Documentation Update

```text
Identify change
    ↓
Find affected files
    ↓
Document changes
    ↓
Check cross-references
    ↓
Commit with "docs:" prefix
```

## ✍️ Git Commit Messages for Docs

```bash
# New documentation
docs: add architecture documentation

# Update
docs: update testing strategy with integration tests

# Fix
docs: fix broken links in README

# Refactor
docs: restructure wiki folder
```
