"""Build links from validated public identifiers, never from event prose."""

import re
from collections import Counter
from dataclasses import dataclass
from html import escape
from urllib.parse import quote

from collect import USER, api, pages

START = "<!--START_SECTION:activity-->"
END = "<!--END_SECTION:activity-->"


def summary(title):
    # Strip control characters, prevent mentions and escape GFM punctuation.
    clean = " ".join("".join(c for c in title if c.isprintable()).split())
    if re.search(
        r"(?i)https?://|\S+@\S+|github_pat_|gh[pousr]_|[a-z0-9_-]{36,}", clean
    ):
        return ""
    clean = re.sub(r"^(feat|fix)(\(.+?\))?: ", "", clean)
    clean = clean[:60].rsplit(" ", 1)[0] + "…" if len(clean) > 60 else clean
    return re.sub(r"([\\`*_{}\[\]()#+.!|~@:-])", r"\\\1", escape(clean))


def replace(text, lines):
    if (
        text.count(START) != 1
        or text.count(END) != 1
        or text.index(START) >= text.index(END)
    ):
        raise ValueError("Invalid activity markers")
    if not lines:
        return text
    return (
        text.split(START)[0]
        + START
        + "\n"
        + "".join(f"{i}. {line}\n" for i, line in enumerate(lines, 1))
        + END
        + text.split(END)[1]
    )


REPO = re.compile(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+")
LIMIT = 8
GENERATED = re.compile(
    r"^(?:Refresh contribution (?:charts and recent activity|snake)|"
    r"Generate profile summary cards|Deploy to GitHub pages|"
    r"chore: update 3d contribution graph|Merge (?:pull request|branch)\b)",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Item:
    when: str
    repo: str
    path: str
    verb: str
    label: str
    title: str = ""

    def line(self):
        name = self.repo.split("/")[1].replace("_", r"\_")
        link = (
            "https://github.com/" + self.repo + ("/" + self.path if self.path else "")
        )
        description = summary(self.title)
        return f"{self.verb} [{(name + ' ' + self.label).strip()}]({link})" + (
            " · " + description if description else ""
        )


def contributions():
    """Supplement the short public event feed, including PRs merged by teammates."""
    query = """query($login:String!){user(login:$login){contributionsCollection{
      repositoryContributions(first:20){nodes{occurredAt repository{...Repo}}}
      pullRequestContributions(first:20){nodes{pullRequest{createdAt mergedAt number title repository{...Repo}}}}
      issueContributions(first:20){nodes{issue{createdAt number title repository{...Repo}}}}
      pullRequestReviewContributions(first:20){nodes{pullRequestReview{
        submittedAt databaseId state pullRequest{number title repository{...Repo}}
      }}}
    }}} fragment Repo on Repository {nameWithOwner visibility isFork}"""
    result = api("graphql", "-f", "query=" + query, "-f", "login=" + USER)
    c = result["data"]["user"]["contributionsCollection"]
    for key, kind in [
        ("repository", "CreateEvent"),
        ("pullRequest", "PullRequestEvent"),
        ("issue", "IssuesEvent"),
        ("pullRequestReview", "PullRequestReviewEvent"),
    ]:
        for node in c[key + "Contributions"]["nodes"]:
            obj = node[key]
            if not obj:
                continue
            subject = obj["pullRequest"] if key == "pullRequestReview" else obj
            repo = obj if key == "repository" else subject["repository"]
            if repo["visibility"] != "PUBLIC":
                continue
            if key == "repository":
                when = node["occurredAt"]
                payload = {"ref_type": "repository", "fork": repo["isFork"]}
            else:
                when = obj.get("mergedAt") or obj.get("submittedAt") or obj["createdAt"]
                payload = {
                    "action": "merged" if obj.get("mergedAt") else "opened",
                    "issue" if key == "issue" else "pull_request": subject,
                }
                if key == "pullRequestReview":
                    payload.update(
                        action="submitted",
                        review={"id": obj["databaseId"], "state": obj["state"]},
                    )
            yield {
                "public": True,
                "repo": {"name": repo["nameWithOwner"]},
                "payload": payload,
                "created_at": when,
                "type": kind,
            }


def push_item(repo, when, p, default_branch):
    sha = p.get("head", "")
    if (
        not re.fullmatch("[0-9a-f]{40}", sha)
        or p.get("ref") != "refs/heads/" + default_branch
    ):
        return None
    commit = api(f"repos/{repo}/commits/{sha}")
    author = commit.get("author") or {}
    title = commit["commit"]["message"].split("\n")[0]
    if (
        author.get("login") != USER
        or author.get("type") == "Bot"
        or GENERATED.match(title)
    ):
        return None
    return Item(when, repo, "commit/" + sha, "Updated", "", title)


def event_item(repo, when, kind, p):
    action = p.get("action")
    if kind == "CreateEvent" and p.get("ref_type") == "repository":
        return Item(
            when, repo, "", "Forked" if p.get("fork") else "Created", "repository"
        )
    if kind == "ReleaseEvent" and action == "published":
        release = p.get("release") or {}
        tag = release.get("tag_name")
        if tag and not release.get("draft") and tag not in {".", ".."} and summary(tag):
            return Item(
                when,
                repo,
                "releases/tag/" + quote(tag, safe=""),
                "Released",
                summary(tag),
            )
    if kind not in ("PullRequestEvent", "IssuesEvent", "PullRequestReviewEvent"):
        return None
    pr = kind != "IssuesEvent"
    obj = p.get("pull_request" if pr else "issue") or {}
    n = p.get("number") or obj.get("number")
    if not str(n).isdigit():
        return None
    title = obj.get("title", "")
    if kind == "PullRequestReviewEvent":
        review = p.get("review") or {}
        rid = review.get("id")
        if (
            action != "submitted"
            or not str(rid).isdigit()
            or str(review.get("state")).upper()
            not in {"APPROVED", "CHANGES_REQUESTED", "COMMENTED"}
        ):
            return None
        return Item(
            when,
            repo,
            f"pull/{n}#pullrequestreview-{rid}",
            "Reviewed",
            f"PR #{n}",
            title,
        )
    merged = pr and (action == "merged" or obj.get("merged"))
    if action != "opened" and not merged:
        return None
    return Item(
        when,
        repo,
        ("pull/" if pr else "issues/") + str(n),
        "Merged" if merged else "Opened",
        ("PR" if pr else "issue") + f" #{n}",
        title,
    )


def activity(events, inventory=None):
    # The events API can return pushes out of sequence. Sort before grouping.
    items = {}
    pushed = set()
    seen_heads = set()
    external = {}
    for event in sorted(events, key=lambda e: e.get("created_at", ""), reverse=True):
        if (
            event.get("public") is not True
            or (event.get("actor") or {}).get("type") == "Bot"
        ):
            continue
        kind = event["type"]
        if kind not in {
            "PushEvent",
            "CreateEvent",
            "ReleaseEvent",
            "PullRequestEvent",
            "IssuesEvent",
            "PullRequestReviewEvent",
        }:
            continue
        repo = event["repo"]["name"]
        if (
            not REPO.fullmatch(repo)
            or repo.split("/")[1] in {".", ".."}
            or repo == f"{USER}/{USER}"
        ):
            continue
        when = event.get("created_at", "")
        p = event["payload"]
        info = None
        if inventory is not None:
            owner, name = repo.split("/")
            if owner == USER:
                info = inventory.get(name)
                if not info or event["repo"].get("id", info["id"]) != info["id"]:
                    continue
            else:
                if repo not in external:
                    external[repo] = api(f"repos/{repo}")
                info = external[repo]
                if (
                    info["private"]
                    or info["visibility"] != "public"
                    or info["full_name"] != repo
                ):
                    continue
        if kind == "PushEvent":
            if repo in pushed or p.get("head") in seen_heads or len(pushed) >= LIMIT:
                continue
            info = info or api(f"repos/{repo}")
            if info.get("private"):
                continue
            item = push_item(repo, when, p, info["default_branch"])
            if item:
                pushed.add(repo)
                seen_heads.add(p["head"])
        else:
            item = event_item(repo, when, kind, p)
        if not item:
            continue
        key = (repo, item.path)
        old = items.get(key)
        if (
            not old
            or (item.verb == "Merged" and old.verb != "Merged")
            or (old.verb == item.verb and not old.title and item.title)
        ):
            items[key] = item

    candidates = []
    for item in sorted(items.values(), key=lambda obj: obj.when, reverse=True):
        # Represent launch-day pushes with the repository creation link.
        created = items.get((item.repo, ""))
        if created and item.verb == "Updated" and created.when[:10] == item.when[:10]:
            continue
        candidates.append(item)

    # Give different projects room, then fill any spare slots in time order.
    counts = Counter()
    selected = []
    overflow = []
    for item in candidates:
        counts[item.repo] += 1
        (selected if counts[item.repo] <= 2 else overflow).append(item)
    visible = (selected + overflow)[:LIMIT]
    return [
        item.line() for item in sorted(visible, key=lambda obj: obj.when, reverse=True)
    ]


def recent(inventory):
    events = list(pages(f"users/{USER}/events/public"))
    return activity([*contributions(), *events], inventory)
