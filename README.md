# Claude Stock Debate

A Claude skill where 5 AI agents argue about a stock before giving you a verdict.

You type "NVDA". A Researcher pulls the data and news. A Bull and a Bear argue. An AI Analyst checks how much the stock depends on the AI trend. A Judge checks every claim, looks at your portfolio, and says buy, wait, or avoid (or add, hold, trim, or sell if you already own it).

Don't have a stock in mind? Ask "find me cheap profitable tech stocks". It screens Finviz, grades the shortlist, and lets you pick one to debate.

No API keys. No servers. It runs inside Claude.

> This is a research tool, not financial advice.

## Why I built it

I've built stock market software for 6 years: screeners, alerts, trading bots, and AI research tools.

Most AI stock tools give you one answer from one point of view. Real investment teams don't work like that. Someone argues for, someone argues against, and someone decides. So I made Claude do the same thing.

There are multi-agent trading frameworks already, like TradingAgents. They're great, but you need Python, LangGraph, and API keys. This one runs inside Claude with zero setup.

## The 5 agents

| Agent | What it does |
|---|---|
| Researcher | Finds the right ticker (AAPL or AAPL.DE?), asks about your portfolio one question at a time, pulls data and news, and writes a fact sheet. No opinions. |
| Bull | Makes the strongest honest case to buy. |
| Bear | Makes the strongest honest case against. |
| AI Analyst | Checks how much the company depends on AI and what an AI slowdown would do to it. |
| Judge | Throws out claims without proof, weighs the debate against your portfolio, and gives the verdict with a confidence level. |

## The grade

Before the debate, every stock gets an A+ to F grade. It's the grading algorithm I built for Meyka AI, a stock research app that reached 800K monthly users, now open source.

It has 8 parts, each scored 0 to 100:

| Part | Weight | What it checks |
|---|---|---|
| Sector | 16% | P/E, earnings growth, and 1-year return vs the sector ETF |
| Industry | 16% | The same, vs the industry ETF |
| Key metrics | 16% | ROE, free cash flow yield, P/E, debt to equity |
| Analyst consensus | 14% | Strong buy to strong sell counts |
| Financial growth | 12% | Revenue, net income, and operating cash flow growth |
| Index | 11% | Return vs its home index over 1, 3, and 5 years |
| Price target | 8% | Analyst mean target vs price |
| Company rating | 7% | Needs FMP data. Skipped on yfinance for now |

Missing parts are skipped and their weight is spread over the rest. The agents argue over the grade, and the Judge has to explain if its verdict goes against it.

## Find stocks with the Finviz screener

Ask in plain words:
- "Find me large, profitable companies with low debt that analysts like"
- "AI stocks with sales growing over 20%"
- "Dividend stocks over 3% with a safe payout"
- "What are insiders buying this week?"

The Researcher turns that into Finviz filters, runs the screen, and shows you:
- the top matches in a short table
- the filters in plain words
- a Finviz link you can open and change

Then it grades the top 5 to 10 and asks which one you want debated.

It knows all 79 Finviz filters with 2,273 options, 33 signals (new highs, upgrades, insider buying, chart patterns), and 117 columns. The codes were checked on finviz.com itself, not guessed. Built a screen on finviz.com already? Paste the URL and it runs it exactly as you built it, even with filters it doesn't know yet.

US-listed stocks only. Finviz is scraped, so it's slow (about a second per 20 rows) and meant for personal use.

## How a run works

1. **Intake.** The Researcher confirms the exact stock and asks if you own it, what else you hold, how long you plan to hold, and how much risk you can take. Say "just analyze it" to skip.
2. **Research.** Price, valuation, financials, analyst ratings, insider trades, and news from the last 30 days.
3. **Opening round.** The Bull, Bear, and AI Analyst each make their case.
4. **Rebuttal.** Each one attacks the others' weak points and admits what it lost.
5. **Verdict.** The Judge shows its reasoning, what it threw out, and what would change its mind.

## Example

```
You: Should I buy NVDA?

Researcher: Before I start, what should I call you?
You: Huzaifa
Researcher: I'll use NVDA on NASDAQ, priced in USD. Do you own any NVDA right now?
...

# NVDA: WAIT (Medium confidence)
Huzaifa, here's where the debate landed...
```

## Install

### The easy way
Paste this into Claude Code:

```
Install the Claude skill from https://github.com/huzaifazahoor/claude-stock-debate. Clone it, copy the stock-debate folder into ~/.claude/skills/, and install the Python packages from stock-debate/scripts/requirements.txt.
```

Start a new session after it finishes, then ask "Should I buy Apple?"

### Claude Code, by hand
Copy the `stock-debate` folder into your skills folder:

```bash
git clone https://github.com/huzaifazahoor/claude-stock-debate.git
cp -r claude-stock-debate/stock-debate ~/.claude/skills/
pip install -r ~/.claude/skills/stock-debate/scripts/requirements.txt
```

Then ask Claude: "Run a stock debate on NVDA."

### Claude apps (web and desktop)
1. Zip the `stock-debate` folder.
2. Upload it as a skill in Claude's settings.
3. Turn on code execution and web search.

## What it needs

- **Code execution** to run the yfinance scripts. Without it, the agents use web search only.
- **Web search** for news, rating changes, and filings. Without it, confidence is capped.
- **Browser** (optional): Claude in Chrome or the desktop app's built-in browser, for pages search can't read well.
- **Subagents** (optional): in Claude Code, each agent runs as its own subagent. Without them, Claude plays each role in turn.

## Troubleshooting

### "Yahoo Finance is blocked"
Some Claude environments run code in a cloud sandbox that blocks most websites, including Yahoo Finance. The skill still works, but it falls back to web search and caps confidence at Medium.

To get the full data:
- **Best:** run it in Claude Code on your own computer. yfinance works there.
- **Claude apps:** if your settings let you allow network domains for code execution, add `query1.finance.yahoo.com`, `query2.finance.yahoo.com`, `fc.yahoo.com`, and `guce.yahoo.com`. On a Team or Enterprise plan, an admin may need to do this.

## Files

```
stock-debate/
  SKILL.md              main flow
  agents/
    researcher.md
    bull.md
    bear.md
    ai-analyst.md
    judge.md
  utils/
    important.md        rules that beat Claude's defaults. Add new fixes here
    sources.md          where to find what (ratings, filings, news, IPOs)
    style.md            how the agents talk to you
    data-guide.md       how to read every yfinance field, its units, and its traps
    finviz-guide.md     how to turn plain words into Finviz filters, recipes, signals, columns
  scripts/
    resolve_ticker.py   lists real listings for a name or ticker
    fetch_data.py       pulls price, technicals, financials, analysts, news
    portfolio_fit.py    checks weight, sector overlap, and concentration
    grade.py            A+ to F grade, the Meyka AI grading algorithm on yfinance data
    finviz_screen.py    runs a Finviz screen from filter codes or a pasted URL
    finviz_map.json     every Finviz filter, option, signal, column, and sort order with URL codes
    finviz_raw/         raw verified codes from finviz.com and the console script that captures them
    requirements.txt
```

## Limits

- Data comes from yfinance, which is unofficial. Prices can be delayed, and Yahoo sometimes blocks heavy use. Big numbers get checked against a second source.
- yfinance has no "AI revenue" field, so the AI Analyst estimates from filings and says when it's guessing.
- New listings have little data, so confidence is capped at Medium.
- The Finviz screener is US stocks only and scrapes finviz.com, so it can break when Finviz changes its page. Run `python stock-debate/scripts/finviz_screen.py --refresh-map` to pick up new filters.
- Agents can still make mistakes. The Judge throws out unsourced claims, but always check the facts yourself.

## Disclaimer

This is an AI research tool, not financial advice. It is not a licensed financial advisor. Data can be delayed or wrong. Do your own research and think about talking to a licensed advisor before you trade. You're responsible for your own decisions.

## Author

Built by [Huzaifa Zahoor](https://huzaifazahoor.online), stock market developer. I build stock screeners, alert systems, trading bots, and AI research tools.

Issues and pull requests are welcome.

## License

MIT
