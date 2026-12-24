# M1-10 Every approved page finished, and good waiting screens

Hamza wants to wake up to all 11 sections of `docs/design/mockups/more-pages.html` in the app. Your branch holds M1-9. M1-9 is committed, and the font is already Jost. First bring these closer to the mock-ups:
- **Edit rules (section 2):** every changeable number as a field on one screen, with one "Save as version N" button, as drawn. The planned route changes one number per request, so in the sample just show the finished screen. I will have the backend take several changes at once.
- **Questions (section 4):** one question at a time with "Question 1 of up to 2". Use the drawn radio options when the row has an `options` list, always with "You choose for me", and a text box when it has none.
- **Compare (section 3):** the pickers open the drawn sheet on phones. On desktop a plain menu is fine.
- **What changed (section 2):** "Changed" with "(was 30)" as drawn, not a removed line plus an added line.
- **Limits (section 6)** and today's usage on Account (section 9), on sample rows.
- **Cannot build yet (section 5):** show the closest version when the row has one. Leave out the feature request.

Then:

1. **Section 7:** `/verified` explains what "Verified" means and how results that are not verified look. State that nothing is verified yet. No strategy gets a Verified badge, apart from the labelled example on this page. It never means profitable.
2. **Section 8:** `/paper/[id]`, paused by the loss stop, and an order waiting for a price. Sample rows only. Buttons that have no backend say so and do nothing.
3. **Section 11:** `/terms` and `/privacy`, readable signed out. Clearly marked "Draft, not legal text yet". Do not invent company details, addresses or legal promises. `proxy.ts` must let signed-out visitors open exactly these two addresses and nothing more.
4. **Section 10:** loading, offline, error and not found, on every page.
5. **Font:** Jost is in place. Use tabular figures if it has them, and check nothing still names another font.

**Waiting must feel alive and honest.** Hamza: "we have good loading animations so that they know it's being implemented properly."
- **Building a strategy:** the steps from section 4 (read your idea, choose the stocks, write the rules, check the rules). A finished step gets a drawn tick, the current step has a moving ring and a line of text on what is happening, and the next steps wait. When the rules are ready they appear one after another, quickly.
- **Running a test:** a chart line being drawn while it runs, then a smooth change to the real chart.
- **Never fake progress.** No percentage, no countdown, and no step ticked before the row says so. If the row only says `running`, show one honest moving state. Read the step from an optional `step` field in the row. I will have the backend supply it.
- After 20 seconds say it is still working. After 60 seconds use the "taking longer than usual" state. Leaving and coming back resumes.
- Skeletons in the shape of the real content for pages that load. No spinner alone on an empty page.
- CSS only: transform, opacity and stroke, no new packages. `prefers-reduced-motion` gets a still version that says the same. Screen readers hear each step once.
- In development, `/new?run=sample-working` plays through the steps so Hamza can watch it, labelled "Sample data".

Same rules as M1-9: sample rows never in a production build, no artwork outside sign-in, no performance numbers worked out in the app. Run lint and build. Reply in 15 lines or fewer, with the address of every page and state.
