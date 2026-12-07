"""Finnhub API client with local snapshot fallback for BYOK mode."""

from datetime import date, timedelta
import json
from pathlib import Path

import requests
import streamlit as st

FINNHUB_CALENDAR_URL = "https://finnhub.io/api/v1/calendar/earnings"
FINNHUB_EARNINGS_URL = "https://finnhub.io/api/v1/stock/earnings"
HOUR_MAP = {"bmo": "BMO", "amc": "AMC"}
SNAPSHOT_PATH = Path(__file__).resolve().parent / "default_earnings.json"


def _default_row() -> dict[str, str]:
    """Return placeholder values when earnings data is unavailable."""
    return {
        "earnings qtr (past)": "N/A",
        "EPS estimate (past)": "-",
        "EPS actual (past)": "-",
        "earnings (next)": "-",
        "earnings time (next)": "TBD",
        "EPS estimate (next)": "-",
    }


def load_default_snapshot() -> tuple[str, dict[str, dict[str, str]]]:
    """Load pre-fetched earnings snapshot and its date."""
    try:
        payload = json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))
        return str(payload.get("snapshot_date") or "unknown"), dict(payload.get("tickers") or {})
    except Exception:
        return "unknown", {}


def _select_past_event(events: list[dict]) -> dict | None:
    """Pick the most recent reported quarter from /stock/earnings."""
    if not events:
        return None
    for event in events:
        if event.get("actual") is not None:
            return event
    return events[0]


def _select_next_event(events: list[dict], today_str: str) -> dict | None:
    """Pick the nearest upcoming event on or after today."""
    upcoming = sorted(
        (e for e in events if (e.get("date") or "") >= today_str),
        key=lambda e: e.get("date") or "",
    )
    return upcoming[0] if upcoming else None


def _format_fiscal_quarter(quarter: object, year: object) -> str:
    """Format quarter and year into 'Q3 2026'."""
    if quarter is None or year is None:
        return "N/A"
    try:
        return f"Q{int(quarter)} {int(year)}"
    except (TypeError, ValueError):
        return "N/A"


def _format_eps(value: object, missing_text: str = "-") -> str:
    """Format an EPS float as '$1.25' or return missing_text when None."""
    if value is None:
        return missing_text
    try:
        return f"${float(value):.2f}"
    except (TypeError, ValueError):
        return missing_text


def _raise_for_auth(resp: requests.Response) -> None:
    """Surface clear error on invalid Finnhub API key."""
    if resp.status_code in (401, 403):
        raise ValueError("Finnhub API key가 유효하지 않습니다. 입력한 키를 확인해 주세요.")
    resp.raise_for_status()


def _fetch_past_fields(session: requests.Session, ticker: str, api_key: str) -> dict[str, str]:
    """Fetch latest reported quarter and EPS estimate/actual."""
    default_past = {
        "earnings qtr (past)": "N/A",
        "EPS estimate (past)": "-",
        "EPS actual (past)": "-",
    }
    try:
        resp = session.get(
            FINNHUB_EARNINGS_URL,
            params={"symbol": ticker, "token": api_key},
            timeout=10,
        )
        _raise_for_auth(resp)
        data = resp.json()
        target = _select_past_event(data if isinstance(data, list) else [])
        if not target:
            return default_past
        return {
            "earnings qtr (past)": _format_fiscal_quarter(target.get("quarter"), target.get("year")),
            "EPS estimate (past)": _format_eps(target.get("estimate")),
            "EPS actual (past)": _format_eps(target.get("actual")),
        }
    except ValueError:
        raise
    except Exception:
        return default_past


def _fetch_next_fields(
    session: requests.Session,
    ticker: str,
    api_key: str,
    today_str: str,
    date_to: str,
) -> dict[str, str]:
    """Fetch nearest upcoming earnings date, time, and EPS estimate."""
    default_next = {
        "earnings (next)": "-",
        "earnings time (next)": "TBD",
        "EPS estimate (next)": "-",
    }
    try:
        resp = session.get(
            FINNHUB_CALENDAR_URL,
            params={
                "from": today_str,
                "to": date_to,
                "symbol": ticker,
                "token": api_key,
            },
            timeout=10,
        )
        _raise_for_auth(resp)
        events = resp.json().get("earningsCalendar") or []
        target = _select_next_event(events, today_str)
        if not target:
            return default_next
        hour_raw = str(target.get("hour") or "").strip().lower()
        return {
            "earnings (next)": target.get("date") or "-",
            "earnings time (next)": HOUR_MAP.get(hour_raw, "TBD"),
            "EPS estimate (next)": _format_eps(target.get("epsEstimate")),
        }
    except ValueError:
        raise
    except Exception:
        return default_next


@st.cache_data(ttl=3600 * 6, show_spinner=False)
def fetch_earnings_calendar(tickers: list[str], api_key: str = "") -> dict[str, dict[str, str]]:
    """Return live Finnhub earnings when api_key is given, else snapshot data."""
    clean_key = api_key.strip()
    if not clean_key:
        _, snapshot = load_default_snapshot()
        return {
            raw_ticker.strip().upper(): snapshot.get(raw_ticker.strip().upper(), _default_row())
            for raw_ticker in tickers
        }

    today = date.today()
    today_str = today.isoformat()
    date_to = (today + timedelta(days=120)).isoformat()

    results: dict[str, dict[str, str]] = {}
    session = requests.Session()

    for raw_ticker in tickers:
        ticker = raw_ticker.strip().upper()
        past_fields = _fetch_past_fields(session, ticker, clean_key)
        next_fields = _fetch_next_fields(session, ticker, clean_key, today_str, date_to)
        results[ticker] = {**past_fields, **next_fields}

    return results
