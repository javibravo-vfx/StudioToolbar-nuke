# Changelog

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
