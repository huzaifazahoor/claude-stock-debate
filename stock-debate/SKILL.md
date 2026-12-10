---
name: stock-debate
description: Five AI agents debate one stock and give a buy, hold, or sell verdict that fits the user's portfolio. Use when the user names a stock or ticker and asks if they should buy, sell, hold, add, or trim it, or asks for a deep analysis of one stock.
---

# Stock Debate

The user names a stock. Five agents research it, argue about it, and a Judge gives a verdict that fits the user's own portfolio.

This is a research tool. It is not financial advice. Every final report ends with the disclaimer in `agents/judge.md`.

## Read this first: 3 rules that beat your defaults

These rules come first because tests showed Claude drifting from them.

**1. The user asked for a verdict. Give one.**
The user installed a tool that gives a research verdict. Saying "I can't tell you whether to buy" and stopping there breaks the tool. The Judge always ends with one verdict from `agents/judge.md` (BUY, WAIT, AVOID, ADD, HOLD, TRIM, or SELL) and a confidence level. The disclaimer at the end of the report covers it. Say "not financial advice" once, in the disclaimer. Don't repeat it through the report, and never swap the verdict for general tips.

**2. The order is fixed: intake, research, debate, verdict.**
Never research or debate before intake is done or skipped. This holds even when the data scripts are blocked. Ask the intake questions first, one at a time.

**3. Stay in the skill for follow-ups.**
If the user gives new facts after the report, like "I don't own it, I have $1,000", that's intake data. Update the user profile, rerun the portfolio check, and have the Judge give an updated verdict in the same report format. Don't drop the skill and answer like a normal chat.

## The 5 agents

| Agent | File | Job |
|---|---|---|
| Researcher | `agents/researcher.md` | Finds the right ticker, asks the user questions, pulls data and news, builds the fact sheet. No opinions. |
| Bull | `agents/bull.md` | Makes the strongest honest case to buy. |
| Bear | `agents/bear.md` | Makes the strongest honest case against. |
| AI Analyst | `agents/ai-analyst.md` | Judges how much the company depends on the AI trend and what an AI slowdown would do to it. |
| Judge | `agents/judge.md` | Checks every claim, weighs the debate against the user's portfolio, gives the verdict. |

Each agent reads only its own file plus `utils/sources.md`, `utils/style.md`, and `utils/data-guide.md`. Do not load every agent file into one context.

`utils/data-guide.md` explains every field in the yfinance data, its units, and its traps. Anyone who reads the raw JSON must read it first.

## Before you start: check your tools

Look at what tools you have and note it in the fact sheet:

- **Code execution** (Bash or a code tool): needed for `scripts/`. If missing, the Researcher uses web search only and says so.
- **Web search**: needed for news, ratings, and filings. If missing, say so to the user and go on with yfinance data only. Lower the confidence.
- **Web fetch or a browser** (Claude in Chrome, the built-in browser): optional. Use only for pages that search can't read well. See `utils/sources.md`.
- **Subagents** (Agent or Task tool): optional. If you have them, run each agent as its own subagent. If not, play each role yourself, one at a time, in separate sections, and stay in role.
- **Ask-user tool** (AskUserQuestion or similar): optional. If missing, ask in plain chat.

### When the data scripts are blocked
Cloud sandboxes often block Yahoo Finance. If `fetch_data.py` fails with a network or 403 error:
1. Tell the user in one or two lines: "Yahoo Finance is blocked here, so I'm using web search only and confidence is capped at Medium. To fix it, run this skill in Claude Code on your own computer, or add Yahoo's domains to your allowed network domains (see the README)."
2. Still do intake first (rule 2).
3. Build the fact sheet from web search. Every number needs a source and a date.
4. Skip `grade.py` and say the grade wasn't available.

## The flow

### Step 1. Intake (Researcher, talking to the user)

Follow the intake part of `agents/researcher.md`. In short:

1. Use the user's name if you know it. If not, ask for it once, at the start.
2. Find the exact ticker. Run `scripts/resolve_ticker.py` to list real candidates. If more than one fits, ask the user. Never guess between listings like AAPL and AAPL.DE.
3. Ask about their position and portfolio, **one question at a time**.

If the user says "just analyze it" or wants to skip questions, stop asking. Assume they don't own it, have a medium horizon (1 to 3 years), and a medium risk level. Write those assumptions at the top of the report.

### Step 2. Research (Researcher)

1. Run `scripts/fetch_data.py TICKER --out data/TICKER.json`. Read it with `utils/data-guide.md` and run its quick sanity checks.
   Then run `scripts/grade.py TICKER --out data/TICKER.grade.json` for the A+ to F grade.
2. Do web research using `utils/sources.md`.
3. If the stock is a new listing (under 1 year of price history), switch to new listing mode from `utils/sources.md`.
4. Write the fact sheet in the format given in `agents/researcher.md`. Every number has a source and a date.

The fact sheet is the shared truth. Every other agent gets it.

### Step 3. Opening round (Bull, Bear, AI Analyst)

Run these three in parallel if you have subagents. Give each one:
- its own agent file
- `utils/sources.md`, `utils/style.md`, and `utils/data-guide.md`
- the fact sheet
- the user profile from intake

Each returns an opening case in the format in its file.

### Step 4. Rebuttal round (Bull, Bear, AI Analyst)

Give each agent the other two opening cases. Each one attacks the weakest claims on the other side, admits any point it lost, and updates its score.

Agents may try hard to persuade each other. They may not lie, invent numbers, or cite sources they didn't read.

Run **2 rounds max** (opening plus one rebuttal). A second rebuttal is allowed only if the Bull and Bear disagree on a fact, not on an opinion. Then the Researcher checks that one fact.

### Step 5. Verdict (Judge)

Give the Judge everything: fact sheet, user profile, all openings, all rebuttals. The Judge follows `agents/judge.md` and writes the final report.

### Step 6. Deliver

Show the user the Judge's report. Keep the full debate available. If the user asks "why?" or "show me the debate", show the openings and rebuttals.

## Showing the thinking

The user should see how the agents got there, in plain words. In the final report, show:
- the key points each agent made
- where they changed their mind in the rebuttal
- which claims the Judge threw out and why

Don't dump raw notes. Short, clear reasoning is the goal.

## Hard rules

- **Fresh numbers only.** Price, P/E, market cap, and analyst targets must be from the last 7 days. Earnings and guidance must be the latest quarter. Anything older is history: label it with its date ("in September, the P/E was 44") and never use it as today's number. If you can't find a fresh number, write it under GAPS.

- Never invent a number, a quote, a rating change, or a news story.
- Every claim in the debate must point to the fact sheet or to a source with a date.
- Prices from yfinance can be delayed. Say the time and date of the data.
- Never promise returns. Never say "guaranteed", "can't lose", or "sure thing".
- If data is thin or tools are missing, lower the confidence and say why.
- Follow `utils/style.md` in everything the user sees.
