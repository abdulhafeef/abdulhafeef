"""Read public GitHub aggregates. Never store authenticated responses."""

import json
import re
import subprocess
import time
from collections import Counter
from datetime import UTC, date, datetime, timedelta

USER = "abdulhafeef"
DAY = timedelta(days=1)


def api(path, *args):
    for delay in (0, 2, 6):
        time.sleep(delay)
        try:
            result = subprocess.run(
                ["gh", "api", path, *args], capture_output=True, timeout=35, check=False
            )
        except subprocess.TimeoutExpired:
            continue
        if result.returncode:
            if re.search(
                rb"HTTP (401|403|429)|rate limit", result.stderr, re.IGNORECASE
            ):
                raise RuntimeError(
                    "GitHub denied access or rate limited the request. Retry later."
                )
            continue
        data = json.loads(result.stdout)
        if isinstance(data, dict) and data.get("errors"):
            raise ValueError("Incomplete GraphQL response")
        return data
    raise RuntimeError("GitHub unavailable. Check gh auth status and network.")


def pages(path):
    for page in range(1, 1001):
        rows = api(f"{path}{'&' if '?' in path else '?'}per_page=100&page={page}")
        if not isinstance(rows, list):
            raise TypeError("Expected a GitHub page")
        yield from rows
        if len(rows) < 100:
            return
    raise ValueError("Pagination incomplete")


def number(value):
    if type(value) is not int or value < 0:
        raise ValueError("Invalid count")
    return value


def windows(start, end):
    while start <= end:
        last = min(end, date(start.year, 12, 31), start + 364 * DAY)
        yield start, last
        start = last + DAY


def calendar(start, end, *, include_levels=False):
    query = """query($from:DateTime!, $to:DateTime!){
      user(login:"abdulhafeef"){contributionsCollection(from:$from,to:$to){
        totalCommitContributions totalPullRequestContributions totalIssueContributions
        totalPullRequestReviewContributions totalRepositoriesWithContributedCommits
        restrictedContributionsCount
        commitContributionsByRepository(maxRepositories:100){repository{isPrivate}}
        contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}
      }}}"""
    if include_levels:
        query = query.replace(
            "date contributionCount", "date contributionCount contributionLevel"
        )
    result = api(
        "graphql",
        "-f",
        "query=" + query,
        "-f",
        f"from={start}T00:00:00Z",
        "-f",
        f"to={end}T23:59:59Z",
    )
    collection = result["data"]["user"]["contributionsCollection"]
    days, counts = normalize(collection, start, end)
    if not include_levels:
        return days, counts
    levels = {
        day: record["contributionLevel"]
        for week in collection["contributionCalendar"]["weeks"]
        for record in week["contributionDays"]
        if (day := date.fromisoformat(record["date"])) in days
    }
    return days, levels


def normalize(c, start, end):
    grid = c["contributionCalendar"]
    days = [
        (day, number(d["contributionCount"]))
        for w in grid["weeks"]
        for d in w["contributionDays"]
        if (day := date.fromisoformat(d["date"])) <= end
    ]
    expected = [start + i * DAY for i in range((end - start).days + 1)]
    if [d for d, _ in days] != expected or sum(n for _, n in days) != number(
        grid["totalContributions"]
    ):
        raise ValueError("Incomplete calendar or mismatched total")
    counts = [
        number(c["total" + k + "Contributions"])
        for k in ("Commit", "PullRequest", "Issue", "PullRequestReview")
    ]
    repos = number(c["totalRepositoriesWithContributedCommits"])
    groups = c["commitContributionsByRepository"]
    if len(groups) != repos or any(g["repository"]["isPrivate"] for g in groups):
        raise ValueError("Use a public-only reader for contribution data")
    if (
        sum(counts) + number(c["restrictedContributionsCount"])
        > grid["totalContributions"]
    ):
        raise ValueError("Inconsistent category totals")
    return dict(days), counts + [repos]


def streaks(values):
    current = best = 0
    for i, n in enumerate(values):
        if n:
            current += 1
        elif i != len(values) - 1:
            current = 0
        best = max(current, best)
    return current, best


def public_rows(expected):
    rows = list(pages(f"users/{USER}/repos?type=owner"))
    if len(rows) != expected or len({r["name"] for r in rows}) != expected:
        raise ValueError("Public inventory changed during refresh")
    for r in rows:
        if (
            r["private"] is not False
            or r.get("visibility", "public") != "public"
            or r["owner"]["login"] != USER
            or type(r["fork"]) is not bool
            or not re.fullmatch(r"[A-Za-z0-9_.-]+", r["name"])
            or r["name"] in {".", ".."}
        ):
            raise ValueError("Unexpected repository")
    return rows


def repositories(expected, rows=None):
    if rows is None:
        rows = public_rows(expected)
    languages, sizes = Counter(), Counter()
    originals = stars = forks = 0
    for r in rows:
        stars += number(r["stargazers_count"])
        if r["fork"]:
            continue
        originals += 1
        forks += number(r["forks_count"])
        if r["name"] != USER:
            if r["language"]:
                languages[r["language"]] += 1
            for lang, size in api(f"repos/{USER}/{r['name']}/languages").items():
                sizes[lang] += number(size)
    return {
        "public": expected,
        "originals": originals,
        "stars": stars,
        "forks": forks,
        "languages": languages,
        "sizes": sizes,
    }


def collect():
    today = datetime.now(UTC).date()
    user = api("users/" + USER)
    joined = date.fromisoformat(user["created_at"][:10])
    if joined > today or user["login"] != USER:
        raise ValueError("Unexpected account")
    days, categories = calendar(today - 364 * DAY, today)
    history, commits = {}, 0
    for start, end in windows(joined, today):
        part, counts = calendar(start, end)
        history.update(part)
        commits += counts[0]
    if any(history.get(d, 0) != n for d, n in days.items()):
        raise ValueError("Calendar changed during refresh")
    expected = number(user["public_repos"])
    rows = public_rows(expected)
    inventory = {
        r["name"]: {k: r[k] for k in ("fork", "default_branch", "archived", "id")}
        for r in rows
    }
    return dict(
        inventory=inventory,
        days=days,
        categories=categories,
        joined=joined,
        lifetime=sum(history.values()),
        commits=commits,
        streaks=streaks(list(history.values())),
        year=sum(n for d, n in history.items() if d.year == today.year),
        **repositories(expected, rows),
    )
