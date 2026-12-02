"""
money.py - show amounts in Indian rupees, with Indian digit grouping.

    format_inr(54990)    -> "₹54,990"
    format_inr(1234567)  -> "₹12,34,567"
    format_inr(26.7)     -> "₹26.70"

India groups the last three digits, then every two digits after that
(lakhs and crores), unlike the "every three digits" style used elsewhere.
"""


def format_inr(amount) -> str:
    amount = round(float(amount or 0), 2)
    sign = "-" if amount < 0 else ""
    rupees, paise = f"{abs(amount):.2f}".split(".")

    # Group: last 3 digits, then pairs of 2 from the right.
    last_three, rest = rupees[-3:], rupees[:-3]
    pairs = []
    while rest:
        pairs.insert(0, rest[-2:])
        rest = rest[:-2]
    grouped = ",".join(pairs + [last_three])

    # Whole rupees look cleaner without ".00"
    return f"{sign}₹{grouped}" if paise == "00" else f"{sign}₹{grouped}.{paise}"
