# Maintaining the profile

Edit the introduction, badges and Selected Projects directly in README.md. Keep the visible Zephyr Zhong credit and ATTRIBUTION.md. The [original template terms](https://github.com/zyh3699/awesome-github-readme-profile/blob/HEAD/LICENSE) cover personal modifications and attribution. The full-width 3:1 banner is the complete artwork in `assets/header.png`. When replacing it, review the image and update `HEADER_SHA256` in `scripts/refresh.py`. The README is the source template. Keep picture sources and image alt text outside the automated sections. Keep the footer waves in `assets/footer.svg`. Change LINES in scripts/typing_svg.py and rebuild after editing. Each line receives a fixed starting position from its final length. The current four-line loop lasts 28.548 seconds. Each 12-unit cursor cell stretches to 18 units in transit. Text and the inverted character layer share a discrete clipping mask. Only the idle block blinks.

## Local checks

Use Python 3.11 or later and GitHub CLI. Only the refresh needs network access. Use a public-data reader for this profile. A credential with private access can produce different figures. Never save API responses or credentials in the repository.

```sh
python3 -B scripts/typing_svg.py
python3 -B -m unittest discover -s tests
gh auth status
python3 -B scripts/refresh.py
git diff --check
git status --short
```

To preview using an optional temporary installation of markdown-it-py, run the following from the repository root. Open http://127.0.0.1:8080/ and stop the server with Ctrl+C. The preview downloads GitHub-style CSS. External badges and the published snake load from their original hosts.

```sh
preview=$(mktemp -d)
uv venv "$preview/env"
uv pip install --python "$preview/env/bin/python" markdown-it-py
mkdir "$preview/site"
cp -R assets "$preview/site/"
curl -fsSL https://raw.githubusercontent.com/sindresorhus/github-markdown-css/main/github-markdown.css -o "$preview/site/github.css"
"$preview/env/bin/python" - <<'PY' > "$preview/site/index.html"
from markdown_it import MarkdownIt
print('<meta charset="utf-8"><meta name="viewport" content="width=device-width"><link rel="stylesheet" href="github.css"><article class="markdown-body" style="max-width:850px;margin:auto;padding:16px">')
print(MarkdownIt('commonmark', {'html': True}).render(open('README.md').read()))
print('</article>')
PY
python3 -m http.server 8080 --bind 127.0.0.1 --directory "$preview/site"
```

## What the numbers mean

- **Calendar** uses [GitHub GraphQL](https://docs.github.com/en/graphql/reference/objects#contributionscollection) for abdulhafeef across GitHub. The rolling period includes today UTC and the preceding 364 dates. It can differ from GitHub's default year or twelve calendar months. Daily counts must match contributionCalendar.totalContributions. GitHub may include anonymized restricted activity and categories beyond the four primary figures.
- **Commits, PRs, issues and reviews** use totalCommitContributions, totalPullRequestContributions, totalIssueContributions and totalPullRequestReviewContributions directly. They reflect the reader's visibility and [GitHub contribution rules](https://docs.github.com/en/account-and-profile/reference/profile-contributions-reference). They include qualifying work outside owned repositories. PRs count openings. Repos on the radar uses totalRepositoriesWithContributedCommits. The chart plots log(1 + count) divided by log(1 + the outer power of ten) on every axis. No restricted counts are allocated to categories.
- **Lifetime** starts on the account creation date. Inclusive windows end at December 31, day 365 or today, whichever comes first. The next window begins the next day, including a separate final day in full leap years. Trailing dates after the requested end are ignored. Every date in the window must occur exactly once per query and the overlap with the rolling calendar must agree. Missing results, private commit groups or more than 100 commit repositories in a window stop publication. Year-to-date starts January 1 UTC. Active days have a positive count. Streaks use full history. An empty today leaves yesterday's streak open.
- **Weekly activity** uses the most recent 13 Sunday-start calendar weeks, including the unfinished week. Buckets and labels use the same UTC dates as the landscape. Partial weeks count only the supplied dates. A monotone cubic curve uses the harmonic mean of adjacent slopes, with zero slope at extrema and endpoints. The chart always starts at zero.
- **Terrain** uses one tile per included date. Sunday is row zero. Week and weekday project onto screen vectors (16, 5.8) and (−10, 14). Tiles use 86.5% of the cell footprint, with 3.5 units of base thickness. A positive day adds 5 + 71 × √(count / maximum) units. Six equal intervals of the same square-root ratio determine positive colors. The first swatch represents zero. Heights and colors are relative to this annual snapshot. Faces darken on the right. Sorting by week plus weekday puts foreground tiles last. The fitted bounds include every pillar and reserve clearance for the radar and donut. CSS interpolates side vertices and translates the top over 1.25 seconds with up to 450 ms of delay. Final geometry is present without animation.
- **Responsive graphics** use one snapshot for the overview, history and landscape. Each has light and dark versions with stacked layouts for viewport widths through 960px. The README selects them with picture sources. The typing and landscape SVGs also accept the #still fragment for reduced motion when the hosting renderer preserves media queries and fragments. The annual landscape and the 13-week graph intentionally cover different periods. The separately published snake uses GitHub's default calendar and activity levels. Its workflow checks the actual SVG colors for the grid, body and collection bar before replacing either file.
- **Inventory** comes from paginated public owned repositories checked against public_repos. Stars sum stargazers_count across that inventory. Forks received sum forks_count on non-forks. Forks owned count repositories marked fork. A single public inventory also supplies default branches and the expandable repository list. Archived projects stay in scope and are marked in the list. Repositories already linked in the curated row are omitted from that list. Keep the repositories markers inside the project details. The Shields star badge uses OWNER and may cache results. Komarev counts external image requests and is independent of GitHub analytics.
- **Languages** exclude forks and the profile. Each classified repository gets one vote for its primary language. The donut sums [GitHub language bytes](https://docs.github.com/en/rest/repos/repos#list-repository-languages) across default branches, including code by collaborators. These measures describe repositories. They cannot measure personal proficiency or the contents of individual commits. Up to four languages at or above 1% are named. The rest form Other. Percentages round independently.
- **Activity** combines paginated public events with recent public repository, PR, issue and review contributions from GraphQL. Merges supersede openings. Each project can supply one authored default-branch push. Creation links cover same-day pushes. Profile automation is excluded. Up to eight events appear newest first, preferring two per project before filling spare slots. Empty results preserve the list. Keep the activity markers unique and ordered.

## Automation and recovery

Both workflows run every two hours UTC at minute 17 for the profile and minute 37 for the snake. They accept manual dispatch from main. Pushes to main run only the corresponding workflow for changes to its workflow file or listed generator sources. Generated files and README changes do not trigger a run. Contributions elsewhere appear after the next scheduled refresh and GitHub's indexing delay.

The profile job tests, fetches, validates and replaces changed files atomically. The snake renders in a separate read-only job. Its writer validates both SVGs and updates only those two filenames on output. The old GIF and legacy profile directories are retained and no longer refreshed.

The built-in GitHub token suffices for the intended public mode. GH_TOKEN in the profile job is the CLI environment variable for that built-in token. No personal secret is needed. The publishing jobs require contents write access and normal branch rules still apply.

For a failure, inspect the first failing step. Check CLI authentication, API limits, calendar completeness and activity markers. Wait for rate-limit reset or retry after GitHub finishes updating contributions. The collector retries temporary failures up to twice. For a rejected push, rerun against the latest branch or use the repository's required review process. Never force a generated update. If the snake renderer changes its dimensions or SVG vocabulary, review its pinned source and validator together before accepting the change.

## Selected Projects

Maintain the six bold Markdown links and descriptions by hand above the project details. Keep demos and team credits inside the details. The refresh excludes linked owned projects from the public inventory and edits only the two marked regions. A new public repository appears in the appropriate automatic list after GitHub indexes it and a refresh succeeds.
