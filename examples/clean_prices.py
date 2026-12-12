import csv
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import TextIO


@dataclass(frozen=True)
class Close:
    day: date
    price: Decimal


def read_closes(source: TextIO) -> list[Close]:
    """Read one illustrative instrument with columns day,close."""
    rows = csv.DictReader(source)
    if rows.fieldnames != ["day", "close"]:
        raise ValueError("Expected a day,close header")

    closes = {}
    for row in rows:
        if None in row or any(value is None for value in row.values()):
            raise ValueError(f"Wrong number of columns on line {rows.line_num}")

        try:
            day = date.fromisoformat(row["day"])
            price = Decimal(row["close"])
        except (ValueError, InvalidOperation) as error:
            raise ValueError(f"Invalid date or price on line {rows.line_num}") from error

        if not price.is_finite() or price <= 0:
            raise ValueError(f"Invalid closing price on line {rows.line_num}")
        if day in closes:
            raise ValueError(f"Repeated day on line {rows.line_num}")

        closes[day] = Close(day, price)

    return sorted(closes.values(), key=lambda close: close.day)
