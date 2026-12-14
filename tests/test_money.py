"""金额取整口径的单元测试（AC1「以分为单位」与 B5「0.5 分」）。"""

from __future__ import annotations

import sys
import unittest
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pricing.money import exact_text, fen_to_yuan_text, format_percent, rounding_note, to_fen


class MoneyTest(unittest.TestCase):
    def test_round_half_up_on_exact_half(self):
        self.assertEqual(to_fen(Decimal("117771.5")), 117772)
        self.assertEqual(to_fen(Decimal("100.5")), 101)
        self.assertEqual(to_fen(Decimal("0.5")), 1)

    def test_round_half_up_below_and_above(self):
        self.assertEqual(to_fen(Decimal("117771.49")), 117771)
        self.assertEqual(to_fen(Decimal("117771.51")), 117772)

    def test_integer_fen_is_unchanged(self):
        self.assertEqual(to_fen(Decimal("117772")), 117772)
        self.assertIsInstance(to_fen(Decimal("117772")), int)

    def test_exact_text_trims_trailing_zeros(self):
        self.assertEqual(exact_text(Decimal("117771.5")), "117,771.5")
        self.assertEqual(exact_text(Decimal("126500")), "126,500")

    def test_fen_to_yuan_text(self):
        self.assertEqual(fen_to_yuan_text(117772), "1,177.72")
        self.assertEqual(fen_to_yuan_text(0), "0.00")
        self.assertEqual(fen_to_yuan_text(706632), "7,066.32")

    def test_format_percent(self):
        self.assertEqual(format_percent(Decimal("0.15")), "15%")
        self.assertEqual(format_percent(Decimal("0.05")), "5%")
        self.assertEqual(format_percent(Decimal("0")), "0%")

    def test_rounding_note_points_out_half_fen(self):
        note = rounding_note(Decimal("117771.5"), 117772)
        self.assertIn("0.5 分", note)
        self.assertIn("117,772", note)
        self.assertEqual(rounding_note(Decimal("117772"), 117772), "精确值本身就是整数分，无需舍入")


if __name__ == "__main__":
    unittest.main()
