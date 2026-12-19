"""Trek permit cost calculation. Pure, Django-free: no DB or request access here,
so it can be unit tested directly against plain data.
"""

from dataclasses import dataclass, field
from decimal import Decimal

UNIT_PER_PERSON = "per_person"
UNIT_PER_PERSON_PER_DAY = "per_person_per_day"
UNIT_PER_GROUP = "per_group"


@dataclass
class FeeLine:
    """One permit fee line as known today. amount=None means no published,
    sourced row exists yet for this region/nationality combination."""

    name: str
    amount: Decimal | None
    currency: str = ""
    unit: str = ""
    source_url: str = ""
    checked_on: object = None


@dataclass
class ComputedLine:
    name: str
    verified: bool
    currency: str = ""
    unit: str = ""
    amount: Decimal | None = None
    computed_total: Decimal | None = None
    how_computed: str = ""
    source_url: str = ""
    checked_on: object = None


@dataclass
class CurrencyTotal:
    currency: str
    group_total: Decimal
    per_person: Decimal


@dataclass
class PermitCostResult:
    lines: list = field(default_factory=list)
    currency_totals: list = field(default_factory=list)
    has_unverified: bool = False


def calculate_permit_cost(fee_lines, people, days):
    """Compute per-line and group totals for a set of fee lines.

    `people` and `days` must be positive integers. A fee line with amount=None
    is reported as unverified and excluded from every total.
    """
    if people < 1:
        raise ValueError("people must be at least 1")
    if days < 1:
        raise ValueError("days must be at least 1")

    computed_lines = []
    group_totals = {}
    has_unverified = False

    for line in fee_lines:
        if line.amount is None:
            computed_lines.append(ComputedLine(name=line.name, verified=False, how_computed="Fee not verified yet"))
            has_unverified = True
            continue

        if line.unit == UNIT_PER_PERSON:
            total = line.amount * people
            how_computed = f"{line.amount} x {people} traveller(s)"
        elif line.unit == UNIT_PER_PERSON_PER_DAY:
            total = line.amount * people * days
            how_computed = f"{line.amount} x {people} traveller(s) x {days} day(s)"
        elif line.unit == UNIT_PER_GROUP:
            total = line.amount
            how_computed = f"{line.amount} flat, per group"
        else:
            raise ValueError(f"Unknown fee unit: {line.unit!r}")

        group_totals[line.currency] = group_totals.get(line.currency, Decimal("0")) + total
        computed_lines.append(
            ComputedLine(
                name=line.name,
                verified=True,
                currency=line.currency,
                unit=line.unit,
                amount=line.amount,
                computed_total=total,
                how_computed=how_computed,
                source_url=line.source_url,
                checked_on=line.checked_on,
            )
        )

    currency_totals = [
        CurrencyTotal(currency=currency, group_total=total, per_person=total / people)
        for currency, total in group_totals.items()
    ]

    return PermitCostResult(lines=computed_lines, currency_totals=currency_totals, has_unverified=has_unverified)
