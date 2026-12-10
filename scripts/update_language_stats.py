import json
import os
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

# Include every repository owned by the authenticated account, including
# private, public, archived, forked, and demo repositories.
repos = []
page = 1
while True:
    url = (
        f"{API}/user/repos?visibility=all&affiliation=owner"
        f"&per_page=100&page={page}&sort=updated"
    )
    batch = get_json(url)
    if not batch:
        break
    repos.extend(batch)
    if len(batch) < 100:
        break
    page += 1

# GitHub's Languages API returns source-code bytes by language for each repo.
# Aggregate bytes across all owned repositories before calculating percentages.
language_bytes = {}
for index, repo in enumerate(repos, start=1):
    languages = get_json(f"{API}/repos/{repo['full_name']}/languages")
    for language, byte_count in languages.items():
        language_bytes[language] = language_bytes.get(language, 0) + byte_count
    print(f"[{index}/{len(repos)}] Counted {repo['full_name']}")

categories = [
    ("HTML", "#D6B94C"),
    ("JavaScript", "#4D8A83"),
    ("PHP", "#C87958"),
    ("TypeScript", "#8176B5"),
    ("Python", "#3977B8"),
]
known_total = sum(language_bytes.get(name, 0) for name, _ in categories)
other_total = sum(
    count for name, count in language_bytes.items()
    if name not in {label for label, _ in categories}
)
total_bytes = known_total + other_total
if total_bytes == 0:
    raise SystemExit("GitHub returned zero language bytes; refusing to publish empty statistics.")

entries = []
for name, color in categories:
    amount = language_bytes.get(name, 0)
    entries.append((name, amount / total_bytes * 100, color))
entries.append(("Other", other_total / total_bytes * 100, "#9AA1AA"))

bar_x, bar_y, bar_w, bar_h = 12, 42, 656, 8
segments = []
x = bar_x
for _, percentage, color in entries:
    segment_width = bar_w * percentage / 100
    segments.append(
        f'<rect x="{x:.2f}" y="{bar_y}" width="{segment_width:.2f}" '
        f'height="{bar_h}" fill="{color}"/>'
    )
    x += segment_width

legend = []
for index, (language, percentage, color) in enumerate(entries):
    col, row = index % 3, index // 3
    base_x = 12 + col * 220
    ly = 82 + row * 40
    legend.append(
        f'<circle cx="{base_x + 8}" cy="{ly - 6}" r="4" fill="{color}"/>'
        f'<text x="{base_x + 22}" y="{ly}" class="label">{language} '
        f'<tspan class="percentage">{percentage:.1f}%</tspan></text>'
    )

height = 142
svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="680" height="{height}" viewBox="0 0 680 {height}" role="img" aria-labelledby="title">
<title id="title">Programming language distribution across {len(repos)} owned repositories</title>
<style>
  .count {{ font: 600 24px -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; fill: #42464D; }}
  .label {{ font: 22px -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; fill: #42464D; }}
  .percentage {{ fill: #777D86; }}
  @media (prefers-color-scheme: dark) {{
    .count, .label {{ fill: #D0D4DA; }}
    .percentage {{ fill: #9299A3; }}
  }}
</style>
<text x="12" y="23" class="count">Across {len(repos)} repositories</text>
<defs><clipPath id="barClip"><rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="4"/></clipPath></defs>
<g clip-path="url(#barClip)">{''.join(segments)}</g>
{''.join(legend)}
</svg>
"""

Path("assets").mkdir(exist_ok=True)
Path("assets/language-summary.svg").write_text(svg, encoding="utf-8")
print(f"Updated live language distribution across {len(repos)} owned repositories ({total_bytes:,} language bytes).")
