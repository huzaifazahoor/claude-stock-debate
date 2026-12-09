#!/usr/bin/env python3
"""Pull everything yfinance has on one ticker and save it as JSON.

The Researcher agent reads this file to build the fact sheet.
Every section is wrapped so one missing piece never breaks the run.
Missing pieces are listed under "warnings".

Usage:
    python fetch_data.py NVDA
    python fetch_data.py AAPL.DE --out data/AAPL.DE.json --benchmark ^GDAXI
"""
import argparse
import json
import math
import os
import sys
from datetime import datetime, timezone

try:
    import numpy as np
    import pandas as pd
    import yfinance as yf
except ImportError:
    sys.exit("Missing packages. Run: pip install yfinance pandas numpy")

WARNINGS = []

INFO_KEYS = [
    "longName",
    "symbol",
    "exchange",
    "fullExchangeName",
    "currency",
    "quoteType",
    "sector",
    "industry",
    "country",
    "fullTimeEmployees",
    "website",
    "longBusinessSummary",
    "marketCap",
    "enterpriseValue",
    "currentPrice",
    "previousClose",
    "fiftyTwoWeekHigh",
    "fiftyTwoWeekLow",
    "beta",
    "trailingPE",
    "forwardPE",
    "pegRatio",
    "trailingPegRatio",
    "priceToSalesTrailing12Months",
    "priceToBook",
    "enterpriseToEbitda",
    "enterpriseToRevenue",
    "trailingEps",
    "forwardEps",
    "dividendYield",
    "payoutRatio",
    "revenueGrowth",
    "earningsGrowth",
    "earningsQuarterlyGrowth",
    "grossMargins",
    "operatingMargins",
    "profitMargins",
    "ebitdaMargins",
    "returnOnEquity",
    "returnOnAssets",
    "totalCash",
    "totalDebt",
    "debtToEquity",
    "currentRatio",
    "freeCashflow",
    "operatingCashflow",
    "totalRevenue",
    "sharesOutstanding",
    "floatShares",
    "heldPercentInsiders",
    "heldPercentInstitutions",
    "shortPercentOfFloat",
    "shortRatio",
    "recommendationKey",
    "recommendationMean",
    "numberOfAnalystOpinions",
    "targetLowPrice",
    "targetMeanPrice",
    "targetMedianPrice",
    "targetHighPrice",
    "firstTradeDateMilliseconds",
    "firstTradeDateEpochUtc",
]


def clean(v):
    """Turn numpy, pandas, and NaN values into plain JSON values."""
    if v is None:
        return None
    if isinstance(v, (bool, np.bool_)):
        return bool(v)
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.floating, float)):
        f = float(v)
        return None if math.isnan(f) or math.isinf(f) else round(f, 6)
    if isinstance(v, (pd.Timestamp, datetime)):
        return v.isoformat()
    if isinstance(v, dict):
        return {str(k): clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [clean(x) for x in v]
    if hasattr(v, "isoformat"):
        return v.isoformat()
    return v


def safe(name, fn):
    try:
        return fn()
    except Exception as e:
        WARNINGS.append(f"{name}: {str(e)[:150]}")
        return None


def pct(a, b):
    if a is None or b is None or b == 0:
        return None
    return round((a / b - 1) * 100, 2)


# ---------- technicals ----------


def rsi(close, n=14):
    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    rs = gain / loss
    return 100 - 100 / (1 + rs)


def technicals(hist):
    close = hist["Close"].dropna()
    if close.empty:
        return None
    last = float(close.iloc[-1])
    last_date = close.index[-1]
    year = close[close.index >= last_date - pd.Timedelta(days=365)]

    def ret(days):
        past = close[close.index <= last_date - pd.Timedelta(days=days)]
        return pct(last, float(past.iloc[-1])) if not past.empty else None

    ytd_start = close[close.index.year == last_date.year]
    sma50 = close.rolling(50).mean().iloc[-1] if len(close) >= 50 else None
    sma200 = close.rolling(200).mean().iloc[-1] if len(close) >= 200 else None

    ema12 = close.ewm(span=12, adjust=False).mean()
    ema26 = close.ewm(span=26, adjust=False).mean()
    macd = ema12 - ema26
    signal = macd.ewm(span=9, adjust=False).mean()

    daily = close.pct_change().dropna()
    vol_1y = (
        float(daily[-252:].std() * math.sqrt(252) * 100) if len(daily) > 20 else None
    )
    drawdown = (year / year.cummax() - 1).min() * 100 if not year.empty else None

    volume = hist["Volume"].dropna() if "Volume" in hist else pd.Series(dtype=float)

    return clean(
        {
            "last_close": last,
            "last_date": last_date,
            "high_1y": float(year.max()),
            "low_1y": float(year.min()),
            "pct_below_1y_high": pct(last, float(year.max())),
            "return_1m_pct": ret(30),
            "return_3m_pct": ret(91),
            "return_6m_pct": ret(182),
            "return_1y_pct": ret(365),
            "return_ytd_pct": (
                pct(last, float(ytd_start.iloc[0])) if not ytd_start.empty else None
            ),
            "sma50": sma50,
            "sma200": sma200,
            "above_sma50": last > sma50 if sma50 is not None else None,
            "above_sma200": last > sma200 if sma200 is not None else None,
            "rsi14": float(rsi(close).iloc[-1]) if len(close) > 15 else None,
            "macd": float(macd.iloc[-1]),
            "macd_signal": float(signal.iloc[-1]),
            "macd_above_signal": bool(macd.iloc[-1] > signal.iloc[-1]),
            "volatility_1y_pct": vol_1y,
            "max_drawdown_1y_pct": drawdown,
            "avg_volume_20d": float(volume[-20:].mean()) if len(volume) >= 20 else None,
            "avg_volume_90d": float(volume[-90:].mean()) if len(volume) >= 90 else None,
            "trading_days_of_history": int(len(close)),
        }
    )


# ---------- statements ----------


def pick(df, names):
    for n in names:
        if df is not None and n in df.index:
            return df.loc[n]
    return None


def statement_rows(df, rows, limit):
    """Return {row: {date: value}} for the rows that exist."""
    if df is None or getattr(df, "empty", True):
        return None
    df = df.iloc[:, :limit]
    out = {}
    for label, names in rows.items():
        s = pick(df, names)
        if s is not None:
            out[label] = {
                str(getattr(k, "date", lambda: k)()): clean(v) for k, v in s.items()
            }
    return out or None


def growth(series_dict):
    """Year over year growth from newest to oldest values."""
    if not series_dict:
        return None
    items = sorted(series_dict.items(), reverse=True)
    out = {}
    for (d1, v1), (_, v0) in zip(items, items[1:]):
        out[d1] = (
            pct(v1, v0) if v1 is not None and v0 not in (None, 0) and v0 > 0 else None
        )
    return out


INCOME_ROWS = {
    "revenue": ["Total Revenue", "Operating Revenue"],
    "gross_profit": ["Gross Profit"],
    "operating_income": ["Operating Income", "EBIT"],
    "net_income": ["Net Income", "Net Income Common Stockholders"],
    "diluted_eps": ["Diluted EPS", "Basic EPS"],
}
CASH_ROWS = {
    "operating_cash_flow": ["Operating Cash Flow"],
    "capex": ["Capital Expenditure"],
    "free_cash_flow": ["Free Cash Flow"],
    "buybacks": ["Repurchase Of Capital Stock"],
    "dividends_paid": ["Cash Dividends Paid", "Common Stock Dividend Paid"],
}
BALANCE_ROWS = {
    "cash": [
        "Cash And Cash Equivalents",
        "Cash Cash Equivalents And Short Term Investments",
    ],
    "total_debt": ["Total Debt"],
    "equity": ["Stockholders Equity", "Common Stock Equity"],
    "total_assets": ["Total Assets"],
}


def df_records(df, limit, cols=None):
    if df is None or getattr(df, "empty", True):
        return None
    d = df.head(limit).reset_index()
    if cols:
        d = d[[c for c in d.columns if c in cols or c == d.columns[0]]]
    return [clean(r) for r in d.to_dict(orient="records")]


def news_items(t, limit=15):
    raw = t.news or []
    out = []
    for n in raw[:limit]:
        c = n.get("content", n)
        out.append(
            clean(
                {
                    "title": c.get("title"),
                    "publisher": (c.get("provider") or {}).get("displayName")
                    or c.get("publisher"),
                    "date": c.get("pubDate") or c.get("providerPublishTime"),
                    "url": (c.get("canonicalUrl") or {}).get("url") or c.get("link"),
                }
            )
        )
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("ticker")
    p.add_argument("--out", help="save JSON to this path")
    p.add_argument(
        "--benchmark", default="^GSPC", help="index to compare with (default S&P 500)"
    )
    args = p.parse_args()
    sym = args.ticker.upper()
    t = yf.Ticker(sym)

    info = safe("info", lambda: t.info) or {}
    hist = safe("history", lambda: t.history(period="2y", auto_adjust=True))
    if hist is None or hist.empty:
        WARNINGS.append(
            "No price history. Check the ticker, or the stock may be new or delisted."
        )

    tech = (
        safe("technicals", lambda: technicals(hist))
        if hist is not None and not hist.empty
        else None
    )

    bench = safe(
        "benchmark", lambda: technicals(yf.Ticker(args.benchmark).history(period="2y"))
    )
    vs_bench = None
    if (
        tech
        and bench
        and tech.get("return_1y_pct") is not None
        and bench.get("return_1y_pct") is not None
    ):
        vs_bench = round(tech["return_1y_pct"] - bench["return_1y_pct"], 2)

    income = safe("income_stmt", lambda: statement_rows(t.income_stmt, INCOME_ROWS, 4))
    q_income = safe(
        "quarterly_income_stmt",
        lambda: statement_rows(t.quarterly_income_stmt, INCOME_ROWS, 5),
    )
    cash = safe("cashflow", lambda: statement_rows(t.cashflow, CASH_ROWS, 4))
    balance = safe(
        "balance_sheet",
        lambda: statement_rows(t.quarterly_balance_sheet, BALANCE_ROWS, 2),
    )

    days = tech.get("trading_days_of_history") if tech else 0
    new_listing = bool(days) and days < 250

    data = {
        "ticker": sym,
        "fetched_at_utc": datetime.now(timezone.utc).isoformat(),
        "source": "yfinance (Yahoo Finance, unofficial, prices may be delayed)",
        "new_listing": new_listing,
        "info": clean({k: info.get(k) for k in INFO_KEYS if info.get(k) is not None}),
        "technicals": tech,
        "benchmark": {
            "symbol": args.benchmark,
            "return_1y_pct": bench.get("return_1y_pct") if bench else None,
            "stock_minus_benchmark_1y_pct": vs_bench,
        },
        "annual_income": income,
        "annual_growth_pct": {
            "revenue": growth(income.get("revenue")) if income else None,
            "diluted_eps": growth(income.get("diluted_eps")) if income else None,
        },
        "quarterly_income": q_income,
        "annual_cashflow": cash,
        "latest_balance_sheet": balance,
        "analyst_price_targets": safe(
            "analyst_price_targets", lambda: clean(t.analyst_price_targets)
        ),
        "recommendations": safe(
            "recommendations", lambda: df_records(t.recommendations, 4)
        ),
        "upgrades_downgrades": safe(
            "upgrades_downgrades",
            lambda: df_records(
                (
                    t.upgrades_downgrades.sort_index(ascending=False)
                    if t.upgrades_downgrades is not None
                    else None
                ),
                15,
            ),
        ),
        "earnings_history": safe(
            "earnings_history", lambda: df_records(t.earnings_history, 8)
        ),
        "calendar": safe("calendar", lambda: clean(t.calendar)),
        "insider_transactions": safe(
            "insider_transactions",
            lambda: df_records(
                t.insider_transactions,
                15,
                cols=[
                    "Start Date",
                    "Insider",
                    "Position",
                    "Transaction",
                    "Text",
                    "Shares",
                    "Value",
                ],
            ),
        ),
        "institutional_holders": safe(
            "institutional_holders", lambda: df_records(t.institutional_holders, 8)
        ),
        "news": safe("news", lambda: news_items(t)),
    }

    if new_listing:
        WARNINGS.append(
            f"Only {days} trading days of history. Use new listing mode from utils/sources.md."
        )
    if not info:
        WARNINGS.append(
            "No company info returned. yfinance may be rate limited. Wait a minute and retry, or use web search."
        )
    data["warnings"] = WARNINGS

    text = json.dumps(data, indent=2, ensure_ascii=False, default=str)
    if args.out:
        os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(text)
        print(f"Saved to {args.out}. Warnings: {len(WARNINGS)}")
        for w in WARNINGS:
            print(" -", w)
    else:
        print(text)


if __name__ == "__main__":
    main()
