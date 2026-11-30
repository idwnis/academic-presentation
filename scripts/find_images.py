#!/usr/bin/env python3
"""Find openly licensed photos for a deck or document, show them as a contact sheet, and download only
the ones the user picks, with the licence and credit line recorded.

  python3 find_images.py search "organizational growth office" [--n 12] [--source openverse,commons]
                         [--min-width 1600] [--orientation landscape|portrait|any] [--out source/images]
      → source/images/candidates.json, candidates.html (numbered thumbnails) and, with Chrome, candidates.png
  python3 find_images.py get 3 7 [--out source/images] [--width 2400]
      → downloads candidates 3 and 7, adds them to source/images/credits.json, prints each credit line
  python3 find_images.py credits [--out source/images] [--lang fa]
      → the credit lines, for a credits slide or the document's last page

Sources (no API key, only the search words are sent): Openverse (Creative Commons search across Flickr,
Wikimedia and museums) and Wikimedia Commons. Only licences that allow reuse are kept: CC0, public
domain, CC BY, CC BY-SA (and their versions). "NC"/"ND" are left out so the deck can be shared or posted.
Every downloaded photo needs its credit on the slide (slides.json "visual": {"image", "credit"}).
"""
import argparse
import html
import json
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

UA = {"User-Agent": "academic-presentation-skill/1.0 (image search for class presentations)"}
OK_LICENSES = re.compile(r"^(cc0|pdm|public ?domain|cc[- ]by(?:[- ]sa)?(?:[- ][\d.]+)?|by(?:-sa)?)$", re.I)
HERE = Path(__file__).resolve().parent


def get_json(url):
    import urllib.error
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=25) as r:
            return json.loads(r.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        print(f"! {url.split('/')[2]} unavailable: {getattr(e, 'reason', e)}", file=sys.stderr)
        return None


def openverse(q, n, min_w, orient):
    params = {"q": q, "page_size": min(n * 2, 40), "license": "cc0,pdm,by,by-sa", "mature": "false"}
    if orient in ("landscape", "portrait"):
        params["aspect_ratio"] = {"landscape": "wide", "portrait": "tall"}[orient]
    if min_w >= 1600:
        params["size"] = "large"
    d = get_json("https://api.openverse.org/v1/images/?" + urllib.parse.urlencode(params))
    out = []
    for r in (d or {}).get("results", []):
        lic = (r.get("license") or "").lower()
        ver = r.get("license_version") or ""
        name = "CC0" if lic == "cc0" else ("Public domain" if lic == "pdm" else f"CC {lic.upper()} {ver}".strip())
        out.append({"source": "Openverse/" + (r.get("source") or r.get("provider") or ""), "title": r.get("title") or "",
                    "creator": r.get("creator") or "", "license": name, "license_url": r.get("license_url") or "",
                    "page": r.get("foreign_landing_url") or "", "url": r.get("url"), "thumb": r.get("thumbnail") or r.get("url"),
                    "width": r.get("width") or 0, "height": r.get("height") or 0})
    return out


def commons(q, n, min_w, orient):
    params = {"action": "query", "format": "json", "generator": "search", "gsrsearch": f"{q} filetype:bitmap",
              "gsrnamespace": 6, "gsrlimit": min(n * 2, 40), "prop": "imageinfo",
              "iiprop": "url|size|extmetadata|mime", "iiurlwidth": 480}
    d = get_json("https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(params))
    out = []
    for p in ((d or {}).get("query", {}).get("pages", {}) or {}).values():
        ii = (p.get("imageinfo") or [{}])[0]
        if not ii.get("mime", "").startswith("image/") or ii.get("mime") == "image/svg+xml":
            continue
        meta = ii.get("extmetadata", {})
        val = lambda k: re.sub(r"<[^>]+>", "", (meta.get(k) or {}).get("value", "")).strip()   # noqa: E731
        lic = val("LicenseShortName")
        out.append({"source": "Wikimedia Commons", "title": re.sub(r"^File:|\.\w+$", "", p.get("title", "")),
                    "creator": val("Artist")[:80], "license": lic, "license_url": val("LicenseUrl"),
                    "page": ii.get("descriptionurl", ""), "url": ii.get("url"), "thumb": ii.get("thumburl") or ii.get("url"),
                    "width": ii.get("width", 0), "height": ii.get("height", 0)})
    return out


def allowed(c):
    lic = re.sub(r"\s+", " ", c["license"].strip())
    return bool(lic) and bool(OK_LICENSES.match(lic.replace("CC BY-SA", "cc-by-sa").replace("CC BY", "cc-by")
                                                   .replace("Public domain", "pdm").replace("CC0", "cc0")))


def credit_line(c, lang="en"):
    by = c.get("creator") or ("ناشناس" if lang == "fa" else "unknown")
    src = c["source"].split("/")[0] if c["source"].startswith("Openverse") else c["source"]
    if lang == "fa":
        return f"عکس: {by}، {c['license']}، {src}"
    return f"Photo: {by}, {c['license']}, via {src}"


def sheet(cands, out_dir):
    cards = "".join(
        f'<figure><img src="{html.escape(c["thumb"])}" referrerpolicy="no-referrer"><figcaption><b>{i}</b> '
        f'{html.escape(c["title"][:60])}<br><small>{c["width"]}×{c["height"]} · {html.escape(c["license"])} · '
        f'{html.escape(c["source"])}</small></figcaption></figure>' for i, c in enumerate(cands, 1))
    page = ("<!doctype html><meta charset=utf-8><style>body{margin:24px;font:14px/1.4 system-ui;background:#f4f4f2;color:#222}"
            "main{display:grid;grid-template-columns:repeat(4,1fr);gap:16px}figure{margin:0;background:#fff;border-radius:10px;"
            "overflow:hidden}img{width:100%;height:200px;object-fit:cover;display:block}figcaption{padding:8px 10px}"
            "b{display:inline-block;min-width:24px;font-size:18px}small{color:#666}</style><main>" + cards + "</main>")
    f = out_dir / "candidates.html"
    f.write_text(page, encoding="utf-8")
    sys.path.insert(0, str(HERE))
    from export_slides import browser
    exe = browser()
    if exe:
        rows = (len(cands) + 3) // 4
        subprocess.run([exe, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--virtual-time-budget=15000",
                        f"--window-size=1400,{rows * 290 + 60}", f"--screenshot={out_dir / 'candidates.png'}", f.as_uri()],
                       capture_output=True, timeout=120)
    return f


def cmd_search(a):
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    lists = []
    for src in a.source.split(","):
        fn = {"openverse": openverse, "commons": commons}.get(src.strip())
        if fn:
            lists.append(fn(a.query, a.n, a.min_width, a.orientation))
    found = [c for group in zip(*[l + [None] * (max(map(len, lists), default=0) - len(l)) for l in lists]) for c in group if c]
    seen, series, cands = set(), {}, []
    for c in found:                       # keep each source's relevance order, interleaved
        if not c.get("url") or c["url"] in seen or not allowed(c) or (c["width"] and c["width"] < a.min_width):
            continue
        if a.orientation == "landscape" and c["width"] and c["height"] and c["width"] < c["height"] * 1.2:
            continue
        stem = re.sub(r"[\d\s_.-]+$", "", re.sub(r"\d{4}-\d{2}-\d{2}.*", "", c["title"].lower())).strip()
        if stem and series.get(stem, 0) >= 2:          # not five shots of the same event
            continue
        series[stem] = series.get(stem, 0) + 1
        seen.add(c["url"])
        cands.append(c)
    cands = cands[: a.n]
    (out / "candidates.json").write_text(json.dumps({"query": a.query, "candidates": cands}, ensure_ascii=False, indent=1),
                                         encoding="utf-8")
    if not cands:
        raise SystemExit("no openly licensed photos found: try broader words in English, or use an illustration")
    f = sheet(cands, out)
    for i, c in enumerate(cands, 1):
        print(f"{i:>2}. {c['width']}×{c['height']}  {c['license']:<14} {c['source']:<28} {c['title'][:50]}")
    png = out / "candidates.png"
    print(f"\ncontact sheet: {png if png.exists() else f}. Show it to the user; download only what they pick: "
          f"find_images.py get <numbers> --out {out}")


def cmd_get(a):
    out = Path(a.out).resolve()
    data = json.loads((out / "candidates.json").read_text(encoding="utf-8"))
    cands = data["candidates"]
    credits_file = out / "credits.json"
    credits = json.loads(credits_file.read_text(encoding="utf-8")) if credits_file.exists() else []
    for n in a.numbers:
        c = cands[n - 1]
        url = c["url"]
        if "upload.wikimedia.org" in url and c.get("width", 0) > a.width and "/thumb/" not in url:
            # a sized rendition instead of a 40 MB original
            parts = url.split("/commons/")
            if len(parts) == 2:
                name = parts[1].rsplit("/", 1)[-1]
                w = min((960, 1280, 1920, 3840), key=lambda x: abs(x - a.width))   # Commons serves fixed sizes only
                url = f"{parts[0]}/commons/thumb/{parts[1]}/{w}px-{name}"
        ext = Path(urllib.parse.urlparse(url).path).suffix.lower() or ".jpg"
        ext = ext if ext in (".jpg", ".jpeg", ".png", ".webp") else ".jpg"
        slug = re.sub(r"[^a-z0-9]+", "-", (c["title"] or "photo").lower()).strip("-")[:40] or "photo"
        dest = out / f"{n:02d}-{slug}{ext}"
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90) as r:
                dest.write_bytes(r.read())
        except urllib.error.HTTPError as e:
            if url == c["url"]:
                print(f"✗ {n}: {e.code} from {urllib.parse.urlparse(url).netloc}; pick another", file=sys.stderr)
                continue
            with urllib.request.urlopen(urllib.request.Request(c["url"], headers=UA), timeout=180) as r:   # the original
                dest.write_bytes(r.read())
        try:
            from PIL import Image
            with Image.open(dest) as im:
                im.verify()
            with Image.open(dest) as im:
                # one plain format every builder accepts (cameras save MPO, sites serve WebP), ≤ 2400 px wide
                fmt, real = im.format, im.size
                if fmt not in ("JPEG", "PNG") or im.width > 2400:
                    im2 = im.convert("RGBA" if fmt == "PNG" and im.mode in ("RGBA", "LA", "P") else "RGB")
                    if im2.width > 2400:
                        im2 = im2.resize((2400, round(im2.height * 2400 / im2.width)), Image.LANCZOS)
                    real = im2.size
                    new = dest.with_suffix(".png" if im2.mode == "RGBA" else ".jpg")
                    im2.save(new, quality=88, optimize=True)
                    if new != dest:
                        dest.unlink()
                    dest = new
        except Exception:
            dest.unlink(missing_ok=True)
            print(f"✗ {n}: the download is not a valid image; pick another", file=sys.stderr)
            continue
        entry = {**c, "file": dest.name, "width": real[0], "height": real[1],
                 "credit": credit_line(c), "credit_fa": credit_line(c, "fa")}
        credits = [x for x in credits if x.get("file") != dest.name] + [entry]
        print(f"✓ {dest}  ({real[0]}×{real[1]}, {dest.stat().st_size // 1024} KB)\n  credit: {entry['credit']}\n  page:   {c['page']}")
        if real[0] < 1600:
            # some sources list the original size but serve a smaller copy
            print(f"  ! only {real[0]} px wide: fine beside text (\"visual\"), too soft for a full-slide photo. "
                  f"For full size, open the page above and download the original", file=sys.stderr)
    credits_file.write_text(json.dumps(credits, ensure_ascii=False, indent=1), encoding="utf-8")


def cmd_credits(a):
    f = Path(a.out) / "credits.json"
    if not f.exists():
        raise SystemExit("no credits.json yet")
    for c in json.loads(f.read_text(encoding="utf-8")):
        print((c.get("credit_fa") if a.lang == "fa" else c.get("credit")) + (f" — {c['page']}" if c.get("page") else ""))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("search"); s.add_argument("query"); s.add_argument("--n", type=int, default=12)
    s.add_argument("--source", default="openverse,commons"); s.add_argument("--min-width", type=int, default=1200)
    s.add_argument("--orientation", default="landscape"); s.add_argument("--out", default="source/images")
    g = sub.add_parser("get"); g.add_argument("numbers", type=int, nargs="+"); g.add_argument("--out", default="source/images")
    g.add_argument("--width", type=int, default=1920)
    c = sub.add_parser("credits"); c.add_argument("--out", default="source/images"); c.add_argument("--lang", default="en")
    a = ap.parse_args()
    {"search": cmd_search, "get": cmd_get, "credits": cmd_credits}[a.cmd](a)


if __name__ == "__main__":
    main()
