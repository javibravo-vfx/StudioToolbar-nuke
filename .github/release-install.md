
## Install

1. Download **StudioToolbar-nuke-VERSION.zip** below and unzip it.
2. Copy the contents of its `StudioToolbar-nuke` folder to a folder of your choice, e.g. `T:\.studio-toolbar\nuke\` (so `menu.py` is right inside it).
3. Add this line to `init.py` in your `.nuke` folder (create the file if it doesn't exist), with your path:
   ```python
   nuke.pluginAddPath("T:/.studio-toolbar/nuke")
   ```
4. Restart Nuke. The toolbar appears above the Viewer, and in the **Studio Toolbar** menu.

Nothing else to download: it only uses Nuke's own Python and PySide (Nuke 14+).
The defaults are Wanka's setup; other studios set the root, prefix and folder filters in ⚙ ▸ Pipeline Setup.
Settings are saved per user in `~/.studio-toolbar/`, shared with the Max / Maya / Houdini / Blender toolbars.
