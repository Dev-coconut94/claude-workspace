#!/usr/bin/env python3
"""
hospital_bid_analyzer.py

병원별 200병상 이상 기관의 경비/미화 용역 입찰 이력을 조회하고,
다음 입찰 예상일을 예측하여 Excel 리포트로 출력합니다.

사용법:
  pip install -r requirements_bid.txt
  set G2B_API_KEY=발급받은_키
  set HOSPITAL_FILE=다운로드한_병원데이터.xlsx   # 선택사항 (없으면 HIRA API 자동 조회)
  python hospital_bid_analyzer.py

API 키 발급:
  https://www.data.go.kr → 로그인 → 마이페이지 → 활용신청
  - 나라장터 입찰공고정보서비스 (서비스 ID: 15129394)
  - 건강보험심사평가원_병원정보서비스 (선택, 파일 직접 다운로드 시 불필요)

병원 데이터 파일 다운로드:
  https://www.data.go.kr/data/15051059/fileData.do
"""

import os
import sys
import time
import json
import logging
import statistics
import difflib
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Optional

import requests
from urllib.parse import quote, unquote
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

try:
    from dateutil.relativedelta import relativedelta
    HAS_DATEUTIL = True
except ImportError:
    HAS_DATEUTIL = False


# ============================================================
# 로깅 설정
# ============================================================
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)


# ============================================================
# 상수
# ============================================================
API_SLEEP_SECONDS = 0.3
BID_KEYWORDS = ["경비", "미화", "시설관리", "청소용역", "보안경비"]
MIN_BED_COUNT = 200
CYCLE_CANDIDATES = [12, 24, 36]
ADVANCE_NOTICE_MONTHS = 2   # 공고는 계약 시작 약 2개월 전
MAX_PAGES = 10
ROWS_PER_PAGE = 100
HISTORY_YEARS = 5

HOSP_TYPE_MAP = {"11": "상급종합병원", "21": "종합병원", "31": "병원"}

HIRA_BASE = "http://apis.data.go.kr/B551182/hospInfoServicev2"
G2B_BASE  = "http://apis.data.go.kr/1230000/BidPublicInfoService"


# ============================================================
# 설정
# ============================================================
@dataclass
class Config:
    g2b_api_key: Optional[str]
    hira_api_key: Optional[str]
    hospital_file_path: Optional[str]
    output_path: str

    @classmethod
    def from_env(cls) -> "Config":
        return cls(
            g2b_api_key=os.environ.get("G2B_API_KEY"),
            hira_api_key=os.environ.get("HIRA_API_KEY"),
            hospital_file_path=os.environ.get("HOSPITAL_FILE"),
            output_path=os.environ.get(
                "OUTPUT_FILE",
                f"병원_입찰분석_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx",
            ),
        )

    def validate(self) -> None:
        if not self.g2b_api_key:
            print("""
╔══════════════════════════════════════════════════════════════╗
║              G2B API 키 설정이 필요합니다                    ║
╠══════════════════════════════════════════════════════════════╣
║  1. https://www.data.go.kr 접속 후 회원가입/로그인           ║
║  2. '나라장터 입찰공고정보서비스' 검색 → 활용신청            ║
║  3. 발급된 서비스키를 환경변수에 설정                        ║
║                                                              ║
║  Windows:  set G2B_API_KEY=발급받은키                        ║
║  Mac/Linux: export G2B_API_KEY=발급받은키                    ║
╚══════════════════════════════════════════════════════════════╝
""")
            sys.exit(1)


# ============================================================
# 병원 데이터 로딩
# ============================================================
class HospitalLoader:

    # 알려진 컬럼명 별칭 매핑 (전처리 파일 + HIRA API 모두 지원)
    COLUMN_ALIASES = {
        "name":    ["요양기관명", "병원명", "기관명", "yadmNm", "기관명칭"],
        "type":    ["종별코드명", "종별명", "기관종별", "clCdNm"],
        "address": ["주소", "소재지(주소)", "소재지도로명주소", "addr"],
        "phone":   ["전화번호", "연락처", "telno"],
        "beds":    ["일반병상합계", "전체병상합계", "입원실병상수", "병상수",
                    "총병상수", "sickBdCnt", "병상합계"],
        "cl_cd":   ["종별코드", "clCd"],
        "sido":    ["시도코드명", "시도", "시도명", "sidoNm"],
        "sigungu": ["시군구코드명", "시군구명"],
    }

    def load(self, file_path: Optional[str], hira_key: Optional[str]) -> pd.DataFrame:
        if file_path:
            log.info(f"병원 파일 로딩: {file_path}")
            return self._from_file(file_path)
        if hira_key:
            log.info("HIRA API로 병원 데이터 조회 중...")
            return self._from_api(hira_key)
        # 파일도 키도 없을 때: 샘플 안내
        print("""
⚠️  병원 데이터 파일이 없습니다.

아래 중 하나를 선택하세요:
  A) 파일 직접 다운로드 (권장):
     https://www.data.go.kr/data/15051059/fileData.do
     다운로드 후: set HOSPITAL_FILE=파일경로.xlsx

  B) HIRA API 자동 조회:
     https://www.data.go.kr/data/15001698/openapi.do 신청
     set HIRA_API_KEY=발급받은키
""")
        sys.exit(1)

    def _from_file(self, path: str) -> pd.DataFrame:
        try:
            if path.lower().endswith(".csv"):
                df = pd.read_csv(path, encoding="utf-8-sig", dtype=str)
            else:
                df = pd.read_excel(path, dtype=str)
        except FileNotFoundError:
            print(f"❌ 파일을 찾을 수 없습니다: {path}")
            sys.exit(1)

        df = self._normalize_columns(df)
        return self._filter_beds(df)

    def _from_api(self, hira_key: str) -> pd.DataFrame:
        rows = []
        for cl_cd in ["11", "21"]:
            page = 1
            while True:
                try:
                    resp = requests.get(
                        f"{HIRA_BASE}/getHospBasisList",
                        params={
                            "serviceKey": hira_key,
                            "pageNo": page,
                            "numOfRows": ROWS_PER_PAGE,
                            "clCd": cl_cd,
                            "_type": "json",
                        },
                        timeout=20,
                    )
                    data = resp.json()
                    body = data.get("response", {}).get("body", {})
                    items = body.get("items", {}).get("item", [])
                    if isinstance(items, dict):
                        items = [items]
                    if not items:
                        break
                    rows.extend(items)
                    total = int(body.get("totalCount", 0))
                    if page * ROWS_PER_PAGE >= total:
                        break
                    page += 1
                    time.sleep(0.1)
                except Exception as e:
                    log.warning(f"HIRA API 오류 (clCd={cl_cd}, page={page}): {e}")
                    break

        if not rows:
            print("❌ HIRA API에서 데이터를 가져오지 못했습니다.")
            sys.exit(1)

        df = pd.DataFrame(rows)
        df = self._normalize_columns(df)
        return self._filter_beds(df)

    def _normalize_columns(self, df: pd.DataFrame) -> pd.DataFrame:
        col_map = {}
        for canonical, aliases in self.COLUMN_ALIASES.items():
            for alias in aliases:
                if alias in df.columns:
                    col_map[alias] = canonical
                    break
        df = df.rename(columns=col_map)

        # 필수 컬럼 확인
        if "name" not in df.columns:
            log.warning(f"병원명 컬럼을 찾지 못했습니다. 현재 컬럼: {list(df.columns)}")
        if "beds" not in df.columns:
            # 상급종합병원/종합병원 파일에서 병상수가 없을 경우 기본값
            df["beds"] = "200"

        return df

    def _filter_beds(self, df: pd.DataFrame) -> pd.DataFrame:
        def to_int(val):
            try:
                return int(str(val).replace(",", "").strip())
            except Exception:
                return 0

        df["beds_int"] = df["beds"].apply(to_int)
        filtered = df[df["beds_int"] >= MIN_BED_COUNT].copy()
        log.info(f"  → {len(filtered)}개 병원 (200병상 이상 필터 적용)")
        return filtered.reset_index(drop=True)


# ============================================================
# 입찰 레코드 파싱
# ============================================================
def _add_months(d: date, months: int) -> date:
    """relativedelta가 없을 때 수동 월 계산"""
    if HAS_DATEUTIL:
        return d + relativedelta(months=months)
    month = d.month - 1 + months
    year = d.year + month // 12
    month = month % 12 + 1
    import calendar
    day = min(d.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


_FMT_LENGTHS = {
    "%Y%m%d%H%M": 12,
    "%Y%m%d": 8,
    "%Y-%m-%d": 10,
    "%Y/%m/%d": 10,
}


def _parse_date(raw: str) -> Optional[date]:
    if not raw:
        return None
    raw = str(raw).strip()
    for fmt, length in _FMT_LENGTHS.items():
        try:
            return datetime.strptime(raw[:length], fmt).date()
        except ValueError:
            continue
    return None


def _parse_period_months(raw: str) -> Optional[int]:
    """계약기간 문자열 → 개월수. 예: '12개월', '1년', '365일', '36'"""
    if not raw:
        return None
    raw = str(raw).strip()
    try:
        if "년" in raw:
            return int(raw.replace("년", "").strip()) * 12
        if "개월" in raw:
            return int(raw.replace("개월", "").strip())
        if "일" in raw:
            return round(int(raw.replace("일", "").strip()) / 30.44)
        return int(raw)
    except ValueError:
        return None


@dataclass
class BidRecord:
    hospital_name: str
    bid_no: str
    bid_name: str
    announce_date: Optional[date]
    open_date: Optional[date]
    contract_period_months: Optional[int]
    estimated_price: Optional[int]
    bid_method: str

    @classmethod
    def from_raw(cls, raw: dict, hospital_name: str) -> Optional["BidRecord"]:
        try:
            price_raw = raw.get("presmptPrc") or raw.get("asignBdgtAmt") or ""
            try:
                price = int(str(price_raw).replace(",", "").replace("원", "").strip())
            except ValueError:
                price = None

            return cls(
                hospital_name=hospital_name,
                bid_no=str(raw.get("bidNtceNo", "")),
                bid_name=str(raw.get("bidNtceNm", "")),
                announce_date=_parse_date(raw.get("bidNtceDt", "")),
                open_date=_parse_date(raw.get("opengDt", "")),
                contract_period_months=_parse_period_months(
                    raw.get("cntrctPeriod", "") or raw.get("contractTrm", "")
                ),
                estimated_price=price,
                bid_method=str(raw.get("bidMthdNm", "")),
            )
        except Exception as e:
            log.debug(f"BidRecord 파싱 오류: {e} / raw={raw}")
            return None


# ============================================================
# G2B API 클라이언트
# ============================================================
class G2BClient:

    def __init__(self, api_key: str):
        # Encoding 키(%2B 등) / Decoding 키(+) 모두 수용 → 정규화
        if "%" in api_key:
            api_key = unquote(api_key)
        self.api_key = quote(api_key, safe="")
        self._quota_exceeded = False

    def fetch_bids(
        self,
        hospital_name: str,
        keyword: str,
        start_date: str,
        end_date: str,
    ) -> list[dict]:
        if self._quota_exceeded:
            return []

        records: dict[str, dict] = {}
        for page in range(1, MAX_PAGES + 1):
            raw = self._fetch_page(
                self._build_params(hospital_name, keyword, start_date, end_date, page)
            )
            if raw is None:
                break

            body = raw.get("response", {}).get("body", {})
            items = body.get("items") or []
            if isinstance(items, dict):
                items = [items]
            if not items:
                break

            for item in items:
                bid_no = item.get("bidNtceNo", "")
                if bid_no:
                    records[bid_no] = item

            total = int(body.get("totalCount", 0))
            if page * ROWS_PER_PAGE >= total:
                break

            time.sleep(API_SLEEP_SECONDS)

        return list(records.values())

    def _fetch_page(self, params: dict) -> Optional[dict]:
        try:
            # serviceKey는 URL에 직접 삽입 (requests가 재인코딩하는 것 방지)
            service_key = params.pop("serviceKey")
            base_url = f"{G2B_BASE}/getBidPblancListInfoServc?serviceKey={service_key}"
            resp = requests.get(base_url, params=params, timeout=15)

            # XML 오류 응답 감지 (API 키 오류 시 XML로 반환됨)
            ct = resp.headers.get("Content-Type", "")
            if "xml" in ct or resp.text.strip().startswith("<"):
                import re
                err = re.search(r"<returnReasonCode>(.*?)</returnReasonCode>", resp.text)
                msg = re.search(r"<returnAuthMsg>(.*?)</returnAuthMsg>", resp.text)
                code = err.group(1) if err else "?"
                reason = msg.group(1) if msg else resp.text[:200]
                log.warning(f"  G2B API 오류 (코드 {code}): {reason}")
                if code in ("22", "30", "31", "32", "99"):
                    log.warning("  ⚠️  인증키를 확인하세요: data.go.kr → 마이페이지 → 개발계정 → 일반인증키(Decoding) 사용")
                return None

            resp.raise_for_status()
            data = resp.json()

            # 할당량 초과 감지
            msg = str(data.get("response", {}).get("header", {}).get("resultMsg", ""))
            if "QUOTA" in msg.upper() or "LIMITED" in msg.upper():
                log.warning("⚠️  G2B API 일일 할당량 초과. 이후 조회를 건너뜁니다.")
                self._quota_exceeded = True
                return None

            return data
        except Exception as e:
            log.warning(f"  G2B 페이지 조회 오류: {e}")
            return None

    def _build_params(
        self,
        hospital_name: str,
        keyword: str,
        start_date: str,
        end_date: str,
        page: int,
    ) -> dict:
        return {
            "serviceKey": self.api_key,   # _fetch_page에서 URL로 이동됨
            "pageNo": str(page),
            "numOfRows": str(ROWS_PER_PAGE),
            "inqryBgnDt": f"{start_date}0000",
            "inqryEndDt": f"{end_date}2359",
            "ntceInsttNm": hospital_name,
            "bidNtceNm": keyword,
            "type": "json",
        }

    def fetch_all_for_hospital(self, hospital_name: str) -> list[BidRecord]:
        end = date.today()
        start = _add_months(end, -HISTORY_YEARS * 12)
        start_str = start.strftime("%Y%m%d")
        end_str = end.strftime("%Y%m%d")

        all_raw: dict[str, dict] = {}
        for kw in BID_KEYWORDS:
            raws = self.fetch_bids(hospital_name, kw, start_str, end_str)
            for r in raws:
                bid_no = r.get("bidNtceNo", "")
                if bid_no:
                    all_raw[bid_no] = r
            time.sleep(API_SLEEP_SECONDS)

        # 병원명이 일치하지 않는 레코드 제거 (G2B가 부분일치로 반환할 수 있음)
        records = []
        for raw in all_raw.values():
            inst_name = raw.get("ntceInsttNm", "")
            similarity = difflib.SequenceMatcher(
                None, hospital_name, inst_name
            ).ratio()
            if similarity < 0.7:
                continue
            rec = BidRecord.from_raw(raw, hospital_name)
            if rec and rec.announce_date:
                records.append(rec)

        return sorted(records, key=lambda r: r.announce_date)


# ============================================================
# 주기 분석 및 예측
# ============================================================
@dataclass
class AnalysisResult:
    hospital_name: str
    total_bids: int
    detected_cycle_months: Optional[int]
    last_bid_date: Optional[date]
    predicted_next_date: Optional[date]
    predicted_contract_start: Optional[date]
    predicted_contract_end: Optional[date]
    d_day: Optional[int]
    avg_contract_value: Optional[float]
    primary_bid_method: str
    confidence: str
    basis: str
    records: list[BidRecord] = field(default_factory=list)


class CycleAnalyzer:

    def analyze(self, hospital_name: str, records: list[BidRecord]) -> AnalysisResult:
        base = AnalysisResult(
            hospital_name=hospital_name,
            total_bids=len(records),
            detected_cycle_months=None,
            last_bid_date=None,
            predicted_next_date=None,
            predicted_contract_start=None,
            predicted_contract_end=None,
            d_day=None,
            avg_contract_value=None,
            primary_bid_method="",
            confidence="낮음 (이력 부족)",
            basis="입찰 이력 없음",
            records=records,
        )

        if not records:
            return base

        # 기본값 채우기
        dated = [r for r in records if r.announce_date]
        if not dated:
            return base

        base.last_bid_date = dated[-1].announce_date

        prices = [r.estimated_price for r in records if r.estimated_price]
        if prices:
            base.avg_contract_value = statistics.mean(prices)

        methods = [r.bid_method for r in records if r.bid_method]
        if methods:
            base.primary_bid_method = max(set(methods), key=methods.count)

        # 주기 탐지
        cycle = self._detect_cycle(dated)
        base.detected_cycle_months = cycle

        if cycle is None:
            base.basis = f"이력 {len(dated)}건 (주기 탐지 불가)"
            return base

        # 예측
        predicted_bid, contract_start, contract_end = self._predict_dates(
            base.last_bid_date, cycle
        )
        base.predicted_next_date = predicted_bid
        base.predicted_contract_start = contract_start
        base.predicted_contract_end = contract_end
        base.d_day = (predicted_bid - date.today()).days

        if len(dated) >= 4:
            base.confidence = "높음"
        elif len(dated) >= 2:
            base.confidence = "보통"
        else:
            base.confidence = "낮음"
        base.basis = f"최근 {len(dated)}회 이력 기준, {cycle}개월 주기 탐지"

        return base

    def _detect_cycle(self, dated_records: list[BidRecord]) -> Optional[int]:
        if len(dated_records) < 2:
            return None

        dates = [r.announce_date for r in dated_records]
        intervals_months = [
            (dates[i + 1] - dates[i]).days / 30.44
            for i in range(len(dates) - 1)
        ]
        median_interval = statistics.median(intervals_months)

        # 표준 주기로 스냅
        best = min(CYCLE_CANDIDATES, key=lambda c: abs(c - median_interval))
        if abs(best - median_interval) <= 4:
            return best
        raw_cycle = round(median_interval)
        return raw_cycle if raw_cycle >= 1 else None  # 0개월 주기 방지

    def _predict_dates(
        self, last_bid: date, cycle: int
    ) -> tuple[date, date, date]:
        # 마지막 공고 → +cycle개월 = 예상 계약 시작
        # 공고는 계약 시작 ADVANCE_NOTICE_MONTHS개월 전에 나옴
        predicted_bid = _add_months(last_bid, cycle - ADVANCE_NOTICE_MONTHS)
        contract_start = _add_months(predicted_bid, ADVANCE_NOTICE_MONTHS)
        contract_end = _add_months(contract_start, cycle)

        today = date.today()
        max_iterations = 20  # 무한 루프 안전장치
        iterations = 0
        while predicted_bid < today - _timedelta_days(30) and iterations < max_iterations:
            predicted_bid = _add_months(predicted_bid, cycle)
            contract_start = _add_months(predicted_bid, ADVANCE_NOTICE_MONTHS)
            contract_end = _add_months(contract_start, cycle)
            iterations += 1

        return predicted_bid, contract_start, contract_end


def _timedelta_days(days: int):
    from datetime import timedelta
    return timedelta(days=days)


# ============================================================
# Excel 리포트 생성
# ============================================================
def _fmt(d) -> str:
    if d is None:
        return ""
    if isinstance(d, (date, datetime)):
        return d.strftime("%Y-%m-%d")
    return str(d)


def _fmt_price(p: Optional[float]) -> str:
    if p is None:
        return ""
    return f"{int(p):,}원"


def _border(style="thin"):
    s = Side(style=style, color="CCCCCC")
    return Border(left=s, right=s, top=s, bottom=s)


def _cell(ws, row, col, value="", bold=False, size=9,
          bg=None, fg="000000", halign="center", wrap=False):
    c = ws.cell(row=row, column=col, value=value)
    c.font = Font(bold=bold, size=size, color=fg, name="맑은 고딕")
    if bg:
        c.fill = PatternFill("solid", fgColor=bg)
    c.alignment = Alignment(horizontal=halign, vertical="center", wrap_text=wrap)
    c.border = _border()
    return c


class ReportBuilder:

    HDR_DARK  = "1E3A5F"
    HDR_MID   = "2E6DA4"
    HDR_GREEN = "1E5631"
    ROW_EVEN  = "F0F4F9"
    ROW_ODD   = "FFFFFF"
    GREEN_BG  = "E8F5E9"
    YELLOW_BG = "FFF9C4"
    RED_BG    = "FFEBEE"
    ORANGE_BG = "FFF3E0"

    def build(
        self,
        results: list[AnalysisResult],
        hospitals_df: pd.DataFrame,
        output_path: str,
    ) -> None:
        wb = Workbook()
        wb.remove(wb.active)

        phone_map = self._build_phone_map(hospitals_df)
        addr_map  = self._build_addr_map(hospitals_df)
        type_map  = self._build_type_map(hospitals_df)
        beds_map  = self._build_beds_map(hospitals_df)

        self._sheet_summary(wb, results, phone_map, addr_map, type_map, beds_map)
        self._sheet_detail(wb, results)
        self._sheet_schedule(wb, results, phone_map, addr_map, type_map)

        try:
            wb.save(output_path)
        except PermissionError:
            print(f"❌ 파일이 열려 있습니다. {output_path} 를 닫고 다시 실행하세요.")
            sys.exit(1)

        print(f"\n✅ 저장 완료: {output_path}")

    # ── 헬퍼 맵 ──────────────────────────────────────────────
    def _build_phone_map(self, df: pd.DataFrame) -> dict:
        if "phone" in df.columns and "name" in df.columns:
            return dict(zip(df["name"], df["phone"]))
        return {}

    def _build_addr_map(self, df: pd.DataFrame) -> dict:
        if "address" in df.columns and "name" in df.columns:
            return dict(zip(df["name"], df["address"]))
        return {}

    def _build_type_map(self, df: pd.DataFrame) -> dict:
        if "type" in df.columns and "name" in df.columns:
            return dict(zip(df["name"], df["type"]))
        return {}

    def _build_beds_map(self, df: pd.DataFrame) -> dict:
        if "beds" in df.columns and "name" in df.columns:
            return dict(zip(df["name"], df["beds"]))
        return {}

    # ── 시트 1: 병원별 입찰 분석 요약 ───────────────────────
    def _sheet_summary(
        self, wb, results, phone_map, addr_map, type_map, beds_map
    ):
        ws = wb.create_sheet("병원별 입찰 분석")
        cols = [
            ("순번", 6), ("병원명", 26), ("종별", 10), ("병상수", 8),
            ("시도", 8), ("전화번호", 14), ("입찰 이력(건)", 9),
            ("계약 주기(월)", 9), ("마지막 공고일", 12), ("예상 공고일", 12),
            ("예상 계약시작", 12), ("예상 계약종료", 12),
            ("D-Day", 8), ("신뢰도", 9), ("예측 근거", 32),
            ("평균 계약금액", 14), ("주요 입찰방법", 12),
        ]
        self._write_header(ws, cols, self.HDR_DARK)

        for idx, r in enumerate(results, start=1):
            row = idx + 1
            bg = self._row_bg(r)
            phone = phone_map.get(r.hospital_name, "")
            addr  = addr_map.get(r.hospital_name, "")
            sido  = addr[:3] if addr else ""
            htype = type_map.get(r.hospital_name, "")
            beds  = beds_map.get(r.hospital_name, "")
            dday_str = (
                f"D-{r.d_day}" if r.d_day is not None and r.d_day >= 0
                else (f"D+{abs(r.d_day)}" if r.d_day is not None else "")
            )

            row_data = [
                idx, r.hospital_name, htype, beds, sido, phone,
                r.total_bids, r.detected_cycle_months or "",
                _fmt(r.last_bid_date), _fmt(r.predicted_next_date),
                _fmt(r.predicted_contract_start), _fmt(r.predicted_contract_end),
                dday_str, r.confidence, r.basis,
                _fmt_price(r.avg_contract_value), r.primary_bid_method,
            ]
            aligns = {
                2: "left", 3: "left", 5: "left", 6: "left", 15: "left",
            }
            for ci, val in enumerate(row_data, start=1):
                c = _cell(ws, row, ci, val, bg=bg,
                          halign=aligns.get(ci, "center"))
                ws.row_dimensions[row].height = 18

        last_row = len(results) + 1
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = f"A1:{get_column_letter(len(cols))}{last_row}"

    # ── 시트 2: 상세 입찰 이력 ──────────────────────────────
    def _sheet_detail(self, wb, results):
        ws = wb.create_sheet("상세 입찰 이력")
        cols = [
            ("병원명", 26), ("공고번호", 22), ("공고명", 42),
            ("공고일", 12), ("개찰일", 12), ("계약기간(개월)", 10),
            ("추정가격", 14), ("입찰방법", 14),
        ]
        self._write_header(ws, cols, self.HDR_MID)

        row = 2
        for r in results:
            for rec in r.records:
                bg = self.ROW_EVEN if row % 2 == 0 else self.ROW_ODD
                row_data = [
                    r.hospital_name, rec.bid_no, rec.bid_name,
                    _fmt(rec.announce_date), _fmt(rec.open_date),
                    rec.contract_period_months or "",
                    _fmt_price(rec.estimated_price), rec.bid_method,
                ]
                for ci, val in enumerate(row_data, start=1):
                    _cell(ws, row, ci, val, bg=bg,
                          halign="left" if ci in (1, 3) else "center")
                ws.row_dimensions[row].height = 16
                row += 1

        ws.freeze_panes = "A2"
        ws.auto_filter.ref = f"A1:{get_column_letter(len(cols))}{row - 1}"

    # ── 시트 3: 예상 입찰 일정 ──────────────────────────────
    def _sheet_schedule(self, wb, results, phone_map, addr_map, type_map):
        ws = wb.create_sheet("예상 입찰 일정 (가까운순)")
        cols = [
            ("D-Day", 8), ("예상 공고일", 12), ("예상 계약시작", 12),
            ("예상 계약종료", 12), ("병원명", 26), ("종별", 10),
            ("전화번호", 14), ("주소", 34), ("신뢰도", 9),
            ("이력(건)", 7), ("계약주기(월)", 9), ("비고", 16),
        ]
        self._write_header(ws, cols, self.HDR_GREEN)

        today = date.today()
        scheduled = [r for r in results if r.predicted_next_date]
        no_pred    = [r for r in results if not r.predicted_next_date]
        ordered    = sorted(scheduled, key=lambda r: r.predicted_next_date) + no_pred

        for idx, r in enumerate(ordered, start=2):
            if r.predicted_next_date:
                delta = (r.predicted_next_date - today).days
                dday_str = f"D-{delta}" if delta >= 0 else f"D+{abs(delta)}"
                if delta < 0:
                    bg = self.RED_BG
                elif delta <= 30:
                    bg = self.YELLOW_BG
                elif delta <= 90:
                    bg = self.GREEN_BG
                else:
                    bg = self.ROW_EVEN if idx % 2 == 0 else self.ROW_ODD
            else:
                dday_str = "예측불가"
                bg = "F5F5F5"

            phone = phone_map.get(r.hospital_name, "")
            addr  = addr_map.get(r.hospital_name, "")
            htype = type_map.get(r.hospital_name, "")

            row_data = [
                dday_str, _fmt(r.predicted_next_date),
                _fmt(r.predicted_contract_start), _fmt(r.predicted_contract_end),
                r.hospital_name, htype, phone, addr,
                r.confidence, r.total_bids,
                r.detected_cycle_months or "", r.basis,
            ]
            for ci, val in enumerate(row_data, start=1):
                bold = ci == 2
                _cell(ws, idx, ci, val, bold=bold, bg=bg,
                      halign="left" if ci in (5, 8, 12) else "center")
            ws.row_dimensions[idx].height = 18

        last_row = len(ordered) + 1
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = f"A1:{get_column_letter(len(cols))}{last_row}"

    # ── 공통 헤더 작성 ───────────────────────────────────────
    def _write_header(self, ws, cols, bg_color):
        ws.row_dimensions[1].height = 32
        for ci, (name, width) in enumerate(cols, start=1):
            _cell(ws, 1, ci, name, bold=True, size=10,
                  bg=bg_color, fg="FFFFFF", wrap=True)
            ws.column_dimensions[get_column_letter(ci)].width = width

    def _row_bg(self, r: AnalysisResult) -> str:
        if r.d_day is not None:
            if r.d_day < 0:
                return self.RED_BG
            if r.d_day <= 30:
                return self.YELLOW_BG
            if r.d_day <= 90:
                return self.GREEN_BG
        return self.ROW_EVEN


# ============================================================
# 메인 실행
# ============================================================
def main():
    print("=" * 60)
    print("  병원 경비/미화 용역 입찰 분석 도구  v1.0")
    print(f"  실행일시: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print("=" * 60)

    config = Config.from_env()
    config.validate()

    # 1. 병원 데이터 로딩
    print("\n[1/4] 병원 데이터 로딩 (200병상 이상)...")
    loader = HospitalLoader()
    hospitals_df = loader.load(config.hospital_file_path, config.hira_api_key)

    if hospitals_df.empty:
        print("❌ 병원 데이터가 없습니다.")
        sys.exit(1)

    print(f"  → {len(hospitals_df)}개 병원 대상")

    # 2. G2B 입찰 이력 조회
    print(f"\n[2/4] G2B 입찰 이력 조회 (최근 {HISTORY_YEARS}년, 키워드: {BID_KEYWORDS})")
    client   = G2BClient(config.g2b_api_key)
    analyzer = CycleAnalyzer()
    results  = []

    for seq, (_, row) in enumerate(hospitals_df.iterrows(), start=1):
        hosp_name = str(row.get("name", "")).strip()
        if not hosp_name:
            continue

        print(f"  [{seq:3d}/{len(hospitals_df)}] {hosp_name} ...", end=" ", flush=True)
        try:
            records = client.fetch_all_for_hospital(hosp_name)
            result  = analyzer.analyze(hosp_name, records)
            results.append(result)
            status = f"{len(records)}건 이력 → 예상공고 {_fmt(result.predicted_next_date)}" if records else "이력 없음"
            print(status)
        except Exception as e:
            log.warning(f"처리 오류 ({hosp_name}): {e}")
            results.append(
                AnalysisResult(
                    hospital_name=hosp_name, total_bids=0,
                    detected_cycle_months=None, last_bid_date=None,
                    predicted_next_date=None, predicted_contract_start=None,
                    predicted_contract_end=None, d_day=None,
                    avg_contract_value=None, primary_bid_method="",
                    confidence="오류", basis=str(e),
                )
            )
            print(f"오류: {e}")

    # 3. 보고서 생성
    print(f"\n[3/4] Excel 보고서 생성 중...")
    reporter = ReportBuilder()
    reporter.build(results, hospitals_df, config.output_path)

    # 4. 요약 출력
    today = date.today()
    predicted = [r for r in results if r.predicted_next_date]
    soon_90   = [r for r in predicted if 0 <= r.d_day <= 90]
    soon_180  = [r for r in predicted if 91 <= r.d_day <= 180]

    print(f"\n[4/4] 분석 완료")
    print(f"  - 분석 병원 수 : {len(results)}개")
    print(f"  - 이력 보유    : {sum(1 for r in results if r.total_bids > 0)}개")
    print(f"  - 예측 완료    : {len(predicted)}개")
    print(f"  - 90일 이내    : {len(soon_90)}개")
    print(f"  - 91~180일     : {len(soon_180)}개")

    if soon_90:
        print("\n  📅 90일 이내 예상 공고 목록:")
        for r in sorted(soon_90, key=lambda x: x.d_day):
            phone = ""  # hospitals_df에서 가져오기
            print(f"     D-{r.d_day:3d} | {_fmt(r.predicted_next_date)} | {r.hospital_name}")

    print(f"\n  출력 파일: {config.output_path}")


if __name__ == "__main__":
    if not HAS_DATEUTIL:
        print("⚠️  python-dateutil 미설치: 월 계산에 수동 방식 사용")
    main()
