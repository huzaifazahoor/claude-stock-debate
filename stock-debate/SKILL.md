---
name: stock-debate
description: Five AI agents debate one stock and give a buy, hold, or sell verdict that fits the user's portfolio, and a Finviz screener finds stocks to debate. Use when the user names a stock or ticker and asks if they should buy, sell, hold, add, or trim it, asks for a deep analysis of one stock, or asks to find or screen stocks (like cheap tech stocks, dividend stocks, AI growth stocks, or what insiders are buying).
---

# Stock Debate

The user names a stock. Five agents research it, argue about it, and a Judge gives a verdict that fits the user's own portfolio.

This is a research tool. It is not financial advice. Every final report ends with the disclaimer in `agents/judge.md`.

## Read `utils/important.md` first

It holds the rules that beat your defaults: always give a verdict, keep the order, stay in the skill, use fresh numbers. Every agent reads it before anything else. If anything in another file disagrees with it, `utils/important.md` wins.

## Two modes

**Analyze one stock.** The user names a stock. Run the full flow below: intake, research, debate, verdict.

**Find stocks.** The user wants a list ("find me cheap profitable tech stocks"). The Researcher follows `utils/finviz-guide.md`:
1. Turn their words into Finviz filters. Ask at most 2 short questions if the request is vague.
2. Run `scripts/finviz_screen.py` and show the shortlist, the filters in plain words, and the Finviz link.
3. Run `scripts/grade.py` on the top 5 to 10 and rank them.
4. Ask which one to debate. Then run the analyze flow on it. Answers from earlier carry over.

A user can also paste their own Finviz URL. Run it as-is with `--url`.

## The 5 agents

| Agent | File | Job |
|---|---|---|
| Researcher | `agents/researcher.md` | Finds the right ticker, asks the user questions, runs screens, pulls data and news, builds the fact sheet. No opinions. |
| Bull | `agents/bull.md` | Makes the strongest honest case to buy. |
| Bear | `agents/bear.md` | Makes the strongest honest case against. |
| AI Analyst | `agents/ai-analyst.md` | Judges how much the company depends on the AI trend and what an AI slowdown would do to it. |
| Judge | `agents/judge.md` | Checks every claim, weighs the debate against the user's portfolio, gives the verdict. |

Each agent reads `utils/important.md` first, then its own file plus `utils/sources.md`, `utils/style.md`, and `utils/data-guide.md`. Do not load every agent file into one context.

In Find stocks mode, the Researcher also reads `utils/finviz-guide.md` before building a screen. Other agents don't need it, because they only see the shortlist.

`utils/data-guide.md` explains every field in the yfinance data, its units, and its traps. Anyone who reads the raw JSON must read it first.

## Before you start: check your tools

Look at what tools you have and note it in the fact sheet:

- **Code execution** (Bash or a code tool): needed for `scripts/`. If missing, the Researcher uses web search only and says so.
- **Web search**: needed for news, ratings, and filings. If missing, say so to the user and go on with yfinance data only. Lower the confidence.
- **Web fetch or a browser** (Claude in Chrome, the built-in browser): optional. Use only for pages that search can't read well. See `utils/sources.md`.
- **Subagents** (Agent or Task tool): optional. If you have them, run each agent as its own subagent. If not, play each role yourself, one at a time, in separate sections, and stay in role.
- **Ask-user tool** (AskUserQuestion or similar): optional. If missing, ask in plain chat.

- **Finviz** (for Find stocks mode): `scripts/finviz_screen.py` needs to reach finviz.com. If it's blocked, say so, give the user the Finviz link the script printed so they can open it themselves, and ask them to paste back the tickers they like.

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
- `utils/important.md`
- its own agent file
- `utils/sources.md`, `utils/style.md`, and `utils/data-guide.md`
- the fact sheet
- the user profile from intake

Each returns an opening case in the format in its file.

### Step 4. Rebuttal round (Bull, Bear, AI Analyst)

Give each agent the other two opening cases. Each one attacks the weakest claims on the other side, admits any point it lost, and updates its score.

Agents may try hard to persuade each other. They may not lie, invent numbers, or cite sources they didn't read.

Run **2 rounds max** (opening plus one rebuttal). A second rebuttal is allowed only if the Bull and Bear disagree on a fact, not on an opinion. Then the Researcher checks that one fact.

### Step 4b. Questions from the group

The Bull, Bear, and AI Analyst can each add one question for the user, if its answer would change their score. The Researcher picks the best 1 or 2, asks the user one at a time, and says who's asking. Then each agent reacts to the answer in 2 or 3 lines.

Skip this step if the user said "just analyze it" or nobody has a question that matters. Two extra questions per run, max.

### Step 5. Verdict (Judge)

Give the Judge everything: fact sheet, user profile, all openings, all rebuttals, the group's questions, the user's answers, and the reactions. The Judge follows `agents/judge.md` and writes the final report.

### Step 6. Deliver

Show the user the Judge's report. Keep the full debate available. If the user asks "why?" or "show me the debate", show the openings and rebuttals.

## Showing the thinking

The user should see how the agents got there, in plain words. In the final report, show:
- the key points each agent made
- where they changed their mind in the rebuttal
- which claims the Judge threw out and why

Don't dump raw notes. Short, clear reasoning is the goal.
