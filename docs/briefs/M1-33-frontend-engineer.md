# M1-33 (frontend): the improving agent's screens

Read `docs/design/M1-28.md` (sections 1 to 3, 5 to 7A) and `backend/db/migrations/005_m1_28_improve.sql` for the columns. The backend engineer is building the routes now: use the paths and shapes in section 6. The tables are not in the live database yet: when they are missing show the existing `NotSetUp` notice, never an error page.

## Build
1. On a tested version (`app/strategies/[id]/v/[n]`): a section "Improve this strategy". Two choices: "Run once" (up to 6 rounds) and "Keep improving" (works each day until stopped). Say plainly: it changes one rule at a time, it never changes your version, a run stops at 50 cents of AI use.
2. A run page: what it is doing now, then one row per round: the change in words (`change_text`), kept or rejected with the reason in plain words, the four stretch scores for this version, the new one and SPY. Label `agent_reason` "The agent says" and show it as plain text. Poll with the existing `Poller`. A Stop button that is always reachable.
3. Always show "Versions tried on this strategy: N" with one line on why it matters: the more you try, the more likely one looks good by luck.
4. The end: "No improvement found after N tries" is a normal result, not an error. With a winner: the original, the new version and SPY side by side on the held-out dates, with the same prominence, then "Save as new version" and "Discard". When `held_out_uses` is over 1 say "These last dates have now been used N times. Not new evidence."
5. Home or Strategies: one line showing a run in progress, linking to it.
6. Reason codes in plain words, including `could_be_luck`: "Better, but not by more than luck could explain after N tries."

## Rules
- Never say or imply an improved version will make money. No sample data. SPY beside every return.
- Copy the sizes and components of the current result pages. Phone first at 390 px, 44 px targets, existing colour tokens and icon set.
- User and agent text is plain text only. No change to `backend/` or tests. Leave changes uncommitted.

Accept: lint 0 errors, build passes, real output reported, and say what you could not check.
