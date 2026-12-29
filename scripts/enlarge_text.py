#!/usr/bin/env python3
"""Raise small px font sizes across the site to the readable floor in CLAUDE.md.

Rewrites `font-size:<n>px` / `<n>rem` (under 27px) to `clamp(<mobile>px,<fluid>,<desktop>px)`.
Safe to re-run: values already written as clamp() are not touched.
Skips: @media print, SVG text rules (those that set `fill:`), em/pt values.

    python3 scripts/enlarge_text.py [--dry] [paths...]
"""
import os
import re
import sys
from concurrent.futures import ProcessPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# (original size below, mobile px, desktop px). mobile != desktop on every row, so
# the output is always clamp() and a second run leaves it alone.
STEPS = [
    (12.0, 13, 14), (13.0, 14, 15), (14.0, 15, 16), (15.0, 17, 18),
    (16.0, 17, 19), (17.0, 18, 20), (18.0, 19, 21), (19.0, 20, 23),
    (20.0, 21, 24), (21.0, 22, 25), (23.0, 23, 26), (25.0, 25, 28),
    (27.0, 27, 30),
]
# These already set body text at 20/23px or more: only lift their small text.
ALREADY_LARGE = (
    "chiayi/eerc/", "nantou/siling/", "pingtung/nanjung/",
    "taichung/fces/", "taichung/kles/", "settle-in-taiwan/",
    "resources/festivals/", "resources/one-on-one/", "resources/tutoring/",
)
# The Partners section keeps its original design: never touched. Its pages load
# partners-main.css / partners-search.css, copies of the original shared styles.
KEEP_ORIGINAL = ("partners/", "dom-jones/", "edward-huang/", "assets/css/partners-")
DECL = re.compile(r"font-size:(\s*)(\d*\.?\d+)(px|rem)")
PRINT = re.compile(r"@media\s+print\s*\{(?:[^{}]*\{[^{}]*\})*[^{}]*\}")
RULE = re.compile(r"\{[^{}]*\}")
STYLE = re.compile(r"(<style\b[^>]*>)(.*?)(</style>)", re.S)
INLINE = re.compile(r'\bstyle="[^"]*"')


def sizer(limit):
    def size(m):
        n = float(m.group(2)) * (16 if m.group(3) == "rem" else 1)
        if n >= limit:
            return m.group(0)
        for top, lo, hi in STEPS:
            if n < top:
                return f"font-size:{m.group(1)}clamp({lo}px,{hi / 11:.2f}vw,{hi}px)"
        return m.group(0)
    return size


def convert(path):
    rel = os.path.relpath(path, ROOT)
    if rel.startswith(KEEP_ORIGINAL):
        return 0
    size = sizer(17 if rel.startswith(ALREADY_LARGE) else 27)

    def block(m):
        body = m.group(0)
        if re.search(r"[{;\s\"]fill:", body):  # SVG labels use viewBox units
            return body
        return DECL.sub(size, body)

    def css(text):
        out, pos = [], 0
        for p in PRINT.finditer(text):  # keep print layouts as they are
            out += [RULE.sub(block, text[pos:p.start()]), p.group(0)]
            pos = p.end()
        return "".join(out) + RULE.sub(block, text[pos:])

    with open(path, encoding="utf-8", newline="") as f:
        old = f.read()
    if path.endswith(".css"):
        new = css(old)
    else:
        new = STYLE.sub(lambda m: m.group(1) + css(m.group(2)) + m.group(3), old)
        new = INLINE.sub(block, new)
    if new == old:
        return 0
    if "--dry" not in sys.argv:
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(new)
    return 1


def files(roots):
    for root in roots:
        if os.path.isfile(root):
            yield root
        for d, sub, names in os.walk(root):
            sub[:] = [s for s in sub if s != ".git"]
            for n in names:
                if n.endswith((".html", ".css")):
                    yield os.path.join(d, n)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--dry"] or [ROOT]
    with ProcessPoolExecutor(4) as ex:
        print("changed", sum(ex.map(convert, list(files(args)), chunksize=50)), "files")
