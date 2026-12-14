"""把引擎结果渲染成 Markdown 文档与 CSV 期望值。

文档里的每个金额都直接取自 QuoteResult，模板内不手写任何计算结果；
check_docs.py 会重新解析渲染出来的文本，与 CSV、引擎三方比对。
"""

from __future__ import annotations

from decimal import Decimal

from . import rules
from .money import exact_text, fen_to_yuan_text, format_percent


def _fen(value):
    return "" if value is None else f"{value:,}"


def _yuan(value):
    return "" if value is None else fen_to_yuan_text(value)


def _cap_label(kind):
    return {"half_day": "半天封顶后", "full_day": "全天封顶后", "hourly": "按小时"}[kind]


def _anchor(result):
    """机器可读的核对锚点：与 CSV 的期望列一一对应。"""
    ws = result.workstation_lines[0] if result.workstation_lines else None
    mt = result.meeting_lines[0] if result.meeting_lines else None
    unit = ws.unit_price_fen if ws else ""
    hour = mt.unit_price_fen if mt else ""
    session = mt.session_amount_fen if mt else ""
    return (
        f"case={result.request.case_id} status={result.status}"
        f" unit={unit} hour={hour} session={session}"
        f" monthly={result.monthly_rent_fen}"
        f" first_rent={result.first_rent_fen}"
        f" deposit={result.deposit_fen}"
        f" property={result.property_fee_fen}"
        f" first={result.first_payment_fen}"
        f" reason={result.reason_code or ''}"
    )


def _rules_section():
    lines = ["## 1. 计算规则", ""]
    lines.append(
        "成交单价 = 目录价 × 付款方式系数 × 长租系数 × (1 − 折扣率)，"
        "计算结果按分四舍五入（小数部分恰为 0.5 分时向上进位）。"
    )
    lines.append("")
    lines.append("**付款方式系数与首期月数**")
    lines.append("")
    lines.append("| 付款方式 | 系数 | 首期月数 |")
    lines.append("| --- | --- | --- |")
    for code in ("monthly", "quarterly", "semiannual", "annual"):
        method = rules.PAYMENT_METHODS[code]
        lines.append(f"| {method['label']} | {method['coefficient']} | {method['first_period_months']} |")
    lines.append("")
    lines.append("**长租系数**")
    lines.append("")
    lines.append("| 租期 | 系数 |")
    lines.append("| --- | --- |")
    lines.append("| 满 24 个月 | 0.92 |")
    lines.append("| 满 12 个月、未满 24 个月 | 0.95 |")
    lines.append("| 未满 12 个月 | 1.00 |")
    lines.append("")
    lines.append("**虚构目录价**")
    lines.append("")
    lines.append("| 编号 | 项目 | 计价单位 | 目录价（元） |")
    lines.append("| --- | --- | --- | --- |")
    for code, item in rules.CATALOG.items():
        lines.append(
            f"| {code} | {item['label']} | {item['unit']} | {fen_to_yuan_text(item['price_fen'])} |"
        )
    lines.append("")
    lines.append("**首期应付与其他口径**")
    lines.append("")
    lines.append(
        f"- 首期应付 = 首期租金（月租 × 首期月数） + 押金（月租 × {rules.DEPOSIT_MONTHS} 个月）"
        f" + 首期物业费（{fen_to_yuan_text(rules.PROPERTY_FEE_PER_SEAT_FEN)} 元/工位·月 × 工位 × 首期月数）。"
    )
    lines.append(
        f"- 折扣率 ≤ {format_percent(rules.PERSONAL_DISCOUNT_LIMIT)} 时业务员可直接出价；"
        "超过上限需主管审批，个人报价按 DISCOUNT_OVER_LIMIT 拒绝。"
    )
    lines.append("- 付款方式为年付时，租期必须 ≥ 12 个月，否则按 ANNUAL_TERM_TOO_SHORT 拒绝出价。")
    lines.append(
        f"- 会议室连续时长 0.5–10 小时、按 0.5 小时取整；满 4 小时按半天价封顶"
        f"（4 小时 × 成交小时价 × {rules.MEETING_HALF_DAY_FACTOR}），满 8 小时按全天价封顶"
        f"（8 小时 × 成交小时价 × {rules.MEETING_FULL_DAY_FACTOR}）。"
    )
    lines.append(
        "- 全程使用整分整数运算（不使用浮点数）；舍入只发生在成交单价、成交小时价、单场金额三处，"
        "月租与首期各项均由整数分相乘得到。"
    )
    lines.append("")
    return lines


def _index_section(results, notes):
    lines = ["## 2. 示例索引", ""]
    lines.append("| 编号 | 企业（虚构） | 场景 | 覆盖边界 | 月租（分） | 首期应付（分） |")
    lines.append("| --- | --- | --- | --- | --- | --- |")
    for result in results:
        note = notes[result.request.case_id]
        marks = "、".join(note["boundaries"]) if note["boundaries"] else "—"
        lines.append(
            f"| {result.request.case_id} | {result.request.company} | {note['summary']} "
            f"| {marks} | {result.monthly_rent_fen:,} | {result.first_payment_fen:,} |"
        )
    lines.append("")
    return lines


def _result_table(result):
    lines = []
    if result.quoted:
        lines.append("**结果（以分为整数）**")
        lines.append("")
        lines.append("| 项目 | 金额（分） | 金额（元） |")
        lines.append("| --- | --- | --- |")
        for line in result.lines:
            if line.kind == "workstation":
                lines.append(
                    f"| 成交单价 · {line.label}（元/工位·月） | {_fen(line.unit_price_fen)} "
                    f"| {_yuan(line.unit_price_fen)} |"
                )
                lines.append(
                    f"| 月租 · {line.label} | {_fen(line.monthly_rent_fen)} | {_yuan(line.monthly_rent_fen)} |"
                )
            else:
                lines.append(
                    f"| 成交小时价 · {line.label}（元/小时） | {_fen(line.unit_price_fen)} "
                    f"| {_yuan(line.unit_price_fen)} |"
                )
                lines.append(
                    f"| 单场金额 · {line.label}（{_cap_label(line.cap_kind)}） "
                    f"| {_fen(line.session_amount_fen)} | {_yuan(line.session_amount_fen)} |"
                )
                lines.append(
                    f"| 月租 · {line.label} × {line.sessions_per_month} 场 "
                    f"| {_fen(line.monthly_rent_fen)} | {_yuan(line.monthly_rent_fen)} |"
                )
        lines.append(
            f"| **月租合计** | {_fen(result.monthly_rent_fen)} | {_yuan(result.monthly_rent_fen)} |"
        )
        lines.append(
            f"| 首期租金（{result.first_period_months} 个月） "
            f"| {_fen(result.first_rent_fen)} | {_yuan(result.first_rent_fen)} |"
        )
        lines.append(
            f"| 押金（{rules.DEPOSIT_MONTHS} 个月月租） "
            f"| {_fen(result.deposit_fen)} | {_yuan(result.deposit_fen)} |"
        )
        if result.seat_count:
            prop = f"{result.first_period_months} 个月 × {result.seat_count} 工位"
        else:
            prop = "无工位明细"
        lines.append(
            f"| 首期物业费（{prop}） | {_fen(result.property_fee_fen)} | {_yuan(result.property_fee_fen)} |"
        )
        lines.append(
            f"| **首期应付** | **{_fen(result.first_payment_fen)}** | **{_yuan(result.first_payment_fen)}** |"
        )
    else:
        lines.append("**结果：拒绝出价**")
        lines.append("")
        lines.append(
            f"原因码 `{result.reason_code}`：{result.reason_text}。"
            "被拒绝的请求不产生报价，下列金额按 0 分记录。"
        )
        lines.append("")
        lines.append("| 项目 | 金额（分） | 金额（元） |")
        lines.append("| --- | --- | --- |")
        lines.append("| 成交单价 | 0 | 0.00 |")
        lines.append("| **月租合计** | 0 | 0.00 |")
        lines.append("| 首期租金 | 0 | 0.00 |")
        lines.append("| 押金 | 0 | 0.00 |")
        lines.append("| 首期物业费 | 0 | 0.00 |")
        lines.append("| **首期应付** | **0** | **0.00** |")
    return lines


def _rounding_summary(result):
    if not result.quoted:
        return "拒绝出价不产生金额，单价、月租与首期应付均记为 0 分，不涉及舍入。"
    notes = []
    for step in result.steps:
        if not step.rounding:
            continue
        if not step.label.endswith(("成交单价", "成交小时价", "单场金额")):
            continue
        if "进位" in step.rounding or "舍去" in step.rounding:
            notes.append(f"{step.label}：{step.rounding}")
    tail = "月租与首期各项均由取整后的整数分相乘，没有二次舍入。"
    if not notes:
        return "所有乘积本身即为整数分，未发生进位或舍去；" + tail
    return "；".join(notes) + "；" + tail


def render_example(result, note, boundary_titles):
    req = result.request
    lines = [f"### 示例 {req.case_id[1:]} · {note['summary']}", ""]
    lines.append(f"**场景**：{note['scenario']}")
    lines.append("")
    if note["boundaries"]:
        marks = "；".join(f"{bid} {boundary_titles[bid]}" for bid in note["boundaries"])
        lines.append(f"**覆盖边界**：{marks}")
    else:
        lines.append("**覆盖边界**：无（常规报价，用于核对首期应付与取整口径）")
    lines.append("")
    lines.append("**输入参数**")
    lines.append("")
    lines.append("| 参数 | 取值 | 说明 |")
    lines.append("| --- | --- | --- |")
    lines.append(f"| 企业名称 | {req.company}（虚构） | 虚构名称，不对应真实主体 |")
    # 输入表取自请求本身：被拒绝的示例也要能完整复现原始输入。
    lines.append(f"| 明细行数 | {len(req.lines)} | 工位与会议室分别计算后合并 |")
    for index, line in enumerate(req.lines, start=1):
        catalog = rules.catalog_item(line.item_code)
        if line.kind == "workstation":
            detail = f"目录价 {_yuan(catalog['price_fen'])} 元/工位·月 × {line.seats} 工位"
        else:
            detail = (
                f"目录价 {_yuan(catalog['price_fen'])} 元/小时，"
                f"每月 {line.sessions_per_month} 场 × {line.session_hours} 小时/场"
            )
        lines.append(f"| 明细 {index} | {line.item_code} {catalog['label']} | {detail} |")
    method = rules.payment_method(req.payment_method)
    lines.append(
        f"| 租期 | {req.term_months} 个月 | {rules.long_lease_label(req.term_months)}，"
        f"长租系数 {rules.long_lease_coefficient(req.term_months)} |"
    )
    lines.append(
        f"| 付款方式 | {method['label']} | 系数 {method['coefficient']}，"
        f"首期 {method['first_period_months']} 个月 |"
    )
    lines.append(
        f"| 折扣率 | {format_percent(req.discount_rate)} "
        f"| 个人权限上限 {format_percent(rules.PERSONAL_DISCOUNT_LIMIT)} |"
    )
    lines.append("")
    lines.append("**逐步计算**")
    lines.append("")
    for index, step in enumerate(result.steps, start=1):
        text = f"{index}. **{step.label}**：{step.expression} → {step.value_text}"
        if step.rounding:
            text += f"；{step.rounding}"
        lines.append(text)
    lines.append("")
    lines.extend(_result_table(result))
    lines.append("")
    lines.append(f"**取整说明**：{_rounding_summary(result)}")
    lines.append("")
    lines.append(f"**核对锚点**：`{_anchor(result)}`")
    lines.append("")
    return lines


def render_examples_doc(results, notes, boundary_titles):
    lines = ["# 会员空间平台 · 报价计算示例集（15 个示例与按分取整核对）", ""]
    lines.append(
        "> 本文件由 `scripts/generate_docs.py` 从 `pricing/` 计算引擎与 `examples/` 用例数据生成，请勿手工编辑。"
    )
    lines.append(
        "> 全部企业名称、目录价、系数、折扣与金额均为虚构值，不对应任何真实企业、真实报价或个人信息。"
    )
    lines.append("")
    lines.extend(_rules_section())
    lines.extend(_index_section(results, notes))
    lines.append("## 3. 示例明细")
    lines.append("")
    for result in results:
        lines.extend(render_example(result, notes[result.request.case_id], boundary_titles))
    lines.append("## 4. 期望值文件与一致性核对")
    lines.append("")
    lines.append("- `docs/expected-values.csv`：15 行期望值（输入列 + 期望输出列），可直接作为单元测试期望值。")
    lines.append("- `docs/boundary-coverage.md`：7 类边界覆盖对照表。")
    lines.append(
        "- `python scripts/check_docs.py`：重新解析本文件的核对锚点与结果表，"
        "与 CSV、引擎三方比对，并单独抽查 5 行。"
    )
    lines.append("")
    lines.append(
        f"本文件共 {len(results)} 个示例，金额全部以分为整数；一致性与边界覆盖由 `tests/` 下的单元测试复跑。"
    )
    lines.append("")
    return "\n".join(lines) + "\n"


def _boundary_highlight(boundary, results):
    bid = boundary["id"]
    first = results[boundary["case_ids"][0]]
    if bid == "B1":
        line = first.meeting_lines[0]
        raw = Decimal(line.session_hours) * Decimal(line.unit_price_fen)
        return (
            f"{first.request.case_id} 每场连续 {line.session_hours} 小时：按小时 {exact_text(raw)} 分 → "
            f"半天价封顶 {line.session_amount_fen:,} 分/场，月租 {line.monthly_rent_fen:,} 分"
        )
    if bid == "B2":
        parts = []
        for case_id in boundary["case_ids"]:
            item = results[case_id]
            parts.append(
                f"{case_id} 租期 {item.request.term_months} 个月 → 长租系数 "
                f"{item.long_lease_coefficient}"
            )
        return "；".join(parts)
    if bid == "B3":
        return (
            f"{first.request.case_id} 折扣率 0% → 折扣因子 {first.discount_factor}，"
            f"单价 = 目录价 × {first.payment_coefficient} × {first.long_lease_coefficient}"
        )
    if bid == "B4":
        return (
            f"{first.request.case_id} 折扣率 {format_percent(first.request.discount_rate)} "
            f"= 个人权限上限，仍可出价；成交单价 {first.headline_unit_price_fen:,} 分"
        )
    if bid == "B5":
        line = (first.workstation_lines or first.meeting_lines)[0]
        label = "成交单价" if first.workstation_lines else "成交小时价"
        return (
            f"{first.request.case_id} {label}精确值 {line.unit_price_exact} 分 "
            f"→ 四舍五入 {line.unit_price_fen:,} 分（0.5 分进位）"
        )
    if bid == "B6":
        seat_total = sum(line.monthly_rent_fen for line in first.workstation_lines)
        meeting_total = sum(line.monthly_rent_fen for line in first.meeting_lines)
        return (
            f"{first.request.case_id} 工位月租 {seat_total:,} 分 + 会议室月租 "
            f"{meeting_total:,} 分 = 月租合计 {first.monthly_rent_fen:,} 分"
        )
    if bid == "B7":
        return (
            f"{first.request.case_id} 年付 + 租期 {first.request.term_months} 个月 → "
            f"拒绝（{first.reason_code}），首期应付 {first.first_payment_fen} 分"
        )
    return f"{first.request.case_id} 已覆盖该边界"


def render_boundary_doc(boundaries, results, notes):
    by_id = {result.request.case_id: result for result in results}
    lines = ["# 七类边界覆盖对照表", ""]
    lines.append(
        "> 由 `scripts/generate_docs.py` 从 `examples/boundaries.py` 与 `pricing/` 引擎生成；"
        "`python scripts/check_docs.py` 会校验 7 类边界均至少对应 1 个示例。"
    )
    lines.append("")
    lines.append("| 边界编号 | 边界类型 | 规则口径 | 对应示例 | 示例要点 |")
    lines.append("| --- | --- | --- | --- | --- |")
    covered = 0
    for boundary in boundaries:
        case_ids = "、".join(boundary["case_ids"])
        if boundary["case_ids"]:
            covered += 1
        lines.append(
            f"| {boundary['id']} | {boundary['title']} | {boundary['rule']} "
            f"| {case_ids} | {_boundary_highlight(boundary, by_id)} |"
        )
    lines.append(
        f"| 合计 | {len(boundaries)} 类 | — | {len(results)} 个示例 "
        f"| {covered}/{len(boundaries)} 类均有示例 |"
    )
    lines.append("")
    lines.append("## 逐类明细")
    for boundary in boundaries:
        lines.append("")
        lines.append(f"### {boundary['id']} {boundary['title']}")
        lines.append("")
        lines.append(f"- 规则口径：{boundary['rule']}")
        for case_id in boundary["case_ids"]:
            result = by_id[case_id]
            lines.append(
                f"- 示例 {case_id}（{result.request.company}，{notes[case_id]['summary']}）："
                f"核对锚点 `{_anchor(result)}`"
            )
        lines.append(f"- 覆盖校验：PASS（{len(boundary['case_ids'])} 个示例）")
    lines.append("")
    return "\n".join(lines) + "\n"


CSV_COLUMNS = (
    "case_id",
    "company",
    "workstation_item",
    "seats",
    "meeting_item",
    "meeting_sessions_per_month",
    "meeting_session_hours",
    "term_months",
    "payment_method",
    "payment_label",
    "discount_rate",
    "payment_coefficient",
    "long_lease_coefficient",
    "discount_factor",
    "expected_workstation_unit_price_fen",
    "expected_meeting_hour_price_fen",
    "expected_meeting_session_amount_fen",
    "expected_monthly_rent_fen",
    "expected_first_rent_fen",
    "expected_deposit_fen",
    "expected_first_property_fee_fen",
    "expected_first_payment_fen",
    "expected_status",
    "expected_reason_code",
)


def render_csv(results):
    rows = [",".join(CSV_COLUMNS)]
    for result in results:
        req = result.request
        # 输入列取自请求本身：被拒绝的示例也要能在 CSV 里看到原始输入。
        ws_input = next((line for line in req.lines if line.kind == "workstation"), None)
        mt_input = next((line for line in req.lines if line.kind == "meeting"), None)
        ws = result.workstation_lines[0] if result.workstation_lines else None
        mt = result.meeting_lines[0] if result.meeting_lines else None
        quoted = result.quoted
        row = [
            req.case_id,
            req.company,
            ws_input.item_code if ws_input else "",
            str(ws_input.seats) if ws_input else "0",
            mt_input.item_code if mt_input else "",
            str(mt_input.sessions_per_month) if mt_input else "",
            str(mt_input.session_hours) if mt_input else "",
            str(req.term_months),
            req.payment_method,
            rules.payment_label(req.payment_method),
            f"{req.discount_rate:.2f}",
            str(result.payment_coefficient) if quoted else "",
            str(result.long_lease_coefficient) if quoted else "",
            str(result.discount_factor) if quoted else "",
            str(ws.unit_price_fen) if ws and quoted else "",
            str(mt.unit_price_fen) if mt and quoted else "",
            str(mt.session_amount_fen) if mt and quoted else "",
            str(result.monthly_rent_fen),
            str(result.first_rent_fen),
            str(result.deposit_fen),
            str(result.property_fee_fen),
            str(result.first_payment_fen),
            result.status,
            result.reason_code or "",
        ]
        rows.append(",".join(row))
    return "\n".join(rows) + "\n"
