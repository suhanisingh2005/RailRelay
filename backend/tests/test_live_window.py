import sys
from datetime import datetime, timedelta

sys.path.insert(0, "backend")

from common import loaders  # noqa: E402


def test_live_window_covers_long_runs(monkeypatch):
    calls = []
    monkeypatch.setattr(loaders, "fetch_live", lambda no, d: calls.append(d) or {"success": True})
    monkeypatch.setattr(loaders, "_live_cache", {})
    today = datetime.now(loaders.IST).date()
    for days in (-5, -4, -1, 0, 1, 2):
        loaders.load_live("12345", today + timedelta(days=days))
    assert len(calls) == 4  # only -4, -1, 0 and +1 days are asked for