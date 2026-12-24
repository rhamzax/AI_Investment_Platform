# M1-18 fix 1

The review found two blocking problems. Each needs a test that fails without the fix: run it against the old code and say so.
1. One user can use up the shared 500 cent daily limit during a timeout outage. Timed-out calls keep their 25 cent reservation, while the idea is given back, so "Try again" can be pressed without end.
   - Give both Strategist models a limit of 6,000 output tokens (`get_configured_llm`; check the right argument name for each provider in the installed langchain packages). At the dearest price a call then costs under 5 cents, so remove the scaling in `reserve_cents`. Add a test that the longest allowed input plus 6,000 output tokens at the dearest price in `PRICES` fits in the default reservation. A reply cut off at the limit counts as an invalid try, as any broken reply does.
   - An idea is given back only when every failed call was refused (429 or 5xx). If any call timed out, it may have been billed: the idea counts, and the message is `MODEL_ERROR_MESSAGE`, not `BUSY_MESSAGE`, which promises the idea was not used up.
2. `CachedProvider._read` uses a stored history with a hole in the middle, left by two downloads of different ranges on one day. If two bars in a row are more than `EDGE_DAYS` days apart, download again.

Run `python -m pytest backend`. Answer under 100 words with the real output.
