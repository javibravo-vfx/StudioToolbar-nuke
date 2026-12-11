# -*- coding: utf-8 -*-
"""
Studio Toolbar — updates from the GitHub releases (no Nuke / Qt here, so it can be tested alone).

  latest(repo)             → {"version", "url", "page"} of the newest release, or None
  newer(a, b)              → True when version a is newer than b ("0.7.1" > "0.7.0")
  install(zip_url, root)   → download the release zip and copy its files over root

The release zip holds one folder (StudioToolbar-nuke/…); its files replace the ones in root.
Files that only exist in root are left alone. Nothing is deleted.
"""

import os, io, json, re, shutil, tempfile, zipfile, urllib.request

REPO = "javibravo-vfx/StudioToolbar-nuke"
REPO_URL = f"https://github.com/{REPO}"
TIMEOUT = 6


def _get(url, timeout=TIMEOUT):
    req = urllib.request.Request(url, headers={"User-Agent": "StudioToolbar-update",
                                               "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def version_tuple(v):
    return tuple(int(x) for x in re.findall(r"\d+", str(v or ""))[:4]) or (0,)


def newer(a, b):
    return version_tuple(a) > version_tuple(b)


def latest(repo=REPO, fetch=None):
    """Newest release: {"version": "0.7.1", "url": <zip>, "page": <release page>} or None."""
    try:
        data = json.loads((fetch or _get)(f"https://api.github.com/repos/{repo}/releases/latest"))
    except Exception:
        return None
    tag = str(data.get("tag_name") or "")
    zips = [a for a in data.get("assets", []) if str(a.get("name", "")).lower().endswith(".zip")]
    if not tag or not zips:
        return None
    return {"version": tag.lstrip("vV"), "url": zips[0].get("browser_download_url"),
            "page": data.get("html_url") or f"https://github.com/{repo}/releases/latest"}


def install(zip_url, root, fetch=None):
    """Download the release zip and copy its files over root. Returns the number of files written."""
    blob = (fetch or (lambda u: _get(u, timeout=60)))(zip_url)
    tmp = tempfile.mkdtemp(prefix="stm_update_")
    try:
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            for name in z.namelist():                       # no absolute paths or ".." in the zip
                if name.startswith(("/", "\\")) or ".." in name.replace("\\", "/").split("/"):
                    raise ValueError(f"unexpected path in the zip: {name}")
            z.extractall(tmp)
        top = [d for d in os.listdir(tmp) if not d.startswith(".")]
        src = os.path.join(tmp, top[0]) if len(top) == 1 and os.path.isdir(os.path.join(tmp, top[0])) else tmp
        if not os.path.isfile(os.path.join(src, "menu.py")):
            raise ValueError("this zip is not a Studio Toolbar for Nuke release")
        n = 0
        for here, dirs, files in os.walk(src):
            dirs[:] = [d for d in dirs if d != "__pycache__"]
            rel = os.path.relpath(here, src)
            dest = root if rel == "." else os.path.join(root, rel)
            os.makedirs(dest, exist_ok=True)
            for f in files:
                shutil.copy2(os.path.join(here, f), os.path.join(dest, f))
                n += 1
        return n
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
