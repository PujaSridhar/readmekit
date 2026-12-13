"""Design "plain": a quiet terminal session, mostly in the owner's own words.

One drawn piece, the intro command's output at the top (with the .plan file people
used to keep for exactly this), then plain text blocks that GitHub renders in
its own code style:

  git log      - the owner's latest real commit messages, refreshed daily
  commit clock - when they actually commit, on their own clock
  ls           - their projects, in their words
  tail ~/.log  - the things they do away from the keyboard, in their words
"""
from datetime import datetime, timedelta, timezone

from ..svg import clip, document, rect, spans, text, text_width
from .common import W, wrap

PAD = 30
COLS = 96  # characters a GitHub code block shows before it scrolls, on desktop
TZ_NAMES = {"+05:30": "IST", "-07:00": "PDT", "-08:00": "PST", "-04:00": "EDT",
            "-05:00": "EST", "+00:00": "UTC", "+01:00": "CET", "+09:00": "JST"}


def _when(iso, tz=None):
    """A commit time as `Thu Dec 10 15:53 (IST)`: on the profile's own clock if
    it names one (some tools stamp commits in UTC), else on the commit's."""
    t = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    off = iso[-6:] if iso[-6] in "+-" else "+00:00"
    if tz:
        sign = 1 if tz[0] == "+" else -1
        hh, mm = tz[1:].split(":")
        t = t.astimezone(timezone(sign * timedelta(hours=int(hh), minutes=int(mm))))
        off = tz
    return f"{t:%a %b} {t.day} {t:%H:%M} ({TZ_NAMES.get(off, 'UTC' + off)})"


def header(profile, snap, p):
    prompt = profile.get("prompt", "~ %")
    user = profile.get("username", profile["name"].split()[0].lower())
    intro = profile.get("intro", "whoami")
    size, lh = 14, 21
    col2 = PAD + 40 * size * 0.6
    plan_chars = int((W - 2 * PAD) / (size * 0.6)) - 4
    plan = []
    for para in profile.get("plan", "").strip().split("\n\n"):
        plan += wrap(" ".join(para.split()), plan_chars, 6) + [""]
    plan = plan[:-1]

    lines = []  # (x, parts, kind)
    lines.append(("cmd", [(f"{prompt}\u00a0", p["prompt"]), (intro, p["text"])]))
    lines.append(("pair", [("Login: ", p["muted"]), (user, p["text"])], [("Name: ", p["muted"]), (profile["name"], p["text"], "700")]))
    lines.append(("pair", [("Office: ", p["muted"]), (profile["location"], p["text"])], [("Role: ", p["muted"]), (profile["role"], p["text"])]))
    last = snap.get("last_commit")
    if last:
        lines.append(("out", [(f"Last commit {_when(last['date'], profile.get('timezone'))} on {last['repo']}", p["text"])]))
    lines.append(("out", [(f"{snap['commits_year']} commits this year, {snap['repos_total']} public repos.", p["text"])]))
    lines.append(("out", [("Plan:", p["muted"])]))
    for ln in plan:
        lines.append(("out", [("  " + ln, p["accent"] if ln else p["text"])]))
    lines.append(("end", [(f"{prompt}\u00a0", p["prompt"])]))

    h = 26 + lh * len(lines) + 18
    body = [rect(0.5, 0.5, W - 1, h - 1, fill=p["bg"], stroke=p["border"], rx=6)]
    y = 26 + 12
    css = []
    typed = len(intro)
    for i, item in enumerate(lines):
        kind = item[0]
        if kind == "cmd":
            body.append('<clipPath id="typing"><rect class="typing" x="0" y="0" '
                        f'width="{W}" height="{h}"/></clipPath>')
            px = PAD + text_width(item[1][0][0], size)
            body.append(spans(PAD, y, item[1][:1], size))
            body.append(f'<g clip-path="url(#typing)">{spans(px, y, item[1][1:], size)}</g>')
            css.append(f".typing{{animation:type {typed * 0.09:.2f}s steps({typed}) .6s both;}}"
                       f"@keyframes type{{from{{width:{px:.0f}px}}to{{width:{W}px}}}}")
        elif kind == "pair":
            body.append(spans(PAD, y, item[1], size, "out"))
            body.append(spans(col2, y, item[2], size, "out"))
        elif kind == "out":
            body.append(spans(PAD, y, item[1], size, "out"))
        else:
            body.append(spans(PAD, y, item[1], size, "out"))
            cx = PAD + text_width(item[1][0][0], size)
            body.append(rect(cx, y - size + 3, size * 0.6, size, fill=p["text"], extra='class="cursor" fill-opacity="0.7"'))
        y += lh
    start = 0.6 + typed * 0.09 + 0.25
    css.append(f".out{{animation:show .3s ease-out {start:.2f}s both;}}@keyframes show{{from{{opacity:0}}to{{opacity:1}}}}")
    css.append(f".cursor{{animation:blink 1.05s steps(1) {start:.2f}s infinite;}}@keyframes blink{{50%{{opacity:0}}}}")
    title = f"{profile['name']}, {profile['role']}, {profile['location']}."
    return document(W, h, "".join(body), title, "".join(css))


PANELS = {"header": header}


def _cut(msg, n):
    """Shorten a commit headline at a word, the way a person would, not mid-word."""
    if len(msg) <= n:
        return msg
    head = msg[: n - 3].rsplit(" ", 1)[0].rstrip(",;:")
    return head + "..."


def _bar(n, peak, width=22):
    eighths = round(n / peak * width * 8) if peak else 0
    full, part = divmod(eighths, 8)
    return "█" * full + ("", "▏", "▎", "▍", "▌", "▋", "▊", "▉")[part]


def readme(profile, src, picture, snap):
    from .common import contact_links
    home = next((l["url"] for l in profile.get("links", []) if l["label"] == "portfolio"), None)
    out = [picture(src, "header", profile["name"], home), ""]

    log = snap.get("log") or []
    if log:
        width = max(len(c["repo"]) for c in log)
        room = COLS - 12 - width - 2
        out += ["```console", "$ git log --oneline -%d        # newest first, two per repo at most" % len(log)]
        out += [f"{c['date']}  {c['repo']:<{width}}  {_cut(c['message'], room)}" for c in log]
        out += ["```", ""]

    clock = snap.get("clock")
    if clock and clock["sample"]:
        size = clock["slot_hours"]
        peak = max(clock["counts"])
        notes = {int(k): v for k, v in profile.get("clock_notes", {}).items()}
        out += ["```console", f"# when I commit: my last {clock['sample']} commits by hour, on my own clock"]
        for i, n in enumerate(clock["counts"]):
            start = i * size
            note = notes.get(start)
            row = f"{start:02d}-{(start + size) % 24:02d}h  {_bar(n, peak):<23} {n:>3}"
            out.append(row + (f"   # {note}" if note else ""))
        out += ["```", ""]

    projects = profile.get("projects", [])
    if projects:
        dirs = [(p.get("repo", p["name"]).split("/")[-1] + "/", p) for p in projects]
        width = max(len(d) for d, _ in dirs)
        out += ["```console", "$ ls -1 ~/projects"]
        for d, p in dirs:
            for j, ln in enumerate(wrap(p["blurb"], COLS - width - 2, 3)):
                out.append(f"{d if j == 0 else '':<{width}}  {ln}")
        out += ["```"]
        links = " · ".join(f'<a href="https://github.com/{p["repo"]}">{d.rstrip("/")}</a>'
                           for d, p in dirs if p.get("repo"))
        out += [f"<sub>{links}</sub>", ""]

    procs = profile.get("processes", [])
    if procs:
        out += ["```console", f"$ tail -{len(procs)} ~/.log"]
        out += procs
        out += ["```", ""]

    out += ["```console", "$ exit", "logout", "```", f'<p align="center">{contact_links(profile)}</p>']
    return "\n".join(out)
