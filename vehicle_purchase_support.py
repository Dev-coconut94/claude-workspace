"""
르노 필랑트 차량 구매 지원 시스템
Vehicle Purchase Support System for Renault Filante (2026)
"""

from dataclasses import dataclass, field
from typing import Optional
import datetime


# ─── 하이브리드 세제 혜택 상수 ────────────────────────────────────────────────

HYBRID_ACQUISITION_TAX_EXEMPTION = 400_000   # 취득세 감면 (하이브리드)
ECO_TAX_BENEFIT = 1_000_000                  # 개별소비세 감면 (하이브리드)


# ─── 차량 스펙 ────────────────────────────────────────────────────────────────

@dataclass
class VehicleSpec:
    """르노 필랑트 차량 사양 (2026)"""
    model_name: str = "르노 필랑트 (Renault Filante)"
    manufacturer: str = "르노코리아"
    vehicle_type: str = "SUV (하이브리드)"
    engine: str = "1.5L 터보 + E-Tech 하이브리드"
    total_power: str = "247마력"
    transmission: str = "3단 자동"
    drivetrain: str = "AWD"
    seating_capacity: int = 5
    base_price: int = 0  # 트림 가격이 절대 가격이므로 0

    # 하위 호환 필드 (기존 코드 참조 대비)
    engine_displacement: str = "1.5L 터보"
    fuel_type: str = "하이브리드 (가솔린+전기)"

    def display(self) -> str:
        lines = [
            "=" * 55,
            f"  차량명:   {self.model_name}",
            f"  제조사:   {self.manufacturer}",
            f"  차종:     {self.vehicle_type}",
            f"  엔진:     {self.engine}",
            f"  최고출력: {self.total_power}",
            f"  변속기:   {self.transmission}",
            f"  구동방식: {self.drivetrain}",
            f"  승차정원: {self.seating_capacity}명",
            "=" * 55,
        ]
        return "\n".join(lines)


# ─── 트림 / 옵션 / 색상 ──────────────────────────────────────────────────────
# TRIM_OPTIONS: 트림별 절대 가격 (에코 혜택 적용 후 출시가)

TRIM_OPTIONS: dict[str, int] = {
    "테크노":                      43_319_000,
    "아이코닉":                    46_969_000,
    "에스프리 알핀":               49_719_000,
    "에스프리 알핀 1955 리미티드": 52_180_000,
}

ADD_ON_OPTIONS: dict[str, int] = {
    "AR-HUD + 스마트 룸 미러 패키지": 1_650_000,  # 아이코닉 이상 적용 가능
    # BOSE 프리미엄 사운드: 아이코닉 이상 기본 포함 (추가 비용 없음)
}

EXTERIOR_COLORS: dict[str, int] = {
    "새틴 유니버스 화이트 (무광)": 0,
    "새틴 포레스트 블랙 (무광)":  200_000,
    "클라우드 펄":                 0,
    "어반 그레이":                100_000,
    "메탈릭 블랙":                100_000,
}

INTERIOR_COLORS: dict[str, int] = {
    "블랙":                   0,
    "퓨어 라이트 그레이":     0,
    "모던 브라운 (나파 가죽)": 300_000,
}


# ─── 할인 / 혜택 ──────────────────────────────────────────────────────────────

@dataclass
class DiscountInfo:
    """할인 및 혜택 정보"""
    manufacturer_discount: int = 0        # 제조사 프로모션 할인
    loyalty_discount: int = 0             # 기존 고객 할인
    card_discount: int = 0                # 카드사 제휴 할인
    trade_in_bonus: int = 0               # 트레이드인 보너스

    def total(self) -> int:
        return (
            self.manufacturer_discount
            + self.loyalty_discount
            + self.card_discount
            + self.trade_in_bonus
        )

    def display(self) -> str:
        lines = ["[ 할인 혜택 내역 ]"]
        if self.manufacturer_discount:
            lines.append(f"  제조사 프로모션 할인: -{self.manufacturer_discount:>12,}원")
        if self.loyalty_discount:
            lines.append(f"  기존 고객 충성 할인:  -{self.loyalty_discount:>12,}원")
        if self.card_discount:
            lines.append(f"  카드사 제휴 할인:     -{self.card_discount:>12,}원")
        if self.trade_in_bonus:
            lines.append(f"  트레이드인 보너스:    -{self.trade_in_bonus:>12,}원")
        if self.total():
            lines.append(f"  {'합계':─<18} -{self.total():>12,}원")
        else:
            lines.append("  (적용 할인 없음)")
        return "\n".join(lines)


# ─── 금융 계획 ────────────────────────────────────────────────────────────────

@dataclass
class FinancePlan:
    """할부 / 현금 금융 계획 (balloon 거치 방식 지원)"""
    purchase_type: str = "할부"           # "할부" | "현금"
    down_payment_ratio: float = 0.20      # 선납 비율
    loan_term_months: int = 60            # 할부 개월 수
    annual_interest_rate: float = 0.065   # 연이자율
    balloon_ratio: float = 0.0            # 잔존가치/거치 비율 (0 = 일반 원리금균등)
    program_name: str = "일반 원리금균등 할부"

    def monthly_payment(self, total_price: int) -> float:
        """월 납입금: 거치분을 제외한 원금에 대한 원리금균등 상환액"""
        if self.purchase_type == "현금":
            return 0.0
        effective_principal = (
            total_price * (1 - self.down_payment_ratio) * (1 - self.balloon_ratio)
        )
        r = self.annual_interest_rate / 12
        n = self.loan_term_months
        if r == 0:
            return effective_principal / n
        return effective_principal * r * (1 + r) ** n / ((1 + r) ** n - 1)

    def balloon_payment(self, total_price: int) -> float:
        """만기 일시 상환금 (잔존가치/거치 프로그램)"""
        return total_price * (1 - self.down_payment_ratio) * self.balloon_ratio

    def display(self, total_price: int) -> str:
        down = int(total_price * self.down_payment_ratio)
        monthly = self.monthly_payment(total_price)
        balloon = self.balloon_payment(total_price)
        lines = [
            "[ 금융 계획 ]",
            f"  프로그램:    {self.program_name}",
            f"  구매 방식:   {self.purchase_type}",
        ]
        if self.purchase_type != "현금":
            lines += [
                f"  선납금:      {down:,}원  ({self.down_payment_ratio*100:.0f}%)",
                f"  할부 기간:   {self.loan_term_months}개월",
                f"  연이자율:    {self.annual_interest_rate*100:.1f}%",
                f"  월 납입금:   약 {monthly:,.0f}원",
            ]
            if balloon > 0:
                lines.append(
                    f"  만기 일시금:  {balloon:,.0f}원"
                    f"  (잔존가치 {self.balloon_ratio*100:.0f}%)"
                )
        return "\n".join(lines)


# ─── Mobilize Financial Services 표준 금융 프로그램 ──────────────────────────

FINANCE_PROGRAMS: list[dict] = [
    {
        "program_name": "스마트 거치 할부",
        "loan_term_months": 36,
        "annual_interest_rate": 0.059,
        "balloon_ratio": 0.70,
        "fixed_terms": True,
    },
    {
        "program_name": "잔존가치 보장 프로그램",
        "loan_term_months": 60,
        "annual_interest_rate": 0.075,
        "balloon_ratio": 0.45,
        "fixed_terms": True,
    },
    {
        "program_name": "일반 원리금균등 할부",
        "loan_term_months": None,   # 24/36/48/60 순회
        "annual_interest_rate": 0.065,
        "balloon_ratio": 0.0,
        "fixed_terms": False,
    },
]

_STANDARD_TERMS = [24, 36, 48, 60]
_DOWN_PAYMENT_LEVELS = [0.20, 0.30, 0.40]


# ─── 구매 견적 ────────────────────────────────────────────────────────────────

@dataclass
class PurchaseQuote:
    """차량 구매 견적서"""
    customer_name: str = "고객"
    spec: VehicleSpec = field(default_factory=VehicleSpec)
    trim: str = "테크노"
    add_ons: list[str] = field(default_factory=list)
    exterior_color: str = "새틴 유니버스 화이트 (무광)"
    interior_color: str = "블랙"
    discount: DiscountInfo = field(default_factory=DiscountInfo)
    finance: FinancePlan = field(default_factory=FinancePlan)
    created_at: datetime.date = field(default_factory=datetime.date.today)

    # ── 가격 계산 ──────────────────────────────────────────────────────────

    def vehicle_price(self) -> int:
        price = self.spec.base_price
        price += TRIM_OPTIONS.get(self.trim, 0)
        for opt in self.add_ons:
            price += ADD_ON_OPTIONS.get(opt, 0)
        price += EXTERIOR_COLORS.get(self.exterior_color, 0)
        price += INTERIOR_COLORS.get(self.interior_color, 0)
        return price

    def net_price(self) -> int:
        return self.vehicle_price() - self.discount.total()

    def acquisition_tax(self) -> int:
        """취득세 7% - 하이브리드 감면 최대 400,000원"""
        raw = int(self.net_price() * 0.07)
        return max(0, raw - HYBRID_ACQUISITION_TAX_EXEMPTION)

    def eco_tax_benefit(self) -> int:
        """개별소비세 감면 혜택 (하이브리드)"""
        return ECO_TAX_BENEFIT

    def registration_fee(self) -> int:
        """등록비 (번호판, 등록 수수료 등)"""
        return 500_000

    def total_cost(self) -> int:
        return (
            self.net_price()
            + self.acquisition_tax()
            + self.registration_fee()
            - self.eco_tax_benefit()
        )

    # ── 출력 ───────────────────────────────────────────────────────────────

    def generate_quote(self) -> str:
        sep = "=" * 55
        trim_price = TRIM_OPTIONS.get(self.trim, 0)
        lines = [
            sep,
            "       르노 필랑트 차량 구매 견적서",
            sep,
            f"  고객명:   {self.customer_name}",
            f"  견적일:   {self.created_at}",
            sep,
            self.spec.display(),
            "",
            "[ 선택 사양 ]",
            f"  트림:       {self.trim}  ({trim_price:,}원)",
        ]

        if self.add_ons:
            lines.append("  추가 옵션:")
            for opt in self.add_ons:
                lines.append(f"    - {opt}  (+{ADD_ON_OPTIONS.get(opt,0):,}원)")
        else:
            lines.append("  추가 옵션: 없음")

        lines += [
            f"  외장 색상:  {self.exterior_color}"
            f"  (+{EXTERIOR_COLORS.get(self.exterior_color,0):,}원)",
            f"  내장 색상:  {self.interior_color}"
            f"  (+{INTERIOR_COLORS.get(self.interior_color,0):,}원)",
            "",
            "[ 가격 내역 ]",
            f"  차량 가격:           {self.vehicle_price():>15,}원",
            "",
            self.discount.display(),
            "",
            f"  차량 실구매가:       {self.net_price():>15,}원",
            f"  취득세 (7%, 감면후): {self.acquisition_tax():>15,}원",
            f"  개별소비세 감면:     -{self.eco_tax_benefit():>14,}원",
            f"  등록비:              {self.registration_fee():>15,}원",
            f"  {'총 구매비용':─<13} {self.total_cost():>15,}원",
            "",
            self.finance.display(self.total_cost()),
            sep,
            "  ※ 본 견적서는 참고용이며 실제 금액과 다를 수 있습니다.",
            "  ※ 하이브리드 세제 혜택은 정부 정책에 따라 변경될 수 있습니다.",
            sep,
        ]
        return "\n".join(lines)


# ─── 할부 효율화 계산기 ────────────────────────────────────────────────────────

@dataclass
class _Scenario:
    """내부 시나리오 표현"""
    program_name: str
    loan_term_months: int
    annual_interest_rate: float
    balloon_ratio: float
    down_payment_ratio: float
    down_payment_amount: int
    monthly_pay: float
    balloon_pay: float
    total_interest: float
    total_cost_of_ownership: float


class InstallmentOptimizer:
    """
    할부 효율화 계산기

    가능한 모든 금융 프로그램 × 선납 비율 조합을 평가하여
    총 이자 부담이 가장 작은 최적 시나리오를 추천합니다.
    """

    def __init__(self, total_price: int, available_cash: int) -> None:
        self.total_price = total_price
        self.available_cash = available_cash
        self._scenarios: list[_Scenario] = []
        self._build_scenarios()

    # ── 시나리오 생성 ───────────────────────────────────────────────────────

    def _build_scenarios(self) -> None:
        for prog in FINANCE_PROGRAMS:
            terms = (
                [prog["loan_term_months"]]
                if prog["fixed_terms"]
                else _STANDARD_TERMS
            )
            for dp_ratio in _DOWN_PAYMENT_LEVELS:
                down_amt = int(self.total_price * dp_ratio)
                if down_amt > self.available_cash:
                    continue
                for term in terms:
                    plan = FinancePlan(
                        purchase_type="할부",
                        down_payment_ratio=dp_ratio,
                        loan_term_months=term,
                        annual_interest_rate=prog["annual_interest_rate"],
                        balloon_ratio=prog["balloon_ratio"],
                        program_name=prog["program_name"],
                    )
                    monthly = plan.monthly_payment(self.total_price)
                    balloon = plan.balloon_payment(self.total_price)
                    interest = self._total_interest(plan)
                    tco = down_amt + monthly * term + balloon
                    self._scenarios.append(
                        _Scenario(
                            program_name=prog["program_name"],
                            loan_term_months=term,
                            annual_interest_rate=prog["annual_interest_rate"],
                            balloon_ratio=prog["balloon_ratio"],
                            down_payment_ratio=dp_ratio,
                            down_payment_amount=down_amt,
                            monthly_pay=monthly,
                            balloon_pay=balloon,
                            total_interest=interest,
                            total_cost_of_ownership=tco,
                        )
                    )
        self._scenarios.sort(key=lambda s: s.total_interest)

    def _total_interest(self, plan: FinancePlan) -> float:
        """총 이자 = 상환 총액 - 대출 원금"""
        loan_amount = self.total_price * (1 - plan.down_payment_ratio)
        monthly = plan.monthly_payment(self.total_price)
        balloon = plan.balloon_payment(self.total_price)
        total_repaid = monthly * plan.loan_term_months + balloon
        return total_repaid - loan_amount

    # ── 출력 ───────────────────────────────────────────────────────────────

    def _row(self, rank: int, s: _Scenario, star: bool = False) -> str:
        prefix = "★" if star else " "
        balloon_str = f"{s.balloon_pay:>14,.0f}원" if s.balloon_pay > 0 else f"{'—':>15}"
        return (
            f"  {prefix}{rank:>3}위  "
            f"{s.program_name:<18}  "
            f"{s.loan_term_months:>3}개월  "
            f"{s.annual_interest_rate*100:>5.1f}%  "
            f"{s.down_payment_ratio*100:>4.0f}%  "
            f"{s.monthly_pay:>12,.0f}원  "
            f"{balloon_str}  "
            f"{s.total_interest:>12,.0f}원"
        )

    def recommend(self) -> str:
        sep = "=" * 80
        total = len(self._scenarios)
        top = self._scenarios[:3]
        lines = [
            sep,
            "  최적 할부 프로그램 추천 (총 이자 최소화 기준)",
            f"  차량 구매가: {self.total_price:,}원  |  보유 현금: {self.available_cash:,}원  |  평가 시나리오: {total}개",
            sep,
            "       프로그램명              기간    이율   선납  월 납입금        만기일시금        총 이자",
            "  " + "─" * 76,
        ]
        for i, s in enumerate(top, 1):
            lines.append(self._row(i, s, star=(i == 1)))
        lines += [
            sep,
            f"  추천: {top[0].program_name} {top[0].loan_term_months}개월"
            f" (선납 {top[0].down_payment_ratio*100:.0f}%)",
            f"    → 월 납입금 {top[0].monthly_pay:,.0f}원,"
            f" 총 이자 {top[0].total_interest:,.0f}원으로 가장 경제적입니다.",
        ]
        if any(s.balloon_pay > 0 for s in top):
            lines.append(
                "  ※ 만기 일시금이 있는 프로그램은 만기 시 재금융 또는 차량 반납 계획이 필요합니다."
            )
        lines.append(sep)
        return "\n".join(lines)

    def show_all_scenarios(self) -> str:
        sep = "=" * 80
        excluded = sum(
            1
            for prog in FINANCE_PROGRAMS
            for dp in _DOWN_PAYMENT_LEVELS
            if int(self.total_price * dp) > self.available_cash
        )
        lines = [
            sep,
            "  할부 시나리오 전체 비교표 (총 이자 오름차순)",
            f"  차량 구매가: {self.total_price:,}원  |  보유 현금: {self.available_cash:,}원",
            sep,
            "       프로그램명              기간    이율   선납  월 납입금        만기일시금        총 이자",
            "  " + "─" * 76,
        ]
        for i, s in enumerate(self._scenarios, 1):
            lines.append(self._row(i, s, star=(i == 1)))
        lines += [
            sep,
            f"  ★ 1위 (총 이자 최소): {self._scenarios[0].program_name}"
            f" {self._scenarios[0].loan_term_months}개월,"
            f" 선납 {self._scenarios[0].down_payment_ratio*100:.0f}%",
        ]
        if excluded:
            lines.append(
                f"  ※ 보유 현금({self.available_cash:,}원) 초과 선납 시나리오 {excluded}개는 제외되었습니다."
            )
        lines.append(sep)
        return "\n".join(lines)


# ─── 구매 프로세스 안내 ───────────────────────────────────────────────────────

PURCHASE_STEPS = [
    ("1단계", "견적 상담",  "딜러 또는 르노코리아 공식 홈페이지에서 트림·옵션 선택 후 견적 확인"),
    ("2단계", "계약",       "계약금 납입 (통상 차량가의 10%)"),
    ("3단계", "금융 심사",  "Mobilize Financial Services 할부 심사 진행 (1~3 영업일)"),
    ("4단계", "출고 대기",  "차량 배정 대기 (평균 2~6주, 색상·트림에 따라 상이)"),
    ("5단계", "잔금 납입",  "출고 전 잔금 및 취득세·등록비 납입"),
    ("6단계", "차량 인수",  "PDI(출고 전 점검) 확인 후 차량 인수"),
]

def show_purchase_process() -> str:
    sep = "=" * 55
    lines = [sep, "       르노 필랑트 구매 프로세스 안내", sep]
    for step, title, desc in PURCHASE_STEPS:
        lines += [f"  [{step}] {title}", f"         {desc}", ""]
    lines.append(sep)
    return "\n".join(lines)


# ─── 메인 데모 ────────────────────────────────────────────────────────────────

def main() -> None:
    # 1. 실제 차량 사양
    spec = VehicleSpec()
    print(spec.display())
    print()

    # 2. 구매 프로세스
    print(show_purchase_process())
    print()

    # 3. 실제 견적: 아이코닉 + AR-HUD 옵션 + 새틴 유니버스 화이트 + 블랙 내장
    quote = PurchaseQuote(
        customer_name="홍길동",
        trim="아이코닉",
        add_ons=["AR-HUD + 스마트 룸 미러 패키지"],
        exterior_color="새틴 유니버스 화이트 (무광)",
        interior_color="블랙",
        discount=DiscountInfo(),
        finance=FinancePlan(
            purchase_type="할부",
            program_name="일반 원리금균등 할부",
            down_payment_ratio=0.20,
            loan_term_months=60,
            annual_interest_rate=0.065,
        ),
    )
    print(quote.generate_quote())
    print()

    # 4. 할부 효율화 분석
    optimizer = InstallmentOptimizer(
        total_price=quote.total_cost(),
        available_cash=15_000_000,
    )
    print(optimizer.recommend())
    print()
    print(optimizer.show_all_scenarios())


if __name__ == "__main__":
    main()
