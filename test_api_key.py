#!/usr/bin/env python3
"""
test_api_key.py  -  G2B API 키 유효성 빠른 확인
사용: python test_api_key.py 여기에키입력
"""
import sys, requests
from urllib.parse import quote, unquote


def normalize_key(key: str) -> str:
    """Encoding 키 / Decoding 키 모두 받아서 URL에 넣을 수 있는 형태로 반환."""
    # Encoding 키(%2B, %2F 등 포함)인 경우 → 한 번 디코딩 후 재인코딩
    if "%" in key:
        key = unquote(key)
    return quote(key, safe="")


def test(key: str):
    print(f"\n키 앞 10자리: {key[:10]}...")
    encoded_key = normalize_key(key)

    url = (
        f"http://apis.data.go.kr/1230000/BidPublicInfoService"
        f"/getBidPblancListInfoServc?serviceKey={encoded_key}"
        f"&pageNo=1&numOfRows=1&type=json"
        f"&inqryBgnDt=202601010000&inqryEndDt=202601312359"
        f"&bidNtceNm=%EA%B2%BD%EB%B9%84"
    )

    try:
        r = requests.get(url, timeout=15)
        print(f"HTTP 상태: {r.status_code}")
        print(f"응답 크기: {len(r.content)} bytes")

        ct = r.headers.get("Content-Type", "")

        # XML 오류 응답 감지
        if "xml" in ct or r.text.strip().startswith("<"):
            import re
            code = re.search(r"<returnReasonCode>(.*?)</returnReasonCode>", r.text)
            msg  = re.search(r"<returnAuthMsg>(.*?)</returnAuthMsg>", r.text)
            code = code.group(1) if code else "?"
            msg  = msg.group(1) if msg else r.text[:300]
            print(f"\n❌ API 오류 (코드 {code}): {msg}")
            print("\n해결 방법:")
            print("  data.go.kr → 로그인 → 마이페이지")
            print("  → [개발계정] 탭 → 나라장터 입찰공고정보서비스")
            print("  → [일반 인증키 (Decoding)] 복사 후 사용")
            return

        # 빈 응답
        if not r.text.strip():
            print("❌ 응답이 비어있습니다. 키나 네트워크 연결을 확인하세요.")
            print(f"   원본 응답 헤더: {dict(r.headers)}")
            return

        r.raise_for_status()
        data = r.json()

        header = data.get("response", {}).get("header", {})
        code   = header.get("resultCode", "")
        msg    = header.get("resultMsg", "")

        if code == "00":
            total = data.get("response", {}).get("body", {}).get("totalCount", 0)
            print(f"\n✅ API 키 정상! (조회 결과 {total}건)")
            print("\n이제 분석 실행:")
            print(f'  set G2B_API_KEY={key}')
            print(f'  set HOSPITAL_FILE=E:\\Cluade Workspace\\병원_200병상이상_전처리.xlsx')
            print(f'  python hospital_bid_analyzer.py')
        else:
            print(f"\n❌ 응답 오류 (code={code}): {msg}")

    except requests.exceptions.JSONDecodeError as e:
        print(f"❌ JSON 파싱 실패: {e}")
        print(f"   실제 응답 내용: {r.text[:500]}")
    except Exception as e:
        print(f"❌ 오류: {type(e).__name__}: {e}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        key = input("G2B API 키를 붙여넣으세요: ").strip()
    else:
        key = " ".join(sys.argv[1:]).strip()
    test(key)
