"""Yahoo Finance client for company metadata and ATM implied volatility."""

import numpy as np
import pandas as pd
import streamlit as st
import yfinance as yf


@st.cache_data(ttl=86400 * 7, show_spinner=False)
def fetch_company_metadata(ticker: str) -> dict[str, str]:
    """Fetch company shortName and sector from Yahoo Finance."""
    symbol = ticker.strip().upper()
    try:
        info = yf.Ticker(symbol).info or {}
        return {
            "company": info.get("shortName") or symbol,
            "sector": info.get("sector") or "N/A",
        }
    except Exception:
        return {"company": symbol, "sector": "N/A"}


def _atm_iv_from_side(df: pd.DataFrame, spot: float) -> float | None:
    """Return impliedVolatility at the strike closest to spot price."""
    if df is None or df.empty:
        return None
    valid = df.dropna(subset=["strike", "impliedVolatility"])
    if valid.empty:
        return None
    idx = (valid["strike"] - spot).abs().idxmin()
    iv = float(valid.loc[idx, "impliedVolatility"])
    return iv if iv > 0 else None


@st.cache_data(ttl=1800, show_spinner=False)
def fetch_implied_volatility(ticker: str) -> float | None:
    """Compute median ATM call/put implied volatility for the nearest expiry."""
    symbol = ticker.strip().upper()
    try:
        tk = yf.Ticker(symbol)
        expiries = tk.options
        if not expiries:
            return None

        spot = (tk.info or {}).get("regularMarketPrice")
        if spot is None:
            spot = tk.fast_info.get("lastPrice")
        if spot is None:
            return None

        chain = tk.option_chain(expiries[0])
        ivs = [
            iv
            for side in (chain.calls, chain.puts)
            if (iv := _atm_iv_from_side(side, float(spot))) is not None
        ]
        if not ivs:
            return None
        return float(np.median(ivs))
    except Exception:
        return None
