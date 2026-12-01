from datetime import date

import pytest

from app.api.saving_goals import monthly_contribution


@pytest.mark.parametrize(
    ("remaining", "target_date", "today", "expected"),
    [
        (9_001, date(2027, 2, 28), date(2026, 12, 1), 3_001),
        (10_000, None, date(2026, 12, 1), None),
        (10_000, date(2026, 11, 30), date(2026, 12, 1), None),
        (0, date(2026, 11, 30), date(2026, 12, 1), 0),
    ],
)
def test_monthly_contribution(remaining, target_date, today, expected) -> None:
    assert monthly_contribution(remaining, target_date, today) == expected
