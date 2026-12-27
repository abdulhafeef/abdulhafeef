# Maintaining the profile

Edit the introduction, badges and Projects and Open source directly in README.md. Keep the visible Zephyr Zhong credit and ATTRIBUTION.md. The [original template terms](https://github.com/zyh3699/awesome-github-readme-profile/blob/HEAD/LICENSE) cover personal modifications and attribution. The full-width 3:1 banner uses `assets/header-light.png` for light mode and `assets/header.png` for dark mode. When replacing either, review the image and update the matching `LIGHT_HEADER_SHA256` or `HEADER_SHA256` in `scripts/refresh.py`. The README is the source template. Keep both heading anchors, picture sources and image alt text outside the automated sections. Keep the Neovim footer in `assets/footer/` below the activity end marker and above the credit. Its compact and full layouts each have animated and still versions for both themes. Change LINES in scripts/typing_svg.py and rebuild after editing. Each line receives a fixed starting position from its final length. The current four-line loop lasts 28.548 seconds. Each 12-unit cursor cell stretches to 18 units in transit. Text and the inverted character layer share a discrete clipping mask. Only the idle block blinks.

## Local checks

Use Python 3.11 or later, Node.js 22 or later and GitHub CLI. The snake renderer and its tests download the pinned Platane/Snk bundle on first use. Subsequent runs check its SHA-256 digest in `~/.cache/profile-snk/` and can run offline. The refresh requires network access. Use a public-data reader for this profile. A credential with private access can produce different figures. Never save API responses or credentials in the repository.

```sh
python3 -B scripts/typing_svg.py
python3 -B -m unittest discover -s tests
gh auth status
python3 -B scripts/refresh.py
git diff --check
git status --short
```

With Ruff and actionlint installed, run `ruff format --check scripts tests`, `ruff check scripts tests` and `actionlint`. Tests exercise the snake validator, compare the workflow asset list with the renderer and check for stale files.

To preview using an optional temporary installation of markdown-it-py, run the following from the repository root. Open http://127.0.0.1:8080/ and stop the server with Ctrl+C. The preview downloads GitHub-style CSS. External badges load from their original hosts. The preview builds the four snake variants locally using a fresh public calendar. Run the profile refresh first to update the other charts.

```sh
preview=$(mktemp -d)
uv venv "$preview/env"
uv pip install --python "$preview/env/bin/python" markdown-it-py
mkdir "$preview/site"
cp -R assets "$preview/site/"
python3 -B scripts/snake.py collect | python3 -B scripts/snake.py render "$preview/site/output"
curl -fsSL https://raw.githubusercontent.com/sindresorhus/github-markdown-css/main/github-markdown.css -o "$preview/site/github.css"
"$preview/env/bin/python" - <<'PY' > "$preview/site/index.html"
from markdown_it import MarkdownIt
print('<meta charset="utf-8"><meta name="viewport" content="width=device-width"><link rel="stylesheet" href="github.css"><article class="markdown-body" style="max-width:850px;margin:auto;padding:16px">')
md = open('README.md').read().replace('https://raw.githubusercontent.com/abdulhafeef/abdulhafeef/output/', 'output/')
print(MarkdownIt('commonmark', {'html': True}).render(md))
print('</article>')
PY
python3 -m http.server 8080 --bind 127.0.0.1 --directory "$preview/site"
```

## What the numbers mean

- **Calendar** uses [GitHub GraphQL](https://docs.github.com/en/graphql/reference/objects#contributionscollection) for abdulhafeef across GitHub. The rolling period includes today UTC and the preceding 364 dates. It can differ from GitHub's default year or twelve calendar months. Daily counts must match contributionCalendar.totalContributions. GitHub may include anonymized restricted activity and categories beyond the four primary figures.
- **Commits, PRs, issues and reviews** use totalCommitContributions, totalPullRequestContributions, totalIssueContributions and totalPullRequestReviewContributions directly. They reflect the reader's visibility and [GitHub contribution rules](https://docs.github.com/en/account-and-profile/reference/profile-contributions-reference). They include qualifying work outside owned repositories. PRs count openings. Repos on the radar uses totalRepositoriesWithContributedCommits. Radar radii use log(1 + count) divided by log(1 + max(1, largest count)). A zero stays at the centre. No restricted counts are allocated to categories.
- **Lifetime** starts on the account creation date. Inclusive windows end at December 31, day 365 or today, whichever comes first. The next window begins the next day, including a separate final day in full leap years. Trailing dates after the requested end are ignored. Every date in the window must occur exactly once per query and the overlap with the rolling calendar must agree. Missing results, private commit groups or more than 100 commit repositories in a window stop publication. Year-to-date starts January 1 UTC. Active days have a positive count. Streaks use full history. An empty today leaves yesterday's streak open.
- **Weekly activity** uses the most recent 13 Sunday-start calendar weeks, including the unfinished week. Buckets and labels use the same UTC dates as the landscape. Partial weeks count only the supplied dates. A monotone cubic curve uses the harmonic mean of adjacent slopes, with zero slope at interior extrema and one-sided slopes at the endpoints. The vertical axis starts at zero.
- **Terrain** uses one fixed tile per date. Sunday is row zero. Week and weekday project onto screen vectors (16.4, 4.56) and (−11.8, 10). Each tile has a 10-unit base. Positive counts add 78 × √(count / annual peak) units, rounded to the nearest whole unit with a minimum increment of one. Only the column fills animate. The 12-second spectrum and highlight travel left to right. Colour is decorative. The contour lines, lids and shaded faces stay in place.
- **Responsive graphics** use one validated UTC snapshot. `scripts/render.py` combines the borderless stats in `calendar_art.py` (the `overview` files), account history, and headings and charts from `spectrum.py`. Both themes have mobile layouts through 960px except the headings. The weekly stroke and masked area share ten animated colour stops. The contour lines use the same 12-second loop. Keep reduced-motion sources first, with `animate=False` assets for weekly, landscape and snake, and the typing strip’s `#still` fragment.
- **Calendar snake** uses the same rolling 365-day GraphQL query on its own schedule. Changes between runs may appear in one graphic first. Dark inactive cells vary by week. Light inactive cells use #E9EEF3 and active cells mix 40%, 60%, 80% or 100% rainbow pigment with white. Active dates span the spectrum by chronological rank, with intensity set by GitHub’s contributionLevel. The snake job passes both counts and levels for each date. The pinned [Platane/Snk solver](https://github.com/Platane/snk/tree/d8f6715049803e982ee5ff501b6b9b7d5deeb09b/packages/solver) uses four equal count bands up to the annual peak for pathfinding. Its four segments share a rounded path timed by distance at 145 SVG units per second. First contact removes the active overlay until the next cycle starts, with continuous movement through home. The progress bar follows collection order and each segment represents that day's share of the total. With no activity the calendar stays still.
- **Inventory** comes from paginated public owned repositories checked against public_repos. Stars sum stargazers_count across that inventory. Forks received sum forks_count on non-forks. Forks owned count repositories marked fork. A single public inventory also supplies default branches and the expandable repository list. Archived projects stay in scope and are marked in the list. Repositories already linked in the curated rows are omitted from that list. Keep the repositories markers inside the project details. The Shields star badge uses OWNER and may cache results. Komarev counts external image requests and is independent of GitHub analytics.
- **Languages** exclude forks and the profile. Each classified repository gets one vote for its primary language. The donut sums [GitHub language bytes](https://docs.github.com/en/rest/repos/repos#list-repository-languages) across default branches, including code by collaborators. These measures describe repositories. They cannot measure personal proficiency or the contents of individual commits. Up to four languages at or above 1% are named. The rest form Other. Percentages round independently.
- **Activity** combines paginated public events with recent public repository, PR, issue and review contributions from GraphQL. Merges supersede openings. Each project can supply one authored default-branch push. Creation links cover same-day pushes. Profile automation is excluded. Up to eight events appear newest first, preferring two per project before filling spare slots. Empty results preserve the list. Keep the activity markers unique and ordered.

## Automation and recovery

Both workflows run every two hours UTC at minute 17 for the profile and minute 37 for the snake. They accept manual dispatch from main. Pushes to main run only the corresponding workflow for changes to its workflow file or listed generator sources. Generated files and README changes do not trigger a run. Contributions elsewhere appear after the next scheduled refresh and GitHub's indexing delay.

The profile job tests, fetches and validates the complete update before replacing individual changed files atomically. It stages only README.md and the 28 generated SVGs under assets/generated. Keep the workflow path list and staging pattern in sync with the generator. The snake's read-only job runs tests and passes only validated daily counts and contribution levels keyed by date through a job output. The writer checks out the same source revision and the output branch in separate directories. `scripts/snake.py` validates every tile and the collection order before writing and compares the four files on disk with the generated SVGs before staging. Only `github-contribution-grid-snake{,-dark}{,-static}.svg` on `output` is eligible. The old GIF and legacy profile directories are retained and no longer refreshed.

The built-in GitHub token suffices for the intended public mode. GH_TOKEN in each collection step is the CLI environment variable for that built-in token. No personal secret is needed. The publishing jobs require contents write access and normal branch rules still apply.

For a failure, inspect the first failing step. Check CLI authentication, API limits, calendar completeness and activity markers. Wait for rate-limit reset or retry after GitHub finishes updating contributions. The collector retries temporary failures up to twice. For a rejected push, rerun against the latest branch or use the repository's required review process. Never force a generated update. If the snake renderer changes its dimensions or SVG vocabulary, review snk.py, calendar_art.py and the snake validator together before accepting the change.

## Projects and Open source

Keep the three Projects and two Open source cards in native links around individual pictures. The artwork lives in `assets/projects/`. Fit variants scale the same viewBox for narrower desktop columns. Compact variants serve phones. Keep demos and team credits inside the details. The refresh excludes linked owned projects from the public inventory and edits only the two marked regions. A new public repository appears in the appropriate automatic list after GitHub indexes it and a refresh succeeds.
