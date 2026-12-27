"""Public release data for Revolution Macro's stable builds."""

import re

REPO = "https://github.com/nosyliam/revolution-macro/releases/"


def stable_releases(releases):
    public = sorted(
        (
            r
            for r in releases
            if not r.get("draft")
            and not r.get("prerelease")
            and r.get("published_at")
            and not re.search(
                r"\bpro\b", (r.get("name") or "") + " " + r["tag_name"], re.I
            )
        ),
        key=lambda r: r["published_at"],
        reverse=True,
    )
    items = [
        {key: r.get(key) for key in ("tag_name", "name", "html_url", "published_at")}
        for r in public
    ]
    if not public:
        return items
    current = public[0]
    assets = {}
    for asset in current.get("assets", []):
        name = asset["name"]
        match = re.fullmatch(r"RevolutionMacro\.(exe|dmg|flatpak)", name, re.I)
        url = asset["browser_download_url"]
        if not match or url != REPO + "download/" + current["tag_name"] + "/" + name:
            continue
        entry = {"name": name, "url": url, "size": asset["size"]}
        digest = asset.get("digest") or ""
        if re.fullmatch("sha256:[a-fA-F0-9]{64}", digest):
            entry["checksum"] = digest[7:]
        assets[match[1].lower()] = entry
    notes = []
    for line in (current.get("body") or "").splitlines():
        line = line.strip()
        if (
            not line
            or line.startswith("#")
            or re.search(r"\b(?:pro|pre-?release)\b", line, re.I)
        ):
            continue
        line = re.sub(r"^[-*+]\s+", "", line).replace("**", "").replace("`", "")
        notes.append(re.sub(r"\[([^]]+)\]\([^)]+\)", r"\1", line))
    items[0].update(downloads=assets, notes=notes)
    return items
