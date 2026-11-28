#!/usr/bin/env python3
"""Draw a black & white isometric 3D contribution "city" as SVG.

Usage in GitHub Actions: needs env GITHUB_TOKEN and USERNAME.
Local test: python3 generate_city.py --demo out.svg
"""
import json
import math
import os
import random
import sys
import urllib.request

OUT_DIR = "profile-3d-contrib"
OUT_FILE = "city.svg"

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { contributionCount weekday } }
      }
    }
  }
}
"""


def fetch(login, token):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req) as r:
        data = json.load(r)
    if "errors" in data:
        raise SystemExit(f"GitHub API error: {data['errors']}")
    cal = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    weeks = [[(d["weekday"], d["contributionCount"]) for d in w["contributionDays"]] for w in cal["weeks"]]
    return weeks


def demo_weeks():
    random.seed(4)
    return [[(d, random.choice([0, 0, 0, 1, 2, 3, 5, 8, 12])) for d in range(7)] for _ in range(53)]


# grey levels: (top, left side, right side)
LEVELS = [
    ("#262626", "#1a1a1a", "#141414"),  # 0 contributions
    ("#5c5c5c", "#404040", "#333333"),
    ("#8f8f8f", "#6b6b6b", "#575757"),
    ("#c4c4c4", "#9c9c9c", "#858585"),
    ("#ffffff", "#d4d4d4", "#b8b8b8"),
]


def level(count, mx):
    if count == 0:
        return 0
    return min(4, 1 + int(3 * (count - 1) / max(1, mx - 1)) if mx > 1 else 4)


JAVA_LINES = [
    "public class EcgMonitor {",
    "    private static final int SAMPLE_RATE = 500;",
    "    private final double[] buffer = new double[SAMPLE_RATE * 10];",
    "",
    "    public double filter(double raw, double prev) {",
    "        double alpha = 0.95;",
    "        return alpha * (prev + raw - lastRaw);",
    "    }",
    "",
    "    public int detectHeartRate(double[] signal) {",
    "        int peaks = 0;",
    "        for (int i = 1; i < signal.length - 1; i++) {",
    "            if (signal[i] > THRESHOLD && signal[i] > signal[i - 1]",
    "                    && signal[i] >= signal[i + 1]) {",
    "                peaks++;",
    "            }",
    "        }",
    "        return peaks * 60 / (signal.length / SAMPLE_RATE);",
    "    }",
    "",
    "    public static void main(String[] args) {",
    "        EcgMonitor monitor = new EcgMonitor();",
    "        System.out.println(\"BPM: \" + monitor.detectHeartRate(data));",
    "    }",
    "}",
]


def code_background(W, H):
    from xml.sax.saxutils import escape
    fs, lh = 11, 17
    rows = int(H // lh) + 1
    parts = ['<g font-family="JetBrains Mono, Consolas, Menlo, monospace" font-size="%d" fill="#ffffff" fill-opacity="0.13">' % fs]
    for i in range(rows):
        line = JAVA_LINES[i % len(JAVA_LINES)]
        if line:
            parts.append('<text x="24" y="%d" xml:space="preserve">%s</text>' % (22 + i * lh, escape(line)))
    parts.append("</g>")
    return "".join(parts)


def build_svg(weeks):
    s = 9.0  # tile edge length
    c, si = math.cos(math.radians(30)), math.sin(math.radians(30))
    ew = (c * s, si * s)    # week axis: towards bottom-right
    ed = (-c * s, si * s)   # weekday axis: towards bottom-left
    max_h = 70.0
    counts = [n for w in weeks for _, n in w]
    mx = max(counts) if counts else 0

    boxes = []
    for wi, week in enumerate(weeks):
        for d, n in week:
            h = 2.0 if n == 0 else 4.0 + (n / mx) * max_h
            boxes.append((wi, d, h, level(n, mx)))

    # compute bounds
    pts = []
    for wi, d, h, _ in boxes:
        bx = wi * ew[0] + d * ed[0]
        by = wi * ew[1] + d * ed[1]
        pts += [(bx + ed[0], by + ed[1]), (bx + ew[0], by + ew[1]),
                (bx, by - h), (bx + ew[0] + ed[0], by + ew[1] + ed[1])]
    minx = min(p[0] for p in pts); maxx = max(p[0] for p in pts)
    miny = min(p[1] for p in pts); maxy = max(p[1] for p in pts)
    pad = 30
    W = maxx - minx + 2 * pad
    H = maxy - miny + 2 * pad
    ox, oy = pad - minx, pad - miny

    def poly(points, fill):
        return '<polygon points="%s" fill="%s" stroke="#000000" stroke-width="0.6" stroke-linejoin="round"/>' % (
            " ".join(f"{x + ox:.1f},{y + oy:.1f}" for x, y in points), fill)

    out = []
    for wi, d, h, lv in sorted(boxes, key=lambda b: (b[0] + b[1], b[0])):
        top, left, right = LEVELS[lv]
        px = wi * ew[0] + d * ed[0]
        py = wi * ew[1] + d * ed[1]
        P = (px, py)
        A = (px + ew[0], py + ew[1])
        B = (px + ew[0] + ed[0], py + ew[1] + ed[1])
        D = (px + ed[0], py + ed[1])
        up = lambda p: (p[0], p[1] - h)
        out.append(poly([D, B, up(B), up(D)], left))      # front-left face
        out.append(poly([A, B, up(B), up(A)], right))     # front-right face
        out.append(poly([up(P), up(A), up(B), up(D)], top))  # top face

    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W:.0f} {H:.0f}" width="{W:.0f}" height="{H:.0f}">'
            f'<rect width="100%" height="100%" rx="16" fill="#000000"/>'
            + code_background(W, H)
            + "".join(out) + "</svg>")


def main():
    if len(sys.argv) > 2 and sys.argv[1] == "--demo":
        open(sys.argv[2], "w").write(build_svg(demo_weeks()))
        return
    weeks = fetch(os.environ["USERNAME"], os.environ["GITHUB_TOKEN"])
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(os.path.join(OUT_DIR, OUT_FILE), "w") as f:
        f.write(build_svg(weeks))
    print("written", os.path.join(OUT_DIR, OUT_FILE))


if __name__ == "__main__":
    main()
