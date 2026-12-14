"""AC1 审计：15 个示例都具备输入、逐步计算与以分为单位的金额结果。"""

from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from examples.cases import CASES, CASE_NOTES, FICTIONAL_COMPANIES
from pricing.engine import compute_all
from pricing.rules import payment_label


def main() -> int:
    results = compute_all(CASES)
    problems = []
    header = (
        "编号 | 企业（虚构） | 明细 | 租期 | 付款 | 折扣 | "
        "单价/小时价（分） | 月租（分） | 首期应付（分） | 步骤数 | 覆盖边界"
    )
    print(header)
    print("-" * 150)
    for result in results:
        request = result.request
        note = CASE_NOTES[request.case_id]
        # 明细取自请求本身：被拒绝的示例也要能看到原始输入行。
        detail = " + ".join(
            [f"{line.item_code} × {line.seats} 工位" for line in request.lines if line.kind == "workstation"]
            + [
                f"{line.item_code} {line.session_hours}h × {line.sessions_per_month} 场"
                for line in request.lines
                if line.kind == "meeting"
            ]
        )
        unit = "—"
        if result.workstation_lines:
            unit = f"{result.workstation_lines[0].unit_price_fen:,}"
        elif result.meeting_lines:
            unit = f"{result.meeting_lines[0].unit_price_fen:,}"
        marks = "、".join(note["boundaries"]) if note["boundaries"] else "—"
        print(
            f"{request.case_id} | {request.company} | {detail} | {request.term_months} 个月 "
            f"| {result.payment_label or payment_label(request.payment_method)} "
            f"| {request.discount_rate:.0%} | {unit} "
            f"| {result.monthly_rent_fen:,} | {result.first_payment_fen:,} "
            f"| {len(result.steps)} | {marks}"
        )
        if not result.steps:
            problems.append(f"{request.case_id} 没有计算步骤")
        if len(request.lines) == 0:
            problems.append(f"{request.case_id} 没有明细行")
        if result.quoted and len(result.steps) < 6:
            problems.append(f"{request.case_id} 计算步骤只有 {len(result.steps)} 条")
        if not isinstance(result.first_payment_fen, int) or result.first_payment_fen < 0:
            problems.append(f"{request.case_id} 首期应付不是非负整数分")
        if result.quoted and result.first_payment_fen != (
            result.first_rent_fen + result.deposit_fen + result.property_fee_fen
        ):
            problems.append(f"{request.case_id} 首期应付 ≠ 首期租金 + 押金 + 首期物业费")

    markdown_path = ROOT / "docs" / "QUOTE-EXAMPLES.md"
    if not markdown_path.exists():
        problems.append("缺少 docs/QUOTE-EXAMPLES.md，请先运行 python scripts/generate_docs.py")
        markdown = ""
    else:
        markdown = markdown_path.read_text(encoding="utf-8")
    print()
    print(f"示例总数 = {len(results)}（AC1 要求 15 个）")
    if len(results) != 15:
        problems.append(f"示例数量为 {len(results)}，不是 15")
    if len({result.request.case_id for result in results}) != len(results):
        problems.append("示例编号存在重复")
    if len(FICTIONAL_COMPANIES) != 15 or len(set(FICTIONAL_COMPANIES)) != 15:
        problems.append("虚构企业注册表不是 15 个互不重复的名称")

    structural = {
        "**输入参数**": 15,
        "**逐步计算**": 15,
        "**取整说明**": 15,
        "**结果": 15,
    }
    for token, expected in structural.items():
        count = markdown.count(token)
        status = "PASS" if count == expected else "FAIL"
        print(f"{status} Markdown 中 {token.replace('**', '')} 出现 {count} 次（期望 {expected}）")
        if count != expected:
            problems.append(f"{token} 出现 {count} 次，期望 {expected} 次")

    quoted = sum(1 for result in results if result.quoted)
    seat_cases = sum(1 for result in results if result.workstation_lines)
    meeting_cases = sum(1 for result in results if result.meeting_lines)
    mixed_cases = sum(
        1 for result in results if result.workstation_lines and result.meeting_lines
    )
    print(
        f"其中：含工位明细 {seat_cases} 个，含会议室明细 {meeting_cases} 个，"
        f"多行混合 {mixed_cases} 个，拒绝出价 {len(results) - quoted} 个"
    )
    print()
    if problems:
        for problem in problems:
            print(f"FAIL {problem}")
        print(f"结论：FAIL（{len(problems)} 项）")
        return 1
    print("结论：PASS —— 15 个示例均具备输入参数、逐步计算与以分为整数的结果。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
