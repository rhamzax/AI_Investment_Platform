# M0-3 (frontend): take the old bull/bear research off Holdings

The database is about to stop letting the page read `memos` and `theses`, and `POST /generate/{ticker}` is gone. Holdings must not touch any of them, or it will fail to load.

## Do
1. `app/holdings/page.tsx`: remove `getLatestMemos`, the "Theses generated" tile and the "Bull vs. Bear" line. Replace that line with one short plain sentence about what the page shows. Three tiles must fill the row well at 390 px and on desktop.
2. `components/PortfolioTable.tsx`: remove the verdict badge, the "Generate Thesis" button, the memo channel and polling. Keep remove, value and gain. The remove button needs a 44 px target and the icon set the app already uses (lucide).
3. Delete `components/TickerMemoView.tsx`, and the helpers and types only it or the removed code used (`fetchMemoWithTheses`, `fetchLatestMemoSince`, `Memo`, `Thesis`, `Verdict`). Search first: delete nothing that still has a user.
4. Correct the comment in `app/ticker/[ticker]/page.tsx` that says the memos table is readable by everyone.
5. `components/StockView.tsx`: when the window crosses the phone/desktop width (a tablet being turned), the order form is rebuilt and the typed amount is lost. Keep what the person typed, their side, type and step across that change. Do it with the least code. The one-id-per-order rule in `OrderForm` must still hold: a retry must reuse the same id.

## Rules
- Do not change `backend/`, `docs/SPEC.md`, or any test. No sample data. Use the existing colour tokens.
- Leave changes uncommitted.

## Accept
- `grep -rn "memos\|theses\|/generate" app components lib` finds nothing that reads or calls them.
- `npm run lint` has 0 errors and `npm run build` passes. Report the real output, and say what you could not check.
