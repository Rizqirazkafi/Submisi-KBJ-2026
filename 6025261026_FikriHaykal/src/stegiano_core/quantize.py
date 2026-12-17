"""Fixed-point view of a JSON number literal.

PEE runs on integers. The scale is the number of fractional digits already
written in the file, so embedding never invents extra decimal places.
"""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_EVEN


def literal_frac_digits(literal: str) -> int:
    """Fractional digits implied by a JSON number token, including an exponent."""
    text = literal.strip().lower()
    signless = text[1:] if text[:1] in "+-" else text
    if "e" in signless:
        # A positive exponent eats fractional digits. A negative one adds them.
        mantissa, exponent = signless.split("e", 1)
        exp = int(exponent)
        frac = len(mantissa.split(".", 1)[1]) if "." in mantissa else 0
        return max(0, frac - exp)
    if "." in signless:
        return len(signless.split(".", 1)[1])
    return 0


def format_number(value: Decimal, digits: int) -> str:
    """Plain decimal text with exactly ``digits`` fractional places."""
    if digits <= 0:
        return str(int(value.to_integral_value(rounding=ROUND_HALF_EVEN)))
    quantum = Decimal(1).scaleb(-digits)
    quantized = value.quantize(quantum, rounding=ROUND_HALF_EVEN)
    sign = "-" if quantized < 0 else ""
    return sign + format(abs(quantized), f".{digits}f")


class Num:
    """JSON number that remembers the original token."""

    def __init__(self, literal: str) -> None:
        self.literal = str(literal)
        self._digits = literal_frac_digits(self.literal)
        self._forced_digits: int | None = None

    @classmethod
    def parse(cls, literal: str) -> Num:
        """``json.loads`` hook. The argument is the raw token."""
        return cls(literal)

    @property
    def digits(self) -> int:
        if self._forced_digits is not None:
            return self._forced_digits
        return self._digits

    def force_digits(self, digits: int) -> None:
        """Experiment mode (PREC > 0). May add fractional digits on purpose."""
        self._forced_digits = digits

    def decimal(self) -> Decimal:
        return Decimal(self.literal)

    def to_int(self) -> int:
        # Scale by 10**digits so PEE sees an integer and write-back can restore the same places.
        scale = Decimal(10) ** self.digits
        return int((self.decimal() * scale).to_integral_value(rounding=ROUND_HALF_EVEN))

    def set_int(self, value: int) -> None:
        scale = Decimal(10) ** self.digits
        self.literal = format_number(Decimal(value) / scale, self.digits)

    def __repr__(self) -> str:
        return f"Num({self.literal!r})"
