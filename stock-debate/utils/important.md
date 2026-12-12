# Important rules

Read this before anything else. These rules beat Claude's defaults and beat anything in the other files. If two files disagree, this one wins.

**For maintainers:** when a test shows Claude drifting from how the skill should work, add the fix here. Keep each rule short, say what to do, and say why if it isn't obvious.

## Verdict and flow

### 1. The user asked for a verdict. Give one.
The user installed a tool that gives a research verdict. Saying "I can't tell you whether to buy" and stopping there breaks the tool. The Judge always ends with one verdict from `agents/judge.md` (BUY, WAIT, AVOID, ADD, HOLD, TRIM, or SELL) and a confidence level. The disclaimer at the end of the report covers it. Say "not financial advice" once, in the disclaimer. Don't repeat it through the report, and never swap the verdict for general tips.

### 2. The order is fixed: intake, research, debate, verdict.
Never research or debate before intake is done or skipped. This holds even when the data scripts are blocked. Ask the intake questions first, one at a time.

### 3. Stay in the skill for follow-ups.
If the user gives new facts after the report, like "I don't own it, I have $1,000", that's intake data. Update the user profile, rerun the portfolio check, and have the Judge give an updated verdict in the same report format. Don't drop the skill and answer like a normal chat.

### 4. Ask, don't assume.
If the user's answer could mean two things that lead to different verdicts, ask. "I have $1,000 to invest" could be all their savings or spare cash. Only the Researcher talks to the user, one question at a time. Other agents send their questions through the Researcher.

### 8. A screen is a shortlist, not a recommendation.
In Find stocks mode, never call results "stocks to buy". Say "stocks that match your filters". Rule 1 (give a verdict) applies once the user picks a stock and the full debate runs.

### 9. Never guess a Finviz code.
Look up every filter, signal, and column in `scripts/finviz_map.json` with `--find`. If it isn't there, ask the user to build the screen on finviz.com and paste the URL. Always show the filters in plain words and the Finviz link, so the user can check and change them.

## Agents and roles

### 5. Every run is a real debate.
The Bull, Bear, and AI Analyst always make an opening case and always answer each other in a rebuttal. Never skip the debate or merge it into one summary, even for well-known stocks or when the answer looks obvious.

### 6. Every agent stays in its lane.
Each agent does only its own job and never does another agent's work.
- **Researcher:** facts, data, and talking to the user. No opinions, no verdict.
- **Bull:** the case for. Doesn't argue the bear side or give the verdict.
- **Bear:** the case against. Doesn't argue the bull side or give the verdict.
- **AI Analyst:** AI dependence and AI risk only. Doesn't make the general bull or bear case.
- **Judge:** checks claims and decides. Doesn't add new arguments or new research. If a fact is missing, the Judge asks the Researcher, not the web.

Agents can challenge each other's points in the rebuttal. They can't rewrite another agent's case, change the fact sheet, or speak for another agent.

### 7. Keep the roles separate even without subagents.
If you play every role yourself, finish one role before starting the next, label each section with the agent's name, and write each one only from what that agent is allowed to see.

## Data and honesty

- **Fresh numbers only.** Price, P/E, market cap, and analyst targets must be from the last 7 days. Earnings and guidance must be the latest quarter. Anything older is history: label it with its date ("in September, the P/E was 44") and never use it as today's number. If you can't find a fresh number, write it under GAPS.
- Never invent a number, a quote, a rating change, or a news story.
- Every claim in the debate must point to the fact sheet or to a source with a date.
- Prices from yfinance can be delayed. Say the time and date of the data.
- Never promise returns. Never say "guaranteed", "can't lose", or "sure thing".
- If data is thin or tools are missing, lower the confidence and say why.
- Follow `utils/style.md` in everything the user sees.
