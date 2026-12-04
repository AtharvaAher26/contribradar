"""Telegram delivery of the weekly digest (Block 2 of docs/PLAN.md).

Mirrors the JobFinder bot pattern: credentials come only from the
``TELEGRAM_BOT_TOKEN`` / ``TELEGRAM_CHAT_ID`` environment variables, values
pasted together with their variable-name prefix are tolerated, and delivery
is skipped gracefully (a printed note, never an exception) when the
variables are unset. The token is never printed.

Telegram caps a message at 4096 characters: a short digest goes out as one
message; a longer one is sent as a short summary plus the ``digest.md``
file via ``sendDocument``.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import requests

API_BASE = "https://api.telegram.org"
MESSAGE_LIMIT = 4096


def _clean_env(name: str) -> str:
    """Read an env var the way JobFinder does: strip all whitespace (tokens
    never legitimately contain any) and tolerate a pasted ``NAME=`` prefix."""
    import os

    raw = os.environ.get(name, "") or ""
    value = re.sub(r"\s+", "", raw)
    value = re.sub(rf"(?i)^{re.escape(name)}=", "", value)
    return value


def telegram_credentials() -> tuple[str, str] | None:
    """(bot_token, chat_id) from the environment, or None if either is unset."""
    token = _clean_env("TELEGRAM_BOT_TOKEN")
    chat_id = _clean_env("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        return None
    return token, chat_id


def _post(token: str, method: str, **kwargs) -> None:
    resp = requests.post(f"{API_BASE}/bot{token}/{method}", timeout=30, **kwargs)
    resp.raise_for_status()


def _summary(digest_text: str) -> str:
    """Short stand-in message for when the full digest is attached as a file."""
    headline = next((ln.strip() for ln in digest_text.splitlines() if ln.strip()), "")
    meta = next(
        (ln.strip().strip("_") for ln in digest_text.splitlines() if ln.startswith("_Generated")),
        "",
    )
    lines = ["📡 ContribRadar — weekly digest"]
    if headline and headline != lines[0]:
        lines.append(headline.lstrip("# ").strip())
    if meta:
        lines.append(meta)
    lines.append("")
    lines.append("Full digest attached as digest.md.")
    return "\n".join(lines)[:MESSAGE_LIMIT]


def send_digest(digest_text: str, digest_path: Path | None = None) -> bool:
    """Send the digest to Telegram. Returns True on delivery, False when
    skipped or failed — delivery problems never fail the scan itself."""
    creds = telegram_credentials()
    if creds is None:
        print("[telegram] skipped — set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID to enable --notify")
        return False
    token, chat_id = creds
    try:
        if len(digest_text) <= MESSAGE_LIMIT:
            _post(
                token,
                "sendMessage",
                data={
                    "chat_id": chat_id,
                    "text": digest_text,
                    "parse_mode": "Markdown",
                    "disable_web_page_preview": "true",
                },
            )
        else:
            _post(
                token,
                "sendMessage",
                data={
                    "chat_id": chat_id,
                    "text": _summary(digest_text),
                    "disable_web_page_preview": "true",
                },
            )
            if digest_path is not None and Path(digest_path).exists():
                payload = Path(digest_path).read_bytes()
                filename = Path(digest_path).name
            else:
                payload = digest_text.encode("utf-8")
                filename = "digest.md"
            _post(
                token,
                "sendDocument",
                data={"chat_id": chat_id, "caption": "ContribRadar — full weekly digest"},
                files={"document": (filename, payload, "text/markdown")},
            )
    except requests.RequestException as exc:
        print(f"[telegram] failed: {exc}", file=sys.stderr)
        return False
    print("[telegram] digest sent")
    return True
