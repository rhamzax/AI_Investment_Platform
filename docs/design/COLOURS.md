# Colour schemes (M0-21)

Mock-up: `docs/design/mockups/colours.html` (double-click to open). It shows all six on Home and Results in light and dark, with a colour-blind preview, and works out every contrast ratio live.

Each cell is **light / dark**. The names match `app/globals.css`. Two tokens are **new**: `--warning` and `--warning-surface`. The results warning needs its own colour that can't be mistaken for a loss.

| Token | Argentum | Cobalt | Pine | Mulberry | Copper | Lagoon |
|---|---|---|---|---|---|---|
| surface-page | #eef0f3 / #0d0f12 | #f5f7fb / #070b14 | #f1f5f2 / #0a110d | #f8f3f5 / #120a0f | #f5f4f2 / #100d0b | #eff6f7 / #061215 |
| surface-card | #ffffff / #171a1f | #ffffff / #111827 | #ffffff / #131c17 | #ffffff / #1d1219 | #ffffff / #1b1714 | #ffffff / #0f1d21 |
| surface-card-hover | #f5f6f8 / #1f232a | #eef2f9 / #18213a | #ebf1ec / #1a251f | #f6eef2 / #261822 | #f1eeeb / #24201c | #e8f2f3 / #16282d |
| text-primary | #121519 / #f3f5f8 | #0b1220 / #f2f5fb | #0e1a14 / #eef5f0 | #1b1016 / #fbf1f6 | #17120f / #f7f2ee | #0a1a1d / #ecf7f8 |
| text-secondary | #464c55 / #c3c8d0 | #3d475a / #bcc6d8 | #3f5048 / #bccbc2 | #50404a / #d6c1cc | #4d4540 / #cfc4bb | #3a5156 / #b5ccd0 |
| text-muted | #5f6670 / #959ca7 | #5b6578 / #8f9ab0 | #57685f / #8c9e94 | #6a5863 / #a8909d | #675e58 / #a0948a | #526a6f / #87a1a6 |
| border | ink at 8% / white at 8% | same | same | same | same | same |
| accent | #2b323b / #d4d9e0 | #1f4fd6 / #7ea2ff | #1f5c45 / #7fd1ad | #8c1d55 / #f08cbf | #9c431b / #f0a074 | #0a6670 / #5fd0d8 |
| accent-ink | #ffffff / #101317 | #ffffff / #050a17 | #ffffff / #06120c | #ffffff / #1a0712 | #ffffff / #1a0d05 | #ffffff / #031113 |
| good | #0a7a63 / #3cc9a6 | #0a7a5a / #36c79a | #1659b0 / #80b3ff | #0b7560 / #3fcaa5 | #1659b0 / #84b4ff | #1d5bb5 / #86b6ff |
| good-surface | #e3f4ef / #12312b | #e2f4ec / #0f2e28 | #e4eefb / #14243d | #e2f3ee / #10302a | #e5eefb / #15243b | #e4edfa / #14243d |
| critical | #b93a0c / #ff8a5c | #c0390b / #ff8d5e | #b8400e / #ff9466 | #bb3a12 / #ff8f66 | #b0164e / #ff7aa8 | #bc3c10 / #ff9068 |
| critical-surface | #fbebe4 / #3a1d14 | #fcebe3 / #3a1c12 | #fcece3 / #3a1e12 | #fdece4 / #3b1c14 | #fbe7ee / #3a1624 | #fcece4 / #3a1e13 |
| neutral-surface | #e3e6ea / #252a32 | #e7ebf3 / #1b2438 | #e1e9e3 / #1e2a23 | #efe6eb / #2a1c24 | #ebe7e3 / #29231e | #ddeaec / #182a2f |
| warning (new) | #875800 / #f2b84b | #875800 / #f3b94e | #835600 / #eebb55 | #7f5600 / #f2bb52 | #835600 / #f1bc55 | #835600 / #efbb52 |
| warning-surface (new) | #fbf1d9 / #33270f | #fdf2d8 / #2e2410 | #f9f0d6 / #2f2610 | #fbf1d9 / #33260f | #faf0d7 / #32270f | #fbf1d8 / #2f2610 |

**Colour-blind rule used everywhere.** Gains and losses use a blue-green or blue against a vermilion or crimson pair, based on the Okabe-Ito palette, so they differ in lightness as well as hue. Every number also carries ▲/▼ and +/−. Warnings use amber with a triangle icon. The accent only appears on buttons, links and the strategy line, never on a gain or loss. "Verified" is a grey badge, not green, so it never reads as "this made money".

**Note on today's tokens.** The current `--accent` #ff5a72 with white text is about 3.0:1, and `--good` #0ca30c on white is about 3.4:1. Both fail AA, so the current palette has to change whichever scheme wins.

## Ranking

1. **Argentum.** It comes from the name. The neutral surfaces leave gains and losses as the only real colour on screen, which is the restraint that makes the reference apps calm. The silver button in dark mode is distinctive. Its light-mode margins are the narrowest (about 4.6:1 for muted text on grey), so don't lighten them.
2. **Cobalt.** The safest choice: blue reads as trust in finance, and it has wide contrast margins. It is also the least memorable.
3. **Lagoon.** Fresh and clearly ours, and strong in dark mode. Teal is a common fintech colour, though, so it stands out less than Argentum.
4. **Pine.** Calm and grounded. Gains in blue keep green as the brand colour, but some people expect gains to be green.
5. **Copper.** Warm and premium, and it pairs with the silver story. Copper and crimson are both warm, so gains and losses rely more on the arrows. The warm light surfaces also need care to stay away from cream.
6. **Mulberry.** Personal and warm, but it reads more lifestyle than finance, and the pink dark mode can look playful next to money.

**Pick: Argentum.**
