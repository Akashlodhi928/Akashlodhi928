"""Render the public profile dashboard. Run with gh authenticated, redirect stdout to an SVG."""
import json
import subprocess
from collections import Counter
from datetime import date, timedelta
from html import escape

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


def render(days, repos):
    start, end = min(days), max(days)
    current, best = streaks(days.values())
    languages = Counter(r["primaryLanguage"]["name"] for r in repos
                        if not r["isFork"] and r["primaryLanguage"])
    monthly = Counter()
    for day, count in days.items():
        monthly[day.replace(day=1)] += count

    ink, muted, mint, orange = "#f6f4e9", "#adbfcb", "#6ae1c7", "#ffae73"
    colors = ["#213749", "#39796f", "#48aa98", mint, orange]
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="1120" height="560" viewBox="0 0 1120 560" role="img">',
           f'<title>{sum(days.values())} contributions from {start} to {end}. '
           f'{len(repos)} public repositories. Current streak {current} days, best {best} days.</title>',
           '<rect width="1120" height="560" rx="24" fill="#102134"/>',
           '<g font-family="Arial,Helvetica,sans-serif">']

    def label(x, y, value, size=21, color=muted, weight=400, anchor="start"):
        out.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
                   f'text-anchor="{anchor}" fill="{color}">{escape(str(value))}</text>')

    def rect(x, y, w, h, color, radius=0):
        out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{color}"/>')

    for i, (value, caption) in enumerate([
        (len(repos), "Public repos"), (sum(days.values()), "Contributions"),
        (current, "Current streak"), (best, "Best streak")]):
        x = 44 + i * 264
        label(x, 72, f"{value:,}", 53, mint if i == 1 else ink, 700)
        if i > 1:
            label(x + 32 * len(str(value)) + 8, 70, "day" if value == 1 else "days", 22)
        label(x, 107, caption, 23)
        if i:
            rect(x - 37, 36, 2, 75, colors[0])

    rect(44, 135, 1032, 2, colors[0])
    label(44, 179, "Monthly contributions", 24, ink, 700)
    label(695, 179, "Top languages", 24, ink, 700)
    label(1076, 179, "by repo", 19, muted, 400, "end")
    step = 598 / len(monthly)
    maximum = max(1, max(monthly.values()))
    for index, (month, count) in enumerate(monthly.items()):
        x = round(44 + (index + 0.5) * step)
        height = max(4, round(73 * count / maximum))
        rect(x - 13, 297 - height, 26, height, mint if count else colors[1], 3)
        if count:
            label(x, 288 - height, count, 19, ink, 600, "middle")
        label(x, 324, month.strftime("%b"), 17, muted, 400, "middle")

    total = sum(languages.values())
    for i, (name, count) in enumerate(languages.most_common(3)):
        y = 218 + i * 46
        label(695, y, name, 20, ink)
        label(1076, y, count, 20, ink, 600, "end")
        rect(695, y + 9, 381, 8, colors[0], 4)
        rect(695, y + 9, max(1, round(381 * count / total)), 8, [orange, mint, "#91b9ff"][i], 4)

    rect(44, 350, 1032, 2, colors[0])
    label(44, 391, "Daily activity", 24, ink, 700)
    label(1076, 391, f"{start:%d %b %Y} – {end:%d %b %Y}", 21, muted, 400, "end")
    sunday = start - timedelta(days=start.isoweekday() % 7)
    pitch = 953 / ((end - sunday).days // 7 + 1)
    for row, name in [(1, "Mon"), (3, "Wed"), (5, "Fri")]:
        label(44, 427 + row * 17, name, 17)
    cells = [[] for _ in colors]
    for day, count in days.items():
        col, row = divmod((day - sunday).days, 7)
        level = sum(count >= threshold for threshold in (1, 3, 6, 10))
        cells[level].append(f"M{round(123 + col * pitch)} {414 + row * 17}h14v14h-14z")
    for color, path in zip(colors, cells):
        if path:
            out.append(f'<path fill="{color}" d="{"".join(path)}"/>')
    out.append("</g></svg>")
    return "\n".join(out)


if __name__ == "__main__":
    print(render(*public_data()))
