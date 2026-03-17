#!/usr/bin/env python3
"""
prepare_hospital_data.py

HIRA 다운로드 파일 2개를 병합하여 200병상 이상 병원 목록 Excel을 생성합니다.
- 파일1: 1.병원정보서비스(2025.12.).xlsx  → 병원명, 전화번호, 주소, 종별
- 파일3: 3.의료기관별상세정보서비스_01_시설정보 2025.12..xlsx → 병상수

사용법:
  python prepare_hospital_data.py

출력:
  병원_200병상이상_전처리.xlsx  (E:\Cluade Workspace\ 에 저장)
"""

import sys
import pandas as pd
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

# ── 경로 설정 ─────────────────────────────────────────────────
BASE_DIR = Path(
    r"C:\Users\User\Documents\01. 이규빈(2025.12.22 ~ xxxx.xx.xx)"
    r"\07. 입찰\01. 병원 입찰_병원_병상수\20260317"
    r"\전국 병의원 및 약국 현황 2025.12\전국 병의원 및 약국 현황 2025.12"
)

FILE_BASIC    = BASE_DIR / "1.병원정보서비스(2025.12.).xlsx"
FILE_FACILITY = BASE_DIR / "3.의료기관별상세정보서비스_01_시설정보 2025.12..xlsx"
OUTPUT_PATH   = Path(r"E:\Cluade Workspace\병원_200병상이상_전처리.xlsx")

MIN_BEDS = 200

# 경비/미화 용역 발주 대상 종별 (요양병원 제외 원하면 아래 목록에서 제거)
TARGET_TYPES = {"상급종합", "종합병원", "병원", "요양병원"}


def load_and_merge() -> pd.DataFrame:
    print("[1/4] 기본정보 파일 로딩...")
    df1 = pd.read_excel(FILE_BASIC, dtype=str)
    print(f"  → {len(df1):,}개 기관")

    print("[2/4] 시설(병상수) 파일 로딩...")
    df3 = pd.read_excel(FILE_FACILITY, dtype=str)
    print(f"  → {len(df3):,}개 기관")

    # 병상수 숫자 변환
    bed_cols = [
        "일반입원실상급병상수",
        "일반입원실일반병상수",
        "성인중환자병상수",
        "소아중환자병상수",
        "신생아중환자병상수",
        "정신과폐쇄상급병상수",
        "정신과폐쇄일반병상수",
        "정신과개방상급병상수",
        "정신과개방일반병상수",
    ]
    for col in bed_cols:
        if col in df3.columns:
            df3[col] = pd.to_numeric(df3[col], errors="coerce").fillna(0)

    # 일반 입원 병상 합계 (경비/미화 용역 규모 판단 기준)
    general_cols = ["일반입원실상급병상수", "일반입원실일반병상수"]
    available = [c for c in general_cols if c in df3.columns]
    df3["일반병상합계"] = df3[available].sum(axis=1)

    # 전체 병상 합계 (참고용)
    all_available = [c for c in bed_cols if c in df3.columns]
    df3["전체병상합계"] = df3[all_available].sum(axis=1)

    print("[3/4] 두 파일 병합 (암호화요양기호 기준)...")
    merged = df1.merge(
        df3[["암호화요양기호", "일반병상합계", "전체병상합계"] + all_available],
        on="암호화요양기호",
        how="left",
    )
    merged["일반병상합계"] = pd.to_numeric(merged["일반병상합계"], errors="coerce").fillna(0)
    merged["전체병상합계"] = pd.to_numeric(merged["전체병상합계"], errors="coerce").fillna(0)

    return merged


def filter_and_export(merged: pd.DataFrame) -> None:
    print("[4/4] 200병상 이상 필터링 및 저장...")

    # 필터: 200병상 이상 AND 대상 종별
    mask = (
        (merged["일반병상합계"] >= MIN_BEDS) &
        (merged["종별코드명"].isin(TARGET_TYPES))
    )
    # 상급종합병원은 병상수 무관 포함
    mask_top = merged["종별코드명"] == "상급종합"
    filtered = merged[mask | mask_top].copy()

    # 출력 컬럼 정리
    output_cols = [
        "요양기관명", "종별코드", "종별코드명",
        "시도코드명", "시군구코드명",
        "주소", "전화번호", "병원홈페이지",
        "일반병상합계", "전체병상합계",
        "일반입원실상급병상수", "일반입원실일반병상수",
        "성인중환자병상수",
        "개설일자",
    ]
    # 존재하는 컬럼만
    output_cols = [c for c in output_cols if c in filtered.columns]
    result = filtered[output_cols].reset_index(drop=True)

    # 병상수 내림차순 정렬
    result = result.sort_values("일반병상합계", ascending=False).reset_index(drop=True)

    # 종별 분포 출력
    print(f"\n  ✅ 총 {len(result):,}개 병원 추출")
    print("  종별 분포:")
    for kind, cnt in result["종별코드명"].value_counts().items():
        print(f"    {kind:12s}: {cnt:4d}개")

    # Excel 저장
    with pd.ExcelWriter(OUTPUT_PATH, engine="openpyxl") as writer:
        result.to_excel(writer, sheet_name="200병상이상_병원목록", index=False)

        # 종별별 시트 분리 저장
        for kind in result["종별코드명"].unique():
            sub = result[result["종별코드명"] == kind]
            sheet_name = kind[:31]  # Excel 시트명 길이 제한
            sub.to_excel(writer, sheet_name=sheet_name, index=False)

    print(f"\n  📁 저장 완료: {OUTPUT_PATH}")
    print(f"\n  ── 다음 단계 ──────────────────────────────")
    print(f"  1. G2B API 키 발급 후 아래 명령어 실행:")
    print(f"     set G2B_API_KEY=발급받은키")
    print(f'     set HOSPITAL_FILE={OUTPUT_PATH}')
    print(f"     python hospital_bid_analyzer.py")


def main():
    print("=" * 55)
    print("  병원 데이터 전처리 (200병상 이상 추출)")
    print("=" * 55)

    if not FILE_BASIC.exists():
        print(f"❌ 파일 없음: {FILE_BASIC}")
        sys.exit(1)
    if not FILE_FACILITY.exists():
        print(f"❌ 파일 없음: {FILE_FACILITY}")
        sys.exit(1)

    merged = load_and_merge()
    filter_and_export(merged)


if __name__ == "__main__":
    main()
