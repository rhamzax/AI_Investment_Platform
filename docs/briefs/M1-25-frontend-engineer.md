# M1-25: rebuild the Edit rules page

Hamza: "This page also looks really bad, let's redesign it so it looks like everything else. The input boxes should have styling." Today it shows raw code: "any › 0 › value", "[object Object] is below", "Other". Files: `app/strategies/[id]/edit/page.tsx` and `components/ChangeNumber.tsx`.

1. Every number sits inside a plain sentence that matches what it does, in cards like the Holdings and Explore pages:
   - **Buy**: "Buy when the closing price is below the lowest closing price of the last [2] days"
   - **Sell**: "Sell after [5] days", "Sell if it falls [5] % from the buy price", "Take profit at a gain of [10] %"
   - **How much**: "Put [100] % of the account in each position", "Hold at most [1] position at once"
   Sentences for every part of the rule language in `backend/strategy/spec.py`: fields and indicators with `days_ago`, `of` and `times` (as "5% below the close 1 day ago" where `times` is 0.95, sending back the real `times` value), values, crosses, all exit rules, `rank_by`, and the `overnight` and `open_to_close` schedules, which have no exit and maybe no entry. Match the wording of `backend/strategy/describe.py`. "All of these" and "Any one of these" are said once per card.
   Never show a key name, a path, "Other", `version`, or an object. A part the page does not know shows the matching sentence from `rules_text` without an input.
2. Inputs look like the rest of the app: the `FIELD` style from `components/IdeaForm.tsx`, short, right for a number, the unit beside it ("days", "%", "$"), a visible focus ring, 44 px high, the right phone keyboard, a real label for screen readers, and the allowed range as a small hint when a value is out of range.
3. The API saves one number at a time (`path`, `value`, `base_version`). Keep that: once one number changes, mark it "was 5", offer "Undo", and lock the others with the line "Save this change first, then edit the next one." Errors from the server show beside the input.
4. Header like the other pages: back link, "Edit rules" at the normal page title size, the strategy name, and "Saving makes version 2. Version 1 stays as it is." One normal-size "Save as version 2" button, off until something changes. On a phone it stays reachable above the bottom bar.
5. Beside the form on wide screens and below it on phones: "Want a bigger change? Describe it instead", using the existing change route if the page has it already, otherwise a link to New test with the idea filled in.
6. Also in `IdeaForm.tsx`: the placeholder "Buy big companies after a sharp drop, sell when they recover" is vague. Use "Buy Apple when it drops 5% in a day, sell after a 10% gain or a 5% loss". In `BacktestChart.tsx`, the week list says "Sold MU · Sold at the next open": drop the repeated "Sold".

Test the sentence builder with a small script over one spec of each kind and paste its output. Run lint and the build. Answer under 120 words with the real output.
