# -*- coding: utf-8 -*-
"""Studio Toolbar for NUKE — loaded by Nuke from the plugin path (see README › Install)."""
import os
import nuke

nuke.pluginAddPath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "python"))

# Tools (tools/ folder) when init.py didn't run: the toolbar's line is in the user's menu.py
import stm_tools
stm_tools.load_missing(os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))

if nuke.GUI:
    import nukescripts
    import studiotoolbar_nuke

    # Menu: Studio Toolbar ▸ …
    m = nuke.menu("Nuke").addMenu("Studio Toolbar")
    m.addCommand("Show / Hide Toolbar", "studiotoolbar_nuke.toggle_toolbar()")
    m.addSeparator()
    m.addCommand("Save Next Version", "studiotoolbar_nuke.quick_save()")
    m.addCommand("Set Writes", "studiotoolbar_nuke.run('set_writes')")
    m.addSeparator()
    m.addCommand("Pipeline Setup…", "studiotoolbar_nuke.run('open_setup')")
    m.addSeparator()
    m.addCommand("Check for Updates…", "studiotoolbar_nuke.about(check=True)")
    m.addCommand("About Studio Toolbar…", "studiotoolbar_nuke.about()")

    # Also as a panel (Pane ▸ Studio Toolbar), to dock it inside any pane instead
    nukescripts.panels.registerWidgetAsPanel(
        "studiotoolbar_nuke.StudioToolbarNuke", "Studio Toolbar", "com.javibravo.StudioToolbar")

    # New Writes point to the shot · R opens the browser in the current folder
    studiotoolbar_nuke.install_hooks()

    # The toolbar on the main window, top (remembers if you hid it or moved it to the bottom)
    studiotoolbar_nuke.startup()
