# Review the M1 screens and their fixes

You are on the commit to review. Look only at `ai_investment_platform/app`, `ai_investment_platform/components` and `ai_investment_platform/lib`, without the sign-in pages. The latest commit resized every page and rebuilt Home and New test.

Look hardest at:
1. A number on screen that is not exactly what the stored row says: sign, percent against fraction, wrong dates, wrong version, a missing value shown as 0. Rule 3 in `CLAUDE.md`.
2. Portfolio value on Home and Holdings: `buildPortfolioSeries` and `fetchDailyPrices` in `lib/queries.ts`, a ticker held twice, a ticker with no price.
3. States that never end or lie: polling that does not stop, a button that stays disabled, an error shown as "nothing here", a double click that starts two jobs.
4. User or model text rendered as anything other than plain text, and ids from the address used unchecked.
5. Accessibility at 390 px: labels, focus, 44 px targets.
6. Code nothing uses any more.

The design size is settled (Holdings and Explore): do not comment on taste. Answer under 300 words, blocking findings first, each with file, line and how it goes wrong.
