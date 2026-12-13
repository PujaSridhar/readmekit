# readmekit

Draw your GitHub profile README as a terminal session: your own words, your
real commit messages, and the hours you actually commit, redrawn every day.

It is one SVG in a palette you pick, with a light and a dark version that follow
the reader's GitHub theme. The first command types itself out, the rest fades in,
and the cursor stays blinking after `logout`. Readers who ask for reduced motion
see it all at once.

```
Cogsworth@linux ~ % about
Login: puja                             Name: Puja Sridhar
...
Cogsworth@linux ~ % git log --oneline -6
Cogsworth@linux ~ % ls -1 ~/projects
Cogsworth@linux ~ % tail -9 ~/.log
Cogsworth@linux ~ % exit
logout
```

Nothing in it is written for you. The `.plan`, the project lines and `~/.log`
come from your `profile.toml`; the numbers and commit lines come from GitHub.

## Use it

1. Put a `profile.toml` in your profile repo (the one named after you). Copy
   [`examples/profile.toml`](examples/profile.toml) and rewrite every line in
   your own voice.
2. Put these two lines in your `README.md` where the session should go:

   ```
   <!-- readmekit:start -->
   <!-- readmekit:end -->
   ```

3. Add `.github/workflows/readme.yml`:

   ```yaml
   name: readme
   on:
     schedule: [{ cron: "30 2 * * *" }]   # once a day
     workflow_dispatch:
   permissions:
     contents: write
   jobs:
     draw:
       runs-on: ubuntu-latest
       steps:
         - uses: actions/checkout@v4
         - uses: PujaSridhar/readmekit@v1
   ```

The workflow's own token is enough. Only public activity is read.

## Settings

| Input | Default | |
|---|---|---|
| `config` | `profile.toml` | your settings file |
| `out` | `assets/readmekit` | where the SVGs go |
| `readme` | `README.md` | the file whose block is rewritten |
| `commit` | `true` | commit and push when something changed |

In `profile.toml`:

- `design`: `session` (one drawn terminal) or `plain` (a drawn header,
  then GitHub's own code blocks).
- `theme`: `sepia`, `ivory`, `ocean`, `crema`, `sunflower` or `mulberry`.
- `log_repos`: the repos whose commit messages may appear. Leave out anything
  you'd rather not show, like work repos.
- `log_per_repo`: at most this many commit lines from one repo (default 2).
- `intro`: the first command (default `whoami`).
- `clock_notes`: a note beside an hour of the commit clock, in your words.

## Try it locally

```
pip install fonttools brotli
PYTHONPATH=src python -m readmekit --config examples/profile.toml \
  --snapshot examples/snapshot-2026-12-13.json --out preview
PYTHONPATH=src python -m unittest discover -s tests
```

The font is [Courier Prime](https://github.com/quoteunquoteapps/CourierPrime)
(SIL Open Font License, see `fonts/OFL.txt`), embedded and cut down to the
characters you use, since GitHub won't load web fonts inside an image.
