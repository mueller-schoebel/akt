# Common Pitfalls - Raw Error Message Passthrough

## Problem

Showing `error.message` (or `err.message`) directly to the user leaks the backend's raw, English-only exception text. German-locale users see untranslated English strings, and any code that pattern-matches the message text (e.g. `msg.includes('already exists')`) breaks if the backend message wording ever changes.

### Wrong example

```typescript
} catch (error: unknown) {
  const errorMessage = isApiError(error) ? error.message : t('items.form.save_error')
  message.error(errorMessage)
}
```

```typescript
// Also wrong: branching on the raw message text
if (isApiError(error) && error.message.includes('already exists')) {
  setShowForceConfirm(true)
}
```

### Correct example

```typescript
} catch (error: unknown) {
  message.error(translateApiError(error, t('items.form.save_error')))
}
```

```typescript
// Branch on the stable error_code instead of message text
if (isApiError(error) && error.errorCode === 'draw.already_exists') {
  setShowForceConfirm(true)
}
```

## Why it works

Backend domain exceptions (`app/core/shared/exceptions.py`) carry a stable, dot-namespaced `error_code` (e.g. `"user.username_exists"`) alongside the English `message`, included in every error JSON response by `register_api_error_handlers`. `translateApiError(error, fallbackMessage)` (`@shared/utils`) looks up `errors.<error_code>` in the locale files and returns the translated string; if no specific translation exists for the code, it falls back to a generic message chosen by HTTP status category (401/403/404/400/409/5xx), and only falls back to `fallbackMessage` (itself always a `t(...)` call, never a raw string) as the last resort. The raw `message` field is for logs/API consumers, never for UI.

## Recommendation

- Never render `error.message`/`err.message` directly in UI-facing code.
- When raising a backend exception, always pass `error_code=...` and add the matching `errors.<code>` key to both `shared.de.json` and `shared.en.json`.
- To branch on a specific failure type in the frontend, compare `error.errorCode`, not the message text.
- See "Error Handling" in `.agents/AGENTS.md` for the full pattern.
