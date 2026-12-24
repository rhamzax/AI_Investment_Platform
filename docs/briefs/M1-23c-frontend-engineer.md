# M1-23c (frontend): tidy the day-by-day view

Seen in a real browser at 1440 px and 390 px, dark. Behaviour is right; these are the faults.

1. Rule rows say "30 was 30." and "55 was 55.". When a side of the rule is a plain number, do not repeat it.
2. Indicator values show four decimals (55.1264). Show two. If rounding makes a value look equal to its limit while the rule says otherwise, show enough decimals to tell them apart.
3. Rule names read `rsi(14)`. Use the wording the rest of the page uses, "RSI(14)" (`lib/ruleSentences.ts`), in the panel, stock chart and "Decided ... because".
4. Stock chart: the "entry" and "exit" labels sit on top of the line and cannot be read. Give them their own room, as the main chart now does. At ten years the RSI line is a solid block: offer 3M, 1Y and All, centred on the picked day, and start on 1Y.
5. Main chart: large empty bands above and below the plot on desktop. Use the height.
6. "Built on" ends Dec 26, 2023 in one place and Dec 22, 2023 in another, and the held-out dates also start on Dec 26. Show the last built-on trading day (Dec 22) everywhere. Use the dates the route sends; do not work them out.
7. At 390 px a holding's shares and value wrap to the left. Keep them right-aligned.
8. Daily chart has no QQQ line. Add it once the details route sends `qqq` (M2-5 or later). If it is missing, draw nothing.

Accept: lint 0 errors, build passes, real output reported. No test or backend changes.
