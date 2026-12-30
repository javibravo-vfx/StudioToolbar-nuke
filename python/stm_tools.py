# -*- coding: utf-8 -*-
"""Tools of the toolbar's tools/ folder that init.py didn't load.

Nuke runs a folder's init.py only when it was added from another init.py. With the toolbar's line in the
user's menu.py, its own init.py never runs: menu.py calls load_missing() to add the tools then."""
import os
import nuke


def _norm(p):
    return os.path.normcase(os.path.normpath(p))


def load_missing(base):
    """Add every tool folder (with an addon.json) that isn't in Nuke's plugin path yet. Returns their names."""
    try:
        names = sorted(os.listdir(base), key=str.lower)
    except OSError:
        return []                                        # no tools yet
    have = {_norm(p) for p in nuke.pluginPath()}
    loaded = []
    for name in names:
        folder = os.path.join(base, name).replace("\\", "/")
        if not os.path.isfile(os.path.join(folder, "addon.json")) or _norm(folder) in have:
            continue
        try:
            start = os.path.join(folder, "init.py")
            if os.path.isfile(start):                    # Nuke won't run it at this point
                with open(start, encoding="utf-8") as f:
                    exec(compile(f.read(), start, "exec"), {"__name__": "__main__", "__file__": start})
            nuke.pluginAddPath(folder)                   # its menu.py runs, like this toolbar's did
            loaded.append(name)
        except Exception as e:                           # one broken tool never stops Nuke or the toolbar
            print("Studio Toolbar: %s didn't load: %s" % (name, e))
    return loaded
