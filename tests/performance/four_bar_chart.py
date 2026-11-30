"""Four-bar throughput chart: B, B+S, B+S+K, B+S+K+Other, every bar from a measured file and labelled with its own workload.

    .venv/bin/python tests/performance/four_bar_chart.py --semantic semantic-cache/summary.json \
        --booking booking/booking_summary.csv --search run-pass2/summary.csv --out four_bar.svg [--users 25]

B is the language-model parse with no cache, one request at a time. S is the same parse with the semantic cache on repeated
requests. K is POST /bookings/request accepted through Kafka. Other is cached search. The workloads differ, so the bars are not
additive; the log axis only keeps all four readable.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from html import escape
from pathlib import Path


def bars(semantic: Path, booking: Path, search: Path, users: int) -> list[tuple[str, str, float]]:
    sem = json.loads(semantic.read_text())
    cold, repeated = sem["phases"]["cold"], sem["phases"]["repeated"]
    book = next(r for r in csv.DictReader(booking.open()) if int(r["users"]) == users)
    cached = next(r for r in csv.DictReader(search.open()) if r["mode"] == "cached" and int(r["users"]) == users)
    return [
        ("B", f"AI parse, no cache ({sem['model']}, 1 at a time)", 1000 / cold["mean_ms_miss"]),
        ("B+S", "AI parse, semantic cache, repeated requests", 1000 / repeated["mean_ms_hit"]),
        ("B+S+K", f"Booking requests accepted via Kafka ({users} users)", float(book["rps"])),
        ("B+S+K+Other", f"Search with Redis cache ({users} users)", float(cached["rps"])),
    ]


def render(items: list[tuple[str, str, float]], path: Path) -> None:
    w, h, left, right, top = 900, 330, 130, 40, 70
    lo, hi = math.floor(math.log10(min(v for *_, v in items))) - 0, math.ceil(math.log10(max(v for *_, v in items)))
    span = max(hi - lo, 1)
    plot = w - left - right
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" font-family="sans-serif" font-size="13">',
           f'<rect width="{w}" height="{h}" fill="white"/>',
           f'<text x="{w / 2}" y="26" text-anchor="middle" font-size="17" font-weight="bold">Throughput by stage (requests per second, log scale)</text>',
           f'<text x="{w / 2}" y="46" text-anchor="middle" fill="#555">Each bar is a different measured workload, so the bars are not additive</text>']
    for p in range(lo, hi + 1):
        x = left + (p - lo) / span * plot
        out.append(f'<line x1="{x:.1f}" y1="{top}" x2="{x:.1f}" y2="{h - 40}" stroke="#e5e7eb"/>')
        out.append(f'<text x="{x:.1f}" y="{h - 22}" text-anchor="middle">{10 ** p:g}</text>')
    colours = ["#0f766e", "#1d4ed8", "#92400e", "#6d28d9"]
    for i, (label, desc, value) in enumerate(items):
        y = top + 10 + i * 56
        width = (math.log10(value) - lo) / span * plot
        out.append(f'<text x="{left - 10}" y="{y + 20}" text-anchor="end" font-weight="bold">{escape(label)}</text>')
        out.append(f'<rect x="{left}" y="{y}" width="{max(width, 2):.1f}" height="28" fill="{colours[i % 4]}"/>')
        out.append(f'<text x="{left + max(width, 2) + 6:.1f}" y="{y + 19}">{value:,.2f}</text>')
        out.append(f'<text x="{left}" y="{y + 44}" fill="#555" font-size="12">{escape(desc)}</text>')
    out.append("</svg>")
    path.write_text("\n".join(out))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--semantic", required=True)
    ap.add_argument("--booking", required=True)
    ap.add_argument("--search", required=True)
    ap.add_argument("--users", type=int, default=25)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    items = bars(Path(a.semantic).expanduser(), Path(a.booking).expanduser(), Path(a.search).expanduser(), a.users)
    render(items, Path(a.out).expanduser())
    for label, desc, value in items:
        print(f"{label:12} {value:10.3f} req/s  {desc}")


if __name__ == "__main__":
    main()
