<div align="center">
  <img src="assets/icon256.png" width="96" alt="Studio Toolbar for Nuke logo">
  <h1>Studio Toolbar for Nuke</h1>
  <p><strong>A pipeline toolbar for compositing in Nuke: projects, shots, versions, plates and renders in one bar.</strong></p>
</div>

## Download

| Nuke | Download |
| :--- | :--- |
| Nuke 14 or newer (Windows) | **[Download Studio Toolbar for Nuke — ZIP](https://github.com/javibravo-vfx/StudioToolbar-nuke/releases/latest)** |

1. Unzip it and copy the contents of its `StudioToolbar-nuke` folder to a folder of your choice, e.g. `T:\.studio-toolbar\nuke\`.
2. Add this line to `init.py` in your `.nuke` folder (create the file if it doesn't exist):
   ```python
   nuke.pluginAddPath("T:/.studio-toolbar/nuke")
   ```
3. Restart Nuke. The toolbar appears above the Viewer.

Nothing else to install. Set your root, project prefix and folder layout in **⚙ Pipeline Setup**.

**Part of Studio Toolbar** — also for [3ds Max](https://github.com/javibravo-vfx/StudioToolbar-max), [Maya](https://github.com/javibravo-vfx/StudioToolbar-maya), [Houdini](https://github.com/javibravo-vfx/StudioToolbar-houdini) and [Blender](https://github.com/javibravo-vfx/StudioToolbar-blender), with the same pipeline settings.

## Features

- **Pipeline navigation** — Project › Sequence › Shot › Department › Task dropdowns, read from disk. Changing shot keeps your department and task.
- **Versioned scripts** — open, save the next version in one click, close, and jump between recent scripts of any shot.
- **Import** — plates, references, look files (LUT / CDL), prerenders, 3D renders and matchmove cameras of the shot, as ready-to-use nodes.
- **Set Writes** — every Write points to publish, prerenders or review, versioned with the script.
- **Snapshots** — the Viewer's image with its color transform, saved and versioned in the shot's review folder.
- **Tools** — loads the extra tools that [Studio Installer](https://github.com/javibravo-vfx/Studio-installer) puts in its `tools` folder, like Flare Lite Fast.
- **One Pipeline Setup** — folder filters, departments, tasks and outputs for any studio layout, shared with the 3D toolbars.
- **Feels like Nuke** — takes Nuke's interface colors and sits over the Viewer.
- **Updates itself** — tells you when there's a new release and installs it in one click.

## Screenshots

**OPEN — recent scripts of any shot · IMPORT — plates, references, look, renders and cameras**

![Studio Toolbar for Nuke — OPEN and IMPORT menus](docs/screenshots/toolbar-menus.png)

**Pipeline Setup**

![Studio Toolbar for Nuke — Pipeline Setup, Tasks page](docs/screenshots/pipeline-setup.png)

---

[User guide](docs/USER-GUIDE.md) · [Release notes](https://github.com/javibravo-vfx/StudioToolbar-nuke/releases)

Created by **Javi Bravo**.

---

<p align="center">If this keeps your Nuke pipeline tidy and you'd like to support the project, buy me a coffee! ☕</p>

<p align="center">
  <a href="https://ko-fi.com/R6R51FQ52H"><img src="assets/kofi-support.svg" width="212" alt="Support me on Ko-fi"></a>
</p>
