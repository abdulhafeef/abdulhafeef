"""Build links from validated public identifiers, never from event prose."""

import re
from html import escape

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


def activity(events):
    items = {}
    pushed = set()
    titles = {}
    for event in events:
        repo = event["repo"]["name"]
        if (
            not event.get("public")
            or repo == USER + "/" + USER
            or not re.fullmatch(r"[\w.-]+/[\w.-]+", repo, re.ASCII)
        ):
            continue
        p, kind = event["payload"], event["type"]
        action = p.get("action")
        if kind in ("PullRequestEvent", "IssuesEvent"):
            pr = kind == "PullRequestEvent"
            obj = p.get("pull_request" if pr else "issue", {})
            n = p.get("number") or obj.get("number")
            merged = pr and (action == "merged" or obj.get("merged"))
            if not str(n).isdigit() or not (merged or action == "opened"):
                continue
            path = ("pull" if pr else "issues") + "/" + str(n)
            titles[(repo, path)] = obj.get("title")
            verb = "Merged" if merged else "Opened"
            label = ("PR" if pr else "issue") + f" #{n}"
        elif kind == "CreateEvent" and p.get("ref_type") == "repository":
            path, verb, label = "", "Created", "repository"
        elif kind == "ReleaseEvent" and action == "published":
            tag = p["release"]["tag_name"]
            if not re.fullmatch(r"[\w.-]+", tag):
                continue
            path, verb, label = "releases/tag/" + tag, "Released", tag
        elif (
            kind == "PushEvent"
            and repo not in pushed
            and len(pushed) < 1
            and len(items) < 5
        ):
            sha = p.get("head", "")
            if not re.fullmatch("[a-f0-9]{40}", sha) or p.get("ref") not in (
                "refs/heads/main",
                "refs/heads/master",
            ):
                continue
            pushed.add(repo)
            path = "commit/" + sha
            commit = api(f"repos/{repo}/commits/{sha}")
            title = commit["commit"]["message"].split("\n")[0]
            if (commit.get("author") or {}).get("login") != USER or re.search(
                r"^(merge|chore|docs|update readme)|\[skip ci\]|generated",
                title,
                re.IGNORECASE,
            ):
                continue
            titles[(repo, path)] = title
            verb, label = "Updated", ""
        else:
            continue
        link = f"https://github.com/{repo}" + ("/" + path if path else "")
        if link not in items or verb == "Merged":
            items[link] = (verb, repo, path, label)
    lines = []
    for link, (verb, repo, path, label) in list(items.items())[:5]:
        title = titles.get((repo, path))
        if path.startswith(("pull/", "issues/")) and not title:
            title = api(f"repos/{repo}/issues/{path.split('/')[-1]}")["title"]
        project = repo.split("/")[-1].replace("_", r"\_")
        name = (project + " " + label).strip()
        description = summary(title or "")
        lines.append(
            f"{verb} [{name}]({link})" + (" · " + description if description else "")
        )
    return lines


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


def recent():
    return activity(pages(f"users/{USER}/events/public"))
