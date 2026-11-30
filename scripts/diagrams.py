#!/usr/bin/env python3
"""Diagram kit: direction-aware academic diagrams as HTML/SVG fragments.

Used by build_html.py (inline in the deck) and render_diagram.py (PNG for PowerPoint/Word).
Colors come from the theme's CSS variables, layout rules from the `.dg-*` block in style.css,
so a diagram matches whichever style the user picked.

Kinds and their spec (all text fields accept plain text):
  cycle      {"items": [{"title", "text"}], "center": "…"}                       3–6 stages, loops back
  matrix     {"cells": [{"title","text"}]*4, "x": ["low","high"], "y": ["low","high"],
              "axis_x": "…", "axis_y": "…", "highlight": 1}                       2×2; omit axes for SWOT
  hierarchy  {"root": {"title", "text", "children": [ … ]}}                         org chart / taxonomy, ≤3 levels
  timeline   {"items": [{"date", "title", "text"}], "highlight": 2}                 follows reading direction
  pyramid    {"levels": [{"title", "text"}]}                                        top → bottom
  venn       {"sets": [{"title", "text"}]*2|3, "overlap": "…"}
  bars       {"items": [{"label", "value"}], "unit": "%", "highlight": 0, "sort": true}   ranked bars
  line       {"labels": […], "series": [{"name", "values": […]}], "highlight": 0, "unit": ""}
  process    {"items": [{"title", "text"}]}                                         chevrons, reading direction
  scatter    {"points": [{"x", "y", "label"}], "x_label": "…", "y_label": "…", "trend": true, "highlight": 0}
  pie        {"items": [{"label", "value"}], "unit": "%", "highlight": 0}            donut + legend, ≤ 6 parts
  gantt      {"periods": ["M1", …], "tasks": [{"title", "start": 0, "end": 2, "highlight": true, "label": ""}],
              "unit": "month"}                                                     work plan; end inclusive
  grouped_bars {"groups": ["A", "B"], "series": [{"name", "values": […]}], "unit": "%", "highlight": 0}


Positions are computed for the box size (default 1456×560 deck px). In RTL decks every
diagram mirrors except `line` and `scatter` (axes stay left → right, as in most Persian/Arabic
publications; pass "mirror": true to flip).
"""
import html
import math
import re

RTL = {"fa", "ar", "he", "ur", "ps", "ckb", "ug", "yi", "dv", "sd"}
NATIVE = {"fa": "۰۱۲۳۴۵۶۷۸۹", "ur": "۰۱۲۳۴۵۶۷۸۹", "ps": "۰۱۲۳۴۵۶۷۸۹", "ar": "٠١٢٣٤٥٦٧٨٩"}


def e(s):
    return html.escape(str(s if s is not None else ""))


LATIN_RUN = re.compile(r"[A-Za-z][A-Za-z0-9 .,&;:'()/-]*[A-Za-z0-9.)]|[A-Za-z]")
DIGIT = r"[0-9٠-٩۰-۹]"
RANGE = re.compile(rf"({DIGIT}+)\s*([–—-])\s*({DIGIT}+)(\.?)")


def _balanced(run):
    """the longest start of a Latin run whose parentheses are balanced, so a «(» or «)» never sits alone inside
    the isolated LTR run while its partner stays in the RTL text (that draws them facing the same way: «((EWS»)"""
    depth, opens = 0, []
    for i, c in enumerate(run):
        if c == "(":
            opens.append(i)
        elif c == ")":
            if not opens:
                return run[:i].rstrip()
            opens.pop()
    return run[:opens[0]].rstrip() if opens else run


def bidi_runs(s):
    """[(text, is_latin)]: the Latin runs of RTL text, to wrap in <bdi>, with unbalanced parentheses left outside"""
    out, pos = [], 0
    while True:
        m = LATIN_RUN.search(s, pos)
        if not m:
            break
        run = _balanced(m.group())
        if not run:                       # e.g. «a(»: the letter alone
            run = m.group()[0]
        if m.start() > pos:
            out.append((s[pos:m.start()], False))
        out.append((run, True))
        pos = m.start() + len(run)
    if pos < len(s):
        out.append((s[pos:], False))
    return out


def keep_ranges(s):
    """word joiners inside page ranges («۵۵–۷۲.»), so a line never breaks at the dash or before the period"""
    return RANGE.sub(lambda m: m.group(1) + "⁠" + m.group(2) + "⁠" + m.group(3)
                     + ("⁠" + m.group(4) if m.group(4) else ""), s)


class Ctx:
    def __init__(self, lang="en", w=1456, h=560):
        self.lang = lang.split("-")[0]
        self.rtl = self.lang in RTL
        self.w, self.h = w, h

    def n(self, x):
        s = str(x)
        d = NATIVE.get(self.lang)
        if d:
            s = re.sub(r"(?<=\d)\.(?=\d)", "٫", s)          # Persian/Arabic decimal separator
        return "".join(d[int(c)] if d and c.isdigit() else c for c in s)


def nice_ticks(lo, hi, n=5):
    """round tick values (1, 2, 2.5, 5 × 10^k steps) covering lo..hi"""
    span = (hi - lo) or 1
    raw = span / (n - 1)
    mag = 10 ** math.floor(math.log10(raw))
    step = next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw)
    start = math.floor(lo / step) * step
    ticks, v = [], start
    while v <= hi + step * 0.5:
        ticks.append(round(v, 10))
        v += step
    return ticks


def node(title, text=None, cls=""):
    t = f'<div class="dg-node {cls}"><b>{e(title)}</b>'
    if text:
        t += f"<span>{e(text)}</span>"
    return t + "</div>"


# ---------- cycle ----------
def cycle(spec, c):
    items = spec["items"]
    k = len(items)
    cx, cy = c.w / 2, c.h / 2
    nw, nh = min(280, c.w * 0.42), 112
    # ellipse radii that keep every node inside the box, for wide slides and tall cover panels alike
    rx = min((c.w - nw) / 2 - 8, (c.h - nh) / 2 * 1.6)
    ry = min((c.h - nh) / 2 - 8, rx)
    sign = -1 if c.rtl else 1                     # RTL runs counter-clockwise on screen
    parts = [f'<div class="dg dg-cycle" style="width:{c.w}px;height:{c.h}px">',
             f'<svg class="dg-svg" width="{c.w}" height="{c.h}" viewBox="0 0 {c.w} {c.h}">',
             f'<ellipse cx="{cx}" cy="{cy}" rx="{rx:.1f}" ry="{ry:.1f}" class="dg-ring"/>']
    for i in range(k):                            # direction chevrons between stages
        a = math.radians(-90 + sign * (i + 0.5) * 360 / k)
        x, y = cx + rx * math.cos(a), cy + ry * math.sin(a)
        tang = math.degrees(math.atan2(ry * math.cos(a) * sign, -rx * math.sin(a) * sign))
        parts.append(f'<path d="M-7,-8 L5,0 L-7,8" class="dg-arrow" transform="translate({x:.1f},{y:.1f}) rotate({tang:.1f})"/>')
    parts.append("</svg>")
    if spec.get("center"):
        parts.append(f'<div class="dg-center" style="left:{cx - 90}px;top:{cy - 90}px">{e(spec["center"])}</div>')
    for i, it in enumerate(items):
        a = math.radians(-90 + sign * i * 360 / k)
        x, y = cx + rx * math.cos(a), cy + ry * math.sin(a)
        parts.append(f'<div class="dg-abs" style="left:{x - nw / 2:.0f}px;top:{y - nh / 2:.0f}px;width:{nw}px;height:{nh}px">'
                     f'{node(it["title"], it.get("text"), "dg-card")}</div>')
    return "".join(parts) + "</div>"


# ---------- matrix ----------
def matrix(spec, c):
    cells = spec["cells"]
    hl = spec.get("highlight")
    axes = "axis_x" in spec or "x" in spec
    grid = "".join(node(cl["title"], cl.get("text"), "dg-cell" + (" dg-hl" if hl == i else ""))
                   for i, cl in enumerate(cells))
    if not axes:
        return f'<div class="dg dg-matrix" style="width:{c.w}px;height:{c.h}px"><div class="dg-grid2">{grid}</div></div>'
    x = spec.get("x", ["", ""]); y = spec.get("y", ["", ""])
    return (f'<div class="dg dg-matrix dg-axes" style="width:{c.w}px;height:{c.h}px">'
            f'<div class="dg-yaxis"><span>{e(y[1])}</span><b>{e(spec.get("axis_y", ""))}</b><span>{e(y[0])}</span></div>'
            f'<div class="dg-grid2">{grid}</div>'
            f'<div class="dg-xaxis"><span>{e(x[0])}</span><b>{e(spec.get("axis_x", ""))}</b><span>{e(x[1])}</span></div></div>')


# ---------- hierarchy ----------
def hierarchy(spec, c):
    def walk(n, depth):
        kids = n.get("children") or []
        cls = "dg-card dg-root" if depth == 0 else "dg-card"
        s = f'<li>{node(n["title"], n.get("text"), cls)}'
        if kids and depth < 2:
            s += "<ul>" + "".join(walk(k, depth + 1) for k in kids) + "</ul>"
        return s + "</li>"
    return f'<div class="dg dg-tree" style="width:{c.w}px;height:{c.h}px"><ul>{walk(spec["root"], 0)}</ul></div>'


# ---------- timeline ----------
def timeline(spec, c):
    hl = spec.get("highlight")
    items = "".join(
        f'<li class="{"dg-hl" if hl == i else ""}"><time>{e(c.n(it.get("date", "")))}</time><i></i>'
        f'<b>{e(it["title"])}</b><span>{e(it.get("text", ""))}</span></li>'
        for i, it in enumerate(spec["items"]))
    return f'<div class="dg dg-timeline" style="width:{c.w}px;height:{c.h}px"><ol>{items}</ol></div>'


# ---------- pyramid ----------
def pyramid(spec, c):
    lv = spec["levels"]
    k = len(lv)
    rows = []
    for i, it in enumerate(lv):
        top = 34 + 66 * i / k
        bot = 34 + 66 * (i + 1) / k
        inset_t, inset_b = (100 - top) / 2, (100 - bot) / 2
        clip = f"polygon({inset_t:.1f}% 0, {100 - inset_t:.1f}% 0, {100 - inset_b:.1f}% 100%, {inset_b:.1f}% 100%)"
        frac = i / max(1, k - 1)
        light = " dg-light" if frac > 0.55 else ""   # the fill fades from panel to raised; text flips with it
        rows.append(f'<div class="dg-level{light}" style="clip-path:{clip};--k:{frac:.2f}"><b>{e(it["title"])}</b></div>'
                    f'<div class="dg-note"><span>{e(it.get("text", ""))}</span></div>')
    return f'<div class="dg dg-pyramid" style="width:{c.w}px;height:{c.h}px;--rows:{k}">{"".join(rows)}</div>'


# ---------- venn ----------
def venn(spec, c):
    sets = spec["sets"]
    k = len(sets)
    d = min(c.h - 20, c.w / 2.1) if k == 2 else min(c.h * 0.66, c.w / 2.6)
    cx, cy = c.w / 2, c.h / 2
    if k == 2:
        pos = [(cx - d * 0.32, cy), (cx + d * 0.32, cy)]
    else:
        pos = [(cx - d * 0.3, cy - d * 0.2), (cx + d * 0.3, cy - d * 0.2), (cx, cy + d * 0.3)]
    if c.rtl:
        pos = [(c.w - x, y) for x, y in pos]
    out = [f'<div class="dg dg-venn" style="width:{c.w}px;height:{c.h}px">']
    for i, ((x, y), s) in enumerate(zip(pos, sets)):
        # label sits in the part of the circle away from the centre
        lx = x + (x - cx) * 0.55 - 110
        ly = y + (y - cy) * 0.55 - 40
        out.append(f'<div class="dg-circle" style="left:{x - d / 2:.0f}px;top:{y - d / 2:.0f}px;width:{d:.0f}px;height:{d:.0f}px"></div>')
        out.append(f'<div class="dg-abs dg-vlabel" style="left:{lx:.0f}px;top:{ly:.0f}px;width:220px">{node(s["title"], s.get("text"))}</div>')
    if spec.get("overlap"):
        out.append(f'<div class="dg-abs dg-overlap" style="left:{cx - 80:.0f}px;top:{cy - 22 + (d * 0.05 if k == 3 else 0):.0f}px;width:160px">{e(spec["overlap"])}</div>')
    return "".join(out) + "</div>"


# ---------- bars ----------
def bars(spec, c):
    items = list(spec["items"])
    hl = spec.get("highlight")
    if spec.get("sort", True):
        order = sorted(range(len(items)), key=lambda i: -float(items[i]["value"]))
    else:
        order = list(range(len(items)))
    mx = max(float(i["value"]) for i in items) or 1
    unit = spec.get("unit", "")
    rows = []
    for i in order:
        it = items[i]
        pct = float(it["value"]) / mx * 100
        v = it["value"]
        v = int(v) if float(v).is_integer() else v
        rows.append(f'<div class="dg-row{" dg-hl" if hl == i else ""}"><b>{e(it["label"])}</b>'
                    f'<div class="dg-track"><i style="width:{pct:.1f}%"></i></div>'
                    f'<span class="num">{e(c.n(v))}{e(unit)}</span></div>')
    return f'<div class="dg dg-bars" style="width:{c.w}px;height:{c.h}px">{"".join(rows)}</div>'


# ---------- line ----------
def line(spec, c):
    labels = spec["labels"]
    series = spec["series"]
    hl = spec.get("highlight", 0)
    pad_l, pad_r, pad_t, pad_b = 80, 40, 24, 56
    W, H = c.w, c.h
    vals = [v for s in series for v in s["values"]]
    lo, hi = min(vals), max(vals)
    span = (hi - lo) or 1
    lo -= span * 0.08; hi += span * 0.08
    mirror = spec.get("mirror", False) and c.rtl
    def X(i):
        f = i / max(1, len(labels) - 1)
        if mirror:
            f = 1 - f
        return pad_l + f * (W - pad_l - pad_r)
    def Y(v):
        return pad_t + (1 - (v - lo) / (hi - lo)) * (H - pad_t - pad_b)
    out = [f'<div class="dg dg-line" style="width:{W}px;height:{H}px"><svg class="dg-svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" direction="ltr">']
    for t in range(5):
        v = lo + (hi - lo) * t / 4
        y = Y(v)
        out.append(f'<line x1="{pad_l}" x2="{W - pad_r}" y1="{y:.1f}" y2="{y:.1f}" class="dg-grid"/>')
        val = round(v, 1) if span < 10 else round(v)
        out.append(f'<text x="{pad_l - 12}" y="{y + 5:.1f}" text-anchor="end" class="dg-tick">{e(c.n(val))}{e(spec.get("unit", ""))}</text>')
    for i, lab in enumerate(labels):
        out.append(f'<text x="{X(i):.1f}" y="{H - 20}" text-anchor="middle" class="dg-tick">{e(c.n(lab))}</text>')
    order = [i for i in range(len(series)) if i != hl] + [hl]
    for si in order:
        s = series[si]
        pts = " ".join(f"{X(i):.1f},{Y(v):.1f}" for i, v in enumerate(s["values"]))
        cls = "dg-series dg-hl" if si == hl else "dg-series"
        out.append(f'<polyline points="{pts}" class="{cls}"/>')
        lx, ly = X(len(s["values"]) - 1), Y(s["values"][-1])
        anchor = "end" if mirror else "start"
        dx = -10 if mirror else 10
        out.append(f'<circle cx="{lx:.1f}" cy="{ly:.1f}" r="5" class="{cls}-dot"/>')
        out.append(f'<text x="{lx + dx:.1f}" y="{ly - 12:.1f}" text-anchor="{anchor}" class="dg-label{" dg-hl" if si == hl else ""}">{e(s["name"])}</text>')
    return "".join(out) + "</svg></div>"


# ---------- process (chevrons) ----------
def process(spec, c):
    items = "".join(f'<li>{node(it["title"], it.get("text"))}</li>' for it in spec["items"])
    return f'<div class="dg dg-process" style="width:{c.w}px;height:{c.h}px"><ol>{items}</ol></div>'


# ---------- scatter ----------
def scatter(spec, c):
    pts = spec["points"]
    hl = spec.get("highlight")
    pad_l, pad_r, pad_t, pad_b = 90, 40, 24, 72
    W, H = c.w, c.h
    xs, ys = [float(p["x"]) for p in pts], [float(p["y"]) for p in pts]

    def span(v):
        lo, hi = min(v), max(v)
        d = (hi - lo) or 1
        return lo - d * 0.08, hi + d * 0.08
    tx, ty = nice_ticks(*span(xs)), nice_ticks(*span(ys))
    (x0, x1), (y0, y1) = (tx[0], tx[-1]), (ty[0], ty[-1])
    X = lambda v: pad_l + (v - x0) / (x1 - x0) * (W - pad_l - pad_r)
    Y = lambda v: pad_t + (1 - (v - y0) / (y1 - y0)) * (H - pad_t - pad_b)
    fmt = lambda v: int(v) if float(v).is_integer() else v
    out = [f'<div class="dg dg-scatter" style="width:{W}px;height:{H}px"><svg class="dg-svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" direction="ltr">']
    for vy in ty:
        out.append(f'<line x1="{pad_l}" x2="{W - pad_r}" y1="{Y(vy):.1f}" y2="{Y(vy):.1f}" class="dg-grid"/>')
        out.append(f'<text x="{pad_l - 12}" y="{Y(vy) + 5:.1f}" text-anchor="end" class="dg-tick">{e(c.n(fmt(vy)))}</text>')
    for vx in tx:
        out.append(f'<text x="{X(vx):.1f}" y="{H - 40}" text-anchor="middle" class="dg-tick">{e(c.n(fmt(vx)))}</text>')
    if spec.get("x_label"):
        out.append(f'<text x="{(pad_l + W - pad_r) / 2:.1f}" y="{H - 8}" text-anchor="middle" class="dg-label">{e(spec["x_label"])}</text>')
    if spec.get("y_label"):
        out.append(f'<text x="18" y="{(pad_t + H - pad_b) / 2:.1f}" text-anchor="middle" class="dg-label" '
                   f'transform="rotate(-90 18 {(pad_t + H - pad_b) / 2:.1f})">{e(spec["y_label"])}</text>')
    if spec.get("trend") and len(pts) > 2:        # least-squares line: the claim the chart usually makes
        n = len(xs); mx, my = sum(xs) / n, sum(ys) / n
        sxx = sum((x - mx) ** 2 for x in xs) or 1
        b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
        a = my - b * mx
        out.append(f'<line x1="{X(x0):.1f}" y1="{Y(a + b * x0):.1f}" x2="{X(x1):.1f}" y2="{Y(a + b * x1):.1f}" class="dg-series dg-trend"/>')
    for i, p in enumerate(pts):
        cls = "dg-dot dg-hl" if i == hl else "dg-dot"
        out.append(f'<circle cx="{X(float(p["x"])):.1f}" cy="{Y(float(p["y"])):.1f}" r="{8 if i == hl else 6}" class="{cls}"/>')
        if p.get("label"):
            out.append(f'<text x="{X(float(p["x"])) + 12:.1f}" y="{Y(float(p["y"])) - 10:.1f}" class="dg-label{" dg-hl" if i == hl else ""}">{e(p["label"])}</text>')
    return "".join(out) + "</svg></div>"


# ---------- pie (donut) ----------
def pie(spec, c):
    items = spec["items"]
    hl = spec.get("highlight", 0)
    total = sum(float(i["value"]) for i in items) or 1
    unit = spec.get("unit", "")
    R = min(c.h * 0.46, c.w * 0.22)
    r = R * 0.58
    cx = cy = R + 4
    segs, a = [], -math.pi / 2
    for i, it in enumerate(items):
        frac = float(it["value"]) / total
        b = a + frac * 2 * math.pi * (-1 if c.rtl else 1)      # RTL: parts go counter-clockwise, as the text reads
        large = 1 if frac > 0.5 else 0
        sweep = 0 if c.rtl else 1
        p = lambda ang, rad: (cx + rad * math.cos(ang), cy + rad * math.sin(ang))
        (x1, y1), (x2, y2), (x3, y3), (x4, y4) = p(a, R), p(b, R), p(b, r), p(a, r)
        shade = 1 - 0.55 * (i / max(1, len(items) - 1)) if i != hl else 1
        d = (f"M{x1:.1f} {y1:.1f} A{R:.1f} {R:.1f} 0 {large} {sweep} {x2:.1f} {y2:.1f} "
             f"L{x3:.1f} {y3:.1f} A{r:.1f} {r:.1f} 0 {large} {1 - sweep} {x4:.1f} {y4:.1f}Z")
        segs.append(f'<path d="{d}" class="dg-seg{" dg-hl" if i == hl else ""}" style="opacity:{shade:.2f}"/>')
        a = b
    size = 2 * R + 8
    svg = f'<svg class="dg-svg" width="{size:.0f}" height="{size:.0f}" viewBox="0 0 {size:.0f} {size:.0f}">{"".join(segs)}</svg>'
    leg = "".join(f'<li class="{"dg-hl" if i == hl else ""}"><i style="opacity:{(1 - 0.55 * (i / max(1, len(items) - 1))) if i != hl else 1:.2f}"></i>'
                  f'<b>{e(it["label"])}</b><span class="num">{e(c.n(it["value"]))}{e(unit)}</span></li>'
                  for i, it in enumerate(items))
    return f'<div class="dg dg-pie" style="width:{c.w}px;height:{c.h}px">{svg}<ul class="dg-legend">{leg}</ul></div>'


# ---------- gantt (research timeline) ----------
def gantt(spec, c):
    """a proposal's work plan: tasks as bars over periods (months, terms). start/end are period indexes,
    end inclusive. Runs in reading direction (right → left in RTL) unless "mirror": false"""
    periods, tasks = spec["periods"], spec["tasks"]
    n, m = len(periods), len(tasks)
    if not n or not m:
        raise ValueError("gantt needs periods and tasks")
    fixed = spec.get("mirror") is False and c.rtl          # keep the time axis left → right in an RTL deck
    label_w = min(340, int(c.w * 0.26))
    head_h = 56
    row_h = max(36, min(76, (c.h - head_h) / m))
    style = (f"width:{c.w}px;height:{head_h + row_h * m:.0f}px;grid-template-columns:{label_w}px repeat({n}, 1fr);"
             f"grid-template-rows:{head_h}px repeat({m}, {row_h:.0f}px)" + (";direction:ltr" if fixed else ""))
    out = [f'<div class="dg dg-gantt" style="{style}">']
    unit = spec.get("unit", "")
    out.append(f'<div class="dg-gunit" style="grid-row:1;grid-column:1" dir="auto">{e(unit)}</div>')
    for j, p in enumerate(periods):
        out.append(f'<div class="dg-gp" style="grid-row:1;grid-column:{j + 2}" dir="auto">{e(c.n(p))}</div>')
    for i, t in enumerate(tasks):
        r = i + 2
        s, f = int(t.get("start", 0)), int(t.get("end", t.get("start", 0)))
        s, f = max(0, min(s, n - 1)), max(0, min(max(f, s), n - 1))
        hl = " dg-hl" if t.get("highlight") else ""
        out.append(f'<div class="dg-gt{hl}" style="grid-row:{r};grid-column:1" dir="auto">{e(t["title"])}</div>')
        out.append(f'<div class="dg-glane" style="grid-row:{r};grid-column:2 / {n + 2};background-size:calc(100% / {n}) 100%"></div>')

        label = f'<span>{e(c.n(t["label"]))}</span>' if t.get("label") else ""
        out.append(f'<div class="dg-gbar{hl}" style="grid-row:{r};grid-column:{s + 2} / {f + 3}">{label}</div>')
    return "".join(out) + "</div>"


# ---------- grouped bars ----------
def grouped_bars(spec, c):
    """two to four series compared across groups (methods × metrics, two cohorts × years): zero-based
    columns, the value printed on each, one series highlighted. Groups run in reading direction"""
    groups, series = spec["groups"], spec["series"]
    hl = spec.get("highlight")
    unit = spec.get("unit", "")
    G, S = len(groups), len(series)
    vals = [float(v) for s in series for v in s["values"]]
    if any(len(s["values"]) != G for s in series):
        raise ValueError("grouped_bars: every series needs one value per group")
    if min(vals) < 0:
        raise ValueError("grouped_bars draws zero-based columns; negative values need another chart")
    ticks = nice_ticks(0, max(vals) or 1)
    top_v = ticks[-1] or 1
    W, H = c.w, c.h
    pad_l, pad_r, pad_t, pad_b = 76, 24, 64, 64
    mirror = c.rtl and spec.get("mirror", True)
    X0, X1 = pad_l, W - pad_r
    gw = (X1 - X0) / G
    inner = gw * 0.74
    bw = inner / S
    Y = lambda v: pad_t + (1 - v / top_v) * (H - pad_t - pad_b)
    fmt = lambda v: int(v) if float(v).is_integer() else v
    shade = lambda k: 1 if k == hl else (0.9 - 0.5 * (k / max(1, S - 1)) if hl is None else 0.85 - 0.45 * (k / max(1, S - 1)))
    out = [f'<div class="dg dg-gbars" style="width:{W}px;height:{H}px">'
           f'<svg class="dg-svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" direction="ltr">']
    for v in ticks:
        out.append(f'<line x1="{X0}" x2="{X1}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" class="dg-grid{" dg-base" if v == 0 else ""}"/>')
        out.append(f'<text x="{X0 - 12}" y="{Y(v) + 5:.1f}" text-anchor="end" class="dg-tick">{e(c.n(fmt(v)))}{e(unit)}</text>')
    for g, name in enumerate(groups):
        gi = G - 1 - g if mirror else g
        gx = X0 + gi * gw + (gw - inner) / 2
        for k, s in enumerate(series):
            ki = S - 1 - k if mirror else k
            v = float(s["values"][g])
            x, y = gx + ki * bw + bw * 0.08, Y(v)
            cls = "dg-col dg-hl" if k == hl else "dg-col"
            out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bw * 0.84:.1f}" height="{Y(0) - y:.1f}" rx="3" class="{cls}" '
                       f'style="opacity:{shade(k):.2f}"/>')
            out.append(f'<text x="{x + bw * 0.42:.1f}" y="{y - 8:.1f}" text-anchor="middle" class="dg-val{" dg-hl" if k == hl else ""}">'
                       f'{e(c.n(fmt(v)))}{e(unit)}</text>')
        out.append(f'<text x="{X0 + gi * gw + gw / 2:.1f}" y="{H - pad_b + 32}" text-anchor="middle" class="dg-label">{e(name)}</text>')
    out.append("</svg>")
    leg = "".join(f'<li class="{"dg-hl" if k == hl else ""}"><i style="opacity:{shade(k):.2f}"></i><b>{e(s["name"])}</b></li>'
                  for k, s in enumerate(series))
    return "".join(out) + f'<ul class="dg-gleg">{leg}</ul></div>'


KINDS = {"cycle": cycle, "matrix": matrix, "hierarchy": hierarchy, "timeline": timeline,
         "pyramid": pyramid, "venn": venn, "bars": bars, "line": line, "process": process,
         "scatter": scatter, "pie": pie, "gantt": gantt, "grouped_bars": grouped_bars}


def render(spec, lang="en", w=1456, h=560):
    kind = spec.get("kind")
    if kind not in KINDS:
        raise ValueError(f"unknown diagram kind {kind!r}; one of {', '.join(KINDS)}")
    return KINDS[kind](spec, Ctx(lang, w, h))
