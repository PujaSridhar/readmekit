"""readmekit: render a GitHub profile README's panels as self-made SVGs.

    python -m readmekit --config profile.toml --out assets/readmekit
    python -m readmekit --config profile.toml --snapshot data.json --out preview/

Writes <panel>-light.svg and <panel>-dark.svg for every panel of the chosen
design, plus snapshot.json with the numbers it used. With --readme it also
rewrites the block between <!-- readmekit:start --> and <!-- readmekit:end -->.
"""
import argparse
import json
import os
import re
import sys
import tomllib

from . import data
from .designs import DESIGNS
from .themes import palette

START, END = "<!-- readmekit:start -->", "<!-- readmekit:end -->"


def load_config(path):
    with open(path, "rb") as fh:
        cfg = tomllib.load(fh)
    if "profile" not in cfg:
        raise SystemExit(f"{path}: missing a [profile] table")
    prof = cfg["profile"]
    for key in ("name", "login", "role", "location", "now"):
        if not prof.get(key):
            raise SystemExit(f"{path}: [profile] needs `{key}`")
    for i, proj in enumerate(prof.get("projects", [])):
        for key in ("name", "blurb"):
            if not proj.get(key):
                raise SystemExit(f"{path}: project {i + 1} needs `{key}`")
    return cfg


def render_all(cfg, snap, out_dir, design=None, theme=None):
    design = design or cfg.get("design", "session")
    theme = theme or cfg.get("theme", "sepia")
    if design not in DESIGNS:
        raise SystemExit(f"unknown design {design!r}; pick one of {', '.join(DESIGNS)}")
    os.makedirs(out_dir, exist_ok=True)
    written = []
    for mode in ("light", "dark"):
        pal = palette(theme, mode)
        for name, fn in DESIGNS[design].PANELS.items():
            svg = fn(cfg["profile"], snap, pal)
            path = os.path.join(out_dir, f"{name}-{mode}.svg")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(svg)
            written.append(path)
        for name, svg in getattr(DESIGNS[design], "extras", lambda *a: {})(cfg["profile"], snap, pal).items():
            path = os.path.join(out_dir, f"{name}-{mode}.svg")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(svg)
            written.append(path)
    with open(os.path.join(out_dir, "snapshot.json"), "w", encoding="utf-8") as fh:
        json.dump(snap, fh, indent=1, sort_keys=True)
    return design, written


def picture(src_dir, panel, alt, link=None, full=True):
    """A <picture> that follows the reader's GitHub theme. full=False keeps the image's own size."""
    full = ' width="100%"' if full else ""
    tag = (
        "<picture>"
        f'<source media="(prefers-color-scheme: dark)" srcset="{src_dir}/{panel}-dark.svg">'
        f'<img src="{src_dir}/{panel}-light.svg" alt="{alt}"{full}>'
        "</picture>"
    )
    return f'<a href="{link}">{tag}</a>' if link else tag


def readme_block(cfg, design, src_dir, snap):
    fn = DESIGNS[design].readme
    if fn.__code__.co_argcount >= 4:
        return fn(cfg["profile"], src_dir, picture, snap)
    return fn(cfg["profile"], src_dir, picture)


def add_commits(snap, cfg, commits):
    """Fold the latest commits into the snapshot: last commit, git log lines, commit clock."""
    prof = cfg["profile"]
    snap = dict(snap)
    # Public repos only: a commit whose repo is private, or isn't known to be
    # public, never reaches the drawing (not its name, message, time or count).
    own = [c for c in commits
           if c.get("private") is False
           and c["repo"].lower() not in {r.lower() for r in cfg.get("exclude_repos", [])}]
    # "Last commit" names a repo, so it follows the same allowlist as the git log.
    shown = data.recent_log(own, prof.get("log_repos"), 1)
    if shown:
        first = next(c for c in sorted(own, key=lambda c: data.parse_date(c["date"]), reverse=True)
                     if c["repo"] == shown[0]["repo"])
        snap["last_commit"] = {"date": first["date"], "repo": first["repo"]}
    snap["log"] = data.recent_log(own, prof.get("log_repos"), prof.get("log_lines", 6),
                                  prof.get("log_per_repo", 2))
    snap["clock"] = data.commit_clock(own)
    snap.pop("commits", None)   # snapshot.json keeps only what was drawn
    return snap


def update_readme(path, block):
    text = open(path, encoding="utf-8").read() if os.path.exists(path) else f"{START}\n{END}\n"
    if START not in text or END not in text:
        raise SystemExit(f"{path}: add {START} and {END} where the panels should go")
    new = re.sub(re.escape(START) + r".*?" + re.escape(END),
                 lambda _: f"{START}\n{block}\n{END}", text, flags=re.S)
    if new != text:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(new)
        return True
    return False


def main(argv=None):
    ap = argparse.ArgumentParser(prog="readmekit", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="profile.toml")
    ap.add_argument("--out", default="assets/readmekit")
    ap.add_argument("--snapshot", help="read numbers from this JSON file instead of GitHub")
    ap.add_argument("--design")
    ap.add_argument("--theme")
    ap.add_argument("--readme", help="README file whose readmekit block to rewrite")
    ap.add_argument("--src", help="path the README uses for the SVGs (default: --out)")
    args = ap.parse_args(argv)

    cfg = load_config(args.config)
    excl_lang = cfg.get("exclude_languages", [])
    if args.snapshot:
        raw = json.load(open(args.snapshot, encoding="utf-8"))
        snap = data.apply_filters(raw, excl_lang)
        if raw.get("commits"):
            snap = add_commits(snap, cfg, raw["commits"])
    else:
        token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
        if not token:
            raise SystemExit("set GITHUB_TOKEN (the workflow's built-in token is enough)")
        snap = data.fetch(cfg["profile"]["login"], token,
                          exclude_languages=excl_lang, exclude_repos=cfg.get("exclude_repos", []))
        snap = add_commits(snap, cfg, data.fetch_commits(cfg["profile"]["login"], token))
    design, written = render_all(cfg, snap, args.out, args.design, args.theme)
    for p in written:
        print("wrote", p)
    if args.readme:
        changed = update_readme(args.readme, readme_block(cfg, design, args.src or args.out, snap))
        print("README updated" if changed else "README unchanged")
    return 0


if __name__ == "__main__":
    sys.exit(main())
