#!/usr/bin/env python3
"""Token and secret expiry register (AT-272, #911).

Reads ``.github/token-register.yml`` (names, purpose, location, expiry, renewal doc, owner;
never values) and plans one reminder issue per token that expires within the threshold, is
expired, has no recorded expiry, or cannot be checked in this run. A token whose title prefix
already has an open reminder is skipped, so there is never a duplicate.

Expiry field ``expiry``:

* ``auto``: read from the response header ``github-authentication-token-expiration`` of
  GET /user. Only PROJECT_TOKEN qualifies; the workflow passes it as an environment variable.
* ``YYYY-MM-DD``: a manually recorded date.
* ``unset``: no date recorded yet; the reminder asks for one.
* ``none``: the token does not expire; no reminder.

Commands:

* ``validate [--register PATH] [--repo-root PATH]``: parse and check the register, no network.
  Exit 0 when valid, 2 when not. Runs on pull requests (pr-dev-checks).
* ``plan --open-issues JSON --reminders-dir DIR [--today YYYY-MM-DD] [--threshold-days 14]
  [--doc-base-url URL]``: writes DIR/plan.json (list of token, title, body_file) and the
  body files. Only token-expiry.yml runs it (schedule or manual start), never on pull requests,
  because that job holds PROJECT_TOKEN.

Stdlib only. The register is read with a small parser for the subset documented in its header,
so the job needs no dependency install.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

HEADER = "github-authentication-token-expiration"
API_URL = "https://api.github.com/user"
DEFAULT_REGISTER = ".github/token-register.yml"
THRESHOLD_DAYS = 14
TITLE_PREFIX = "Token-Erinnerung: "
AUTO_TOKENS = frozenset({"PROJECT_TOKEN"})  # only the GitHub PAT header can be read
REGISTER_FIELDS = ("name", "purpose", "location", "expiry", "renewal_doc", "owner")
REMINDER_STATES = frozenset({"due", "expired", "unset", "rejected", "no_expiry_header", "missing_secret"})
EXIT_OK, EXIT_INVALID = 0, 2
DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})")
DATE_VALUE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
NAME_RE = re.compile(r"[A-Z][A-Z0-9_]*")
ITEM_RE = re.compile(r"^  - ([a-z_]+):(.*)$")
FIELD_RE = re.compile(r"^    ([a-z_]+):(.*)$")
SECRET_LIKE_RE = re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}")

Opener = Callable[..., Any]


class RegisterError(ValueError):
    """The register cannot be read or breaks a rule. The message lists every problem found."""


@dataclass(frozen=True)
class Token:
    """One register entry. Holds metadata only."""

    name: str
    purpose: str
    location: str
    expiry: str
    renewal_doc: str
    owner: str


@dataclass(frozen=True)
class Verdict:
    """The result of checking one token in this run."""

    token: Token
    state: str
    message: str
    expiry: dt.date | None = None


@dataclass(frozen=True)
class Reminder:
    """A reminder issue to open: title and rendered body."""

    token: str
    title: str
    body: str


def parse_value(raw: str, line_no: int) -> str:
    """Return the value of one field line. Quotes are removed; ' #' starts a comment."""
    value = raw.strip()
    if value[:1] in ("'", '"'):
        if len(value) < 2 or value[-1] != value[0]:
            raise RegisterError(f"Zeile {line_no}: Anführungszeichen nicht geschlossen")
        return value[1:-1]
    return re.split(r"\s+#", value, maxsplit=1)[0].strip()


def parse_register(text: str) -> list[dict[str, str]]:
    """Parse the register subset described in its header. Raises RegisterError."""
    entries: list[dict[str, str]] = []
    header_seen = False
    for line_no, line in enumerate(text.splitlines(), start=1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line.rstrip() == "tokens:":
            header_seen = True
            continue
        if not header_seen:
            raise RegisterError(f"Zeile {line_no}: die Datei muss mit 'tokens:' beginnen")
        item = ITEM_RE.match(line)
        if item:
            entries.append({})
        else:
            item = FIELD_RE.match(line)
            # The line content is never echoed: it may contain a value that must not be logged.
            if item is None or not entries:
                raise RegisterError(f"Zeile {line_no}: nicht unterstützte Zeile (Format siehe Kopf der Datei)")
        key = item.group(1)
        if key in entries[-1]:
            raise RegisterError(f"Zeile {line_no}: Feld '{key}' kommt im selben Eintrag zweimal vor")
        entries[-1][key] = parse_value(item.group(2), line_no)
    if not header_seen:
        raise RegisterError("keine 'tokens:'-Liste gefunden")
    return entries


def _validate_expiry(label: str, name: str, value: str) -> list[str]:
    if not value:
        return []
    if value == "auto":
        if name in AUTO_TOKENS:
            return []
        return [f"{label}: 'auto' ist nur für {', '.join(sorted(AUTO_TOKENS))} möglich (GitHub-Token-Header)"]
    if value in ("unset", "none"):
        return []
    if DATE_VALUE_RE.fullmatch(value):
        try:
            dt.date.fromisoformat(value)
            return []
        except ValueError:
            pass
    return [f"{label}: expiry muss auto, unset, none oder YYYY-MM-DD sein"]


def _validate_doc(label: str, doc: str, repo_root: Path) -> list[str]:
    path = doc.split("#", 1)[0]
    if not path.startswith("Docs/"):
        return [f"{label}: renewal_doc muss unter Docs/ liegen"]
    if not (repo_root / path).is_file():
        return [f"{label}: renewal_doc '{path}' existiert nicht"]
    return []


def validate_entries(entries: list[dict[str, str]], repo_root: Path) -> list[str]:
    """Return every rule violation, or an empty list when the register is valid."""
    if not entries:
        return ["keine Einträge unter 'tokens:'"]
    problems: list[str] = []
    seen: set[str] = set()
    for index, entry in enumerate(entries, start=1):
        name = entry.get("name", "")
        label = name or f"Eintrag {index}"
        for key in sorted(set(entry) - set(REGISTER_FIELDS)):
            problems.append(f"{label}: unbekanntes Feld '{key}' (erlaubt: {', '.join(REGISTER_FIELDS)})")
        for field in REGISTER_FIELDS:
            if field not in entry:
                problems.append(f"{label}: Feld '{field}' fehlt")
            elif not entry[field]:
                problems.append(f"{label}: Feld '{field}' ist leer")
        for field, value in entry.items():
            if SECRET_LIKE_RE.search(value):
                problems.append(f"{label}: Feld '{field}' sieht nach einem Token aus; Werte gehören nicht ins Register")
        if name and not NAME_RE.fullmatch(name):
            problems.append(f"{label}: name muss GROSS_GESCHRIEBEN mit Unterstrichen sein")
        if name in seen:
            problems.append(f"{label}: Name kommt doppelt vor")
        seen.add(name)
        problems.extend(_validate_expiry(label, name, entry.get("expiry", "")))
        if entry.get("renewal_doc"):
            problems.extend(_validate_doc(label, entry["renewal_doc"], repo_root))
    return problems


def load_register(path: Path, repo_root: Path) -> list[Token]:
    """Read and validate the register. Raises RegisterError (or OSError) when it is not usable."""
    entries = parse_register(path.read_text(encoding="utf-8"))
    problems = validate_entries(entries, repo_root)
    if problems:
        raise RegisterError("\n".join(problems))
    return [Token(**{field: entry[field] for field in REGISTER_FIELDS}) for entry in entries]


def parse_expiry(value: str | None) -> dt.date | None:
    """Return the date in the header value, e.g. '2027-02-01 00:00:00 UTC'. None if absent or unreadable."""
    if not value:
        return None
    match = DATE_RE.search(value)
    return dt.date.fromisoformat(match.group(1)) if match else None


def fetch_headers(token: str, opener: Opener = urllib.request.urlopen) -> dict[str, str]:
    request = urllib.request.Request(
        API_URL,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "audit-tickets-token-check",
        },
    )
    with opener(request, timeout=30) as response:
        return {name.lower(): value for name, value in response.headers.items()}


def evaluate_date(token: Token, expiry: dt.date, today: dt.date, threshold_days: int) -> Verdict:
    days = (expiry - today).days
    if days < 0:
        return Verdict(token, "expired", f"{token.name} ist seit {expiry} abgelaufen.", expiry)
    if days <= threshold_days:
        return Verdict(token, "due", f"{token.name} läuft am {expiry} ab, in {days} Tagen. Bitte erneuern.", expiry)
    return Verdict(token, "ok", f"{token.name} läuft am {expiry} ab, in {days} Tagen. Alles in Ordnung.", expiry)


def check_github_header(
    token: Token, secret: str, today: dt.date, threshold_days: int, opener: Opener
) -> Verdict:
    if not secret:
        return Verdict(token, "missing_secret", f"{token.name}: Secret fehlt oder ist leer in diesem Lauf.")
    try:
        headers = fetch_headers(secret, opener)
    except urllib.error.HTTPError as err:
        if err.code not in (401, 403):
            raise  # a GitHub outage is not a token problem; fail the run visibly
        return Verdict(
            token, "rejected", f"{token.name} wird von GitHub abgelehnt (HTTP {err.code}). Der Token ist widerrufen oder abgelaufen."
        )
    expiry = parse_expiry(headers.get(HEADER))
    if expiry is None:
        return Verdict(
            token,
            "no_expiry_header",
            f"{token.name}: kein Ablaufdatum in der Antwort. Entweder hat der Token kein Ablaufdatum "
            "oder GitHub schickt den Header nicht. Bitte im Token-Menü prüfen.",
        )
    return evaluate_date(token, expiry, today, threshold_days)


def check_token(
    token: Token, secret: str, today: dt.date, threshold_days: int, opener: Opener = urllib.request.urlopen
) -> Verdict:
    """Classify one token. ``secret`` is only used for ``expiry: auto``; it is never printed."""
    if token.expiry == "none":
        return Verdict(token, "ok", f"{token.name}: läuft laut Register nicht ab.")
    if token.expiry == "unset":
        return Verdict(
            token,
            "unset",
            f"{token.name}: kein Ablaufdatum im Register. Ablauf ermitteln und eintragen, "
            "oder 'none', wenn der Token nicht abläuft.",
        )
    if token.expiry == "auto":
        return check_github_header(token, secret, today, threshold_days, opener)
    return evaluate_date(token, dt.date.fromisoformat(token.expiry), today, threshold_days)


def reminder_title(verdict: Verdict) -> str:
    name = verdict.token.name
    if verdict.state == "due":
        return f"{TITLE_PREFIX}{name} erneuern (Ablauf {verdict.expiry})"
    if verdict.state == "expired":
        return f"{TITLE_PREFIX}{name} abgelaufen, erneuern"
    if verdict.state == "unset":
        return f"{TITLE_PREFIX}{name} Ablaufdatum eintragen"
    return f"{TITLE_PREFIX}{name} prüfen"


def render_body(verdict: Verdict, doc_base_url: str) -> str:
    token = verdict.token
    doc = f"{doc_base_url}{token.renewal_doc}" if doc_base_url else f"`{token.renewal_doc}`"
    return "\n".join(
        [
            "Automatische Erinnerung aus dem Workflow `Token expiry check` (Register: `.github/token-register.yml`).",
            "Dieses Issue enthält keinen Secret-Wert. Den neuen Wert nur direkt dort eintragen, wo `Ort` steht.",
            "",
            "**Priorität: P1** (vor dem Ablauf erneuern)",
            "",
            f"- Token: `{token.name}`",
            f"- Zweck: {token.purpose}",
            f"- Ort: {token.location}",
            f"- Status: {verdict.message}",
            f"- Verantwortlich: {token.owner}",
            f"- Anleitung: {doc}",
            "",
            "## So erneuerst du den Token",
            "",
            f"1. Anleitung öffnen (Erzeugen, Ablegen, Rotieren): {doc}",
            "2. Neuen Wert erzeugen und dort ablegen, wo `Ort` steht. Nie in Chat, Issue, Commit oder Log.",
            "3. Alten Token widerrufen.",
            "4. Register aktualisieren, per PR nach dev: bei einem Datum `expiry` auf das neue Ablaufdatum setzen, "
            "bei `unset` das Datum oder `none` eintragen, bei `auto` nichts tun.",
            "5. Workflow `Token expiry check` manuell starten. Er muss grün laufen, dann dieses Issue schließen.",
            "",
        ]
    )


def plan_reminders(
    verdicts: list[Verdict], open_titles: list[str], doc_base_url: str
) -> tuple[list[Reminder], list[str]]:
    """Return the reminders to open and the open titles that already cover a token."""
    reminders: list[Reminder] = []
    covered: list[str] = []
    for verdict in verdicts:
        if verdict.state not in REMINDER_STATES:
            continue
        prefix = f"{TITLE_PREFIX}{verdict.token.name} "
        existing = [title for title in open_titles if title.startswith(prefix)]
        if existing:
            covered.append(existing[0])
            continue
        reminders.append(Reminder(verdict.token.name, reminder_title(verdict), render_body(verdict, doc_base_url)))
    return reminders, covered


def load_open_titles(path: Path) -> list[str]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise RegisterError("open-issues: JSON-Liste erwartet")
    return [str(item.get("title", "")) for item in data if isinstance(item, dict)]


def plan_command(args: argparse.Namespace, tokens: list[Token], env: Mapping[str, str], opener: Opener) -> int:
    try:
        open_titles = load_open_titles(args.open_issues)
    except (OSError, ValueError) as err:
        print(f"::error::open-issues nicht lesbar: {err}")
        return EXIT_INVALID
    today = args.today or dt.datetime.now(dt.timezone.utc).date()
    verdicts = [check_token(t, env.get(t.name, ""), today, args.threshold_days, opener) for t in tokens]
    for verdict in verdicts:
        print(f"{verdict.token.name}: {verdict.message}")
    reminders, covered = plan_reminders(verdicts, open_titles, args.doc_base_url)
    args.reminders_dir.mkdir(parents=True, exist_ok=True)
    items = []
    for index, reminder in enumerate(reminders, start=1):
        body_file = args.reminders_dir / f"{index:02d}-{reminder.token}.md"
        body_file.write_text(reminder.body, encoding="utf-8")
        items.append({"token": reminder.token, "title": reminder.title, "body_file": str(body_file)})
    (args.reminders_dir / "plan.json").write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
    for title in covered:
        print(f"Offenes Erinnerungs-Issue vorhanden, kein neues: {title}")
    print(f"{len(reminders)} neue Erinnerung(en).")
    return EXIT_OK


def main(
    argv: list[str],
    opener: Opener = urllib.request.urlopen,
    today: dt.date | None = None,
    env: Mapping[str, str] | None = None,
) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("validate", "plan"):
        sub = commands.add_parser(name)
        sub.add_argument("--register", default=DEFAULT_REGISTER)
        sub.add_argument("--repo-root", default=".")
    plan = commands.choices["plan"]
    plan.add_argument("--open-issues", type=Path, required=True)
    plan.add_argument("--reminders-dir", type=Path, required=True)
    plan.add_argument("--today", type=dt.date.fromisoformat, default=today)
    plan.add_argument("--threshold-days", type=int, default=THRESHOLD_DAYS)
    plan.add_argument("--doc-base-url", default="")
    args = parser.parse_args(argv)
    try:
        tokens = load_register(Path(args.register), Path(args.repo_root))
    except (OSError, ValueError) as err:
        print(f"::error::Token-Register ungültig:\n{err}")
        return EXIT_INVALID
    if args.command == "validate":
        print(f"Token-Register gültig: {len(tokens)} Einträge.")
        return EXIT_OK
    return plan_command(args, tokens, os.environ if env is None else env, opener)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
