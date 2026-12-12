# How to read the yfinance data

`scripts/fetch_data.py` saves one JSON file per stock. This guide explains each part, how to read it, and where it can trick you.

Read the `warnings` list first. If it's not empty, some parts are missing.

## Units: the biggest trap

yfinance mixes fractions and percents. Read them like this:

| Field | Unit | Example | Means |
|---|---|---|---|
| grossMargins, operatingMargins, profitMargins, ebitdaMargins | fraction | 0.749 | 74.9% |
| revenueGrowth, earningsGrowth, earningsQuarterlyGrowth | fraction | 1.032 | +103.2% vs the same quarter last year |
| returnOnEquity, returnOnAssets | fraction | 1.17 | 117% |
| heldPercentInsiders, heldPercentInstitutions | fraction | 0.716 | 71.6% |
| shortPercentOfFloat, payoutRatio | fraction | 0.0132 | 1.32% |
| debtToEquity | percent | 14.3 | debt is 0.14 times equity |
| dividendYield | percent (in current yfinance) | 0.76 | 0.76% |
| earnings_history.surprisePercent | fraction | 0.0828 | beat by 8.28% |
| institutional_holders.pctHeld, pctChange | fraction | 0.0805 | 8.05% |
| technicals ..._pct fields | already percent | -45.63 | -45.63% |
| annual_growth_pct | already percent | 65.47 | +65.47% |

If a number looks 100 times too big or too small, check this table before using it. For dividendYield, check it: yearly dividend per share divided by price should match.

## info

The company snapshot.

- **Price**: `currentPrice`, `previousClose`, `marketCap`, `enterpriseValue`. Money values are in `currency`.
- **Valuation**: `trailingPE` uses the last 12 months of EPS. `forwardPE` uses analysts' EPS estimate for the next fiscal year (`forwardEps`). A big gap between them means analysts expect fast growth. Check: price divided by forwardEps should equal forwardPE.
- **pegRatio / trailingPegRatio**: Yahoo's own number and often odd. Treat it as a rough hint. If it matters, work it out: forward P/E divided by expected EPS growth %.
- **beta**: how much the stock swings vs the market. 2.3 means about 2.3 times the market's moves.
- **Analyst summary**: `recommendationMean` runs from 1 (strong buy) to 5 (strong sell). `targetLow/Mean/Median/HighPrice` and `numberOfAnalystOpinions`.
- **fiftyTwoWeekHigh / Low**: based on intraday prices, not adjusted for dividends. These differ a bit from `technicals.high_1y`, which uses adjusted closes. Say which one you use.
- **firstTradeDateMilliseconds**: when the stock started trading, as epoch milliseconds. Use it to spot new listings.

## technicals

Worked out by the script from 2 years of daily closes, adjusted for splits and dividends.

- `last_close` and `last_date`: the latest close and its trading day. Use `last_date` as the "data as of" date for price.
- `return_1m/3m/6m/1y/ytd_pct`: price change over each period.
- `sma50`, `sma200`, `above_sma50`, `above_sma200`: price vs its 50-day and 200-day averages. Below both usually means a downtrend.
- `rsi14`: under 30 is oversold, over 70 is overbought. It's a signal, not a reason by itself.
- `macd`, `macd_signal`, `macd_above_signal`: momentum. MACD above signal leans up, below leans down.
- `volatility_1y_pct`: yearly swing size. The S&P 500 is usually around 15 to 20%.
- `max_drawdown_1y_pct`: the worst drop from a peak in the last year. Use this for the risk check against the user's answer.
- `avg_volume_20d` vs `avg_volume_90d`: a much higher 20-day number means heavy recent trading, often around news.
- `trading_days_of_history`: under 250 means a new listing. See `utils/sources.md`.

## benchmark

`stock_minus_benchmark_1y_pct` is the stock's 1-year return minus the index's. Negative means it lagged the market. The default index is the S&P 500. For non-US stocks, run with a local index, like `--benchmark ^GDAXI` for Germany.

## Financial statements

- `annual_income`, `annual_cashflow`: up to 4 fiscal years. Dates are fiscal year ends, which aren't always December. NVIDIA's year ends in late January.
- `annual_growth_pct.revenue`: year over year growth, listed under the newer year.
- `quarterly_income`: up to 5 quarters.
- `latest_balance_sheet`: the last 2 quarters.
- Cash out shows as negative: `capex`, `buybacks`, `dividends_paid`.

**Lag trap**: the quarterly statements can be one quarter behind. Compare the newest date in `quarterly_income` with the newest quarter in `earnings_history`. If earnings_history is newer, the company has already reported. Get that quarter's revenue and guidance from the earnings release (web search) and say the statements lag.

If `diluted_eps` is missing from the annual data, use `info.trailingEps` and earnings_history instead.

## Analysts

- `analyst_price_targets`: `current` is today's price. `low`, `mean`, `median`, `high` are the targets. Upside = mean target / price - 1.
- `recommendations`: counts of strongBuy, buy, hold, sell, strongSell. `0m` is this month, `-1m` last month, and so on. **Compare months.** Buys falling and holds rising means analysts are cooling, even if the overall rating is still "buy".
- `upgrades_downgrades`: the newest 15 rating actions.
  - `Action`: `up` upgrade, `down` downgrade, `main` maintained, `reit` reiterated, `init` new coverage.
  - `priceTargetAction`: Raises, Lowers, Maintains, Announces.
  - `priorPriceTarget` of 0 means there was no earlier target.
  - Look for a cluster. Several firms cutting targets in the same week tells you more than one firm.
  - This is usually enough. Use Benzinga or MarketBeat only to confirm or to go back further.

## Earnings

- `earnings_history`: the last 4 quarters. `epsEstimate` vs `epsActual`, and `surprisePercent` (a fraction). The `quarter` date is the fiscal quarter end.
- `calendar`: the next `Earnings Date`, plus the analyst range for that quarter (`Earnings Low/Average/High` for EPS, `Revenue Low/Average/High`). Also dividend dates.

## Insiders and holders

- `insider_transactions`: the `Transaction` field is often empty. Read `Text`:
  - "Sale at price X - Y": an insider sold. Many sales are pre-planned (10b5-1 plans) or for taxes. Check Form 4 on EDGAR before calling it a warning sign.
  - "Purchase at price": an insider bought with their own money. This is rare and a stronger signal.
  - "Stock Award(Grant)": pay, not a trade. Ignore for sentiment.
  - "Stock Gift": a gift, not a sale. Ignore for sentiment.
  - `Value` is 0 for grants and gifts.
  - Add up sales by person. One director selling $900M over a few weeks is a different story from small regular sales.
- `institutional_holders`: the biggest funds as of `Date Reported`, usually the last quarter end. `pctChange` is how much each fund changed its position.

## news

Up to 15 recent headlines from Yahoo's feed, with publisher, date (UTC), and link.

- The feed can include stories that aren't about this company. Skip those.
- Headlines are often written to get clicks. Open the article (web fetch) before using a claim from it.
- This is a starting point. Still run the web searches in `utils/sources.md` for the last 30 days.

## Quick sanity checks

Before you write the fact sheet, check:
1. price / forwardEps is about forwardPE
2. marketCap / sharesOutstanding is about currentPrice
3. the newest quarter in earnings_history vs quarterly_income (lag trap)
4. any fraction vs percent field you plan to quote
5. `last_date` is the last trading day. If it's older than 1 trading day, say so

If a check fails, say so in the fact sheet under GAPS. Don't quietly fix it.

## Finviz screener data

Finviz results follow different rules. Percent columns come back as fractions (0.25 = 25%), and market cap comes back as a full number. See the "Read the results" part of `utils/finviz-guide.md`.
