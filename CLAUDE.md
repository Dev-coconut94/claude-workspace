# CLAUDE.md

This file provides guidance for AI assistants working in this repository.

## Project Overview

This workspace contains two independent sets of tools:

1. **Hospital Bid Analyzer** — Python scripts that query Korean government APIs to find security/cleaning service bid announcements at hospitals with 200+ beds, analyze historical bid cycles, and predict future procurement dates. Output is a formatted multi-sheet Excel report.

2. **Windows IT Utilities** — PowerShell scripts for Windows system administration tasks: auditing installed applications, generating activity reports, and running offboarding checklists.

The primary language of code comments, variable names, and documentation is **Korean**.

---

## Repository Structure

```
claude-workspace/
├── hospital_bid_analyzer.py   # Main analysis tool (920 lines)
├── prepare_hospital_data.py   # One-time HIRA data preprocessor (155 lines)
├── test_api_key.py            # G2B API key validator (86 lines)
├── requirements_bid.txt       # Python dependencies
├── activity_report.ps1        # Windows logon/install audit report
├── get_apps_with_type.ps1     # Installed apps with event-log classification
├── get_installed_apps.ps1     # Simple registry-based app listing
├── get_new_installs_only.ps1  # New installs vs updates filter
├── offboarding_lastday.ps1    # Interactive employee offboarding checklist
├── syntax_check.ps1           # PowerShell syntax validator
├── .gitignore
└── README.md                  # Korean-language summary
```

No subdirectories, build system, CI/CD, or test framework are present.

---

## Python — Hospital Bid Analyzer

### Purpose

Queries the Korean G2B (나라장터, Government to Business) API for bid announcements matching keywords like 경비 (security), 미화 (cleaning), 시설관리 (facility management). Loads the hospital list from either a pre-processed Excel file or the HIRA API. For each hospital, it analyzes the bid history, detects the recurring contract cycle (12/24/36 months), and predicts the next announcement date with a D-day counter.

### Key Source Classes (`hospital_bid_analyzer.py`)

| Class/Function | Lines | Responsibility |
|---|---|---|
| `Config` | 80–114 | Reads all config from environment variables |
| `HospitalLoader` | 119–239 | Loads hospital list from Excel/CSV or HIRA API |
| `BidRecord` | 294–328 | Dataclass for a single bid record |
| `G2BClient` | 334–464 | Paginates through G2B API search results |
| `AnalysisResult` | 469–483 | Dataclass for per-hospital analysis output |
| `CycleAnalyzer` | 486–586 | Detects bid cycle, predicts next dates |
| `ReportBuilder` | 627–832 | Writes the 3-sheet Excel report |
| `_parse_date` | 265–274 | Parses multiple date string formats |
| `_add_months` | 245–254 | Month arithmetic (with `dateutil` fallback) |

### Key Constants (`hospital_bid_analyzer.py`, lines 62–74)

```python
API_SLEEP_SECONDS = 0.3          # Delay between G2B API calls
BID_KEYWORDS = ["경비", "미화", "시설관리", "청소용역", "보안경비"]
MIN_BED_COUNT = 200              # Minimum beds to include a hospital
CYCLE_CANDIDATES = [12, 24, 36]  # Standard contract cycle lengths (months)
ADVANCE_NOTICE_MONTHS = 2        # Bid announcement leads contract start by 2 months
MAX_PAGES = 10                   # Max API pages per hospital search
ROWS_PER_PAGE = 100
HISTORY_YEARS = 5                # Years of bid history to fetch
```

### Environment Variables

| Variable | Required | Description |
|---|---|---|
| `G2B_API_KEY` | **Yes** | Decoding key from data.go.kr (나라장터 입찰공고정보서비스) |
| `HIRA_API_KEY` | Only if no `HOSPITAL_FILE` | HIRA hospital info API key |
| `HOSPITAL_FILE` | Recommended | Path to pre-processed hospital Excel (see below) |
| `OUTPUT_FILE` | No | Output path (default: `병원_입찰분석_YYYYMMDD_HHMM.xlsx`) |

### Running the Analyzer

```bash
# Install dependencies
pip install -r requirements_bid.txt

# Validate API key first
python test_api_key.py <your_key>

# Run with a pre-processed hospital file (recommended)
set G2B_API_KEY=<your_key>                        # Windows
set HOSPITAL_FILE=병원_200병상이상_전처리.xlsx
python hospital_bid_analyzer.py

# macOS/Linux equivalent
export G2B_API_KEY=<your_key>
export HOSPITAL_FILE=병원_200병상이상_전처리.xlsx
python hospital_bid_analyzer.py
```

### Data Preparation Workflow

Run `prepare_hospital_data.py` once to build the hospital input file from HIRA bulk download data:

1. Download two Excel files from [data.go.kr #15051059](https://www.data.go.kr/data/15051059/fileData.do):
   - `1.병원정보서비스(2025.12.).xlsx` — basic info (name, address, type)
   - `3.의료기관별상세정보서비스_01_시설정보 2025.12..xlsx` — bed count data
2. Update `BASE_DIR`, `FILE_BASIC`, `FILE_FACILITY`, and `OUTPUT_PATH` at the top of `prepare_hospital_data.py` (currently hardcoded to Windows paths for a specific user)
3. Run: `python prepare_hospital_data.py`
4. Pass the output file as `HOSPITAL_FILE` to the analyzer

> **Note:** `prepare_hospital_data.py` has hardcoded Windows absolute paths (`C:\Users\User\Documents\...`). These must be updated before use on any other machine.

### Excel Report Structure

The output workbook has three sheets:

| Sheet | Content |
|---|---|
| 요약 (Summary) | One row per hospital — cycle, last bid, predicted next date, D-day, contract value |
| 상세 (Detail) | Full bid history records for each hospital |
| 일정 (Schedule) | Calendar-oriented view of upcoming bid predictions |

Row color-coding in the summary sheet:
- **Red** (`FFEBEE`) — D-day overdue (past predicted date)
- **Yellow** (`FFF9C4`) — D-day ≤ 30 days
- **Green** (`E8F5E9`) — D-day 31–90 days
- **White/Light blue** — D-day > 90 days

### API Details

**G2B API** (`http://apis.data.go.kr/1230000/BidPublicInfoService`)
- Endpoint: `getBidPblancListInfoServc`
- Key parameters: `bidNtceNm` (keyword), `inqryBgnDt`/`inqryEndDt` (YYYYMMDDHHMM format)
- Returns JSON; XML response signals an auth error
- Rate limit: 0.3 s sleep between calls (`API_SLEEP_SECONDS`)

**HIRA API** (`http://apis.data.go.kr/B551182/hospInfoServicev2`)
- Endpoint: `getHospBasisList`
- Queries `clCd=11` (상급종합) and `clCd=21` (종합병원) separately
- Rate limit: 0.1 s sleep between page calls

### Column Alias Normalization

`HospitalLoader` normalizes heterogeneous column names from different source files. The `COLUMN_ALIASES` mapping (lines 122–132) defines all accepted alternative names for canonical columns: `name`, `type`, `address`, `phone`, `beds`, `cl_cd`, `sido`, `sigungu`.

When adding new hospital data sources, add any new column name variants to `COLUMN_ALIASES`.

---

## PowerShell — Windows IT Utilities

All scripts target Windows and use Korean-language comments and output. They are standalone and have no dependencies on the Python scripts.

### Scripts

| Script | Purpose | Requires Admin |
|---|---|---|
| `activity_report.ps1` | Logon history (Event IDs 4624, 4648) and Store installs (8000–8004, 19) for a fixed date range | Yes |
| `get_installed_apps.ps1` | Lists apps from registry filtered by install date | No |
| `get_apps_with_type.ps1` | Combines registry + MsiInstaller event log (IDs 1033/1034/1035) to classify New/Remove/Update | No |
| `get_new_installs_only.ps1` | Multi-method classification distinguishing genuine installs from auto-updates | No |
| `offboarding_lastday.ps1` | Interactive step-by-step checklist: revoke GitHub, clean git credentials, SSH keys, browsers, Credential Manager, etc. | Partial |
| `syntax_check.ps1` | Validates `offboarding_lastday.ps1` syntax via `[System.Management.Automation.Language.Parser]::ParseFile()` | No |

### Date Range Hardcoding

`activity_report.ps1`, `get_apps_with_type.ps1`, and `get_new_installs_only.ps1` contain a hardcoded date range `2025-12-22 ~ 2026-03-17`. Update these timestamps before reuse.

### Running PowerShell Scripts

```powershell
powershell -ExecutionPolicy Bypass -File .\offboarding_lastday.ps1
```

---

## Code Conventions

### Python

- **Style:** PEP 8, f-strings, type hints (`Optional[str]`, `list[BidRecord]`)
- **Dataclasses:** Use `@dataclass` for structured data (`BidRecord`, `AnalysisResult`, `Config`)
- **Logging:** Use the module-level `log = logging.getLogger(__name__)`, not `print()`, for diagnostic output; reserve `print()` for user-facing prompts/errors
- **Section headers:** Decorated comment blocks `# ============================================================` separate logical sections
- **Error handling:** Try/except with specific exception types; log warnings via `log.warning()` and exit with `sys.exit(1)` on fatal errors
- **API calls:** Always use `timeout=20` on requests; respect rate limits with `time.sleep()`
- **Optional dependency:** `python-dateutil` is optional — always provide a manual fallback (see `_add_months`, `HAS_DATEUTIL`)
- **Language:** Variable names, docstrings, and comments are in Korean for domain terms; class/method names are English

### PowerShell

- **Output:** Color-coded via `-ForegroundColor` (Green=success, Red=error, Yellow=warning, Cyan=info)
- **Error handling:** `-ErrorAction SilentlyContinue` for non-fatal registry/event-log accesses
- **Interactive scripts:** Prompt pattern is `[Y] 실행 / [S] 건너뜀 / [Q] 종료`

### Git

- `.gitignore` excludes: `__pycache__/`, `*.pyc`, `.env`, `*.key`, `secrets.*`, `~$*` (Office temp), `.DS_Store`
- Do **not** commit API keys, `.env` files, or Excel/XLSX output files
- Commit messages follow `feat:` / `fix:` / `refactor:` conventional commit prefixes (based on initial commit)

---

## Known Limitations / Areas to Improve

1. **`prepare_hospital_data.py`** has hardcoded Windows absolute paths. Refactor to accept CLI arguments or environment variables before broader use.
2. **`syntax_check.ps1`** hardcodes the path to `offboarding_lastday.ps1`. Make it accept a parameter.
3. **No automated tests.** `test_api_key.py` is a manual diagnostic utility, not a test suite. Consider adding pytest tests for `_parse_date`, `_parse_period_months`, `CycleAnalyzer._detect_cycle`, and `HospitalLoader._normalize_columns`.
4. **PowerShell date ranges** are hardcoded in three scripts and must be manually updated.
5. **No CI/CD pipeline.** Consider adding GitHub Actions for linting (`flake8`/`ruff`) and import-checking on push.

---

## Scheduled Tasks (Claude Code Configuration)

Per the README, the following automated tasks are configured in Claude Code:

- **Weekly AI trend digest** — Every Monday at 09:00
- **Monthly open-source comprehensive report** — 1st of each month at 09:00
- Output saved to `newsletters/` directory (not yet created in the repo)
