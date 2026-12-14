"""价格规则表（全部为虚构值，仅用于示例与单元测试对照）。"""

from __future__ import annotations

from decimal import Decimal

# 付款方式：系数、首期月数（虚构）
PAYMENT_METHODS = {
    "monthly": {"label": "月付", "coefficient": Decimal("1.00"), "first_period_months": 1},
    "quarterly": {"label": "季付", "coefficient": Decimal("0.98"), "first_period_months": 3},
    "semiannual": {"label": "半年付", "coefficient": Decimal("0.96"), "first_period_months": 6},
    "annual": {"label": "年付", "coefficient": Decimal("0.93"), "first_period_months": 12},
}

# 长租系数：按租期从长到短匹配（虚构）
LONG_LEASE_TIERS = ((24, Decimal("0.92")), (12, Decimal("0.95")))
BASE_LONG_LEASE_COEFFICIENT = Decimal("1.00")

# 折扣与押金（虚构）
PERSONAL_DISCOUNT_LIMIT = Decimal("0.15")
DEPOSIT_MONTHS = 2
PROPERTY_FEE_PER_SEAT_FEN = 38000  # 380.00 元/工位·月

# 租期区间（虚构）
MIN_TERM_MONTHS = 1
MAX_TERM_MONTHS = 36

# 会议室封顶规则（虚构）：连续 4 小时以上按半天价封顶，8 小时以上按全天价封顶
MEETING_HALF_DAY_HOURS = 4
MEETING_HALF_DAY_FACTOR = Decimal("0.85")
MEETING_FULL_DAY_HOURS = 8
MEETING_FULL_DAY_FACTOR = Decimal("0.78")
MEETING_MIN_HOURS = Decimal("0.5")
MEETING_MAX_HOURS = Decimal("10")
MEETING_HOUR_STEP = Decimal("0.5")

# 虚构目录价（分）
CATALOG = {
    "WS-A01": {"label": "A 级独立办公室（6 工位）", "unit": "工位·月", "price_fen": 126500},
    "WS-A02": {"label": "A 级独立办公室（4 工位）", "unit": "工位·月", "price_fen": 142000},
    "WS-B01": {"label": "B 级独立办公室（6 工位）", "unit": "工位·月", "price_fen": 118000},
    "WS-B02": {"label": "B 级独立办公室（3 工位）", "unit": "工位·月", "price_fen": 132000},
    "WS-C01": {"label": "C 级开放工位", "unit": "工位·月", "price_fen": 88000},
    "WS-C02": {"label": "C 级固定工位", "unit": "工位·月", "price_fen": 98000},
    "MR-S": {"label": "小型会议室（8 人）", "unit": "小时", "price_fen": 18800},
    "MR-M": {"label": "中型会议室（14 人）", "unit": "小时", "price_fen": 26800},
    "MR-L": {"label": "路演厅（40 人）", "unit": "小时", "price_fen": 52000},
}


def payment_method(code: str) -> dict:
    """取付款方式配置；未知编码抛 KeyError，由引擎转换为拒绝结果。"""
    return PAYMENT_METHODS[code]


def payment_label(code: str) -> str:
    return payment_method(code)["label"]


def long_lease_coefficient(term_months: int) -> Decimal:
    """租期临界：满 24 个月 0.92，满 12 个月 0.95，其余 1.00。"""
    for threshold, coefficient in LONG_LEASE_TIERS:
        if term_months >= threshold:
            return coefficient
    return BASE_LONG_LEASE_COEFFICIENT


def long_lease_label(term_months: int) -> str:
    coefficient = long_lease_coefficient(term_months)
    for threshold, tier_coefficient in LONG_LEASE_TIERS:
        if coefficient == tier_coefficient and term_months >= threshold:
            return f"租期 {term_months} 个月，满 {threshold} 个月"
    return f"租期 {term_months} 个月，未满 12 个月"


def catalog_item(code: str) -> dict:
    return CATALOG[code]


def meeting_tier(hours: Decimal) -> str:
    """返回会议室单场计费阶梯：hourly / half_day / full_day。"""
    if hours >= MEETING_FULL_DAY_HOURS:
        return "full_day"
    if hours >= MEETING_HALF_DAY_HOURS:
        return "half_day"
    return "hourly"
