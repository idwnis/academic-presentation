# Diagram kit

Academic talks are made of frameworks. When the source describes a process, a classification, a model, a hierarchy, a history or a comparison, draw it instead of listing it. The kit (`scripts/diagrams.py`) renders the same spec in the HTML deck (live HTML/SVG), in PowerPoint, and in the Word document (a PNG rendered through Chrome with the same CSS, theme and fonts). All three match.

Use it as a `diagram` slide in slides.json or a `diagram` block in doc.json:

```json
{"layout": "diagram", "kicker": "Section 2", "title": "Four functions of **management**",
 "diagram": {"kind": "cycle", "center": "Management",
             "items": [{"title": "Planning", "text": "setting goals"}, {"title": "Organizing"},
                       {"title": "Leading"}, {"title": "Controlling"}]},
 "side": ["optional points shown beside the diagram"], "cite": "Robbins, 2021, p. 9", "notes": "…"}
```

## Kinds, and when to use them

| Kind | Use for | Spec | Limits |
|------|---------|------|--------|
| `cycle` | recurring stages: management functions, PDCA, policy cycle, learning cycle | `items[{title,text}]`, `center` | 3–6 items, text ≤ 4 words |
| `matrix` | 2×2 models: SWOT (no axes), BCG, Eisenhower, Blake–Mouton, Johari | `cells[4]`, optional `axis_x/axis_y`, `x[lo,hi]`, `y[lo,hi]`, `highlight` | cell order: top-start, top-end, bottom-start, bottom-end |
| `hierarchy` | org charts, taxonomies, classification trees | `root{title,text,children[…]}` | 3 levels, ≤ 5 children per node |
| `timeline` | history of a theory, schools of thought, project phases | `items[{date,title,text}]`, `highlight` | 3–7 items |
| `pyramid` | Maslow, levels of strategy, knowledge pyramid (DIKW) | `levels[{title,text}]` top → bottom | 3–6 levels |
| `venn` | overlap between disciplines or concepts | `sets[2 or 3]`, `overlap` | short titles |
| `process` | linear steps that hand over to each other: decision-making, research method | `items[{title,text}]` | 3–6 steps; use the `steps` layout when each step needs 2 lines of text |
| `bars` | ranked comparison of one measure | `items[{label,value}]`, `unit`, `highlight`, `sort` | ≤ 8 bars; one highlighted |
| `line` | a trend over time | `labels[]`, `series[{name,values}]`, `highlight`, `unit` | ≤ 4 series; one highlighted |

## Rules

- Everything in a diagram comes from the source (with `cite`), or is marked as the presenter's own synthesis.
- One highlighted element at most (`highlight`). It takes the accent, everything else stays neutral.
- Labels are short (titles of 1–4 words, text of ≤ 8 words). The explanation goes in `side` points or the notes.
- Direction: in RTL decks every kind mirrors (stages run right → left, the matrix "high" end flips, the org chart order mirrors). The exception is `line`: time axes stay left → right, as Persian and Arabic academic publications usually print them. Pass `"mirror": true` to flip it.
- Charts follow data-viz basics: zero-based bars, units stated, no 3D, no rainbow series, direct labels instead of legends.
- Data that needs a real statistical chart (scatter, box plot, regression) goes in as an `image` slide made with the user's own tool. Never make up data.

## Rendering outside the builders

```
python3 <skill>/scripts/render_diagram.py diagram.json out.png --lang fa --theme theme.json --pair 1 --w 1456 --h 600
```

The output is a 2× PNG with a transparent background, cached by content in `~/.cache/academic-presentation/diagrams`.
