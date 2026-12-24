# M1-16 fix 1

Two flaws, each needs a test that fails without the fix:
1. A model call answered with 429 or 5xx did no work and is not billed, but `_settle` keeps its whole reservation, now 25 cents. Ten failed ideas in an outage would use up the 500 cent daily limit and lock out every user. Give such a call a cost of zero, so its reservation is refunded. A timeout, or an error without a status, keeps the reservation as now, because it may have been billed.
2. `CachedProvider._read` accepts a history that ends up to 7 days early. Prices stored in the morning are then used that evening without that day's bar, while a newly downloaded ticker has it. If any weekday lies after the last stored bar, up to and including `end`, download again, but only once per ticker and end date per process per day, so a market holiday does not download every time. After that one refresh, use what came back.

Run `python -m pytest backend`. Answer under 80 words with the real output.
