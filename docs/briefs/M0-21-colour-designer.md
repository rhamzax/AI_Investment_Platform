# M0-21 Six colour schemes to compare

Hamza wants the feel of Robinhood and Wealthsimple with our own colours, and wants to choose from several schemes that work. Phone first: 390 px, then desktop. ONE self-contained HTML file that opens by double-clicking: no network requests, libraries, external fonts or images. Invented holdings and numbers only, labelled as sample data. "Simulated results, not investment advice" next to every result. You have no browser, so read your HTML and scripts through once more before you finish. Read docs/SPEC.md sections 3.1 to 3.5, 4 and 6, docs/product/M0-ux-review.md and ai_investment_platform/app/globals.css first.

Write docs/design/mockups/colours.html:
1. Six clearly different schemes, each with a name and one line on its mood. Agentum comes from argentum, silver: at least one uses that. None may look like Robinhood (bright green on black) or Wealthsimple (cream with dark brown). Avoid the usual purple-blue gradient.
2. Every scheme on the SAME two phone screens: Home (idea box, one big number, a chart, strategy cards) and Results (growth against SPY, key numbers, a warning, the Verified badge, a main button). Same layout everywhere, so only colour changes.
3. All six side by side on desktop, swipe or tap through them on a phone. A light and dark switch, and a tap to see one scheme large.
4. Gain, loss, warning and accent must be easy to tell apart, also for colour-blind people, and always come with a sign or icon.
5. Work out the WCAG contrast ratio in the page with a small script, for text, muted text, buttons, gain and loss on their real backgrounds, in light and dark. Show the numbers. Every scheme must pass AA.

Also write docs/design/COLOURS.md, at most a page: the token values for each scheme using the names in globals.css, and your ranking with a reason for each.

Reply with the files, the six schemes in a line each, and your pick.
