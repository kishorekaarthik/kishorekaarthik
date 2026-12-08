"""Builds assets/stats-dark.svg and assets/stats-light.svg from the GitHub API."""
import json
import os
import sys
import urllib.request
from collections import Counter

USER = os.environ.get("GH_USER", "kishorekaarthik")
TOKEN = os.environ.get("GITHUB_TOKEN", "")

QUERY = """
query($login: String!) {
  user(login: $login) {
    followers { totalCount }
    contributionsCollection { contributionCalendar { totalContributions weeks { contributionDays { date weekday contributionLevel } } } }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
      totalCount
      nodes {
        stargazerCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name color } }
        }
      }
    }
  }
}
"""


def fetch():
    body = json.dumps({"query": QUERY, "variables": {"login": USER}}).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=body,
        headers={"Authorization": f"bearer {TOKEN}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req) as r:
        data = json.load(r)
    if "errors" in data:
        sys.exit(data["errors"])
    u = data["data"]["user"]
    repos = u["repositories"]["nodes"]
    sizes, colors = Counter(), {}
    for repo in repos:
        for e in repo["languages"]["edges"]:
            sizes[e["node"]["name"]] += e["size"]
            colors[e["node"]["name"]] = e["node"]["color"] or "#8d96a0"
    return {
        "repos": u["repositories"]["totalCount"],
        "stars": sum(r["stargazerCount"] for r in repos),
        "contribs": u["contributionsCollection"]["contributionCalendar"]["totalContributions"],
        "followers": u["followers"]["totalCount"],
        "langs": [(n, s, colors[n]) for n, s in sizes.most_common(6)],
        "weeks": [
            [(d["date"], d["weekday"], d["contributionLevel"]) for d in w["contributionDays"]]
            for w in u["contributionsCollection"]["contributionCalendar"]["weeks"]
        ],
    }


def svg(d, fg, muted, line):
    W = 1200
    font = "ui-monospace, 'SF Mono', SFMono-Regular, Menlo, Consolas, monospace"
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="250" viewBox="0 0 {W} 250">',
        f"<style>.m{{font-family:{font};}} .s{{font-family:Georgia,'Times New Roman',serif;}}"
        "</style>",
    ]
    items = [("repos", d["repos"]), ("stars", d["stars"]), ("contributions this year", d["contribs"]), ("followers", d["followers"])]
    col = W / len(items)
    for i, (label, val) in enumerate(items):
        x = col * i + col / 2
        out.append(f'<text x="{x}" y="70" text-anchor="middle" class="s" font-size="52" fill="{fg}">{val}</text>')
        out.append(f'<text x="{x}" y="104" text-anchor="middle" class="m" font-size="15" letter-spacing="2" fill="{muted}">{label}</text>')
        if i:
            out.append(f'<line x1="{col * i}" y1="30" x2="{col * i}" y2="110" stroke="{line}"/>')

    total = sum(s for _, s, _ in d["langs"]) or 1
    x, bar_y, bar_w = 80, 150, W - 160
    out.append(f'<clipPath id="b"><rect x="80" y="{bar_y}" width="{bar_w}" height="8" rx="4"/></clipPath><g clip-path="url(#b)">')
    for _, s, c in d["langs"]:
        w = bar_w * s / total
        out.append(f'<rect x="{x}" y="{bar_y}" width="{w}" height="8" fill="{c}"/>')
        x += w
    out.append("</g>")

    lx = 80
    for name, s, c in d["langs"]:
        pct = f"{100 * s / total:.1f}%"
        out.append(f'<circle cx="{lx + 5}" cy="196" r="5" fill="{c}"/>')
        out.append(f'<text x="{lx + 18}" y="201" class="m" font-size="15" fill="{fg}">{name} <tspan fill="{muted}">{pct}</tspan></text>')
        lx += 18 + (len(name) + len(pct) + 1) * 9.2 + 34
    out.append("</svg>")
    return "\n".join(out)


LEVELS = ["NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE"]
MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()


def graph(weeks, colors, muted):
    cell, gap, left, top = 17, 4, 28, 30
    step = cell + gap
    W = left * 2 + len(weeks) * step - gap
    H = top + 7 * step + 34
    font = "ui-monospace, 'SF Mono', SFMono-Regular, Menlo, Consolas, monospace"
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
           f"<style>.m{{font-family:{font};}}</style>"]
    last_month = None
    for i, week in enumerate(weeks):
        x = left + i * step
        month = int(week[0][0][5:7])
        if month != last_month and i < len(weeks) - 2:
            out.append(f'<text x="{x}" y="18" class="m" font-size="13" fill="{muted}">{MONTHS[month - 1]}</text>')
            last_month = month
        for date, weekday, level in week:
            y = top + weekday * step
            out.append(f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="4" fill="{colors[LEVELS.index(level)]}"><title>{date}</title></rect>')
    ly = top + 7 * step + 14
    lx = W - left - 5 * step - 60
    out.append(f'<text x="{lx - 10}" y="{ly + 13}" text-anchor="end" class="m" font-size="13" fill="{muted}">less</text>')
    for k, c in enumerate(colors):
        out.append(f'<rect x="{lx + k * step}" y="{ly}" width="{cell}" height="{cell}" rx="4" fill="{c}"/>')
    out.append(f'<text x="{lx + 5 * step + 6}" y="{ly + 13}" class="m" font-size="13" fill="{muted}">more</text>')
    out.append("</svg>")
    return "\n".join(out)


if __name__ == "__main__":
    data = json.loads(os.environ["FAKE"]) if os.environ.get("FAKE") else fetch()
    os.makedirs("assets", exist_ok=True)
    open("assets/stats-dark.svg", "w").write(svg(data, "#e6edf3", "#8d96a0", "#30363d"))
    open("assets/stats-light.svg", "w").write(svg(data, "#1f2328", "#656d76", "#d0d7de"))
    open("assets/graph-dark.svg", "w").write(graph(data["weeks"], ["#161b22", "#0e4429", "#006d32", "#26a641", "#39d353"], "#8d96a0"))
    open("assets/graph-light.svg", "w").write(graph(data["weeks"], ["#ebedf0", "#9be9a8", "#40c463", "#30a14e", "#216e39"], "#656d76"))
