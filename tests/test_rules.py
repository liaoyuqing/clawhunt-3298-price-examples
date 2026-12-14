"""计价规则与边界规则的单元测试（AC2 的规则层证据）。"""

from __future__ import annotations

import sys
import unittest
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pricing.engine import MeetingLine, QuoteRequest, WorkstationLine, compute_quote
from pricing.rules import (
    DEPOSIT_MONTHS,
    MEETING_FULL_DAY_FACTOR,
    MEETING_HALF_DAY_FACTOR,
    PERSONAL_DISCOUNT_LIMIT,
    PROPERTY_FEE_PER_SEAT_FEN,
    long_lease_coefficient,
    payment_method,
)


def seat_quote(term, payment="monthly", discount="0", seats=4, item="WS-A01"):
    return compute_quote(
        QuoteRequest(
            case_id="T-1", company="试验空间有限公司", term_months=term,
            payment_method=payment, discount_rate=Decimal(discount),
            lines=(WorkstationLine(item, seats),),
        )
    )


def meeting_quote(hours, sessions=2, term=6):
    return compute_quote(
        QuoteRequest(
            case_id="T-2", company="试验空间有限公司", term_months=term,
            payment_method="monthly", discount_rate=Decimal("0"),
            lines=(MeetingLine("MR-M", sessions, Decimal(hours)),),
        )
    )


def capped_hours(factor: str, hours: int, hourly: int = 26800) -> int:
    return int(
        (Decimal(hours * hourly) * Decimal(factor)).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    )


class CoefficientTest(unittest.TestCase):
    def test_payment_coefficients(self):
        expected = {"monthly": ("1.00", 1), "quarterly": ("0.98", 3), "semiannual": ("0.96", 6), "annual": ("0.93", 12)}
        for method, (coefficient, months) in expected.items():
            spec = payment_method(method)
            self.assertEqual(str(spec["coefficient"]), coefficient)
            self.assertEqual(spec["first_period_months"], months)

    def test_long_lease_thresholds(self):
        self.assertEqual(str(long_lease_coefficient(11)), "1.00")
        self.assertEqual(str(long_lease_coefficient(12)), "0.95")
        self.assertEqual(str(long_lease_coefficient(23)), "0.95")
        self.assertEqual(str(long_lease_coefficient(24)), "0.92")
        self.assertEqual(str(long_lease_coefficient(36)), "0.92")

    def test_annual_short_lease_rejected(self):
        result = seat_quote(term=9, payment="annual")
        self.assertEqual(result.status, "rejected")
        self.assertEqual(result.reason_code, "ANNUAL_TERM_TOO_SHORT")
        self.assertEqual(result.first_payment_fen, 0)

    def test_annual_twelve_months_accepted(self):
        self.assertEqual(seat_quote(term=12, payment="annual").status, "quoted")

    def test_discount_at_limit_accepted(self):
        self.assertEqual(seat_quote(term=12, discount=str(PERSONAL_DISCOUNT_LIMIT)).status, "quoted")

    def test_discount_above_limit_rejected(self):
        result = seat_quote(term=12, discount="0.16")
        self.assertEqual(result.status, "rejected")
        self.assertEqual(result.reason_code, "DISCOUNT_OVER_LIMIT")

    def test_term_out_of_range_rejected(self):
        self.assertEqual(seat_quote(term=0).reason_code, "TERM_OUT_OF_RANGE")
        self.assertEqual(seat_quote(term=37).reason_code, "TERM_OUT_OF_RANGE")


class MeetingTierTest(unittest.TestCase):
    def test_duration_must_be_half_hour_step(self):
        self.assertEqual(meeting_quote(2.25).reason_code, "MEETING_DURATION_OUT_OF_RANGE")
        self.assertEqual(meeting_quote(10.5).reason_code, "MEETING_DURATION_OUT_OF_RANGE")
        self.assertEqual(meeting_quote(0.5).status, "quoted")

    def test_under_four_hours_has_no_cap(self):
        line = meeting_quote(3.5).lines[0]
        self.assertEqual(line.cap_kind, "hourly")
        self.assertEqual(line.session_amount_fen, 3 * 26800 + 26800 // 2)
        self.assertIsNone(line.cap_fen)

    def test_four_hours_is_half_day_cap(self):
        line = meeting_quote(4).lines[0]
        self.assertEqual(line.cap_kind, "half_day")
        self.assertEqual(line.cap_fen, capped_hours(str(MEETING_HALF_DAY_FACTOR), 4))
        self.assertEqual(line.session_amount_fen, line.cap_fen)
        self.assertLess(line.session_amount_fen, 4 * 26800)

    def test_seven_hours_still_half_day_cap(self):
        self.assertEqual(meeting_quote(7).lines[0].cap_kind, "half_day")

    def test_eight_hours_is_full_day_cap(self):
        line = meeting_quote(8).lines[0]
        self.assertEqual(line.cap_kind, "full_day")
        self.assertEqual(line.session_amount_fen, capped_hours(str(MEETING_FULL_DAY_FACTOR), 8))

    def test_ten_hours_still_full_day_cap(self):
        self.assertEqual(
            meeting_quote(10).lines[0].session_amount_fen,
            meeting_quote(8).lines[0].session_amount_fen,
        )


class FeeFormulaTest(unittest.TestCase):
    def test_first_payment_identity(self):
        result = seat_quote(term=18, payment="quarterly", discount="0.05", seats=6)
        self.assertEqual(
            result.first_payment_fen,
            result.first_rent_fen + result.deposit_fen + result.property_fee_fen,
        )

    def test_deposit_is_two_months_rent(self):
        result = seat_quote(term=12)
        self.assertEqual(result.deposit_fen, result.monthly_rent_fen * DEPOSIT_MONTHS)

    def test_property_fee_per_seat_month(self):
        result = seat_quote(term=12, seats=4)
        self.assertEqual(
            result.property_fee_fen,
            PROPERTY_FEE_PER_SEAT_FEN * 4 * payment_method("monthly")["first_period_months"],
        )

    def test_meeting_only_quote_has_no_property_fee(self):
        self.assertEqual(meeting_quote(2).property_fee_fen, 0)


if __name__ == "__main__":
    unittest.main()
