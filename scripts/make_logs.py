"""生成 docs/checks/*.log 证据日志：真实执行命令、原样保存输出。"""

from __future__ import annotations

import datetime
import os
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
CHECKS = ROOT / "docs" / "checks"

JOBS = (
    (
        "ac1-examples.log",
        "AC1：15 个示例的输入表、逐步计算与以分为单位的金额结果",
        [sys.executable, "scripts/audit_cases.py"],
    ),
    (
        "ac2-boundaries.log",
        "AC2：七类边界覆盖对照表逐类核对",
        [sys.executable, "scripts/audit_boundaries.py"],
    ),
    (
        "ac3-csv-markdown.log",
        "AC3：CSV 期望值与 Markdown 计算结果一致（15 行全量 + 5 行抽查）",
        [sys.executable, "scripts/check_docs.py"],
    ),
    (
        "ac4-fictional.log",
        "AC4：虚构数据登记与交付卫生扫描",
        [sys.executable, "scripts/check_fictional.py"],
    ),
    (
        "tests-unittest.log",
        "全部单元测试（Python 标准库 unittest）",
        [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
    ),
)


def main() -> int:
    CHECKS.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    failures = []
    for name, title, command in JOBS:
        completed = subprocess.run(
            command, cwd=str(ROOT), capture_output=True, text=True,
            encoding="utf-8", errors="replace", env=env,
        )
        output = (completed.stdout or "") + (completed.stderr or "")
        output = output.replace(str(ROOT), "<repo>").strip()
        timestamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        body = "\n".join([
            f"# {title}",
            f"# 命令（在仓库根目录执行）：{' '.join(command[1:])}",
            "# 说明：由 python scripts/make_logs.py 真实执行后写入，输出未经手工修改。",
            f"# 生成时间（UTC）：{timestamp}",
            "",
            output,
            "",
            f"EXIT={completed.returncode}",
            "",
        ])
        (CHECKS / name).write_text(body, encoding="utf-8", newline="")
        status = "PASS" if completed.returncode == 0 else "FAIL"
        print(f"{status} docs/checks/{name} EXIT={completed.returncode}")
        if completed.returncode != 0:
            failures.append(name)
    print()
    if failures:
        print(f"有 {len(failures)} 份日志退出码非 0：{failures}")
        return 1
    print(f"全部 {len(JOBS)} 份证据日志已写入 docs/checks/，EXIT 均为 0")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
