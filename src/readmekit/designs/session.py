"""Design "session": the whole README as one terminal session, drawn in one palette.

Same content as "plain" (the intro command, git log, commit clock, ls, tail ~/.log,
exit), but drawn as a single SVG so every line takes the theme's colours,
not GitHub's grey code blocks. Links that must be clickable go in a line of
markdown under the drawing, since links inside an <img> SVG don't work.
"""
from ..svg import document, rect, spans, text_width
from .common import W, contact_links, wrap
from .plain import _cut, _when

PAD = 30
SIZE = 14
LH = 21
CW = SIZE * 0.6
COLS = int((W - 2 * PAD) / CW)      # 92 characters fit across


def _roles(p):
    return {
        "prompt": (p["prompt"], None), "cmd": (p.get("bright", p["text"]), "700"),
        "out": (p["text"], None), "dim": (p["muted"], None), "bold": (p.get("bright", p["text"]), "700"),
        "comment": (p.get("comment", p["muted"]), None), "accent": (p["accent"], None),
    }


def _lines(profile, snap):
    """The session as a list of lines; a line is a list of (text, role), or a bar row."""
    prompt = profile.get("prompt", "~ %")
    user = profile.get("username", profile["name"].split()[0].lower())
    L = []

    def cmd(c, note=None):
        L.append([(prompt + " ", "prompt"), (c, "cmd")] + ([("   # " + note, "comment")] if note else []))

    # intro: the first command, `whoami` unless the profile names another
    cmd(profile.get("intro", "whoami"))
    half = 40
    L.append([("Login: ", "dim"), (f"{user:<{half - 7}}", "out"), ("Name: ", "dim"), (profile["name"], "bold")])
    L.append([("Office: ", "dim"), (f"{profile['location']:<{half - 8}}", "out"), ("Role: ", "dim"), (profile["role"], "out")])
    last = snap.get("last_commit")
    if last:
        L.append([(f"Last commit {_when(last['date'], profile.get('timezone'))} on ", "out"), (last["repo"], "accent")])
    L.append([(f"{snap['commits_year']} commits this year, {snap['repos_total']} public repos.", "out")])
    L.append([("Plan:", "dim")])
    paras = profile.get("plan", "").strip().split("\n\n")
    for i, para in enumerate(paras):
        for ln in wrap(" ".join(para.split()), COLS - 4, 6):
            L.append([("  " + ln, "accent" if i == 0 else "out")])
        if i < len(paras) - 1:
            L.append([])
    L.append([])

    # git log
    log = snap.get("log") or []
    if log:
        cmd(f"git log --oneline -{len(log)}", "newest first, two per repo at most")
        w = max(len(c["repo"]) for c in log)
        for c in log:
            L.append([(c["date"] + "  ", "dim"), (f"{c['repo']:<{w}}  ", "accent"),
                      (_cut(c["message"], COLS - 12 - w - 2), "out")])
        L.append([])

    # commit clock
    clock = snap.get("clock")
    if clock and clock["sample"]:
        size = clock["slot_hours"]
        peak = max(clock["counts"])
        notes = {int(k): v for k, v in profile.get("clock_notes", {}).items()}
        L.append([(f"# when I commit: my last {clock['sample']} commits by hour, on my own clock", "comment")])
        for i, n in enumerate(clock["counts"]):
            s = i * size
            L.append(("bar", f"{s:02d}-{(s + size) % 24:02d}h", n, peak, notes.get(s)))
        L.append([])

    # ls
    projects = profile.get("projects", [])
    if projects:
        cmd("ls -1 ~/projects")
        dirs = [(p.get("repo", p["name"]).split("/")[-1] + "/", p) for p in projects]
        w = max(len(d) for d, _ in dirs)
        for d, p in dirs:
            for j, ln in enumerate(wrap(p["blurb"], COLS - w - 2, 3)):
                L.append([(f"{d if j == 0 else '':<{w}}  ", "accent"), (ln, "out")])
        L.append([])

    # tail
    procs = profile.get("processes", [])
    if procs:
        cmd(f"tail -{len(procs)} ~/.log")
        for pr in procs:
            mark, _, rest = pr.partition(" ")
            name, sep, words = rest.partition("—")
            L.append([("o", "mark"), (" ", "out"), (name, "out"), (sep, "dim"), (words, "dim")])
        L.append([])

    cmd("exit")
    L.append([("logout", "dim")])
    return L


TYPE = 0.055      # seconds per typed character
ENTER = 0.35      # pause between Enter and the answer
LINE = 0.04       # answer lines arrive this far apart
THINK = 0.8       # pause before the next command is typed


def _is_cmd(ln):
    return isinstance(ln, list) and ln and ln[0][1] == "prompt"


def timeline(lines):
    """When each line appears, played like a real session: a command is typed,
    its answer prints, then the next command. Returns (per-line start, end)."""
    t, at, prev_blank = 0.6, [], False
    for ln in lines:
        if _is_cmd(ln):
            t += THINK if at else 0
            at.append(t)
            t += sum(len(s) for s, _ in ln[1:]) * TYPE + ENTER
        else:
            if prev_blank and isinstance(ln, list) and ln and ln[0][1] == "comment":
                t += THINK            # a printed note after a pause, like a second command
            at.append(t)
            if ln:
                t += LINE
        prev_blank = not ln
    return at, t


def session(profile, snap, p):
    roles = _roles(p)
    L = _lines(profile, snap)
    at, end = timeline(L)
    h = PAD + LH * len(L) + PAD - LH + 12
    body = [rect(0.5, 0.5, W - 1, h - 1, fill=p["bg"], stroke=p["border"], rx=6)]
    css = [".o{animation:show .25s ease-out both;}@keyframes show{from{opacity:0}to{opacity:1}}",
           ".tc{opacity:0;}"]
    y = PAD + 12
    bar_w = 20 * CW

    def group(inner, t):
        return f'<g class="o" style="animation-delay:{t:.2f}s">{inner}</g>'

    for i, ln in enumerate(L):
        t = at[i]
        if isinstance(ln, tuple):           # a commit clock row
            _, label, n, peak, note = ln
            bx = PAD + 8 * CW
            parts = [spans(PAD, y, [(label, roles["dim"][0])], SIZE),
                     rect(bx, y - SIZE + 4, bar_w, SIZE - 3, fill=p["bg2"], rx=1)]
            if n:
                parts.append(rect(bx, y - SIZE + 4, max(2, bar_w * n / peak), SIZE - 3, fill=p["accent"], rx=1))
            tail = [(f"{n:>4}", roles["out"][0])]
            if note:
                tail.append((f"   # {note}", roles["comment"][0]))
            parts.append(spans(bx + bar_w + CW, y, tail, SIZE))
            body.append(group("".join(parts), t))
        elif ln:
            # One <text> per line, so spacing comes from the font itself, not from
            # positions worked out here. A "mark" piece (her log's ◉) is drawn as a
            # small ringed dot, since few fonts carry that glyph.
            parts, marks, x = [], [], PAD
            for s_, role in ln:
                if role == "mark":
                    cx, cy = x + CW / 2, y - SIZE * 0.32
                    marks.append(f'<circle cx="{cx:g}" cy="{cy:g}" r="4.2" fill="none" '
                                 f'stroke="{p["accent"]}" stroke-width="1.3"/>'
                                 f'<circle cx="{cx:g}" cy="{cy:g}" r="1.8" fill="{p["accent"]}"/>')
                    s_ = " " * len(s_)
                    role = "out"
                fill, weight = roles[role]
                parts.append((s_, fill, weight) if weight else (s_, fill))
                x += text_width(s_, SIZE)
            if _is_cmd(ln):
                # the prompt appears, then the command is typed with a cursor ahead of it
                px = PAD + text_width(ln[0][0], SIZE)
                n = sum(len(s) for s, _ in ln[1:])
                dur = n * TYPE
                body.append(group(spans(PAD, y, parts[:1], SIZE), t))
                body.append(f'<clipPath id="c{i}"><rect class="k{i}" x="0" y="0" width="{W}" height="{h}"/></clipPath>')
                body.append(f'<g clip-path="url(#c{i})">{spans(px, y, parts[1:], SIZE)}</g>')
                body.append(rect(px, y - SIZE + 3, CW, SIZE, fill=p["text"], extra=f'class="tc u{i}" fill-opacity="0.6"'))
                css.append(f".k{i}{{animation:k{i} {dur:.2f}s steps({n},end) {t + .15:.2f}s both;}}"
                           f"@keyframes k{i}{{from{{width:{px:.1f}px}}to{{width:{px + n * CW:.1f}px}}}}"
                           f".u{i}{{animation:u{i} {dur:.2f}s steps({n},end) {t + .15:.2f}s;}}"
                           f"@keyframes u{i}{{from{{opacity:1;transform:translateX(0)}}"
                           f"to{{opacity:1;transform:translateX({n * CW:.1f}px)}}}}")
            else:
                body.append(group("".join(marks) + spans(PAD, y, parts, SIZE), t))
        y += LH
    # a resting cursor after `logout`, as if the window was left open
    body.append(rect(PAD + 7 * CW, y - LH - SIZE + 3, CW, SIZE, fill=p["text"],
                     extra='class="cursor" fill-opacity="0.6"'))
    css.append(f".cursor{{animation:show .01s {end:.2f}s both,blink 1.05s steps(1) {end:.2f}s infinite;}}"
               "@keyframes blink{50%{opacity:0}}")
    title = (f"A terminal session: {profile['name']}, {profile['role']}, {profile['location']}; "
             "recent commits, when they commit, projects, and what they do away from the keyboard.")
    return document(W, h, "".join(body), title, "".join(css))


PANELS = {"session": session}

LINK_SIZE = 15


def _link_svg(prefix, label, p, color, title):
    """One link drawn in the session's font: a small image the README wraps in <a>."""
    from ..svg import esc
    cw = LINK_SIZE * 0.6
    w = round((len(prefix) + len(label)) * cw + 2)
    h = 26
    x0 = 1 + len(prefix) * cw
    body = ""
    if prefix:
        body += f'<text x="1" y="17" font-size="{LINK_SIZE}" fill="{p.get("comment", p["muted"])}">{esc(prefix)}</text>'
    body += (f'<text x="{x0:g}" y="17" font-size="{LINK_SIZE}" fill="{color}">{esc(label)}</text>'
             f'<line x1="{x0:g}" y1="22.5" x2="{w - 1:g}" y2="22.5" stroke="{color}" '
             f'stroke-width="1" stroke-dasharray="2 2" opacity=".55"/>')
    return document(w, h, body, title)


def _slug(s):
    import re
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def link_items(profile):
    """(file name, prefix, label, url, role) for each link under the drawing."""
    items = []
    for proj in profile.get("projects", []):
        if proj.get("repo"):
            name = proj["repo"].split("/")[-1]
            items.append(("repo-" + _slug(name), "~/", name, f"https://github.com/{proj['repo']}", "repo"))
    for l in profile.get("links", []):
        items.append(("link-" + _slug(l["label"]), "", l["label"], l["url"], "contact"))
    return items


def extras(profile, snap, p):
    """Extra images: one per link, so each can be clicked on its own."""
    out = {}
    for name, prefix, label, url, role in link_items(profile):
        color = p.get("bright", p["text"]) if role == "repo" else p["accent"]
        out[name] = _link_svg(prefix, label, p, color, label)
    return out


def readme(profile, src, picture, snap):
    home = next((l["url"] for l in profile.get("links", []) if l["label"] == "portfolio"), None)
    out = [picture(src, "session", f"Terminal session: {profile['name']}", home), ""]
    gap = "&nbsp;&nbsp;&nbsp;"
    items = link_items(profile)
    repos = [picture(src, n, label, url, full=False) for n, _, label, url, role in items if role == "repo"]
    contacts = [picture(src, n, label, url, full=False) for n, _, label, url, role in items if role == "contact"]
    if repos:
        out.append('<p align="center">' + gap.join(repos) + "</p>")
    if contacts:
        out.append('<p align="center">' + gap.join(contacts) + "</p>")
    return "\n".join(out)
