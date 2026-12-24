# M1-33 (backend): the improving loop and its routes

Read `docs/design/M1-28.md` in full. Already built: `improve/diff.py` (`one_change`), `backtest/stretches.py` (`parts`, `stretch_scores`, `keep`, `neighbours`, `fragile`), migration `005_m1_28_improve.sql` (NOT applied), `quota.insert_running(age_column=...)`, `Built.reason`.

## Build
1. `improve/loop.py`: rounds as in design section 2, endings as in section 3. The scoring in `stretches.keep` replaces the plain 3-of-4 rule: pass it `tried`, the total for this strategy over all earlier runs plus this one, counting every candidate that was tested. Add the reason code `could_be_luck`.
   - The request text is written by code and asks for a `reason`. It never contains user text, earlier LLM text, or any number from parts B or C.
   - The candidate keeps the old version's `name`. `one_change` does not look at the name, so force it.
   - Fetch each stock's prices once per run, and use the same bars in every round.
   - Check `stop_requested`, the time and the cost before every round. Update `beat_at` every round.
2. `routes/improve.py`: section 6 routes, plus start and stop for "Keep improving" (7A). Every query filters by the signed-in user. Every route needs a login.
3. The daily starter for "Keep improving": inside the one API process, no new service. It wakes at a fixed interval, starts a run for each switch that is due, and one failure never stops the others or the app. If the tables are missing, log one line and do nothing.
4. For a keep run, part C is scored only when the user asks. Give that its own route. It counts in `held_out_uses`.

## Limits
- 50 cents a run, 2 runs a day that a user starts, inside the shared $5 day. Never raise a limit.
- No accept, no new version and no change to the user's strategy, except through `POST /improve/{id}/decision`.
- Do not edit the migration unless the loop cannot work without it. If so, say exactly what and why.

## Tests (fake LLM, fixed prices, no network)
Another user's id gives 404 on every route. A double start gives one run. A double accept gives one version. Stop works mid-run. A crash keeps the finished rounds. The cost cap ends a run. A reply with two changes, other stocks or a bad spec is rejected and the loop goes on. A prompt never contains a B or C number (assert on the text sent). A run on random prices keeps nothing. "Keep improving" waits for the next day after the day limit.

Leave changes uncommitted. Report the real test output and anything you did not check.
