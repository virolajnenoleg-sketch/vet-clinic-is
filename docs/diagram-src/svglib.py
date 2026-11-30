"""Мини-библиотека рисования UML-диаграмм в SVG (use case, class, activity, sequence)."""
from html import escape

FONT = "Liberation Sans, DejaVu Sans, Arial, sans-serif"
CW = 0.56  # средняя ширина символа в долях размера шрифта


def tw(text, size=13):
    return len(text) * size * CW


def wrap(text, maxChars):
    words, lines, cur = text.split(" "), [], ""
    for w in words:
        if cur and len(cur) + 1 + len(w) > maxChars:
            lines.append(cur); cur = w
        else:
            cur = (cur + " " + w).strip()
    if cur: lines.append(cur)
    return lines


class Svg:
    def __init__(self, w, h):
        self.w, self.h, self.parts = w, h, []

    def add(self, s): self.parts.append(s)

    def rect(self, x, y, w, h, fill="#fff", stroke="#222", rx=0, sw=1.4, dash=None, opacity=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        o = f' fill-opacity="{opacity}"' if opacity else ""
        self.add(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" fill="{fill}"{o} stroke="{stroke}" stroke-width="{sw}"{d}/>')

    def ellipse(self, cx, cy, rx, ry, fill="#fff", stroke="#222", sw=1.4):
        self.add(f'<ellipse cx="{cx:.1f}" cy="{cy:.1f}" rx="{rx:.1f}" ry="{ry:.1f}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')

    def circle(self, cx, cy, r, fill="#fff", stroke="#222", sw=1.4):
        self.add(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')

    def line(self, x1, y1, x2, y2, stroke="#222", sw=1.4, dash=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{stroke}" stroke-width="{sw}"{d}/>')

    def poly(self, pts, stroke="#222", sw=1.4, dash=None, end=None, start=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        me = f' marker-end="url(#{end})"' if end else ""
        ms = f' marker-start="url(#{start})"' if start else ""
        p = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        self.add(f'<polyline points="{p}" fill="none" stroke="{stroke}" stroke-width="{sw}"{d}{me}{ms}/>')

    def polygon(self, pts, fill="#fff", stroke="#222", sw=1.4):
        p = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        self.add(f'<polygon points="{p}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')

    def text(self, x, y, s, size=13, anchor="start", weight="normal", fill="#111", italic=False, family=None):
        st = ' font-style="italic"' if italic else ""
        fam = family or FONT
        self.add(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" text-anchor="{anchor}" font-weight="{weight}" fill="{fill}" font-family="{fam}"{st}>{escape(s)}</text>')

    def mtext(self, cx, cy, lines, size=13, weight="normal", fill="#111", lh=None):
        lh = lh or size * 1.25
        y0 = cy - (len(lines) - 1) * lh / 2 + size * 0.35
        for i, l in enumerate(lines):
            self.text(cx, y0 + i * lh, l, size, "middle", weight, fill)

    def actor(self, cx, top, label, size=14):
        self.circle(cx, top + 10, 10)
        self.line(cx, top + 20, cx, top + 52); self.line(cx - 18, top + 32, cx + 18, top + 32)
        self.line(cx, top + 52, cx - 15, top + 76); self.line(cx, top + 52, cx + 15, top + 76)
        lines = wrap(label, 16)
        for i, l in enumerate(lines):
            self.text(cx, top + 96 + i * 17, l, size, "middle", "bold")

    def render(self):
        defs = '''<defs>
<marker id="open" viewBox="0 0 12 12" refX="11" refY="6" markerWidth="11" markerHeight="11" orient="auto"><path d="M1,1 L11,6 L1,11" fill="none" stroke="#222" stroke-width="1.5"/></marker>
<marker id="solid" viewBox="0 0 12 12" refX="11" refY="6" markerWidth="11" markerHeight="11" orient="auto"><path d="M0,1 L12,6 L0,11 z" fill="#222"/></marker>
<marker id="hollow" viewBox="0 0 14 14" refX="13" refY="7" markerWidth="14" markerHeight="14" orient="auto"><path d="M1,1 L13,7 L1,13 z" fill="#fff" stroke="#222" stroke-width="1.4"/></marker>
</defs>'''
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" viewBox="0 0 {self.w} {self.h}">'
                f'<rect width="100%" height="100%" fill="#fff"/>{defs}' + "".join(self.parts) + "</svg>")


# -------------------------------------------------------------- класс
class Box:
    def __init__(self, name, attrs, methods, x, y, stereotype=None, abstract=False, w=None, size=12.5, fill="#fff"):
        self.name, self.attrs, self.methods, self.x, self.y = name, attrs, methods, x, y
        self.stereotype, self.abstract, self.size, self.fill = stereotype, abstract, size, fill
        self.lh = size * 1.42
        widest = max([tw(name, 14) + 30] + [tw(s, size) + 18 for s in (attrs or []) + (methods or [])] + [tw(stereotype or "", size) + 20])
        self.w = w or max(150, widest)
        self.headH = 34 if stereotype else 26
        self.attrH = max(len(attrs), 1) * self.lh + 8 if attrs is not None else 0
        self.methH = max(len(methods), 1) * self.lh + 8 if methods is not None else 0
        self.h = self.headH + (self.attrH if attrs is not None else 0) + (self.methH if methods is not None else 0)

    @property
    def cx(self): return self.x + self.w / 2
    @property
    def cy(self): return self.y + self.h / 2
    @property
    def r(self): return self.x + self.w
    @property
    def b(self): return self.y + self.h

    def draw(self, svg):
        svg.rect(self.x, self.y, self.w, self.h, self.fill, "#222", 0, 1.5)
        cy = self.y + self.headH / 2 + (4 if not self.stereotype else 0)
        if self.stereotype:
            svg.text(self.cx, self.y + 14, self.stereotype, self.size, "middle")
            svg.text(self.cx, self.y + 29, self.name, 14, "middle", "bold", italic=self.abstract)
        else:
            svg.text(self.cx, self.y + 18, self.name, 14, "middle", "bold", italic=self.abstract)
        y = self.y + self.headH
        if self.attrs is not None:
            svg.line(self.x, y, self.x + self.w, y, sw=1.2)
            for i, a in enumerate(self.attrs):
                svg.text(self.x + 9, y + 4 + (i + 1) * self.lh - 3, a, self.size)
            y += self.attrH
        if self.methods is not None:
            svg.line(self.x, y, self.x + self.w, y, sw=1.2)
            for i, m in enumerate(self.methods):
                svg.text(self.x + 9, y + 4 + (i + 1) * self.lh - 3, m, self.size, italic=m.startswith("+") and "{abstract}" in m)


def multiplicity(svg, x, y, s, anchor="middle"):
    svg.text(x, y, s, 12, anchor, fill="#333")


def rel(svg, pts, kind, label=None, labelAt=None, m1=None, m2=None):
    """kind: assoc | compos | aggr | inherit | depend | arrow. Для compos ромб у первой точки; для inherit треугольник на последней."""
    if kind == "depend":
        svg.poly(pts, dash="6,4", end="open")
    elif kind == "inherit":
        svg.poly(pts, end="hollow")
    elif kind == "arrow":
        svg.poly(pts, end="open")
    else:
        svg.poly(pts)
    if kind in ("compos", "aggr"):
        (x0, y0), (x1, y1) = pts[0], pts[1]
        dx, dy = x1 - x0, y1 - y0
        L = (dx * dx + dy * dy) ** 0.5 or 1
        ux, uy = dx / L, dy / L
        px, py = -uy, ux
        a = (x0 + ux * 16, y0 + uy * 16)
        c1 = (x0 + ux * 8 + px * 6, y0 + uy * 8 + py * 6)
        c2 = (x0 + ux * 8 - px * 6, y0 + uy * 8 - py * 6)
        svg.polygon([(x0, y0), c1, a, c2], "#222" if kind == "compos" else "#fff")
    if label and labelAt:
        svg.text(labelAt[0], labelAt[1], label, 12, "middle", fill="#333", italic=True)
    for m, (x, y, an) in ((m1[0], m1[1:]) if m1 else (None, (0, 0, "")), (m2[0], m2[1:]) if m2 else (None, (0, 0, ""))):
        if m: svg.text(x, y, m, 12, an, fill="#333")


def save(svg, name):
    open(f"/home/claude/diagrams/{name}.svg", "w", encoding="utf-8").write(svg.render())
