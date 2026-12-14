"""报价计算引擎。

规则（全部为虚构值）：成交单价 = 目录价 × 付款方式系数 × 长租系数 × (1 − 折扣率)，
结果按分四舍五入；月租、首期租金、押金、首期物业费一律以整数分计算。
引擎同时输出可逐步复算的计算轨迹（Step），文档由同一份轨迹渲染，避免手抄不一致。
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Sequence, Union

from . import rules
from .money import exact_text, format_percent, rounding_note, to_fen


@dataclass(frozen=True)
class WorkstationLine:
    """工位/办公室明细行：目录价按「元/工位·月」计价。"""

    item_code: str
    seats: int

    @property
    def kind(self) -> str:
        return "workstation"


@dataclass(frozen=True)
class MeetingLine:
    """会议室明细行：目录价按「元/小时」计价，按月结算固定场次。"""

    item_code: str
    sessions_per_month: int
    session_hours: Decimal

    @property
    def kind(self) -> str:
        return "meeting"


Line = Union[WorkstationLine, MeetingLine]


@dataclass(frozen=True)
class QuoteRequest:
    case_id: str
    company: str
    term_months: int
    payment_method: str
    discount_rate: Decimal
    lines: tuple = ()


@dataclass(frozen=True)
class Step:
    """一条计算轨迹：依据/算式、精确值说明、取整后的整数分与取整说明。"""

    label: str
    expression: str
    value_text: str
    result_fen: int | None = None
    rounding: str | None = None


@dataclass(frozen=True)
class LineResult:
    kind: str
    item_code: str
    label: str
    unit: str
    catalog_price_fen: int
    unit_price_fen: int
    unit_price_exact: str
    monthly_rent_fen: int
    seats: int | None = None
    sessions_per_month: int | None = None
    session_hours: Decimal | None = None
    session_amount_fen: int | None = None
    cap_fen: int | None = None
    cap_kind: str | None = None
    steps: tuple = ()


@dataclass(frozen=True)
class QuoteResult:
    request: QuoteRequest
    status: str
    reason_code: str | None
    reason_text: str | None
    payment_label: str | None
    payment_coefficient: Decimal | None
    long_lease_coefficient: Decimal | None
    discount_factor: Decimal | None
    first_period_months: int | None
    lines: tuple = ()
    seat_count: int = 0
    headline_unit_price_fen: int | None = None
    monthly_workstation_fen: int = 0
    monthly_meeting_fen: int = 0
    monthly_rent_fen: int = 0
    first_rent_fen: int = 0
    deposit_fen: int = 0
    property_fee_fen: int = 0
    first_payment_fen: int = 0
    steps: tuple = ()

    @property
    def quoted(self) -> bool:
        return self.status == "quoted"

    @property
    def workstation_lines(self) -> tuple:
        return tuple(line for line in self.lines if line.kind == "workstation")

    @property
    def meeting_lines(self) -> tuple:
        return tuple(line for line in self.lines if line.kind == "meeting")


def _rejected(request: QuoteRequest, code: str, text: str) -> QuoteResult:
    # 拒绝同样保留可复核的校验轨迹，避免示例只剩一句结论。
    steps = [
        Step(
            "租期校验",
            f"申请租期 {request.term_months} 个月（允许 {rules.MIN_TERM_MONTHS}–{rules.MAX_TERM_MONTHS} 个月）",
            f"{request.term_months} 个月",
        )
    ]
    method = rules.PAYMENT_METHODS.get(request.payment_method)
    if method is not None:
        steps.append(
            Step(
                "付款方式校验",
                f"{method['label']}，系数 {method['coefficient']}，首期 {method['first_period_months']} 个月",
                method['label'],
            )
        )
    steps.append(
        Step(
            "折扣率校验",
            f"申请折扣率 {format_percent(request.discount_rate)}，个人权限上限 "
            f"{format_percent(rules.PERSONAL_DISCOUNT_LIMIT)}",
            format_percent(request.discount_rate),
        )
    )
    steps.append(Step("拒绝原因", text, "不出价，应付 0 分", 0))
    return QuoteResult(
        request=request,
        status="rejected",
        reason_code=code,
        reason_text=text,
        payment_label=None,
        payment_coefficient=None,
        long_lease_coefficient=None,
        discount_factor=None,
        first_period_months=None,
        steps=tuple(steps),
    )


def _validate(request: QuoteRequest) -> tuple | None:
    if request.term_months < rules.MIN_TERM_MONTHS or request.term_months > rules.MAX_TERM_MONTHS:
        return (
            "TERM_OUT_OF_RANGE",
            f"租期 {request.term_months} 个月超出允许区间 "
            f"{rules.MIN_TERM_MONTHS}–{rules.MAX_TERM_MONTHS} 个月",
        )
    method = rules.PAYMENT_METHODS.get(request.payment_method)
    if method is None:
        return ("UNKNOWN_PAYMENT_METHOD", f"未知付款方式编码：{request.payment_method}")
    if request.discount_rate < 0 or request.discount_rate >= 1:
        return (
            "DISCOUNT_OUT_OF_RANGE",
            f"折扣率 {format_percent(request.discount_rate)} 不在 0%–99% 区间内",
        )
    if request.payment_method == "annual" and request.term_months < 12:
        return (
            "ANNUAL_TERM_TOO_SHORT",
            f"年付要求租期不少于 12 个月，本单租期 {request.term_months} 个月，拒绝出价",
        )
    if request.discount_rate > rules.PERSONAL_DISCOUNT_LIMIT:
        return (
            "DISCOUNT_OVER_LIMIT",
            f"折扣率 {format_percent(request.discount_rate)} 超过个人权限上限 "
            f"{format_percent(rules.PERSONAL_DISCOUNT_LIMIT)}，需主管审批，个人报价不出价",
        )
    if not request.lines:
        return ("EMPTY_LINES", "报价单至少需要一条明细行")
    for line in request.lines:
        if line.item_code not in rules.CATALOG:
            return ("UNKNOWN_ITEM", f"目录中不存在编号 {line.item_code}")
        if line.kind == "workstation":
            if line.seats < 1:
                return ("INVALID_SEATS", f"工位数 {line.seats} 必须为正整数")
        else:
            if line.sessions_per_month < 1:
                return ("INVALID_SESSIONS", f"每月场次 {line.sessions_per_month} 必须为正整数")
            hours = line.session_hours
            if hours < rules.MEETING_MIN_HOURS or hours > rules.MEETING_MAX_HOURS:
                return (
                    "MEETING_DURATION_OUT_OF_RANGE",
                    f"连续时长 {hours} 小时超出 {rules.MEETING_MIN_HOURS}–{rules.MEETING_MAX_HOURS} 小时区间",
                )
            if hours % rules.MEETING_HOUR_STEP != 0:
                return (
                    "MEETING_DURATION_OUT_OF_RANGE",
                    f"连续时长 {hours} 小时不是 0.5 小时的整数倍",
                )
    return None


def _workstation_result(line, payment_coefficient, long_coefficient, discount_factor):
    catalog = rules.CATALOG[line.item_code]
    price_fen = catalog["price_fen"]
    exact = Decimal(price_fen) * payment_coefficient * long_coefficient * discount_factor
    unit_price = to_fen(exact)
    monthly = unit_price * line.seats
    steps = (
        Step(
            f"{catalog['label']} 成交单价",
            f"{price_fen:,} × {payment_coefficient} × {long_coefficient} × {discount_factor}"
            f" = {exact_text(exact)} 分",
            f"{unit_price:,} 分",
            unit_price,
            rounding_note(exact, unit_price),
        ),
        Step(
            f"{catalog['label']} 月租",
            f"{unit_price:,} × {line.seats} 工位",
            f"{monthly:,} 分",
            monthly,
        ),
    )
    return LineResult(
        kind="workstation",
        item_code=line.item_code,
        label=catalog["label"],
        unit=catalog["unit"],
        catalog_price_fen=price_fen,
        unit_price_fen=unit_price,
        unit_price_exact=exact_text(exact),
        monthly_rent_fen=monthly,
        seats=line.seats,
        steps=steps,
    )


def _meeting_result(line, payment_coefficient, long_coefficient, discount_factor):
    catalog = rules.CATALOG[line.item_code]
    price_fen = catalog["price_fen"]
    exact_hour = Decimal(price_fen) * payment_coefficient * long_coefficient * discount_factor
    hour_price = to_fen(exact_hour)
    hours = line.session_hours
    tier = rules.meeting_tier(hours)
    raw_session = hours * Decimal(hour_price)
    cap = None
    if tier == "half_day":
        cap = to_fen(
            Decimal(rules.MEETING_HALF_DAY_HOURS) * Decimal(hour_price) * rules.MEETING_HALF_DAY_FACTOR
        )
        charged = min(raw_session, Decimal(cap))
        priced = (
            f"连续 {hours} 小时，按小时 {hours} × {hour_price:,} = {exact_text(raw_session)} 分；"
            f"半天价 {cap:,} 分（{rules.MEETING_HALF_DAY_HOURS} 小时 × 小时价 × {rules.MEETING_HALF_DAY_FACTOR}）封顶"
        )
    elif tier == "full_day":
        cap = to_fen(
            Decimal(rules.MEETING_FULL_DAY_HOURS) * Decimal(hour_price) * rules.MEETING_FULL_DAY_FACTOR
        )
        charged = min(raw_session, Decimal(cap))
        priced = (
            f"连续 {hours} 小时，按小时 {hours} × {hour_price:,} = {exact_text(raw_session)} 分；"
            f"全天价 {cap:,} 分（{rules.MEETING_FULL_DAY_HOURS} 小时 × 小时价 × {rules.MEETING_FULL_DAY_FACTOR}）封顶"
        )
    else:
        charged = raw_session
        priced = f"连续 {hours} 小时未达封顶门槛，按小时 {hours} × {hour_price:,} = {exact_text(raw_session)} 分"
    session_amount = to_fen(charged)
    monthly = session_amount * line.sessions_per_month
    if charged == session_amount:
        session_rounding = "封顶价与乘积均为整数分，无需舍入"
    else:
        session_rounding = rounding_note(charged, session_amount)
    steps = (
        Step(
            f"{catalog['label']} 成交小时价",
            f"{price_fen:,} × {payment_coefficient} × {long_coefficient} × {discount_factor}"
            f" = {exact_text(exact_hour)} 分",
            f"{hour_price:,} 分/小时",
            hour_price,
            rounding_note(exact_hour, hour_price),
        ),
        Step(
            f"{catalog['label']} 单场金额",
            priced,
            f"{session_amount:,} 分/场",
            session_amount,
            session_rounding,
        ),
        Step(
            f"{catalog['label']} 月租",
            f"{session_amount:,} × {line.sessions_per_month} 场",
            f"{monthly:,} 分",
            monthly,
        ),
    )
    return LineResult(
        kind="meeting",
        item_code=line.item_code,
        label=catalog["label"],
        unit=catalog["unit"],
        catalog_price_fen=price_fen,
        unit_price_fen=hour_price,
        unit_price_exact=exact_text(exact_hour),
        monthly_rent_fen=monthly,
        sessions_per_month=line.sessions_per_month,
        session_hours=hours,
        session_amount_fen=session_amount,
        cap_fen=cap,
        cap_kind=tier,
        steps=steps,
    )


def compute_quote(request: QuoteRequest) -> QuoteResult:
    """按规则表计算一份报价；被拒绝的请求返回 status="rejected" 与原因码。"""
    invalid = _validate(request)
    if invalid is not None:
        return _rejected(request, *invalid)

    method = rules.PAYMENT_METHODS[request.payment_method]
    payment_coefficient = method["coefficient"]
    long_coefficient = rules.long_lease_coefficient(request.term_months)
    discount_factor = Decimal("1") - request.discount_rate
    first_months = method["first_period_months"]

    steps = [
        Step(
            "付款方式系数",
            f"{method['label']}，首期 {first_months} 个月",
            f"{payment_coefficient}",
        ),
        Step(
            "长租系数",
            rules.long_lease_label(request.term_months),
            f"{long_coefficient}",
        ),
        Step("折扣因子", f"1 − {format_percent(request.discount_rate)}", f"{discount_factor}"),
    ]

    line_results = []
    seat_count = 0
    monthly_workstation = 0
    monthly_meeting = 0
    for line in request.lines:
        if line.kind == "workstation":
            result = _workstation_result(
                line, payment_coefficient, long_coefficient, discount_factor
            )
            seat_count += line.seats
            monthly_workstation += result.monthly_rent_fen
        else:
            result = _meeting_result(
                line, payment_coefficient, long_coefficient, discount_factor
            )
            monthly_meeting += result.monthly_rent_fen
        line_results.append(result)
        steps.extend(result.steps)

    monthly_rent = monthly_workstation + monthly_meeting
    if len(line_results) > 1:
        parts = " + ".join(f"{line.monthly_rent_fen:,}" for line in line_results)
        steps.append(Step("月租合计", parts, f"{monthly_rent:,} 分", monthly_rent))
    first_rent = monthly_rent * first_months
    deposit = monthly_rent * rules.DEPOSIT_MONTHS
    property_fee = rules.PROPERTY_FEE_PER_SEAT_FEN * seat_count * first_months
    first_payment = first_rent + deposit + property_fee

    steps.append(
        Step("首期租金", f"{monthly_rent:,} × {first_months} 个月", f"{first_rent:,} 分", first_rent)
    )
    steps.append(
        Step("押金", f"{monthly_rent:,} × {rules.DEPOSIT_MONTHS} 个月", f"{deposit:,} 分", deposit)
    )
    if seat_count:
        steps.append(
            Step(
                "首期物业费",
                f"{rules.PROPERTY_FEE_PER_SEAT_FEN:,} × {seat_count} 工位 × {first_months} 个月",
                f"{property_fee:,} 分",
                property_fee,
            )
        )
    else:
        steps.append(Step("首期物业费", "无工位明细，会议室物业费已含在小时价内", "0 分", 0))
    steps.append(
        Step(
            "首期应付",
            f"{first_rent:,} + {deposit:,} + {property_fee:,}",
            f"{first_payment:,} 分",
            first_payment,
        )
    )

    headline = None
    for result in line_results:
        if result.kind == "workstation":
            headline = result.unit_price_fen
            break
    if headline is None and line_results:
        headline = line_results[0].unit_price_fen

    return QuoteResult(
        request=request,
        status="quoted",
        reason_code=None,
        reason_text=None,
        payment_label=method["label"],
        payment_coefficient=payment_coefficient,
        long_lease_coefficient=long_coefficient,
        discount_factor=discount_factor,
        first_period_months=first_months,
        lines=tuple(line_results),
        seat_count=seat_count,
        headline_unit_price_fen=headline,
        monthly_workstation_fen=monthly_workstation,
        monthly_meeting_fen=monthly_meeting,
        monthly_rent_fen=monthly_rent,
        first_rent_fen=first_rent,
        deposit_fen=deposit,
        property_fee_fen=property_fee,
        first_payment_fen=first_payment,
        steps=tuple(steps),
    )


def compute_all(requests: Sequence[QuoteRequest]) -> tuple:
    return tuple(compute_quote(request) for request in requests)
