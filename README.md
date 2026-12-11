# Studio Toolbar for Nuke

![Nuke](https://img.shields.io/badge/Nuke-14%2B-F5B81C) ![Version](https://img.shields.io/badge/version-0.4.3-informational) ![Python](https://img.shields.io/badge/Python-3-3776AB?logo=python&logoColor=white) ![Qt](https://img.shields.io/badge/PySide-6%20%7C%202-41CD52?logo=qt&logoColor=white) [![3ds Max](https://img.shields.io/badge/also%20for-3ds%20Max-0696D7)](https://github.com/javibravo-vfx/StudioToolbar-max) [![Maya](https://img.shields.io/badge/also%20for-Maya-37A5CC)](https://github.com/javibravo-vfx/StudioToolbar-maya) [![Houdini](https://img.shields.io/badge/also%20for-Houdini-FF4713)](https://github.com/javibravo-vfx/StudioToolbar-houdini) [![Blender](https://img.shields.io/badge/also%20for-Blender-E87D0D?logo=blender&logoColor=white)](https://github.com/javibravo-vfx/StudioToolbar-blender)

Pipeline toolbar for Nuke: project / sequence / shot / department navigation, versioned open and
save, plates / renders / cameras import and Write outputs, with the same config, look and Setup
as [Studio Toolbar for MAX](https://github.com/javibravo-vfx/StudioToolbar-max), Maya, Houdini and Blender.

Nuke 14+ (PySide2 or PySide6, tested against PySide6 for Nuke 16/17) · version 0.4.3 · Author: Javi Bravo (VFX)

![Studio Toolbar for Nuke](docs/toolbar.png)

```
<root>/<prefix><PROJECT>/<SEQ>/<SHOT>/Comp/1_projects/<SHOT>_comp_v###.nk
                                     /Comp/2_prerenders · 3_review · 4_publish
                                     /_input/plates            plates
                                     /3D/<task>/3_publish      3D renders and cameras
e.g.  T:\VFX-MOR\010\MOR_010_0010\Comp\1_projects\MOR_010_0010_comp_v003.nk
```

## What's in the bar

| Control | What it does |
|---|---|
| **PROJECT / SEQ / SHOT / DEPT / TASK / TASK** | Dropdowns filled from disk. SEQ and SHOT use VFX Explorer-style filters (⚙ ▸ Nuke Setup; preset `[0-9]*` and `{project}_*`). DEPT lists every folder of the shot (Comp, DMP, 3D… — folders starting with `_` are left out). TASK turns on for departments with tasks (3D › 8_lighting). Changing shot keeps the dept and task when the new shot has them. |
| **+** | Creates Comp / DMP with their subfolders, a 3D task, or the plates folder. |
| **Folder** | Opens the shot, plates, 3D, the dept or any of its subfolders in the file browser. |
| **OPEN ▾** | File browser in the dept's scripts folder · ▾ recent versions. Opens in this Nuke (asks to save changes first), not in a new one. |
| **CLOSE** | Closes the script in this session (asks to save changes first). |
| **SAVE ▾** | Save dialog with the next version ready · ▾ saves it in one click. A script with its own description keeps it: `…_comp_keying_v004` → `…_comp_keying_v005`; otherwise `<shot>_comp_v###`. |
| **GET** | Fills the dropdowns from the open script. Turns amber when the script is in another shot. Runs by itself when a script is opened. |
| **IMPORT ▾** | Read nodes for the shot's plates (and their subfolders), prerenders and 3D renders (`3D/<task>/3_publish`), and the matchmove cameras / geo (`.abc` / `.fbx` as a Camera reading from file, `.nk` pasted). The first Read of a script also sets the script's frame range and format. |
| **SET WRITES** | Write nodes → the shot's folders (see below). |
| **SHOT NAME** | Names renders after the dropdowns instead of the script. |
| **Status** | Last action · click for the history (click a line to copy its path). |
| **⚙** | Toolbar size (Small by default, Normal, Large) in Nuke Setup · Pipeline Setup (shared with Max, Maya, Houdini and Blender) · Nuke Setup (filters, departments, plates) · *Nuke colors*: on (default) the bar takes Nuke's interface colors automatically, off it uses the Studio Toolbar / Max look. |

### SET WRITES

- Applies to the selected Writes, or to all of them if none is selected.
- **Version** = the open script's `_v###`. **Name** = the script's name without the version, or
  `<shot>_comp` with **SHOT NAME** on.
- exr / dpx / tif… → `4_publish/<name>_v###/<name>_v###_####.exr` (or `.####` with the Setup's dot separator).
- Writes with **pre** in their name (`Write_precomp_bg`) → `2_prerenders/<name>_precomp_bg_v###/…`.
- mov / mp4 Writes → `3_review/<name>_v###.mov`.
- Writes without a file type get the Nuke Setup's format (exr), and *create directories* is turned on.
- If that version already has renders it asks: **Overwrite / New version / Cancel**.

Subfolders are found by name, so other layouts work too: …project… = scripts, …prerender… =
prerenders, …review… = mov / dailies, …publish… = final renders.

## Install

1. Copy this repo to the studio share as `T:\.studio-toolbar\nuke\` (next to `max\`, `houdini\`…).
2. Add this line to `init.py` in your `.nuke` folder (create the file if it doesn't exist):
   ```python
   nuke.pluginAddPath("T:/.studio-toolbar/nuke")
   ```
   For the whole studio, set `NUKE_PATH=T:/.studio-toolbar/nuke` instead.
3. Restart Nuke. The toolbar appears at the top of the window.
   - Drag its handle (left edge) to move it to the bottom; it remembers where it was.
   - **Studio Toolbar ▸ Show / Hide Toolbar** in the menu bar. Hidden stays hidden on the next start.
   - Or dock it inside any pane: **Pane ▸ Studio Toolbar**.

The **Studio Toolbar** menu also has *Save Next Version*, *Set Writes* and both Setups, so you
can give them hotkeys (Edit ▸ Preferences ▸ Behaviors ▸ Shortcuts / the hotkey manager).

## Shared config

Everything lives in `~/.studio-toolbar/` and is shared with Max, Maya, Houdini and Blender:

| File | Contents |
|---|---|
| `pipeline_config.ini` | Root, prefix, tasks… (Pipeline Setup) plus `seq_show` / `seq_hide` / `shot_show` / `shot_hide` and the Nuke keys `nuke_depts`, `nuke_plates`, `nuke_render_ext` (Nuke Setup). Each toolbar keeps the keys it doesn't use. |
| `pipeline_presets.json` | Named Setup presets. |
| `pipeline_state.ini` | Last Project / Sequence / Shot, Nuke's dept and task, SHOT NAME and where the toolbar is docked. |

On a machine where the projects aren't under `T:`, set the environment variable `STM_ROOT` to the
folder that holds the `VFX-XXX` projects.

## Repository

```
menu.py                           Nuke entry point: menu, panel, toolbar
python/studiotoolbar_nuke.py      toolbar, open/save, import, SET WRITES, docking
python/stm_pipeline.py            shared pipeline rules (same module as Houdini / Maya / Blender)
python/stm_qt.py                  shared Qt look + Pipeline Setup dialog
dev/test_nuke.py                  tests without Nuke: fake nuke + real PySide6
dev/make_tree.py                  fake pipeline folder tree for the tests
```

Run the tests with `pip install PySide6-Essentials` then
`QT_QPA_PLATFORM=offscreen python dev/test_nuke.py`.

`stm_pipeline.py` and `stm_qt.py` are shared with the other toolbars; change them in all places together.
