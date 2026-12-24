# M1-19: SPY stands beside every backtest return

Hamza's rule: wherever a backtest return is shown, SPY's return for the same dates is shown next to it, just as prominent. Today it is small grey text, and the lists do not show it.

1. One shared component for the pair: "Your strategy" and "SPY", side by side, same number size and weight, each with its sign and arrow, and under them one line with the difference, such as "19.7 points behind SPY", "3.2 points ahead of SPY" or "Level with SPY". Use the stored `vs_spy_points`; do not work it out again. If the row has no SPY number show "–", never 0.
2. Use it in the result page (once for built on, once for held out) and on the strategy page (both periods). Remove the old grey SPY line there.
3. `StrategyList` on desktop: add a "SPY" column right after "Backtest return", and one after "Held-out dates", same weight. Keep "Against SPY" and make it clear which dates it covers. The table must fit from 900 px up without sideways scrolling: drop "Versions" first if it does not. On phones each row shows both returns with labels, at 390 px, without cutting off the name.
4. The versions list on the strategy page and the Compare table show SPY's return for each side too.
5. Charts (`BacktestChart`, `Spark`): the SPY line must be easy to see in dark and light mode. Use a colour token, keep it dashed, and put the name and final value of each line in the key: "Strategy $124,556", "SPY $379,863".

Colours: use existing tokens. Green and red stay for gains and losses only. Keep the Holdings scale and labels readable by a screen reader. "Simulated results, not investment advice." stays.

Run `npm run lint` and the build. Answer under 100 words with the real output.
