# Changelog

## 0.8.1
- **Tools load wherever the toolbar's line is**: with it in `.nuke/menu.py` instead of `init.py`, the toolbar showed but
  its tools (Flare Lite Fast) didn't. Both work now; `init.py` is still the recommended place

## 0.8.0
- **Tools** — the toolbar loads every tool in its `tools` folder when Nuke starts (each one is a folder with an
  `addon.json`). **Studio Installer 0.7** installs and updates them in its new *Tools for Nuke* section; the first
  one is **Flare Lite Fast**. Updating the toolbar leaves that folder alone, and a tool that fails to load never stops Nuke

## 0.7.6
- **Lighting tasks get a `lightrig` folder**: `8_lighting/1_projects/` is now created with `textures, hdri, lightrig,
  import, refs, cache` — Light Rig (3ds Max) keeps each shot's lighting setup there, so it stays with the shot.
  A setup you already use gets `lightrig` added once to every task with *light* in its name (after `hdri`);
  nothing else in your folders changes (pipeline core 0.6.2)
- **New task folders** (defaults and Pipeline Setup ▸ Load example; tasks themselves unchanged):
  `1_matchmove` footage, scan, undistort, import · `2_model` textures, import, refs · `3_retopo` none ·
  `4_rigging` import · `5_shaders` textures, refs · `6_animation` cache, import · `7_fx` textures, cache ·
  `8_lighting` textures, hdri, lightrig, import, refs, cache. A setup you already saved keeps its folders
  (only `lightrig` is added); Load example brings the new ones

## 0.7.5
- **Factory defaults = the Load example structure**: departments in the order 3D · DMP · Comp and the
  folders inside each task: 1_matchmove textures, import, footage · 2–5 textures · 6_animation cache ·
  7_fx textures, cache · 8_lighting textures, hdri, import, refs, cache. Filters and prefix stay open.
- A toolbar already in use keeps its old task folders and department order (written once into
  `pipeline_config.ini`, `defaults_version: 3`); values already saved are kept as they are.

## 0.7.4
- **Load example** — new button in the Pipeline Setup footer, next to the presets (the *Example* preset
  is gone from the dropdown): fills every page with a ready-made studio setup — root `T:`, prefix `VFX-`,
  Sequence Show `[0-9]*` / Hide `3D, SOURCE, FOOTAGE, AUDIO, RENDER`, Shot Show `{project}_*` / Hide `_*`,
  departments 3D · DMP · Comp, tasks and the folders inside them (lighting: textures, hdri, import, refs,
  cache), snapshots and plates (`_input`). Applied with Save & Apply. The same setup as VFX Explorer's
  Load example.

## 0.7.3
- **Folder filters off by default**: no project prefix, and Sequence / Shot Show and Hide all
  empty — every folder in the root is a project and every folder is listed, so a studio with another layout
  always sees its files. The old defaults (`VFX-`, `[0-9]*`, `{project}_*`, `3D, SOURCE, FOOTAGE, AUDIO, RENDER`)
  are now the grey examples in the empty fields and the built-in **Example** preset
  (⚙ ▸ Pipeline Setup ▸ Preset ▸ Load, then Save & Apply).
- **Existing setups don't change**: a toolbar already used on this computer gets the old defaults written
  once into `pipeline_config.ini` for any value it never saved (`defaults_version: 2`); values already
  saved are kept as they are. Only new installs start with the open defaults.
- With no prefix, the project of a scene is the folder right under the root; `$RECYCLE.BIN`,
  `System Volume Information` and `.` folders are never projects.
- Pipeline core 0.6.0 (same `stm_pipeline.py` / `stm_qt.py` in every Studio Toolbar).

## 0.7.2 — no freezes
- A dead network root (NAS off, `T:` disconnected) no longer freezes Nuke at startup: the dropdowns stay
  empty, the status says *Root not reachable*, and a helper thread retries every 20 s.
- IMPORT ▾ reads only the newest 4 version folders of each task, one listing per folder (renders and
  cameras together) instead of every version twice — e.g. 59 listings instead of ~330 in a shot with
  8 tasks × 20 versions.
- The 1 s timer caches the department kind (an unknown department hit the disk every second).
- *Check for updates* asks GitHub in a helper thread; the daily check saves its state on the main thread.
- Folder listings use `os.scandir` (no extra disk call per entry on network drives).

## 0.7.1
- Pipeline Setup ▸ **Updates** (below Nuke): logo, version, repo and author, plus *Check for updates when
  Nuke starts*, **Check for updates** and **Update to x.y.z**. Studio Toolbar ▸ About… / Check for Updates…
  open it.

## 0.7.0
- **Updates**: once a day, when Nuke starts, it looks for a newer release on GitHub (in the background).
  If there is one, the status says *Update x.y.z available*; click it ▸ *Update to x.y.z…* downloads the
  release and replaces the toolbar's files (restart Nuke afterwards). Turn it off in ⚙ ▸ Nuke ▸ Updates.
- **About** (Studio Toolbar menu, or ⚙ ▸ Nuke ▸ About…): version, repo link and *Check for updates*.
- New logo; README in the style of the other apps, the full reference moved to `docs/USER-GUIDE.md`.

## 0.6.8
- Defaults = Wanka's setup, so a fresh install works like the studio's: task subfolders
  (1_matchmove: textures, import, footage · 6_animation / 7_fx: cache · 8_lighting: textures, hdri,
  import, refes, cache · the rest: textures), snapshots into `<review>/snapshots`, 3D snapshot names
  without the scene filename.

## 0.6.7
- IMPORT ▾: collapsed sections look like the other titles (same grey, weight and size), with just the ▸.

## 0.6.6
- IMPORT ▾ collapsed sections: a collapsed group or section is one line (`LOOK   (2) ▸`) that opens on hover.
  LOOK comes collapsed. Pipeline Setup ▸ Nuke ▸ IMPORT groups has a **Collapsed** column, and
  **Also collapsed** ticks for Plates, Prerenders, 3D renders and Cameras / geo.

## 0.6.5
- IMPORT ▾ groups: plates whose folder or name contains some words (any case) go under their own
  title right below Plates. Preset: **REFERENCES** (editref, refs, refe, art) and **LOOK**
  (look_files, look). Edit, add or turn them off in Pipeline Setup ▸ Nuke ▸ IMPORT groups.
- Groups also list LUT / CDL files (.cube, .3dl, .cdl, .cc…): a .cdl / .cc loads as OCIOCDLTransform,
  the rest as OCIOFileTransform.

## 0.6.4
- Output ▸ Save into: matched by the folder's name without its number in every department
  (`2_review` in 3D = `3_review` in Comp, or any other number).
- Output ▸ snapshot name parts: Nuke has its own (`nuke_snap_*`: Script filename + Node on by default);
  the 3D apps keep theirs (`snap_inc_*`), so changing one doesn't change the other.
- Frame examples with 1001 (`shot_v001_1001.exr`).

## 0.6.3
- Plates folder defaults to `_input` (one subfolder per take); IMPORT lists the takes inside it.
- Pipeline Setup ▸ Nuke: **Read opens in** / **Write opens in** — Shot (default) · current
  department / task · master folder · review · publish · plates. Write also has **Render path**
  (SET WRITES rules, the 0.5 behaviour). Replaces the two ticks of 0.5–0.6.
- Departments without tasks: the right panel is split like Tasks — subfolders with the master
  ticked (top) and the folders created **inside the master** (bottom, saved as `inner`).

## 0.6.2
- Pipeline Setup ▸ **Tasks** now holds everything about a department's tasks (Task folders page merged):
  Department selector · Tasks (+ resulting structure) · **Folders inside each task** (top half) ·
  **Inside <task> › <master>** (bottom half).
- **Master folder**: tick the scenes / scripts folder, whatever its name, in a department's
  subfolders (Departments) and in the folders inside each task (Tasks). Scripts go there and a
  task's subfolders are created inside it. Saved as `master`; for 3D it's `sub_projects`
  (review / publish found by name), so Max reads it as before.

## 0.6.1
- Pipeline Setup, VFX Explorer's model with the Setup's look:
  - **Departments** lists 3D too; each department has a **Has tasks** tick. Without tasks you edit
    its subfolders there; with tasks, its tasks and folders are on the next two pages.
  - **Tasks** and **Task folders** (was Folders) have a **Department** selector, so any department
    with tasks (not only 3D) gets its own tasks and task folders.
  - 3D keeps its tasks / folders in the classic keys, so Max and the other toolbars read them as before;
    3D can't be removed or renamed. Other departments are saved in `departments` (list format;
    the 0.5–0.6.0 formats are still read).
- Toolbar: DEPT follows the Setup's order; + creates tasks for any department with tasks;
  TASK / OPEN / SAVE / SET WRITES / snapshots work in them like in 3D.
- Fixed: Output ▸ Save into could jump to the first folder when the Setup opened.
- Fixed: a task's scenes subfolders didn't load when it was already the selected one.

## 0.6.0
- **One Pipeline Setup** (⚙ opens it directly; Nuke Setup is gone):
  Project (root, prefix, **folder filters**) · Departments (Comp, DMP… + **plates folder**) ·
  Tasks · Folders · Output · **Nuke** (new Reads / Writes, format for Writes, toolbar size, colors).
- Folder filters moved to the shared core (`stm_pipeline` 0.3.0): `seq_show` `[0-9]*`,
  `seq_exclude` (the old "Not sequences", now Sequence Hide), `shot_show` `{project}_*`,
  `shot_hide`. The defaults behave like before; empty Show = every folder.
- `stm_qt`: Departments and filters always on; optional `host_page` for an app's own page.
  Ready to copy to the Maya / Houdini toolbars.
- Plates folder saved as `plates_folder` (the 0.4–0.5 `nuke_plates` is still read).

## 0.5.1
- OPEN ▾ › **Recent scripts**: the last 10 scripts opened or saved in Nuke (any project / shot,
  also through File ▸ Open / Save), newest first with project › shot; picking one opens it and the
  dropdowns jump there. Below them, the versions of the current folder as before.

## 0.5.0
- Snapshot button (camera, next to the folder): renders the node in the active Viewer at the
  current frame, with the Viewer's display transform, to a JPG in Pipeline Setup ▸ Output's
  folder (its review role in Comp / DMP) with Max's name parts and `_v###`. Right-click: open the folder.
- New Writes already point to the shot (SET WRITES rules; untitled script → `<shot>_comp_v001`).
- R / Image ▸ Read opens the file browser in the current dept / task folder.
- File browser favorites: STM Shot · STM Plates · STM Here, updated with the dropdowns.
- Pipeline Setup: new **Departments** page between Project and Tasks (Comp, DMP… and their
  subfolders), saved as `departments` in the shared config. Opt-in in `stm_qt`, so the other
  toolbars' Setup is unchanged. Nuke Setup keeps filters, plates, new Reads / Writes and size.

## 0.4.3
- Layout as in 0.4.0, placed over the Viewer panel: PIPELINE starts where Nuke's left toolbar
  icons end (the Viewer's left edge) and status + ⚙ end where the Viewer ends. Measured when Nuke
  starts and when the window is resized only (no Viewer → 40 px from the left).

## 0.4.0
- CLOSE button: closes the script in this session (Save / Don't save / Cancel when it has changes).
- Layout: dropdowns grow with the window up to a cap, with › between them; status and ⚙ pinned
  to the right edge.
- Size: Small by default (one point under Nuke's text, 10% more compact); Normal / Large in
  ⚙ ▸ Nuke Setup (the toolbar rebuilds itself).

## 0.3.0
- Sequence / shot filters like VFX Explorer (Show / Hide, wildcards, `{project}`), preset to
  `[0-9]*` and `{project}_*`; editable in ⚙ ▸ Nuke Setup (saved in the shared config).
- DEPT lists every folder of the shot (Comp, DMP, 3D…, not `_input`); new TASK dropdown for
  departments with tasks (3D › 8_lighting): open / save / SET WRITES work there too
  (`<shot>_lighting_v###.nk`, renders → `3D/8_lighting/3_publish`).
- Changing shot keeps the dept and the task when the new shot has them; GET picks dept + task.
- + also creates 3D tasks. Comp Setup renamed Nuke Setup.

## 0.2.0
- Takes Nuke's interface colors automatically (from the palette Nuke sets; Nuke 17 greys as fallback).
  ⚙ ▸ *Nuke colors* off → Studio Toolbar / Max look.

## 0.1.0
- Toolbar on Nuke's main window (top, can be dragged to the bottom) or as a panel (Pane ▸ Studio Toolbar).
- PROJECT / SEQ / SHOT / DEPT dropdowns with the shared config and last selection.
- + creates Comp / DMP (with subfolders) and the plates folder · folder menu.
- OPEN ▾ / SAVE ▾ with versions (keeps the script's description when versioning up), GET.
- IMPORT ▾: plates, prerenders, 3D renders (Read nodes) and matchmove cameras (.abc / .fbx / .nk).
  The first Read sets the script's frame range and format.
- SET WRITES + SHOT NAME: publish / prerenders ('pre' in the Write name) / review (mov),
  version from the script, Overwrite / New version when renders exist.
- ⚙ Pipeline Setup (shared) and Comp Setup (Nuke-only keys in the same config file).
