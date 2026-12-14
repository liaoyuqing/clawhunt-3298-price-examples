"""15 个虚构报价场景的输入数据。

本模块只放输入（企业、租期、付款方式、折扣率、明细行）与场景说明；
任何金额都由 pricing 引擎现算，不在数据文件里手写结果。
全部企业名称、目录价、系数与金额均为虚构值，不对应任何真实主体。
"""

from decimal import Decimal

from pricing.engine import MeetingLine, QuoteRequest, WorkstationLine

# 本示例集使用的虚构企业名（每个示例一个，互不重复）
FICTIONAL_COMPANIES = (
    "砚青教育科技有限公司",
    "栖梧设计顾问有限公司",
    "澜石数据科技有限公司",
    "叠翠生物科技有限公司",
    "舟野供应链管理有限公司",
    "微澜机器人有限公司",
    "望舒文化传播有限公司",
    "青桁医疗科技有限公司",
    "灰鲸资本管理有限公司",
    "缓山物流科技有限公司",
    "星槎网络技术有限公司",
    "半亩农业科技有限公司",
    "拾光建筑设计有限公司",
    "临江智造有限公司",
    "汀州企业服务有限公司",
)

CASES = (
    QuoteRequest(
        "E01", FICTIONAL_COMPANIES[0], 6, "monthly", Decimal("0.00"),
        (WorkstationLine("WS-C01", 4),),
    ),
    QuoteRequest(
        "E02", FICTIONAL_COMPANIES[1], 18, "quarterly", Decimal("0.05"),
        (WorkstationLine("WS-B01", 6),),
    ),
    QuoteRequest(
        "E03", FICTIONAL_COMPANIES[2], 30, "annual", Decimal("0.08"),
        (WorkstationLine("WS-A02", 4),),
    ),
    QuoteRequest(
        "E04", FICTIONAL_COMPANIES[3], 24, "semiannual", Decimal("0.10"),
        (WorkstationLine("WS-B02", 3),),
    ),
    QuoteRequest(
        "E05", FICTIONAL_COMPANIES[4], 12, "quarterly", Decimal("0.03"),
        (WorkstationLine("WS-A01", 6),),
    ),
    QuoteRequest(
        "E06", FICTIONAL_COMPANIES[5], 12, "monthly", Decimal("0.00"),
        (MeetingLine("MR-M", 4, Decimal("4.5")),),
    ),
    QuoteRequest(
        "E07", FICTIONAL_COMPANIES[6], 9, "monthly", Decimal("0.00"),
        (MeetingLine("MR-S", 6, Decimal("2.5")),),
    ),
    QuoteRequest(
        "E08", FICTIONAL_COMPANIES[7], 9, "quarterly", Decimal("0.05"),
        (WorkstationLine("WS-A01", 6),),
    ),
    QuoteRequest(
        "E09", FICTIONAL_COMPANIES[8], 18, "quarterly", Decimal("0.05"),
        (WorkstationLine("WS-B01", 6), MeetingLine("MR-M", 2, Decimal("5"))),
    ),
    QuoteRequest(
        "E10", FICTIONAL_COMPANIES[9], 12, "monthly", Decimal("0.15"),
        (WorkstationLine("WS-B02", 3),),
    ),
    QuoteRequest(
        "E11", FICTIONAL_COMPANIES[10], 24, "annual", Decimal("0.00"),
        (WorkstationLine("WS-C02", 8),),
    ),
    QuoteRequest(
        "E12", FICTIONAL_COMPANIES[11], 24, "annual", Decimal("0.12"),
        (WorkstationLine("WS-A02", 4), MeetingLine("MR-S", 4, Decimal("3"))),
    ),
    QuoteRequest(
        "E13", FICTIONAL_COMPANIES[12], 3, "monthly", Decimal("0.00"),
        (MeetingLine("MR-S", 8, Decimal("2")),),
    ),
    QuoteRequest(
        "E14", FICTIONAL_COMPANIES[13], 12, "semiannual", Decimal("0.03"),
        (MeetingLine("MR-L", 1, Decimal("8")),),
    ),
    QuoteRequest(
        "E15", FICTIONAL_COMPANIES[14], 9, "annual", Decimal("0.03"),
        (WorkstationLine("WS-B01", 6),),
    ),
)

# 场景说明、索引摘要与覆盖的边界编号（B1–B7 定义见 examples/boundaries.py）
CASE_NOTES = {
    "E01": {
        "summary": "C 级开放工位 × 4 · 6 个月 · 月付 · 折扣 0%",
        "scenario": (
            "虚构企业「砚青教育科技有限公司」为 4 名课程顾问租用 C 级开放工位，租期 6 个月，"
            "月付，不申请折扣。本示例是折扣率为 0 的基准场景，用于验证系数乘积不会引入多余舍入。"
        ),
        "boundaries": ("B3",),
    },
    "E02": {
        "summary": "B 级独立办公室 6 工位 · 18 个月 · 季付 · 折扣 5%",
        "scenario": (
            "虚构企业「栖梧设计顾问有限公司」整租 B 级独立办公室 6 个工位，租期 18 个月，"
            "季付，折扣率 5%。租期已满 12 个月但未满 24 个月，适用 0.95 长租系数。"
        ),
        "boundaries": (),
    },
    "E03": {
        "summary": "A 级独立办公室 4 工位 · 30 个月 · 年付 · 折扣 8%",
        "scenario": (
            "虚构企业「澜石数据科技有限公司」租用 A 级独立办公室 4 个工位，租期 30 个月，"
            "年付，折扣率 8%。年付系数 0.93 与满 24 个月长租系数 0.92 叠加，首期一次性支付 12 个月租金。"
        ),
        "boundaries": (),
    },
    "E04": {
        "summary": "B 级独立办公室 3 工位 · 24 个月 · 半年付 · 折扣 10%",
        "scenario": (
            "虚构企业「叠翠生物科技有限公司」租用 B 级独立办公室 3 个工位，租期恰好 24 个月，"
            "半年付，折扣率 10%。24 个月是长租系数从 0.95 降到 0.92 的临界点，"
            "本例用于确认「满 24 个月」按 0.92 计。"
        ),
        "boundaries": ("B2",),
    },
    "E05": {
        "summary": "A 级独立办公室 6 工位 · 12 个月 · 季付 · 折扣 3%",
        "scenario": (
            "虚构企业「舟野供应链管理有限公司」租用 A 级独立办公室 6 个工位，租期恰好 12 个月，"
            "季付，折扣率 3%。12 个月是长租系数从 1.00 降到 0.95 的临界点。"
        ),
        "boundaries": ("B2",),
    },
    "E06": {
        "summary": "中型会议室 4.5 小时 × 4 场 · 12 个月 · 月付 · 折扣 0%",
        "scenario": (
            "虚构企业「微澜机器人有限公司」每月预订 4 场中型会议室，每场连续 4.5 小时，"
            "按月结算，租期 12 个月，月付，不申请折扣。连续时长超过 4 小时，触发半天价封顶。"
        ),
        "boundaries": ("B1",),
    },
    "E07": {
        "summary": "小型会议室 2.5 小时 × 6 场 · 9 个月 · 月付 · 折扣 0%",
        "scenario": (
            "虚构企业「望舒文化传播有限公司」每月预订 6 场小型会议室，每场 2.5 小时，租期 9 个月，"
            "月付，不申请折扣。连续时长不足 4 小时，按小时原价计费，用于与封顶场景对照。"
        ),
        "boundaries": ("B3",),
    },
    "E08": {
        "summary": "A 级独立办公室 6 工位 · 9 个月 · 季付 · 折扣 5%",
        "scenario": (
            "虚构企业「青桁医疗科技有限公司」租用 A 级独立办公室 6 个工位，租期 9 个月，季付，"
            "折扣率 5%。成交单价乘算后恰好留下 0.5 分，用于核对「按分四舍五入」的进位方向。"
        ),
        "boundaries": ("B5",),
    },
    "E09": {
        "summary": "B 级 6 工位 + 中型会议室 5 小时 × 2 场 · 18 个月 · 季付 · 折扣 5%",
        "scenario": (
            "虚构企业「灰鲸资本管理有限公司」同时租用 B 级独立办公室 6 个工位和会议室套餐："
            "每月 2 场中型会议室、每场连续 5 小时，租期 18 个月，季付，折扣率 5%。"
            "这是多行混合报价，工位与会议室分别计算后合并月租。"
        ),
        "boundaries": ("B1", "B6"),
    },
    "E10": {
        "summary": "B 级独立办公室 3 工位 · 12 个月 · 月付 · 折扣 15%",
        "scenario": (
            "虚构企业「缓山物流科技有限公司」租用 B 级独立办公室 3 个工位，租期 12 个月，月付，"
            "折扣率 15%，正好等于业务员个人权限上限。本例确认上限值仍可正常出价。"
        ),
        "boundaries": ("B2", "B4"),
    },
    "E11": {
        "summary": "C 级固定工位 × 8 · 24 个月 · 年付 · 折扣 0%",
        "scenario": (
            "虚构企业「星槎网络技术有限公司」为 8 人团队租用 C 级固定工位，租期 24 个月，年付，"
            "不申请折扣。年付系数与满 24 个月长租系数同时生效。"
        ),
        "boundaries": ("B2", "B3"),
    },
    "E12": {
        "summary": "A 级 4 工位 + 小型会议室 3 小时 × 4 场 · 24 个月 · 年付 · 折扣 12%",
        "scenario": (
            "虚构企业「半亩农业科技有限公司」租用 A 级独立办公室 4 个工位，并每月预订 4 场小型会议室、"
            "每场 3 小时，租期 24 个月，年付，折扣率 12%。会议室连续时长不足 4 小时，按小时计费，"
            "与工位行合并为混合报价。"
        ),
        "boundaries": ("B6", "B2"),
    },
    "E13": {
        "summary": "小型会议室 2 小时 × 8 场 · 3 个月 · 月付 · 折扣 0%",
        "scenario": (
            "虚构企业「拾光建筑设计有限公司」为短期项目每月预订 8 场小型会议室，每场 2 小时，租期 3 个月，"
            "月付，不申请折扣。报价只有会议室明细、没有工位，首期物业费按 0 分处理。"
        ),
        "boundaries": ("B3",),
    },
    "E14": {
        "summary": "路演厅 8 小时 × 1 场 · 12 个月 · 半年付 · 折扣 3%",
        "scenario": (
            "虚构企业「临江智造有限公司」每月包场路演厅 1 次、每次连续 8 小时用于产品发布，"
            "租期 12 个月，半年付，折扣率 3%。连续时长达到 8 小时，触发全天价封顶。"
        ),
        "boundaries": ("B2",),
    },
    "E15": {
        "summary": "B 级独立办公室 6 工位 · 9 个月 · 年付 · 折扣 3%（拒绝出价）",
        "scenario": (
            "虚构企业「汀州企业服务有限公司」希望以年付方式租用 B 级独立办公室 6 个工位，"
            "但租期只有 9 个月。年付要求租期不少于 12 个月，因此该请求被拒绝，不产生报价。"
        ),
        "boundaries": ("B7",),
    },
}
