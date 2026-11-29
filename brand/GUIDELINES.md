# academic-presentation: logo guidelines

## 1. The logo

**Idea:** an open book standing on a progress bar. The source becomes the deck. The book and the bar together have a slide's proportions, and the bar is the deck's progress bar. The mark is symmetric, so it is the same in Persian (right to left) and English (left to right).

| Version | File | Use |
|---------|------|-----|
| Horizontal | `logo/ap-horizontal.svg` | the default in English: README, docs, title slides |
| Wide (one line) | `logo/ap-wide.svg` | narrow headers and footers |
| Stacked | `logo/ap-stacked.svg` | square spaces: covers, avatars with a name |
| Persian horizontal | `logo/ap-horizontal-fa.svg` | Persian contexts; the symbol stands on the right, where reading starts |
| Persian stacked | `logo/ap-stacked-fa.svg` | square Persian spaces |
| Symbol | `logo/ap-symbol.svg` | icons, avatars, anywhere the name is already present |
| Small-size symbol | `logo/ap-symbol-small.svg` | 48 px and below: wider spine, heavier bar, drawn on a 16-unit pixel grid |
| App icon | `logo/ap-app-icon.svg`, `-maskable.svg` | tiles and home screens |
| Reversed | `*-reversed.svg` | on navy or other dark backgrounds; slightly thinner geometry so white does not look heavier |
| One colour | `logo/variants/*-black`, `-white`, `-mono-19324d` | single-colour print, embroidery, stamps |
| Web icons | `logo/web/` | `favicon.ico`, `favicon.svg`, PNG icons, `site.webmanifest`, `head-snippet.html` |

All lettering is outlined, so the files need no fonts. Rebuild every master with `python3 brand/tools/build_logo.py`.

## 2. Clear space

Keep a clear zone of **half the symbol's height** on every side. It scales with the logo.

## 3. Minimum size

| Version | Screen | Print |
|---------|--------|-------|
| Horizontal / Persian horizontal | 120 px wide | 30 mm wide |
| Wide | 160 px wide | 40 mm wide |
| Symbol | 24 px (16 px with the small-size file) | 6 mm |

## 4. Colour

| Name | Role | HEX | RGB | CMYK (approx.) | Pantone (nearest, check a swatch book) |
|------|------|-----|-----|----------------|------------------------------------------|
| Navy | pages, wordmark | `#19324D` | 25 50 77 | 68 35 0 70 | 534 C |
| Firoozeh | the bar | `#0F7A6E` | 15 122 110 | 88 0 10 52 | 7716 C |
| Firoozeh light | the bar on dark | `#5CC8B9` | 92 200 185 | 54 0 8 22 | 3252 C |
| Paper | background; pages on dark | `#F7F4EE` | 247 244 238 | 0 1 4 3 | — |
| Mist | secondary text on navy | `#B8C7D9` | 184 199 217 | 15 8 0 15 | 537 C |

Navy is the Modern Academic style's ink (style 14 in `references/styles.json`). Firoozeh is Persian turquoise, which keeps the mark from looking like another blue education brand.

**Contrast:** navy on white is 13.1:1, firoozeh on white 5.2:1 (both pass for text), firoozeh light on navy 6.5:1, and paper on navy 11.9:1.

**Approved pairs:**
- full colour on white or paper
- reversed (paper + firoozeh light) on navy
- black on white
- white on any dark colour

## 5. Typography

- Latin wordmark: **Inter SemiBold** (600), lowercase, on two lines or one.
- Persian wordmark: **Vazirmatn SemiBold** (600), «ارائهٔ آکادمیک», with the hamza ezafe the skill uses by default.
- Both families are bundled in `assets/fonts` and are under the SIL Open Font License, which allows logo use.

## 6. Don'ts

- Don't add a different progress fill to the bar: the mark is symmetric on purpose.
- Don't mirror the Persian lockup: the symbol stays at the start of the line (the right side) and the text follows.
- Don't put the full-colour mark on navy; use the reversed version.
- Don't use the symbol below 48 px without the small-size file.
- Don't stretch, rotate, outline, add shadows or gradients, or retype the wordmark.
- The skill's own decks and documents belong to the student: never put this logo on them.

## 7. Samples and board

- `samples/readme-banner.png`, `readme-banner-dark.png` (1280×320, 2×): README header for light and dark themes.
- `samples/social-card.png` (1280×640, 2×): repository social preview.
- `samples/gallery.png` (1600×920, 2×): real output of the skill from the eval fixtures (Persian deck, English deck, Word → PDF).
- `board/board.html` and `board/slides/`: the presentation board with mockups (README, terminal, website, app icon, browser tab, profile).
- To regenerate the samples, run `python3 evals/run.py --keep`, then follow `samples/src/README.md`.

## 8. Before public use

This is not a trademark clearance. Run a trademark and reverse-image search before publishing the mark widely.
