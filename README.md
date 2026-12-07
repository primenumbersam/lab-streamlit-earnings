# US Superstar Earnings & IV Tracker

주요 관심 종목의 직전 확정 분기 실적, 차기 예정 실적 컨센서스, 최근접 만기 옵션의 ATM 내재변동성(Implied Volatility)을 단일 테이블로 추적하는 Streamlit 대시보드.

## Tech Stack

- Python 3.10+, Streamlit
- `pandas`, `numpy`, `requests`, `yfinance`
- Finnhub Stock API (`/stock/earnings`, `/calendar/earnings`) — BYOK(Bring Your Own Key) 또는 `default_earnings.json` 스냅샷 사용
- Yahoo Finance (`yfinance` 메타데이터 및 옵션 체인, API 키 불필요)

## Local Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

앱 실행 후 사이드바의 `Finnhub API Key (Optional)`을 비워두면 `default_earnings.json` 스냅샷을 표시하고, 키를 입력하면 Finnhub에서 실시간 데이터를 조회한다. 옵션 IV와 기업 정보는 키 없이도 항상 실시간(`yfinance`)으로 갱신된다.

## Streamlit Community Cloud 배포

1. GitHub 리포지토리에 코드를 푸시한다 (`.streamlit/secrets.toml`, `.env`, `.venv/` 제외).
2. Streamlit Community Cloud에서 해당 리포지토리와 `app.py`를 연결한다.
3. 별도 App Secrets 등록 없이 바로 배포 가능하며, 실적 시즌에 사이드바에서 본인의 Finnhub API Key를 입력해 최신화한다.
