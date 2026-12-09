#!/usr/bin/env python3
"""List real ticker candidates for what the user typed.

This script does NOT pick the ticker. It only lists real listings so the
Researcher agent can choose, or ask the user when more than one fits.

Usage:
    python resolve_ticker.py "apple"
    python resolve_ticker.py AAPL --max 10
"""
import argparse
import json
import logging
import sys

try:
    import yfinance as yf
except ImportError:
    sys.exit("Missing package. Run: pip install yfinance")

logging.getLogger("yfinance").setLevel(logging.CRITICAL)
SKIP_TYPES = {"FUTURE", "OPTION", "CURRENCY", "INDEX"}


def search(query, max_results):
    """Use Yahoo search to find matching listings."""
    try:
        quotes = yf.Search(query, max_results=max_results, news_count=0).quotes
    except Exception as e:  # network error, old yfinance, etc.
        return [], f"search failed: {e}"
    out = []
    for q in quotes:
        if (q.get("quoteType") or "").upper() in SKIP_TYPES:
            continue
        out.append(
            {
                "symbol": q.get("symbol"),
                "name": q.get("longname") or q.get("shortname"),
                "exchange": q.get("exchDisp") or q.get("exchange"),
                "type": q.get("typeDisp") or q.get("quoteType"),
                "sector": q.get("sectorDisp") or q.get("sector"),
            }
        )
    return out, None


def add_currency(cands, limit=8):
    """Look up the trading currency for the top candidates."""
    for c in cands[:limit]:
        try:
            c["currency"] = yf.Ticker(c["symbol"]).fast_info.get("currency")
        except Exception:
            c["currency"] = None
    return cands


def exact_check(symbol):
    """If the user typed a symbol, check it exists on its own."""
    try:
        fi = yf.Ticker(symbol).fast_info
        price = fi.get("lastPrice")
        if price:
            return {
                "symbol": symbol.upper(),
                "currency": fi.get("currency"),
                "exchange": fi.get("exchange"),
                "last_price": price,
            }
    except Exception:
        pass
    return None


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("query", nargs="+", help="company name or ticker")
    p.add_argument("--max", type=int, default=8)
    args = p.parse_args()
    query = " ".join(args.query).strip()

    cands, err = search(query, args.max)
    cands = add_currency(cands)

    result = {"query": query, "candidates": cands}
    if err:
        result["error"] = err

    # If the query looks like a ticker, confirm it directly too.
    if len(query) <= 12 and " " not in query:
        result["exact_symbol_check"] = exact_check(query)

    equities = [
        c for c in cands if (c.get("type") or "").lower() in ("equity", "stock")
    ]
    if not cands:
        result["note"] = (
            "No matches. Ask the user to check the name, or confirm with web search."
        )
    elif len(equities) > 1:
        result["note"] = (
            "More than one stock listing found. If the user did not say which "
            "exchange or currency, ask them before going on."
        )
    else:
        result["note"] = "Check the top match fits what the user meant before using it."

    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
