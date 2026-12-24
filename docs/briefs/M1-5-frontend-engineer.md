# M1-5 The M1 screens, built against sample rows

Your branch holds the new look. Read `docs/design/M1-4.md` (sections 1 to 3), `docs/design/PAGES.md`, `docs/design/new-look/` (`home.html`, `strategy.html`, README) and the layouts in `docs/design/mockups/more-pages.html`. Hamza approved the look and these layouts. Change only `ai_investment_platform/`.

Build, phone first, with the existing tokens and components:
1. `/new`: describe an idea (1 to 1000 characters), the Strategist working, up to 2 questions, the rules in plain English to check, idea not supported, failed, daily limit reached, ideas paused. The state follows the `agent_runs` row, and the run id stays in the address so a reload comes back to it.
2. `/strategies`: your strategies, and the empty state.
3. `/strategies/[id]`: rules, versions, change one number.
4. `/strategies/[id]/v/[n]`: the results. Growth chart against SPY, return, max drawdown, trades, win rate, Sharpe, the held-out period shown separately, warnings, and the trade list. Also running, taking longer than usual (after 60 s), and failed.

Rules:
- The tables and routes do not exist yet. Put the row types from M1-4 in one file, and sample rows in one other file. Pages get rows through a few functions in `lib/queries.ts`, so the real reads replace the sample ones in one place.
- Sample rows are for development only. They must never load in a production build, where these four addresses show Not found until the backend is ready. In development every sample page has a visible "Sample data" label.
- The app never works out a performance number. It only formats what is in the row.
- `rules_text`, names, ideas and errors are untrusted: plain text only, never HTML.
- "Tested" is the only badge. Never "Verified", and nothing that suggests a strategy will make money. Gains and losses never rely on colour alone.
- Do not add these pages to the navigation, and leave `/` as it is.
- Use the chart approach the app already has. No new packages.
- Every control is at least 44 px, labelled, and works by keyboard. The chart has a text summary.

Run lint, `npx tsc --noEmit` if you are allowed to, and build. Reply in 15 lines or fewer: files, real output, the address of each sample state so I can open it, and what is unproven.
