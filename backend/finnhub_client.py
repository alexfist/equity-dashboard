"""Finnhub client: recent company news and current quotes."""

import os
import time
from datetime import date, timedelta
from typing import Optional

import httpx

FINNHUB_BASE_URL = "https://finnhub.io/api/v1/company-news"
FINNHUB_QUOTE_URL = "https://finnhub.io/api/v1/quote"

_QUOTE_TTL_SECONDS = 120
_quote_cache: dict[str, tuple[float, Optional[float]]] = {}


def get_quote(ticker: str) -> Optional[float]:
    """Latest price from Finnhub, or None if unavailable. Cached briefly
    (failures too) to stay within the free tier's rate limit."""
    api_key = os.environ.get("FINNHUB_KEY")
    if not api_key:
        return None

    cached = _quote_cache.get(ticker)
    if cached and time.time() - cached[0] < _QUOTE_TTL_SECONDS:
        return cached[1]

    price = None
    try:
        resp = httpx.get(
            FINNHUB_QUOTE_URL,
            params={"symbol": ticker},
            headers={"X-Finnhub-Token": api_key},
            timeout=5,
        )
        resp.raise_for_status()
        # Finnhub returns c == 0 for symbols it has no quote for.
        price = float(resp.json().get("c") or 0) or None
    except (httpx.HTTPError, ValueError, TypeError, AttributeError):
        pass

    _quote_cache[ticker] = (time.time(), price)
    return price


def get_company_news(ticker: str, limit: int = 10) -> list[dict]:
    """Return the `limit` most recent news articles for a ticker.

    Returns an empty list (never raises) on a missing/invalid API key,
    a non-200 response, or any network error.
    """
    api_key = os.environ.get("FINNHUB_KEY")
    if not api_key or api_key == "your_key_here":
        return []

    today = date.today()
    thirty_days_ago = today - timedelta(days=30)

    params = {
        "symbol": ticker.upper(),
        "from": thirty_days_ago.isoformat(),
        "to": today.isoformat(),
        "token": api_key,
    }

    try:
        resp = httpx.get(FINNHUB_BASE_URL, params=params, timeout=10)
        if resp.status_code != 200:
            return []
        raw = resp.json()
    except (httpx.HTTPError, httpx.TimeoutException, ValueError):
        return []

    if not isinstance(raw, list):
        return []

    articles = []
    for item in raw[:limit]:
        articles.append(
            {
                "headline": item.get("headline", ""),
                "summary": item.get("summary", ""),
                "source": item.get("source", ""),
                "url": item.get("url", ""),
                "datetime": item.get("datetime"),
            }
        )
    return articles
