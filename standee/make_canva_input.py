#!/usr/bin/env python3
"""Write the page the editable Canva version of the 80 x 180 cm standee is built from.

    uv run python visual-generation/standee/make_canva_input.py OUT.html
    uv run python visual-generation/standee/make_canva_input.py --src OTHER.src.html OUT.html
    uv run python scripts/ops/html_to_canva_pptx.py OUT.pptx OUT.html \\
        --auto --section "main.banner" --preview DIR
    uv run python visual-generation/standee/make_canva_input.py --self-test

Reads visemi-standee-80x180.src.html and writes ONE self-contained page at three
quarters of print size (60 x 135 cm, 2268 x 5103 CSS px) for the canva-export
route (.claude/skills/canva-export). Canva then resizes the imported design to
80 x 180 cm with the resize-design tool, a uniform x4/3 because the aspect is equal.

Why not print size. A PowerPoint slide side is capped at 56in (142.24 cm; python-pptx
refuses more), and 180 cm is 70.9in. Three quarters is the largest round factor
under the cap, and it matters for the pictures: the converter captures image layers
at 2x, so the chip band, logo and QR reach Canva at 4536 px across, 144 DPI once
resized to 80 cm. Half size would leave them at 96 DPI.

Why rewrite the units instead of keeping zoom. The source reaches its page with
body{zoom:.8749}; the converter measures the page in plain CSS px, so this drops the
zoom and writes every `in` length as px at 63 px per authoring inch
(96 x .875 x .75) instead. Same markup, same copy; the one deliberate difference
from the print is that paragraphs are left-aligned whole words, not justified with
&shy; breaks (see transform()). Do not hand-edit OUT.html; edit the source and
re-run this.

--src takes any other 80 x 180 cm source authored the same way (36 x 81in canvas,
the same @page, html and zoom declarations, __A(path)__ placeholders resolving
against the source's own folder, then the repo root). It gets the generic part of
the rewrite: the page box, the zoom, every `in` length as px, and &shy; stripped.
The two replacements that patch this folder's own markup (the justified blocks and
the scan card's URL bar) apply to visemi-standee-80x180.src.html only. A source
written for the import route avoids both traps itself: left-aligned copy with no
&shy;, and no flat fill clipped by a rounded parent.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]  # .../cat-canh-program-management
SRC = HERE / "visemi-standee-80x180.src.html"
PITCH = REPO / "programs/grant-applications/onsemi/supporting-materials/pitch-deck"

sys.path.insert(0, str(PITCH))
from build_pitch import inline  # noqa: E402  shared substitution logic

PX_PER_IN = 63          # 96 CSS px/in x .875 (print zoom) x .75 (PPTX cap)
PAGE_PX = (36 * PX_PER_IN, 81 * PX_PER_IN)  # 2268 x 5103

# A length in inches: digits, optional fraction, then "in" not followed by a word
# character. The source carries no base64 (assets are __A(path)__ placeholders until
# inline() runs), so this cannot hit a data URI; asset paths like "latin-400" have
# no digit before "in".
IN_LEN = re.compile(r"(?<![\w.])(-?\d*\.?\d+)in\b")
CSS_SPAN = re.compile(r"<style>.*?</style>|style=\"[^\"]*\"", re.S)


def to_px(m: re.Match[str]) -> str:
    v = float(m.group(1)) * PX_PER_IN
    return f"{v:.3f}".rstrip("0").rstrip(".") + "px"


# The page box and the zoom that reached it, replaced by plain px at 3/4 size. Every
# source gets these; each must occur exactly once.
GENERIC = (
    ("@page{size:80cm 180cm;margin:0}", f"@page{{size:{PAGE_PX[0]}px {PAGE_PX[1]}px;margin:0}}"),
    ("html{width:80cm;height:180cm;overflow:hidden}", "html{width:36in;height:81in;overflow:hidden}"),
    ("zoom:.8749;", ""),
)


def transform(src: str, own: bool = True, name: str = SRC.name) -> str:
    """own: the source is visemi-standee-80x180.src.html, so its two markup patches apply."""
    # Comments go first: they quote the print numbers ("zoom", "80.001cm") and would
    # trip the survival check below, and the import page has no reader for them.
    out = re.sub(r"<!--.*?-->", "", src, flags=re.S)
    out = re.sub(r"/\*.*?\*/", "", out, flags=re.S)
    own_patches = (
        # Left-aligned whole words in Canva, not justified with &shy; breaks. The
        # converter writes each browser line as a fixed line and maps justify to
        # left, so justification is lost either way, and a soft-hyphen break arrived
        # with its hyphen DROPPED ("scholar | ship", measured 2026-11-28). Whole
        # words also keep a teammate's retype in Canva free of baked-in breaks.
        (".lead,.prog p,.note{text-align:justify;hyphens:manual}",
         ".lead,.prog p,.note{text-align:left}"),
        # The URL bar's navy is clipped by the scan card's rounded bottom corners. As
        # a flat fill the converter makes it a native rectangle with SQUARE corners
        # poking out of the card (measured 2026-11-28); as a one-stop gradient it is
        # captured as a picture of itself, clipped as the browser draws it, exactly
        # like the arrow band above it. visemi.org stays a text box on top.
        (".scanfoot{flex:0 0 auto;margin:0;height:3in;background:#001669;",
         ".scanfoot{flex:0 0 auto;margin:0;height:3in;background:linear-gradient(#001669,#001669);"),
    )
    for old, new in GENERIC + (own_patches if own else ()):
        if out.count(old) != 1:
            sys.exit(f"expected exactly one {old!r} in {name}; the source changed shape")
        out = out.replace(old, new)
    out = out.replace("&shy;", "")
    # Only inside CSS (the <style> block and style="" attributes), and never inside
    # an asset placeholder: "chip-band-baked-24in.jpg" is a filename, not a length.
    def css_px(m: re.Match[str]) -> str:
        parts = re.split(r"(__A\(.*?\)__)", m.group(0))
        return "".join(p if p.startswith("__A(") else IN_LEN.sub(to_px, p) for p in parts)

    out = CSS_SPAN.sub(css_px, out)
    css = " ".join(re.findall(r"<style>.*?</style>|style=\"[^\"]*\"", out, flags=re.S))
    if "zoom" in css or re.search(r"\d(?:in|cm)\b", css):
        sys.exit("a zoom or a physical unit survived the rewrite")
    return out


def self_test() -> None:
    assert IN_LEN.sub(to_px, "top:2.3in;width:36in;gap:.52in;x:-1in") == \
        "top:144.9px;width:2268px;gap:32.76px;x:-63px"
    assert IN_LEN.sub(to_px, "latin-400.woff2 Vietnam's in 9 in") == "latin-400.woff2 Vietnam's in 9 in"
    html = transform(SRC.read_text(encoding="utf-8"))
    assert f"size:{PAGE_PX[0]}px {PAGE_PX[1]}px" in html
    assert "width:2268px;height:5103px" in html
    assert "chip-band-baked-24in.jpg" in html, "an asset filename was rewritten as a length"
    # Another source gets the generic rewrite only: neither markup patch is required
    # of it, and its lengths, &shy; and placeholders are handled the same way.
    other = ("<style>@page{size:80cm 180cm;margin:0}html{width:80cm;height:180cm;overflow:hidden}"
             "body{width:36in;height:81in;zoom:.8749;}.a{top:2in}</style>"
             '<p style="left:.5in">a&shy;b</p><img src="__A(x/logo-2in.svg)__">')
    got = transform(other, own=False, name="other.src.html")
    assert "size:2268px 5103px" in got and "zoom" not in got
    assert "top:126px" in got and "left:31.5px" in got and ">ab</p>" in got
    assert "logo-2in.svg" in got, "an asset filename was rewritten as a length"
    print("self-test ok")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out", type=Path, nargs="?")
    ap.add_argument("--src", type=Path, default=SRC, help=f"source page (default: {SRC.name})")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if not a.out:
        ap.error("OUT.html is required")
    src = a.src.resolve()
    own = src == SRC.resolve()
    html, n = inline(transform(src.read_text(encoding="utf-8"), own, src.name), [src.parent, REPO])
    a.out.write_text(html, encoding="utf-8")
    print(f"{a.out}  {PAGE_PX[0]}x{PAGE_PX[1]} CSS px  {len(html) / 1e6:.2f} MB  {n} assets inlined")


if __name__ == "__main__":
    main()
