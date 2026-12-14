"""生成交付文档：示例明细、CSV 期望值、7 类边界覆盖对照表。"""

from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from examples.boundaries import BOUNDARIES, BOUNDARY_TITLES
from examples.cases import CASES, CASE_NOTES
from pricing.engine import compute_all
from pricing.render import render_boundary_doc, render_csv, render_examples_doc

DOCS = ROOT / "docs"


def build_documents():
    """返回 {文件名: 文本} 与引擎结果，供生成与一致性核对共用。"""
    results = compute_all(CASES)
    documents = {
        "QUOTE-EXAMPLES.md": render_examples_doc(results, CASE_NOTES, BOUNDARY_TITLES),
        "expected-values.csv": render_csv(results),
        "boundary-coverage.md": render_boundary_doc(BOUNDARIES, results, CASE_NOTES),
    }
    return documents, results


def main() -> int:
    documents, results = build_documents()
    DOCS.mkdir(exist_ok=True)
    for name, text in documents.items():
        path = DOCS / name
        with path.open("w", encoding="utf-8", newline="") as handle:
            handle.write(text)
        print(f"wrote docs/{name}: {len(text)} 字符 / {text.count(chr(10))} 行")
    quoted = sum(1 for result in results if result.quoted)
    covered = sum(1 for boundary in BOUNDARIES if boundary["case_ids"])
    print(
        f"examples={len(results)} quoted={quoted} rejected={len(results) - quoted} "
        f"boundaries={len(BOUNDARIES)} covered={covered}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
