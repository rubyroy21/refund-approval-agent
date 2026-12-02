"""Tests for rupee formatting (Indian digit grouping: lakhs and crores)."""
import pytest

from money import format_inr


@pytest.mark.parametrize("amount, text", [
    (0, "₹0"),
    (99, "₹99"),
    (26.7, "₹26.70"),
    (1499.5, "₹1,499.50"),
    (54990, "₹54,990"),
    (100000, "₹1,00,000"),        # one lakh
    (1234567.89, "₹12,34,567.89"),
    (10000000, "₹1,00,00,000"),   # one crore
])
def test_format_inr(amount, text):
    assert format_inr(amount) == text
