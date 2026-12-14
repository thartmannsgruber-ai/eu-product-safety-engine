"""Golden test GT-006: CRM.Daemon must back off when get_updates() fails immediately."""
from __future__ import annotations

import importlib.util
from pathlib import Path
import sys


DAEMON_PATH = Path(__file__).resolve().parent.parent / "scripts" / "crm" / "daemon.py"


def _load_daemon_module(monkeypatch):
    class _DummyBot:
        def get_me(self):
            return {"result": {"username": "dummy"}}

        def get_updates(self, offset=0, timeout=10):
            return []

    class _DummyCrawler:
        def __init__(self, auto_draft=True):
            self.auto_draft = auto_draft

        def crawl(self):
            return []

    import types

    crm_pkg = types.ModuleType("scripts.crm")
    tg_mod = types.ModuleType("scripts.crm.telegram_bot")
    tg_mod.get_default_bot = lambda: _DummyBot()
    ic_mod = types.ModuleType("scripts.crm.crawler")
    ic_mod.InboundMailCrawler = _DummyCrawler

    monkeypatch.setitem(sys.modules, "scripts.crm", crm_pkg)
    monkeypatch.setitem(sys.modules, "scripts.crm.telegram_bot", tg_mod)
    monkeypatch.setitem(sys.modules, "scripts.crm.crawler", ic_mod)

    spec = importlib.util.spec_from_file_location("crm_daemon_under_test", DAEMON_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_gt006_fast_return_triggers_sleep_backoff(monkeypatch) -> None:
    """When get_updates returns in <1s without updates, run_daemon sleeps before retrying."""
    daemon = _load_daemon_module(monkeypatch)
    sleeps: list[float] = []
    monkeypatch.setattr(daemon.time, "sleep", lambda sec: sleeps.append(sec))

    daemon.run_daemon(poll_interval=10, mail_check_interval=3600, max_runs=2)

    assert len(sleeps) == 1
    assert sleeps[0] >= 1.0


def test_gt006_single_run_does_not_sleep(monkeypatch) -> None:
    """--once (max_runs=1) must exit immediately without extra sleep."""
    daemon = _load_daemon_module(monkeypatch)
    sleeps: list[float] = []
    monkeypatch.setattr(daemon.time, "sleep", lambda sec: sleeps.append(sec))

    daemon.run_daemon(poll_interval=10, mail_check_interval=3600, max_runs=1)

    assert sleeps == []
