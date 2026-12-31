import json
import os
import urllib.request
from pathlib import Path

TOKEN = os.environ.get("GH_STATS_TOKEN", "")
if not TOKEN:
    raise SystemExit("Missing GH_STATS_TOKEN repository secret.")

API = "https://api.github.com"
HEADERS = {
    "Authorization": f"Bearer {TOKEN}",
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
    "User-Agent": "aruntito-language-stats",
}

# Languages that are text, documentation, or data rather than code.
# GitHub's Languages API (Linguist) already excludes most prose, but
# filter explicitly so the card only ever calculates code.
NON_CODE_LANGUAGES = {
    "AsciiDoc",
    "BibTeX",
    "CSV",
    "INI",
    "JSON",
    "JSON5",
    "JSONC",
    "Markdown",
    "MDX",
    "MediaWiki",
    "Org",
    "Pod",
    "Properties",
    "reStructuredText",
    "Rich Text Format",
    "Roff",
    "SVG",
    "TeX",
    "Text",
    "TOML",
    "TSV",
    "XML",
    "YAML",
}

COLORS = {
    "Python": "#3977B8",
    "HTML": "#D6B94C",
    "Blade": "#E85D3D",
    "TypeScript": "#8176B5",
    "CSS": "#563D7C",
    "Kotlin": "#A97BFF",
    "PHP": "#4F5D95",
    "JavaScript": "#4D8A83",
    "Shell": "#89E051",
    "Swift": "#F05138",
    "Ruby": "#701516",
    "Go": "#00ADD8",
    "Rust": "#DEA584",
    "Java": "#B07219",
    "C": "#555555",
    "C++": "#F34B7D",
    "Vue": "#41B883",
    "Svelte": "#FF3E00",
    "Jupyter Notebook": "#DA5B0B",
    "Dart": "#00B4AB",
    "Elixir": "#6E4A7E",
    "SQL": "#E38C00",
    "Astro": "#FF5D01",
    "Dockerfile": "#384D54",
    "Makefile": "#427819",
}
FALLBACK_COLORS = ["#6A8CAF", "#C08A3E", "#7A9E7E", "#B56576", "#355070", "#8D99AE"]


def get_json(url):
    request = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


# Every repository owned by the authenticated account, public and private.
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

# Count code only: no forks (not his code), no Agent Skills repos
# (Markdown), no text/documentation/data languages.
language_bytes = {}
per_repo = []
excluded = {"forks": 0, "skills": 0}
for repo in repos:
    if repo.get("fork"):
        excluded["forks"] += 1
        continue
    topics = repo.get("topics") or []
    if repo["name"] == "skills" or "agent-skills" in topics:
        excluded["skills"] += 1
        continue
    languages = get_json(f"{API}/repos/{repo['full_name']}/languages")
    code = {
        language: byte_count
        for language, byte_count in languages.items()
        if language not in NON_CODE_LANGUAGES
    }
    if not code:
        continue
    for language, byte_count in code.items():
        language_bytes[language] = language_bytes.get(language, 0) + byte_count
    per_repo.append(
        {
            "name": repo["name"],
            "private": bool(repo.get("private")),
            "total_bytes": sum(code.values()),
            "languages": dict(sorted(code.items(), key=lambda item: -item[1])),
        }
    )
    print(f"Counted {repo['full_name']}: {sum(code.values()):,} code bytes")

total_bytes = sum(language_bytes.values())
if total_bytes == 0:
    raise SystemExit("GitHub returned zero code bytes; refusing to publish empty statistics.")

ranked = sorted(language_bytes.items(), key=lambda item: -item[1])
top = ranked[:8]
other_total = sum(count for _, count in ranked[8:])

entries = []
for index, (name, amount) in enumerate(top):
    color = COLORS.get(name, FALLBACK_COLORS[index % len(FALLBACK_COLORS)])
    entries.append((name, amount, amount / total_bytes * 100, color))
if other_total:
    entries.append(("Other", other_total, other_total / total_bytes * 100, "#9AA1AA"))

repo_count = len(per_repo)
public_count = sum(1 for repo in per_repo if not repo["private"])
private_count = repo_count - public_count

flagged_names = {"mailflare", "priv", "mynew", "buzzed-clone", "smm-gg-clone"}
flagged_bytes = sum(
    repo["total_bytes"] for repo in per_repo if repo["name"] in flagged_names
)
public_bytes = sum(repo["total_bytes"] for repo in per_repo if not repo["private"])
private_bytes = total_bytes - public_bytes
language_detail = ", ".join(f"{name} {amount}" for name, amount in ranked)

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
for index, (language, _, percentage, color) in enumerate(entries):
    col, row = index % 3, index // 3
    base_x = 12 + col * 220
    ly = 82 + row * 40
    legend.append(
        f'<circle cx="{base_x + 8}" cy="{ly - 6}" r="4" fill="{color}"/>'
        f'<text x="{base_x + 22}" y="{ly}" class="label">{language} '
        f'<tspan class="percentage">{percentage:.1f}%</tspan></text>'
    )

height = 102 + 40 * ((len(entries) + 2) // 3)
svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="680" height="{height}" viewBox="0 0 680 {height}" role="img" aria-labelledby="title">
<title id="title">Code by language across {repo_count} public and private repositories</title>
<desc>Total code bytes {total_bytes}; public repositories {public_count}; private repositories {private_count}; imported/clone group bytes {flagged_bytes}; public bytes {public_bytes}; private bytes {private_bytes}; languages {language_detail}</desc>
<style>
  .count {{ font: 600 24px -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; fill: #42464D; }}
  .label {{ font: 22px -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; fill: #42464D; }}
  .percentage {{ fill: #777D86; }}
  @media (prefers-color-scheme: dark) {{
    .count, .label {{ fill: #D0D4DA; }}
    .percentage {{ fill: #9299A3; }}
  }}
</style>
<text x="12" y="23" class="count">Code across {repo_count} repositories</text>
<defs><clipPath id="barClip"><rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="4"/></clipPath></defs>
<g clip-path="url(#barClip)">{''.join(segments)}</g>
{''.join(legend)}
</svg>
"""

Path("assets").mkdir(exist_ok=True)
Path("assets/language-summary.svg").write_text(svg, encoding="utf-8")

Path("assets").mkdir(exist_ok=True)
Path("assets/language-summary.svg").write_text(svg, encoding="utf-8")

print(
    f"Updated code-only language distribution across {repo_count} repositories "
    f"({public_count} public, {private_count} private, {total_bytes:,} code bytes)."
)
