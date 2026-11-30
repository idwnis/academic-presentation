# Illustrations and photos

Each deck gets visuals that belong to its topic. The default is **SVG illustrations you draw yourself**. They are vector, need no download and no licence, take the deck's colours in every style, and work in the HTML deck, PowerPoint and Word. **Photos** are the alternative when the user prefers them, or when the subject is a real place, object or person. Ask once at stage 7, with the style: "Illustrations (drawn for this talk), photos (openly licensed, credited), or none?"

## Where visuals go

| Slot | slides.json | Size of the slot | viewBox to draw in |
|------|-------------|------------------|--------------------|
| Cover panel | cover `"visual"` | 600 × 760 | `0 0 480 600` (tall) |
| Beside a list | points / agenda / table … `"visual"` | 560 × 600 | `0 0 480 520` |
| Section divider (on the dark panel) | divider `"visual"` | 560 × 640 | `0 0 480 540` |
| In the document | block `{"type": "visual", "visual": …, "caption": "…"}` | 170 mm wide, ≤ 70 mm tall | `0 0 480 300` (wide) |

`"visual": {"svg": "art/x.svg", "alt": "…"}` or `{"image": "source/images/03-….jpg", "credit": "…", "alt": "…"}`. One visual per slide at most, and not on every slide: the cover, each divider and two or three content slides is plenty for a 15-minute talk.

## Drawing an SVG illustration

**Idea first.** Write one sentence about what the drawing shows and why it fits *this* point. Draw the idea, not the topic: a growth curve that breaks at four points for "growth through crises", three pillars under one roof for "three components", two overlapping circles for "where the fields meet". A drawing that could sit on any slide (a light bulb, gears, a handshake, people around a laptop) is filler. Leave it out.

**Style, the same across the deck:**
- Flat geometric shapes, rounded joins, 2–3 px strokes. No gradients, glows, shadows, 3D or textures.
- Colours only through classes, never literal hex, so the theme decides them:

  | Class | Paints | Use for |
  |-------|--------|---------|
  | `ink` `ink2` `ink3` | fill: text tones | main forms, secondary forms, small details |
  | `soft` | fill: raised surface | backgrounds, grounds, plates |
  | `paper` | fill: slide background | cut-outs, holes, dots on lines |
  | `accent` | fill: the one accent | **the one element the slide is about**, once |
  | `line` `stroke` `astroke` | stroke only | hairlines, outlines, the accented path |

- One focal element in `accent`. Everything else in ink tones. `illustration.py check` warns at more than six uses of `accent`.
- No words inside the drawing: they don't translate, mirror or scale. Labels go on the slide.
- Simple: 10–40 shapes, under 20 KB. Round coordinates. One idea per drawing.
- Direction: a drawing with a reading order (an arrow, a timeline, a process) runs right to left in an RTL deck. Draw it that way, or mirror it with `transform="scale(-1 1) translate(-480 0)"` on a wrapping `<g>`.
- On the divider's dark panel the ink classes turn light automatically. Check the divider in the render.

**Process.** Draft the SVG files in `art/`, then `illustration.py check art/*.svg` (safety and style), then `illustration.py sheet art/*.svg --theme theme.json --out art/sheet.png`. Look at the sheet: is each idea clear at a glance, are they consistent with each other, is the accent on the right thing? Fix and look again. Then build. In the HTML deck the SVG is inlined and follows the live theme. PowerPoint and Word get a 2× PNG rendered with the theme's colours.

**Recipes** (starting shapes, adapt to the idea):
- *Growth or decline:* a baseline `line`, a `stroke` curve, `paper` dots with `astroke` rings at the turning points, one `accent` dot on the point the slide discusses.
- *Parts of a whole:* N forms of equal size (pillars, blocks, petals) in `ink`, the one being discussed in `accent`, on a `soft` ground.
- *Flow or process:* rounded `soft` plates joined by a `stroke` path with a small arrowhead, in reading direction.
- *Comparison:* two forms side by side, the stronger one in `ink`, the other in `ink3`, with a `line` between.
- *Network or relations:* `ink` nodes, `line` edges, one `accent` node and its edges in `astroke`.
- *Scale or hierarchy:* stacked or nested shapes from `soft` to `ink`, the level in focus in `accent`.

## Finding photos

When the user picks photos, or one slide needs a real thing (a building, an instrument, a historical figure, a place):
1. `find_images.py search "<concrete English words>" --out source/images` searches Openverse and Wikimedia Commons for openly licensed photos (CC0, public domain, CC BY, CC BY-SA; non-commercial and no-derivatives licences are left out). Use concrete nouns, not abstractions: "assembly line workers 1950s", not "efficiency".
2. Show the user `source/images/candidates.png` (numbered thumbnails with size and licence) and ask which to use. ⛔ Download nothing before they pick.
   Searching for several slides? Give each search its own folder (`--out source/images/<topic>`, e.g. `source/images/archive`, `source/images/dashboard`): a second search into the same folder replaces the first one's `candidates.json` and `candidates.png`.
3. `find_images.py get <numbers> --out source/images` (the same folder as the search) downloads them,
 checks that they are real images, records each in `credits.json`, and warns when a source served a smaller copy than it listed (fine beside text, too soft for a full-slide photo).
4. Put the credit on the slide: `"visual": {"image": "source/images/02-….jpg", "credit": "<credit line from get>"}`. The deck shows it as a small label on the photo. `find_images.py credits --lang fa` lists them all for a credits slide or the document's last page.

Never use a photo without its licence, never take images from a search engine's results page, and never generate a fake photo of a real person, place or event.
