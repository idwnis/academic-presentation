# Slide design rules

Two sources, condensed for slides:
- **Craft and anti-slop**, adapted from *unslop* by Damir Sokolovsky ([@heydamir](https://x.com/heydamir), heydamir.design/unslop), CC BY 4.0. Keep this credit in any copy.
- **Motion and feel**, from Apple's interface design principles (WWDC talks *Designing Fluid Interfaces*, *The Details of UI Typography*, *Principles of Great Design*), as summarized in the `apple-design` skill.

If the `unslop` or `apple-design` skills are installed in this environment, run them as a final pass over the HTML deck: unslop on the deck, and apple-design on the navigation and motion. This file is the self-contained version for environments that don't have them.

## Direction first (5 lines, before building)

Write these down for yourself, derived from the topic and audience. Never from what's trending:

- **Subject**: what the talk argues, in one sentence.
- **Character**: 2–3 concrete words (e.g. *exact, calm, a little warm*). The words "clean", "modern", "sleek", "minimal" and "premium" are not allowed, because they describe every template.
- **World**: the material the topic belongs to (organization theory → org charts, ledgers, meeting rooms; ecology → field notebooks, maps). It decides the diagram style and imagery.
- **Moments**: one or two places per section where the slide gets richness, such as a diagram drawn with care, a large figure, a key number, or a real image from the source.
- **Signature**: one small recurring detail. The default template uses a marker stroke under the key term, drawn in reading direction. Others: a thin section tracker, a margin page reference, keycap-style numbering. Pick one only.

## Layout

- 1600×900 canvas, 72px side margins, 64px top. Everything on a 4px grid, with equal things the same size.
- One idea per slide. The title states the claim, and the body proves it.
- Inside a group, space is smaller than between groups. Text, icons and numbers each line up in one column.
- Vary the composition across the deck: split, full-bleed figure, stat row, process, quote, table. Never twelve bullet slides in a row.
- Asymmetric splits beat centered stacks. Center only short single-line statements (quotes, section titles).
- The start side follows the direction: in RTL decks the visual sits on the left and the text on the right. The template does this through logical CSS properties.

## Color

- One tinted neutral ramp (paper, raised, ink, ink-2, ink-3, hairlines) plus **one accent, used rarely**: the marker stroke, the key figure, the current step. The theme generator builds this.
- Three text roles only: primary, secondary, muted.
- Richness goes into the moments (a diagram, a figure, an image), not the chrome.
- Never use hue-to-hue gradients on surfaces, gradient text, glows, colored shadows, color blobs or neon borders. For "gradient" styles, use at most one soft tone shift inside a single hue, on one surface.
- Semantic colors (good/bad) are for meaning only, and toned down.

## Type

- Use the font pair from fonts.json, at most two families. Weights 400/500, with 600 only for rare emphasis. No 700–900 headings.
- Hierarchy comes from size and color, not weight. Sentence case. No ALL-CAPS tracked labels. No italics for emphasis (Arabic script has no italics anyway).
- Tracking: slightly negative for large Latin display text only. **Never track Arabic-script text.** Letter-spacing breaks the joins.
- Leading: tight on big titles (1.15–1.25 Latin, 1.4 Arabic script), comfortable on body (1.6–1.8 in CSS; Word's "1.5 lines" is about 1.8 in CSS terms).
- Numbers: tabular figures, one format, native digits for the language (see rtl-and-scripts.md).
- Sizes at 1600×900, for a slide read from the back of a room: meta text (source line, page number, photo credits, axis ticks) 16–20px, everything else at least 22px, body 28–34px (44px when a slide has three short points or fewer), titles 60px, cover 88px. `check.py deck` measures them: a warning under 20px, an error under 16px. The same numbers are in standards.md.
- Composition: the title sits at the top, the body fills the space below and is centred in it, and the source line closes the slide as a margin note led by a short accent rule (the deck's signature). No dead band under three short bullets: let them grow, or give the slide a visual (references/illustration.md).

## Icons and images

- No emoji, anywhere. Use line icons from one set, at one size and one stroke (the template ships an SVG `<symbol>` set), in the text color.
- Diagrams come from the kit in diagrams.md (cycle, matrix, hierarchy, timeline, pyramid, venn, process, bars, line, scatter, pie), drawn from the source's actual concepts. They are never decorative filler. Aim for at least one diagram per section.
- Images: figures from the source (with caption and page), or real photographs relevant to the topic. Generated images only when the user asks, and never for logos, people or data.
- Every figure has a caption and a source.

## Copy

- Titles name the point, so they could not fit another talk. Plain words, and no hype ("revolutionary", "unlock", "seamless").
- No exclamation marks. No trailing periods on titles or labels. Full stops in paragraphs only.
- Never put facts on a slide that are not in the approved source. Mark the presenter's own opinion as such.

## Motion (HTML deck)

- Slide changes: a critically damped spring (no overshoot), interruptible. The user can drag or swipe the deck and it follows 1:1, with momentum projection deciding where it lands and rubber-banding at the first and last slide. The template engine does all of this.
- Content entrance: one short fade-and-rise per slide, staggered at most six steps (50ms apart). Lines draw and numbers count up once. Nothing loops, pulses or floats.
- Navigation responds on press, keyboard arrows follow the reading direction, and the progress bar fills from the start side.
- `prefers-reduced-motion` gets cross-fades only. `prefers-reduced-transparency` gets solid HUD backgrounds.
- In PowerPoint, use Morph or Fade transitions only, with no fly-ins. Items appear one per click only on slides marked `"reveal": true` (an argument built point by point); everywhere else the slide appears whole.

## Checklist before showing the deck

`check.py deck` must report 0 errors first. Then check what it can't judge:

- [ ] The direction is written down and every slide follows it
- [ ] 4px rhythm; equal elements equal; columns aligned
- [ ] One neutral ramp + one accent; contrast checks passed; no gradients, glows or blobs
- [ ] No emoji; one icon set
- [ ] Two typefaces max; no tracking on Arabic script; no ALL-CAPS labels; no text under 22px except meta (16–20px)
- [ ] Every number, figure and quote has a source line
- [ ] Varied layouts; no run of three or more identical layouts
- [ ] Motion is one entrance per slide, nothing loops, and reduced motion is respected
- [ ] Template check: if you swapped the title, would the deck fit another talk? If yes, push the diagrams and the moments harder
