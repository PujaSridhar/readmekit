"""Small helpers for writing SVG by hand.

Everything is set in Courier Prime, a monospace face, so a character is always
0.6 of the font size wide. That keeps layout arithmetic exact without a text
measuring library.
"""
import base64
import io
import os
from xml.sax.saxutils import escape

FONT_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "fonts")
FAMILY = "'Courier Prime', 'Courier New', ui-monospace, SFMono-Regular, Menlo, monospace"
CHAR_W = 0.6  # advance width of Courier Prime, in ems


def esc(s):
    return escape(str(s), {'"': "&quot;"})


def text_width(s, size):
    return len(str(s)) * size * CHAR_W


def clip(s, n):
    s = str(s)
    return s if len(s) <= n else s[: max(0, n - 1)] + "…"


def text(x, y, s, size=14, fill=None, weight=None, anchor=None, cls=None, extra=""):
    attrs = [f'x="{x:g}"', f'y="{y:g}"', f'font-size="{size}"']
    if fill:
        attrs.append(f'fill="{fill}"')
    if weight:
        attrs.append(f'font-weight="{weight}"')
    if anchor:
        attrs.append(f'text-anchor="{anchor}"')
    if cls:
        attrs.append(f'class="{cls}"')
    if extra:
        attrs.append(extra)
    return f'<text {" ".join(attrs)} xml:space="preserve">{esc(s)}</text>'


def spans(x, y, parts, size=14, cls=None):
    """One line made of coloured pieces: parts = [(text, fill, weight|None), ...]."""
    out = []
    for p in parts:
        s, fill = p[0], p[1]
        weight = p[2] if len(p) > 2 else None
        w = f' font-weight="{weight}"' if weight else ""
        out.append(f'<tspan fill="{fill}"{w}>{esc(s)}</tspan>')
    c = f' class="{cls}"' if cls else ""
    return f'<text x="{x:g}" y="{y:g}" font-size="{size}"{c} xml:space="preserve">{"".join(out)}</text>'


def rect(x, y, w, h, fill="none", stroke=None, rx=0, sw=1, extra=""):
    s = f' stroke="{stroke}" stroke-width="{sw}"' if stroke else ""
    r = f' rx="{rx}"' if rx else ""
    return f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" fill="{fill}"{s}{r} {extra}/>'


def line(x1, y1, x2, y2, stroke, sw=1, dash=None, extra=""):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<line x1="{x1:g}" y1="{y1:g}" x2="{x2:g}" y2="{y2:g}" stroke="{stroke}" stroke-width="{sw}"{d} {extra}/>'


def _font_face(chars):
    """@font-face rules with Courier Prime subset to `chars`, as base64 WOFF2.

    GitHub shows README images through its image proxy, where an SVG cannot
    load web fonts, so the font has to travel inside the file. Subsetting keeps
    each card to a few kilobytes. Without fontTools it falls back to the
    system monospace font.
    """
    try:
        from fontTools import subset
        from fontTools.ttLib import TTFont
    except ImportError:
        return ""
    rules = []
    for weight, fname in (("400", "CourierPrime-Regular.ttf"), ("700", "CourierPrime-Bold.ttf")):
        path = os.path.join(FONT_DIR, fname)
        if not os.path.exists(path):
            return ""
        font = TTFont(path)
        opts = subset.Options()
        opts.flavor = "woff2"
        opts.layout_features = []
        opts.name_IDs = []
        opts.notdef_outline = True
        sub = subset.Subsetter(options=opts)
        sub.populate(text="".join(sorted(set(chars))) + " ")
        sub.subset(font)
        buf = io.BytesIO()
        try:
            font.flavor = "woff2"
            font.save(buf)
            fmt = "woff2"
        except Exception:  # brotli missing: ship plain TrueType
            buf = io.BytesIO()
            font.flavor = None
            font.save(buf)
            fmt = "truetype"
        data = base64.b64encode(buf.getvalue()).decode()
        mime = "font/woff2" if fmt == "woff2" else "font/ttf"
        rules.append(
            f"@font-face{{font-family:'Courier Prime';font-weight:{weight};"
            f"src:url(data:{mime};base64,{data}) format('{fmt}');}}"
        )
    return "".join(rules)


def document(width, height, body, title, css="", embed_font=True):
    """Wrap the drawing in an <svg> root with the font and any animation CSS."""
    import re
    visible = re.sub(r"<[^>]+>", "", body)
    visible = visible.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"')
    face = _font_face(visible) if embed_font else ""
    style = (
        f"<style>{face}"
        f"text{{font-family:{FAMILY};}}"
        f"{css}"
        "@media (prefers-reduced-motion: reduce){*{animation:none!important;}}"
        "</style>"
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{esc(title)}">'
        f"<title>{esc(title)}</title>{style}{body}</svg>\n"
    )
