#!/usr/bin/env python3
"""Build every logo master from one geometry: symbol (standard, small-size cut, reversed), Latin and Persian
lockups (horizontal, wide, stacked), in colour and reversed. Text is outlined (Inter, Vazirmatn).

  python3 brand/tools/build_logo.py            # writes brand/logo/*.svg
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from textpath import outline as latin  # noqa: E402
from fa_textpath import outline as persian  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "logo"
NAVY, FIROOZEH, FIROOZEH_LIGHT, PAPER, MIST = "#19324D", "#0F7A6E", "#5CC8B9", "#F7F4EE", "#B8C7D9"
WORD_EN, WORD_FA = ["academic", "presentation"], "ارائهٔ آکادمیک"


def pages(gap=12, top=54, base=170, r=16, dip=10, x0=16, x1=240, ctrl=(96, -6)):
    """two pages of an open book; the top edge rises a little, then dips into the spine"""
    c = (x0 + x1) / 2
    sl, sr = c - gap / 2, c + gap / 2
    cx, cy = ctrl
    left = (f"M{x0 + r} {top} Q{cx} {top + cy} {sl:g} {top + dip} V{base} H{x0 + r} "
            f"A{r} {r} 0 0 1 {x0} {base - r} V{top + r} A{r} {r} 0 0 1 {x0 + r} {top} Z")
    mx = x0 + x1
    right = (f"M{x1 - r} {top} Q{mx - cx} {top + cy} {sr:g} {top + dip} V{base} H{x1 - r} "
             f"A{r} {r} 0 0 0 {x1} {base - r} V{top + r} A{r} {r} 0 0 0 {x1 - r} {top} Z")
    return left + " " + right


GEOM = {   # name: (pages kwargs, bar y, bar h, bar x0, bar x1)
    "standard": (dict(), 186, 16, 16, 240),
    "reversed": (dict(gap=14), 187, 14, 17, 239),          # irradiation: white on dark reads heavier, so thin it
    "small": (dict(gap=32, top=32, base=160, r=24, dip=12, x0=16, x1=240, ctrl=(84, -4)), 192, 32, 16, 240),   # 16-unit grid = whole pixels at 16 px
}


def symbol_parts(kind="standard", page_fill=NAVY, bar_fill=FIROOZEH):
    pk, by, bh, bx0, bx1 = GEOM[kind]
    return (f'<path fill="{page_fill}" d="{pages(**pk)}"/>'
            f'<rect fill="{bar_fill}" x="{bx0}" y="{by}" width="{bx1 - bx0}" height="{bh}" rx="{bh / 2:g}"/>')


def svg(w, h, body, title="academic-presentation logo", bg=None):
    rect = f'<rect width="{w}" height="{h}" fill="{bg}"/>' if bg else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:g} {h:g}" width="{w:g}" height="{h:g}" role="img">'
            f'<title>{title}</title>{rect}{body}</svg>\n')


SYM_BOX = (16, 48, 240, 202)      # visual bounds of the standard symbol (top edge bulges to ~y48)


def place_symbol(x, y, height, kind, page_fill, bar_fill):
    x0, y0, x1, y1 = SYM_BOX
    k = height / (y1 - y0)
    return f'<g id="symbol" transform="translate({x - x0 * k:.2f} {y - y0 * k:.2f}) scale({k:.4f})">{symbol_parts(kind, page_fill, bar_fill)}</g>', (x1 - x0) * k


def colours(dark):
    return (PAPER, FIROOZEH_LIGHT, PAPER, "reversed") if dark else (NAVY, FIROOZEH, NAVY, "standard")


def horizontal(lines, dark=False, size=76):
    pf, bf, tf, kind = colours(dark)
    asc, desc, lead = 0.74 * size, 0.06 * size, 1.12 * size
    H = asc + lead * (len(lines) - 1) + desc
    top, pad = (256 - H) / 2, 16
    if len(lines) == 1:                            # one line: centre the symbol on the x-height, a little taller than caps
        sym_h = 1.1 * size
        sym, sw = place_symbol(pad, top + asc - 0.36 * size - sym_h / 2, sym_h, kind, pf, bf)
    else:
        sym, sw = place_symbol(pad, top + H * 0.04, H * 0.92, kind, pf, bf)
    tx = pad + sw + 0.44 * size
    out, width = [], 0
    for i, line in enumerate(lines):
        d, w = latin(line, 600, size, tx, top + asc + lead * i)
        out.append(f'<path fill="{tf}" d="{d}"/>')
        width = max(width, w)
    W = round(tx + width + pad)
    return svg(W, 256, sym + f'<g id="wordmark">{"".join(out)}</g>')


def stacked(lines, dark=False, size=64):
    pf, bf, tf, kind = colours(dark)
    widths = [latin(l, 600, size)[1] for l in lines]
    W = round(max(widths) + 64)
    sym_h = 150
    sw = (SYM_BOX[2] - SYM_BOX[0]) * sym_h / (SYM_BOX[3] - SYM_BOX[1])
    sym, _ = place_symbol((W - sw) / 2, 32, sym_h, kind, pf, bf)
    y = 32 + sym_h + 48 + 0.74 * size
    out = []
    for i, (line, w) in enumerate(zip(lines, widths)):
        d, _ = latin(line, 600, size, (W - w) / 2, y + i * 1.12 * size)
        out.append(f'<path fill="{tf}" d="{d}"/>')
    H = round(y + (len(lines) - 1) * 1.12 * size + 0.06 * size + 32)
    return svg(W, H, sym + f'<g id="wordmark">{"".join(out)}</g>')


def horizontal_fa(dark=False, size=84):
    """RTL lockup: the symbol stands at the right, where reading starts"""
    pf, bf, tf, kind = colours(dark)
    _, w = persian(WORD_FA, 600, size)
    sym_h = 1.08 * size
    sw = (SYM_BOX[2] - SYM_BOX[0]) * sym_h / (SYM_BOX[3] - SYM_BOX[1])
    pad, gap = 16, 0.40 * size
    W = round(pad + w + gap + sw + pad)
    base = 128 + 0.24 * size                      # Persian sits low: optical centre with the symbol
    sym, _ = place_symbol(W - pad - sw, base - 0.88 * size, sym_h, kind, pf, bf)
    d, _ = persian(WORD_FA, 600, size, x_right=W - pad - sw - gap, y=base)
    return svg(W, 256, sym + f'<g id="wordmark"><path fill="{tf}" d="{d}"/></g>', title="لوگوی ارائهٔ آکادمیک")


def stacked_fa(dark=False, size=72):
    pf, bf, tf, kind = colours(dark)
    _, w = persian(WORD_FA, 600, size)
    W = round(w + 64)
    sym_h = 150
    sw = (SYM_BOX[2] - SYM_BOX[0]) * sym_h / (SYM_BOX[3] - SYM_BOX[1])
    sym, _ = place_symbol((W - sw) / 2, 32, sym_h, kind, pf, bf)
    y = 32 + sym_h + 40 + 0.62 * size
    d, _ = persian(WORD_FA, 600, size, x_right=(W + w) / 2, y=y)
    H = round(y + 0.36 * size + 32)
    return svg(W, H, sym + f'<g id="wordmark"><path fill="{tf}" d="{d}"/></g>', title="لوگوی ارائهٔ آکادمیک")


def app_icon(maskable=False):
    """navy tile, paper pages, light firoozeh bar; the small-size cut. Maskable keeps the mark inside the 80% safe zone."""
    k = 0.56 if maskable else 0.70
    off = 256 * (1 - k) / 2
    tile = f'<rect width="256" height="256" fill="{NAVY}"/>' if maskable else f'<rect width="256" height="256" rx="56" fill="{NAVY}"/>'
    mark = f'<g transform="translate({off:g} {off - 4:g}) scale({k})">{symbol_parts("small", PAPER, FIROOZEH_LIGHT)}</g>'
    return svg(256, 256, tile + mark)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    files = {
        "ap-symbol.svg": svg(256, 256, symbol_parts()),
        "ap-symbol-small.svg": svg(256, 256, symbol_parts("small")),
        "ap-symbol-reversed.svg": svg(256, 256, symbol_parts("reversed", PAPER, FIROOZEH_LIGHT)),
        "ap-app-icon.svg": app_icon(),
        "ap-app-icon-maskable.svg": app_icon(maskable=True),
        "ap-horizontal.svg": horizontal(WORD_EN),
        "ap-horizontal-reversed.svg": horizontal(WORD_EN, dark=True),
        "ap-wide.svg": horizontal([" ".join(WORD_EN)], size=72),
        "ap-wide-reversed.svg": horizontal([" ".join(WORD_EN)], dark=True, size=72),
        "ap-stacked.svg": stacked(WORD_EN),
        "ap-stacked-reversed.svg": stacked(WORD_EN, dark=True),
        "ap-horizontal-fa.svg": horizontal_fa(),
        "ap-horizontal-fa-reversed.svg": horizontal_fa(dark=True),
        "ap-stacked-fa.svg": stacked_fa(),
        "ap-stacked-fa-reversed.svg": stacked_fa(dark=True),
    }
    for name, body in files.items():
        (OUT / name).write_text(body, encoding="utf-8")
    print(f"wrote {len(files)} files to {OUT}")


if __name__ == "__main__":
    main()
