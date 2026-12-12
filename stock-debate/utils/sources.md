# Where to find what

Use this to decide where to look. Search first. Open pages with web fetch or a browser only when search results are too thin.

## Tool order
1. **yfinance scripts**: prices, fundamentals, financial statements, analyst targets, earnings dates. Fast and free. Data can be delayed and sometimes wrong, so check big surprises against a second source.
2. **Web search**: news, rating changes, guidance, filings. Use this for anything from the last 30 days.
3. **Web fetch**: to read a page found in search.
4. **Browser** (Claude in Chrome or the built-in browser): only for pages that fetch can't read, like pages heavy on JavaScript, tables that load late, or EDGAR search. It's slow, so use it for 1 to 3 pages max. If no browser tool exists, skip it.

Never get around a paywall or a blocked page. If a source is blocked, use another one.

## By topic

### Finding stocks (screens)
- `scripts/finviz_screen.py` with filters from `scripts/finviz_map.json`. Follow `utils/finviz-guide.md`.
- Use it when the user wants a list of stocks, or to find peers for a stock ("other profitable semiconductor companies under $50B"), for example `industry_semiconductors,cap_midover,fa_netmargin_pos`.
- Finviz signals give daily lists: new highs, upgrades, insider buying, unusual volume.

### Analyst upgrades, downgrades, price targets
- Start with yfinance `upgrades_downgrades` and `recommendations`. They give firm, date, action, and old and new target. See `utils/data-guide.md`.
- Benzinga analyst ratings page for the ticker. Best single list of recent rating changes.
- MarketBeat ticker forecast page. Good for consensus and target history.
- TipRanks. Good for analyst track records.
- Use the sites above to confirm a big change or to go back further than yfinance's last 15 actions.

### Official filings
- SEC EDGAR (sec.gov): 10-K (yearly), 10-Q (quarterly), 8-K (big events), S-1 or F-1 (IPO), Form 4 (insider buys and sells), 13F (big funds).
- Company investor relations page: earnings releases, slides, guidance.
- For non-US stocks, use the home exchange or regulator. For example: LSE RNS (UK), Deutsche Boerse (Germany), PSX (Pakistan), SEDAR+ (Canada).

### Earnings and guidance
- Company press release and earnings call slides on the IR page.
- Earnings call transcripts: Motley Fool transcripts, Seeking Alpha (may be paywalled).
- yfinance `earnings_history` and `calendar` for EPS surprises and the next date.

### News
- Reuters, Bloomberg, CNBC, Financial Times, Wall Street Journal, MarketWatch, Barron's.
- Search the last 30 days first. Prefer the original report over a site that rewrites it.
- Note the date of every headline. A news story from 6 months ago is history, not news.

### Insider and fund activity
- SEC Form 4 filings (EDGAR) or OpenInsider for insider trades.
- 13F filings, WhaleWisdom, or Fintel for what big funds hold.
- yfinance `insider_transactions` for a quick view.

### Short interest and sentiment
- Finviz quote page (short float, quick ratios).
- Nasdaq short interest page.
- Reddit (r/stocks, r/investing, r/wallstreetbets) and StockTwits only as a mood check. Never as a fact source.

### Macro and sector
- FRED (St. Louis Fed) for rates, inflation, and economic data.
- CME FedWatch for rate cut odds.
- Sector ETF moves (XLK, SMH, XLF, etc.) to see if the whole sector moved or just this stock.

### AI exposure (for the AI Analyst)
- The company's 10-K business section and segment revenue.
- Earnings call remarks on AI demand, data center spend, and capex.
- Big customers' capex plans: Microsoft, Alphabet, Amazon, Meta, Oracle earnings calls.
- Industry trackers: Epoch AI, SemiAnalysis (may be paywalled), and reports from Gartner and IDC.

## New listing mode

Switch to this when the stock has under 1 year of price history, or yfinance returns little data.

1. Read the IPO prospectus on SEC EDGAR (S-1 for US companies, F-1 for foreign ones). Look at the business, risk factors, use of funds, revenue, losses, and who owns what.
2. Check the IPO price, first day close, and lock-up expiry date. Insiders often sell after the lock-up ends, usually 90 to 180 days after the IPO.
3. Check Renaissance Capital IPO pages and the Nasdaq or NYSE IPO calendar.
4. Read the company's IR page and launch news.
5. Tell the other agents: "New listing. Low data. Lower confidence." The Judge must cap confidence at Medium.

## Sources to avoid
- Paid promotion sites and "stock alert" newsletters.
- AI-written content farms that just rewrite other news.
- Social media posts as proof of facts.
- Any page with no date.
