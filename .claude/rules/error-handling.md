---
paths:
  - "App/**"
---

# Error handling rules

## 5. Error Handling

Backend domain errors are translated to user-facing text by **error code**, never by showing the raw backend message. This applies to every new endpoint and every new frontend error handler.

- **Backend — raise with an `error_code`**: All domain exceptions (`ValidationError`, `NotFoundError`, `AlreadyExistsError`, `AuthenticationError`, `PermissionError`, `DatabaseError`, `InvalidTypeError` in `app/core/shared/exceptions.py`) accept an `error_code` kwarg — a stable, dot-namespaced, machine-readable identifier such as `"user.username_exists"` or `"block.day_range_invalid"`. Always pass one when raising:
  ```python
  raise AlreadyExistsError(f"Username '{username}' already exists", error_code="user.username_exists")
  ```
  Without an explicit `error_code`, the exception falls back to a generic per-type default (`validation_error`, `not_found`, …) — acceptable only for truly generic cases, not for anything a user should see a specific message for. The `message` string stays in English for logs/API consumers; it is **not** shown to end users. `register_api_error_handlers` (`app/core/shared/utils/errors.py`) automatically includes `error_code` in the JSON error response — no route/handler changes needed beyond raising the exception with a code.
- **Frontend — never render `error.message` directly**: Catch blocks must resolve errors through `translateApiError(error, fallbackMessage)` (`@shared/utils`), never `isApiError(error) ? error.message : t(...)`. `translateApiError` looks up `errors.<error_code>` in the locale files, falling back to a generic HTTP-status-based message, then to `fallbackMessage`:
  ```typescript
  } catch (error: unknown) {
    message.error(translateApiError(error, t('items.form.save_error')))
  }
  ```
  If code needs to branch on the specific failure (e.g. show a "force re-run" confirmation), compare `error.errorCode` (e.g. `error.errorCode === 'draw.already_exists'`) — never substring-match `error.message`.
- **New error codes need translations in both locale files**: add `errors.<domain>.<reason>` to `shared.de.json` and `shared.en.json` whenever a new `error_code` is introduced. Reuse an existing code (and thus its translation) if the failure is semantically the same as one that already exists elsewhere.
- **Never show a naked `error.message`, `err.message`, or a hardcoded English fallback string** to the user, in any catch block, anywhere in the frontend — that leaks untranslated backend text.
