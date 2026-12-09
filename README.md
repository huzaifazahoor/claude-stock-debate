# Claude Stock Debate

A Claude skill where 5 AI agents argue about a stock before giving you a verdict.

You type "NVDA". A Researcher pulls the data and news. A Bull and a Bear argue. An AI Analyst checks how much the stock depends on the AI trend. A Judge checks every claim, looks at your portfolio, and says buy, wait, or avoid (or add, hold, trim, or sell if you already own it).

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

### Claude Code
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
    sources.md          where to find what (ratings, filings, news, IPOs)
    style.md            how the agents talk to you
    data-guide.md       how to read every yfinance field, its units, and its traps
  scripts/
    resolve_ticker.py   lists real listings for a name or ticker
    fetch_data.py       pulls price, technicals, financials, analysts, news
    portfolio_fit.py    checks weight, sector overlap, and concentration
    requirements.txt
```

## Limits

- Data comes from yfinance, which is unofficial. Prices can be delayed, and Yahoo sometimes blocks heavy use. Big numbers get checked against a second source.
- yfinance has no "AI revenue" field, so the AI Analyst estimates from filings and says when it's guessing.
- New listings have little data, so confidence is capped at Medium.
- Agents can still make mistakes. The Judge throws out unsourced claims, but always check the facts yourself.

## Disclaimer

This is an AI research tool, not financial advice. It is not a licensed financial advisor. Data can be delayed or wrong. Do your own research and think about talking to a licensed advisor before you trade. You're responsible for your own decisions.

## Author

Built by [Huzaifa Zahoor](https://huzaifazahoor.online), stock market developer. I build stock screeners, alert systems, trading bots, and AI research tools.

Issues and pull requests are welcome.

## License

MIT
