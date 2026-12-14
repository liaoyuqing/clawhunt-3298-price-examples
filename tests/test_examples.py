"""15 个示例的数值一致性测试：CSV 期望值作为单元测试的数据源（AC1、AC3）。"""

from __future__ import annotations

import csv
import subprocess
import sys
import unittest
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from examples.cases import CASES, CASE_NOTES
from examples.boundaries import BOUNDARIES
from pricing import rules
from pricing.engine import MeetingLine, QuoteRequest, WorkstationLine, compute_quote

CSV_PATH = ROOT / "docs" / "expected-values.csv"


def load_rows():
    if not CSV_PATH.exists():
        subprocess.run(
            [sys.executable, "scripts/generate_docs.py"],
            cwd=str(ROOT), check=True,
        )
    with CSV_PATH.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def request_from_row(row):
    lines = []
    if row["workstation_item"]:
        lines.append(WorkstationLine(row["workstation_item"], int(row["seats"])))
    if row["meeting_item"]:
        lines.append(
            MeetingLine(
                row["meeting_item"],
                int(row["meeting_sessions_per_month"]),
                Decimal(row["meeting_session_hours"]),
            )
        )
    return QuoteRequest(
        case_id=row["case_id"],
        company=row["company"],
        term_months=int(row["term_months"]),
        payment_method=row["payment_method"],
        discount_rate=Decimal(row["discount_rate"]),
        lines=tuple(lines),
    )


def expected_from_result(result):
    ws = result.workstation_lines[0] if result.workstation_lines else None
    mt = result.meeting_lines[0] if result.meeting_lines else None
    return {
        "expected_workstation_unit_price_fen": str(ws.unit_price_fen) if ws else "",
        "expected_meeting_hour_price_fen": str(mt.unit_price_fen) if mt else "",
        "expected_meeting_session_amount_fen": str(mt.session_amount_fen) if mt else "",
        "expected_monthly_rent_fen": str(result.monthly_rent_fen),
        "expected_first_rent_fen": str(result.first_rent_fen),
        "expected_deposit_fen": str(result.deposit_fen),
        "expected_first_property_fee_fen": str(result.property_fee_fen),
        "expected_first_payment_fen": str(result.first_payment_fen),
        "expected_status": result.status,
        "expected_reason_code": result.reason_code or "",
    }


class ExampleSetTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = load_rows()
        cls.by_id = {row["case_id"]: row for row in cls.rows}
        cls.results = {result.request.case_id: result for result in map(compute_quote, CASES)}

    def test_fifteen_examples(self):
        self.assertEqual(len(CASES), 15)
        self.assertEqual(len(self.rows), 15)
        self.assertEqual(set(self.by_id), {case.case_id for case in CASES})
        self.assertEqual(set(CASE_NOTES), set(self.by_id))

    def test_csv_inputs_match_registry(self):
        for case in CASES:
            row = self.by_id[case.case_id]
            with self.subTest(case=case.case_id):
                self.assertEqual(row["company"], case.company)
                self.assertEqual(int(row["term_months"]), case.term_months)
                self.assertEqual(row["payment_method"], case.payment_method)
                self.assertEqual(Decimal(row["discount_rate"]), case.discount_rate)
                seats = [line for line in case.lines if line.kind == "workstation"]
                self.assertEqual(len(seats), 1 if row["workstation_item"] else 0)

    def test_csv_expectations_match_engine(self):
        for row in self.rows:
            result = compute_quote(request_from_row(row))
            expected = expected_from_result(result)
            for column, value in expected.items():
                with self.subTest(case=row["case_id"], column=column):
                    self.assertEqual(row[column], value)

    def test_quoted_quotes_have_steps_and_integer_fen(self):
        for case in CASES:
            result = self.results[case.case_id]
            if not result.quoted:
                continue
            with self.subTest(case=case.case_id):
                self.assertGreaterEqual(len(result.steps), 6)
                self.assertIsInstance(result.monthly_rent_fen, int)
                self.assertEqual(
                    result.first_payment_fen,
                    result.first_rent_fen + result.deposit_fen + result.property_fee_fen,
                )

    def test_zero_discount_example(self):
        result = self.results["E01"]
        self.assertEqual(result.request.discount_rate, Decimal("0"))
        self.assertEqual(result.discount_factor, Decimal("1"))
        line = result.workstation_lines[0]
        self.assertEqual(line.unit_price_fen, rules.CATALOG["WS-C01"]["price_fen"])

    def test_long_lease_threshold_examples(self):
        twelve = self.results["E05"]
        twenty_four = self.results["E04"]
        self.assertEqual(twelve.request.term_months, 12)
        self.assertEqual(twelve.long_lease_coefficient, Decimal("0.95"))
        self.assertEqual(twenty_four.request.term_months, 24)
        self.assertEqual(twenty_four.long_lease_coefficient, Decimal("0.92"))

    def test_half_fen_example_rounds_up(self):
        result = self.results["E08"]
        line = result.workstation_lines[0]
        expected_exact = Decimal(126500) * Decimal("0.98") * Decimal("1.00") * Decimal("0.95")
        self.assertEqual(expected_exact, Decimal("117771.5"))
        self.assertEqual(line.unit_price_fen, 117772)
        self.assertIn("0.5 分", line.steps[0].rounding)

    def test_meeting_cap_example(self):
        line = self.results["E06"].meeting_lines[0]
        self.assertEqual(line.session_hours, Decimal("4.5"))
        self.assertEqual(line.cap_kind, "half_day")
        self.assertEqual(line.session_amount_fen, line.cap_fen)
        self.assertLess(line.session_amount_fen, 9 * line.unit_price_fen // 2)

    def test_mixed_quote_example(self):
        result = self.results["E09"]
        self.assertEqual(len(result.workstation_lines), 1)
        self.assertEqual(len(result.meeting_lines), 1)
        self.assertEqual(
            result.monthly_rent_fen,
            result.monthly_workstation_fen + result.monthly_meeting_fen,
        )
        parts = sum(line.monthly_rent_fen for line in result.lines)
        self.assertEqual(result.monthly_rent_fen, parts)

    def test_annual_short_lease_example_rejected(self):
        result = self.results["E15"]
        self.assertEqual(result.request.payment_method, "annual")
        self.assertEqual(result.request.term_months, 9)
        self.assertEqual(result.status, "rejected")
        self.assertEqual(result.reason_code, "ANNUAL_TERM_TOO_SHORT")
        self.assertEqual(result.first_payment_fen, 0)

    def test_all_seven_boundaries_cover_examples(self):
        self.assertEqual(len(BOUNDARIES), 7)
        for boundary in BOUNDARIES:
            with self.subTest(boundary=boundary["id"]):
                self.assertGreaterEqual(len(boundary["case_ids"]), 1)
                for case_id in boundary["case_ids"]:
                    self.assertIn(case_id, self.by_id)


if __name__ == "__main__":
    unittest.main()
