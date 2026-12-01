#!/usr/bin/env python3
"""Style system: suggest styles from the user's details, and expand a style into a full theme.

  python3 styles.py suggest --venue class --degree master --field management \
      [--logo logo.png] [--brand "#1F3A5F"] [--tone formal|modern|bold] [--allow-effects] [--images N] [--n 4]
  (--images: how many usable figures the source gave; image-led styles need ≥ 3, since the skill uses no stock photos)
  python3 styles.py theme --style 56 [--accent-from-logo logo.png | --accent "#1F3A5F"] \
      --out-css slides/theme.css --out-json theme.json      (fonts: see fonts.py)
  python3 styles.py theme --bg "#FFFFFF" --ink "#19324D" --accent "#B8C7D9" ...   (custom palette)
  python3 styles.py list [--group "Minimal"]

Catalog: ../references/styles.json (80 styles + 10 palettes). Every derived color is
contrast-checked (WCAG): body and secondary text ≥ 7:1, muted ≥ 4.5:1, accent-as-text ≥ 4.5:1.
"""
import argparse
import colorsys
import json
import sys
from pathlib import Path

CATALOG = Path(__file__).resolve().parent.parent / "references" / "styles.json"

VENUE_ACADEMIC_WEIGHT = {  # how much "academic fit" matters per venue
    "defense": 3, "proposal": 3, "conference": 2, "seminar": 2, "class": 2,
    "workshop": 1, "business": 1, "pitch": 0.5, "public": 0.5,
}
RISKY_EFFECTS = {"gradient", "neon", "glass", "soft-shadow", "motion"}


# ---------- color math ----------
def hex2rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def rgb2hex(c):
    return "#" + "".join(f"{max(0, min(255, round(v * 255))):02X}" for v in c)


def lum(h):
    def ch(v):
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = hex2rgb(h)
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def pixels(im):
    """every pixel of a Pillow image: get_flattened_data (Pillow 12.1+), getdata before (removed in Pillow 14)"""
    f = getattr(im, "get_flattened_data", None)
    return f() if f else im.getdata()


def logo_needs_plate(path, theme, on_dark=None):
    """True when the logo would not read on the surface it sits on, so the builders set it on a small light plate
    (a deliberate badge) instead:
    - a logo drawn on an opaque light background (a JPG on white, a PNG without transparency) on a dark surface
      would show as a stark white rectangle;
    - a transparent logo whose artwork is dark (a navy or black crest) would vanish on a dark surface.
    `on_dark` is the surface the logo sits on (the closing panel is dark even in light styles); None means the
    style's own paper (theme["dark"]). Checks the pixels with Pillow."""
    surface_dark = bool(theme and theme.get("dark")) if on_dark is None else bool(on_dark)
    if not surface_dark or not path:
        return False
    p = Path(path)
    if not p.exists() or p.suffix.lower() not in (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"):
        return False
    try:
        from PIL import Image
        with Image.open(p) as im:
            im = im.convert("RGBA")
            w, h = im.size
            pts = [(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1), (w // 2, 0), (w // 2, h - 1)]
            px = [im.getpixel(q) for q in pts]
            im.thumbnail((200, 200))
            ink = [c for c in pixels(im) if c[3] > 128]
    except Exception:
        return False
    Y = lambda c: (0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]) / 255
    opaque = [c for c in px if c[3] > 200]
    if len(opaque) >= 4:
        return len([c for c in opaque if Y(c) > 0.8]) >= 4
    # transparent background: plate the logo when its visible artwork is predominantly dark
    return bool(ink) and sum(Y(c) for c in ink) / len(ink) < 0.45


def panel_is_dark(theme):
    """the closing/cover panel colour is dark (it is in light styles too: they put the paper on a dark panel)"""
    return bool(theme and theme.get("panel")) and lum(theme["panel"]) < 0.4


def mix(a, b, t):

    """t=0 → a, t=1 → b"""
    ra, rb = hex2rgb(a), hex2rgb(b)
    return rgb2hex(tuple(x + (y - x) * t for x, y in zip(ra, rb)))


def push_to_contrast(color, bg, target):
    """Darken (light bg) or lighten (dark bg) color until it reaches target contrast on bg."""
    toward = "#000000" if lum(bg) > 0.4 else "#FFFFFF"
    c, t = color, 0.0
    while contrast(c, bg) < target and t < 1:
        t += 0.04
        c = mix(color, toward, t)
    return c


def saturation(h):
    r, g, b = hex2rgb(h)
    return colorsys.rgb_to_hls(r, g, b)[2]


def rgba(h, a):
    r, g, b = (round(v * 255) for v in hex2rgb(h))
    return f"rgba({r}, {g}, {b}, {a})"


def logo_color(path):
    """Most frequent saturated color of a logo, ignoring transparency, white, black and greys."""
    from PIL import Image
    im = Image.open(path).convert("RGBA")
    im.thumbnail((200, 200))
    counts = {}
    for r, g, b, a in pixels(im):
        if a < 128:
            continue
        h = rgb2hex((r / 255, g / 255, b / 255))
        if saturation(h) < 0.25 or lum(h) > 0.85 or lum(h) < 0.02:
            continue
        key = tuple(round(v * 7) for v in hex2rgb(h))  # coarse bucket
        n, sr, sg, sb = counts.get(key, (0, 0, 0, 0))
        counts[key] = (n + 1, sr + r, sg + g, sb + b)
    if not counts:
        return None
    ranked = sorted(counts.values(), key=lambda v: -v[0])
    colors = [rgb2hex((sr / n / 255, sg / n / 255, sb / n / 255)) for n, sr, sg, sb in ranked[:5]]
    # prefer the most frequent color that can stand as an accent on white (≥3:1); tints come second
    for c in colors:
        if contrast(c, "#FFFFFF") >= 3:
            return c
    return colors[0]


# ---------- catalog ----------
def load():
    return json.loads(CATALOG.read_text(encoding="utf-8"))


def score(s, a):
    pts, why = 0.0, []
    w = VENUE_ACADEMIC_WEIGHT.get(a.venue, 1.5)
    pts += s["academic"] * w
    if a.venue in s["venues"]:
        pts += 3; why.append(f"made for {a.venue}")
    if a.field and a.field in s["fields"]:
        pts += 2.5; why.append(f"suits {a.field}")
    elif "any" in s["fields"]:
        pts += 0.5
    if a.degree in ("phd", "doctorate") and s["academic"] < 2:
        pts -= 3
    risky = RISKY_EFFECTS.intersection(s["effects"])
    if risky and not a.allow_effects:
        pts -= 4
    if "image-led" in s["effects"] and a.images < 3:
        # the skill has no stock photos: only the source's own figures. Without several, these styles look empty
        pts -= 5
    elif "image-led" in s["effects"]:
        why.append(f"uses the source's {a.images} figures")
    if a.tone == "formal" and s["group"].startswith(("Bold", "Illustrative")):
        pts -= 2
    if a.tone == "bold" and s["group"].startswith("Bold"):
        pts += 2; why.append("bold tone")
    if a.tone == "modern" and s["group"].startswith(("Modern", "Premium")):
        pts += 1.5
    if s["id"] in DATA["shortlist"]:
        pts += 1
    if a.brand:
        # brand hue close to the style's accent or ink → the institute's color fits naturally
        bh = colorsys.rgb_to_hls(*hex2rgb(a.brand))[0]
        for role in ("accent", "ink"):
            sh = colorsys.rgb_to_hls(*hex2rgb(s[role]))[0]
            if min(abs(bh - sh), 1 - abs(bh - sh)) < 0.06 and saturation(s[role]) > 0.2:
                pts += 1.5; why.append("matches institute color"); break
    return pts, why


def suggest(a):
    if a.logo and not a.brand:
        a.brand = logo_color(a.logo)
    ranked = sorted(((score(s, a), s) for s in DATA["styles"]), key=lambda x: -x[0][0])
    picks, groups, darks = [], {}, 0
    for (pts, why), s in ranked:
        g = s["group"]
        if groups.get(g, 0) >= 2:                      # variety: at most two per group
            continue
        if s.get("dark") and darks >= 1 and len(picks) < a.n - 1:
            continue
        picks.append((pts, why, s))
        groups[g] = groups.get(g, 0) + 1
        darks += 1 if s.get("dark") else 0
        if len(picks) == a.n:
            break
    out = {"brand_color": a.brand, "suggestions": []}
    for pts, why, s in picks:
        item = {k: s[k] for k in ("id", "name", "group", "desc", "bg", "ink", "accent")}
        item["score"] = round(pts, 1)
        item["why"] = why
        if a.brand:
            item["brand_variant"] = {"accent": push_to_contrast(a.brand, s["bg"], 3.0),
                                     "note": "same style with the institute color as the accent"}
        out["suggestions"].append(item)
    print(json.dumps(out, ensure_ascii=False, indent=2))


# ---------- theme ----------
def build_theme(bg, ink, accent, surface=None, accent2=None, name="custom", radius=None):
    dark = lum(bg) < 0.4
    ink = push_to_contrast(ink, bg, 7.0)
    if surface and 1.03 < contrast(surface, bg) < 1.6:
        raised = surface
    else:
        raised = mix(bg, ink, 0.06 if not dark else 0.09)

    def on_both(c, target):
        """text colors sit on the slide and on cards: meet the target on both surfaces"""
        return push_to_contrast(push_to_contrast(c, bg, target), raised, target)
    ink2 = on_both(mix(ink, bg, 0.2), 7.0)
    ink3 = on_both(mix(ink, bg, 0.45), 4.5)
    accent_ink = on_both(accent, 4.5)
    if dark:
        panel = mix(bg, ink, 0.12)
        room = mix(bg, "#000000", 0.45)
    else:
        panel = ink
        room = mix(ink, "#000000", 0.15)
    # light styles put the paper colour on the dark panel; dark styles put their (light) ink on the slightly
    # lighter panel: starting a dark style from bg stops at a muted grey just past 7:1
    base = ink if dark else bg
    on_panel = base if contrast(base, panel) >= 7 else push_to_contrast(base, panel, 7.0)

    on_panel2 = push_to_contrast(mix(on_panel, panel, 0.3), panel, 4.5)
    # accent used as a fill (marker stroke, key figure) must at least be visible on bg
    accent_fill = accent if contrast(accent, bg) >= 1.6 else accent_ink
    return {
        "name": name, "dark": dark,
        "room": room, "paper": bg, "raised": raised,
        "ink": ink, "ink2": ink2, "ink3": ink3,
        "line": mix(bg, ink, 0.10), "lineStrong": mix(bg, ink, 0.18),
        "accent": accent_fill, "accentInk": accent_ink, "accent2": accent2,
        "panel": panel, "onPanel": on_panel, "onPanel2": on_panel2,
        "radius": radius,
        "checks": {
            "ink/bg": round(contrast(ink, bg), 2), "ink2/bg": round(contrast(ink2, bg), 2),
            "ink3/bg": round(contrast(ink3, bg), 2), "accentInk/bg": round(contrast(accent_ink, bg), 2),
            "ink3/raised": round(contrast(ink3, raised), 2), "accentInk/raised": round(contrast(accent_ink, raised), 2),
            "onPanel/panel": round(contrast(on_panel, panel), 2),
        },
    }


def print_theme(t):
    """the theme a printed document uses. A dark style is made for the projector: on paper it wastes toner, and
    Word or Chrome would set its light text on white page margins. Documents take the style's paper version
    instead: white paper, the style's dark ground as ink, the same accent (darkened for text where it must be),
    the same radius and fonts. Light styles are returned unchanged."""
    if not t or not t.get("dark"):
        return t
    p = build_theme("#FFFFFF", t.get("paper", "#0A192F"), t.get("accent") or t.get("accentInk") or "#2A9D8F",
                    None, t.get("accent2"), f"{t.get('name', 'custom')} · print", t.get("radius"))
    p["print_of"] = t.get("name")
    return p


def theme_css(t):
    """theme.json dict → theme.css text (shared by styles.py, build_html.py, preview_styles.py)."""
    t = {"room": t.get("paper", "#FFFFFF"), **t}       # a partial theme (a document's built-in default) has no room
    r = t.get("radius", 20)
    return f"""/* theme.css — {t.get('name', 'custom')} (generated by styles.py; edit the style choice, not these values) */
:root {{
  --room: {t['room']};
  --paper: {t['paper']};
  --raised: {t['raised']};
  --ink: {t['ink']};
  --ink-2: {t['ink2']};
  --ink-3: {t['ink3']};
  --line: {rgba(t['ink'], .1)};
  --line-strong: {rgba(t['ink'], .18)};
  --accent: {t['accent']};
  --accent-ink: {t['accentInk']};
  --panel: {t['panel']};
  --on-panel: {t['onPanel']};
  --on-panel-2: {t['onPanel2']};
  --hud: {rgba(mix(t['room'], t['ink2'], .5), .55)};

  --radius: {r + 4 if r else 0}px;
  --radius-card: {r}px;
}}
"""


SHARP = ("Swiss", "Brutal", "Bauhaus", "Grid", "Blueprint", "Architectural", "Typography")


def theme(a):
    s = None
    if a.style:
        s = next(x for x in DATA["styles"] if x["id"] == a.style)
        bg, ink, accent = s["bg"], s["ink"], s["accent"]
        surface, accent2, name = s.get("surface"), s.get("accent2"), s["name"]
    else:
        bg, ink, accent, surface, accent2, name = a.bg, a.ink, a.accent, a.surface, None, "custom"
    if a.accent_from_logo:
        c = logo_color(a.accent_from_logo)
        if c:
            accent = c
    elif a.accent and a.style:
        accent = a.accent
    radius = 4 if s and any(k in s["name"] for k in SHARP) else 20
    if s and "Brutal" in s["name"]:
        radius = 0
    t = build_theme(bg, ink, accent, surface, accent2, name, radius)
    if a.out_json:
        Path(a.out_json).write_text(json.dumps(t, ensure_ascii=False, indent=2), encoding="utf-8")
    css = theme_css(t)
    if a.out_css:
        Path(a.out_css).write_text(css, encoding="utf-8")
    print(json.dumps({"name": name, "checks": t["checks"], "accent": t["accent"], "dark": t["dark"]}, ensure_ascii=False))
    if min(t["checks"].values()) < 4.5:
        print("! a contrast check is below 4.5:1 — pick another accent or palette", file=sys.stderr)


def list_styles(a):
    for s in DATA["styles"]:
        if a.group and a.group.lower() not in s["group"].lower():
            continue
        print(f'{s["id"]:>2}  {s["name"]:<36} {s["bg"]} {s["ink"]} {s["accent"]}  academic {s["academic"]}  {s["desc"]}')


DATA = load()

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("suggest")
    p.add_argument("--venue", default="class")
    p.add_argument("--degree", default="")
    p.add_argument("--field", default="")
    p.add_argument("--logo")
    p.add_argument("--brand")
    p.add_argument("--tone", default="")
    p.add_argument("--allow-effects", action="store_true")
    p.add_argument("--images", type=int, default=0, help="usable figures/photos from the source (figures.json count)")
    p.add_argument("--n", type=int, default=4)
    p = sub.add_parser("theme")
    p.add_argument("--style", type=int)
    p.add_argument("--bg"); p.add_argument("--ink"); p.add_argument("--accent"); p.add_argument("--surface")
    p.add_argument("--accent-from-logo")
    p.add_argument("--out-css"); p.add_argument("--out-json")
    p = sub.add_parser("list")
    p.add_argument("--group")
    a = ap.parse_args()
    if a.cmd == "suggest":
        suggest(a)
    elif a.cmd == "theme":
        theme(a)
    else:
        list_styles(a)
