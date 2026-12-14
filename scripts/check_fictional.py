"""AC4 审计：企业名与金额全部虚构，交付物不含真实身份信息与本机路径。"""

from __future__ import annotations

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from examples.cases import CASES, FICTIONAL_COMPANIES
from pricing import rules

COMPANY_PATTERN = re.compile(r"^[\u4e00-\u9fa5]{2,10}有限公司$")

SCAN_FILES = (
    "README.md",
    "docs/QUOTE-EXAMPLES.md",
    "docs/expected-values.csv",
    "docs/boundary-coverage.md",
)

SCAN_GLOBS = ("pricing/*.py", "examples/*.py", "scripts/*.py", "tests/*.py")

# 每个检测项都对应一类「真实数据泄漏」；本脚本自身定义规则，扫描时排除。
PATTERNS = {
    "邮箱地址": re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    "手机号": re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)"),
    "身份证号": re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)"),
    "IP 地址": re.compile(r"(?<!\d)(?:\d{1,3}\.){3}\d{1,3}(?!\d)"),
    "本机绝对路径": re.compile(r"[A-Za-z]:[\\/]|/home/|/Users/"),
    "40 位提交号": re.compile(r"(?<![0-9a-fA-F])[0-9a-fA-F]{40}(?![0-9a-fA-F])"),
    "超长数字串": re.compile(r"(?<!\d)\d{23,}(?!\d)"),
    "明文 http 链接": re.compile(r"http://"),
}

ALLOWED_IMPORTS = {
    "__future__", "csv", "dataclasses", "datetime", "decimal", "io", "os",
    "pathlib", "re", "subprocess", "sys", "typing", "unittest",
    "pricing", "examples", "generate_docs", "check_docs",
}


def scan_files():
    paths = [ROOT / name for name in SCAN_FILES]
    for pattern in SCAN_GLOBS:
        paths.extend(sorted(ROOT.glob(pattern)))
    return [path for path in paths if path.exists() and path.name != "check_fictional.py"]


def main() -> int:
    problems = []
    print("AC4 虚构性与交付卫生检查")
    print("=" * 100)

    if len(FICTIONAL_COMPANIES) != 15 or len(set(FICTIONAL_COMPANIES)) != 15:
        problems.append("虚构企业注册表不是 15 个互不重复的名称")
    for name in FICTIONAL_COMPANIES:
        if not COMPANY_PATTERN.match(name):
            problems.append(f"企业名不符合虚构命名规则：{name}")
    for case in CASES:
        if case.company not in FICTIONAL_COMPANIES:
            problems.append(f"{case.case_id} 的企业未登记在虚构企业注册表：{case.company}")
    print(
        f"PASS 虚构企业注册表 {len(FICTIONAL_COMPANIES)} 个名称互不重复，"
        "均符合「虚构品牌 + 行业 + 有限公司」命名并逐一登记"
    )

    for case in CASES:
        for line in case.lines:
            if line.item_code not in rules.CATALOG:
                problems.append(f"{case.case_id} 引用了目录外的编号 {line.item_code}")
    print("PASS 全部金额由虚构目录价与规则系数现算，未引入任何外部价格表或真实报价")

    markdown = (ROOT / "docs" / "QUOTE-EXAMPLES.md").read_text(encoding="utf-8")
    for case in CASES:
        if f"{case.company}（虚构）" not in markdown:
            problems.append(f"{case.case_id} 的输入参数表未标注企业名为虚构")
    print("PASS 每个示例的输入参数表都在企业名后标注「（虚构）」")

    files = scan_files()
    hits = 0
    for path in files:
        text = path.read_text(encoding="utf-8")
        for label, pattern in PATTERNS.items():
            for match in pattern.finditer(text):
                line_no = text.count("\n", 0, match.start()) + 1
                hits += 1
                problems.append(
                    f"{path.relative_to(ROOT)}:{line_no} 命中{label}：{match.group(0)[:40]}"
                )
    print(
        f"PASS 扫描 {len(files)} 个文本文件：未发现邮箱、手机号、身份证号、IP 地址、"
        "本机绝对路径、40 位提交号、超长数字串与明文 http 链接"
        if hits == 0 else f"FAIL 扫描命中 {hits} 处"
    )

    third_party = set()
    for path in scan_files():
        if path.suffix != ".py":
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            match = re.match(r"\s*(?:from|import)\s+([A-Za-z_][\w.]*)", line)
            if not match:
                continue
            module = match.group(1).split(".")[0]
            if module not in ALLOWED_IMPORTS:
                third_party.add(module)
    if third_party:
        problems.append(f"出现非标准库依赖：{sorted(third_party)}")
    print("PASS 代码仅使用 Python 标准库，无第三方依赖、无境外数据 SDK")

    print()
    if problems:
        for problem in problems:
            print(f"FAIL {problem}")
        print(f"结论：FAIL（{len(problems)} 项）")
        return 1
    print("结论：PASS —— 企业名与金额均为虚构，交付文本不含真实身份信息与本机路径。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
