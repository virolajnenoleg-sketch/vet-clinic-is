from svglib import *

class Seq:
    """Диаграмма последовательности. participants: [(id, label, kind)]; messages — список кортежей."""
    def __init__(self, parts, colW=250, left=40, top=30):
        self.parts, self.colW, self.left, self.top = parts, colW, left, top
        self.x = {p[0]: left + colW / 2 + i * colW for i, p in enumerate(parts)}
        self.W = left * 2 + colW * len(parts)
        self.items = []

    def call(self, a, b, text, ret=False, num=None): self.items.append(("msg", a, b, text, ret))
    def ret(self, a, b, text): self.items.append(("msg", a, b, text, True))
    def self_(self, a, text): self.items.append(("self", a, text))
    def frame(self, kind, label, a=None, b=None): self.items.append(("frame", kind, label, a, b))
    def sep(self, label): self.items.append(("sep", label))
    def end(self): self.items.append(("end",))
    def gap(self, h=10): self.items.append(("gap", h))

    def render(self):
        step = 46
        y = self.top + 118
        # первый проход — раскладка
        pos, frames, stack, act = [], [], [], {}
        for it in self.items:
            if it[0] == "msg":
                pos.append((it, y)); y += step
            elif it[0] == "self":
                n = len(wrap(it[2], int((self.colW - 60) / 6.6)))
                pos.append((it, y)); y += step + 12 + 14 * (n - 1)
            elif it[0] == "frame":
                stack.append((it, y)); y += 28
            elif it[0] == "sep":
                pos.append((it, y)); y += 28
            elif it[0] == "end":
                it0, y0 = stack.pop(); frames.append((it0, y0, y - 12)); y += 8
            elif it[0] == "gap": y += it[1]
        H = int(y + 40)
        s = Svg(self.W, H)
        for pid, label, kind in self.parts:
            x = self.x[pid]
            lines = wrap(label, 22)
            w = max(130, max(tw(l, 13) for l in lines) + 24); h = 20 + 16 * len(lines)
            if kind == "actor":
                s.actor(x, self.top - 8, "")
                s.text(x, self.top + 90, label, 13, "middle", "bold")
                top = self.top + 100
            else:
                s.rect(x - w / 2, self.top, w, h, "#eef3ff", "#2b4fa3", 4, 1.5)
                s.mtext(x, self.top + h / 2, lines, 13, "bold"); top = self.top + h
            s.line(x, top, x, H - 20, dash="7,5", sw=1.2, stroke="#556")
        # фреймы
        for (it, y0, y1) in frames:
            xs = [self.x[i] for i in (it[3], it[4])] if it[3] else [self.left + 10, self.W - self.left - 10]
            x0, x1 = min(xs) - 34, max(xs) + 34
            s.rect(x0, y0 - 6, x1 - x0, y1 - y0 + 12, "none", "#7a5a00", 2, 1.3, dash="2,0")
            s.rect(x0, y0 - 6, tw(it[1], 12) + 26, 20, "#fff4d6", "#7a5a00", 0, 1.2)
            s.text(x0 + 8, y0 + 9, it[1], 12, "start", "bold")
            s.text(x0 + tw(it[1], 12) + 36, y0 + 9, "[" + it[2] + "]", 12, "start", fill="#444")
        for it, y in pos:
            if it[0] == "msg":
                _, a, b, text, ret = it
                xa, xb = self.x[a], self.x[b]
                d = 1 if xb > xa else -1
                xa2, xb2 = xa + d * 5, xb - d * 5
                s.rect(min(xa, xb) - 0 if False else xb - 5 if False else xb - 5, y - 8, 10, 22, "#fff", "#333", 0, 1.2) if not ret else None
                s.line(xa2, y, xb2, y, dash="7,5" if ret else None, sw=1.4)
                s.poly([(xb2 - d * 11, y - 5), (xb2, y), (xb2 - d * 11, y + 5)], end=None) if ret else s.polygon([(xb2, y), (xb2 - d * 12, y - 5), (xb2 - d * 12, y + 5)], "#222", "#222", 1)
                tx = (xa + xb) / 2
                for k, l in enumerate(wrap(text, int(abs(xb - xa) / 6.7))):
                    s.text(tx, y - 7 - (len(wrap(text, int(abs(xb - xa) / 6.7))) - 1 - k) * 14, l, 12.5, "middle", fill="#111")
            elif it[0] == "self":
                _, a, text = it
                x = self.x[a]
                s.rect(x - 5, y - 8, 10, 40, "#fff", "#333", 0, 1.2)
                s.poly([(x + 5, y), (x + 40, y), (x + 40, y + 22), (x + 8, y + 22)], end="solid")
                for k, l in enumerate(wrap(text, int((self.colW - 60) / 6.6))):
                    s.text(x + 48, y + 14 + 14 * k, l, 12.5, "start")
            elif it[0] == "sep":
                s.line(self.left + 6, y - 6, self.W - self.left - 6, y - 6, dash="8,4", sw=1.1, stroke="#7a5a00")
                s.text(self.left + 14, y + 8, "[" + it[1] + "]", 12, "start", fill="#444")
        return s
