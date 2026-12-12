# Finviz screener guide

Use this when the user wants to **find** stocks instead of analyzing one. Examples: "find me cheap profitable tech stocks", "which AI stocks are growing fast", "dividend stocks under $50", "stocks insiders are buying".

The Researcher owns the screen. Other agents only see the shortlist.

Tools:
- `scripts/finviz_screen.py` runs the screen.
- `scripts/finviz_map.json` has every known filter, option, signal, column, and sort order, with URL codes.

US-listed stocks only. For other markets, say so and offer a single-stock analysis instead.

## Step 1. Turn the user's words into filters

Ask at most 2 short questions, one at a time, and only if the request is vague:
1. "What style? Value, growth, dividends, momentum, or a theme like AI?"
2. "Any size, sector, or price limits? Like large companies only, or under $50 a share."

Then pick 3 to 6 filters. More than 6 usually returns nothing. Fewer than 3 returns hundreds.

**Never guess a code.** Look it up:
```
python scripts/finviz_screen.py --find "debt"
python scripts/finviz_screen.py --find "dividend"
python scripts/finviz_screen.py --list signals
```

### Word to filter cheat sheet

| User says | Filter |
|---|---|
| big, large, blue chip | `cap_largeover` (over $10B) |
| mid size and up | `cap_midover` (over $2B) |
| small caps | `cap_small` ($300M to $2B) |
| cheap, undervalued | `fa_pe_u15` or `fa_pe_u20`, `fa_pb_u2`, `fa_pfcf_u15` |
| profitable | `fa_pe_profitable` or `fa_netmargin_pos` |
| growing fast | `fa_epsyoy1_o20` (EPS next year), `fa_salesqoq_o20` (sales this quarter) |
| high quality | `fa_roe_o15`, `fa_grossmargin_o40`, `fa_debteq_u0.5` |
| low debt | `fa_debteq_u0.5` |
| dividends | `fa_div_o3`, plus `fa_payoutratio_u60` so the dividend is safe |
| analysts like it | `an_recom_buybetter` |
| analysts see upside | `targetprice_a20` (target 20% above price) |
| uptrend | `ta_sma50_pa`, `ta_sma200_pa` (price above 50-day and 200-day) |
| beaten down | `ta_rsi_os30` (oversold), `ta_highlow52w_a0to10h` (within 10% of 52-week low) |
| near highs | `ta_highlow52w_b0to10h` (within 10% of 52-week high) |
| liquid, easy to trade | `sh_avgvol_o500` (500K+ shares a day) |
| sector | `sec_technology`, `sec_healthcare`... use `--find` |
| industry | `industry_semiconductors`... use `--find` |
| theme | `theme_artificialintelligence`, `theme_cybersecurity`, `theme_fintech`... use `--find` |
| reports earnings soon | `earningsdate_nextweek`, `earningsdate_thisweek` |
| S&P 500 only | `idx_sp500` |

### Ready-made recipes

All codes checked against the map.

| Style | Filters |
|---|---|
| Quality at a fair price | `cap_largeover,fa_pe_u20,fa_roe_o15,fa_debteq_u0.5,an_recom_buybetter` |
| Growth | `cap_midover,fa_epsyoy1_o20,fa_salesqoq_o20,fa_grossmargin_o40,fa_roe_pos` |
| Growth at a reasonable price | `cap_midover,fa_peg_u1,fa_epsyoy1_o15,fa_roe_o15` |
| Deep value | `cap_midover,fa_pe_u15,fa_pb_u2,fa_pfcf_u15,fa_curratio_o1.5` |
| Dividend | `cap_midover,fa_div_o3,fa_payoutratio_u60,fa_debteq_u1,fa_roe_o10` |
| Momentum | `cap_midover,ta_sma50_pa,ta_sma200_pa,ta_highlow52w_b0to10h,sh_avgvol_o500` |
| Quality on sale | `cap_largeover,fa_roe_o15,fa_debteq_u1,ta_rsi_os30` |
| AI growth | `theme_artificialintelligence,cap_midover,fa_salesqoq_o20` |
| Small caps with owner operators | `cap_small,sh_insiderown_o20,fa_debteq_u0.5` |
| Earnings next week | `earningsdate_nextweek,cap_largeover` |

## Step 2. Signals

A signal is a ready-made list from Finviz. Use one with `--signal` (code or name). It combines with filters.

| Signal | Code | Good for |
|---|---|---|
| Top Gainers / Top Losers | `ta_topgainers` / `ta_toplosers` | what moved today |
| New High / New Low | `ta_newhigh` / `ta_newlow` | breakouts, breakdowns |
| Most Active / Most Volatile | `ta_mostactive` / `ta_mostvolatile` | where the action is |
| Unusual Volume | `ta_unusualvolume` | something is happening |
| Overbought / Oversold | `ta_overbought` / `ta_oversold` | stretched moves |
| Upgrades / Downgrades | `n_upgrades` / `n_downgrades` | today's analyst changes |
| Earnings Before / After | `n_earningsbefore` / `n_earningsafter` | reporting today |
| Recent Insider Buying / Selling | `it_latestbuys` / `it_latestsales` | insider moves |
| Major News | `n_majornews` | big news today |
| Chart patterns | `ta_p_channelup`, `ta_p_doublebottom`, `ta_p_headandshoulders`... | run `--list signals` |

Signals change daily, so the same screen gives different results tomorrow. Say that.

## Step 3. Run it

```
python scripts/finviz_screen.py --filters <codes> [--signal <code>] --order -marketcap --limit 30 --out data/screen.json
```

- `--order`: `-marketcap` (biggest first) is a good default. Others: `pe`, `-roe`, `-epsyoy1`, `-dividendyield`, `-perf52w`. Use `--find` or `--list orders`.
- `--limit`: default 50, cap 300. Start at 20 to 30.
- Default columns: 28 columns that cover valuation, quality, growth, trend, and analysts. Only change them if the user asks for something specific. Column IDs are in the map, and in "Columns" below.

If the user pastes a Finviz URL, run it exactly as they built it:
```
python scripts/finviz_screen.py --url "<their url>" --out data/screen.json
```
Explain a URL in plain words:
```
python scripts/finviz_screen.py --describe-url "<url>"
```

## Step 4. Read the results

Check `count` and `warnings` first.
- **0 results**: drop the strictest filter and rerun. Tell the user which one.
- **Hit the limit**: add one filter, or sort so the best ones come first.
- **Not in map warning**: the code went to Finviz as-is. Fine if the count looks right.

Units (same trap as yfinance):
- Percent columns come back as fractions: `0.25` means 25%. ROE, margins, growth, dividend yield, performance, and the SMA columns all work this way.
- Market cap, sales, and income come back as full numbers: `4900000000` is $4.9B.
- Analyst Recom runs from 1 (strong buy) to 5 (strong sell).
- `vs SMA200` is the % distance from the 200-day average. Positive means above it.

## Step 5. From shortlist to debate

1. Show the user a short table of the top 10: ticker, company, market cap, P/E, ROE, growth, and 1-year performance.
2. Run `scripts/grade.py` on the top 5 to 10 only. Each grade takes several data calls, so don't grade 50 stocks.
3. Rank by grade and show it.
4. Ask: "Want me to run the full debate on one of these?" Then use the normal single-stock flow for the stock they pick. Their intake answers carry over, so don't ask them again.

A screen is not a recommendation. Never call the shortlist "stocks to buy". Call it "stocks that match your filters".

## Hints to give the user

Always give them:
1. **The filters in plain words**, like "large companies, P/E under 20, ROE over 15%, low debt, analysts at Buy or better".
2. **The Finviz link** (the `url` field), so they can open it, change filters, and paste it back. Mention the new link loads all filters on the page with `ft=4` if they want to see every option.
3. **One or two ways to tighten or loosen it**, like "Want fewer? Add dividend over 2%" or "Too few? I can drop the debt filter".
4. **That Finviz has more filters than you used**: 79 filters with themes, sub-themes, insider and fund flows, short interest, chart patterns, and earnings dates. If they want something you don't know, ask them to build it on finviz.com and paste the URL.

## Keeping the map current

Finviz adds filters over time. The script never blocks unknown codes, so a pasted URL with a new filter still works.

To update the map:
```
python scripts/finviz_screen.py --refresh-map
```
This rebuilds sector, industry, country, theme, sub-theme, and other descriptive filters from the live page, and lists any new filters it found without codes.

Fundamental and technical filters aren't in the page data. To capture their codes in bulk, run `scripts/finviz_raw/capture_codes.js` in the browser console on finviz.com (instructions are at the top of the file). The last full capture is saved in `scripts/finviz_raw/`.

To get a single code by hand: pick the option on finviz.com, then copy the `f=` part from the URL. For example, choosing "EV/EBITDA under 10" adds `fa_evebitda_u10`. Add it to `finviz_map.json` under that filter's `options`.

Known gaps: only Earnings & Revenue Surprise is partly coded (the three "Both" options work). Performance has 119 verified options, and Finviz may list a few more after "5 Years +200%". Elite-only filters (After-Hours, Trades, News Keywords, Held By) can't be used.

All other codes were checked on finviz.com on 2026-12-12, either from the page data or by picking each option and reading the URL.

## Columns

Default set, by ID:

| ID | Column | ID | Column |
|---|---|---|---|
| 2 | Company | 34 | Return on Invested Capital |
| 3 | Sector | 38 | Total Debt/Equity |
| 4 | Industry | 39 | Gross Margin |
| 6 | Market Cap | 41 | Net Profit Margin |
| 7 | P/E | 18 | EPS Growth Next Year |
| 8 | Forward P/E | 20 | EPS Growth Next 5 Years |
| 9 | PEG | 142 | EPS Growth Past 3 Years |
| 10 | P/S | 143 | Sales Growth Past 3 Years |
| 13 | P/Free Cash Flow | 46 | Performance (Year) |
| 145 | EV/EBITDA | 48 | Beta |
| 14 | Dividend Yield | 59 | RSI |
| 33 | Return on Equity | 54 | vs 200-Day SMA |
| 62 | Analyst Recom | 69 | Target Price |
| 65 | Price | 68 | Earnings Date |

Other useful IDs: 5 Country, 79 Index, 154 Dilution Risk, 27 Insider Transactions, 29 Institutional Transactions, 30 Short Float, 138 / 139 / 140 Performance 3, 5, 10 years, 125 / 126 All-Time High / Low, 156 Average Volume (USD), 127 / 128 EPS / Revenue Surprise. All 117 are in the map.

Max 30 columns per request, counting No. and Ticker. More than that works, but each extra 28 columns costs another request per page.
