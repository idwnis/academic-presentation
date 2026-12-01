# Choosing a style with the user

The catalog ([styles.json](styles.json)) holds 80 presentation design systems in 6 groups, each with a background, ink, and accent color (plus a surface and second accent where the style needs them), an academic-fit score, and the venues and fields it suits. [fonts.json](fonts.json) holds 11 font pairings (10 English + Persian, 1 English + Hebrew) and which pairing goes with which style. The defaults are Inter + Vazirmatn.

## 0. If the department gives a template

A required template replaces this whole choice. Run `template.py inspect <tpl>` and `template.py theme <tpl> --out-json theme.json`. The theme takes the template's brand color, usually the dominant fill of its master decorations, which templates often leave out of their palette. Build everything with `"template": "<tpl>"` (PowerPoint, Word) or with that theme.json (the HTML deck). Offer only the font pair. If the template's own fonts can't set Persian or Arabic (common: Calibri or Times), the builders keep its Latin font and add the pair's Arabic-script font.

## 1. Rank

```
python3 <skill>/scripts/styles.py suggest --venue defense --degree master --field management \
        --logo source/logo.png [--tone formal|modern|bold] [--allow-effects] --n 4
```

- `--venue`: class, seminar, proposal, defense, conference, workshop, business, pitch, public
- `--field`: management, business, economics, cs, engineering, science, medicine, humanities, social, law, arts, design, architecture, education, environment, history
- The ranking weighs academic fit by venue, venue and field matches, the institute color (taken from the logo), and variety: at most two picks per group, and one dark style unless the venue suits dark.
- Styles built on gradients, neon, glass or soft-shadow effects (Aurora, Cyberpunk, Glassmorphism, Neumorphism, Vaporwave, Y2K, AI/Generative) are pushed down. Offer them only when the user asks for something in that direction, and even then build the restrained version from slide-design.md.
- `styles.py list [--group Minimal]` prints the whole catalog, if the user wants to browse.

Use your judgment on the output. Swap a pick if the user's course or taste points elsewhere. One option should always be the safe academic choice (14 Modern Academic, 1 Swiss, 47 Swiss Editorial, 63 Scientific, or 56 McKinsey-Style Consulting for management courses).

## 2. Preview

Write `card.json` from the confirmed card (`state.py card-json`), then:

```
python3 <skill>/scripts/preview_styles.py card.json --styles 56 14 7 17 --out previews
```

This renders the real cover slide in each style, with its font pair and the real logo, and writes `previews/options.png` as a numbered grid. Show that image. If the environment cannot show images, link the `style-*.html` files.

## 3. Present the options (in the user's language)

One message holds the four options and the platform question. Per option:

> **2. Modern Academic** — calm navy on white, made for seminars and defenses. Colors `#FFFFFF · #19324D · #B8C7D9`. Font: Inter + Vazirmatn (clean and very readable; the default pair).

Then say:
- "Any style can use your institute's color as the accent." Each suggestion includes a `brand_variant`.
- "You can also name another style from the list, or describe what you want."
- The platform question (see SKILL.md stage 7).

## 4. Apply the choice

```
python3 <skill>/scripts/styles.py theme --style <id> [--accent-from-logo source/logo.png] \
        --out-css slides/theme.css --out-json theme.json
python3 <skill>/scripts/fonts.py css --pair <pair-id> --dest slides/fonts --out slides/fonts.css
```

The theme script derives the full palette: room, paper, raised, three ink steps, line, accent, accent-as-text, and panel colors. It checks contrast (body and secondary text ≥ 7:1, muted ≥ 4.5:1, accent text ≥ 4.5:1) and warns if a check fails. If the user wants a custom palette: `styles.py theme --bg … --ink … --accent …`.

The same theme.json drives the Word document (`"theme"` in doc.json) and the PowerPoint (`"theme"` in slides.json), so the handout and the slides match. A dark style (Cybersecurity, Blueprint, Cinematic…) is for the projector: the document builders print it on light paper automatically (`styles.print_theme`: white page, the style's dark ground as ink, the same accent and fonts), so the handout still matches the deck. Keep **one** `theme.json` at the project root; never a second `slides/theme.json` for the deck. If the user picks a style after the document is approved, ask in the stage 7 message whether to rebuild the document in the same style ("the document is in Modern Academic; rebuild it in Cybersecurity so they match?"). Don't do it silently, and don't silently leave them different: on yes, rewrite theme.json and rebuild the document and its PDF (the approved content is unchanged, so no stage reopens), and say so; on no, keep the document's theme in `doc_theme.json` and point doc.json at it.


## What each style means in practice

The colors come from the catalog. The layout behavior is yours to apply, within slide-design.md:

| Family | Apply it as |
|--------|-------------|
| Swiss / Grid / Bauhaus Minimal / Architectural | strict 12-column grid, flush text on the start side, small radii (4px), hairlines, one red-family accent mark per slide |
| Editorial / Magazine / Contemporary Serif / High-Contrast Editorial | serif display titles (Playfair/Parastoo pair), asymmetric splits, large pull quotes, generous margins |
| Consulting (McKinsey/BCG/Bain) / SWOT / Data Storytelling | action titles (a full-sentence claim), one chart or framework per slide, source line on every slide, tracker of sections |
| Modern Academic / Scientific | figures large with captions, methods → results flow, numbered references, calm navy/teal |
| Bento Grid / Dashboard | modular cards of different sizes (never all equal), one hero card per slide |
| Dark Tech / Cybersecurity / Blueprint | dark room and paper, a technical-diagram moment, monospace or Plex for figures, a bright accent only on the key element |
| Organic / Japandi / Scandinavian / Earthy | warm neutrals, soft radii, natural imagery from the topic, low contrast between surfaces (never in text) |
| Neo-Brutalism / Memphis Minimal / Bauhaus | flat colors, a 2px ink border on cards, a hard offset shadow (Neo-Brutalism only), bold display type (Lalezar pair for Persian covers) |
| Cinematic / Apple Keynote | full-bleed image or diagram per section opener, very few words, large type, dark room |
