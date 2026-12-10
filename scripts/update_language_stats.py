import os
import json
import urllib.request
from pathlib import Path

TOKEN = os.environ.get("GH_STATS_TOKEN")
if not TOKEN:
    raise SystemExit("Missing GH_STATS_TOKEN repository secret.")

API = "https://api.github.com"
HEADERS = {
    "Authorization": f"Bearer {TOKEN}",
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
    "User-Agent": "aruntito-language-stats",
}

def get_json(url):
    request = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)

# Count every repository owned by the authenticated account, including demo.
# Pagination ensures newly created repositories are included automatically.
repos = []
page = 1
while True:
    url = f"{API}/user/repos?visibility=all&affiliation=owner&per_page=100&page={page}&sort=updated"
    batch = get_json(url)
    if not batch:
        break
    repos.extend(batch)
    if len(batch) < 100:
        break
    page += 1

repo_count = len(repos)

# Keep the restored original six-category language summary intact.
entries = [
    ("HTML", "1.7%", 1.7, "#D6B94C"),
    ("JavaScript", "33.5%", 33.5, "#4D8A83"),
    ("PHP", "22.5%", 22.5, "#C87958"),
    ("TypeScript", "24.3%", 24.3, "#8176B5"),
    ("Python", "13.5%", 13.5, "#3977B8"),
    ("Other", "4.6%", 4.6, "#9AA1AA"),
]

bar_x, bar_y, bar_w, bar_h = 12, 42, 656, 8
segments = []
x = bar_x
for _, _, percentage, color in entries:
    segment_width = bar_w * percentage / 100
    segments.append(
        f'<rect x="{x:.2f}" y="{bar_y}" width="{segment_width:.2f}" '
        f'height="{bar_h}" fill="{color}"/>'
    )
    x += segment_width

legend = []
for index, (language, pct_label, _, color) in enumerate(entries):
    col, row = index % 2, index // 2
    center_x = 170 + col * 340
    dot_x = center_x - 125
    ly = 80 + row * 32
    legend.append(
        f'<circle cx="{dot_x}" cy="{ly - 6}" r="4" fill="{color}"/>'
        f'<text x="{center_x}" y="{ly}" text-anchor="middle" class="label">{language} '
        f'<tspan class="percentage">{pct_label}</tspan></text>'
    )

height = 166
svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="680" height="{height}" viewBox="0 0 680 {height}" role="img" aria-labelledby="title">
<title id="title">Original language summary across {repo_count} owned repositories</title>
<style>
  .count {{ font: 600 26px -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; fill: #42464D; }}
  .label {{ font: 26px -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; fill: #42464D; }}
  .percentage {{ fill: #777D86; }}
  @media (prefers-color-scheme: dark) {{
    .count, .label {{ fill: #D0D4DA; }}
    .percentage {{ fill: #9299A3; }}
  }}
</style>
<text x="12" y="23" class="count">Across {repo_count} repositories</text>
<defs><clipPath id="barClip"><rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="4"/></clipPath></defs>
<g clip-path="url(#barClip)">{''.join(segments)}</g>
{''.join(legend)}
</svg>
"""

Path("assets").mkdir(exist_ok=True)
Path("assets/language-summary.svg").write_text(svg, encoding="utf-8")
print(f"Updated repository count: {repo_count}. Preserved the original six language categories.")
