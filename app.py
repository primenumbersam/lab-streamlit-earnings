"""Streamlit dashboard for tracking quarterly earnings and ATM implied volatility."""

import pandas as pd
import streamlit as st

from client_finnhub import fetch_earnings_calendar, load_default_snapshot
from client_yahoo import fetch_company_metadata, fetch_implied_volatility

DEFAULT_TICKERS = [
    "AAPL", "PLTR", "META", "GOOGL", "AMZN",
    "MSFT", "NVDA", "AMD", "MU", "NET",
]
MAX_TICKERS = 19

COLUMNS = [
    "ticker",
    "company",
    "sector",
    "earnings qtr (past)",
    "EPS estimate (past)",
    "EPS actual (past)",
    "earnings (next)",
    "earnings time (next)",
    "EPS estimate (next)",
    "implied volatility (median)",
]


def _parse_tickers(raw_text: str) -> tuple[list[str], bool]:
    """Parse comma/newline-separated tickers, deduplicate, and cap below 20."""
    seen: set[str] = set()
    parsed: list[str] = []
    for token in raw_text.replace("\n", ",").split(","):
        symbol = token.strip().upper()
        if symbol and symbol not in seen:
            seen.add(symbol)
            parsed.append(symbol)
    truncated = len(parsed) > MAX_TICKERS
    return parsed[:MAX_TICKERS], truncated


def _build_earnings_table(tickers: list[str], api_key: str = "") -> pd.DataFrame:
    """Merge Finnhub earnings data with Yahoo Finance metadata and ATM IV."""
    earnings_map = fetch_earnings_calendar(tickers, api_key=api_key)
    rows: list[dict[str, object]] = []

    for ticker in tickers:
        meta = fetch_company_metadata(ticker)
        iv = fetch_implied_volatility(ticker)
        earnings = earnings_map.get(ticker, {})

        rows.append(
            {
                "ticker": ticker,
                "company": meta["company"],
                "sector": meta["sector"],
                "earnings qtr (past)": earnings.get("earnings qtr (past)", "N/A"),
                "EPS estimate (past)": earnings.get("EPS estimate (past)", "-"),
                "EPS actual (past)": earnings.get("EPS actual (past)", "-"),
                "earnings (next)": earnings.get("earnings (next)", "-"),
                "earnings time (next)": earnings.get("earnings time (next)", "TBD"),
                "EPS estimate (next)": earnings.get("EPS estimate (next)", "-"),
                "implied volatility (median)": f"{iv * 100:.1f}%" if iv is not None else None,
            }
        )

    return pd.DataFrame(rows, columns=COLUMNS)


def main() -> None:
    st.set_page_config(
        page_title="US Superstar Earnings & IV Tracker",
        layout="wide",
    )
    st.title("US Superstar Earnings & IV Tracker")

    with st.sidebar:
        st.header("Settings")
        api_key = st.text_input(
            "Finnhub API Key (Optional)",
            type="password",
            placeholder="비워두면 기본 스냅샷 사용",
            help="실적 시즌에 최신 데이터를 조회하려면 Finnhub API Key를 입력하세요.",
        )
        raw_tickers = st.text_area(
            "Tickers (comma-separated, max 19)",
            value=", ".join(DEFAULT_TICKERS),
            height=110,
        )
        tickers, truncated = _parse_tickers(raw_tickers)
        if truncated:
            st.warning(f"API 호출 제한 보호를 위해 최대 {MAX_TICKERS}개까지만 조회합니다.")

        if st.button("Refresh Data (Clear Cache)", use_container_width=True):
            st.cache_data.clear()
            st.rerun()

    if api_key.strip():
        st.caption("Mode: Live Finnhub API + Live Yahoo Finance ATM IV")
    else:
        snapshot_date, _ = load_default_snapshot()
        st.caption(f"Mode: Default Earnings Snapshot ({snapshot_date}) + Live Yahoo Finance ATM IV")

    if not tickers:
        st.info("사이드바에 조회할 티커를 1개 이상 입력해 주세요.")
        return

    with st.spinner("실적 및 옵션 데이터를 불러오는 중..."):
        try:
            df = _build_earnings_table(tickers, api_key=api_key)
        except ValueError as exc:
            st.error(str(exc))
            return

    st.dataframe(df, use_container_width=True, hide_index=True)


if __name__ == "__main__":
    main()
