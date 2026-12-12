#!/usr/bin/env python3
"""Run a Finviz stock screen and save the shortlist as JSON.

Filters, signals, columns and sort orders are Finviz URL codes. Every one we
know is in finviz_map.json next to this script. See utils/finviz-guide.md.

Examples:
    # filters by code
    python finviz_screen.py --filters cap_largeover,fa_pe_u20,fa_roe_o15

    # add a signal, sort high to low, cap the results
    python finviz_screen.py --filters sec_technology --signal ta_newhigh --order -marketcap --limit 30

    # run a screen the user built on finviz.com, exactly as they built it
    python finviz_screen.py --url "https://finviz.com/screener/stocks?f=cap_largeover,fa_pe_u20&s=n_upgrades&o=-marketcap"

    # look things up
    python finviz_screen.py --find dividend        (search filters, signals, columns, orders)
    python finviz_screen.py --describe-url "<finviz url>"   (explain a URL in plain words)
    python finviz_screen.py --list signals         (list filters | signals | columns | orders)

    # update the map when Finviz adds filters
    python finviz_screen.py --refresh-map

Notes:
- US-listed stocks only. About 1 second per 20 rows.
- Default limit 50, hard cap 300. Narrow the filters instead of raising it.
- Codes not in the map are passed to Finviz as-is, with a warning, so new
  Finviz filters work before the map knows them.
- Unofficial scraping, fine for personal use. Heavy users: Finviz Elite export.
"""
import argparse
import json
import logging
import os
import shutil
import sys
from datetime import datetime, timezone
from urllib.parse import parse_qs, unquote, urlparse

try:
    import pandas as pd
    from finvizfinance.screener.custom import Custom
except ImportError:
    sys.exit("Missing packages. Run: pip install finvizfinance pandas")

logging.getLogger("finvizfinance").setLevel(logging.CRITICAL)

HERE = os.path.dirname(os.path.abspath(__file__))
MAP_PATH = os.path.join(HERE, "finviz_map.json")
HARD_LIMIT = 300
SCREENER_URL = "https://finviz.com/screener/stocks"

# 28 columns + No. + Ticker = 30, which fits in one request per page.
DEFAULT_COLUMNS = [
    2,
    3,
    4,
    6,  # Company, Sector, Industry, Market Cap
    7,
    8,
    9,
    10,
    13,
    145,  # P/E, Fwd P/E, PEG, P/S, P/FCF, EV/EBITDA
    14,  # Dividend Yield
    33,
    34,
    38,
    39,
    41,  # ROE, ROIC, Debt/Equity, Gross Margin, Net Margin
    18,
    20,
    142,
    143,  # EPS growth next year, next 5Y, past 3Y; Sales growth past 3Y
    46,
    48,
    59,
    54,  # Perf Year, Beta, RSI, vs SMA200
    62,
    69,
    65,
    68,  # Analyst Recom, Target Price, Price, Earnings Date
]


# ---------------------------------------------------------------------------
# Map helpers
# ---------------------------------------------------------------------------


def load_map():
    with open(MAP_PATH, encoding="utf-8") as f:
        return json.load(f)


def split_code(code, fmap):
    """'fa_epsyoy1_o20' -> ('fa_epsyoy1', 'o20'). Longest key wins."""
    for key in sorted(fmap["filters"], key=len, reverse=True):
        if code.startswith(key + "_"):
            return key, code[len(key) + 1 :]
    head, _, tail = code.rpartition("_")
    return (head, tail) if head else (None, code)


def describe_filter(code, fmap):
    key, value = split_code(code, fmap)
    entry = fmap["filters"].get(key)
    if not entry:
        return f"{code} (not in map)"
    label = next((l for l, v in entry["options"].items() if v == value), None)
    return (
        f"{entry['label']}: {label}"
        if label
        else f"{entry['label']}: code '{value}' (not in map)"
    )


def check_filters(codes, fmap):
    """Warn about codes the map doesn't know. Never blocks, so new Finviz filters work."""
    warnings = []
    for code in codes:
        key, value = split_code(code, fmap)
        entry = fmap["filters"].get(key)
        if not entry:
            warnings.append(
                f"{code}: filter not in finviz_map.json. Sent to Finviz as-is. "
                "If the count looks wrong, check the code on finviz.com or run --refresh-map."
            )
            continue
        known = {v: l for l, v in entry["options"].items() if v}
        if value not in known:
            warnings.append(
                f"{code}: option '{value}' not in the map for {entry['label']}. Sent as-is."
            )
        elif known[value] in entry.get("inferred", []):
            warnings.append(
                f"{code} ({entry['label']}: {known[value]}) uses an inferred code. "
                "Check the count looks right."
            )
    return warnings


def resolve_signal(signal, fmap):
    if not signal:
        return None
    sigs = fmap.get("signals", {})
    if signal in sigs.values():
        return signal
    for label, code in sigs.items():
        if label.lower() == signal.lower():
            return code
    print(
        f"Note: signal '{signal}' not in the map. Sent to Finviz as-is.",
        file=sys.stderr,
    )
    return signal


def resolve_order(order, fmap):
    """Accept a label ('Market Cap.') or code ('marketcap'). '-' prefix = high to low."""
    if not order:
        return "Ticker", True
    ascend = not order.startswith("-")
    name = order.lstrip("-")
    orders = fmap["orders"]
    if name in orders:
        return name, ascend
    for label, code in orders.items():
        if code == name or label.lower() == name.lower():
            return label, ascend
    sys.exit(f"Unknown order '{order}'. Run --list orders to see them.")


def parse_finviz_url(url):
    """Pull filters, signal, order and columns out of any Finviz screener URL."""
    q = parse_qs(urlparse(url.strip()).query)
    get = lambda k: unquote(q[k][0]) if k in q else ""
    filters = [c for c in get("f").split(",") if c]
    cols = [int(c) for c in get("c").split(",") if c.strip().isdigit()]
    return {
        "filters": filters,
        "signal": get("s") or None,
        "order": get("o") or "",
        "columns": [c for c in cols if c != 0] or None,
        "tickers": get("t") or None,
    }


# ---------------------------------------------------------------------------
# Lookup commands
# ---------------------------------------------------------------------------


def cmd_find(term, fmap):
    t = term.lower()
    for key, entry in fmap["filters"].items():
        hit_label = t in entry["label"].lower()
        hits = [
            (f"{key}_{c}" if c else f"{key}_?", l)
            for l, c in entry["options"].items()
            if hit_label or t in l.lower()
        ]
        if hits:
            print(f"\nFILTER  {entry['label']}  ({key})")
            for code, label in hits[:45]:
                print(f"    {code:<28} {label}")
            if len(hits) > 45:
                print(f"    ... {len(hits) - 45} more. Run --list filters for all.")
    for label, code in fmap.get("signals", {}).items():
        if t in label.lower():
            print(f"SIGNAL  {code:<28} {label}")
    for cid, label in fmap["columns"].items():
        if t in label.lower():
            print(f"COLUMN  {cid:<28} {label}")
    for label, code in fmap["orders"].items():
        if t in label.lower():
            print(f"ORDER   {code:<28} {label}")


def cmd_list(what, fmap):
    if what == "filters":
        for key, e in fmap["filters"].items():
            print(f"{key:<20} {e['label']}  ({len(e['options'])} options)")
    elif what == "signals":
        for label, code in fmap["signals"].items():
            print(f"{code:<28} {label}")
    elif what == "columns":
        for cid, label in fmap["columns"].items():
            print(f"{cid:<5} {label}")
    elif what == "orders":
        for label, code in fmap["orders"].items():
            print(f"{code:<24} {label}")


def cmd_describe(url, fmap):
    p = parse_finviz_url(url)
    print("Filters:")
    for c in p["filters"]:
        print("   ", c, "=", describe_filter(c, fmap))
    if p["signal"]:
        name = next(
            (l for l, c in fmap["signals"].items() if c == p["signal"]), "not in map"
        )
        print("Signal:", p["signal"], "=", name)
    if p["order"]:
        print("Order:", p["order"])
    if p["columns"]:
        print(
            "Columns:",
            ", ".join(
                fmap["columns"].get(str(c), f"{c} (not in map)") for c in p["columns"]
            ),
        )


def cmd_refresh_map(fmap):
    """Rebuild descriptive filters (sector, industry, country, theme...) from the live page.

    Finviz only ships the descriptive filters in the page JSON. Fundamental and
    technical filters keep their current codes. To capture those, use the
    browser console script in utils/finviz-guide.md.
    """
    import requests
    from bs4 import BeautifulSoup

    r = requests.get(
        SCREENER_URL,
        params={"ft": 4},
        timeout=20,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
        },
    )
    r.raise_for_status()
    tag = BeautifulSoup(r.text, "html.parser").find(
        "script", attrs={"data-ssr-props": True}
    )
    if not tag:
        sys.exit(
            "Couldn't find filter data on the Finviz page. The page may have changed."
        )
    page = json.loads(tag.string or tag.get_text())
    added, updated = merge_page_filters(fmap, page)

    shutil.copy(MAP_PATH, MAP_PATH + ".bak")
    fmap["built"] = datetime.now(timezone.utc).date().isoformat()
    with open(MAP_PATH, "w", encoding="utf-8") as f:
        json.dump(fmap, f, indent=1, ensure_ascii=False)
    print(
        f"Map updated. New filters: {added or 'none'}. Updated: {len(updated)}. Backup: finviz_map.json.bak"
    )
    all_keys = page.get("filters", {}).get("tabOrder", {}).get("all", [])
    missing = [k for k in all_keys if k not in fmap["filters"]]
    if missing:
        print("On Finviz but not in the map (no codes yet):", ", ".join(missing))
        print("Use the console script in utils/finviz-guide.md to capture them.")


def merge_page_filters(fmap, page):
    added, updated = [], []
    for f in page.get("filters", {}).get("filters", []):
        if f.get("isEliteOnly"):
            continue
        opts = list(f.get("options", []))
        for g in f.get("optionGroups", []):
            opts += g.get("options", [])
        options = {
            o["label"].replace("  ", " "): o["value"]
            for o in opts
            if not o.get("isEliteOnly") and o["value"] not in ("", "modal", "frange")
        }
        key = f["key"]
        if key not in fmap["filters"]:
            added.append(key)
            fmap["filters"][key] = {
                "label": f["title"]["short"],
                "options": {},
                "source": "finviz page",
            }
        else:
            updated.append(key)
        fmap["filters"][key]["options"].update(options)
        if f.get("title", {}).get("description"):
            fmap["filters"][key]["description"] = f["title"]["description"]
    return added, updated


# ---------------------------------------------------------------------------
# Run a screen
# ---------------------------------------------------------------------------


def clean(v):
    if v is None:
        return None
    try:
        if pd.isna(v):
            return None
    except (TypeError, ValueError):
        pass
    return v.item() if hasattr(v, "item") else v


def build_url(codes, signal, order_code, columns):
    parts = ["v=151"]
    if codes:
        parts.append("f=" + ",".join(codes))
    if signal:
        parts.append("s=" + signal)
    if order_code:
        parts.append("o=" + order_code)
    parts.append("c=" + ",".join(str(c) for c in [0] + columns))
    return f"{SCREENER_URL}?" + "&".join(parts)


def run(args, fmap):
    codes, signal, order, columns = [], None, args.order, None
    if args.url:
        p = parse_finviz_url(args.url)
        codes, signal, columns = p["filters"], p["signal"], p["columns"]
        order = order or p["order"]
    codes += [c.strip() for c in args.filters.split(",") if c.strip()]
    signal = resolve_signal(args.signal, fmap) or signal
    if args.columns:
        columns = [int(c) for c in args.columns.split(",")]
    columns = columns or list(DEFAULT_COLUMNS)
    if 1 not in columns:
        columns.insert(0, 1)

    if not codes and not signal:
        sys.exit(
            "Give at least one filter or signal. An open screen returns 5,000+ stocks."
        )

    warnings = check_filters(codes, fmap)
    limit = max(1, min(args.limit, HARD_LIMIT))
    if args.limit > HARD_LIMIT:
        warnings.append(f"Limit capped at {HARD_LIMIT}. Narrow the filters instead.")
    order_label, ascend = resolve_order(order, fmap)
    order_code = ("" if ascend else "-") + fmap["orders"].get(order_label, "ticker")
    url = build_url(codes, signal, order_code, columns)

    screen = Custom()
    if codes:
        screen.request_params["f"] = ",".join(
            codes
        )  # bypass the library's own filter list
    if signal:
        screen.request_params["s"] = signal
    try:
        df = screen.screener_view(
            order=order_label,
            ascend=ascend,
            limit=limit,
            columns=columns,
            verbose=0,
            sleep_sec=1,
        )
    except Exception as e:
        sys.exit(
            f"Finviz request failed: {str(e)[:300]}\nURL: {url}\n"
            "Finviz may be blocking this network, or its page changed. Try again in a minute."
        )

    rows = (
        []
        if df is None
        else [{k: clean(v) for k, v in r.items()} for r in df.to_dict(orient="records")]
    )
    if not rows:
        warnings.append("No stocks matched. Loosen a filter.")
    elif len(rows) >= limit:
        warnings.append(
            f"Hit the limit of {limit}. More stocks may match. Tighten the filters or raise --limit."
        )

    result = {
        "screened_at_utc": datetime.now(timezone.utc).isoformat(),
        "source": "Finviz screener via finvizfinance (unofficial, US stocks only)",
        "url": url,
        "filters": {c: describe_filter(c, fmap) for c in codes},
        "signal": (
            {
                signal: next(
                    (l for l, c in fmap["signals"].items() if c == signal), "not in map"
                )
            }
            if signal
            else None
        ),
        "order": order_code,
        "count": len(rows),
        "warnings": warnings,
        "rows": rows,
    }
    text = json.dumps(result, indent=2, ensure_ascii=False, default=str)
    if args.out:
        os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(text)
        print(f"{len(rows)} stocks saved to {args.out}\nOpen on Finviz: {url}")
        for w in warnings:
            print(" -", w)
    else:
        print(text)


def main():
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument(
        "--filters",
        default="",
        help="comma-separated codes, e.g. cap_largeover,fa_pe_u20",
    )
    p.add_argument(
        "--signal",
        default="",
        help="signal code or name, e.g. ta_newhigh or 'New High'",
    )
    p.add_argument("--url", help="a Finviz screener URL to run as-is")
    p.add_argument(
        "--columns", help="comma-separated column ids (default: 28 grading columns)"
    )
    p.add_argument(
        "--order",
        default="",
        help="sort code or name, e.g. -marketcap. '-' = high to low",
    )
    p.add_argument("--limit", type=int, default=50)
    p.add_argument("--out", help="save JSON here")
    p.add_argument("--find", help="search filters, signals, columns, orders")
    p.add_argument("--list", choices=["filters", "signals", "columns", "orders"])
    p.add_argument("--describe-url", help="explain a Finviz URL in plain words")
    p.add_argument(
        "--refresh-map", action="store_true", help="update the map from finviz.com"
    )
    args = p.parse_args()

    fmap = load_map()
    if args.find:
        return cmd_find(args.find, fmap)
    if args.list:
        return cmd_list(args.list, fmap)
    if args.describe_url:
        return cmd_describe(args.describe_url, fmap)
    if args.refresh_map:
        return cmd_refresh_map(fmap)
    run(args, fmap)


if __name__ == "__main__":
    main()
