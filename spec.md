# lab-streamlit-earnings

## 1. Overview

* **프로젝트명 / Slug:** `lab-streamlit-earnings`
* **목적:** 주요 관심 종목(10개 기본 티커)의 분기 실적 발표 일정, EPS 컨센서스/실제치, 그리고 옵션 내재변동성(Implied Volatility)을 단일 테이블로 추적하는 **완전 무료 개인용 미니 실적 캘린더 대시보드** 구축.
* **개발 및 배포 파이프라인:**
* **Local Development:** 로컬 Python 환경에서 스크립트 개발 및 테스트
* **Source Control:** GitHub 리포지토리(`lab-streamlit-earnings`) 연동
* **Production Hosting:** Streamlit Community Cloud (Streamlit CC)를 통한 무료 클라우드 배포

---

## 2. Config Default

* **기본 추적 티커 (10종):**
```python
DEFAULT_TICKERS = [
    "AAPL", "PLTR", "META", "GOOGL", "AMZN",
    "MSFT", "NVDA", "AMD", "MU", "NET"
]

```

* **확장성:** 사이드바(Sidebar) 입력 위젯을 통해 사용자가 런타임에 티커를 추가·제거할 수 있도록 구성하되, 무료 API 호출 제한(분당 60회)을 고려하여 최대 20개 미만으로 제한.

---

## 3. Data & Tech Stack

### 3.1 Tech Stack

* **Language / Framework:** Python 3.10+, **Streamlit**
* **Data Processing:** `pandas`, `numpy`
* **Data Fetchers:** `requests` (Finnhub REST API), `yfinance` (Yahoo Finance 옵션 체인 및 메타데이터)
* **Secrets / API Key Management (BYOK):**
  * 기본 접속 시 레포지토리 내 `default_earnings.json` 스냅샷 사용 (API 키 불필요)
  * 실시간 실적 갱신이 필요할 때 사이드바 입력란에 사용자 Finnhub API Key를 직접 입력 (BYOK)
  * 로컬 개발/테스트 시 `.streamlit/secrets.toml`은 `.gitignore`로 추적 제외



### 3.2 Data Pipeline

유료 옵션 데이터 API를 우회하기 위해 정형 실적 데이터와 실시간 옵션 변동성 데이터를 2개의 무료 소스로 분리한다.

| 데이터 영역 | 담당 모듈 | 데이터 소스 | 과금 및 한도 | 추출 항목 |
| --- | --- | --- | --- | --- |
| **실적 캘린더 & EPS** | `client_finnhub.py` | **Finnhub Stock API** (`/stock/earnings`, `/calendar/earnings`) | **무료** (60 calls/min) | 최신 확정 분기(`quarter`, `year`, `estimate`, `actual`) + 차기 예정 실적(`date`, `hour`, `epsEstimate`) |
| **기업 정보 & 옵션 IV** | `client_yahoo.py` | **Python `yfinance**` | **무료** (Open Source) | 기업명(`shortName`), 섹터(`sector`), 최근접 만기 옵션 체인(`options[0]`) 내재변동성 |



---

## 4. 무료 API 보호를 위한 Caching

Streamlit의 스크립트 재실행(Rerun) 특성으로 인한 Finnhub Rate Limit 초과 및 Yahoo Finance IP 차단을 방지하기 위해 **계층별 TTL(Time-To-Live) 캐싱**을 `@st.cache_data`로 강제한다.

| 캐시 대상 함수 | 소속 모듈 | 적용 데코레이터 (TTL) | 캐싱 근거 |
| --- | --- | --- | --- |
| `fetch_company_metadata(ticker)` | `client_yahoo.py` | `@st.cache_data(ttl=86400 * 7)` (7일) | 기업명(`company`)과 섹터(`sector`)는 거의 변하지 않는 정적 데이터 |
| `fetch_earnings_calendar(tickers)` | `client_finnhub.py` | `@st.cache_data(ttl=3600 * 6)` (6시간) | 실적 일정 및 EPS 컨센서스는 장전/장후 단위로 갱신하면 충분 |
| `fetch_implied_volatility(ticker)` | `client_yahoo.py` | `@st.cache_data(ttl=1800)` (30분) | 장중 옵션 체인 변동성을 반영하되, 짧은 시간 내 중복 스크래핑 방지 |

* **수동 갱신 기능:** 사이드바에 **`Refresh Data (Clear Cache)`** 버튼을 배치하여, 실적 발표 직후 사용자가 원할 때 `st.cache_data.clear()`를 호출해 즉시 최신 데이터를 강제 동기화할 수 있도록 구현.

---

## 5. 출력 테이블 스키마 및 계산 로직 (10-Column Schema)

대시보드 메인 화면의 `st.dataframe()`에 렌더링되는 10개 핵심 컬럼 명세다.

| 순서 | 헤더명 (Column) | 데이터 소스 및 산출 로직 | 포맷 및 예외 처리 |
| --- | --- | --- | --- |
| **1** | `ticker` | `DEFAULT_TICKERS` 및 사용자 입력 심볼 | 대문자 문자열 (예: `NVDA`) |
| **2** | `company` | `yfinance.Ticker(t).info.get('shortName')` | 누락 시 `ticker` 값으로 대체 |
| **3** | `sector` | `yfinance.Ticker(t).info.get('sector')` | 누락 시 `"N/A"` 표기 |
| **4** | `earnings qtr (past)` | Finnhub `/stock/earnings` 최신 확정 분기의 `quarter`, `year` 조합 | `"Q3 2026"` 형식 포맷팅, 누락 시 `"N/A"` |
| **5** | `EPS estimate (past)` | Finnhub `/stock/earnings` 최신 확정 분기의 `estimate` | 소수점 둘째 자리 (예: `$2.03`), 누락 시 `"-"` |
| **6** | `EPS actual (past)` | Finnhub `/stock/earnings` 최신 확정 분기의 `actual` | 소수점 둘째 자리 (예: `$2.10`), 누락 시 `"-"` |
| **7** | `earnings (next)` | Finnhub `/calendar/earnings` (향후 120일) 내 차기 예정 `date` | `"YYYY-MM-DD"` 표기, 미정 시 `"-"` |
| **8** | `earnings time (next)` | Finnhub `/calendar/earnings`의 `hour` 필드 매핑 (`bmo` $\rightarrow$ 장전, `amc` $\rightarrow$ 장후) | `"BMO"` / `"AMC"` / `"TBD"` |
| **9** | `EPS estimate (next)` | Finnhub `/calendar/earnings` 차기 예정 `epsEstimate` | 소수점 둘째 자리 (예: `$2.96`), 누락 시 `"-"` |
| **10** | `implied volatility (median)` | `yfinance`에서 최근접 만기 옵션 체인(`options[0]`) 호출 후, 현재 주가(`regularMarketPrice`)에 가장 가까운 ATM 행사가(Strike)의 콜/풋 `impliedVolatility` 중앙값 산출 | 백분율 표기 (예: `48.5%`), 옵션 미존재 시 `None` |



---

## 6. Directory Structure

모든 소스 코드를 루트 레벨에 단일 계층으로 배치하여 경로 참조(`import client_finnhub`, `import client_yahoo`)와 유지보수를 극대화한다.

```text
lab-streamlit-earnings/
├── .gitignore              # .streamlit/secrets.toml, __pycache__, .env 제외
├── .streamlit/
│   └── secrets.toml        # 로컬 테스트용 FINNHUB_API_KEY 보관 (Git 추적 제외)
├── app.py                  # Streamlit UI 진입점, BYOK 입력 제어, 데이터 병합 및 메인 테이블 렌더링
├── client_finnhub.py       # Finnhub API 호출 및 스냅샷 로드 (역할_제공자)
├── client_yahoo.py         # yfinance 메타데이터 및 ATM 옵션 IV 계산 (역할_제공자)
├── default_earnings.json   # API 키 미입력 시 사용하는 기본 실적 스냅샷
├── requirements.txt        # streamlit, pandas, numpy, yfinance, requests
└── README.md               # 프로젝트 소개 및 Streamlit CC 배포 가이드

```

---

## 7. Implementation Plan

1. **Phase 1 — 환경 셋업 및 API 키 발급:**
* GitHub에 `lab-streamlit-earnings` 리포지토리 생성 및 로컬 클론.
* Finnhub 무료 API Key 발급 후 `.streamlit/secrets.toml`에 저장.


2. **Phase 2 — 데이터 클라이언트 및 캐싱 모듈 구현:**
* 루트 경로에 `client_finnhub.py`와 `client_yahoo.py` 작성 (10개 기본 티커 기준 API 응답 속도 및 예외 처리 검증).
* 각 함수에 `@st.cache_data` TTL 데코레이터 적용 및 rate-limit 방어 로직 테스트.


3. **Phase 3 — Streamlit UI 및 8개 헤더 테이블 완성:**
* `app.py`에서 두 클라이언트의 데이터를 병합 후 `st.dataframe()`으로 정렬·검색·CSV 다운로드 지원 테이블 구현.


* 사이드바에 티커 커스터마이징 입력창 및 수동 캐시 초기화 버튼 추가.


4. **Phase 4 — GitHub 푸시 및 Streamlit CC 배포:**
* `requirements.txt` 정리 후 GitHub `main` 브랜치에 푸시.
* **Streamlit Community Cloud**에서 해당 리포지토리 연결, Advanced Settings의 Secrets에 `FINNHUB_API_KEY` 등록 후 최종 배포 완료.
