"""文档一致性测试：Markdown、CSV 与引擎三方对齐（AC1、AC3）。"""

from __future__ import annotations

import csv
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

import check_docs
import generate_docs

ENV = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")


class DocsConsistencyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.documents, cls.results = generate_docs.build_documents()

    def test_docs_on_disk_are_generated_from_code(self):
        for name, text in self.documents.items():
            with self.subTest(document=name):
                on_disk = (ROOT / "docs" / name).read_text(encoding="utf-8")
                self.assertEqual(on_disk, text, f"{name} 与生成结果不一致，请重跑 scripts/generate_docs.py")

    def test_examples_markdown_has_fifteen_sections(self):
        text = self.documents["QUOTE-EXAMPLES.md"]
        for result in self.results:
            case_id = result.request.case_id
            with self.subTest(case=case_id):
                self.assertIn(f"### 示例 {int(case_id[1:]):02d} ·", text)
        self.assertEqual(text.count("**输入参数**"), 15)
        self.assertEqual(text.count("**逐步计算**"), 15)
        self.assertEqual(text.count("**取整说明**"), 15)
        self.assertEqual(text.count("**核对锚点**"), 15)

    def test_csv_has_expected_header_and_rows(self):
        reader = csv.DictReader(self.documents["expected-values.csv"].splitlines())
        rows = list(reader)
        self.assertEqual(tuple(reader.fieldnames), check_docs.CSV_COLUMNS)
        self.assertEqual(len(rows), 15)

    def test_boundary_table_lists_seven_rows(self):
        text = self.documents["boundary-coverage.md"]
        rows = [line for line in text.splitlines() if line.startswith("| B")]
        self.assertEqual(len(rows), 7)
        for index in range(1, 8):
            self.assertTrue(any(line.startswith(f"| B{index} ") for line in rows))

    def test_check_docs_script_passes(self):
        completed = subprocess.run(
            [sys.executable, "scripts/check_docs.py"],
            cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8",
            errors="replace", env=ENV,
        )
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        self.assertIn("结论：PASS", completed.stdout)
        self.assertIn("抽查 5 行", completed.stdout)


if __name__ == "__main__":
    unittest.main()
