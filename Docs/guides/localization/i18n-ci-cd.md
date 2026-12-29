# i18n CI/CD Integration

Integrate translation extraction, validation, and compilation into your build pipeline.

---

## CI Pipeline Essentials

### Frontend

```yaml
# Add to GitHub Actions workflow
- name: Validate i18n JSON
  run: find src -name "*.json" -path "*/i18n/*" -exec jq empty {} +

- name: Build with i18n
  run: npm run build
```

### Backend

```yaml
- name: Extract & validate translations
  run: |
    pybabel extract -F babel.cfg -o messages.pot .
    pybabel update -i messages.pot -d translations
    msgfmt --check-format translations/de/LC_MESSAGES/messages.po
    msgfmt --check-format translations/en/LC_MESSAGES/messages.po

- name: Compile translations
  run: pybabel compile -d translations

- name: Verify .mo files
  run: |
    [ -f translations/de/LC_MESSAGES/messages.mo ] || exit 1
    [ -f translations/en/LC_MESSAGES/messages.mo ] || exit 1

- name: Run tests
  run: pytest tests/ -v
```

---

## Docker Integration

### Backend Dockerfile

```dockerfile
FROM python:3.13-slim

WORKDIR /app

# Install gettext for pybabel
RUN apt-get update && apt-get install -y gettext && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

# Compile translations during build
RUN pybabel compile -d translations

# Verify .mo files exist
RUN test -f translations/de/LC_MESSAGES/messages.mo && \
    test -f translations/en/LC_MESSAGES/messages.mo

ENV BABEL_DEFAULT_LOCALE=de
EXPOSE 5000

CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "4", "app:app"]
```

### Docker Compose

```yaml
backend:
  build: ./Backend
  environment:
    BABEL_DEFAULT_LOCALE: de
  volumes:
    - ./Backend/translations:/app/translations:ro

frontend:
  build: ./Frontend
  environment:
    VITE_DEFAULT_LANGUAGE: en
```

---

## Build Commands

| Stage        | Command                                                        | Purpose                |
| ------------ | -------------------------------------------------------------- | ---------------------- |
| **Extract**  | `pybabel extract -F babel.cfg -o messages.pot .`               | Find all `_()` strings |
| **Update**   | `pybabel update -i messages.pot -d translations`               | Update .po files       |
| **Validate** | `msgfmt --check-format translations/*/LC_MESSAGES/messages.po` | Check syntax           |
| **Compile**  | `pybabel compile -d translations`                              | Create .mo files       |
| **Verify**   | `test -f translations/*/LC_MESSAGES/messages.mo`               | Confirm compiled       |

---

## Pre-Deployment Checklist

```bash
#!/bin/bash
set -e

# Verify compiled translations
for locale in de en; do
  [ -f "translations/$locale/LC_MESSAGES/messages.mo" ] || exit 1
done

# Validate .po files
msgfmt --check-format translations/de/LC_MESSAGES/messages.po
msgfmt --check-format translations/en/LC_MESSAGES/messages.po

# Verify frontend files
[ -f "App/Frontend/src/shared/i18n/locales/de.json" ] || exit 1
[ -f "App/Frontend/src/shared/i18n/locales/en.json" ] || exit 1

echo "✅ Pre-deployment checks passed"
```

---

## Common Issues

| Issue                                             | Cause                         | Fix                                              |
| ------------------------------------------------- | ----------------------------- | ------------------------------------------------ |
| Strings in English despite Accept-Language header | Missing `.mo` files           | Run `pybabel compile -d translations`            |
| CI fails on .po validation                        | Syntax error in `.po` file    | Run `msgfmt --check-format` locally, fix, commit |
| Docker build fails                                | gettext not installed         | Add `apt-get install gettext` to Dockerfile      |
| Missing compiled translations in Docker           | pybabel not run in Dockerfile | Add `pybabel compile` before CMD                 |

---

## Makefile Targets

```makefile
i18n-extract:
 pybabel extract -F babel.cfg -o messages.pot .

i18n-update: i18n-extract
 for locale in de en; do pybabel update -i messages.pot -d translations -l $$locale; done

i18n-validate:
 msgfmt --check-format translations/de/LC_MESSAGES/messages.po
 msgfmt --check-format translations/en/LC_MESSAGES/messages.po

i18n-compile: i18n-update i18n-validate
 pybabel compile -d translations

i18n-all: i18n-compile
 @[ -f translations/de/LC_MESSAGES/messages.mo ] && [ -f translations/en/LC_MESSAGES/messages.mo ]
 @echo "✅ All translations ready"
```

Add to main targets: `build: i18n-all` and `test: i18n-validate`

---

## Health Check

Add to backend routes:

```python
@app.route('/api/health/i18n', methods=['GET'])
def health_i18n():
    import os
    status = {'healthy': True, 'locales': {}}
    for locale in ['de', 'en']:
        mo = f'translations/{locale}/LC_MESSAGES/messages.mo'
        status['locales'][locale] = 'ok' if os.path.exists(mo) else 'missing'
        if not os.path.exists(mo):
            status['healthy'] = False
    return status, 200 if status['healthy'] else 503
```

---

## Links

- [Backend Guide](../../guides/localization/backend/i18n-marking-strings.md)
- [Testing](../testing/i18n-integration-testing.md)
- [Troubleshooting](../../documentation/common-pitfalls/localization/i18n-troubleshooting.md)
- [GitHub Actions Docs](https://docs.github.com/en/actions)
- [Flask-Babel Deployment](https://python-babel.github.io/flask-babel/)
