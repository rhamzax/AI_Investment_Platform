# M1-9 Make the app match the designs Hamza approved

Hamza looked at the app and asked where the approved pages went: "we should be redesigning this so that it matches those pages". The app still opens on the old Holdings page in new colours. The designs are the target, not a source of ideas:
- **Look and feel:** `docs/design/new-look/home.html` and `strategy.html`, with `base.css`. Big type, few boxes, the cobalt panel, the yellow card.
- **What is on each page, and its states:** `docs/design/mockups/more-pages.html`, sections 1, 2, 3, 4, 5, 6, 9 and 10, in the new look, not its placeholder colours.
- **One change since:** navigation is the sidebar with icons from M1-8, not the text bar at the top.

Change only `ai_investment_platform/`.

1. **Home at `/`:** the cobalt "What do you want to test?" panel with the idea box, the yellow "Test this idea" button, two starter ideas and the artwork, then the list of tests with name, one line of what happened, small chart, big return, and points ahead of or behind SPY. With no tests, the empty state from section 1. Holdings moves unchanged to `/holdings`, and every link and redirect to it follows.
2. **Results:** match `strategy.html`. Title, version and Tested badge, the big return, points against SPY, the chart with the unseen dates shaded, the yellow card when unseen dates went badly or trades are few, then the rules as large sentences with the changeable numbers as buttons. The other numbers and the trade list follow below. Leave out "Start paper trading": that is M2.
3. **My strategies, one strategy, edit rules, the Strategist working, questions, rules to check, cannot build yet, limits:** go through the mock-up section by section and match the content, order and wording.
4. **Compare** (section 3) and **Account** (section 9: email, theme, sign out, today's usage). Leave out what has no backend: download and delete.
5. **Menu:** Home, New test, Tests, Account, then Holdings and Explore under "Research". Phone tabs: Home, New test, Tests, Account, with Holdings and Explore reached from Account.

Rules:
- Sample rows as in M1-5: development only, always labelled, never in a production build. In production `/` keeps showing Holdings until the backend is ready.
- The app works out no performance number. Put "points ahead of SPY" in the row as `vs_spy_points`, and I will have the backtester supply it.
- Wording: the test is the point. Do not promote pretend money, and use "Tested", never "Verified".
- Existing colours, `lucide-react` icons, no new packages. Phone first, then 900 and 1440 px.

Work through it in the order above and finish each page before the next. If you run short, stop at a finished page and say which are left. Run lint and build. Reply in 15 lines or fewer, with a list of every place you differ from a design and why.
