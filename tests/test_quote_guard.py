"""A quote with a non-finite price is refused, not carried as NaN."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from server.models import Quote


@pytest.mark.parametrize(
    "bid,ask",
    [
        (float("nan"), 1.0),
        (1.0, float("nan")),
        (float("inf"), 1.0),
        (1.0, float("inf")),
        (float("-inf"), 1.0),
    ],
)
def test_a_non_finite_quote_is_rejected(bid, ask):
    with pytest.raises(ValidationError):
        Quote(bid=bid, ask=ask)


def test_a_non_finite_last_is_rejected():
    with pytest.raises(ValidationError):
        Quote(bid=99.9, ask=100.1, last=float("nan"))


def test_a_normal_quote_still_passes():
    quote = Quote(bid=99.9, ask=100.1, last=100.0)

    assert quote.mid == pytest.approx(100.0)
    assert quote.spread_bps == pytest.approx(20.0)
