"""Colour themes. Each has a light and a dark palette.

The first six are the themes of the Cogsworth Protocol portfolio
(pujasridhar.github.io), so a profile can match that site exactly.
"""

THEMES = {
    "ivory": {
        "name": "Ivory & Olive",
        "light": dict(bg="#F6F4F0", bg2="#EDEAE4", text="#2A2820", muted="#6A6860",
                      accent="#5A6050", prompt="#8A8878", border="#D0CEC8", alert="#A05040"),
        "dark": dict(bg="#1E2019", bg2="#2E3028", text="#E8E4DC", muted="#A0A090",
                     accent="#C8C8A0", prompt="#787870", border="#505048", alert="#C07060"),
    },
    "ocean": {
        "name": "Ocean & Lime",
        "light": dict(bg="#F0F4DC", bg2="#E4EAC8", text="#0D2A38", muted="#4A6858",
                      accent="#19485F", prompt="#5A7A60", border="#C8D088", alert="#A05040"),
        "dark": dict(bg="#060F18", bg2="#0D2030", text="#D9E0A4", muted="#7A9880",
                     accent="#A8C840", prompt="#4A7A60", border="#2A4858", alert="#E87060"),
    },
    "crema": {
        "name": "Crema & Umber",
        "light": dict(bg="#FFF7EB", bg2="#F5EFE0", text="#2A1E18", muted="#7A6858",
                      accent="#6A4A3A", prompt="#9A8878", border="#E0D0C0", alert="#A05040"),
        "dark": dict(bg="#160E0C", bg2="#2A1E1C", text="#F0E8DC", muted="#9A8878",
                     accent="#D4B898", prompt="#7A6058", border="#4A3830", alert="#C07060"),
    },
    "sunflower": {
        "name": "Sunflower",
        "light": dict(bg="#FEFCE8", bg2="#FEF9C3", text="#1A1A00", muted="#6A6A30",
                      accent="#8B7000", prompt="#8A8A40", border="#E8E060", alert="#A05040"),
        "dark": dict(bg="#0C0C00", bg2="#1A1A00", text="#F5F0A0", muted="#909040",
                     accent="#D4B800", prompt="#606040", border="#3A3A00", alert="#E87060"),
    },
    "mulberry": {
        "name": "Honey & Mulberry",
        "light": dict(bg="#FFF8E7", bg2="#FFE4A1", text="#1A0A20", muted="#7A6070",
                      accent="#604C39", prompt="#907060", border="#E8D0A0", alert="#A05040"),
        "dark": dict(bg="#100518", bg2="#1E0A28", text="#F0D8C0", muted="#907080",
                     accent="#FFD060", prompt="#806070", border="#3E2048", alert="#E87060"),
    },
    "sepia": {
        "name": "Classic Sepia",
        "light": dict(bg="#F5EFE0", bg2="#EDE5D0", text="#2C2416", muted="#7A6A58",
                      accent="#C17B2A", prompt="#8A7060", border="#D8C8B0", alert="#A05040"),
        "dark": dict(bg="#0E0C0A", bg2="#1C1917", text="#EDE0CC", muted="#9A8878",
                     accent="#C17B2A", prompt="#6A5A48", border="#3A3028", alert="#C07060"),
    },
}


# Extra roles for the terminal designs: "bright" for commands and names,
# "comment" for # notes. Background and text stay the portfolio's own.
TERM = {
    ("sepia", "light"): dict(bright="#1A140A", comment="#9A8670", accent="#A8651C", prompt="#8A7060"),
    ("sepia", "dark"): dict(bright="#FFF4E0", comment="#7A6A58", accent="#D08A35", prompt="#A87A48"),
    ("ocean", "light"): dict(bright="#061A24", comment="#6E8670", bg2="#E2E9C4"),
    ("ocean", "dark"): dict(bright="#EEF4C0", comment="#4F7468", prompt="#5E9A78"),
    ("mulberry", "light"): dict(bright="#10040F", comment="#9A8090", accent="#7A3E62", bg2="#FBEBC4"),
    ("mulberry", "dark"): dict(bright="#FFEBD6", comment="#6E5068", prompt="#B07898"),
}


def palette(theme, mode):
    if theme not in THEMES:
        raise SystemExit(f"unknown theme {theme!r}; pick one of {', '.join(THEMES)}")
    if mode not in ("light", "dark"):
        raise SystemExit(f"mode must be light or dark, not {mode!r}")
    return {**THEMES[theme][mode], **TERM.get((theme, mode), {})}
