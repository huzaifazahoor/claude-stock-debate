#!/usr/bin/env python3
"""Grade a stock from A+ to F for long-term investors.

Based on the Meyka AI grading algorithm by Huzaifa Zahoor:
8 parts, each scored 0 to 100, mixed by weight, turned into a letter.

This version runs on free yfinance data. Parts that need data yfinance
doesn't have are skipped, and their weight is spread over the rest.
An FMP data source can be added later (see DataSource) to fill them in.

Changes from the original Meyka version:
- Sector and industry: compared with a sector or industry ETF
  (P/E, earnings growth, 1-year return) instead of peer ROE averages.
- Financial growth: 3-year windows, because yfinance has 4 years of statements.
  The 5-year cutoffs are converted to the same yearly pace.
- Index: the stock's return vs its home index over 1, 3, and 5 years,
  instead of the market's own return.
- Forecasts: the analyst mean price target replaces the Prophet forecasts.
- Company rating: skipped. It needs FMP rating scores.

This is a research score, not financial advice.

Usage:
    python grade.py NVDA
    python grade.py SAP.DE --out data/SAP.DE.grade.json
    python grade.py AAPL --benchmark ^NDX
"""
import argparse
import json
import logging
import math
import os
import sys
from datetime import datetime, timezone

try:
    import pandas as pd
    import yfinance as yf
except ImportError:
    sys.exit("Missing packages. Run: pip install yfinance pandas numpy")

logging.getLogger("yfinance").setLevel(logging.CRITICAL)

# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------

WEIGHTS = {
    "sector": 16,
    "industry": 16,
    "key_metrics": 16,
    "analyst_consensus": 14,
    "financial_growth": 12,
    "index_benchmark": 11,
    "price_target": 8,
    "company_rating": 7,
}

LETTERS = [
    (90, "A+"),
    (80, "A"),
    (75, "A-"),
    (70, "B+"),
    (65, "B"),
    (60, "B-"),
    (55, "C+"),
    (50, "C"),
    (45, "C-"),
    (40, "D+"),
    (35, "D"),
    (30, "D-"),
    (0, "F"),
]

SECTOR_ETF = {
    "Technology": "XLK",
    "Financial Services": "XLF",
    "Healthcare": "XLV",
    "Consumer Cyclical": "XLY",
    "Consumer Defensive": "XLP",
    "Energy": "XLE",
    "Industrials": "XLI",
    "Basic Materials": "XLB",
    "Real Estate": "XLRE",
    "Utilities": "XLU",
    "Communication Services": "XLC",
}

INDUSTRY_ETF = {
    "Semiconductors": "SMH",
    "Semiconductor Equipment & Materials": "SMH",
    "Software - Application": "IGV",
    "Software - Infrastructure": "IGV",
    "Internet Content & Information": "FDN",
    "Internet Retail": "FDN",
    "Biotechnology": "IBB",
    "Medical Devices": "IHI",
    "Medical Instruments & Supplies": "IHI",
    "Drug Manufacturers - General": "IHE",
    "Drug Manufacturers - Specialty & Generic": "IHE",
    "Banks - Diversified": "KBE",
    "Banks - Regional": "KRE",
    "Insurance - Diversified": "KIE",
    "Insurance - Property & Casualty": "KIE",
    "Insurance - Life": "KIE",
    "Capital Markets": "IAI",
    "Oil & Gas E&P": "XOP",
    "Oil & Gas Integrated": "XLE",
    "Oil & Gas Equipment & Services": "OIH",
    "Aerospace & Defense": "ITA",
    "Airlines": "JETS",
    "Residential Construction": "ITB",
    "Gold": "GDX",
    "Steel": "SLX",
    "Solar": "TAN",
    "Specialty Retail": "XRT",
    "Apparel Retail": "XRT",
    "Department Stores": "XRT",
    "Auto Manufacturers": "CARZ",
    "Utilities - Regulated Electric": "XLU",
}

# Home index by country. US-listed stocks always use the S&P 500.
COUNTRY_INDEX = {
    "United States": "^GSPC",
    "Germany": "^GDAXI",
    "United Kingdom": "^FTSE",
    "France": "^FCHI",
    "Netherlands": "^AEX",
    "Switzerland": "^SSMI",
    "Spain": "^IBEX",
    "Italy": "FTSEMIB.MI",
    "Japan": "^N225",
    "India": "^NSEI",
    "Hong Kong": "^HSI",
    "China": "000001.SS",
    "South Korea": "^KS11",
    "Taiwan": "^TWII",
    "Australia": "^AXJO",
    "Canada": "^GSPTSE",
    "Brazil": "^BVSP",
}
US_EXCHANGES = {"NMS", "NGM", "NCM", "NYQ", "ASE", "PCX", "BTS", "NAS", "NYS"}


# ---------------------------------------------------------------------------
# Data sources
# ---------------------------------------------------------------------------


class DataSource:
    """Every data source returns the same plain dict, so the grading code
    never cares where the numbers came from.

    To add FMP later: write FMPSource(DataSource) whose load() fills the same
    keys, plus "company_rating_scores" (FMP's 1 to 5 scores). Then the
    company rating part switches on by itself.
    """

    name = "base"

    def load(self, symbol, benchmark=None):
        raise NotImplementedError


class YFinanceSource(DataSource):
    name = "yfinance"

    def load(self, symbol, benchmark=None):
        notes = []
        t = yf.Ticker(symbol)
        info = _try(lambda: t.info, notes, "info") or {}
        hist = _try(lambda: t.history(period="6y", auto_adjust=True), notes, "history")
        close = hist["Close"].dropna() if hist is not None and not hist.empty else None

        d = {
            "symbol": symbol,
            "name": info.get("longName"),
            "currency": info.get("currency"),
            "exchange": info.get("exchange"),
            "country": info.get("country"),
            "sector": info.get("sector"),
            "industry": info.get("industry"),
            "price": info.get("currentPrice")
            or (float(close.iloc[-1]) if close is not None else None),
            "market_cap": info.get("marketCap"),
            "roe": info.get("returnOnEquity"),
            "free_cash_flow": info.get("freeCashflow"),
            "trailing_pe": info.get("trailingPE"),
            "trailing_eps": info.get("trailingEps"),
            "debt_to_equity": (
                (info["debtToEquity"] / 100)
                if info.get("debtToEquity") is not None
                else None
            ),
            "target_mean": info.get("targetMeanPrice"),
            "analyst_counts": None,
            "growth_3y": {},
            "returns": {},
            "price_date": (
                close.index[-1].date().isoformat() if close is not None else None
            ),
            "company_rating_scores": None,  # FMP only
        }

        recs = _try(lambda: t.recommendations, notes, "recommendations")
        if recs is not None and not recs.empty:
            row = recs.iloc[0]
            d["analyst_counts"] = {
                k: int(row.get(k, 0) or 0)
                for k in ("strongBuy", "buy", "hold", "sell", "strongSell")
            }

        inc = _try(lambda: t.income_stmt, notes, "income_stmt")
        cf = _try(lambda: t.cashflow, notes, "cashflow")
        d["growth_3y"] = {
            "revenue": _span_growth(inc, ["Total Revenue", "Operating Revenue"]),
            "net_income": _span_growth(
                inc, ["Net Income", "Net Income Common Stockholders"]
            ),
            "operating_cash_flow": _span_growth(cf, ["Operating Cash Flow"]),
        }

        d["returns"] = _returns(close)

        # Benchmark index
        bench = benchmark or pick_index(d)
        d["benchmark"] = bench
        bh = _try(
            lambda: yf.Ticker(bench).history(period="6y", auto_adjust=True),
            notes,
            "benchmark",
        )
        d["benchmark_returns"] = _returns(
            bh["Close"].dropna() if bh is not None and not bh.empty else None
        )

        # Sector and industry ETFs
        d["sector_etf"] = _try(
            lambda: self._etf(SECTOR_ETF.get(d["sector"]), symbol, notes),
            notes,
            "sector ETF",
        )
        ind = INDUSTRY_ETF.get(d["industry"])
        if ind and d["sector_etf"] and ind == d["sector_etf"]["symbol"]:
            ind = None  # same ETF as sector: don't count it twice
        d["industry_etf"] = _try(
            lambda: self._etf(ind, symbol, notes), notes, "industry ETF"
        )

        d["notes"] = notes
        return d

    def _etf(self, etf, stock_symbol, notes):
        if not etf:
            return None
        e = {"symbol": etf}
        ft = yf.Ticker(etf)
        fd = _try(lambda: ft.funds_data, notes, f"{etf} funds_data")
        eq = (
            _try(lambda: fd.equity_holdings, notes, f"{etf} equity_holdings")
            if fd is not None
            else None
        )
        if eq is not None and not eq.empty:
            col = eq.columns[0]
            e["pe"] = _fund_pe(eq, col)
            g = _row(eq, col, ["3 Year Earnings Growth"])
            e["earnings_growth_3y"] = g
        top = (
            _try(lambda: fd.top_holdings, notes, f"{etf} top_holdings")
            if fd is not None
            else None
        )
        if top is not None and not top.empty and stock_symbol in top.index:
            # columns are "Name" and "Holding Percent" (a fraction)
            row = top.loc[stock_symbol]
            if hasattr(row, "get") and "Holding Percent" in getattr(row, "index", []):
                e["stock_weight_in_etf"] = _num(row["Holding Percent"])
            else:
                nums = [_num(v) for v in getattr(row, "values", [row])]
                nums = [v for v in nums if v is not None]
                e["stock_weight_in_etf"] = nums[0] if nums else None
        h = _try(
            lambda: ft.history(period="2y", auto_adjust=True), notes, f"{etf} history"
        )
        e["returns"] = _returns(
            h["Close"].dropna() if h is not None and not h.empty else None
        )
        return e


SOURCES = {"yfinance": YFinanceSource}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _try(fn, notes, label):
    try:
        return fn()
    except Exception as e:
        notes.append(f"{label}: {str(e)[:120]}")
        return None


def _num(v):
    try:
        f = float(v)
        return None if math.isnan(f) or math.isinf(f) else f
    except (TypeError, ValueError):
        return None


def _row(df, col, names):
    for n in names:
        if n in df.index:
            return _num(df.loc[n, col])
    return None


def _fund_pe(eq, col):
    """Yahoo sometimes stores the fund P/E as earnings yield (E/P).
    A value under 1 can't be a real P/E for a stock fund, so flip it."""
    v = _row(eq, col, ["Price/Earnings"])
    if v is None or v <= 0:
        return None
    return round(1 / v, 2) if v < 1 else v


def _span_growth(df, names):
    """Growth from the oldest to the newest year in the statement, plus the span in years."""
    if df is None or getattr(df, "empty", True):
        return None
    for n in names:
        if n in df.index:
            s = df.loc[n].dropna()
            if len(s) < 2:
                return None
            s = s.sort_index()
            first, last = float(s.iloc[0]), float(s.iloc[-1])
            years = round((s.index[-1] - s.index[0]).days / 365.25)
            if first <= 0 or years < 1:
                return {
                    "growth": None,
                    "years": years,
                    "note": "starting value zero or negative",
                }
            return {"growth": last / first - 1, "years": years}
    return None


def _returns(close):
    if close is None or close.empty:
        return {}
    last_date, last = close.index[-1], float(close.iloc[-1])
    out = {}
    for label, years in (("1y", 1), ("3y", 3), ("5y", 5)):
        past = close[close.index <= last_date - pd.DateOffset(years=years)]
        # need data close to the start date, else the window isn't covered
        if (
            not past.empty
            and (last_date - pd.DateOffset(years=years) - past.index[-1]).days < 10
        ):
            out[label] = (last / float(past.iloc[-1]) - 1) * 100
    return out


def pick_index(d):
    if d.get("currency") == "USD" and d.get("exchange") in US_EXCHANGES:
        return "^GSPC"
    return COUNTRY_INDEX.get(d.get("country"), "^GSPC")


def ramp(value, zero_at, full_at):
    """0 at zero_at, 1 at full_at, straight line between. Works in either direction."""
    if value is None:
        return None
    if zero_at == full_at:
        return 1.0 if value >= full_at else 0.0
    x = (value - zero_at) / (full_at - zero_at)
    return max(0.0, min(1.0, x))


def clamp(x, lo=0.0, hi=100.0):
    return max(lo, min(hi, x))


def letter(score):
    for cut, l in LETTERS:
        if score >= cut:
            return l
    return "F"


# ---------------------------------------------------------------------------
# The 8 parts. Each returns (score or None, details dict).
# None means "no data", and the part is skipped.
# ---------------------------------------------------------------------------


def part_key_metrics(d):
    """Base 40, up to 15 points each for ROE, FCF yield, P/E, debt to equity."""
    det = {}
    checks = 0
    score = 40.0

    roe = d.get("roe")
    if roe is not None:
        r = ramp(roe, 0.0, 0.25)
        score += 15 * r
        checks += 1
        det["roe_pct"] = round(roe * 100, 2)

    fcf, mcap = d.get("free_cash_flow"), d.get("market_cap")
    if fcf is not None and mcap:
        y = fcf / mcap
        score += 15 * ramp(y, 0.0, 0.08)
        checks += 1
        det["fcf_yield_pct"] = round(y * 100, 2)

    pe, eps = d.get("trailing_pe"), d.get("trailing_eps")
    if eps is not None and eps <= 0:
        checks += 1  # losing money: zero points
        det["pe"] = "negative earnings"
    elif pe is not None and pe > 0:
        score += 15 * ramp(pe, 35, 15)
        checks += 1
        det["pe"] = round(pe, 2)

    de = d.get("debt_to_equity")
    if de is not None and de >= 0:
        score += 15 * ramp(de, 2.0, 0.5)
        checks += 1
        det["debt_to_equity"] = round(de, 2)

    if checks == 0:
        return None, {"reason": "no key metrics"}
    # Missing checks count as half points, so a gap isn't a penalty or a bonus
    score += (4 - checks) * 7.5
    det["checks_with_data"] = checks
    return clamp(score), det


def part_analyst(d):
    """Average of ratings: strong buy 1.0, buy 0.75, hold 0.5, sell 0.25, strong sell 0."""
    c = d.get("analyst_counts")
    if not c:
        return None, {"reason": "no analyst coverage"}
    vals = {"strongBuy": 1.0, "buy": 0.75, "hold": 0.5, "sell": 0.25, "strongSell": 0.0}
    n = sum(c.values())
    if n == 0:
        return None, {"reason": "no analyst coverage"}
    avg = sum(vals[k] * c[k] for k in vals) / n
    return round(avg * 100, 2), {"counts": c, "analysts": n}


def part_growth(d):
    """Base 40, up to 20 points each for revenue, net income, and operating cash flow growth.

    Original cutoffs: 5-year revenue +50%, 5-year net income +50%, 3-year OCF +30%.
    yfinance gives about 3 years of change, so the 5-year cutoffs are converted
    to the same yearly pace over the real span: (1.5 ** (1/5)) ** years - 1.
    """
    g = d.get("growth_3y") or {}
    det = {}
    score = 40.0
    checks = 0
    for key, base_cut, base_years in (
        ("revenue", 0.50, 5),
        ("net_income", 0.50, 5),
        ("operating_cash_flow", 0.30, 3),
    ):
        item = g.get(key)
        if not item or item.get("growth") is None:
            continue
        yrs = item["years"]
        cut = (1 + base_cut) ** (yrs / base_years) - 1
        score += 20 * ramp(item["growth"], 0.0, cut)
        checks += 1
        det[key] = {
            "growth_pct": round(item["growth"] * 100, 1),
            "years": yrs,
            "full_points_at_pct": round(cut * 100, 1),
        }
    if checks == 0:
        return None, {"reason": "no statement history"}
    score += (3 - checks) * 10  # missing check gets half points
    return clamp(score), det


def _etf_part(d, key):
    """Base 50. Three checks vs the ETF, each worth -16.7 to +16.7:
    P/E (lower than the ETF is better), earnings growth, and 1-year return.
    """
    e = d.get(key)
    if not e:
        return None, {"reason": "no matching ETF"}
    det = {"etf": e["symbol"]}
    parts = []

    pe, etf_pe, eps = d.get("trailing_pe"), e.get("pe"), d.get("trailing_eps")
    if etf_pe:
        if eps is not None and eps <= 0:
            parts.append(-1.0)
            det["pe"] = "stock has negative earnings"
        elif pe:
            parts.append(max(-1.0, min(1.0, (etf_pe / pe - 1) / 0.5)))
            det["pe"] = {"stock": round(pe, 2), "etf": etf_pe}

    sg = (d.get("growth_3y") or {}).get("net_income") or {}
    eg = e.get("earnings_growth_3y")
    if sg.get("growth") is not None and eg is not None and sg.get("years"):
        stock_yearly = (1 + sg["growth"]) ** (1 / sg["years"]) - 1
        diff = (stock_yearly - eg) * 100  # percentage points per year
        parts.append(max(-1.0, min(1.0, diff / 20)))
        det["earnings_growth"] = {
            "stock_yearly_pct": round(stock_yearly * 100, 1),
            "etf_3y_yearly_pct": round(eg * 100, 1),
        }

    sr, er = d.get("returns", {}).get("1y"), e.get("returns", {}).get("1y")
    if sr is not None and er is not None:
        parts.append(max(-1.0, min(1.0, (sr - er) / 30)))
        det["return_1y_pct"] = {"stock": round(sr, 1), "etf": round(er, 1)}

    if not parts:
        return None, dict(det, reason="no comparable data")
    w = e.get("stock_weight_in_etf")
    if w is not None and w > 0.10:
        det["warning"] = (
            f"Stock is {w * 100:.1f}% of {e['symbol']}, "
            "so it is partly compared with itself."
        )
    # Average of the checks we have, from -1 to +1, mapped to 0 to 100
    score = 50 + 50 * (sum(parts) / len(parts))
    return clamp(score), det


def part_sector(d):
    return _etf_part(d, "sector_etf")


def part_industry(d):
    return _etf_part(d, "industry_etf")


def _log_score(excess):
    """Log curve: gains add less and less, losses cost less than gains earn.
    +100 points over the index or more = 100. -100 or worse = 15."""
    k = 10.0
    top = math.log1p(100 / k)
    if excess >= 0:
        return 50 + 50 * min(1.0, math.log1p(excess / k) / top)
    return 50 - 35 * min(1.0, math.log1p(-excess / k) / top)


def part_index(d):
    """Stock return minus index return over 1, 3, 5 years (weights 50/30/20)."""
    s, b = d.get("returns", {}), d.get("benchmark_returns", {})
    weights = {"1y": 0.5, "3y": 0.3, "5y": 0.2}
    got, det = {}, {"index": d.get("benchmark")}
    for p, w in weights.items():
        if p in s and p in b:
            ex = s[p] - b[p]
            got[p] = (w, _log_score(ex))
            det[p] = {
                "stock_pct": round(s[p], 1),
                "index_pct": round(b[p], 1),
                "excess_pct": round(ex, 1),
            }
    if not got:
        return None, dict(det, reason="no return history")
    tw = sum(w for w, _ in got.values())
    return round(sum(w * sc for w, sc in got.values()) / tw, 2), det


def part_price_target(d):
    """Analyst mean target vs price, scored with the original forecast buckets."""
    t, p = d.get("target_mean"), d.get("price")
    if not t or not p:
        return None, {"reason": "no price target"}
    up = (t / p - 1) * 100
    if up > 50:
        s = 100
    elif up > 20:
        s = 80
    elif up > 10:
        s = 65
    elif up > 0.5:
        s = 55
    elif up >= -0.5:
        s = 50
    elif up >= -10:
        s = 45
    elif up >= -20:
        s = 35
    else:
        s = 20
    return s, {"target_mean": t, "price": p, "upside_pct": round(up, 1)}


def part_company_rating(d):
    """FMP 1 to 5 scores mapped to 0 to 100. Needs an FMP source."""
    scores = d.get("company_rating_scores")
    if not scores:
        return None, {"reason": "needs FMP data (not in yfinance)"}
    vals = [v for v in scores.values() if v is not None]
    if not vals:
        return None, {"reason": "no rating scores"}
    return round((sum(vals) / len(vals) - 1) / 4 * 100, 2), {"scores": scores}


PARTS = {
    "sector": part_sector,
    "industry": part_industry,
    "key_metrics": part_key_metrics,
    "analyst_consensus": part_analyst,
    "financial_growth": part_growth,
    "index_benchmark": part_index,
    "price_target": part_price_target,
    "company_rating": part_company_rating,
}


# ---------------------------------------------------------------------------
# Put it together
# ---------------------------------------------------------------------------


def grade(d):
    results, skipped = {}, {}
    for name, fn in PARTS.items():
        try:
            score, det = fn(d)
        except Exception as e:  # never crash on one bad part
            score, det = None, {"reason": f"error: {str(e)[:120]}"}
        if score is None:
            skipped[name] = det.get("reason", "no data")
        else:
            results[name] = {"score": round(score, 1), "details": det}

    used = sum(WEIGHTS[n] for n in results)
    if used == 0:
        return {"error": "Not enough data to grade this stock."}
    total = 0.0
    for n, r in results.items():
        w = WEIGHTS[n] / used
        r["weight_pct"] = round(w * 100, 1)
        total += w * r["score"]

    total = round(total, 1)
    return {
        "score": total,
        "grade": letter(total),
        "parts": results,
        "skipped": skipped,
        "weight_covered_pct": used,
        "confidence_note": (
            "Full data."
            if used == 100
            else f"Grade uses {used}% of the original weights. "
            "Skipped parts were spread over the rest."
        ),
    }


def main():
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument("ticker")
    p.add_argument("--source", default="yfinance", choices=sorted(SOURCES))
    p.add_argument("--benchmark", help="override the home index, e.g. ^NDX")
    p.add_argument("--out", help="save JSON to this path")
    args = p.parse_args()

    sym = args.ticker.upper()
    data = SOURCES[args.source]().load(sym, args.benchmark)
    result = grade(data)
    out = {
        "ticker": sym,
        "name": data.get("name"),
        "graded_at_utc": datetime.now(timezone.utc).isoformat(),
        "price_date": data.get("price_date"),
        "source": args.source,
        "sector": data.get("sector"),
        "industry": data.get("industry"),
        **result,
        "data_notes": data.get("notes", []),
        "method": "Meyka AI grading algorithm by Huzaifa Zahoor, adapted for yfinance. "
        "A research score for long-term investors, not financial advice.",
    }
    text = json.dumps(out, indent=2, ensure_ascii=False, default=str)
    if args.out:
        os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(text)
        print(f"{sym}: {out.get('grade')} ({out.get('score')}). Saved to {args.out}")
    else:
        print(text)


if __name__ == "__main__":
    main()
