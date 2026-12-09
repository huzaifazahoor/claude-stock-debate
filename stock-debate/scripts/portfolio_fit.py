#!/usr/bin/env python3
"""Check how a stock fits the user's portfolio.

Weights can be percents or dollar values. They get scaled to 100%.
CASH is treated as cash. Everything else is looked up for sector.

Usage:
    python portfolio_fit.py --target NVDA --holdings "AAPL:20,MSFT:15,SMH:10,CASH:55"
    python portfolio_fit.py --target NVDA --holdings "AAPL:5000,NVDA:2000,CASH:3000" --add 5
      (--add 5 means: what if they put 5% of the portfolio into the target)
"""
import argparse
import json
import sys

try:
    import yfinance as yf
except ImportError:
    sys.exit("Missing package. Run: pip install yfinance")

# Big ETFs where the target may already be a top holding.
ETF_HINT = (
    "Check the ETF's top holdings with web search. The target may already be inside it."
)
CONCENTRATION_STOCK = 20.0
CONCENTRATION_SECTOR = 35.0


def parse(holdings):
    out = {}
    for part in holdings.split(","):
        if not part.strip():
            continue
        sym, _, val = part.partition(":")
        out[sym.strip().upper()] = out.get(sym.strip().upper(), 0) + float(val)
    total = sum(out.values())
    if total <= 0:
        sys.exit("Holdings add up to zero.")
    return {k: v / total * 100 for k, v in out.items()}


def lookup(sym):
    if sym == "CASH":
        return {"sector": "Cash", "type": "CASH"}
    try:
        info = yf.Ticker(sym).info
        return {
            "sector": info.get("sector") or info.get("category") or "Unknown",
            "type": info.get("quoteType", "Unknown"),
        }
    except Exception:
        return {"sector": "Unknown", "type": "Unknown"}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--target", required=True)
    p.add_argument("--holdings", required=True)
    p.add_argument(
        "--add",
        type=float,
        default=None,
        help="test adding this %% of the portfolio to the target",
    )
    args = p.parse_args()

    target = args.target.upper()
    weights = parse(args.holdings)
    meta = {s: lookup(s) for s in set(weights) | {target}}
    target_sector = meta[target]["sector"]

    def summary(w):
        sectors = {}
        for s, x in w.items():
            sec = meta[s]["sector"]
            sectors[sec] = sectors.get(sec, 0) + x
        flags = []
        for s, x in w.items():
            if s != "CASH" and x > CONCENTRATION_STOCK:
                flags.append(
                    f"{s} is {x:.1f}% of the portfolio (over {CONCENTRATION_STOCK:.0f}%)."
                )
        for sec, x in sectors.items():
            if sec not in ("Cash", "Unknown") and x > CONCENTRATION_SECTOR:
                flags.append(
                    f"{sec} sector is {x:.1f}% of the portfolio (over {CONCENTRATION_SECTOR:.0f}%)."
                )
        return {
            "weights_pct": {
                k: round(v, 2) for k, v in sorted(w.items(), key=lambda i: -i[1])
            },
            "sector_weights_pct": {
                k: round(v, 2) for k, v in sorted(sectors.items(), key=lambda i: -i[1])
            },
            "target_weight_pct": round(w.get(target, 0), 2),
            "target_sector_weight_pct": round(sectors.get(target_sector, 0), 2),
            "flags": flags,
        }

    result = {
        "target": target,
        "target_sector": target_sector,
        "owns_target": target in weights,
        "now": summary(weights),
    }

    etfs = [s for s in weights if meta[s]["type"] == "ETF"]
    if etfs:
        result["etf_overlap_check"] = {"etfs": etfs, "note": ETF_HINT}

    if args.add:
        cash = weights.get("CASH", 0)
        new = dict(weights)
        if cash >= args.add:
            new["CASH"] = cash - args.add
            result["add_note"] = (
                f"Paid from cash. Cash goes from {cash:.1f}% to {cash - args.add:.1f}%."
            )
        else:
            scale = (100 - args.add) / 100
            new = {k: v * scale for k, v in new.items()}
            result["add_note"] = (
                "Not enough cash. Assumed new money, so other weights shrink."
            )
        new[target] = new.get(target, 0) + args.add
        meta.setdefault(target, lookup(target))
        result["after_add"] = summary(new)

    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
