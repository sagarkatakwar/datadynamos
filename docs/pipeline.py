"""Draws docs/pipeline.svg.

Run from the repo root:  python docs/pipeline.py
Colours mean the same in all my repos: blue is input, grey is processing,
orange is the model or decision rule, green is output.
"""
import csv
import json
from datetime import date, timedelta
from html import escape
from pathlib import Path

DOCS = Path(__file__).resolve().parent
FONT = "Helvetica, Arial, sans-serif"
INK, QUIET, LINE = "#1f2328", "#57606a", "#6e7781"
FILL = {"input": "#dce9f9", "process": "#eceef1", "model": "#fde4cd", "output": "#d8efdd", "plain": "#ffffff"}
EDGE = {"input": "#2f6fbf", "process": "#6e7781", "model": "#c9621a", "output": "#2b8a4b", "plain": "#afb8c1"}


class Figure:
    def __init__(self, width, height):
        self.width, self.height, self.parts = width, height, []

    def box(self, x, y, w, h, kind, title=None, lines=(), dashed=False, top=None, sheets=0):
        """A block. Text is centred unless [top] gives the first baseline."""
        dash = ' stroke-dasharray="6 4"' if dashed else ""
        for i in range(sheets, -1, -1):
            self.parts.append(f'<rect class="box" x="{x + 5 * i}" y="{y - 5 * i}" width="{w}" height="{h}" rx="6" '
                              f'fill="{FILL[kind]}" stroke="{EDGE[kind]}" stroke-width="1.4"{dash}/>')
        rows = ([(title, 15.5, 700, INK)] if title else []) + [(s, 14, 400, INK) for s in lines]
        baseline = top if top is not None else y + h / 2 - (len(rows) - 1) * 9.5 + 5
        for text, size, weight, colour in rows:
            self.text(text, x + w / 2, baseline, size, weight, colour)
            baseline += 19

    def text(self, s, x, y, size=14, weight=400, colour=INK, anchor="middle"):
        self.parts.append(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" font-weight="{weight}" '
                          f'fill="{colour}" text-anchor="{anchor}">{escape(s)}</text>')

    def arrow(self, *points, dashed=False):
        dash = ' stroke-dasharray="6 4"' if dashed else ""
        path = "L".join(f"{x:.1f} {y:.1f}" for x, y in points)
        self.parts.append(f'<path d="M{path}" fill="none" stroke="{LINE}" stroke-width="1.4"{dash} marker-end="url(#tip)"/>')

    def frame(self, x, y, w, h):
        self.parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#ffffff" stroke="#d0d7de"/>')

    def curve(self, values, x, y, w, h, colour, lo=None, hi=None, width=1.6, dash=None, start=0, count=None):
        """A small line plot. None leaves a gap."""
        known = [v for v in values if v is not None]
        lo, hi = min(known) if lo is None else lo, max(known) if hi is None else hi
        last = (count or len(values)) - 1
        runs, run = [], []
        for i, v in enumerate(values):
            if v is None:
                runs.append(run)
                run = []
            else:
                run.append(f"{x + (start + i) / last * w:.1f} {y + h - (v - lo) / (hi - lo) * h:.1f}")
        style = f' stroke-dasharray="{dash}"' if dash else ""
        for r in runs + [run]:
            if len(r) > 1:
                self.parts.append(f'<path d="M{"L".join(r)}" fill="none" stroke="{colour}" stroke-width="{width}" '
                                  f'stroke-linejoin="round"{style}/>')

    def stages(self, *names):
        for name, x in names:
            self.text(name, x, 24, 14, 700, QUIET)

    def legend(self, *names, y=None):
        y, x = y or self.height - 16, 16
        for kind, name in names:
            dash = ' stroke-dasharray="4 3"' if kind == "training" else ""
            fill, edge = (FILL["plain"], LINE) if kind == "training" else (FILL[kind], EDGE[kind])
            self.parts.append(f'<rect x="{x}" y="{y - 11}" width="20" height="13" rx="3" fill="{fill}" stroke="{edge}"{dash}/>')
            self.text(name, x + 27, y, 13.5, 400, QUIET, "start")
            x += 27 + len(name) * 7 + 26

    def save(self, title, description):
        body = "\n".join(self.parts)
        (DOCS / "pipeline.svg").write_text(
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.width} {self.height}" '
            f'width="{self.width}" height="{self.height}" role="img" font-family="{FONT}">\n'
            f"<title>{escape(title)}</title>\n<desc>{escape(description)}</desc>\n"
            '<defs><marker id="tip" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto">'
            f'<path d="M0 0.8L7.4 4L0 7.2z" fill="{LINE}"/></marker></defs>\n'
            f'<rect width="{self.width}" height="{self.height}" fill="#ffffff"/>\n{body}\n</svg>\n',
            encoding="utf-8", newline="\n")


def main():
    with open(DOCS.parent / "data" / "london_hourly_sample.csv", encoding="utf-8") as f:
        week = list(csv.DictReader(f))
    column = lambda name: [float(row[name]) for row in week]  # noqa: E731
    page = (DOCS / "forecast.js").read_text(encoding="utf-8")
    page = json.loads(page[page.index("{"): page.rindex("}") + 1])

    f = Figure(960, 470)
    f.stages(("Input", 91), ("Preprocessing", 262), ("Model", 514), ("Post-processing", 700), ("Output", 862))
    blue, y0, step = EDGE["input"], 40, 64
    rows = [
        ("Temperature", "temp_c", "Difference from usual,", "last 24 hours: n × 9"),
        ("Pressure", "pressure_hpa", "Now, and change over", "3 and 24 h: n × 3"),
        ("Wind", "wind_kmh", "Speed, and its west and", "north parts: n × 3"),
        ("Humidity, cloud", "humidity_pct", "Now, and the day's", "mean cloud: n × 3"),
        ("Date and hour", None, "Yearly and daily", "waves: n × 4"),
    ]
    for i, (name, source, first, second) in enumerate(rows):
        y = y0 + step * i
        f.box(16, y, 150, 54, "input", name, top=y + (19 if source else 23))
        if source:
            f.curve(column(source), 26, y + 27, 130, 20, blue, width=1.3)
        else:
            f.text("of the forecast time", 91, y + 42)
        f.arrow((166, y + 27), (184, y + 27))
        f.box(186, y, 162, 54, "process", None, (first, second))
        f.arrow((348, y + 27), (370, y + 27))
    bottom = y0 + step * 4 + 54
    f.box(372, y0, 34, bottom - y0, "process")
    f.parts.append(f'<text transform="translate(394 {(y0 + bottom) / 2}) rotate(-90)" font-size="14" text-anchor="middle" '
                   f'fill="{INK}"><tspan font-weight="700">Join</tspan>  n × 22</text>')

    middle = 178
    f.arrow((406, middle), (424, middle))
    f.box(426, middle - 62, 170, 124, "model", "Gradient boosting",
          ("one model for each", "of 40 times ahead", "200 trees, 15 leaves", "n × 22 → n × 1"), sheets=2)
    f.arrow((606, middle), (634, middle))
    f.box(636, middle - 36, 128, 72, "process", "Add back", ("the usual", "temperature"))
    f.arrow((764, middle), (784, middle))

    # Training only
    f.box(426, 272, 170, 74, "plain", "Squared error", ("against real minus", "usual, 2015 to 2022"), dashed=True)
    f.arrow((511, 272), (511, middle + 64), dashed=True)

    # The usual temperature comes from the date and hour alone
    f.box(186, 372, 410, 40, "process", None, ("Usual temperature then, 25 weights from 2015 to 2022",))
    f.arrow((91, bottom), (91, 392), (184, 392))
    f.arrow((596, 392), (700, 392), (700, middle + 38))

    f.box(786, 40, 158, 372, "output", "Forecast", ("3 to 120 hours ahead", "1 × 40"), top=62)
    # The test day with the middle error, so the picture is neither a lucky nor a bad one.
    real = lambda day: page["actual"][8 * day + 8: 8 * day + 49]  # noqa: E731
    miss = lambda day: sum(abs(a - b) for a, b in zip(real(day)[1:], page["forecast"][day]))  # noqa: E731
    whole = [d for d in range(len(page["forecast"])) if len(real(d)) == 41 and None not in real(d)]
    day = sorted(whole, key=miss)[len(whole) // 2]
    actual = [v / 10 for v in real(day)]  # the page stores tenths of a degree
    forecast = actual[:1] + [v / 10 for v in page["forecast"][day]]
    made = date.fromisoformat(page["firstDay"]) + timedelta(days=day)
    print("typical day", made, "average miss", round(miss(day) / 400, 2))
    lo, hi = min(actual + forecast) - 2, max(actual + forecast) + 2
    f.frame(796, 122, 138, 150)
    f.curve(actual, 800, 126, 130, 142, "#8c959f", lo, hi)
    f.curve(forecast, 800, 126, 130, 142, EDGE["output"], lo, hi, width=2)
    f.text(f"5 days from {made.day} {made:%b %Y}", 865, 292, 13, 400, QUIET)
    f.text("a day with typical error", 865, 372, 13, 400, QUIET)
    f.text(f"{min(actual + forecast):.0f} to {max(actual + forecast):.0f} °C", 865, 391, 13, 400, QUIET)
    f.parts.append(f'<path d="M806 316h22" stroke="{EDGE["output"]}" stroke-width="2.4"/>')
    f.text("Forecast", 836, 321, 13.5, 400, INK, "start")
    f.parts.append('<path d="M806 340h22" stroke="#8c959f" stroke-width="2"/>')
    f.text("Real", 836, 345, 13.5, 400, INK, "start")

    f.legend(("input", "Input"), ("process", "Processing"), ("model", "Model"), ("output", "Output"), ("training", "Training only"))
    f.save("Forecast pipeline", "Five groups of weather inputs are turned into 22 columns, joined, and given to 40 gradient "
           "boosting models. The usual temperature is added back to give forecasts for 3 to 120 hours ahead.")


if __name__ == "__main__":
    main()
