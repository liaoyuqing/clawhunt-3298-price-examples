"""AC3 核对：Markdown 计算结果 ↔ CSV 期望值 ↔ 引擎复算 三方一致。

步骤：
1. 用引擎重新渲染三份文档，与仓库中已提交的版本逐字比对（防止文档过期）；
2. 解析 docs/QUOTE-EXAMPLES.md 每个示例的「核对锚点」与结果表；
3. 与 docs/expected-values.csv 的期望列、引擎现算值三方比对（15 行全量，不是抽样）；
4. 单独把 5 行打印成对照表作为抽查记录；
5. 校验 7 类边界均至少对应 1 个示例。
"""

from __future__ import annotations

import csv
import io
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
for _path in (ROOT, ROOT / "scripts"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import generate_docs
from examples.boundaries import BOUNDARIES
from pricing.render import CSV_COLUMNS

SPOT_CHECK = ("E01", "E05", "E08", "E09", "E15")
SECTION_HEADING = re.compile(r"^### 示例 (\d{2}) ·")
ANCHOR_LINE = re.compile(r"核对锚点\*\*：`(.*)`")

CSV_FIELD = {
    "unit": "expected_workstation_unit_price_fen",
    "hour": "expected_meeting_hour_price_fen",
    "session": "expected_meeting_session_amount_fen",
    "monthly": "expected_monthly_rent_fen",
    "first_rent": "expected_first_rent_fen",
    "deposit": "expected_deposit_fen",
    "property": "expected_first_property_fee_fen",
    "first": "expected_first_payment_fen",
    "status": "expected_status",
    "reason": "expected_reason_code",
}

TABLE_LABEL = {
    "monthly": "月租合计",
    "first_rent": "首期租金",
    "deposit": "押金",
    "property": "首期物业费",
    "first": "首期应付",
}


def split_sections(markdown: str) -> dict:
    sections = {}
    current = None
    buffer = []
    for line in markdown.splitlines():
        match = SECTION_HEADING.match(line)
        if match:
            if current is not None:
                sections[current] = "\n".join(buffer)
            current = f"E{int(match.group(1)):02d}"
            buffer = [line]
        elif current is not None:
            buffer.append(line)
    if current is not None:
        sections[current] = "\n".join(buffer)
    return sections


def parse_anchor(section: str) -> dict | None:
    for line in section.splitlines():
        match = ANCHOR_LINE.search(line)
        if not match:
            continue
        fields = {}
        for part in match.group(1).split():
            if "=" in part:
                key, value = part.split("=", 1)
                fields[key] = value
        return fields
    return None


def parse_result_table(section: str) -> dict:
    rows = {}
    for line in section.splitlines():
        if not line.startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) < 2:
            continue
        label = cells[0].replace("**", "").strip()
        value = cells[1].replace("**", "").replace(",", "").strip()
        if not value or not value.isdigit():
            continue
        rows.setdefault(label, value)
    return rows


def lookup(rows: dict, prefix: str) -> str | None:
    for label, value in rows.items():
        if label.startswith(prefix):
            return value
    return None


def expected_values(result) -> dict:
    ws = result.workstation_lines[0] if result.workstation_lines else None
    mt = result.meeting_lines[0] if result.meeting_lines else None
    return {
        "unit": str(ws.unit_price_fen) if ws else "",
        "hour": str(mt.unit_price_fen) if mt else "",
        "session": str(mt.session_amount_fen) if mt else "",
        "monthly": str(result.monthly_rent_fen),
        "first_rent": str(result.first_rent_fen),
        "deposit": str(result.deposit_fen),
        "property": str(result.property_fee_fen),
        "first": str(result.first_payment_fen),
        "status": result.status,
        "reason": result.reason_code or "",
    }


def parse_boundary_rows(text: str) -> dict:
    rows = {}
    for line in text.splitlines():
        if not line.startswith("| B"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) >= 4 and cells[0].startswith("B"):
            rows[cells[0]] = cells[3]
    return rows


def main() -> int:
    problems = []
    documents, results = generate_docs.build_documents()
    for name, regenerated in documents.items():
        path = ROOT / "docs" / name
        if not path.exists():
            problems.append(f"缺少 docs/{name}")
            continue
        committed = path.read_text(encoding="utf-8")
        if committed != regenerated:
            problems.append(f"docs/{name} 与引擎重新生成的结果不一致，请运行 python scripts/generate_docs.py")
        else:
            print(f"PASS docs/{name} 与引擎重新生成的结果逐字一致（{len(committed)} 字符）")

    markdown = documents["QUOTE-EXAMPLES.md"]
    csv_text = documents["expected-values.csv"]
    boundary_text = documents["boundary-coverage.md"]

    sections = split_sections(markdown)
    if len(sections) != 15:
        problems.append(f"Markdown 示例小节数为 {len(sections)}，期望 15")
    else:
        print("PASS Markdown 示例小节数 = 15")
    for token in ("**输入参数**", "**逐步计算**", "**取整说明**", "**核对锚点**", "**结果"):
        count = markdown.count(token)
        if count != 15:
            problems.append(f"Markdown 中 {token} 出现 {count} 次，期望 15 次")
        else:
            print(f"PASS 每个示例都有 {token.replace('**', '')}（15 处）")

    reader = csv.DictReader(io.StringIO(csv_text))
    csv_rows = list(reader)
    if tuple(reader.fieldnames or ()) != CSV_COLUMNS:
        problems.append("CSV 表头与 CSV_COLUMNS 不一致")
    if len(csv_rows) != 15:
        problems.append(f"CSV 数据行为 {len(csv_rows)}，期望 15")
    else:
        print(f"PASS CSV 表头 {len(CSV_COLUMNS)} 列、数据行 15 行")
    csv_by_id = {row["case_id"]: row for row in csv_rows}

    boundary_rows = parse_boundary_rows(boundary_text)
    if len(boundary_rows) != 7:
        problems.append(f"边界对照表有 {len(boundary_rows)} 行，期望 7")
    else:
        print("PASS 边界对照表 7 行")

    results_by_id = {result.request.case_id: result for result in results}
    for case_id, result in results_by_id.items():
        section = sections.get(case_id)
        if section is None:
            problems.append(f"{case_id} 在 Markdown 中缺少示例小节")
            continue
        anchor = parse_anchor(section)
        table = parse_result_table(section)
        csv_row = csv_by_id.get(case_id)
        expected = expected_values(result)
        if anchor is None:
            problems.append(f"{case_id} 缺少核对锚点")
            continue
        if csv_row is None:
            problems.append(f"{case_id} 在 CSV 中缺少对应行")
            continue
        for key, value in expected.items():
            if anchor.get(key) != value:
                problems.append(
                    f"{case_id} 锚点 {key} = {anchor.get(key)!r}，引擎复算为 {value!r}"
                )
            csv_value = csv_row.get(CSV_FIELD[key])
            if csv_value != value:
                problems.append(
                    f"{case_id} CSV {CSV_FIELD[key]} = {csv_value!r}，引擎复算为 {value!r}"
                )
        for key, label in TABLE_LABEL.items():
            table_value = lookup(table, label)
            if table_value != expected[key]:
                problems.append(
                    f"{case_id} 结果表「{label}」= {table_value!r}，期望 {expected[key]!r}"
                )
        print(
            f"PASS {case_id} Markdown↔CSV↔引擎一致 "
            f"（单价 {anchor.get('unit') or '—':>7} / 小时价 {anchor.get('hour') or '—':>6} "
            f"/ 月租 {anchor.get('monthly')} / 首期应付 {anchor.get('first')}）"
        )

    print()
    print("抽查 5 行（Markdown 解析值 vs CSV 期望值 vs 引擎复算值）：")
    for index, case_id in enumerate(SPOT_CHECK, start=1):
        result = results_by_id[case_id]
        row = csv_by_id[case_id]
        expected = expected_values(result)
        anchor = parse_anchor(sections[case_id]) or {}
        matched = all(row.get(CSV_FIELD[key]) == expected[key] for key in expected) and all(
            anchor.get(key) == expected[key] for key in expected
        )
        print(f"[抽查 {index}/5] {case_id} {result.request.company}")
        print(
            f"  输入     : {result.request.term_months} 个月 / "
            f"{result.payment_label or result.request.payment_method} / "
            f"折扣 {result.request.discount_rate}"
        )
        print(
            f"  Markdown : 单价 {anchor.get('unit') or '—'} 分 / "
            f"月租 {anchor.get('monthly')} 分 / 首期应付 {anchor.get('first')} 分"
        )
        print(
            f"  CSV      : 单价 {row['expected_workstation_unit_price_fen'] or '—'} 分 / "
            f"月租 {row['expected_monthly_rent_fen']} 分 / "
            f"首期应付 {row['expected_first_payment_fen']} 分"
        )
        print(
            f"  引擎复算 : 单价 {expected['unit'] or '—'} 分 / "
            f"月租 {expected['monthly']} 分 / 首期应付 {expected['first']} 分"
        )
        print(f"  结论     : {'PASS' if matched else 'FAIL'}")
        if not matched:
            problems.append(f"{case_id} 抽查三方不一致")

    print()
    for boundary in BOUNDARIES:
        documented = boundary_rows.get(boundary["id"], "")
        missing = [case_id for case_id in boundary["case_ids"] if case_id not in documented]
        if not boundary["case_ids"]:
            problems.append(f"{boundary['id']} 没有任何对应示例")
        elif missing:
            problems.append(f"{boundary['id']} 对照表未列出示例 {missing}")
        else:
            print(
                f"PASS {boundary['id']} {boundary['title']}：示例 "
                f"{'、'.join(boundary['case_ids'])}"
            )
    covered = sum(1 for boundary in BOUNDARIES if boundary["case_ids"])
    if covered != 7:
        problems.append(f"边界覆盖 {covered}/7")
    else:
        print(f"PASS 边界覆盖 {covered}/7 类均有示例")

    print()
    if problems:
        for problem in problems:
            print(f"FAIL {problem}")
        print(f"结论：FAIL（{len(problems)} 项不一致）")
        return 1
    print("结论：PASS —— 15 行 CSV、15 段 Markdown 结果与引擎复算完全一致，7 类边界均有示例。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
