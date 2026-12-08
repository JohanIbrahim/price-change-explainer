"""STEP 1: money.py - read messy numbers as exact decimals. Never float.

The legacy files write numbers many ways ("1,234.50", "RM 12.30", " 12.3 ", "(4.00)"). Anything we cannot read
for sure comes back as None so the caller can flag it, instead of guessing.
"""
import re
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

CURRENCY_WORDS = re.compile(r"(?i)\b(rm|myr|usd|us\$|eur|sgd|jpy|cny|rmb|thb|idr|gbp)\b|[$€¥£]")
CENT = Decimal("0.01")


def to_decimal(value) -> Decimal | None:
    """A cell value -> Decimal, or None when it is blank or not a clear number."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, Decimal):
        return value
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, float):
        return Decimal(repr(value))  # repr keeps what Excel stored (0.1 -> "0.1"), not the binary tail
    text = CURRENCY_WORDS.sub("", str(value)).strip().replace(" ", "").replace(" ", "")
    if not text or text in {"-", "--", "n/a", "N/A"}:
        return None
    negative = text.startswith("(") and text.endswith(")")
    text = text.strip("()")
    if re.fullmatch(r"-?\d{1,3}(,\d{3})+(\.\d+)?", text):
        text = text.replace(",", "")  # 1,234.50
    elif re.fullmatch(r"-?\d+,\d{1,4}", text):
        text = text.replace(",", ".")  # 12,30 (decimal comma)
    if not re.fullmatch(r"-?\d+(\.\d+)?|-?\.\d+", text):
        return None
    try:
        number = Decimal(text)
    except InvalidOperation:
        return None
    return -number if negative else number


def per_unit(price: Decimal, price_per) -> Decimal:
    """Price quoted per 1, 100 or 1000 units -> price for one unit (exact, no rounding)."""
    per = to_decimal(price_per) or Decimal(1)
    return price / per


def rm(value: Decimal | None) -> str:
    """Display only: 2 decimal places, half up. Sums are always done on the unrounded values."""
    return "-" if value is None else f"{value.quantize(CENT, rounding=ROUND_HALF_UP):,}"
