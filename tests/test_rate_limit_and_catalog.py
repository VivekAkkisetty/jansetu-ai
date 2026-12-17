from datetime import date, timedelta

from backend.ingestion.catalog import title_for
from backend.security import rate_limit as rl


def test_session_limiter_enforces_gap_and_cap(monkeypatch):
    monkeypatch.setattr(rl, "MAX_PER_SESSION", 2)
    s = rl.SessionLimiter()
    assert s.check(0.0) is None
    assert "wait" in s.check(1.0)  # too soon
    assert s.check(10.0) is None
    assert "reached" in s.check(100.0)  # cap of 2 reached


def test_daily_limiter_resets_next_day(monkeypatch):
    monkeypatch.setattr(rl, "MAX_PER_DAY", 1)
    d = rl.DailyLimiter(day=date(2026, 12, 17))
    assert d.check(date(2026, 12, 17)) is None
    assert "limit" in d.check(date(2026, 12, 17))
    assert d.check(date(2026, 12, 17) + timedelta(days=1)) is None


def test_readable_titles():
    assert title_for("pm-kisan_ekyc-note_en") == "PM-KISAN note on eKYC modes"
    assert title_for("unknown-doc") == "unknown-doc"
