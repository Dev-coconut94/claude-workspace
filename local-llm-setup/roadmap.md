# 로컬 LLM 구축 로드맵

## 목표 사용 목적
- 나의 삶 설계
- 재무 컨설팅
- 서비스 개발 및 API 서버
- SAP 구축 후 연습 및 학습용 서버
- AI 에이전트 팀 & 서브에이전트 구성 및 구동
- 하네스 엔지니어링 도입
- Hermes + 지식관리시스템 구축

---

## 1단계: 하드웨어 (진행 중)

### 검토 대상
- Mac Studio M4 Max 64GB (현재 출시, $1,999~)
- MacBook Pro M5 Max (2026 최신, $3,599~)
- Mac Studio M5 Max (2026 여름 출시 예정)

### 외부 모니터 후보
- Apple Studio Display XDR (27" 5K 120Hz) — 프리미엄
- BenQ PD2730S 5K — 가성비 애플 대안
- LG UltraFine 4K 27" — 실용적 선택
- BenQ MA320U 32" 4K — 넓은 작업공간

---

## 2단계: 소프트웨어 스택 설계 (예정)
- Ollama 설치 및 Gemma4 모델 구성
- 에이전트 프레임워크 선택 (LangChain / LlamaIndex / CrewAI / 커스텀)
- API 서버 구성 (FastAPI or similar)

## 3단계: SAP 트라이얼 환경 구성 (예정)
- Docker 기반 S/4HANA 또는 SAP BTP 트라이얼 계정
- 학습 시나리오 설계

## 4단계: Hermes + 지식관리 아키텍처 (예정)
- RAG 파이프라인 설계
- 벡터 DB 선택 (Chroma / Qdrant / Weaviate)
- 지식 수집 → 처리 → 검색 플로우 설계

## 5단계: 하네스 엔지니어링 도입 (예정)
- Claude Code 하네스 활용
- 자동화 파이프라인 구성
- 훅(Hook) 기반 워크플로우 설계
