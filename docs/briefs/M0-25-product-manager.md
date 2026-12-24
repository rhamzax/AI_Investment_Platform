# M0-25 Review the mock-ups before anything is built

Hamza thinks the current app looks bad. He wants it to feel like Robinhood or Wealthsimple with our own colours, and phone first, because most people will arrive from a LinkedIn or X link. He will choose a direction after reading your review, so make it short and blunt.

Open the images in C:/Repos/AI_Investment_Platform/.company/screens/mock/ with Read. Do not open images outside that folder.
- main-home.png, main-stock.png, main-new-strategy.png, main-results.png, main-paper-trading.png: the product designer's first round at 390 px
- colours-1.png to colours-6.png: Argentum, Cobalt, Pine, Mulberry, Copper, Lagoon, on Home and Results
- pages-1.png to pages-11.png: the supporting pages, in placeholder colours
Also read docs/design/COLOURS.md, docs/design/PAGES.md and docs/SPEC.md.

Know before you start:
- In the main-*.png images the bottom menu floats in the middle of the page. That comes from the full-length screenshot. Ignore it.
- Sign-up and sign-in are being redrawn now, with Google, Apple and an email code instead of passwords. Do not review them. PAGES.md still lists password pages: they are going away.
- The three designers worked separately, so their screens disagree. Finding where they disagree is a main part of this job. One example: the Verified badge is green in pages-2 and grey in the colour schemes.

Write docs/product/M0-mockup-review.md, one page at most:
1. The direction you recommend: which colour scheme and which designer's Home and Results, and why. One choice, not a list.
2. The ten most important changes, worst first. Each names the image and the element, says what is wrong for a first-time visitor on a phone, and says what to do instead.
3. Where the screens disagree, and which version should win.
4. Which screen to build first, and what must be settled before that.
5. The questions from PAGES.md only Hamza can answer, cut to the ones that block M1, each with your recommended answer.

Change no other file. Reply with sections 1 and 4 and the top three changes.
