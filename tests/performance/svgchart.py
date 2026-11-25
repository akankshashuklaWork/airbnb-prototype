"""A tiny line-chart writer (plain SVG, no plotting library), so every graph can be rebuilt from its CSV with nothing installed."""
from __future__ import annotations

from html import escape

PALETTE = ["#0f766e", "#1d4ed8", "#b91c1c", "#92400e", "#6d28d9"]


def line_chart(path: str, title: str, xlabel: str, ylabel: str, series: dict[str, list[tuple[float, float]]]) -> None:
    w, h, left, right, top, bottom = 720, 420, 70, 150, 50, 60
    xs = sorted({x for pts in series.values() for x, _ in pts})
    ymax = max((y for pts in series.values() for _, y in pts), default=1) * 1.1 or 1

    def px(x: float) -> float:  # evenly spaced categories: the user counts are 1, 5, 10, 25, ... so a log scale would add nothing
        return left + (xs.index(x) / max(len(xs) - 1, 1)) * (w - left - right)

    def py(y: float) -> float:
        return top + (1 - y / ymax) * (h - top - bottom)

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" font-family="sans-serif" font-size="12">',
           f'<rect width="{w}" height="{h}" fill="white"/>',
           f'<text x="{w / 2}" y="26" text-anchor="middle" font-size="16" font-weight="bold">{escape(title)}</text>']
    for i in range(6):  # horizontal grid and y labels
        y = ymax * i / 5
        out.append(f'<line x1="{left}" y1="{py(y):.1f}" x2="{w - right}" y2="{py(y):.1f}" stroke="#e5e7eb"/>')
        out.append(f'<text x="{left - 8}" y="{py(y) + 4:.1f}" text-anchor="end">{y:,.0f}</text>')
    for x in xs:
        out.append(f'<text x="{px(x):.1f}" y="{h - bottom + 20}" text-anchor="middle">{x:g}</text>')
    out.append(f'<text x="{(left + w - right) / 2}" y="{h - 14}" text-anchor="middle">{escape(xlabel)}</text>')
    out.append(f'<text x="16" y="{h / 2}" transform="rotate(-90 16 {h / 2})" text-anchor="middle">{escape(ylabel)}</text>')
    for n, (name, pts) in enumerate(series.items()):
        colour = PALETTE[n % len(PALETTE)]
        coords = " ".join(f"{px(x):.1f},{py(y):.1f}" for x, y in sorted(pts))
        out.append(f'<polyline points="{coords}" fill="none" stroke="{colour}" stroke-width="2.5"/>')
        for x, y in pts:
            out.append(f'<circle cx="{px(x):.1f}" cy="{py(y):.1f}" r="3.5" fill="{colour}"/>')
        ly = top + 18 * n
        out.append(f'<rect x="{w - right + 14}" y="{ly}" width="12" height="12" fill="{colour}"/>')
        out.append(f'<text x="{w - right + 32}" y="{ly + 11}">{escape(name)}</text>')
    out.append("</svg>")
    with open(path, "w") as f:
        f.write("\n".join(out))
