# M1-8 A real sidebar, and icons

Hamza: "Icons, sidebars etc are very important when viewing a website." The new look replaced the sidebar with a text-only bar at the top. Your branch holds the M1 screens, the latest sign-in and `lucide-react`. Read `.claude/skills/better-ui`, `better-layout` and `better-accessibility`. Change only `ai_investment_platform/`.

1. **Desktop (900 px and wider): a left sidebar** in place of the top bar, on every signed-in page. Logo at the top, then the pages, each with an icon and a label, then theme and sign-out at the bottom. The current page is clear from a filled background and weight, not from colour alone. It stays in view while the page scrolls, and scrolls by itself on a short window. It can collapse to icons only, with names shown on hover and on keyboard focus. The choice is remembered and never flashes on load.
2. **Phone: a slim top bar** with the logo, and icon buttons for theme and sign-out with proper names. This must fit at 320 px, where today's bar is too wide. The bottom tabs keep an icon and a label each.
3. **Links:** Holdings and Explore, as now. In development only, also "New test" and "Tests" (`/new`, `/strategies`), under a "Sample data" label, so Hamza can open them. They must not show in a production build.
4. **Icons from `lucide-react` only,** one size and stroke width per place, in the text colour. Replace the hand-drawn navigation icons. Keep the logo. Add icons where they help people scan: main buttons such as New test, Run test, Add position, Refresh prices; each headline result; warnings, errors and empty states. Not beside every heading, and never an icon alone without a name for screen readers.
5. The four M1 screens and Holdings must use the space beside the sidebar well at 900, 1100 and 1440 px, without cramped tables or long lines.

Keep sign-out exactly as it behaves now, the skip link, and the button names "Sign out", "Light mode" and "Dark mode", because the browser tests use them. Existing colours only. No other new packages.

Run lint and build. Reply in 12 lines or fewer: files, real output, what I should look at.
