"""AC2 审计：7 类边界均至少对应 1 个示例。"""

from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from examples.boundaries import BOUNDARIES
from examples.cases import CASES, CASE_NOTES
from pricing.engine import compute_all
from pricing.render import _boundary_highlight


def main() -> int:
    results = {result.request.case_id: result for result in compute_all(CASES)}
    problems = []
    print("七类边界覆盖核对（AC2）")
    print("=" * 120)
    for boundary in BOUNDARIES:
        cases = boundary["case_ids"]
        untagged = [
            case_id for case_id in cases
            if boundary["id"] not in CASE_NOTES[case_id]["boundaries"]
        ]
        if not cases:
            problems.append(f"{boundary['id']} 没有对应示例")
        if untagged:
            problems.append(f"{boundary['id']} 的示例 {untagged} 未在 CASE_NOTES 中标注该边界")
        status = "PASS" if cases and not untagged else "FAIL"
        print(f"{status} {boundary['id']} {boundary['title']}")
        print(f"     规则：{boundary['rule']}")
        print(f"     示例：{'、'.join(cases)}（{len(cases)} 个）")
        print(f"     要点：{_boundary_highlight(boundary, results)}")
        for case_id in cases:
            result = results[case_id]
            print(
                f"     · {case_id} {result.request.company}："
                f"租期 {result.request.term_months} 个月，"
                f"长租系数 {result.long_lease_coefficient}，"
                f"月租 {result.monthly_rent_fen:,} 分，"
                f"首期应付 {result.first_payment_fen:,} 分，"
                f"状态 {result.status}"
            )
        print()
    covered = sum(1 for boundary in BOUNDARIES if boundary["case_ids"])
    print(f"边界类别数 = {len(BOUNDARIES)}，有示例的类别数 = {covered}")
    print(f"引用到的示例编号：{'、'.join(sorted({c for b in BOUNDARIES for c in b['case_ids']}))}")
    if covered != len(BOUNDARIES):
        problems.append(f"覆盖率 {covered}/{len(BOUNDARIES)}")
    print()
    if problems:
        for problem in problems:
            print(f"FAIL {problem}")
        print("结论：FAIL")
        return 1
    print(f"结论：PASS —— {covered}/{len(BOUNDARIES)} 类边界均至少对应 1 个示例。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
