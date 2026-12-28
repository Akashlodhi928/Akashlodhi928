"""Render the public profile dashboard. Run with gh authenticated, writes both sizes and themes to dist/."""
import json
import subprocess
from collections import Counter
from datetime import date, timedelta
from html import escape
from pathlib import Path

QUERY = """
query($login: String!, $cursor: String) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
    repositories(first: 100, after: $cursor, privacy: PUBLIC, ownerAffiliations: [OWNER]) {
      pageInfo { hasNextPage endCursor }
      nodes { isFork primaryLanguage { name } }
    }
  }
}
"""


def public_data():
    command = ["gh", "api", "graphql", "-f", "query=" + QUERY, "-f", "login=Akashlodhi928"]
    repos = []
    cursor = []
    while True:
        user = json.loads(subprocess.check_output(command + cursor))["data"]["user"]
        page = user["repositories"]
        repos.extend(page["nodes"])
        if not page["pageInfo"]["hasNextPage"]:
            break
        cursor = ["-f", "cursor=" + page["pageInfo"]["endCursor"]]
    calendar = user["contributionsCollection"]["contributionCalendar"]
    days = {date.fromisoformat(d["date"]): d["contributionCount"]
            for week in calendar["weeks"] for d in week["contributionDays"]}
    if (not days or sum(days.values()) != calendar["totalContributions"]
            or (max(days) - min(days)).days + 1 != len(days)):
        raise ValueError("Incomplete contribution calendar")
    return dict(sorted(days.items())), repos


def streaks(counts):
    current = best = 0
    for count in counts:
        current = current + 1 if count else 0
        best = max(current, best)
    return current, best


def render(days, repos, compact=False, light=False):
    start, end = min(days), max(days)
    current, best = streaks(days.values())
    languages = Counter(r["primaryLanguage"]["name"] for r in repos
                        if not r["isFork"] and r["primaryLanguage"])
    monthly = Counter()
    for day, count in days.items():
        monthly[day.replace(day=1)] += count

    if light:
        bg, ink, muted = "#f0f8f8", "#102746", "#405772"
        mint, orange, blue = "#007b76", "#c55020", "#4565c7"
        colors = ["#d7e7eb", "#94d8cb", "#3cb4a0", mint, orange]
    else:
        bg, ink, muted = "#101b39", "#fff6e5", "#b7cbe3"
        mint, orange, blue = "#62e8d3", "#ffb473", "#a897ff"
        colors = ["#223555", "#39796f", "#48aa98", mint, orange]
    width, height = (624, 950) if compact else (1120, 608)
    right = width - 44
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
           f'viewBox="0 0 {width} {height}" role="img">',
           f'<title>{sum(days.values())} contributions from {start} to {end}. '
           f'{len(repos)} public repositories. Streaks in days, current {current}, best {best}.</title>',
           f'<rect width="{width}" height="{height}" rx="24" fill="{bg}"/>',
           '<style>@media (prefers-reduced-motion: no-preference) {'
           '.bar {animation: rise 1s ease-out both; transform-box: fill-box; transform-origin: center bottom}'
           '@keyframes rise {from {transform: scaleY(.05)}to {transform: scaleY(1)}}'
           '.peak {animation: pulse 3s ease-out infinite; transform-box: fill-box; transform-origin:center}'
           '@keyframes pulse {0% {opacity:.95; transform:scale(1)} 80%,100% {opacity:0; transform:scale(2.1)}}'
           '}</style>',
           '<g font-family="Arial,Helvetica,sans-serif">']

    def label(x, y, value, size=21, color=muted, weight=400, anchor="start"):
        out.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
                   f'text-anchor="{anchor}" fill="{color}">{escape(str(value))}</text>')

    def rect(x, y, w, h, color, radius=0, css=""):
        attr = f' class="{css}"' if css else ""
        out.append(f'<rect{attr} x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{color}"/>')

    for i, (value, caption) in enumerate([
        (len(repos), "Public repos"), (sum(days.values()), "Contributions"),
        (current, "Current streak"), (best, "Best streak")]):
        x = 44 + (i % 2 * 292 if compact else i * 264)
        offset = 120 if compact and i > 1 else 0
        label(x, 72 + offset, f"{value:,}", 53, mint if i == 1 else ink, 700)
        if i > 1:
            label(x + 32 * len(str(value)) + 8, 70 + offset, "day" if value == 1 else "days", 22)
        label(x, 107 + offset, caption, 23)
        if i and (not compact or i % 2):
            rect(x - 37, 36 + offset, 2, 75, colors[0])

    dy = 120 if compact else 0
    rect(44, 135 + dy, right - 44, 2, colors[0])
    label(44, 179 + dy, "Monthly contributions", 24, ink, 700)
    step = (536 if compact else 598) / len(monthly)
    maximum = max(1, max(monthly.values()))
    for index, (month, count) in enumerate(monthly.items()):
        x = round(44 + (index + 0.5) * step)
        bar_height = max(4, round(73 * count / maximum))
        rect(x - 13, 297 + dy - bar_height, 26, bar_height, mint if count else colors[1], 3, "bar")
        if count:
            label(x, 288 + dy - bar_height, count, 19, ink, 600, "middle")
        label(x, 324 + dy, month.strftime("%b"), 17, muted, 400, "middle")

    left = 44 if compact else 695
    top = 520 if compact else 179
    if compact:
        rect(44, 474, right - 44, 2, colors[0])
    label(left, top, "Top languages", 24, ink, 700)
    label(right, top, "by repo", 19, muted, 400, "end")
    total = sum(languages.values())
    for i, (name, count) in enumerate(languages.most_common(3)):
        y = top + 39 + i * 46
        label(left, y, name, 20, ink)
        label(right, y, count, 20, ink, 600, "end")
        rect(left, y + 9, right - left, 8, colors[0], 4)
        bar = max(1, round((right - left) * count / total))
        rect(left, y + 9, bar, 8, [orange, mint, blue][i], 4)

    baseline = 735 if compact else 391
    rect(44, baseline - 41, right - 44, 2, colors[0])
    label(44, baseline, "Daily activity", 24, ink, 700)
    label(right, baseline, f"{start:%d %b %Y} – {end:%d %b %Y}", 21, muted, 400, "end")
    sunday = start - timedelta(days=start.isoweekday() % 7)
    origin = 104 if compact else 123
    pitch = (right - origin) / ((end - sunday).days // 7 + 1)
    side = 7 if compact else 14
    for row, name in [(1, "Mon"), (3, "Wed"), (5, "Fri")]:
        label(44, baseline + 36 + row * 17, name, 17)
    cells = [[] for _ in colors]
    for day, count in days.items():
        col, row = divmod((day - sunday).days, 7)
        level = sum(count >= threshold for threshold in (1, 3, 6, 10))
        cells[level].append(f"M{round(origin + col * pitch)} {baseline + 23 + row * 17}h{side}v14h-{side}z")
    for color, path in zip(colors, cells):
        if path:
            out.append(f'<path fill="{color}" d="{"".join(path)}"/>')
    peak = max(days, key=days.get)
    if days[peak]:
        col, row = divmod((peak - sunday).days, 7)
        x = round(origin + col * pitch) + side / 2
        y = baseline + 30 + row * 17
        out.append(f'<circle class="peak" cx="{x}" cy="{y}" r="8" fill="none" stroke="{orange}" stroke-width="2"/>')
        unit = "contribution" if days[peak] == 1 else "contributions"
        label(44, height - 31, f"Peak  ·  {peak:%d %b}  ·  {days[peak]:,} {unit}", 20, orange, 600)
    label(right - 196, height - 31, "Less", 17)
    for i, color in enumerate(colors):
        rect(right - 148 + i * 20, height - 45, 15, 15, color, 3)
    label(right, height - 31, "More", 17, muted, 400, "end")
    out.append("</g></svg>")
    return "\n".join(out)


if __name__ == "__main__":
    data = public_data()
    directory = Path("dist")
    directory.mkdir(exist_ok=True)
    for compact, size in [(False, ""), (True, "-mobile")]:
        for light, theme in [(False, ""), (True, "-light")]:
            path = directory / f"activity{size}{theme}.svg"
            path.write_text(render(*data, compact=compact, light=light), encoding="utf-8")
