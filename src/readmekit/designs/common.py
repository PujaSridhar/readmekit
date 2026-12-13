"""Pieces shared by the designs."""
import textwrap
from datetime import date

W = 840  # GitHub's README column is about 830px wide on desktop


def days_since(iso, today):
    if not iso:
        return None
    return (date.fromisoformat(today) - date.fromisoformat(iso[:10])).days


def proc_state(project, snap):
    """R running (pushed in the last 2 weeks), S sleeping (last 4 months), I idle."""
    repo = (project.get("repo") or "").split("/")[-1].lower()
    info = snap.get("repos", {}).get(repo, {})
    age = days_since(info.get("pushed_at"), snap["generated"])
    if age is None:
        return "S"
    if age <= 14:
        return "R"
    if age <= 120:
        return "S"
    return "I"


def wrap(s, width, lines=2):
    out = textwrap.wrap(str(s), width) or [""]
    if len(out) > lines:
        out = out[:lines]
        out[-1] = out[-1][: max(0, width - 1)].rstrip() + "…"
    return out


def pct(x):
    return f"{x * 100:.0f}%"


def merge_rate(snap):
    if not snap["prs_total"]:
        return None
    return snap["prs_merged"] / snap["prs_total"]


def pid_for(i, name):
    return 1000 + (sum(map(ord, name)) * 7 + i * 131) % 8000


def project_links(profile, sep=" · "):
    items = []
    for proj in profile.get("projects", []):
        if proj.get("repo"):
            items.append(f'<a href="https://github.com/{proj["repo"]}">{proj["name"]}</a>')
    return sep.join(items)


def contact_links(profile, sep=" · "):
    return sep.join(f'<a href="{l["url"]}">{l["label"]}</a>' for l in profile.get("links", []))
