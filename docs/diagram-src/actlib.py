from svglib import *

class Act:
    def __init__(self, lanes, laneW=300, rowH=64, top=40):
        self.lanes, self.laneW, self.rowH, self.top = lanes, laneW, rowH, top
        self.nodes, self.edges, self.maxrow = {}, [], 0
        self.W = laneW * len(lanes)

    def node(self, id, lane, row, text="", kind="action", dx=0, w=None, chars=26):
        cx = lane * self.laneW + self.laneW / 2 + (dx if not isinstance(dx, tuple) else 0)
        cy = self.top + 34 + row * self.rowH
        n = dict(id=id, kind=kind, cx=cx, cy=cy, text=text)
        if kind == "action":
            lines = wrap(text, chars); n["lines"] = lines
            n["w"] = w or min(self.laneW - 36, max(120, max(tw(l, 12.5) for l in lines) + 26)); n["h"] = 18 + 15.5 * len(lines)
        elif kind == "decision":
            lines = wrap(text, 15); n["lines"] = lines; n["w"] = 176; n["h"] = max(70, 28 + 15 * len(lines))
        elif kind in ("start", "end"):
            n["w"] = n["h"] = 22
        elif kind == "bar":
            n["x1"], n["x2"] = dx  # dx = (x1,x2)
            n["cx"] = (n["x1"] + n["x2"]) / 2; n["w"] = n["x2"] - n["x1"]; n["h"] = 6
        self.nodes[id] = n; self.maxrow = max(self.maxrow, row)
        return n

    def A(self, id, side, x=None):
        n = self.nodes[id]
        if side == "t": return (x if x is not None else n["cx"], n["cy"] - n["h"] / 2)
        if side == "b": return (x if x is not None else n["cx"], n["cy"] + n["h"] / 2)
        if side == "l": return (n["cx"] - n["w"] / 2, n["cy"])
        if side == "r": return (n["cx"] + n["w"] / 2, n["cy"])

    def edge(self, a, b, label=None, pts=None, lab=None, sa=None, sb=None, xa=None, xb=None):
        self.edges.append((a, b, label, pts, lab, sa, sb, xa, xb))

    def render(self, extraH=40):
        H = int(self.top + 34 + self.maxrow * self.rowH + 70 + extraH)
        s = Svg(self.W, H)
        for i, name in enumerate(self.lanes):
            s.rect(i * self.laneW, 0, self.laneW, H, "#fff" if i % 2 else "#fafbfe", "#667", 0, 1.3)
            s.rect(i * self.laneW, 0, self.laneW, 34, "#e3eafc", "#667", 0, 1.3)
            s.text(i * self.laneW + self.laneW / 2, 22, name, 14, "middle", "bold")
        for e in self.edges:
            a, b, label, pts, lab, sa, sb, xa, xb = e
            na, nb = self.nodes[a], self.nodes[b]
            if pts is None:
                p0 = self.A(a, sa or "b", xa); p1 = self.A(b, sb or "t", xb)
                if abs(p0[0] - p1[0]) < 1: pts = [p0, p1]
                else:
                    my = (p0[1] + p1[1]) / 2
                    pts = [p0, (p0[0], my), (p1[0], my), p1]
            elif pts == [] and (sa in ("l", "r")):
                p0 = self.A(a, sa); p1 = self.A(b, sb or ("r" if sa == "l" else "l"))
                if abs(p0[1] - p1[1]) < 1: pts = [p0, p1]
                else:
                    mx = (p0[0] + p1[0]) / 2
                    pts = [p0, (mx, p0[1]), (mx, p1[1]), p1]
            else:
                pts = [self.A(a, sa or "b", xa)] + pts + [self.A(b, sb or "t", xb)]
            s.poly(pts, end="solid")
            if label:
                lx, ly = lab if lab else (pts[0][0] + 8, pts[0][1] + 16)
                s.text(lx, ly, label, 12, "start", fill="#333", italic=True)
        for n in self.nodes.values():
            k = n["kind"]
            if k == "action":
                s.rect(n["cx"] - n["w"] / 2, n["cy"] - n["h"] / 2, n["w"], n["h"], "#eef3ff", "#2b4fa3", 12, 1.4)
                s.mtext(n["cx"], n["cy"], n["lines"], 12.5, lh=15.5)
            elif k == "decision":
                x, y, w, h = n["cx"], n["cy"], n["w"] / 2, n["h"] / 2
                s.polygon([(x, y - h), (x + w, y), (x, y + h), (x - w, y)], "#fff7e0", "#a66b00")
                s.mtext(x, y, n["lines"], 11.5, lh=14)
            elif k == "start": s.circle(n["cx"], n["cy"], 11, "#222", "#222")
            elif k == "end":
                s.circle(n["cx"], n["cy"], 12, "#fff", "#222", 1.6); s.circle(n["cx"], n["cy"], 7, "#222", "#222")
            elif k == "bar": s.rect(n["x1"], n["cy"] - 3, n["w"], 6, "#222", "#222")
        return s
