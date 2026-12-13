"""The domain models reject a bar no indicator can use."""
from __future__ import annotations

from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from server.models import Bar

NOW = datetime(2026, 12, 13, 12, 0, tzinfo=timezone.utc)


def _bar(**overrides) -> Bar:
    values = dict(t=NOW, o=100.0, h=101.0, l=99.0, c=100.5, v=10.0)
    values.update(overrides)
    return Bar(**values)


def test_a_plain_bar_is_accepted():
    bar = _bar()

    assert (bar.o, bar.h, bar.l, bar.c) == (100.0, 101.0, 99.0, 100.5)


@pytest.mark.parametrize(
    "overrides",
    [
        {"o": float("nan")},
        {"c": float("inf")},
        {"v": -1.0},
        {"l": 0.0},
        {"h": 0.5, "l": 1.0},
    ],
)
def test_a_bar_no_indicator_can_use_is_refused(overrides):
    with pytest.raises(ValidationError):
        _bar(**overrides)
