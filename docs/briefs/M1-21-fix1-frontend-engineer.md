# M1-21 fix 1 and M1-22

1. "What you can use" is collapsed everywhere. Keep it collapsed on phones, but at 900 px and wider it is open when the page loads and beside the idea box, as it was before. No jump on load, and it still works with a keyboard. Two copies of the list are not allowed.
2. "Uptrend" says "price keeps making higher highs", but the app builds it as "above its 200-day average". Make the meaning match that. "Momentum" has no indicator of its own: say "rising and above its average". "Oversold" is RSI below 30.
3. A result with no trades at all (`trades` empty, and no "still open" warning) is not a real 0.0% return. On the result page and the strategy page, above the numbers, show a clear note: "These rules never bought anything", then "So the 0.0% tells you nothing about the idea. Check the buy rule.", with a link to edit the rules. The backend will send a warning starting "These rules never triggered"; do not show both. Older results have the "Fewer than 30 trades" warning instead: hide that one when there are no trades. SPY still shows beside the strategy. In the strategies list, show "No trades" in place of the strategy's return, keeping SPY.

Run lint and the build. Answer under 100 words with the real output.
