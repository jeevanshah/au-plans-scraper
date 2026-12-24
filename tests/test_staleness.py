"""Prices nobody has confirmed for a month are flagged so the site can leave them out."""
from datetime import datetime, timedelta, timezone

import run


def _ago(days):
    return (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()


def test_is_stale():
    assert not run._is_stale(_ago(3))
    assert run._is_stale(_ago(45))
    assert run._is_stale(None)
