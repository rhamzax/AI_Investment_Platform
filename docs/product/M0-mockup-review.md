# M0-25 Mock-up review (product-manager)

## 1. Recommendation

**Argentum, with the colour designer's Home (colours-1) and the product designer's Results (main-results) after the fixes below.**

- Argentum comes from the name. Gains and losses are the only colour on screen. That is the calm Robinhood and Wealthsimple look.
- The colour designer's Home is the only one that matches the spec: a "Try an idea" box and a list of strategies, with "Pretend money, paper trading" over the number.
- The product designer's Results is the fuller and more honest page. It has the held-out period against SPY, the trade list and "Things to know".
- Argentum's light-mode contrast margins are the narrowest (4.6:1). Test light mode first, because most people will tap a LinkedIn link in light mode.

## 2. Ten changes, worst first

1. **main-home.png, "Holdings" block (Add Position, Refresh Prices, "60 shares").** It is the old research app. It looks like a real brokerage account ("Account value $48,612") and has no idea box. The spec says the main action on Home is "Describe an idea". Delete Holdings from Home and use colours-1 Home instead.
2. **Verified badge, colours-1 to 6 (Results and Home list), pages-1, pages-2.** It appears on a strategy that uses RSI, and Lean does not cover RSI until M3. Until then no strategy can be Verified. Show a grey "Tested" badge in M1. Show "Verified" only from M3, always with the sentence next to it.
3. **main-results.png, first screen.** A 3-line disclaimer banner, a "Not verified yet" paragraph and a big green +18.4% come first. The held-out result sits about 1,100 px lower and shows the strategy losing to SPY (+2.1% against +4.3%). Do this instead:
   - Put a one-line disclaimer under the number.
   - Put held-out against SPY directly under the chart.
   - Put the "too few trades" and "7 versions tried" warnings right under that, as colours-1 does.
4. **main-new-strategy.png has no Describe step.** It starts at "2 Check the rules", and step "1 Describe" is not drawn anywhere. The only idea box is the small card on the colours Home. Draw `/new` with a large box, three example chips, a 0/1,000 counter and "7 of 10 ideas left".
5. **There is no landing page in the set.** A LinkedIn visitor opens `/` signed out and nothing is drawn for that screen. Spec 3.2 wants what the product does, an example result and one Sign up button. It needs drawing before any public build.
6. **Tap targets.** These are plain-text links well under 44 px:
   - main-new-strategy: "Edit idea" and "Ask for a change" (a flat word beside Run backtest).
   - main-results: "Show all 24 trades".
   - main-stock: "Read the full case" and "Remove KSTL".
   
   Make them 44 px minimum. Make "Ask for a change" a full-width outlined button under Run backtest.
7. **Jargon on Results.** "Sharpe" has no explanation anywhere. Use plain labels: colours' "Largest drop (max drawdown)" is right. Put Sharpe last, with a tap-for-one-line explanation.
8. **The chart (main-home, main-results).** The hero element is slate on grey, and the strategy and SPY lines are hard to tell apart at 390 px. The "Held out" label collides with the line ("Held ou|t"). Make the strategy line heavier, make SPY lighter and dashed, and put the label above the chart.
9. **main-stock.png.** It puts an AI Bull/Bear/Judge page next to the user's own holdings. It reads as stock advice, and spec 3.3 says it is owner-only. Do not build it for users. Hide it, as PAGES.md already says.
10. **pages-1 to 11 are not buildable as drawn.** They use a placeholder periwinkle button and are dark only. The colours images are dark only too and main is light only, so Argentum light-and-dark Home and Results are drawn nowhere. pages-7 and pages-8 show "checks disagreed" and "paused by loss stop" on red-brown error panels, but COLOURS.md defines amber for warnings. Redraw them in Argentum, and use amber for paused states.

## 3. Where the screens disagree

| Topic | The versions | Winner |
|---|---|---|
| Verified | Green (pages-2, 7), grey (colours), "Not verified yet" (main), "Not checked yet" (pages-7), "Tested" (pages-1) | Grey badge, two words only: "Tested" (M1) and "Verified" (M3). Retire the other phrasings |
| Gain and loss colours | Plain green and red (main), bright green and salmon (pages), vermilion pairing (COLOURS.md) | COLOURS.md tokens, with ▲/▼ and +/− kept everywhere |
| Bottom menu | Home, Strategies, Paper trading (main); Home, New, Strategies, Account (colours, pages) | The 4 tabs. Paper trading opens from Strategies. Main has no way to Account |
| Disclaimer | 3-line banner at the top (main) vs one line under the number (colours) | One line under the number |
| Home number | "Account value" (main) vs "Pretend money, paper trading" (colours) | Pretend money |
| Edit rules | "Ask for a change" only (main) vs number fields plus free text (pages-2) | pages-2 layout. Ship only "Ask for a change" in M1 and the number fields right after |
| Results headline | Growth of $100,000 (main) vs "+18.4%, 6.3 points ahead of SPY" (colours) | Percent and points ahead of SPY. The held-out row must also show SPY for the same dates, as main does. colours shows +3.2% with no SPY figure |
| List rows | Rows labelled Paper or Backtest (pages-1) vs state text only (colours) | pages-1, so the user knows which number they are looking at |

## 4. Build first

**Results (`/strategies/[id]/v/[n]`), on fixture data.** It carries the product's honesty (held-out, warnings, the badge). It is also what shared links point at, and it is the riskiest layout to get wrong.

Settle first:
1. The Argentum tokens in `globals.css`, including `--warning` and `--warning-surface`. Today's accent and good colours fail AA.
2. The badge words (Q1 below).
3. The merged Results layout from section 1, as one redrawn image.
4. The 4-tab app shell.

## 5. Questions for Hamza that block M1

1. **Show "Tested", or nothing, until M3?** Recommend "Tested", grey. Without it every result looks unfinished.
2. **Do daily limits reset at midnight UTC or at the user's midnight?** Recommend midnight UTC, shown in local time as pages-6 draws it. It is easier to test.
3. **Does a Strategist run that fails 3 times count against the 10 daily ideas?** Recommend no, as drawn in pages-4.
4. **Invite codes or open sign-up (spec 10.2)?** This is not in PAGES.md but it changes the landing page and sign-up flow. Recommend invite codes.

PAGES questions 2, 5, 6, 7 and 8 do not block M1. 2 and 6 block M2. 5 only matters once there is a Verified badge, in M3. 7 and 8 block M4.
