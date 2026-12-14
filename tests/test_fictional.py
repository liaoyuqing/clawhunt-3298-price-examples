"""虚构数据与交付卫生测试（AC4）。"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from examples.cases import CASES, FICTIONAL_COMPANIES

ENV = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
COMPANY_PATTERN = re.compile(r"^[\u4e00-\u9fa5]{2,10}有限公司$")


class FictionalDataTest(unittest.TestCase):
    def test_registry_matches_cases(self):
        self.assertEqual(len(FICTIONAL_COMPANIES), 15)
        self.assertEqual(len(set(FICTIONAL_COMPANIES)), 15)
        self.assertEqual({case.company for case in CASES}, set(FICTIONAL_COMPANIES))

    def test_company_names_are_fictional_pattern(self):
        for name in FICTIONAL_COMPANIES:
            with self.subTest(company=name):
                self.assertRegex(name, COMPANY_PATTERN)

    def test_no_identifier_leaks_in_documents(self):
        completed = subprocess.run(
            [sys.executable, "scripts/check_fictional.py"],
            cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8",
            errors="replace", env=ENV,
        )
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        self.assertIn("结论：PASS", completed.stdout)


if __name__ == "__main__":
    unittest.main()
