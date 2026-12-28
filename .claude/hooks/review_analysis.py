#!/usr/bin/env python3
"""Stop hook that reminds the maintainer to run the post-review failure analysis.

Design: Docs/documentation/specs/platform/2026-10-02-review-principles-design.md, section 4.
It only shows a message to the human (systemMessage). It never blocks a session and never
injects instructions into the model context, so unrelated agents working in this repo are
not pulled away from their task. It also never injects the principle index.

Usage (as a Claude Code hook command):
    review_analysis.py stop
"""
from __future__ import annotations

import json
import re
import sys
import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import NamedTuple

ANALYSIS_SKILL = "review-failure-analysis"
REVIEW_AGENT = "discovery-reviewer"
REVIEW_SKILL = "code-review"
ASYNC_MARKERS = ("Async agent launched", "running in the background")
# /code-review started by a slash command has no tool_use id we know of; its end
# arrives as a task notification with this summary.
CODE_REVIEW_DONE_RE = re.compile(r'Agent "/code-review[^"]*" finished')
NOTICE_ID_RE = re.compile(r"<tool-use-id>([^<]+)</tool-use-id>")
ANALYSIS_COMMAND_RE = re.compile(r"<command-name>/?" + re.escape(ANALYSIS_SKILL))
MESSAGE = (
    "Review finished. To record why the findings matter, run the "
    f"`{ANALYSIS_SKILL}` skill (optional; it asks for your confirmation before changing anything)."
)


class Event(NamedTuple):
    kind: str  # "tool_use" | "tool_result" | "text"
    name: str = ""  # tool name (tool_use)
    text: str = ""  # text or tool_result content
    tool_input: dict | None = None
    id: str = ""  # tool_use id (tool_use) or tool_use_id (tool_result)


def _flatten(content: object) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(b.get("text", "") for b in content if isinstance(b, dict))
    return ""


def iter_events(transcript: Path) -> Iterator[Event]:
    try:
        lines = transcript.read_text(encoding="utf-8").splitlines()
    except OSError:
        return
    for line in lines:
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:
            continue
        # Queued notifications (task-notification) carry a top-level "content".
        content = (entry.get("message") or {}).get("content") or entry.get("content")
        if isinstance(content, str):
            yield Event("text", text=content)
        elif isinstance(content, list):
            for block in content:
                if not isinstance(block, dict):
                    continue
                kind = block.get("type")
                if kind == "tool_use":
                    yield Event("tool_use", name=block.get("name", ""), tool_input=block.get("input") or {},
                                id=block.get("id", ""))
                elif kind == "tool_result":
                    yield Event("tool_result", text=_flatten(block.get("content")), id=block.get("tool_use_id", ""))
                elif kind == "text":
                    yield Event("text", text=block.get("text", ""))


def _is_review_launch(event: Event) -> bool:
    tool_input = event.tool_input or {}
    return (event.name == "Agent" and tool_input.get("subagent_type") == REVIEW_AGENT) or (
        event.name == "Skill" and tool_input.get("skill") == REVIEW_SKILL
    )


def review_state(transcript: Path) -> tuple[int, bool]:
    """Return (finished reviews seen, whether the latest one still lacks its analysis)."""
    launched: set[str] = set()
    done: set[str] = set()
    reviews = 0
    pending = False

    def finish() -> None:
        nonlocal reviews, pending
        reviews += 1
        pending = True

    for event in iter_events(transcript):
        tool_input = event.tool_input or {}
        if event.kind == "tool_use":
            if event.name == "ReportFindings":
                finish()
            elif _is_review_launch(event):
                launched.add(event.id)
            elif event.name == "Skill" and tool_input.get("skill") == ANALYSIS_SKILL:
                pending = False
        elif event.kind == "tool_result":
            if event.id in launched and not any(m in event.text for m in ASYNC_MARKERS):
                launched.discard(event.id)
                done.add(event.id)
                finish()
        else:
            if ANALYSIS_COMMAND_RE.search(event.text):
                pending = False
            match = NOTICE_ID_RE.search(event.text)
            notice_id = match.group(1).strip() if match else ""
            if notice_id and notice_id in done:
                continue
            if notice_id in launched or CODE_REVIEW_DONE_RE.search(event.text):
                launched.discard(notice_id)
                if notice_id:
                    done.add(notice_id)
                finish()
    return reviews, pending


def analysis_pending(transcript: Path) -> bool:
    return review_state(transcript)[1]


def _reminded_count(state_file: Path) -> int:
    try:
        return int(state_file.read_text(encoding="utf-8").strip() or 0)
    except (OSError, ValueError):
        return 0


def stop(payload: dict, state_dir: Path | None = None) -> dict | None:
    """Show a reminder once per finished review; never block."""
    if payload.get("stop_hook_active"):
        return None
    transcript_path = payload.get("transcript_path")
    if not transcript_path:
        return None
    reviews, pending = review_state(Path(transcript_path))
    if not pending:
        return None
    state_file = (state_dir or Path(tempfile.gettempdir())) / f"review-analysis-{Path(transcript_path).stem}"
    if _reminded_count(state_file) >= reviews:
        return None
    try:
        state_file.write_text(str(reviews), encoding="utf-8")
    except OSError:
        pass
    return {"systemMessage": MESSAGE}


def main(argv: list[str]) -> int:
    mode = argv[1] if len(argv) > 1 else ""
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    result = stop(payload) if mode == "stop" else None
    if result:
        print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
