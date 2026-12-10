import os
import json
import urllib.request
from collections import defaultdict
from pathlib import Path
from html import escape
from decimal import Decimal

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

# Include owned repositories (private, public, forked, and archived), except
# aruntito/demo, which is intentionally excluded from the profile chart.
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

totals = defaultdict(int)
for repo in repos:
    # Keep the profile language chart representative of active product work;
    # the experimental/demo repository is intentionally excluded.
    if repo.get("full_name", "").lower() == "aruntito/demo":
        continue
    for language, byte_count in get_json(repo["languages_url"]).items():
        totals[language] += byte_count

ranked = sorted(
    ((language, count) for language, count in totals.items() if count > 0),
    key=lambda item: (-item[1], item[0].lower()),
)
total_bytes = sum(count for _, count in ranked)
# Show the five leading languages plus one aggregated "Other" category.
if len(ranked) > 5:
    other_count = sum(count for _, count in ranked[5:])
    ranked = ranked[:5] + [("Other", other_count)]
if not total_bytes:
    raise SystemExit("No language data returned; refusing to overwrite the existing card.")

# Display five leading languages plus the aggregated "Other" bucket.
palette = [
    "#3977B8", "#D6B94C", "#4D8A83", "#8176B5", "#C87958",
    "#9AA1AA", "#5B9A70", "#C06C84", "#6B83C2", "#B08A4A",
    "#4F9D9A", "#A16BB5",
]
bar_x, bar_y, bar_w, bar_h = 12, 12, 656, 8
segments = []
x = bar_x
for index, (language, count) in enumerate(ranked):
    segment_width = bar_w * count / total_bytes
    color = palette[index % len(palette)]
    segments.append(
        f'<rect x="{x:.2f}" y="{bar_y}" width="{segment_width:.2f}" '
        f'height="{bar_h}" fill="{color}"/>'
    )
    x += segment_width

columns = 3
row_height = 30
legend_top = 52
rows = (len(ranked) + columns - 1) // columns
height = max(62, legend_top + rows * row_height - 12)
legend = []
for index, (language, count) in enumerate(ranked):
    col = index % columns
    row = index // columns
    lx = 12 + col * 220
    ly = legend_top + row * row_height
    pct = count / total_bytes * 100
    pct_text = format(Decimal(f"{pct:.3g}"), "f")
    if "." in pct_text:
        pct_text = pct_text.rstrip("0").rstrip(".")
    pct_label = f"{pct_text}%"
    color = palette[index % len(palette)]
    legend.append(
        f'<circle cx="{lx + 4}" cy="{ly - 5}" r="3.5" fill="{color}"/>'
        f'<text x="{lx + 14}" y="{ly}" class="label">{escape(language)} '
        f'<tspan class="percentage">{pct_label}</tspan></text>'
    )

svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="680" height="{height}" viewBox="0 0 680 {height}" role="img" aria-labelledby="title">
<title id="title">All programming languages across owned public and private repositories, ranked by code volume</title>
<style>
  .label {{ font: 14px -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; fill: #42464D; }}
  .percentage {{ fill: #777D86; }}
  @media (prefers-color-scheme: dark) {{
    .label {{ fill: #D0D4DA; }}
    .percentage {{ fill: #9299A3; }}
  }}
</style>
<defs>
  <clipPath id="barClip"><rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="4"/></clipPath>
</defs>
<g clip-path="url(#barClip)">{''.join(segments)}</g>
{''.join(legend)}
</svg>
"""

Path("assets").mkdir(exist_ok=True)
Path("assets/language-summary.svg").write_text(svg, encoding="utf-8")
print(f"Updated {len(ranked)} chart entries (top five plus Other when needed) across {len(repos)} owned repositories.")
