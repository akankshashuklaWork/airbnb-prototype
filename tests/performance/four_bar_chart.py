"""Four-bar throughput chart for B, B+S, B+S+K and B+S+K+Other, from the summary that ai_intake_compare.py writes.

    .venv/bin/python tests/performance/four_bar_chart.py --summary docs/evidence/perf/four-configs-20261130/ai_intake_summary.csv \
        --out docs/evidence/perf/four-bar-20261130.svg

Every bar is the same workload (POST /ai/requests until the parser stage ends, 100 users, same 300 s window); the value is
completed requests per second. The row marked BSKR (Redis on the property search) was tried and is not one of the four bars.
"""
from __future__ import annotations

import argparse
import csv
from html import escape
from pathlib import Path

BARS = [("B", "B", "Baseline"), ("BS", "B+S", "+ semantic cache"), ("BSK", "B+S+K", "+ 3 parser consumers"),
        ("BSKO", "B+S+K+Other", "+ 3 recorder consumers")]
COLOURS = ["#4A5560", "#1D4ED8", "#B45309", "#0F766E"]


def render(rows: dict[str, dict], path: Path) -> None:
    w, h, left, right, top, bottom = 820, 460, 80, 30, 80, 90
    values = [float(rows[key]["success_per_s"]) for key, *_ in BARS]
    ymax = max(values) * 1.25
    plot_h, slot = h - top - bottom, (w - left - right) / len(BARS)
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" font-family="sans-serif" font-size="13">',
           f'<rect width="{w}" height="{h}" fill="white"/>',
           f'<text x="{w / 2}" y="26" text-anchor="middle" font-size="17" font-weight="bold">Throughput of the AI request intake, 100 users</text>',
           f'<text x="{w / 2}" y="48" text-anchor="middle" fill="#555">Completed requests per second, same workload and 300 s window for every bar</text>']
    for i in range(6):
        y = ymax * i / 5
        py = top + plot_h * (1 - y / ymax)
        out.append(f'<line x1="{left}" y1="{py:.1f}" x2="{w - right}" y2="{py:.1f}" stroke="#e5e7eb"/>')
        out.append(f'<text x="{left - 8}" y="{py + 4:.1f}" text-anchor="end">{y:.2f}</text>')
    out.append(f'<text x="18" y="{top + plot_h / 2}" transform="rotate(-90 18 {top + plot_h / 2})" text-anchor="middle">completed requests per second</text>')
    for i, ((key, label, caption), value) in enumerate(zip(BARS, values, strict=True)):
        x = left + i * slot + slot * 0.2
        bar_h = plot_h * value / ymax
        done = int(rows[key]["successes"])
        out.append(f'<rect x="{x:.1f}" y="{top + plot_h - bar_h:.1f}" width="{slot * 0.6:.1f}" height="{bar_h:.1f}" fill="{COLOURS[i]}"/>')
        out.append(f'<text x="{x + slot * 0.3:.1f}" y="{top + plot_h - bar_h - 8:.1f}" text-anchor="middle" font-weight="bold">{value:.2f}</text>')
        out.append(f'<text x="{x + slot * 0.3:.1f}" y="{top + plot_h + 20}" text-anchor="middle" font-weight="bold">{escape(label)}</text>')
        out.append(f'<text x="{x + slot * 0.3:.1f}" y="{top + plot_h + 38}" text-anchor="middle" fill="#555">{escape(caption)}</text>')
        out.append(f'<text x="{x + slot * 0.3:.1f}" y="{top + plot_h + 56}" text-anchor="middle" fill="#555">{done} completed</text>')
    out.append("</svg>")
    path.write_text("\n".join(out))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--summary", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    rows = {r["config"]: r for r in csv.DictReader(Path(a.summary).expanduser().open())}
    render(rows, Path(a.out).expanduser())
    for key, label, caption in BARS:
        print(f"{label:12} {float(rows[key]['success_per_s']):.3f} requests per second  {caption}")


if __name__ == "__main__":
    main()
