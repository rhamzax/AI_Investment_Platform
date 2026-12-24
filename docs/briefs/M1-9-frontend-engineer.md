# M1-9 Build the pages Hamza approved

**The approved pages are `docs/design/mockups/more-pages.html`, all of them.** They are the target for layout, content, order, wording and states, not a source of ideas. Open the file and go through it section by section.

Hamza has corrected two things:
- `docs/design/new-look/home.html` and `strategy.html` are **not** approved layouts. Take only the colours from that folder (`base.css`, already in `globals.css`).
- **No artwork inside the app.** The woodcut stays on the sign-in page only. "Here we go to the real content." No big coloured welcome panel either.

Since the mock-ups were made: the menu is the M1-8 sidebar with icons on desktop, and bottom tabs with icons on phones.

Change only `ai_investment_platform/`.

1. **Home at `/`:** no approved mock-up exists, so keep it plain and made of approved parts: the idea box ("Describe an idea", main button), then the strategies list from section 1. With none, the empty state from section 1. Holdings moves unchanged to `/holdings`, and every link and redirect to it follows.
2. **Section 1, My strategies:** the list with status, small chart, return and what the return is, sort, saved count, and the empty state.
3. **Section 2, One strategy:** latest version, edit rules (makes a new version), new version not tested yet, what changed, versions.
4. **Section 4, the Strategist:** working steps, a question, rules to check. **Section 5,** cannot build yet. **Section 6,** limits.
5. **Results** (`/strategies/[id]/v/[n]`): not drawn in the mock-ups, so use the parts of sections 2 and 3: big return, SPY on the same dates, chart with the unseen dates marked, numbers table, held-out period, warnings, trades, rules.
6. **Section 3, Compare. Section 9, Account** (leave out what has no backend). **Section 10,** loading, offline, error, not found.
7. **Desktop:** the mock-ups are phone width. At 900 and 1440 px use the room: list and detail side by side where it helps, tables instead of stacked rows. Do not just stretch or centre a phone column.
8. **Menu:** Home, New test, Strategies, Account, then Holdings and Explore under "Research". Phone tabs as in the mock-ups: Home, New, Strategies, Account. Holdings and Explore are reached from Account.
9. **Font:** Hamza says Schibsted Grotesk "looks AI". Use Jost through `next/font/google` for everything (the closest free font to the one Wealthsimple uses, which he asked for), set in one place, so it can be changed in one line.

Rules:
- Sample rows as in M1-5: development only, always labelled, never in a production build. In production `/` keeps showing Holdings until the backend is ready.
- The app works out no performance number. Any difference from SPY comes from the row as `vs_spy_points`.
- Leave out paper trading (M2) and "Verified" (M3): show "Tested". Do not promote pretend money.
- Existing colours, `lucide-react` icons, no new packages.

Work in the order above and finish each page before the next. If you run short, stop at a finished page and say which are left. Run lint and build. Reply in 15 lines or fewer, with every place you differ from a mock-up and why.
