"""金额运算工具：内部一律以「分」为单位的精确十进制数参与计算，只在输出时取整。"""

from __future__ import annotations

from decimal import Decimal, ROUND_DOWN, ROUND_HALF_UP

FEN = Decimal("1")


def to_fen(amount: Decimal) -> int:
    """把以分为单位的精确金额四舍五入到整数分（小数部分恰为 0.5 分时向上进位）。"""
    return int(amount.quantize(FEN, rounding=ROUND_HALF_UP))


def fen_to_yuan_text(fen: int) -> str:
    """整数分 -> 带千分位的元文本，例如 117772 -> "1,177.72"。"""
    sign = "-" if fen < 0 else ""
    value = abs(fen)
    return f"{sign}{value // 100:,}.{value % 100:02d}"


def exact_text(amount: Decimal) -> str:
    """精确金额（分）的展示文本：整数部分加千分位，小数部分去掉末尾的 0。"""
    text = f"{amount:f}"
    if "." in text:
        whole, frac = text.split(".")
        frac = frac.rstrip("0")
    else:
        whole, frac = text, ""
    sign = "-" if whole.startswith("-") else ""
    whole = whole.lstrip("-")
    out = f"{sign}{int(whole):,}"
    if frac:
        out += "." + frac
    return out


def rounding_note(amount: Decimal, rounded: int) -> str:
    """生成一句取整说明；0.5 分的边界会单独点明，便于人工核对。"""
    delta = Decimal(rounded) - amount
    frac = amount - amount.to_integral_value(rounding=ROUND_DOWN)
    if delta == 0:
        return "精确值本身就是整数分，无需舍入"
    if frac == Decimal("0.5") and delta > 0:
        return f"小数部分恰为 0.5 分，按四舍五入进位到 {rounded:,} 分"
    if delta > 0:
        return f"小数部分四舍五入进位 {exact_text(delta)} 分，取 {rounded:,} 分"
    return f"小数部分四舍五入舍去 {exact_text(-delta)} 分，取 {rounded:,} 分"

def format_percent(rate: Decimal) -> str:
    """0.05 -> "5%"，0.155 -> "15.5%"。"""
    value = (rate * 100).normalize()
    if value == value.to_integral_value():
        return f"{int(value)}%"
    return f"{value}%"
