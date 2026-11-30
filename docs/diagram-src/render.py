import sys, glob, os
from playwright.sync_api import sync_playwright
files = sys.argv[1:] or sorted(glob.glob("/home/claude/diagrams/*.svg"))
with sync_playwright() as p:
    b = p.chromium.launch()
    for f in files:
        svg = open(f, encoding="utf-8").read()
        import re
        w = int(re.search(r'width="(\d+)"', svg).group(1)); h = int(re.search(r'height="(\d+)"', svg).group(1))
        pg = b.new_page(viewport={"width": w, "height": h}, device_scale_factor=2)
        pg.set_content(f'<body style="margin:0">{svg}</body>')
        pg.screenshot(path=f.replace(".svg", ".png"), clip={"x": 0, "y": 0, "width": w, "height": h})
        pg.close()
    b.close()
print("rendered", len(files))
