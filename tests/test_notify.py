"""Offline tests for Telegram digest delivery (contribradar.notify).

The HTTP layer (``requests.post``) is replaced with a recorder, and the
environment is controlled with monkeypatch — no network, fake credentials.
"""

import pytest
import requests

from contribradar import notify

FAKE_TOKEN = "123456:fake-token-for-tests"
FAKE_CHAT = "424242"


class FakeResponse:
    def raise_for_status(self):
        return None


@pytest.fixture
def calls(monkeypatch):
    """Record every requests.post call; return the list of (url, kwargs)."""
    recorded = []

    def fake_post(url, **kwargs):
        recorded.append((url, kwargs))
        return FakeResponse()

    monkeypatch.setattr(notify.requests, "post", fake_post)
    return recorded


@pytest.fixture
def creds(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", FAKE_TOKEN)
    monkeypatch.setenv("TELEGRAM_CHAT_ID", FAKE_CHAT)


def test_skips_gracefully_without_env(monkeypatch, capsys):
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    assert notify.send_digest("# digest") is False
    assert "skipped" in capsys.readouterr().out


def test_skips_when_only_one_var_set(monkeypatch, capsys):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", FAKE_TOKEN)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    assert notify.send_digest("# digest") is False
    assert "skipped" in capsys.readouterr().out


def test_short_digest_sent_as_one_message(calls, creds):
    text = "# ContribRadar — weekly digest\n\none find"
    assert notify.send_digest(text) is True
    assert len(calls) == 1
    url, kwargs = calls[0]
    assert url == f"https://api.telegram.org/bot{FAKE_TOKEN}/sendMessage"
    assert kwargs["data"]["chat_id"] == FAKE_CHAT
    assert kwargs["data"]["text"] == text


def test_env_values_tolerate_pasted_prefix(monkeypatch, calls):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", f"TELEGRAM_BOT_TOKEN={FAKE_TOKEN}")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", f" telegram_chat_id={FAKE_CHAT} ")
    assert notify.send_digest("short") is True
    url, _ = calls[0]
    assert url == f"https://api.telegram.org/bot{FAKE_TOKEN}/sendMessage"


def test_long_digest_sends_summary_plus_document(calls, creds, tmp_path):
    text = "# ContribRadar — weekly digest\n\n" + ("x" * 5000)
    digest_file = tmp_path / "digest.md"
    digest_file.write_text(text, encoding="utf-8")
    assert notify.send_digest(text, digest_file) is True
    assert len(calls) == 2
    msg_url, msg_kwargs = calls[0]
    assert msg_url.endswith("/sendMessage")
    assert len(msg_kwargs["data"]["text"]) <= notify.MESSAGE_LIMIT
    doc_url, doc_kwargs = calls[1]
    assert doc_url == f"https://api.telegram.org/bot{FAKE_TOKEN}/sendDocument"
    assert doc_kwargs["data"]["chat_id"] == FAKE_CHAT
    filename, payload, _ctype = doc_kwargs["files"]["document"]
    assert filename == "digest.md"
    assert payload == text.encode("utf-8")


def test_http_failure_returns_false_not_exception(monkeypatch, creds):
    def boom(url, **kwargs):
        raise requests.ConnectionError("no network in tests")

    monkeypatch.setattr(notify.requests, "post", boom)
    assert notify.send_digest("short") is False


# -- CLI wiring: scan triggers delivery only when asked --------------------

import argparse

from contribradar import cli
from fixtures import make_issue, make_repo


class FakeClient:
    def search_issues(self, query, per_page=20):
        return [make_issue()]

    def get_repo(self, full_name):
        return make_repo()

    def external_merge_in_last_days(self, full_name, now=None):
        return True

    def open_pr_issue_refs(self, full_name):
        return set()

    def get_issue_comments(self, full_name, number):
        return []


def _scan_args(tmp_path, **overrides):
    args = argparse.Namespace(
        config=None,
        state_dir=str(tmp_path),
        include_seen=False,
        notify=None,
    )
    for key, value in overrides.items():
        setattr(args, key, value)
    return args


def test_scan_notifies_when_flag_passed(monkeypatch, tmp_path):
    sent = []
    monkeypatch.setattr(cli, "send_digest", lambda text, path: sent.append(text) or True)
    assert cli.run_scan(_scan_args(tmp_path, notify=True), client=FakeClient()) == 0
    assert len(sent) == 1


def test_scan_notifies_when_config_enables_it(monkeypatch, tmp_path):
    config_file = tmp_path / "config.json"
    config_file.write_text('{"notify": true}', encoding="utf-8")
    sent = []
    monkeypatch.setattr(cli, "send_digest", lambda text, path: sent.append(text) or True)
    args = _scan_args(tmp_path, notify=None)
    args.config = str(config_file)
    assert cli.run_scan(args, client=FakeClient()) == 0
    assert len(sent) == 1


def test_scan_silent_by_default(monkeypatch, tmp_path):
    sent = []
    monkeypatch.setattr(cli, "send_digest", lambda text, path: sent.append(text) or True)
    assert cli.run_scan(_scan_args(tmp_path), client=FakeClient()) == 0
    assert sent == []
