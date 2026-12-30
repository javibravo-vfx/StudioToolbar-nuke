# -*- coding: utf-8 -*-
"""Studio Toolbar for NUKE — loads its tools: every folder in tools/ with an addon.json (Studio Installer ›
Tools for Nuke puts them there). Runs before menu.py, and also without the interface (renders)."""
import os
import nuke


def _load_tools(base):
    loaded = []
    try:
        names = sorted(os.listdir(base), key=str.lower)
    except OSError:
        return loaded                                    # no tools yet
    for name in names:
        folder = os.path.join(base, name).replace("\\", "/")
        if not os.path.isfile(os.path.join(folder, "addon.json")):
            continue
        try:
            nuke.pluginAddPath(folder)                   # its init.py now, its menu.py with Nuke's menus
            loaded.append(name)
        except Exception as e:                           # one broken tool never stops Nuke or the toolbar
            print("Studio Toolbar: %s didn't load: %s" % (name, e))
    return loaded


_load_tools(os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
