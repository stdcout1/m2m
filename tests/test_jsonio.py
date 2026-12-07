"""Timestamps: the real clock unless M2M_CREATED_UTC pins it."""

from m2m.jsonio import utc_now


def test_utc_now_ignores_source_date_epoch(monkeypatch):
    # The Nix dev shell sets SOURCE_DATE_EPOCH=315532800 (1980-01-01) for reproducible builds;
    # honouring it stamped every result file with 1980 and broke "latest run" selection.
    monkeypatch.delenv("M2M_CREATED_UTC", raising=False)
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "315532800")
    assert not utc_now().startswith("1980")
    monkeypatch.setenv("M2M_CREATED_UTC", "2026-12-06T00:00:00Z")
    assert utc_now() == "2026-12-06T00:00:00Z"
