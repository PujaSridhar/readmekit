"""Read a GitHub user's public numbers into one plain snapshot dict.

Uses one GraphQL query with whatever token it is given; inside a workflow the
built-in GITHUB_TOKEN is enough. Only public data is read. No third-party
services are called.

Snapshot shape (also what --snapshot files hold):
{
  "login": str, "generated": "YYYY-MM-DD", "since": "YYYY",
  "repos_total": int, "stars": int,
  "commits_year": int, "commits_30d": int,
  "prs_total": int, "prs_merged": int,
  "weeks": [{"start": "YYYY-MM-DD", "count": int}, ...],   # oldest first
  "languages": [{"name": str, "share": float}, ...],       # shares sum to 1
  "repos": {"<name lowercased>": {"pushed_at": iso, "stars": int}}
}
"""
import json
import urllib.request
from datetime import date, datetime, timedelta, timezone

GRAPHQL = "https://api.github.com/graphql"

QUERY = """
query($login: String!, $yearFrom: DateTime!, $weeksFrom: DateTime!, $to: DateTime!) {
  user(login: $login) {
    login
    createdAt
    repositories(ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC, first: 100,
                 orderBy: {field: PUSHED_AT, direction: DESC}) {
      totalCount
      nodes {
        name
        pushedAt
        isArchived
        stargazerCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name } }
        }
      }
    }
    year: contributionsCollection(from: $yearFrom, to: $to) { totalCommitContributions }
    recent: contributionsCollection(from: $weeksFrom, to: $to) {
      contributionCalendar { weeks { firstDay contributionDays { date contributionCount } } }
    }
    prs: pullRequests { totalCount }
    merged: pullRequests(states: MERGED) { totalCount }
  }
}
"""


def _post(token, payload):
    req = urllib.request.Request(GRAPHQL, data=json.dumps(payload).encode(), method="POST")
    req.add_header("Authorization", f"bearer {token}")
    req.add_header("Content-Type", "application/json")
    req.add_header("User-Agent", "readmekit")
    with urllib.request.urlopen(req, timeout=30) as resp:
        body = json.load(resp)
    if body.get("errors"):
        raise SystemExit("GitHub API error: " + "; ".join(e.get("message", "?") for e in body["errors"]))
    return body["data"]


def fetch(login, token, today=None, weeks=26, exclude_languages=(), exclude_repos=()):
    today = today or datetime.now(timezone.utc)
    if not isinstance(today, datetime):
        today = datetime(today.year, today.month, today.day, tzinfo=timezone.utc)
    year_from = datetime(today.year, 1, 1, tzinfo=timezone.utc)
    weeks_from = today - timedelta(weeks=weeks)
    variables = {
        "login": login,
        "yearFrom": year_from.isoformat(),
        "weeksFrom": weeks_from.isoformat(),
        "to": today.isoformat(),
    }
    data = _post(token, {"query": QUERY, "variables": variables})
    if not data.get("user"):
        raise SystemExit(f"no GitHub user named {login!r}")
    return snapshot_from_graphql(data["user"], today.date(), exclude_languages, exclude_repos)


def snapshot_from_graphql(user, today, exclude_languages=(), exclude_repos=()):
    """Turn the raw GraphQL `user` object into a snapshot. Pure, so it is testable."""
    skip_repo = {r.lower() for r in exclude_repos} | {user["login"].lower()}
    skip_lang = {l.lower() for l in exclude_languages}
    repos = {}
    lang_bytes = {}
    stars = 0
    for node in user["repositories"]["nodes"]:
        name = node["name"]
        repos[name.lower()] = {"pushed_at": node["pushedAt"], "stars": node["stargazerCount"]}
        if name.lower() in skip_repo or node.get("isArchived"):
            continue
        stars += node["stargazerCount"]
        for edge in node["languages"]["edges"]:
            lang = edge["node"]["name"]
            if lang.lower() in skip_lang:
                continue
            lang_bytes[lang] = lang_bytes.get(lang, 0) + edge["size"]

    days = []
    for wk in user["recent"]["contributionCalendar"]["weeks"]:
        for d in wk["contributionDays"]:
            days.append((d["date"], d["contributionCount"]))
    days.sort()
    weeks, cur = [], None
    for d, n in days:
        start = _week_start(date.fromisoformat(d))
        if cur is None or cur["start"] != start.isoformat():
            cur = {"start": start.isoformat(), "count": 0}
            weeks.append(cur)
        cur["count"] += n
    cutoff = (today - timedelta(days=30)).isoformat()
    commits_30d = sum(n for d, n in days if d > cutoff)

    return {
        "login": user["login"],
        "generated": today.isoformat(),
        "since": user["createdAt"][:4],
        "repos_total": user["repositories"]["totalCount"],
        "stars": stars,
        "commits_year": user["year"]["totalCommitContributions"],
        "commits_30d": commits_30d,
        "prs_total": user["prs"]["totalCount"],
        "prs_merged": user["merged"]["totalCount"],
        "weeks": weeks,
        "languages": shares(lang_bytes),
        "repos": repos,
    }


def _week_start(d):
    return d - timedelta(days=(d.weekday() + 1) % 7)  # weeks start on Sunday, like GitHub


def shares(counts, top=6):
    total = sum(counts.values()) or 1
    ordered = sorted(counts.items(), key=lambda kv: -kv[1])
    out = [{"name": k, "share": v / total} for k, v in ordered[:top]]
    rest = sum(v for _, v in ordered[top:])
    if rest:
        out.append({"name": "other", "share": rest / total})
    return out


def apply_filters(snap, exclude_languages=(), top=6):
    """Drop languages after the fact (for snapshots read from a file)."""
    skip = {l.lower() for l in exclude_languages}
    kept = {l["name"]: l["share"] for l in snap["languages"] if l["name"].lower() not in skip}
    snap = dict(snap)
    snap["languages"] = shares(kept, top)
    return snap


def fetch_commits(login, token, pages=4):
    """The user's latest commits through the commit search API.

    Search is used, not GraphQL, because it is the one place GitHub keeps the
    author's own UTC offset, which the commit clock needs.
    """
    out = []
    for page in range(1, pages + 1):
        url = (f"https://api.github.com/search/commits?q=author:{login}"
               f"&sort=author-date&order=desc&per_page=100&page={page}")
        req = urllib.request.Request(url)
        req.add_header("Authorization", f"bearer {token}")
        req.add_header("Accept", "application/vnd.github+json")
        req.add_header("User-Agent", "readmekit")
        with urllib.request.urlopen(req, timeout=30) as resp:
            items = json.load(resp).get("items", [])
        out += [{"date": it["commit"]["author"]["date"],
                 "repo": it["repository"]["name"],
                 "private": bool(it["repository"].get("private", True)),
                 "message": it["commit"]["message"].splitlines()[0].strip()} for it in items]
        if len(items) < 100:
            break
    return out


def parse_date(iso):
    return datetime.fromisoformat(iso.replace("Z", "+00:00"))


def commit_clock(commits, buckets=8):
    """Count commits by the hour of day on the author's own clock, in 24/buckets-hour slots."""
    size = 24 // buckets
    counts = [0] * buckets
    for c in commits:
        hour = datetime.fromisoformat(c["date"].replace("Z", "+00:00")).hour
        counts[hour // size] += 1
    return {"slot_hours": size, "counts": counts, "sample": len(commits)}


def recent_log(commits, repos=None, n=6, per_repo=None):
    """Latest commit headlines, skipping merges, optionally only from `repos`,
    and at most `per_repo` from any one repo, so a busy week on one project
    doesn't fill the whole log."""
    seen = {}
    allow = {r.lower() for r in repos} if repos else None
    out = []
    newest_first = sorted(commits, key=lambda c: datetime.fromisoformat(c["date"].replace("Z", "+00:00")), reverse=True)
    for c in newest_first:
        if c["message"].lower().startswith("merge "):
            continue
        if allow is not None and c["repo"].lower() not in allow:
            continue
        if per_repo and seen.get(c["repo"], 0) >= per_repo:
            continue
        seen[c["repo"]] = seen.get(c["repo"], 0) + 1
        out.append({"date": c["date"][:10], "repo": c["repo"], "message": c["message"]})
        if len(out) == n:
            break
    return out
