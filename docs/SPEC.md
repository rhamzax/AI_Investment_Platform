# Agentum: Spec v1

Name: **Agentum** (agent + *argentum*, Latin for silver). The app is still called Thesis Arena in the code until task M0-8 renames it. Built on the existing `AI_Investment_Platform` repo.

**The product:** describe a trading strategy in plain English. An AI agent builds it, Lean verifies it follows the rules, and you paper trade it.

**How it is made:** one person running a company of AI agents. Fourteen roles today, working together over A2A.

These are two separate stories. Keep them separate in demos and posts.

**No real money.** This is a testing tool, not a broker or an adviser. It never places a live order, holds money or tells anyone what to buy. Every results page says "Simulated results, not investment advice."

Items marked **[default]** are choices made for you so work can start. Change them here first, then in code.

---

## 1. The company and the product

The company builds and maintains the product. The agents inside the product are a separate, small set.

| | The company (14 agents) | Agents in the product (a few) |
|---|---|---|
| What it does | Plans, builds, tests, reviews and documents the software | Turn a user's idea into a strategy inside the app |
| Where it lives | `.claude/agents/` (job descriptions), `company/` (A2A services) | `backend/agents/` |
| Runs on | A2A between agents, Claude Code inside each one | LangGraph + FastAPI (already in the repo) |
| Models set in | `.claude/team.json` | Backend settings |
| Judged by | Tests, code review, your approval | Valid strategies, correct backtests, users who finish |

### How the company works

```
You ──▶ Orchestrator (Claude Code, interactive)
             │  A2A: brief out, result back
             ├─▶ Product Manager      ├─▶ QA Engineer
             ├─▶ System Architect     ├─▶ Code Reviewer
             ├─▶ Backend Engineer     ├─▶ DevOps Engineer
             ├─▶ Frontend Engineer    └─▶ Docs Writer
             ├─▶ Quant Engineer
             └─▶ Proof Engineer
```

- Each of the 13 roles below the orchestrator is its own service with its own A2A agent card. The orchestrator finds a role by its card and sends it a task.
- Fourteen roles does not mean fourteen at once. At most five work at a time, on different files, because you review everything.
- Only the orchestrator hands out work. Roles do not call each other, so every request is easy to trace.
- Every brief, answer, model, time and cost is saved to `.company/messages.jsonl`.
- **Why A2A here:** a role can move to another vendor's coding agent without changing the others. Do this for at least one role before launch (task M0-9), because it is the part plain Claude Code subagents cannot show.
- To hire a role, add its job description in `.claude/agents/` and its model in `.claude/team.json`. Nothing else changes. Hire when there is real work for it.
- Services listen on your computer only and need a token. Do not put them on the internet: they can edit your code.

## 2. What exists today

| Piece | State | Plan |
|---|---|---|
| Bull, Bear, Judge agents (`backend/agents/`) | Working, run in sequence | Keep as the research desk |
| `get_llm()` in `agents/llm.py` | Supports any LangChain provider, but one model is hard-coded for all agents | Extend to one model per role |
| Five data sources and cache (`backend/ingestion/`) | Working | Keep |
| Holdings, Explore and ticker pages (Next.js 16) | Working | Restyle and extend |
| `positions` table | Typed in by hand, shared by everyone | Give each row an owner |
| Strategies, backtests, user accounts | Missing | Build |
| Login | None. CORS is open and every table policy allows all reads and writes | **Fix before anyone else signs up (M0)** |

## 3. Product scope

### 3.1 What a user does
1. Signs in with Google, Apple or a code sent by email. There are no passwords.
2. **Describes an idea:** "Buy S&P 500 stocks when they drop hard but are still in an uptrend."
3. **The Strategist agent works out how to build it.** It asks at most 2 questions if something important is unclear, then writes a **StrategySpec** (section 5).
4. **Checks the rules in plain English:** "Buy when RSI(14) is below 30 and the price is above its 200-day average." The user can edit them or ask for a change.
5. **Runs a backtest** and sees it against buying and holding SPY.
6. **Sees whether it is verified** (section 6): Lean has checked the rules, and its results match.
7. **Starts paper trading it** with $50,000 of pretend money, and gets a daily summary.
   Users can also buy and sell stocks themselves in the same kind of pretend account.
8. **Saves, changes and compares** versions.

The app explains results. It never says a strategy is good to use with real money.

### 3.2 Screens

| Screen | Must have |
|---|---|
| Landing and sign-up | What it does, one example result, sign-up, sign-in |
| New strategy | Idea box, a few example ideas, agent progress, rules in plain English |
| Results | Growth chart against SPY, key numbers, trade list, held-out period, warnings |
| Paper trading | Account value against SPY since the start date, positions, orders with the rule that caused each one, pause and stop buttons |
| My strategies | Saved strategies, versions, side-by-side comparison of two |
| Account | Usage left today, download my data, delete my account |

**Phone first.** Most people will arrive by tapping a link on LinkedIn or X, often inside that app's own browser. So:
- Every screen is designed and tested at 390 px first, then widened for desktop
- The landing page explains the product and shows an example result before asking for an account
- Shared links show a proper preview image, title and description
- Sign-up works inside the LinkedIn and X browsers, including when the email link opens in a different browser
- The site can be added to the home screen, where it opens full screen with its own icon. It is still a website, not an app store app

### 3.3 Agents in the app

| Role | Type | Job |
|---|---|---|
| Strategist | LLM, new | Idea to StrategySpec, and answers "what do these results mean?" |
| Validator, backtester and paper trader | **Code, not an LLM** | Checks the spec, calculates every number and places every pretend order |
| Verifier | **Lean, not an LLM** | Checks the rules cannot see the future, and recalculates the orders |
| Review team (analysts, bull, bear, trader, risk, fund manager) | LLM, being built | Reviews a strategy. Open to every signed-in user while Hamza is the only user. Decide again before anyone else signs up: buy or sell verdicts could look like investment advice |

**Core rule: agents propose, code decides.** The LLM never calculates a result or writes code that runs. Numbers in its explanations must come from the backtest output.

If a spec fails validation, the errors go back to the Strategist, at most 3 times. Then the user gets a clear message, not a broken strategy.

### 3.4 When an idea is not supported
Some ideas need something the app cannot do yet, such as options or news signals. The Strategist says which part is missing, offers the closest version it can build, and saves a **feature request**.

You review those requests and choose which ones the company builds. That gives you the best story in the project: *a user asked for something, and my agents shipped it.*

**User text never goes straight to the coding agents.** Someone could type instructions meant to trick them. You rewrite each request as a task yourself.

### 3.5 Limits per user
Every idea costs you model fees, so limits exist from the first sign-up.

| Limit | Value [default] |
|---|---|
| Strategist requests | 10 a day |
| Backtests | 50 a day, 1 at a time |
| Saved strategies | 25 |
| Strategies being paper traded | 3 |
| Idea length | 1,000 characters |
| Total model spend, all users | $5 a day, then new ideas pause until tomorrow. Backtests keep working |

An account can be freed from the first three limits by setting `no_limits` on it in Supabase (Hamza's is, 2026-12-24). It still has the shared model spend limit, one running test at a time and the idea length.

### 3.6 Company view
A page only you can open: the 14 agents, who is working, a timeline of A2A messages, and cost, read from `.company/messages.jsonl`.

### 3.7 Not in v1
Real trading, options, crypto, short selling, margin, backtests on intraday data, sharing or copying strategies, payments, mobile app, letting users run their own code. Testing across every S&P 500 company comes after launch. Until then, users can test on SPY, which tracks the S&P 500, and on up to 25 tickers.

## 4. Paper trading rules

Each user has their own pretend account, stored in our database. It starts with $50,000. No outside broker is involved.

**Orders people place themselves:** a market order fills at the latest price while the US market is open, with 0.05% slippage, and otherwise at the next open. The screen shows the time of the price, which can be delayed. Limit orders wait for their price. Cash is the only limit on size.

**Orders a strategy places:**

- After each US trading day, the scheduler checks every running strategy using that day's close
- Orders fill at the **next day's open**, the same as in a backtest, with 0.05% slippage [default]
- If a price is missing, the order waits. It is never filled at a guessed price
- Running the same day twice must not place an order twice
- Paper trading uses the same strategy and order code as the backtester. If the two ever disagree on the same days, that is a bug

| Rule | Limit [default] |
|---|---|
| Direction | Long only, no borrowing |
| Largest position, strategies only | 10% of account value. Single-ticker strategies such as SPY may use 100% |
| Loss stop | Strategy down 20% from its high: pause it and tell the user |
| Stop button | Users can pause their own strategy. You can pause everything |

## 5. StrategySpec

Strategies are data, not code. This makes them safe to run, easy to test and readable.

```json
{
  "version": 1,
  "name": "Oversold large caps",
  "universe": ["AAPL", "MSFT", "GOOGL", "SPY"],
  "schedule": "daily_after_close",
  "entry": {"all": [
    {"left": {"indicator": "rsi", "period": 14}, "op": "<", "right": {"value": 30}},
    {"left": {"field": "close"}, "op": ">", "right": {"indicator": "sma", "period": 200}}
  ]},
  "exit": {"any": [
    {"left": {"indicator": "rsi", "period": 14}, "op": ">", "right": {"value": 55}},
    {"rule": "max_holding_days", "value": 20},
    {"rule": "stop_loss_pct", "value": 8}
  ]},
  "sizing": {"type": "percent_of_equity", "value": 5},
  "max_positions": 20,
  "rank_by": {"indicator": "rsi", "period": 14, "order": "lowest_first"}
}
```

- Fields: `open`, `high`, `low`, `close`, `volume`
- Indicators: `sma`, `ema`, `rsi`, `highest`, `lowest`. They use the close unless `of` names another field
- A field or indicator can also take `days_ago` (0 to 250, its value that many trading days earlier) and `times` (multiply it, up to 100). So "drops more than 5% in a day" is close < close with `days_ago` 1 and `times` 0.95
- Exit rules: `max_holding_days`, `stop_loss_pct`, `gain_target_pct` (take profit)
- `schedule`: `daily_after_close`, `overnight` (buy at the close, sell at the next open) or `open_to_close` (buy at the open, sell at the same day's close). The last two have no `exit`, and may leave out `entry` to trade every day
- Common trading words are accepted where daily prices can test them: uptrend, moving average, momentum, support, resistance, breakout, consolidation, oversold, gap, volume spike, overnight, day trade, swing trade, stop loss, take profit. Anything else is refused with what is missing, never swapped for a different rule
- A new rule that can never be true is refused
- Operators: `<`, `>`, `crosses_above`, `crosses_below`
- `universe` is a list of 1 to 25 tickers, such as `["SPY"]`. `"sp500"` comes after launch
- At most 6 conditions
- When more stocks qualify than there is room for, `rank_by` decides. Without it, ticker order decides, so results stay repeatable
- Unknown keys are rejected
- Specs never change once saved. An edit creates a new version, and a new version needs new approval

## 6. Backtest rules

- Signals use data up to today's close. With `daily_after_close`, fills happen at the **next day's open**
- `overnight` and `open_to_close` decide after the close too, for the next trading day. `overnight` buys at that day's close and sells at the open after it. `open_to_close` buys and sells on that day
- Slippage of 0.05% per trade [default], no commission
- Same indicator and signal code everywhere
- The last 30% of the period is held out and shown separately. The Strategist never sees its results
- Always show: return, max drawdown, number of trades, win rate, Sharpe, and SPY over the same dates
- A backtest finishes in under 10 seconds for one ticker [default]
- Count how many versions a user has tried, and warn that trying many makes a lucky result more likely
- Fewer than 30 trades: show a "too few trades to judge" warning
- Same spec and same data must give the same result

**S&P 500 warning (for later):** the list of companies is today's members, so it leaves out companies that failed or were removed. That makes past results look better than they would have been. Show this next to every S&P 500 result. Testing on SPY itself does not have this problem.

### What "Verified" means

Lean is a language where the computer checks mathematical proofs. The first version is in `verify/` and its proofs already pass. It covers one stock, all in or all out.

| Proved | In plain English |
|---|---|
| `Rule.no_look_ahead` | Changing any future price never changes today's decision. This holds for every strategy the language can express, so new strategies need no new proof |
| `run_no_look_ahead` | The same for the whole account over time |
| `run_cash_nonneg` | Cash never goes below zero, so there is no hidden borrowing |

The proofs are about the Lean version of the rules, not the Python code. Two checks connect them:
1. **In tests:** run thousands of random price histories and strategies through both. Every order must match.
2. **For each user's strategy:** run the backtest in both. If every order matches, the strategy gets the **Verified** badge. If not, show no badge and report a bug.

**Verified does not mean profitable.** Say so next to the badge: "Verified means this test followed the rules and could not see the future. It does not mean the strategy will make money."

It also does not prove that the price data is right or that the agent understood the idea. That is why the user sees the rules in plain English.

Still to add in Lean: `ema`, `rsi`, slippage, position limits, several stocks, and an executable that reads a StrategySpec. Do not show the badge for a strategy that uses anything Lean does not cover yet.

## 7. Architecture

```
Next.js ──reads own rows──▶ Supabase (Auth + Postgres) ◀──writes── FastAPI
   └──────all changes, with the user's login token──────────────▶   │
                                                                    ├─ agents/    Strategist (LangGraph)
                                                                    ├─ strategy/  spec schema, indicators, signals
                                                                    ├─ backtest/  simulator, background jobs
                                                                    ├─ paper/     pretend accounts, daily scheduler
                                                                    ├─ verify/    calls the Lean checker (repo root)
                                                                    ├─ market/    PriceProvider and price cache
                                                                    └─ limits/    usage and spend caps
```

**Data ownership:** every user table has a `user_id`. Database policies let a user read only their own rows. FastAPI uses the secret key, which skips those policies, so **every backend query must also filter by the signed-in user**. Test this with two accounts.

**New tables:** `profiles`, `strategies`, `strategy_versions`, `backtests`, `paper_accounts`, `paper_orders`, `usage`, `feature_requests`, `agent_runs`, `prices_daily`.

### Market data: settle this before a public launch
yfinance, which the app uses today, says Yahoo's data is for personal use only. Many cheap data plans also do not allow showing data to your own users. So:
- All price access goes through one `PriceProvider`, so the source can change without touching the backtester
- Use the current source while you are the only user
- Before other people sign up, get a source whose terms allow it, **in writing**. Ask providers directly and say it is a free student project
- If none agrees at a price you can pay, launch the public version with made-up sample data, clearly labeled, and show real data in your own demo video
- Never let users download raw prices. The day-by-day view of a backtest shows daily prices. It is open to every signed-in user while Hamza is the only user, and must close or change source before anyone else signs up

## 8. Milestones

Each one ends with something you can demo. Do not start the next until its "done when" passes.

| | Build | Done when | Target |
|---|---|---|---|
| **M0 Accounts and safety** | Sign-up, sign-in, per-user data, locked-down policies, limited CORS, backend tests | Two test users cannot see or change each other's data, and tests run with one command | Mid Jan |
| **M1 Idea to backtest** | StrategySpec, indicators, backtester, Strategist, results page | You type an idea and get a correct backtest against SPY. One simple strategy matches a hand calculation | Mid Feb |
| **M2 Paper trading** | Pretend accounts, daily scheduler, paper trading screen, stop buttons | One strategy runs for 10 trading days with no missed or duplicate orders | Mid Mar |
| **M3 Verified** | Lean covers the whole strategy language, matching checks, Verified badge | 10,000 random cases match, and a deliberately broken backtester loses the badge | Early Apr |
| **M4 Launch** | Data rights settled, limits, feature requests, second AI vendor, terms and privacy pages, account deletion, company view, demo video | 5 people outside your friends paper trade a strategy without your help | Late Apr |
| **Later** | Testing across all S&P 500 companies | | After graduation |

Limits on model spending must be in place before anyone but you can sign up.

If time runs short, stop after M2 and show the Lean proofs you already have on their own.

## 9. Proof for the "one person" story

Record this from day one in `docs/BUILD_LOG.md`. It cannot be reconstructed later.

- Tasks finished, and tasks that needed you to step in
- Bugs caught by QA or review before merge, and bugs found after
- Model cost per task and per milestone
- Your own hours
- Users who signed up, and how many finished a backtest
- Feature requests received, and how many the company shipped

**Experiment worth posting:** give the same 5 tasks to one agent and to the full team. Compare cost, time and defects, whichever wins.

**The headline:** "Can one person run a 100-person company? I'm finding out." It is ambitious and true. Only state a number of agents as a fact if that many exist and do real work, because people will ask to see them.

**Claims to avoid:** "beats the market", "proven to make money", "real broker", or "first" at any of this.

## 10. Decisions for you

1. Which model runs the Strategist? It must use an API key you pay for, not your Claude subscription. [default: a mid-priced Claude model, compared with a cheaper one on 20 sample ideas]
2. Open sign-up at launch, or invite codes? [default: invite codes first]
3. Is your course project partner fine with this continuing in the shared repo, or should it move to a new one? [default: a `v2` branch until you decide]
4. Before a public launch, get advice on whether the rules for investment advisers or privacy law affect you. This spec is not legal advice.
