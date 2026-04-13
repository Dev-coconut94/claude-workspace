"""
필랑트 차량 구매 지원 시스템
Vehicle Purchase Support System for Filante
"""

from dataclasses import dataclass, field
from typing import Optional
import datetime


# ─── 차량 스펙 ────────────────────────────────────────────────────────────────

@dataclass
class VehicleSpec:
    """필랑트 차량 사양"""
    model_name: str = "필랑트 (Filante)"
    manufacturer: str = "현대자동차"
    vehicle_type: str = "세단"
    engine_displacement: str = "2.0L"
    fuel_type: str = "가솔린"
    transmission: str = "8단 자동"
    drivetrain: str = "FWD"
    seating_capacity: int = 5
    base_price: int = 28_000_000       # 기본가 2,800만 원

    def display(self) -> str:
        lines = [
            "=" * 50,
            f"  차량명: {self.model_name}",
            f"  제조사: {self.manufacturer}",
            f"  차종:   {self.vehicle_type}",
            f"  엔진:   {self.engine_displacement} / {self.fuel_type}",
            f"  변속기: {self.transmission}",
            f"  구동방식: {self.drivetrain}",
            f"  승차정원: {self.seating_capacity}명",
            f"  기본가격: {self.base_price:,}원",
            "=" * 50,
        ]
        return "\n".join(lines)


# ─── 트림 옵션 ────────────────────────────────────────────────────────────────

TRIM_OPTIONS: dict[str, int] = {
    "스탠다드": 0,
    "프리미엄": 2_500_000,
    "익스클루시브": 5_000_000,
}

ADD_ON_OPTIONS: dict[str, int] = {
    "선루프": 800_000,
    "통풍시트": 600_000,
    "열선시트": 300_000,
    "HUD(헤드업디스플레이)": 500_000,
    "어드밴스드 스마트 크루즈컨트롤": 700_000,
    "파노라마 선루프": 1_200_000,
    "빌트인 캠": 400_000,
    "서라운드 뷰 모니터": 600_000,
}

EXTERIOR_COLORS: dict[str, int] = {
    "아이보리 화이트": 0,
    "문라이트 실버": 100_000,
    "어비스 블랙": 100_000,
    "세레니티 블루": 200_000,
    "그라파이트 그레이": 0,
}

INTERIOR_COLORS: dict[str, int] = {
    "블랙": 0,
    "베이지": 200_000,
    "다크 브라운": 200_000,
}


# ─── 할인 / 혜택 ──────────────────────────────────────────────────────────────

@dataclass
class DiscountInfo:
    """할인 및 혜택 정보"""
    manufacturer_discount: int = 500_000        # 제조사 프로모션 할인
    loyalty_discount: int = 0                   # 기존 고객 할인
    card_discount: int = 0                      # 카드사 제휴 할인
    trade_in_bonus: int = 0                     # 트레이드인 보너스

    def total(self) -> int:
        return (
            self.manufacturer_discount
            + self.loyalty_discount
            + self.card_discount
            + self.trade_in_bonus
        )

    def display(self) -> str:
        lines = [
            "[ 할인 혜택 내역 ]",
            f"  제조사 프로모션 할인: -{self.manufacturer_discount:>12,}원",
        ]
        if self.loyalty_discount:
            lines.append(f"  기존 고객 충성 할인:  -{self.loyalty_discount:>12,}원")
        if self.card_discount:
            lines.append(f"  카드사 제휴 할인:     -{self.card_discount:>12,}원")
        if self.trade_in_bonus:
            lines.append(f"  트레이드인 보너스:    -{self.trade_in_bonus:>12,}원")
        lines.append(f"  {'합계':─<18} -{self.total():>12,}원")
        return "\n".join(lines)


# ─── 금융 계획 ────────────────────────────────────────────────────────────────

@dataclass
class FinancePlan:
    """할부 / 리스 금융 계획"""
    purchase_type: str = "할부"          # "할부" | "리스" | "현금"
    down_payment_ratio: float = 0.30     # 선납 비율 (30 %)
    loan_term_months: int = 60           # 할부 개월 수
    annual_interest_rate: float = 0.049  # 연이자율 (4.9 %)

    def monthly_payment(self, total_price: int) -> float:
        """원리금 균등 상환 월 납입금 계산"""
        if self.purchase_type == "현금":
            return 0.0
        principal = total_price * (1 - self.down_payment_ratio)
        r = self.annual_interest_rate / 12
        n = self.loan_term_months
        if r == 0:
            return principal / n
        return principal * r * (1 + r) ** n / ((1 + r) ** n - 1)

    def display(self, total_price: int) -> str:
        down = int(total_price * self.down_payment_ratio)
        monthly = self.monthly_payment(total_price)
        lines = [
            "[ 금융 계획 ]",
            f"  구매 방식:   {self.purchase_type}",
        ]
        if self.purchase_type != "현금":
            lines += [
                f"  선납금:      {down:,}원  ({self.down_payment_ratio*100:.0f}%)",
                f"  할부 기간:   {self.loan_term_months}개월",
                f"  연이자율:    {self.annual_interest_rate*100:.1f}%",
                f"  월 납입금:   약 {monthly:,.0f}원",
            ]
        return "\n".join(lines)


# ─── 구매 견적 ────────────────────────────────────────────────────────────────

@dataclass
class PurchaseQuote:
    """차량 구매 견적서"""
    customer_name: str = "고객"
    spec: VehicleSpec = field(default_factory=VehicleSpec)
    trim: str = "스탠다드"
    add_ons: list[str] = field(default_factory=list)
    exterior_color: str = "아이보리 화이트"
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
        """취득세 7 %"""
        return int(self.net_price() * 0.07)

    def registration_fee(self) -> int:
        """등록비 (번호판, 등록 수수료 등 정액)"""
        return 500_000

    def total_cost(self) -> int:
        return self.net_price() + self.acquisition_tax() + self.registration_fee()

    # ── 출력 ───────────────────────────────────────────────────────────────

    def generate_quote(self) -> str:
        sep = "=" * 50
        lines = [
            sep,
            "        필랑트 차량 구매 견적서",
            sep,
            f"  고객명:   {self.customer_name}",
            f"  견적일:   {self.created_at}",
            sep,
            self.spec.display(),
            "",
            "[ 선택 사양 ]",
            f"  트림:       {self.trim}  (+{TRIM_OPTIONS.get(self.trim,0):,}원)",
        ]

        if self.add_ons:
            lines.append("  추가 옵션:")
            for opt in self.add_ons:
                lines.append(f"    - {opt}  (+{ADD_ON_OPTIONS.get(opt,0):,}원)")
        else:
            lines.append("  추가 옵션: 없음")

        lines += [
            f"  외장 색상:  {self.exterior_color}  (+{EXTERIOR_COLORS.get(self.exterior_color,0):,}원)",
            f"  내장 색상:  {self.interior_color}  (+{INTERIOR_COLORS.get(self.interior_color,0):,}원)",
            "",
            "[ 가격 내역 ]",
            f"  차량 가격:      {self.vehicle_price():>15,}원",
            "",
            self.discount.display(),
            "",
            f"  차량 실구매가:  {self.net_price():>15,}원",
            f"  취득세 (7%):    {self.acquisition_tax():>15,}원",
            f"  등록비:         {self.registration_fee():>15,}원",
            f"  {'총 구매비용':─<14} {self.total_cost():>15,}원",
            "",
            self.finance.display(self.total_cost()),
            sep,
            "  ※ 본 견적서는 참고용이며 실제 금액과 다를 수 있습니다.",
            "  ※ 할인 혜택은 프로모션 기간에 따라 변경될 수 있습니다.",
            sep,
        ]
        return "\n".join(lines)


# ─── 구매 프로세스 안내 ───────────────────────────────────────────────────────

PURCHASE_STEPS = [
    ("1단계", "견적 상담",      "딜러 또는 공식 홈페이지에서 트림·옵션 선택 후 견적 확인"),
    ("2단계", "계약",           "계약금 납입 (통상 차량가의 10%)"),
    ("3단계", "금융 심사",      "할부/리스 선택 시 캐피탈 심사 진행 (1~3 영업일)"),
    ("4단계", "출고 대기",      "차량 생산 및 배정 (평균 2~6주, 색상·옵션에 따라 상이)"),
    ("5단계", "잔금 납입",      "출고 전 잔금 및 제비용 납입"),
    ("6단계", "차량 인수",      "PDI(출고 전 점검) 확인 후 차량 인수"),
]

def show_purchase_process() -> str:
    lines = [
        "=" * 50,
        "       필랑트 구매 프로세스 안내",
        "=" * 50,
    ]
    for step, title, desc in PURCHASE_STEPS:
        lines += [f"  [{step}] {title}", f"         {desc}", ""]
    lines.append("=" * 50)
    return "\n".join(lines)


# ─── 메인 데모 ────────────────────────────────────────────────────────────────

def main() -> None:
    # 기본 사양 출력
    spec = VehicleSpec()
    print(spec.display())
    print()

    # 구매 프로세스 출력
    print(show_purchase_process())
    print()

    # 샘플 견적 생성
    quote = PurchaseQuote(
        customer_name="홍길동",
        trim="프리미엄",
        add_ons=["선루프", "통풍시트", "HUD(헤드업디스플레이)"],
        exterior_color="세레니티 블루",
        interior_color="베이지",
        discount=DiscountInfo(
            manufacturer_discount=500_000,
            loyalty_discount=300_000,
            card_discount=200_000,
            trade_in_bonus=1_000_000,
        ),
        finance=FinancePlan(
            purchase_type="할부",
            down_payment_ratio=0.30,
            loan_term_months=60,
            annual_interest_rate=0.049,
        ),
    )

    print(quote.generate_quote())


if __name__ == "__main__":
    main()
