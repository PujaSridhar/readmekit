"""Run with: PYTHONPATH=src python -m unittest discover -s tests"""
import json
import os
import tempfile
import unittest
import xml.etree.ElementTree as ET
from datetime import date
from unittest import mock

from readmekit import cli, data
from readmekit.designs import DESIGNS
from readmekit.themes import THEMES, palette

HERE = os.path.dirname(__file__)
EXAMPLES = os.path.join(HERE, "..", "examples")

# A trimmed GraphQL `user` answer, shaped like GitHub's.
GQL_USER = {
    "login": "octo",
    "createdAt": "2019-05-01T00:00:00Z",
    "repositories": {"totalCount": 2, "nodes": [
        {"name": "alpha", "isArchived": False, "stargazerCount": 4, "pushedAt": "2026-12-10T10:00:00Z",
         "languages": {"edges": [{"size": 900, "node": {"name": "Python"}},
                                 {"size": 100, "node": {"name": "HTML"}}]}},
        {"name": "beta", "isArchived": False, "stargazerCount": 1, "pushedAt": "2026-11-01T10:00:00Z",
         "languages": {"edges": [{"size": 500, "node": {"name": "C"}}]}},
    ]},
    "year": {"totalCommitContributions": 120},
    "recent": {"contributionCalendar": {"weeks": [
        {"firstDay": "2026-12-06", "contributionDays": [{"date": "2026-12-06", "contributionCount": 3},
                                                        {"date": "2026-12-07", "contributionCount": 5}]},
    ]}},
    "prs": {"totalCount": 10},
    "merged": {"totalCount": 9},
}

COMMITS = [
    {"date": "2026-12-13T17:19:34.000+05:30", "repo": "site", "message": "Merge pull request #34 from x/y", "private": False},
    {"date": "2026-12-13T17:08:08.000+05:30", "repo": "work-thing", "message": "Private-ish work", "private": False},
    {"date": "2026-12-10T10:23:59.000Z", "repo": "alpha", "message": "Add the evaluation", "private": False},
    {"date": "2026-12-09T02:10:00.000+05:30", "repo": "beta", "message": "Allocator at 2am", "private": False},
]


class Data(unittest.TestCase):
    def test_snapshot_from_graphql(self):
        snap = data.snapshot_from_graphql(GQL_USER, date(2026, 12, 13), exclude_languages=["HTML"])
        self.assertEqual(snap["login"], "octo")
        self.assertIn("Python", json.dumps(snap))
        self.assertNotIn("HTML", json.dumps(snap.get("languages", {})))
        self.assertEqual((snap["commits_year"], snap["stars"], snap["prs_merged"]), (120, 5, 9))
        self.assertEqual(snap["commits_30d"], 8)

    def test_fetch_uses_graphql_and_token(self):
        with mock.patch.object(data, "_post", return_value={"user": GQL_USER}) as post:
            snap = data.fetch("octo", "t0ken", today=date(2026, 12, 13))
        self.assertEqual(post.call_args[0][0], "t0ken")
        self.assertEqual(post.call_args[0][1]["variables"]["login"], "octo")
        self.assertEqual(snap["login"], "octo")

    def test_commit_clock_uses_authors_own_hour(self):
        clock = data.commit_clock(COMMITS)
        self.assertEqual(clock["sample"], 4)
        self.assertEqual(sum(clock["counts"]), 4)
        self.assertEqual(clock["counts"][0], 1)   # 02:10 local, not 20:40 UTC

    def test_recent_log_skips_merges_and_follows_allowlist(self):
        log = data.recent_log(COMMITS, ["alpha", "beta", "site"], 5)
        self.assertEqual([c["repo"] for c in log], ["alpha", "beta"])

    def test_recent_log_caps_lines_per_repo(self):
        many = [{"date": f"2026-12-1{i}T10:00:00Z", "repo": "alpha", "message": f"m{i}"} for i in range(5)]
        many.append({"date": "2026-12-01T10:00:00Z", "repo": "beta", "message": "older"})
        log = data.recent_log(many, None, 6, per_repo=2)
        self.assertEqual([c["repo"] for c in log], ["alpha", "alpha", "beta"])

    def test_last_commit_follows_allowlist(self):
        cfg = {"profile": {"log_repos": ["alpha", "beta"]}}
        snap = cli.add_commits({}, cfg, COMMITS)
        self.assertEqual(snap["last_commit"]["repo"], "alpha")

    def test_private_repos_never_show(self):
        secret = {"date": "2026-12-13T23:00:00Z", "repo": "alpha", "message": "secret plan", "private": True}
        unknown = {"date": "2026-12-13T22:00:00Z", "repo": "beta", "message": "no flag"}
        cfg = {"profile": {"log_repos": ["alpha", "beta"]}}
        snap = cli.add_commits({}, cfg, COMMITS + [secret, unknown])
        text = json.dumps(snap)
        self.assertNotIn("secret plan", text)
        self.assertNotIn("no flag", text)
        snap2 = cli.add_commits({"commits": COMMITS + [secret]}, cfg, COMMITS + [secret])
        self.assertNotIn("secret plan", json.dumps(snap2))
        self.assertEqual(snap["last_commit"]["date"], "2026-12-10T10:23:59.000Z")


class Render(unittest.TestCase):
    def setUp(self):
        self.cfg = cli.load_config(os.path.join(EXAMPLES, "profile.toml"))
        raw = json.load(open(os.path.join(EXAMPLES, "snapshot-2026-12-13.json"), encoding="utf-8"))
        self.snap = cli.add_commits(data.apply_filters(raw), self.cfg, raw["commits"])

    def test_every_design_and_theme_is_valid_svg(self):
        for name, design in DESIGNS.items():
            for theme in THEMES:
                for mode in ("light", "dark"):
                    for panel, fn in design.PANELS.items():
                        svg = fn(self.cfg["profile"], self.snap, palette(theme, mode))
                        root = ET.fromstring(svg)
                        self.assertTrue(root.tag.endswith("svg"), (name, theme, mode, panel))
                        self.assertIn("@font-face", svg)
                        self.assertIn("prefers-reduced-motion", svg)

    def test_session_fits_its_width(self):
        from readmekit.designs import session
        for ln in session._lines(self.cfg["profile"], self.snap):
            if isinstance(ln, list):
                self.assertLessEqual(sum(len(s) for s, _ in ln), session.COLS, ln)

    def test_readme_block_is_replaced_and_rest_kept(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "README.md")
            with open(path, "w") as fh:
                fh.write(f"intro\n{cli.START}\nold\n{cli.END}\noutro\n")
            block = cli.readme_block(self.cfg, "session", "assets/readmekit", self.snap)
            self.assertTrue(cli.update_readme(path, block))
            text = open(path).read()
            self.assertTrue(text.startswith("intro\n") and text.endswith("outro\n"))
            self.assertNotIn("old", text)
            self.assertIn("assets/readmekit/session-dark.svg", text)
            self.assertFalse(cli.update_readme(path, block))   # second run changes nothing


if __name__ == "__main__":
    unittest.main()
