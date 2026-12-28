# Backend String Marking Guide

Mark user-facing strings for localization, extract them, translate, and compile.

---

## Mark Strings with `_()`

```python
from gettext import gettext as _

# Exceptions
raise NotFound(_("Customer not found"))

# Validation
if not email:
    return {"error": _("Email is required")}, 400

# Success messages
return {"message": _("Customer created")}, 201
```

Mark strings in: exceptions, validation, API responses, business logic, CLI output.

---

## Translation Workflow

```bash
cd App/Backend

# 1. Extract all marked strings
pybabel extract -F babel.cfg -o messages.pot .

# 2. Create/update .po files
pybabel init -i messages.pot -d translations -l de  # First time
pybabel update -i messages.pot -d translations       # After changes

# 3. Edit translations
# translations/de/LC_MESSAGES/messages.po
# translations/en/LC_MESSAGES/messages.po

# 4. Compile to binary
pybabel compile -d translations
```

---

## Key Patterns

**Variables:** `_("Hello %(name)s") % {'name': 'John'}`

**Pluralization:**

```python
from gettext import ngettext
ngettext("1 item", "%d items", count) % count
```

**Context-specific:**

```python
from gettext import pgettext
pgettext("button", "Message")  # vs. pgettext("heading", "Messages")
```

**Lazy evaluation:**

```python
from gettext import lazy_gettext
status = lazy_gettext("active")
```

See [GNU Gettext docs](https://www.gnu.org/software/gettext/manual/) for advanced patterns.

---

## Dos & Don'ts

| ✅ DO                            | ❌ DON'T                         |
| -------------------------------- | -------------------------------- |
| `_("Email required")`            | `_("Email is " + required)`      |
| `_("Hello: ") + name`            | `_("Hello: " + name)`            |
| Mark user-facing text            | Mark comments or debug logs      |
| Run `pybabel compile` after edit | Use .po directly without compile |

---

## Checklist

- [ ] Import `from gettext import gettext as _`
- [ ] Wrap all user-facing strings with `_()`
- [ ] `pybabel extract` → creates/updates `messages.pot`
- [ ] `pybabel update` → updates `.po` files
- [ ] Edit `.po` files with translations
- [ ] `pybabel compile` → creates `.mo` files
- [ ] Test both locales: `Accept-Language: de` and `en`

---

## Links

- [Testing Guide](../../testing/i18n-integration-testing.md)
- [Troubleshooting](../../../documentation/common-pitfalls/localization/i18n-troubleshooting.md)
- [Architecture](../../../documentation/architecture/backend/localization/i18n-architecture.md)
