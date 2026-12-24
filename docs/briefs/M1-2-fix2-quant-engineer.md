# M1-2 fix 2: position limit

1. **Blocking, from review:** `max_positions` can be broken. When a waiting sell has no bar at the next open, the buy that was counting on its slot still fills. Example: universe A and B, `max_positions` 1, a sell for A and a buy for B decided on day 1, no bar for A on day 2: the account holds both. Decision: **a buy fills only when a slot is really free at that open, after the sells. Otherwise it keeps waiting,** in its place in the order. The same rule must hold for paper trading later. Test the example, and check on many seeded random runs with missing bars that positions never exceed the limit.
2. The reason shown for a sell must print the exact number from the spec: `close > 1234.5678`, not `1234.57`.
3. Add `vs_spy_points` to both periods and to the whole result: strategy return minus SPY return in percentage points, worked out before rounding. The app shows it and may not calculate it.

Run `python -m pytest backend`. Reply in 8 lines or fewer.
