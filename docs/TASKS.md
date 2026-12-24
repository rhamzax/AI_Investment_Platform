# Task board

Status: `todo`, `doing`, `review`, `done`, `blocked`, `dropped`. The orchestrator keeps this file current.
Later milestones are broken into tasks when the one before them is done.

## M0: Accounts and safety

| ID | Task | Owner | Depends on | Status |
|---|---|---|---|---|
| M0-1 | Design accounts: Supabase Auth sign-up with email confirmation, `user_id` on every user table, the owner role, how FastAPI checks the token, and what happens to existing rows | system-architect | | review |
| M0-2 | Add `pytest` setup and `backend/tests/`, with a test for `/health` | backend-engineer | | done |
| M0-3 | Replace the "allow all" table policies so a user can read only their own rows, and only the backend can write | backend-engineer | M0-1 | review: built and reviewed, waits for Hamza to approve the live database change |
| M0-4 | Require a valid login token on every FastAPI route except `/health`. Filter every query by the signed-in user. Limit CORS to configured origins. Make the bull, bear and judge routes owner only | backend-engineer | M0-1, M0-2 | review: built and reviewed, waits for Hamza to approve the live database change |
| M0-5 | Sign-up, sign-in and sign-out pages, password reset, and token sent with every backend request | frontend-engineer | M0-1 | done |
| M0-6 | Write tests with two user accounts for signed-out and wrong-user requests from the spec, without reading the implementation | qa-engineer | M0-1 | todo |
| M0-7 | Security review of the whole milestone | code-reviewer | M0-3 to M0-6, M0-8 | todo |
| M0-8 | Rename the app from Thesis Arena to Agentum in visible text, page titles and the README. Do not rename folders, database tables, Docker images or the repo | frontend-engineer | | done |
| M0-9 | Optional now, needed before M4. Add a second runner in `company/worker.py` so one low-risk role uses another vendor's coding agent. Same limits as Claude: no commits, no pushes, a cost or time cap. Hamza chooses the vendor | devops-engineer | M0-8 | todo |
| M0-10 | Own the Jenkins pipeline: explain it, run the backend tests in it, and list what M0 logins will need | devops-engineer | M0-2 | done |
| M0-11 | Fix the lint error in `TickerSearchInput.tsx` (setState inside an effect), which was there before v2 work began | frontend-engineer | | done |
| M0-12 | Selenium tests for sign-up, sign-in, sign-out and password reset, and a signed-in session for the existing Selenium tests | qa-engineer | M0-1 | done |
| M0-13 | Take EC2, the server containers and Kubernetes out of the pipeline. Keep Terraform and propose what it should manage | devops-engineer | M0-10 | done |
| M0-14 | Product review of the current app from screenshots: what to change, most important first | product-manager | | done |
| M0-15 | Style guide and mock-ups in the Robinhood and Wealthsimple style, with our own colours. Hamza picks before anything is built | product-designer | | done |
| M0-16 | Build the approved look (`docs/design/new-look/`) and the sign-in page with passkeys and an email code. Google and Apple stay hidden | frontend-engineer | M0-15, M0-20 | review |
| M0-17 | Redesign sign-up and login as a short step-by-step flow, in the Wealthsimple style | product-designer | M0-15 | dropped |
| M0-18 | Phone-first pass over every mock-up, plus the landing page people reach from a shared link | product-designer | M0-17 | dropped |
| M0-19 | Link previews for LinkedIn and X, home screen icon and full-screen mode, and a check inside both apps' browsers | frontend-engineer | M0-16 | todo |
| M0-20 | Sign in with Google and Apple in place of passwords: design and mock-ups first, then build | system-architect, product-designer, then frontend-engineer | M0-5 | doing |
| M0-22 | Host the app so every change can be opened on a phone: ready the setup, find CORS and other deploy problems, then deploy | devops-engineer | M0-3, M0-4; Amazon with Terraform | doing |
| M0-21 | Six colour schemes on the same screens, for Hamza to compare | colour-designer | | done |
| M0-22 | Mock-ups of the supporting pages: strategies, comparison, account, limits, errors | app-designer | | done |
| M0-23 | Stop the hydration warning caused by browser extensions | frontend-engineer | | done |
| M0-24 | Fail the Selenium tests on any browser console error, on every page, phone and desktop | qa-engineer | M0-12 | doing |
| M0-25 | Product review of the first mock-ups | product-manager | M0-15 | done |

**M0 acceptance checks**
- With no login, every table read returns nothing and every write fails, using the publishable key
- User A cannot read, change or delete anything of user B's, through the database or the backend
- With no token, every backend route except `/health` returns 401
- The existing features (add a holding, generate a thesis, refresh prices) still work for the owner when signed in
- `pytest` runs with one command and passes
- No screen or page title still says Thesis Arena

## M1: Idea to backtest

| ID | Task | Owner | Depends on | Status |
|---|---|---|---|---|
| M1-1 | StrategySpec schema, indicators and signals, with proof by test that no signal uses future prices | quant-engineer | | done |
| M1-2 | Backtester: next-day fills, slippage, held-out period, SPY comparison, warnings | quant-engineer | M1-1 | done |
| M1-3 | PriceProvider: one place all prices come from, with a sample one for tests | backend-engineer | | done |
| M1-4 | Design: tables, routes, running a test, and the Strategist | system-architect | M0-1 | done |
| M1-5 | The M1 screens (new idea, strategies, results), built against sample rows that never reach a production build | frontend-engineer | M0-16 | review |
| M1-6 | The Strategist (idea to checked rules) and plain-English rules written by code. No routes yet | backend-engineer | M1-1 | done |
| M1-7 | Hand-worked backtest tests, written without seeing the backtester | qa-engineer | M1-1 | done |
| M1-8 | A real sidebar on desktop, icon tabs on phones, and one icon set across the app | frontend-engineer | M1-5 | review |
| M1-9 | Build the approved pages from `more-pages.html`: Home, strategies, one strategy, Strategist steps, results, compare, account. No artwork inside the app | frontend-engineer | M1-8 | review |
| M1-10 | The rest of the 11 approved pages (Verified, paper paused, terms, states), honest loading animations, and the Jost font | frontend-engineer | M1-9 | review |
| M1-11 | Change the AI model in one setting: Opus while building, a cheaper one at release | backend-engineer | M1-6 | done |
| M1-12 | Connect the real idea flow: tables, login check on the new routes, saving ideas and running tests | backend-engineer | M1-2, M1-6 | done |
| M1-13 | Remove all sample data. Every page reads real rows and calls the real routes | frontend-engineer | M1-12 | done |
| M1-14 | Every page on the Holdings scale, plus the screen review findings | frontend-engineer | M1-13 | done |
| M1-15 | Show positions that were never sold in a result | quant-engineer, frontend-engineer | M1-12 | done |
| M1-16 | A second AI model and a busy screen for outages, and saved prices | backend-engineer, frontend-engineer | M1-12 | done |
| M1-17 | A permanent browser test from idea to result | qa-engineer | M1-13 | done |
| M1-18 | Final review of M1-14 to M1-16, and its two backend fixes | code-reviewer, backend-engineer | M1-16 | done |
| M1-19 | SPY stands beside every backtest return, just as prominent | frontend-engineer | M1-14 | done |
| M1-20 | Overnight and same-day trading, plus breakouts, gaps, volume spikes and take profit | quant-engineer | M1-19 | done |
| M1-21 | The Strategist understands common trading words, and says plainly what it can't test | backend-engineer, frontend-engineer | M1-20 | doing |
| M1-22 | Catch rules that can never trigger, and say when a test bought nothing | quant-engineer, backend-engineer, frontend-engineer | M1-20 | doing |
| M1-23 | Inspect any date in a backtest: values, holdings, trades, the reason with real numbers, and how each figure is worked out | system-architect, product-designer | M1-20 | doing |
| M1-24 | The Core Position method as a strategy users can test in the app, with each day's orders | system-architect, quant-engineer, backend-engineer, frontend-engineer | M1-23 | parked: Hamza, 2026-12-24 |
| M1-25 | Edit rules page in plain sentences with styled inputs | frontend-engineer | M1-20 | done |
| M1-26 | Results open with one big chart and a table: strategy, QQQ and SPY with ending value, return, yearly growth and biggest fall | quant-engineer, backend-engineer, frontend-engineer | M1-23 | done |
| M1-27 | Follow the TradingAgents paper: its measurements in every backtest, and its team of agents reviewing a strategy | system-architect | M1-26 | done |
| M1-28 | Agents that keep trying to improve a strategy, without fooling themselves on past prices | system-architect | M1-27 | done |
| M1-29 | Paper part A: MACD, Bollinger, ATR and the other named indicators, its five comparison strategies, and Sharpe with a risk-free rate (`docs/design/M1-27.md` A1 to A5) | quant-engineer, backend-engineer, frontend-engineer | M1-27 | doing |
| M1-30 | Paper part B: the team of agents reviews a strategy (`docs/design/M1-27.md` B1 to B6) | backend-engineer, frontend-engineer, qa-engineer | M1-29 and Hamza's approval | todo |
| M1-31 | Check every backtest result against a second, separately written backtester, on real and random prices | qa-engineer | M1-26 | doing |
| M1-32 | Agents that keep improving a strategy by themselves until stopped (`docs/design/M1-28.md`) | quant-engineer, backend-engineer, frontend-engineer, qa-engineer | M1-28, M1-29 | todo |

M1-4 breaks down the rest: saving strategies (needs M0-3), the Strategist, and the Home, new test and results screens.

## M2: Paper trading (outline)
Pretend accounts, order and fill code shared with the backtester, daily scheduler, paper trading screen, pause and stop buttons.

| ID | Task | Owner | Needs | Status |
|---|---|---|---|---|
| M2-1 | Practice brokerage: $50,000 account, Explore, stock page, buy and sell, portfolio | backend-engineer, frontend-engineer | M0-1 | doing |
| M2-2 | Tests that try to break ordering: two users, double taps, overspending | qa-engineer | M2-1 | todo |
| M2-3 | Strategies place practice orders each day, with pause and stop | quant-engineer, backend-engineer, frontend-engineer | M2-1 | todo |
| M2-4 | Apply stock splits and dividends to practice holdings | quant-engineer | M2-1 | todo |
| M2-5 | Fill orders at the latest price while the market is open, no size limit on your own orders, day-by-day view for every signed-in user | backend-engineer, frontend-engineer | M2-1 | todo |

## M3: Verified (outline)
Add `ema`, `rsi`, slippage, limits and several stocks to `verify/`. Lean executable that reads a StrategySpec. Random matching tests against Python. Verified badge and its wording.

## M4: Launch (outline)
Data source with written permission, usage and spend limits, feature requests, terms and privacy pages, account deletion, monitoring, company view with A2A timeline, demo video.

## Later
Testing across all S&P 500 companies.
