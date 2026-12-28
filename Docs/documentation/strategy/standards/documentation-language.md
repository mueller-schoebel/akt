# Documentation Language

**Rule: all documentation is written in English.** This applies to every new document and to every
existing document once it is substantially edited.

## Scope

- Everything under `Docs/`, `.agents/` and the root-level Markdown files (`README.md`, `CLAUDE.md`).
- Issues and commit messages are not covered here. They follow their own conventions
  (commit scope and English summary per the commit convention).
- User-facing UI text is a separate topic: it lives in `shared.de.json` and `shared.en.json`
  (see AGENTS.md section 3).

## Migration

- Existing German documents stay as they are until they are edited. A substantial edit
  means translating the touched document in the same change.
- No bulk translation of the whole corpus without a ticket. Translating the audit area was done
  with the audit framework (AT-301).
- A German document that is only partly edited is translated in full in that change, so one
  file never mixes languages.

## Style

- Use plain, active English. Keep sentences short.
- Keep German terms only where they are a proper name (e.g. the product name) or an identifier
  the code uses. Do not keep German headings or table labels.
- File names and paths are English where possible. Existing German file names are kept until the file moves.
- Keep identifiers, error codes, commands and ticket keys exactly as they appear in the code.

## Why

Process documents are read by people and AI agents alike, and the repo already mixes German
and English. One rule avoids documents in both languages and makes the audit output uniform.
