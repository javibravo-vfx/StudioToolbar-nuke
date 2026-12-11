# -*- coding: utf-8 -*-
"""
Studio Toolbar for NUKE — pipeline navigation for comp
Author: Javi Bravo (VFX)

Same folder rules, config, look and Setup dialog as Studio Toolbar for MAX / Maya / Houdini /
Blender (~/.studio-toolbar/pipeline_config.ini, pipeline_presets.json and pipeline_state.ini).
Comp lives next to 3D inside each shot:

    <root>/<prefix><PROJECT>/<SEQ>/<SHOT>/Comp/1_projects/<SHOT>_comp_v###.nk
                                          /Comp/2_prerenders · 3_review · 4_publish
                                          /_input/<take>          (plates)
                                          /3D/<task>/3_publish    (3D renders, cameras)

  PROJECT / SEQ / SHOT / DEPT / TASK   dropdowns (DEPT = every shot folder, TASK for 3D…)
  +                  create the dept folder with its subfolders
  folder             open shot / dept / subfolders in the file browser
  OPEN ▾             browse the dept's scripts · arrow: recent versions
  SAVE ▾             save dialog with the next version · arrow: one-click next version
  GET                fill the dropdowns from the open script (amber when they differ)
  IMPORT ▾           plates, prerenders, 3D renders and cameras of the shot
  SET WRITES         Write nodes → publish / prerenders / review, version from the script
  SHOT NAME          name renders after the dropdowns instead of the script
  ⚙                  Pipeline Setup (shared) + its Nuke page

Docks as a real toolbar on Nuke's main window (top by default, can be dragged to any edge),
or as a panel (Pane ▸ Studio Toolbar).
"""

import os, re, sys, json

try:
    from PySide6 import QtWidgets, QtCore, QtGui
except ImportError:                                  # Nuke ≤ 15
    from PySide2 import QtWidgets, QtCore, QtGui

import nuke

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stm_pipeline as P
import stm_qt as Q
import stm_update as U

VERSION = "0.7.2"
PLUGIN_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))     # the folder with menu.py
ICON = os.path.join(PLUGIN_ROOT, "assets", "icon256.png")
NK_EXTS = (".nk",)
STATUS_WIDEST = "Writes set v003 · 12 nodes (selected)"

IMG_EXTS = (".exr", ".dpx", ".cin", ".tif", ".tiff", ".png", ".jpg", ".jpeg", ".tga", ".hdr", ".psd")
MOV_EXTS = (".mov", ".mp4", ".mxf", ".avi")
CAM_EXTS = (".abc", ".fbx", ".nk")
LUT_EXTS = (".cube", ".cdl", ".cc", ".ccc", ".3dl", ".csp", ".spi1d", ".spi3d", ".lut", ".clf")
CDL_EXTS = (".cdl", ".cc", ".ccc")
MOVIE_TYPES = ("mov", "mov64", "ffmpeg", "mp4", "mxf")
EXT_OF = {"jpeg": "jpg", "tiff": "tif", "targa": "tga", "cineon": "cin"}

# ── Nuke-only keys in the shared pipeline_config.ini (the other toolbars keep them) ─
NUKE_DEFAULTS = {
    "nuke_render_ext": "exr",
    "nuke_import_groups_on": True,    # IMPORT ▾: plates matching some words go under their own title
    "nuke_import_groups": json.dumps([
        {"title": "REFERENCES", "words": ["editref", "refs", "refe", "art"], "collapsed": False},
        {"title": "LOOK", "words": ["look_files", "look"], "collapsed": True},
    ]),
    "nuke_import_collapsed": "",      # built-in IMPORT sections shown collapsed: Plates, Prerenders…
    "nuke_check_updates": True,       # once a day, look for a newer release on GitHub
    "nuke_read_start": "shot",        # where R's file browser opens (see START_PLACES)
    "nuke_write_start": "shot",       # where a new Write's file browser opens, or "render" = SET WRITES path
}

def ncfg(key):
    return P.cfg().get(key, NUKE_DEFAULTS[key])

def nuke_depts():
    """Departments without tasks as {name: [folders]} (Pipeline Setup ▸ Departments)."""
    return {d["name"]: d["folders"] for d in P.departments() if not d["has_tasks"]}

START_PLACES = (("shot", "Shot folder"), ("here", "Current department / task"),
                ("master", "Master folder (scenes / scripts)"), ("review", "Review folder"),
                ("publish", "Publish folder"), ("plates", "Plates folder (takes)"))

# Snapshot name parts for Nuke (Pipeline Setup ▸ Output) — separate from the 3D apps' snap_inc_* keys
SNAP_KEYS = {"file": "nuke_snap_script", "shot": "nuke_snap_shot", "task": "nuke_snap_task", "view": "nuke_snap_node"}

def folder_stem(name):
    """'2_review' → 'review': a folder's name without its leading number."""
    return re.sub(r"^\d+[\s._-]*", "", str(name or "")).lower()

def ncfg_bool(key):
    v = ncfg(key)
    return v if isinstance(v, bool) else str(v).lower() not in ("false", "0", "no", "")

ROLES = {
    "projects":   ("project", "script", "work"),
    "prerenders": ("prerender", "precomp", "pre_render"),
    "review":     ("review", "daily", "dailies"),
    "publish":    ("publish", "final", "output", "delivery"),
}

def dept_kind(dept_dir, dept):
    """'task': the dept holds tasks (3D/8_lighting/1_projects) · 'stage': it goes straight to its
    work folders (Comp/1_projects, DMP/2_review)."""
    d = P.department(dept)
    if d is not None: return "task" if d["has_tasks"] else "stage"       # from Pipeline Setup
    kids = P.listdirs(dept_dir) if dept_dir else []
    if any(find_role([k], r) for k in kids for r in ROLES): return "stage"
    return "task" if kids else "stage"

def find_role(subs, role):
    """The subfolder that plays a role, by name (1_projects → projects, 4_publish → publish)."""
    for s in subs:
        low = s.lower()
        if any(k in low for k in ROLES[role]):
            return s
    return None


# ── Nuke helpers ──────────────────────────────────────────────────────────────
def _fwd(p):
    return p.replace("\\", "/") if p else p

def _script_path():
    try:
        n = nuke.root().name()
    except Exception:
        return ""
    return "" if (not n or n == "Root") else n

def _main_window():
    app = QtWidgets.QApplication.instance()
    if app is None: return None
    wins = [w for w in app.topLevelWidgets() if isinstance(w, QtWidgets.QMainWindow)]
    for w in wins:                                  # Nuke's own window first
        if w.metaObject().className().startswith("Foundry"):
            return w
    return wins[0] if wins else None

# ── recent scripts (any project / shot), kept in pipeline_state.ini ───────────
RECENT_MAX, RECENT_SHOWN = 20, 10

def recent_scripts():
    v = P.load_state().get("nuke_recent", [])
    return [str(x) for x in v] if isinstance(v, list) else []

def add_recent(path):
    if not path or not str(path).lower().endswith(".nk"): return
    path = os.path.normpath(path)
    key = os.path.normcase(path)
    lst = [path] + [p for p in recent_scripts() if os.path.normcase(os.path.normpath(p)) != key]
    P.save_state({"nuke_recent": lst[:RECENT_MAX]})

def parse_script(path):
    """…/<prefix>XXX/seq/shot/<dept>/… → dict(project, seq, shot, dept) or None."""
    pfx = P.prefix()
    parts = [p for p in str(path or "").replace("\\", "/").split("/") if p]
    idx = next((i for i, p in enumerate(parts) if p.startswith(pfx) and len(p) > len(pfx)), None)
    if idx is None or len(parts) <= idx + 2: return None
    return {"project": parts[idx][len(pfx):], "seq": parts[idx + 1], "shot": parts[idx + 2],
            "dept": parts[idx + 3] if len(parts) > idx + 4 else "",
            "task": parts[idx + 4] if len(parts) > idx + 5 else ""}

def same_place(a, b, keys=("project", "seq", "shot", "dept", "task")):
    if not a or not b: return False
    return all(str(a.get(k) or "").lower() == str(b.get(k) or "").lower() for k in keys)

def _existing(parent, name):
    """Folder as it exists on disk (any case) or the template name."""
    low = name.lower()
    for d in P.listdirs(parent):
        if d.lower() == low: return d
    return name

MAX_VERSIONS = 4          # IMPORT ▾ reads only the newest version folders of each task

_FRAME = re.compile(r"^(.*?)(\d+)(\.[A-Za-z0-9]+)$")

def _scan(folder):
    """One listing of a folder → (file names, sequences + movies [(label, nuke_text)]).
    nuke_text is what Read's file knob takes ('…/plate.####.exr 1001-1100')."""
    try:
        with os.scandir(folder) as it:
            names = [e.name for e in it if not e.name.startswith(".") and e.is_file()]
    except OSError:
        return [], []
    seqs, singles = {}, []
    for n in names:
        low = n.lower()
        if low.endswith(MOV_EXTS):
            singles.append(n); continue
        if not low.endswith(IMG_EXTS): continue
        m = _FRAME.match(n)
        if not m:
            singles.append(n); continue
        key = (m.group(1), len(m.group(2)), m.group(3))
        seqs.setdefault(key, []).append(int(m.group(2)))
    out = []
    for (head, pad, ext), frames in seqs.items():
        if len(frames) == 1:
            singles.append(f"{head}{frames[0]:0{pad}d}{ext}"); continue
        label = f"{head}{'#' * pad}{ext} {min(frames)}-{max(frames)}"
        out.append((label, _fwd(os.path.join(folder, head + '#' * pad + ext)) + f" {min(frames)}-{max(frames)}"))
    out += [(n, _fwd(os.path.join(folder, n))) for n in singles]
    out.sort(key=lambda e: e[0].lower())
    return names, out

def _seq_entries(folder):
    """Image sequences and movies in a folder: [(label, nuke_text)]."""
    if not folder: return []
    return _scan(folder)[1]

def _lut_entries(folder):
    """LUT / CDL files in a folder: [(label, path)]."""
    try:
        names = sorted(os.listdir(folder), key=str.lower)
    except OSError:
        return []
    return [(n, _fwd(os.path.join(folder, n))) for n in names
            if n.lower().endswith(LUT_EXTS) and os.path.isfile(os.path.join(folder, n))]

IMPORT_SECTIONS = ("Plates", "Prerenders", "3D renders", "Cameras / geo")

def _groups_raw():
    raw = ncfg("nuke_import_groups")
    try:
        data = json.loads(raw) if isinstance(raw, str) else raw
        return [g for g in data or [] if isinstance(g, dict)]
    except Exception:
        return []

def import_groups():
    """[(TITLE, [words])] from Pipeline Setup ▸ Nuke ▸ IMPORT groups ([] when turned off)."""
    if not ncfg_bool("nuke_import_groups_on"): return []
    out = [(str(g.get("title", "")).strip(), [str(w).strip().lower() for w in g.get("words", []) if str(w).strip()])
           for g in _groups_raw()]
    return [(t, w) for t, w in out if t and w]

def collapsed_sections():
    """Titles shown collapsed in IMPORT ▾ (lower case): ticked groups + ticked built-in sections."""
    out = {str(g.get("title", "")).strip().lower() for g in _groups_raw() if g.get("collapsed")}
    out |= {x.strip().lower() for x in str(ncfg("nuke_import_collapsed") or "").split(",") if x.strip()}
    return out

def group_of(text, groups):
    """First group whose words appear in text (case-insensitive), else None."""
    low = str(text).lower()
    return next((t for t, words in groups if any(w in low for w in words)), None)

def _version_of(path):
    m = re.search(r"_v(\d+)\.[^.]+$", os.path.basename(path or ""))
    return (int(m.group(1)), len(m.group(1))) if m else (None, 3)


# ── theme: Nuke's own colors (default) or the Max look ────────────────────────
NUKE_FALLBACK = {"bg": "#232323", "input": "#1b1b1b", "text": "#c8c8c8", "sel": "#c26a1c"}
_MAX_LOOK = {k: getattr(Q, k) for k in ("MX_BG", "MX_BG_BTN_HO", "MX_BG_BTN_PR", "MX_BG_INPUT", "MX_BORDER",
                                        "MX_BORDER_HI", "MX_TEXT", "MX_TEXT_DIM", "MX_SEP", "MX_SEL_BG")}

def theme_mode():
    return P.load_state().get("nuke_theme", "nuke")

def nuke_palette():
    """Colors of Nuke's interface, from the Qt palette Nuke sets (follows the user's
    Appearance prefs). Falls back to Nuke 17's greys if the palette isn't a dark one."""
    app = QtWidgets.QApplication.instance()
    pal = app.palette() if app else None
    C = QtGui.QColor
    if pal is not None and pal.color(QtGui.QPalette.Window).lightness() < 110:
        bg, inp = pal.color(QtGui.QPalette.Window), pal.color(QtGui.QPalette.Base)
        text, sel = pal.color(QtGui.QPalette.WindowText), pal.color(QtGui.QPalette.Highlight)
        if abs(inp.lightness() - bg.lightness()) > 40 or inp.lightness() > bg.lightness():
            inp = bg.darker(125)                       # a Base that doesn't look like Nuke's fields
    else:
        bg, inp = C(NUKE_FALLBACK["bg"]), C(NUKE_FALLBACK["input"])
        text, sel = C(NUKE_FALLBACK["text"]), C(NUKE_FALLBACK["sel"])
    def mix(a, b, t):
        return C(int(a.red() + (b.red() - a.red()) * t), int(a.green() + (b.green() - a.green()) * t),
                 int(a.blue() + (b.blue() - a.blue()) * t))
    n = lambda c: c.name()
    return {"bg": n(bg), "input": n(inp), "text": n(text), "dim": n(mix(text, bg, 0.42)),
            "btn": n(bg.lighter(135)), "btn_ho": n(bg.lighter(170)), "btn_pr": n(bg.darker(130)),
            "border": n(bg.lighter(175)), "border_hi": n(bg.lighter(250)), "sep": n(bg.lighter(200)),
            "menu": n(bg.darker(108)), "sel": n(sel), "sel_text": n(pal.color(QtGui.QPalette.HighlightedText))
            if pal is not None and pal.color(QtGui.QPalette.Window).lightness() < 110 else "#ffffff"}

def apply_theme():
    """Set the shared look's colors for this Nuke session; returns extra CSS for the
    few colors stm_qt hardcodes (buttons, menus, checkbox)."""
    if theme_mode() != "nuke":
        for k, v in _MAX_LOOK.items(): setattr(Q, k, v)
        return ""
    c = nuke_palette()
    Q.MX_BG, Q.MX_BG_INPUT, Q.MX_TEXT, Q.MX_TEXT_DIM = c["bg"], c["input"], c["text"], c["dim"]
    Q.MX_BG_BTN_HO, Q.MX_BG_BTN_PR, Q.MX_SEP, Q.MX_SEL_BG = c["btn_ho"], c["btn_pr"], c["sep"], c["sel"]
    Q.MX_BORDER, Q.MX_BORDER_HI = c["border"], c["border_hi"]
    return f"""
QPushButton#action_btn, QToolButton#action_btn {{ background-color: {c['btn']}; }}
QPushButton#action_btn:hover, QToolButton#action_btn:hover {{ background-color: {c['btn_ho']}; }}
QToolButton#action_btn::menu-button:hover {{ background-color: {c['btn_ho']}; }}
QToolButton#mini_btn, QToolButton#mini_del {{ background-color: {c['btn']}; }}
QToolButton#mini_btn:hover {{ background-color: {c['btn_ho']}; }}
QComboBox QAbstractItemView {{ background-color: {c['menu']}; }}
QMenu {{ background-color: {c['menu']}; }}
QMenu::item:selected {{ color: {c['sel_text']}; }}
QCheckBox::indicator:checked {{ background-color: {c['sel']}; }}
QToolTip {{ background-color: {c['menu']}; }}
"""

# ── size: Small (default) is one point under Nuke's text and 10% more compact ──────
SIZES = {"small": (-1, 0.9), "normal": (0, 1.0), "large": (1, 1.1)}

def size_mode():
    v = P.load_state().get("nuke_ui_size", "small")
    return v if v in SIZES else "small"

def apply_size():
    """Scale for every size in the bar (stm_qt.S) + the font size in points."""
    delta, k = SIZES[size_mode()]
    Q.set_scale(lambda px, k=k: px * k)
    app = QtWidgets.QApplication.instance()
    f = app.font() if app else QtGui.QFont()
    pt = f.pointSizeF()
    if pt <= 0:                                   # font set in pixels
        pt = f.pixelSize() * 0.75
    return max(6.0, pt + delta)

def toolbar_css():
    pt = apply_size()
    extra = apply_theme()
    chev = f"\nQLabel#chev {{ color: {Q.MX_TEXT_DIM}; padding: 0 {Q.S(1)}px {Q.S(2)}px {Q.S(1)}px; }}"
    font = chev + (f"\nQWidget#stm_root, QWidget#stm_root QWidget, QMenu, QComboBox QAbstractItemView, QToolTip "
            f"{{ font-size: {pt:g}pt; }}\n")
    return Q.toolbar_style() + extra + font


class StudioToolbarNuke(QtWidgets.QWidget):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("stm_root")
        self.setAttribute(QtCore.Qt.WA_StyledBackground, True)
        self.setStyleSheet(toolbar_css())
        self.state = P.load_state()
        self._status_log = []
        self._base = P.pipeline_base(_script_path() or None)
        self._build_ui()
        if not self.get_from_file(quiet=True):
            self._populate_projects()
        nuke.addOnScriptLoad(self._on_script_load)
        nuke.addOnScriptSave(self._on_script_save)
        self._timer = QtCore.QTimer(self)
        self._timer.timeout.connect(self._update_attention)
        self._timer.start(1000)
        self._update_attention()

    # ── UI ────────────────────────────────────────────────────────────────────
    def _build_ui(self):
        outer = QtWidgets.QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0); outer.setSpacing(0)
        row_w = QtWidgets.QWidget()
        L = QtWidgets.QHBoxLayout(row_w)
        L.setContentsMargins(Q.S(14), Q.S(3), Q.S(14), Q.S(3)); L.setSpacing(Q.S(3))
        self._lay = L
        outer.addStretch(1); outer.addWidget(row_w); outer.addStretch(1)

        self.pipeline_lbl = Q.section_label("PIPELINE")
        L.addWidget(self.pipeline_lbl); L.addSpacing(Q.S(8))
        # (min width, max width, stretch): they grow with the window up to a cap
        sizes = {"project": (90, 170, 2), "seq": (70, 130, 2), "shot": (150, 340, 5),
                 "dept": (88, 130, 2), "task": (110, 190, 3)}
        tips = {"project": "Project", "seq": "Sequence / episode folder", "shot": "Shot",
                "dept": "Department: the folders inside the shot (Comp, 3D, DMP…)",
                "task": "Task, for departments that have them (3D › 8_lighting…)"}
        self._combo_sizes = []
        for n, key in enumerate(("project", "seq", "shot", "dept", "task")):
            lo, hi, stretch = sizes[key]
            cb = Q.combo(lo, tips[key])
            cb.setMinimumWidth(Q.S(lo)); cb.setMaximumWidth(Q.S(hi))
            cb.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)
            self._combo_sizes.append((cb, Q.S(lo), Q.S(hi)))
            setattr(self, key + "_cb", cb)
            if n:
                chev = QtWidgets.QLabel("›"); chev.setObjectName("chev")
                L.addWidget(chev)
            L.addWidget(cb, stretch * 10)          # dropdowns reach their cap first
        self.task_cb.setPlaceholderText("—")
        L.addSpacing(Q.S(4))
        self.add_btn = Q.mini_btn("plus", "Create the department folder (with its subfolders) in this shot")
        self.add_btn.clicked.connect(self._show_dept_menu)
        self.folder_btn = Q.mini_btn("folder", "Open shot / department folders in the file browser")
        self.folder_btn.clicked.connect(self._show_folder_menu)
        self.snap_btn = Q.mini_btn("camera", "Snapshot — renders the node in the active Viewer (with the Viewer's colors)\n"
                                             "to a JPG in the folder set in Pipeline Setup ▸ Output\n"
                                             "Right-click: open the snapshots folder")
        self.snap_btn.clicked.connect(self.snapshot)
        self.snap_btn.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.snap_btn.customContextMenuRequested.connect(self._snap_menu)
        L.addWidget(self.add_btn); L.addSpacing(Q.S(2)); L.addWidget(self.folder_btn)
        L.addSpacing(Q.S(2)); L.addWidget(self.snap_btn)

        Q.section_sep(L)
        self.open_btn, self._open_menu = Q.split_btn(
            "OPEN", "OPEN — browse the scripts of this shot\n▾ recent versions")
        self.open_btn.clicked.connect(self.open_dialog)
        self._open_menu.aboutToShow.connect(self._fill_open_menu)
        self.save_btn, self._save_menu = Q.split_btn(
            "SAVE", "SAVE — save dialog with the next version pre-filled\n▾ save the next version in one click")
        self.save_btn.clicked.connect(self.save_dialog)
        self._save_menu.aboutToShow.connect(self._fill_save_menu)
        self.close_btn = QtWidgets.QPushButton("CLOSE")
        self.close_btn.setObjectName("reset_btn"); self.close_btn.setFixedHeight(Q.H())
        self.close_btn.setToolTip("CLOSE — close the script (asks to save changes first)")
        self.close_btn.setCursor(QtGui.QCursor(QtCore.Qt.PointingHandCursor))
        self.close_btn.clicked.connect(self.close_script)
        self.get_btn = Q.action_btn("GET", self._GET_TIP)
        self.get_btn.clicked.connect(lambda: self.get_from_file())
        self.import_btn = QtWidgets.QToolButton()
        self.import_btn.setObjectName("action_btn"); self.import_btn.setText("IMPORT")
        self.import_btn.setFixedHeight(Q.H())
        self.import_btn.setPopupMode(QtWidgets.QToolButton.InstantPopup)
        self.import_btn.setToolTip("IMPORT — Read nodes for the shot's plates, prerenders and 3D renders,\n"
                                   "and the matchmove cameras")
        self.import_btn.setCursor(QtGui.QCursor(QtCore.Qt.PointingHandCursor))
        self.import_btn.setStyleSheet(
            f"QToolButton::menu-indicator {{ image: url({Q.icon_url('arrow_down')}); width: {Q.S(9)}px;"
            f" height: {Q.S(9)}px; subcontrol-origin: padding; subcontrol-position: center right; right: {Q.S(5)}px; }}")
        self._import_menu = QtWidgets.QMenu(self.import_btn)
        # collapsed sections are 'checked' submenus: same grey, weight and size as the titles
        self._import_menu.setStyleSheet(
            "QMenu::item:checked { color: #6a6a6a; } "
            f"QMenu::item:checked:selected {{ color: {Q.MX_TEXT_DIM}; }} "
            "QMenu::indicator { width: 0px; height: 0px; image: none; }")
        self._import_menu.aboutToShow.connect(self._fill_import_menu)
        self.import_btn.setMenu(self._import_menu)
        self.writes_btn = Q.action_btn("SET WRITES", self._WRITES_TIP)
        self.writes_btn.clicked.connect(self.set_writes)
        self.shotname_chk = QtWidgets.QCheckBox("SHOT NAME")
        self.shotname_chk.setFixedHeight(Q.H())
        self.shotname_chk.setToolTip(
            "SET WRITES naming\n"
            "  ON  → renders named after the dropdowns:  shot_comp_v###\n"
            "  OFF → renders named after the open script\n"
            "The version always comes from the script.")
        self.shotname_chk.setChecked(bool(self.state.get("render_shot_name", False)))
        self.shotname_chk.toggled.connect(lambda on: P.save_state({"render_shot_name": bool(on)}))
        for b in (self.open_btn, self.save_btn, self.close_btn):
            L.addWidget(b); L.addSpacing(Q.S(4))
        Q.section_sep(L)
        for b in (self.get_btn, self.import_btn, self.writes_btn):
            L.addWidget(b); L.addSpacing(Q.S(4))
        L.addSpacing(Q.S(4)); L.addWidget(self.shotname_chk)

        L.addStretch(1)                            # status + ⚙ at the right end
        Q.section_sep(L)
        self.status_lbl = QtWidgets.QLabel()
        self.status_lbl.setObjectName("status_lbl"); self.status_lbl.setTextFormat(QtCore.Qt.RichText)
        self.status_lbl.setCursor(QtGui.QCursor(QtCore.Qt.PointingHandCursor))
        self.status_lbl.mousePressEvent = lambda e: self._show_status_log()
        self.status_lbl.ensurePolished()
        fm = self.status_lbl.fontMetrics()
        self._status_text_w = fm.horizontalAdvance(STATUS_WIDEST)
        self.status_lbl.setFixedWidth(self._status_text_w + fm.horizontalAdvance("●  ") + Q.S(8))
        L.addWidget(self.status_lbl)
        L.addSpacing(Q.S(8))
        self.setup_btn = Q.mini_btn("gear", "Pipeline Setup — project, folder filters, departments, tasks, output and Nuke settings\n(shared with Max, Maya, Houdini and Blender)")
        self.setup_btn.clicked.connect(self.open_setup)
        L.addWidget(self.setup_btn)
        for ms in (0, 500, 2000):                  # once Nuke's panels are laid out
            QtCore.QTimer.singleShot(ms, self.fit_to_viewer)
        self._paint_status("Ready", Q.C_DIM)

        self.project_cb.currentTextChanged.connect(lambda _: self._populate_sequences())
        self.seq_cb.currentTextChanged.connect(lambda _: self._populate_shots())
        self.shot_cb.currentTextChanged.connect(lambda _: self._populate_depts())
        self.dept_cb.currentTextChanged.connect(lambda _: self._populate_tasks())
        self.task_cb.currentTextChanged.connect(lambda _: self._remember())

    # ── layout: from the end of Nuke's left toolbar to the end of the Viewer panel ──
    def _viewer_widget(self):
        """Nuke's Viewer panel in this window (the biggest visible one)."""
        best, found = 0, None
        app = QtWidgets.QApplication.instance()
        for w in (app.allWidgets() if app else []):
            try:
                if not w.windowTitle().startswith("Viewer") or w.isWindow() or not w.isVisible() \
                        or w.window() is not self.window():
                    continue
            except RuntimeError:
                continue
            if w.width() * w.height() > best:
                found, best = w, w.width() * w.height()
        return found

    def fit_to_viewer(self):
        """Bar margins = the Viewer panel's left and right edges, so PIPELINE starts where the
        icons of the left toolbar end and ⚙ ends where the Viewer ends. Only measured when Nuke
        starts and when the window is resized — it doesn't follow panel changes on its own."""
        try:
            left, right = Q.S(40), Q.S(14)             # no Viewer: clear of the left toolbar
            v = self._viewer_widget()
            if v is not None:
                x0 = self.mapFromGlobal(v.mapToGlobal(QtCore.QPoint(0, 0))).x()
                x1 = x0 + v.width()
                if 0 <= x0 < self.width() * 0.5 and self.width() * 0.5 < x1 <= self.width() + 2:
                    left, right = x0 + Q.S(6), max(Q.S(6), self.width() - x1 + Q.S(6))
            m = self._lay.contentsMargins()
            if (m.left(), m.right()) != (left, right):
                self._lay.setContentsMargins(left, m.top(), right, m.bottom())
        except RuntimeError:
            pass

    def resizeEvent(self, e):
        super().resizeEvent(e)
        QtCore.QTimer.singleShot(0, self.fit_to_viewer)

    _GET_TIP = "GET — fills Project / Sequence / Shot / Dept / Task from the open script's folder"
    _WRITES_TIP = ("SET WRITES — point Write nodes to the shot's folders, version from the script:\n"
                   "  exr / dpx / tif…    publish / <name>_v### / <name>_v###_####.exr\n"
                   "  names with 'pre'     prerenders / <name>_<write>_v### / …\n"
                   "  mov / mp4           review / <name>_v###.mov\n"
                   "Applies to the selected Writes, or to all of them if none is selected.\n"
                   "Asks before overwriting existing renders.")

    # ── status ────────────────────────────────────────────────────────────────
    def _paint_status(self, text, color, detail=None):
        fm = self.status_lbl.fontMetrics()
        shown = fm.elidedText(text, QtCore.Qt.ElideRight, self._status_text_w)
        esc = shown.replace("&", "&amp;").replace("<", "&lt;")
        self.status_lbl.setText(f'<span style="color:{color}">●</span>&nbsp;{esc}')
        self.status_lbl.setToolTip("\n".join(x for x in (text, detail) if x) + "\n\nClick for history")

    def _set_status(self, text, color=None, detail=None):
        self._paint_status(text, color or Q.C_DIM, detail)
        self._status_log.insert(0, (QtCore.QTime.currentTime().toString("HH:mm:ss"), text, detail or ""))
        del self._status_log[25:]

    def _show_status_log(self):
        self._status_menu().exec(QtGui.QCursor.pos())

    def _status_menu(self):
        m = QtWidgets.QMenu(self)
        if _UPDATE["info"]:
            v = _UPDATE["info"]["version"]
            m.addAction(Q.mini_icon("refresh"), f"Update to {v}…").triggered.connect(lambda: update_now(self))
            m.addSeparator()
        if not self._status_log:
            m.addAction("No actions yet").setEnabled(False)
        else:
            Q.menu_header(m, "Last actions — click to copy the path")
        for when, text, detail in self._status_log:
            a = m.addAction(f"{when}   {text}" + (f"      {detail}" if detail else ""))
            if detail:
                a.triggered.connect(lambda c=False, d=detail: QtWidgets.QApplication.clipboard().setText(d))
        return m

    # ── selection ─────────────────────────────────────────────────────────────
    def sel(self):
        return (self.project_cb.currentText(), self.seq_cb.currentText(),
                self.shot_cb.currentText(), self.dept_cb.currentText())

    def task(self):
        return self.task_cb.currentText() if self.task_cb.isEnabled() else ""

    def _remember(self):
        p, s, sh, d = self.sel()
        if p:
            st = {"project": p, "sequence": s, "shot": sh, "nuke_dept": d}
            if self.task(): st["nuke_task"] = self.task()      # a Comp shot doesn't forget the 3D task
            P.save_state(st); self.state.update(st)
        self._update_favorites()

    FAVS = ("STM Shot", "STM Plates", "STM Here")

    def _update_favorites(self):
        """Favorites in Nuke's file browser: the shot, its plates and the current dept / task."""
        try:
            d = self._dirs()
        except Exception:
            return
        for name, path in zip(self.FAVS, (d["shot"], d["plates"], d["work"] or d["dept"])):
            try:
                nuke.removeFavoriteDir(name)
            except Exception:
                pass
            if path and os.path.isdir(path):
                try:
                    nuke.addFavoriteDir(name, _fwd(path) + "/", nuke.IMAGE | nuke.SCRIPT | nuke.GEO,
                                        tooltip=_fwd(path))
                except Exception:
                    pass

    @staticmethod
    def _fill(cb, items, wanted=None):
        cb.blockSignals(True)
        cb.clear(); cb.addItems(items)
        hit = next((i for i in items if wanted and i.lower() == wanted.lower()), None)
        if hit: cb.setCurrentText(hit)
        cb.setEnabled(bool(items))
        cb.blockSignals(False)

    def _populate_projects(self):
        if not P.reachable(self._base, 3.0):                # dead network drive: don't freeze Nuke
            for cb in (self.project_cb, self.seq_cb, self.shot_cb, self.dept_cb, self.task_cb):
                self._fill(cb, [])
            self._set_status("Root not reachable", Q.C_WARN, f"{_fwd(self._base)} — retrying every 20 s")
            self._wait_for_root()
            return
        self._fill(self.project_cb, P.list_projects(self._base), self.state.get("project"))
        self._populate_sequences()

    def _wait_for_root(self):
        """Check the root in a helper thread every 20 s; fill the dropdowns when it answers."""
        if getattr(self, "_root_timer", None) is None:
            self._root_notifier = _Notifier()
            self._root_notifier.found.connect(self._root_back)
            self._root_timer = QtCore.QTimer(self); self._root_timer.setInterval(20000)
            self._root_timer.timeout.connect(self._probe_root)
        self._root_timer.start()

    def _probe_root(self):
        import threading
        base, note = self._base, self._root_notifier
        def work():
            if P.reachable(base, 15.0):
                try: note.found.emit(base)
                except RuntimeError: pass
        threading.Thread(target=work, daemon=True).start()

    def _root_back(self, base):
        try:
            self._root_timer.stop()
            if base == self._base:
                self._populate_projects(); self._set_status("Root back online", Q.C_OK, _fwd(base))
        except RuntimeError:
            pass

    def _populate_sequences(self):
        self._fill(self.seq_cb, P.list_sequences(self.project_cb.currentText(), self._base),
                   self.state.get("sequence"))
        self._populate_shots()

    def _populate_shots(self):
        p, s = self.project_cb.currentText(), self.seq_cb.currentText()
        self._fill(self.shot_cb, P.list_shots(p, s, self._base), self.state.get("shot"))
        self._populate_depts()

    def list_depts(self):
        """Every folder in the shot (Comp, 3D, DMP…): Setup order first, then the rest.
        Folders starting with _ or . (_input…) are left out."""
        p, s, sh, _ = self.sel()
        sd = P.shot_dir(p, s, sh, self._base)
        if not sd: return []
        dirs = [d for d in P.listdirs(sd) if not d.startswith(("_", "."))]
        order = [d["name"].lower() for d in P.departments()]
        return sorted(dirs, key=lambda d: (order.index(d.lower()) if d.lower() in order else len(order), d.lower()))

    def _populate_depts(self):
        self.__dict__["_kind_cache"] = {}
        depts = self.list_depts()
        wanted = self.state.get("nuke_dept") or "Comp"
        if not any(d.lower() == wanted.lower() for d in depts):
            wanted = next((d for d in depts if d.lower() == "comp"), None)
        self._fill(self.dept_cb, depts, wanted)
        self._populate_tasks()

    def dept_dir(self):
        p, s, sh, d = self.sel()
        sd = P.shot_dir(p, s, sh, self._base)
        return os.path.join(sd, d) if sd and d else None

    def is_task_dept(self):
        """Cached per folder: the 1 s timer asks this, and an unknown dept would hit the disk."""
        dd = self.dept_dir()
        if not dd: return False
        cache = self.__dict__.setdefault("_kind_cache", {})
        if dd not in cache:
            cache[dd] = dept_kind(dd, self.dept_cb.currentText()) == "task"
        return cache[dd]

    def _populate_tasks(self):
        """Tasks of the dept (3D › 8_lighting). Keeps the last task when the new shot has it."""
        if self.is_task_dept():
            self._fill(self.task_cb, P.listdirs(self.dept_dir()), self.state.get("nuke_task"))
        else:
            self._fill(self.task_cb, [])
        self._remember()

    # ── folders of the selection ──────────────────────────────────────────────
    def dept_subs(self, dept):
        """Template folders of a dept (Pipeline Setup ▸ Departments): its subfolders, or for a
        department with tasks the folders inside each task (Task folders)."""
        d = P.department(dept)
        return list(d["folders"]) if d else []

    def _dirs(self):
        p, s, sh, d = self.sel()
        shot = P.shot_dir(p, s, sh, self._base)
        out = {"shot": shot, "dept": None, "work": None, "projects": None, "prerenders": None,
               "review": None, "publish": None, "plates": None}
        if not shot: return out
        out["plates"] = os.path.join(shot, *P.plates_rel().split("/"))
        if not d: return out
        dd = os.path.join(shot, d)
        out["dept"] = dd
        if self.is_task_dept():
            t = self.task()
            if not t: return out
            work, tmpl = os.path.join(dd, t), self.dept_subs(d)
        else:
            work, tmpl = dd, self.dept_subs(d)
        out["work"] = work
        # roles from what's on disk first, then from the Setup template
        subs = P.listdirs(work) + tmpl
        for role in ("projects", "prerenders", "review", "publish"):
            name = find_role(subs, role)
            out[role] = os.path.join(work, _existing(work, name)) if name else None
        dep = P.department(d)                      # the master folder ticked in Pipeline Setup
        if dep and dep.get("master"):
            out["projects"] = os.path.join(work, _existing(work, dep["master"]))
        out["projects"] = out["projects"] or work
        out["publish"] = out["publish"] or out["projects"]
        out["prerenders"] = out["prerenders"] or out["publish"]
        out["review"] = out["review"] or out["publish"]
        return out

    # ── GET ───────────────────────────────────────────────────────────────────
    def get_from_file(self, quiet=False):
        path = _script_path()
        info = parse_script(path) if path else None
        if not info:
            if not quiet: self._set_status("Script not in pipeline", Q.C_ERR, path or None)
            return False
        self._base = P.pipeline_base(path)
        if info["project"] not in P.list_projects(self._base):
            if not quiet: self._set_status("Project not listed", Q.C_ERR)
            return False
        self.state.update(project=info["project"], sequence=info["seq"], shot=info["shot"],
                          nuke_dept=info["dept"] or self.state.get("nuke_dept"))
        sd = P.shot_dir(info["project"], info["seq"], info["shot"], self._base)
        if info["dept"] and info["task"] and dept_kind(os.path.join(sd, info["dept"]), info["dept"]) == "task":
            self.state["nuke_task"] = info["task"]
        self._fill(self.project_cb, P.list_projects(self._base), info["project"])
        self._populate_sequences()
        self._set_status("GET OK", Q.C_OK)
        return True

    def _on_script_save(self):
        add_recent(_script_path())               # also Nuke's own Save / Save As
        self._update_attention()

    def _update_attention(self, *a):
        try:
            path = _script_path()
            info = parse_script(path) if path else None
            p, s, sh, d = self.sel()
            keys = ("project", "seq", "shot")
            if info and info.get("dept"):
                keys += ("dept",)
                if self.is_task_dept() and info.get("task"): keys += ("task",)
            on = bool(info) and not same_place(
                info, {"project": p, "seq": s, "shot": sh, "dept": d, "task": self.task()}, keys=keys)
            if bool(self.get_btn.property("attention")) != on:
                self.get_btn.setProperty("attention", on)
                self.get_btn.style().unpolish(self.get_btn); self.get_btn.style().polish(self.get_btn)
                self.get_btn.setToolTip(self._GET_TIP + (
                    "\n\n⚠ The open script is in a different shot than the dropdowns" if on else ""))
        except RuntimeError:                          # widget deleted on the C++ side
            self.cleanup()

    def _on_script_load(self):
        try:
            add_recent(_script_path())
            self.get_from_file(quiet=True); self._update_attention()
        except RuntimeError:
            self.cleanup()

    def cleanup(self):
        try: self._root_timer.stop()
        except Exception: pass
        for fn, cb in ((nuke.removeOnScriptLoad, self._on_script_load),
                       (nuke.removeOnScriptSave, self._on_script_save)):
            try: fn(cb)
            except Exception: pass
        try: self._timer.stop()
        except Exception: pass

    def closeEvent(self, e):
        self.cleanup(); super().closeEvent(e)

    # ── + dept ────────────────────────────────────────────────────────────────
    def _show_dept_menu(self):
        p, s, sh, _ = self.sel()
        if not all([p, s, sh]):
            self._set_status("Select a shot first", Q.C_ERR); return
        sd = P.shot_dir(p, s, sh, self._base)
        have = {d.lower() for d in P.listdirs(sd)}
        m = QtWidgets.QMenu(self)
        Q.menu_header(m, "Create folder in this shot")
        for d in P.departments():
            name = d["name"]
            if d["has_tasks"]:                         # 3D, or any department with tasks
                ddir = os.path.join(sd, _existing(sd, name))
                have_t = {t.lower() for t in P.listdirs(ddir)}
                sub = m.addMenu(f"{name} task")
                for t, _inner in d["tasks"]:
                    a = sub.addAction(("✓  " if t.lower() in have_t else "     ") + t)
                    a.setEnabled(t.lower() not in have_t)
                    a.triggered.connect(lambda c=False, dn=name, tt=t: self._create_task(tt, dn))
                if not d["tasks"]:
                    sub.addAction("No tasks (Pipeline Setup ▸ Tasks)").setEnabled(False)
            else:
                done = name.lower() in have
                a = m.addAction(("✓  " if done else "") + f"{name}      " + ", ".join(d["folders"]))
                a.setEnabled(not done)
                a.triggered.connect(lambda c=False, n=name: self._create_dept(n))
        plates = self._dirs()["plates"]
        m.addSeparator()
        a = m.addAction(("✓  " if os.path.isdir(plates) else "") + P.plates_rel() + "      plates")
        a.setEnabled(not os.path.isdir(plates))
        a.triggered.connect(lambda: self._make(plates, "Plates folder created"))
        m.exec(self.add_btn.mapToGlobal(QtCore.QPoint(0, self.add_btn.height())))

    def _create_dept(self, dept):
        p, s, sh, _ = self.sel()
        try:
            d = P.create_dept(p, s, sh, dept, self._base)
        except Exception as e:
            self._set_status("Create folder error", Q.C_ERR); print(f"[STM] create dept: {e}"); return
        self.state["nuke_dept"] = dept
        self._populate_depts()
        self._set_status(f"{dept} created", Q.C_OK, _fwd(d))

    def _create_task(self, task, dept=None):
        p, s, sh, _ = self.sel()
        try:
            d = P.create_dept_task(p, s, sh, dept or P.DEPT_FOLDER, task, self._base)
        except Exception as e:
            self._set_status("Create task error", Q.C_ERR); print(f"[STM] create task: {e}"); return
        self.state.update(nuke_dept=os.path.basename(os.path.dirname(d)), nuke_task=task)
        self._populate_depts()
        self._set_status("Task created", Q.C_OK, _fwd(d))

    def _make(self, path, msg):
        try: os.makedirs(path, exist_ok=True)
        except Exception as e:
            self._set_status("Create folder error", Q.C_ERR); print(f"[STM] {e}"); return
        self._set_status(msg, Q.C_OK, _fwd(path))

    # ── folders ───────────────────────────────────────────────────────────────
    def _show_folder_menu(self):
        d = self._dirs()
        m = QtWidgets.QMenu(self)
        if not d["shot"]:
            m.addAction("Select a shot first").setEnabled(False)
        else:
            def add(label, path):
                a = m.addAction(Q.mini_icon("folder"), label)
                a.setEnabled(bool(path) and os.path.isdir(path))
                a.triggered.connect(lambda c=False, pp=path: P.open_folder(pp))
            Q.menu_header(m, "Open folder")
            add("Shot", d["shot"])
            add("Plates", d["plates"])
            p, s, sh, _ = self.sel()
            three_d = os.path.join(d["shot"], _existing(d["shot"], P.DEPT_FOLDER))
            add(P.DEPT_FOLDER, three_d)
            if d["dept"]:
                m.addSeparator()
                add(os.path.basename(d["dept"]), d["dept"])
                if d["work"]:
                    if d["work"] != d["dept"]:
                        add("    " + os.path.basename(d["work"]), d["work"])
                    for sub in P.listdirs(d["work"]):
                        add("        " + sub, os.path.join(d["work"], sub))
        m.exec(self.folder_btn.mapToGlobal(QtCore.QPoint(0, self.folder_btn.height())))

    # ── open / save ───────────────────────────────────────────────────────────
    def _fill_open_menu(self):
        m = self._open_menu; m.clear()
        current = os.path.normcase(os.path.normpath(_script_path())) if _script_path() else ""
        # recent scripts from any project / shot (opened or saved in this Nuke, newest first)
        recent = [p for p in recent_scripts() if os.path.isfile(p)][:RECENT_SHOWN]
        if recent:
            Q.menu_header(m, "Recent scripts")
            for path in recent:
                info = parse_script(path)
                where = "  ›  ".join(x for x in ((info["project"], info["shot"]) if info else ()) if x)
                name = os.path.basename(path)
                act = m.addAction(f"{name}      {where}" if where else name)
                act.setToolTip(_fwd(path))
                if os.path.normcase(os.path.normpath(path)) == current:
                    act.setCheckable(True); act.setChecked(True)
                act.triggered.connect(lambda c=False, pp=path: self._load(pp))
            m.addSeparator()
        folder = self._dirs()["projects"]
        files = P.list_scenes(folder, NK_EXTS)
        place = "  ›  ".join(x for x in (self.shot_cb.currentText(), self.dept_cb.currentText(), self.task()) if x)
        Q.menu_header(m, "Versions in " + (place or "this folder"))
        if not files:
            m.addAction("    No scripts here yet").setEnabled(False); return
        for f in files[:12]:
            full = os.path.join(folder, f)
            act = m.addAction(P.describe_file(full))
            if os.path.normcase(os.path.normpath(full)) == current:
                act.setCheckable(True); act.setChecked(True)
            act.triggered.connect(lambda c=False, pp=full: self._load(pp))

    def _ok_to_leave(self):
        """Save / Don't save / Cancel when the open script has changes."""
        try:
            if not nuke.root().modified(): return True
        except Exception:
            return True
        box = QtWidgets.QMessageBox(QtWidgets.QMessageBox.Question, "Studio Toolbar",
                                    "Save the changes to the current script first?",
                                    QtWidgets.QMessageBox.Save | QtWidgets.QMessageBox.Discard |
                                    QtWidgets.QMessageBox.Cancel, self)
        r = box.exec()
        if r == QtWidgets.QMessageBox.Cancel: return False
        if r == QtWidgets.QMessageBox.Save:
            if not _script_path(): return False
            nuke.scriptSave()
        return True

    def _load(self, path):
        if not self._ok_to_leave():
            self._set_status("Cancelled"); return
        try:
            nuke.scriptClear()                      # load in this session, not a new Nuke
            nuke.scriptOpen(_fwd(path))
            self._set_status("Script opened", Q.C_OK, _fwd(path))
        except Exception as e:
            self._set_status("Open error", Q.C_ERR); print(f"[STM] open: {e}")

    def close_script(self):
        """Close the script in this session (Save / Don't save / Cancel when it has changes)."""
        if not self._ok_to_leave():
            self._set_status("Cancelled"); return
        name = os.path.basename(_script_path()) or "Untitled"
        try:
            nuke.scriptClear()
            self._set_status("Closed " + name, Q.C_OK)
        except Exception as e:
            self._set_status("Close error", Q.C_ERR); print(f"[STM] close: {e}")
        self._update_attention()

    def open_dialog(self):
        d = self._dirs()
        if not d["work"]:
            self._set_status("Select a dept / task first", Q.C_ERR); return
        start = d["projects"] if os.path.isdir(d["projects"]) else d["work"]
        f = nuke.getFilename("Open Nuke Script", "*.nk", _fwd(start) + "/", type="open")
        if f: self._load(f)

    def _base_name(self):
        """<shot>_comp · <shot>_lighting (task without its number)."""
        _, _, sh, d = self.sel()
        return f"{sh}_{P.task_clean(self.task()) if self.task() else d.lower()}"

    def _next_path(self):
        """Next version: of the open script's own name if it lives in this folder
        (MOR_010_0010_comp_keying_v004 → _v005), else <shot>_<dept>_v###."""
        p, s, sh, d = self.sel()
        folder = self._dirs()["projects"]
        if not all([p, s, sh, d, folder]): return None
        cur = _script_path()
        base = self._base_name()
        if cur and os.path.normcase(os.path.dirname(os.path.normpath(cur))) == os.path.normcase(os.path.normpath(folder)):
            m = re.match(r"^(.+?)_v\d+$", os.path.splitext(os.path.basename(cur))[0])
            if m: base = m.group(1)
        v = P.latest_version(folder, base, NK_EXTS) + 1
        return os.path.join(folder, f"{base}_v{v:03d}.nk")

    def _fill_save_menu(self):
        m = self._save_menu; m.clear()
        nxt = self._next_path()
        if not nxt:
            m.addAction("Select a dept / task first").setEnabled(False); return
        m.addAction(Q.mini_icon("save"), f"Save next version now  →  {os.path.basename(nxt)}") \
         .triggered.connect(self.quick_save)

    def _save(self, path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        nuke.scriptSaveAs(_fwd(path), overwrite=1)
        add_recent(path)
        v, _ = _version_of(path)
        self._set_status(f"Saved v{v:03d}" if v else "Saved", Q.C_OK, _fwd(path))
        self._update_attention()

    def quick_save(self):
        nxt = self._next_path()
        if not nxt:
            self._set_status("Select a dept / task first", Q.C_ERR); return
        try: self._save(nxt)
        except Exception as e:
            self._set_status("Save error", Q.C_ERR); print(f"[STM] save: {e}")

    def save_dialog(self):
        nxt = self._next_path()
        if not nxt:
            self._set_status("Select a dept / task first", Q.C_ERR); return
        os.makedirs(os.path.dirname(nxt), exist_ok=True)
        f = nuke.getFilename("Save Nuke Script", "*.nk", _fwd(nxt), type="save")
        if not f: return
        if not f.lower().endswith(".nk"): f += ".nk"
        if os.path.exists(f) and QtWidgets.QMessageBox.question(
                self, "Save Script", f"{os.path.basename(f)} already exists.\nOverwrite it?",
                QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No) != QtWidgets.QMessageBox.Yes:
            return
        try: self._save(f)
        except Exception as e:
            self._set_status("Save error", Q.C_ERR); print(f"[STM] save: {e}")

    # ── IMPORT ────────────────────────────────────────────────────────────────
    def _fill_import_menu(self):
        m = self._import_menu; m.clear()
        d = self._dirs()
        if not d["shot"]:
            m.addAction("Select a shot first").setEnabled(False); return

        def collect(folder, deep=True, luts=False):
            """[(sub, label, text, kind)] — kind 'read' for sequences / movies, 'lut' for LUT files."""
            items = []
            if folder and os.path.isdir(folder):
                subs = [""] + (P.listdirs(folder) if deep else [])
                for sub in subs:
                    f = os.path.join(folder, sub) if sub else folder
                    items += [(sub, lab, txt, "read") for lab, txt in _seq_entries(f)]
                    if luts: items += [(sub, lab, pth, "lut") for lab, pth in _lut_entries(f)]
            return items

        folded = collapsed_sections()

        def section(title, items, empty=True):
            if not items and not empty: return
            target = m
            if title.lower() in folded:               # collapsed: one line, opens on hover
                target = m.addMenu(f"{title.upper()}   ({len(items)})")
                act = target.menuAction()
                f = act.font(); f.setBold(True); f.setPointSizeF(max(6.5, f.pointSizeF() * 0.85)); act.setFont(f)
                act.setCheckable(True); act.setChecked(True)    # 'checked' = drawn like the other titles
                target.setEnabled(bool(items))
                target.setStyleSheet(self.styleSheet())
            else:
                Q.menu_header(m, title)
            if not items:
                target.addAction("    nothing yet").setEnabled(False)
            pad = "" if target is not m else "    "
            for sub, label, text, kind in items[:25]:
                a = target.addAction((pad + sub + "  /  " if sub else pad) + label)
                a.setToolTip(text)
                if kind == "lut":
                    a.triggered.connect(lambda c=False, t=text: self.import_lut(t))
                elif kind == "camera":
                    a.triggered.connect(lambda c=False, t=text: self.import_camera(t))
                else:
                    a.triggered.connect(lambda c=False, t=text: self.import_read(t))

        def seq_section(title, folder, deep=True):
            section(title, collect(folder, deep))

        # Plates, and under them the IMPORT groups (REFERENCES, LOOK…) taken out of the plates
        groups = import_groups()
        plates = collect(d["plates"], luts=bool(groups))
        grouped = {t: [] for t, _ in groups}
        rest = []
        for it in plates:
            g = group_of(f"{it[0]}/{it[1]}", groups)
            if g: grouped[g].append(it)
            elif it[3] == "read": rest.append(it)
        section("Plates", rest)
        for title, _ in groups:
            section(title, grouped[title], empty=False)
        if d["dept"] and d["prerenders"] and d["prerenders"] != d["publish"]:
            seq_section("Prerenders", d["prerenders"])

        # 3D renders + cameras: <shot>/3D/<task>/<publish>/
        three_d = os.path.join(d["shot"], _existing(d["shot"], P.DEPT_FOLDER))
        pub_name = P.cfg().get("sub_publish", "3_publish")
        renders, cams = [], []
        for task in P.listdirs(three_d):
            pub = os.path.join(three_d, task, pub_name)
            top_files, _ = _scan(pub)
            cams += [(task, os.path.join(pub, f)) for f in top_files if f.lower().endswith(CAM_EXTS)]
            for sub in P.listdirs(pub)[-MAX_VERSIONS:]:            # newest versions only
                files, entries = _scan(os.path.join(pub, sub))
                renders += [(task, sub, e) for e in entries]
                cams += [(task, os.path.join(pub, sub, f)) for f in files if f.lower().endswith(CAM_EXTS)]
        section("3D renders", [(P.task_clean(task), label, text, "read") for task, sub, (label, text) in renders])
        cams.sort(key=lambda x: os.path.getmtime(x[1]), reverse=True)
        section("Cameras / geo", [(P.task_clean(task), os.path.basename(path), path, "camera") for task, path in cams[:15]])

        m.addSeparator()
        m.addAction("Script range && format from selected Read").triggered.connect(self.match_root_to_read)

    def _place(self, node):
        try:
            sel = nuke.selectedNodes()
            for n in sel: n.setSelected(False)
            node.setSelected(True)
        except Exception:
            pass

    def import_read(self, text):
        try:
            first_read = not nuke.allNodes("Read")
            r = nuke.createNode("Read", inpanel=False)
            r["file"].fromUserText(text)
            self._place(r)
            msg = "Read created"
            if first_read and self.match_root_to_read(r, quiet=True):
                msg = "Read + script range"
            self._set_status(msg, Q.C_OK, text)
        except Exception as e:
            self._set_status("Import error", Q.C_ERR); print(f"[STM] import read: {e}")

    def import_lut(self, path):
        """A LUT / CDL from the plates folder → OCIOCDLTransform (cdl / cc / ccc) or OCIOFileTransform."""
        try:
            if path.lower().endswith(CDL_EXTS):
                n = nuke.createNode("OCIOCDLTransform", inpanel=False)
                if n.knob("read_from_file") is not None: n["read_from_file"].setValue(True)
            else:
                n = nuke.createNode("OCIOFileTransform", inpanel=False)
            n["file"].setValue(_fwd(path))
            self._set_status("LUT loaded", Q.C_OK, _fwd(path))
        except Exception as e:
            self._set_status("Import error", Q.C_ERR); print(f"[STM] import lut: {e}")

    def import_camera(self, path):
        try:
            if path.lower().endswith(".nk"):
                nuke.nodePaste(_fwd(path))
                self._set_status("Camera pasted", Q.C_OK, _fwd(path)); return
            cam = None
            for cls in ("Camera3", "Camera2", "Camera"):
                try:
                    cam = nuke.createNode(cls, inpanel=False)
                except Exception:
                    continue
                if cam.knob("read_from_file") is not None: break
                nuke.delete(cam); cam = None
            if cam is None:
                self._set_status("No camera node", Q.C_ERR); return
            cam["read_from_file"].setValue(True)
            cam["file"].setValue(_fwd(path))
            self._set_status("Camera created", Q.C_OK, _fwd(path))
        except Exception as e:
            self._set_status("Import error", Q.C_ERR); print(f"[STM] import camera: {e}")

    def match_root_to_read(self, read=None, quiet=False):
        """Script frame range and format from a Read (the selected one by default)."""
        if read is None:
            reads = nuke.selectedNodes("Read")
            if not reads:
                self._set_status("Select a Read first", Q.C_ERR); return False
            read = reads[0]
        try:
            root = nuke.root()
            first, last = int(read["first"].value()), int(read["last"].value())
            root["first_frame"].setValue(first); root["last_frame"].setValue(last)
            f = read.format()
            name = f.name()
            if not name:
                name = f"{self.sel()[0] or 'plate'}_{f.width()}x{f.height()}"
                nuke.addFormat(f"{f.width()} {f.height()} {f.pixelAspect()} {name}")
            root["format"].setValue(name)
            if not quiet:
                self._set_status(f"Script {first}-{last} · {f.width()}x{f.height()}", Q.C_OK)
            return True
        except Exception as e:
            if not quiet:
                self._set_status("Match error", Q.C_ERR); print(f"[STM] match root: {e}")
            return False

    # ── SNAPSHOT (= Max's viewport snapshot) ──────────────────────────────────
    def snapshot_dir(self):
        """Pipeline Setup ▸ Output: 'Save into' (a task subfolder, e.g. 2_review) + 'Inside folder'.
        For Comp / DMP the subfolder with the same role is used (2_review → 3_review)."""
        d = self._dirs()
        work = d["work"]
        if not work: return None
        c = P.cfg()
        want = c.get("thumb_subfolder") or c.get("sub_review", "2_review")
        subs = P.listdirs(work) + self.dept_subs(self.dept_cb.currentText())
        hit = next((x for x in subs if x.lower() == want.lower()), None)
        if hit is None:                                   # same name without its number: 2_review = 3_review
            hit = next((x for x in subs if folder_stem(x) == folder_stem(want)), None)
        if hit is None:
            role = next((r for r in ROLES if find_role([want], r)), "review")
            hit = find_role(subs, role)
        folder = os.path.join(work, _existing(work, hit)) if hit else (d["review"] or work)
        sub = str(c.get("thumb_subdir", "")).strip()
        return os.path.join(folder, sub) if sub else folder

    def snapshot_name(self, view_name):
        """Name parts from Pipeline Setup ▸ Output (script, shot, task, view) + _v###."""
        c = P.cfg()
        def b(key, default):
            v = c.get(key, default)
            return v if isinstance(v, bool) else (str(v).lower() != "false" if default else str(v).lower() == "true")
        _, _, sh, d = self.sel()
        script = os.path.splitext(os.path.basename(_script_path()))[0] or sh
        parts = []
        k = SNAP_KEYS                                   # Nuke's own name parts (not the 3D apps')
        if b(k["file"], True):  parts.append(script)
        if b(k["shot"], False): parts.append(sh)
        if b(k["task"], False): parts.append(P.task_clean(self.task()) if self.task() else d.lower())
        if b(k["view"], True):  parts.append(re.sub(r'[\\/:*?"<>|\[\]\(\)@\s]+', "_", view_name).strip("_") or "viewer")
        return "_".join(p for p in parts if p) or "snapshot"

    @staticmethod
    def _next_jpg(folder, base):
        rx = re.compile(r"^" + re.escape(base) + r"_v(\d+)\.jpg$", re.IGNORECASE)
        try: names = os.listdir(folder)
        except OSError: names = []
        v = max([int(m.group(1)) for n in names if (m := rx.match(n))] + [0]) + 1
        return os.path.join(folder, f"{base}_v{v:03d}.jpg")

    def snapshot(self):
        folder = self.snapshot_dir()
        if not folder:
            self._set_status("Select a dept / task first", Q.C_ERR); return
        viewer = nuke.activeViewer()
        src = None
        if viewer is not None:
            try:
                idx = viewer.activeInput()
                src = viewer.node().input(idx) if idx is not None else None
            except Exception:
                src = None
        if src is None:
            self._set_status("Nothing in the Viewer", Q.C_ERR); return
        try:
            os.makedirs(folder, exist_ok=True)
            path = self._next_jpg(folder, self.snapshot_name(src.name()))
            ok = self._render_jpg(viewer.node(), src, path) or self._grab_viewer(path)
        except Exception as e:
            print(f"[STM] snapshot: {e}"); ok = False
        if ok and os.path.isfile(path):
            self._set_status("Snap OK", Q.C_OK, _fwd(path))
        else:
            self._set_status("Snap failed", Q.C_ERR)

    @staticmethod
    def _render_jpg(viewer_node, src, path):
        """The viewed node at the current frame through a temporary Write, with the Viewer's
        display transform (e.g. 'sRGB (ACES)' → display ACES, view sRGB)."""
        w = None
        try:
            w = nuke.nodes.Write(file=_fwd(path), file_type="jpeg")
            w.setInput(0, src)
            vp = ""
            try: vp = str(viewer_node["viewerProcess"].value())
            except Exception: pass
            m = re.match(r"^(.*?)\s*\((.*)\)$", vp)
            try:
                if m and w.knob("transformType") is not None:
                    w["transformType"].setValue("display")
                    w["display"].setValue(m.group(2)); w["view"].setValue(m.group(1))
                elif vp and w.knob("colorspace") is not None:
                    w["colorspace"].setValue(vp)
            except Exception:
                pass                                  # keep the Write's default (sRGB)
            if w.knob("_jpeg_quality") is not None: w["_jpeg_quality"].setValue(0.95)
            f = int(nuke.frame())
            nuke.execute(w, f, f)
            return os.path.isfile(path)
        except Exception as e:
            print(f"[STM] snapshot render: {e}")
            return False
        finally:
            if w is not None:
                try: nuke.delete(w)
                except Exception: pass

    def _grab_viewer(self, path):
        """Fallback: what's on screen in the Viewer panel."""
        v = self._viewer_widget()
        if v is None: return False
        return v.grab().save(path, "JPG", 95)

    def _snap_menu(self, pos):
        d = self.snapshot_dir()
        m = QtWidgets.QMenu(self)
        Q.menu_header(m, "Snapshot")
        a = m.addAction(Q.mini_icon("folder"), "Open snapshots folder")
        a.setEnabled(bool(d) and os.path.isdir(d)); a.setToolTip(_fwd(d or ""))
        a.triggered.connect(lambda: P.open_folder(d))
        m.exec(self.snap_btn.mapToGlobal(pos))

    # ── new Read / Write nodes ────────────────────────────────────────────────
    def start_dir(self, place):
        """Folder for a file browser: shot · here (dept / task) · master · review · publish · plates.
        Falls back to the closest existing folder (dept, then shot)."""
        d = self._dirs()
        want = {"shot": d["shot"], "here": d["work"] or d["dept"], "master": d["projects"],
                "review": d["review"], "publish": d["publish"], "plates": d["plates"]}.get(place, d["shot"])
        for path in (want, d["work"], d["dept"], d["shot"]):
            if path and os.path.isdir(path): return path
        return None

    def read_start_dir(self):
        return self.start_dir(str(ncfg("nuke_read_start")))

    def prepare_write(self, w):
        """A new Write: its render path (SET WRITES rules) or a folder its file browser opens in."""
        place = str(ncfg("nuke_write_start"))
        if place == "render":
            return self.auto_write(w)
        folder = self.start_dir(place)
        if not folder: return False
        w["file"].setValue(_fwd(folder) + "/")
        if w.knob("create_directories") is not None:
            w["create_directories"].setValue(True)
        return True

    def auto_write(self, w):
        """A Write the user just created points to the shot, with SET WRITES' rules (no prompts)."""
        targets, info = self.write_targets([w], unsaved_ok=True)
        if targets is None: return False
        ver, pad = info
        path = self.target_path(targets[0], ver, pad)
        w["file"].setValue(path)
        if w.knob("file_type") is not None and not str(w["file_type"].value() or ""):
            w["file_type"].setValue(ncfg("nuke_render_ext"))
        if w.knob("create_directories") is not None:
            w["create_directories"].setValue(True)
        self._set_status("Write → " + os.path.basename(os.path.dirname(path) if not targets[0]["movie"] else path),
                         Q.C_OK, path)
        return True

    # ── SET WRITES ────────────────────────────────────────────────────────────
    def write_nodes(self):
        sel = nuke.selectedNodes("Write")
        return (sel, True) if sel else (nuke.allNodes("Write"), False)

    @staticmethod
    def _ftype(w):
        try:
            v = str(w["file_type"].value() or "").lower()
        except Exception:
            v = ""
        return v or str(ncfg("nuke_render_ext")).lower()

    def write_targets(self, writes, unsaved_ok=False):
        """(targets, (version, pad)) for the given Writes, or (None, reason).
        target = dict(write, folder, base, ext, movie).
        unsaved_ok: an untitled script uses <shot>_<dept|task>_v001."""
        cur = _script_path()
        if not cur and not unsaved_ok:
            return None, "Save the script first"
        d = self._dirs()
        if not d["work"]:
            return None, "Select a dept / task first"
        raw = os.path.splitext(os.path.basename(cur))[0] if cur else self._base_name() + "_v001"
        if self.shotname_chk.isChecked() or not cur:
            name = self._base_name()
        else:
            m = re.match(r"^(.+?)(_v\d+)?$", raw); name = m.group(1) if m else raw
        mv = re.search(r"_v(\d+)$", raw)
        ver, pad = (int(mv.group(1)), len(mv.group(1))) if mv else (1, 3)
        out = []
        for w in writes:
            ft = self._ftype(w)
            if ft in MOVIE_TYPES:
                ext = ft if ft in ("mp4", "mxf") else "mov"
                out.append(dict(write=w, folder=d["review"], base=name, ext=ext, movie=True))
                continue
            ext = EXT_OF.get(ft, ft)
            if "pre" in w.name().lower():
                tag = re.sub(r"(?i)^write_?|_?write$", "", w.name()) or w.name()
                out.append(dict(write=w, folder=d["prerenders"], base=f"{name}_{tag}", ext=ext, movie=False))
            else:
                out.append(dict(write=w, folder=d["publish"], base=name, ext=ext, movie=False))
        return out, (ver, pad)

    @staticmethod
    def target_path(t, ver, pad):
        vname = f"{t['base']}_v{ver:0{pad}d}"
        if t["movie"]:
            return _fwd(os.path.join(t["folder"], f"{vname}.{t['ext']}"))
        sep = P.cfg().get("render_sep", "_") or "_"
        return _fwd(os.path.join(t["folder"], vname, f"{vname}{sep}####.{t['ext']}"))

    @staticmethod
    def target_exists(t, ver, pad):
        vname = f"{t['base']}_v{ver:0{pad}d}"
        if t["movie"]:
            return os.path.isfile(os.path.join(t["folder"], f"{vname}.{t['ext']}"))
        vdir = os.path.join(t["folder"], vname)
        return os.path.isdir(vdir) and bool(os.listdir(vdir))

    def next_free_version(self, targets, ver):
        """First version above ver that none of the targets has used yet."""
        used = [ver]
        for t in targets:
            rx = re.compile(r"^" + re.escape(t["base"]) + r"_v(\d+)(?:\.[^.]+)?$", re.IGNORECASE)
            try: names = os.listdir(t["folder"])
            except OSError: names = []
            used += [int(m.group(1)) for n in names if (m := rx.match(n))]
        return max(used) + 1

    def set_writes(self):
        writes, from_sel = self.write_nodes()
        if not writes:
            self._set_status("No Write nodes", Q.C_ERR); return
        targets, info = self.write_targets(writes)
        if targets is None:
            self._set_status(info, Q.C_ERR); return
        ver, pad = info
        taken = [t for t in targets if self.target_exists(t, ver, pad)]
        if taken:
            box = QtWidgets.QMessageBox(QtWidgets.QMessageBox.Warning, "Set Writes",
                                        f"v{ver:0{pad}d} already has renders:\n\n" +
                                        "\n".join(os.path.basename(self.target_path(t, ver, pad).replace("/####", ""))
                                                  if t["movie"] else f"{t['base']}_v{ver:0{pad}d}" for t in taken),
                                        QtWidgets.QMessageBox.NoButton, self)
            ow = box.addButton("Overwrite", QtWidgets.QMessageBox.DestructiveRole)
            nv = box.addButton("New version", QtWidgets.QMessageBox.AcceptRole)
            box.addButton(QtWidgets.QMessageBox.Cancel)
            box.exec()
            if box.clickedButton() is nv:
                ver = self.next_free_version(targets, ver)
            elif box.clickedButton() is not ow:
                self._set_status("Cancelled"); return
        for t in targets:
            w, path = t["write"], self.target_path(t, ver, pad)
            w["file"].setValue(path)
            if w.knob("file_type") is not None and not str(w["file_type"].value() or ""):
                w["file_type"].setValue(ncfg("nuke_render_ext"))
            if w.knob("create_directories") is not None:
                w["create_directories"].setValue(True)
            else:
                os.makedirs(os.path.dirname(path), exist_ok=True)
        n = len(targets)
        self._set_status(f"Writes set v{ver:0{pad}d} · {n} node{'s' if n != 1 else ''}" +
                         (" (selected)" if from_sel else ""), Q.C_OK, self.target_path(targets[0], ver, pad))

    # ── setup ─────────────────────────────────────────────────────────────────
    def set_theme(self, nuke_colors):
        P.save_state({"nuke_theme": "nuke" if nuke_colors else "max"})
        restyle()
        self._set_status("Nuke colors" if nuke_colors else "Max colors", Q.C_OK)

    def open_setup(self, page=None, check=False):
        """Pipeline Setup, with the Nuke and Updates pages for this app."""
        dlg = setup_dialog(self)
        host = dlg._host_page
        if page:
            names = [dlg.nav.item(i).text() for i in range(dlg.nav.count())]
            if page in names: dlg.nav.setCurrentRow(names.index(page))
        if check and getattr(host, "updates", None) is not None:
            QtCore.QTimer.singleShot(0, host.updates.check_now)
        if not dlg.exec(): return
        if host.size_changed:
            QtCore.QTimer.singleShot(0, rebuild)              # new sizes: rebuild the bar
            return
        if host.theme_changed:
            restyle()
        self._after_setup("Setup saved")

    def open_nuke_setup(self):
        self.open_setup("Nuke")

    def _after_setup(self, msg):
        self._base = P.pipeline_base(_script_path() or None)
        self._populate_projects()
        self._set_status(msg, Q.C_OK)


def setup_dialog(parent=None):
    """Pipeline Setup as Nuke shows it: shared pages + the Nuke page, Nuke's own snapshot name parts."""
    return Q.PipelineSetupDialog(parent, host="Nuke", version=VERSION, scene_label="Script filename",
                                 host_page=NukeSetupPage(), snap_keys=SNAP_KEYS, view_label="Node",
                                 snap_example=("scriptname", "Grade1"))


class NukeSetupPage:
    """Pipeline Setup ▸ Nuke: this app's own settings, in the Setup's look.
    Writes nuke_* keys to the shared config; size and colors are per-user (pipeline_state.ini)."""
    title = "Nuke"

    def __init__(self):
        self.size_changed = self.theme_changed = False

    def build(self, dlg):
        S = Q.S
        pg, v = dlg._page("Nuke", "Settings for Studio Toolbar in Nuke. Everything else in this Setup "
                                  "is shared with the other toolbars.")
        card, c = dlg._card("New Read / Write nodes")
        grid = QtWidgets.QGridLayout(); grid.setHorizontalSpacing(S(12)); grid.setVerticalSpacing(S(10))
        self.read_start = QtWidgets.QComboBox(); self.write_start = QtWidgets.QComboBox()
        for key, label in START_PLACES:
            self.read_start.addItem(label, key); self.write_start.addItem(label, key)
        self.write_start.addItem("Render path  (SET WRITES rules, ready to render)", "render")
        self.read_start.setCurrentIndex(max(0, self.read_start.findData(str(ncfg("nuke_read_start")))))
        self.write_start.setCurrentIndex(max(0, self.write_start.findData(str(ncfg("nuke_write_start")))))
        for cb in (self.read_start, self.write_start): cb.setMinimumWidth(S(330))
        self.read_start.setToolTip("Where the file browser opens when you press  R  (or Image ▸ Read)")
        self.write_start.setToolTip("Where a new Write's file browser opens — or its full render path")
        self.ext = QtWidgets.QComboBox(); self.ext.addItems(["exr", "dpx", "tiff", "png"])
        self.ext.setCurrentText(str(ncfg("nuke_render_ext")))
        grid.addWidget(dlg._field("Read opens in"), 0, 0); grid.addWidget(self.read_start, 0, 1, QtCore.Qt.AlignLeft)
        grid.addWidget(dlg._field("Write opens in"), 1, 0); grid.addWidget(self.write_start, 1, 1, QtCore.Qt.AlignLeft)
        grid.addWidget(dlg._field("Format for Writes without one"), 2, 0); grid.addWidget(self.ext, 2, 1, QtCore.Qt.AlignLeft)
        grid.setColumnStretch(1, 1)
        c.addLayout(grid)
        c.addWidget(dlg._hint("Favorites in the file browser:  STM Shot · STM Plates · STM Here"))
        v.addWidget(card)

        card, c = dlg._card("IMPORT groups")
        self.groups_on = QtWidgets.QCheckBox("Put plates whose folder or name contains these words under their own title")
        self.groups_on.setChecked(ncfg_bool("nuke_import_groups_on"))
        c.addWidget(self.groups_on)
        self.groups = QtWidgets.QTableWidget(0, 3)
        self.groups.setHorizontalHeaderLabels(["Title", "Words  (comma-separated, any case)", "Collapsed"])
        hh = self.groups.horizontalHeader()
        hh.setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.groups.setColumnWidth(2, S(80))
        self.groups.verticalHeader().setVisible(False)
        self.groups.setColumnWidth(0, S(150))
        self.groups.verticalHeader().setDefaultSectionSize(S(24))
        self.groups.setFixedHeight(S(24) * 3 + S(30))
        self.groups.setStyleSheet(f"QTableWidget {{ background: {Q.MX_BG_INPUT}; color: {Q.MX_TEXT}; border: 1px solid {Q.MX_BORDER};"
                                  f" gridline-color: {Q.MX_SEP}; }} QHeaderView::section {{ background: {Q.MX_BG};"
                                  f" color: {Q.MX_TEXT_DIM}; border: none; padding: {S(3)}px {S(6)}px; }}")
        try:
            raw = ncfg("nuke_import_groups")
            data = json.loads(raw) if isinstance(raw, str) else raw
        except Exception:
            data = json.loads(NUKE_DEFAULTS["nuke_import_groups"])
        for g in data or []:
            self._add_group(g.get("title", ""), ", ".join(g.get("words", [])), bool(g.get("collapsed")))
        row = QtWidgets.QHBoxLayout(); row.setSpacing(S(4))
        add = Q.mini_btn("plus", "Add a group"); dele = Q.mini_btn("trash", "Remove the selected group", obj="mini_del")
        add.clicked.connect(lambda: (self._add_group("NEW", ""), self.groups.editItem(self.groups.item(self.groups.rowCount() - 1, 0))))
        dele.clicked.connect(lambda: self.groups.currentRow() >= 0 and self.groups.removeRow(self.groups.currentRow()))
        row.addWidget(self.groups, 1)
        btns = QtWidgets.QVBoxLayout(); btns.addWidget(add); btns.addWidget(dele); btns.addStretch()
        row.addLayout(btns)
        c.addLayout(row)
        c.addWidget(dlg._hint("Under Plates in IMPORT ▾, in this order · LUT / CDL files (.cube, .cdl…) load as OCIO nodes"))
        fold = QtWidgets.QHBoxLayout(); fold.setSpacing(S(14))
        fold.addWidget(dlg._field("Also collapsed"))
        ticked = collapsed_sections()
        self.fold_chks = {}
        for name in IMPORT_SECTIONS:
            chk = QtWidgets.QCheckBox(name); chk.setChecked(name.lower() in ticked)
            self.fold_chks[name] = chk; fold.addWidget(chk)
        fold.addStretch()
        c.addLayout(fold)
        v.addWidget(card)

        card, c = dlg._card("Toolbar")
        self._toolbar_card_c = c
        grid = QtWidgets.QGridLayout(); grid.setHorizontalSpacing(S(12)); grid.setVerticalSpacing(S(10))
        self.size = QtWidgets.QComboBox()
        for key, label in (("small", "Small — one point under Nuke's text, compact"),
                           ("normal", "Normal — Nuke's text size"), ("large", "Large")):
            self.size.addItem(label, key)
        self.size.setCurrentIndex(max(0, self.size.findData(size_mode())))
        self.colors = QtWidgets.QComboBox()
        self.colors.addItem("Nuke's interface colors (automatic)", "nuke")
        self.colors.addItem("Studio Toolbar / Max look", "max")
        self.colors.setCurrentIndex(max(0, self.colors.findData(theme_mode())))
        grid.addWidget(dlg._field("Size"), 0, 0); grid.addWidget(self.size, 0, 1, QtCore.Qt.AlignLeft)
        grid.addWidget(dlg._field("Colors"), 1, 0); grid.addWidget(self.colors, 1, 1, QtCore.Qt.AlignLeft)
        grid.setColumnStretch(1, 1)
        c.addLayout(grid)
        c.addWidget(dlg._hint("Size and colors are saved per user, not in the shared config."))
        v.addWidget(card)

        v.addStretch()
        return pg

    def extra_pages(self):
        return [("Updates", self._build_updates)]

    def _build_updates(self, dlg):
        """Pipeline Setup ▸ Updates: who made it, the version, and updates."""
        S = Q.S
        pg, v = dlg._page("Updates", "Studio Toolbar for Nuke updates itself from its GitHub releases.")
        card, c = dlg._card()
        c.addWidget(AboutPanel(dlg, with_buttons=False))
        v.addWidget(card)
        card, c = dlg._card("Updates")
        self.check_updates = QtWidgets.QCheckBox("Check for updates when Nuke starts  (once a day)")
        self.check_updates.setChecked(ncfg_bool("nuke_check_updates"))
        c.addWidget(self.check_updates)
        self.updates = UpdatesRow(dlg)
        c.addWidget(self.updates)
        c.addWidget(dlg._hint(f"Updating replaces the files in  {_fwd(PLUGIN_ROOT)}  — everyone who loads the "
                              "toolbar from there gets it. Restart Nuke afterwards."))
        v.addWidget(card)
        v.addStretch()
        return pg

    def _add_group(self, title, words, collapsed=False):
        r = self.groups.rowCount(); self.groups.insertRow(r)
        self.groups.setItem(r, 0, QtWidgets.QTableWidgetItem(title))
        self.groups.setItem(r, 1, QtWidgets.QTableWidgetItem(words))
        chk = QtWidgets.QTableWidgetItem("")
        chk.setFlags(QtCore.Qt.ItemIsUserCheckable | QtCore.Qt.ItemIsEnabled | QtCore.Qt.ItemIsSelectable)
        chk.setCheckState(QtCore.Qt.Checked if collapsed else QtCore.Qt.Unchecked)
        self.groups.setItem(r, 2, chk)

    def _groups_data(self):
        out = []
        for r in range(self.groups.rowCount()):
            t = (self.groups.item(r, 0).text() if self.groups.item(r, 0) else "").strip()
            w = [x.strip() for x in (self.groups.item(r, 1).text() if self.groups.item(r, 1) else "").split(",") if x.strip()]
            folded = bool(self.groups.item(r, 2)) and self.groups.item(r, 2).checkState() == QtCore.Qt.Checked
            if t and w: out.append({"title": t.upper(), "words": w, "collapsed": folded})
        return out

    def data(self):
        return {"nuke_check_updates": self.check_updates.isChecked(),
                "nuke_import_groups_on": self.groups_on.isChecked(),
                "nuke_import_groups": json.dumps(self._groups_data()),
                "nuke_import_collapsed": ", ".join(n for n, chk in self.fold_chks.items() if chk.isChecked()),
                "nuke_read_start": self.read_start.currentData(),
                "nuke_write_start": self.write_start.currentData(),
                "nuke_render_ext": self.ext.currentText()}

    def apply(self):
        self.size_changed = self.size.currentData() != size_mode()
        self.theme_changed = self.colors.currentData() != theme_mode()
        P.save_state({"nuke_ui_size": self.size.currentData(), "nuke_theme": self.colors.currentData()})


# ── docking ───────────────────────────────────────────────────────────────────
_TOOLBAR = {"bar": None}
AREAS = {"top": QtCore.Qt.TopToolBarArea, "bottom": QtCore.Qt.BottomToolBarArea,
         "left": QtCore.Qt.LeftToolBarArea, "right": QtCore.Qt.RightToolBarArea}

def show_toolbar(area=None):
    """Studio Toolbar as a real toolbar on Nuke's main window (drag its handle to move it)."""
    bar = _TOOLBAR["bar"]
    try:
        if bar is not None:
            bar.show(); bar.raise_(); return bar
    except RuntimeError:
        _TOOLBAR["bar"] = None
    win = _main_window()
    if win is None:
        return None
    bar = QtWidgets.QToolBar("Studio Toolbar", win)
    bar.setObjectName("StudioToolbarNuke")
    bar.setMovable(True); bar.setFloatable(False)
    bar.setAllowedAreas(QtCore.Qt.TopToolBarArea | QtCore.Qt.BottomToolBarArea)
    bar.addWidget(StudioToolbarNuke())
    _style_bar(bar)
    where = area or P.load_state().get("nuke_toolbar_area", "top")
    win.addToolBar(AREAS.get(where, QtCore.Qt.TopToolBarArea), bar)
    bar.visibilityChanged.connect(lambda vis: P.save_state({"nuke_toolbar_visible": bool(vis)}))
    _TOOLBAR["bar"] = bar
    def _remember_area():
        try:
            a = win.toolBarArea(bar)
            name = next((k for k, v in AREAS.items() if v == a), "top")
            P.save_state({"nuke_toolbar_area": name})
        except RuntimeError:
            pass
    bar.orientationChanged.connect(lambda *x: _remember_area())
    bar.installEventFilter(_AreaWatcher(bar, _remember_area))
    return bar

class _AreaWatcher(QtCore.QObject):
    def __init__(self, parent, fn):
        super().__init__(parent); self._fn = fn
    def eventFilter(self, obj, ev):
        if ev.type() == QtCore.QEvent.Move: self._fn()
        return False

def _style_bar(bar):
    bar.setStyleSheet(f"QToolBar#StudioToolbarNuke {{ background:{Q.MX_BG}; border:none; spacing:0; padding:0; }}")

def restyle():
    """Re-apply the colors to every open toolbar / panel (after switching the theme)."""
    css = toolbar_css()
    app = QtWidgets.QApplication.instance()
    for w in (app.allWidgets() if app else []):
        if isinstance(w, StudioToolbarNuke):
            w.setStyleSheet(css)
    bar = _TOOLBAR["bar"]
    try:
        if bar is not None: _style_bar(bar)
    except RuntimeError:
        pass

def rebuild():
    """Recreate the toolbar (new size). Panels pick up the new size when reopened."""
    bar, win = _TOOLBAR["bar"], _main_window()
    area = "top"
    try:
        if bar is not None and win is not None:
            a = win.toolBarArea(bar)
            area = next((k for k, v in AREAS.items() if v == a), "top")
            for w in bar.findChildren(StudioToolbarNuke): w.cleanup()
            win.removeToolBar(bar); bar.deleteLater()
    except RuntimeError:
        pass
    _TOOLBAR["bar"] = None
    restyle()
    show_toolbar(area)

def toggle_toolbar():
    bar = _TOOLBAR["bar"]
    try:
        if bar is not None and bar.isVisible():
            bar.hide(); return
    except RuntimeError:
        pass
    show_toolbar()

def startup(tries=40):
    """Called from menu.py: add the toolbar once Nuke's main window exists."""
    if tries == 40:
        QtCore.QTimer.singleShot(4000, check_updates)      # quietly, once Nuke is up
    if not P.load_state().get("nuke_toolbar_visible", True):
        return
    if show_toolbar() is None and tries > 0:
        QtCore.QTimer.singleShot(250, lambda: startup(tries - 1))

def _bar_widget():
    bar = _TOOLBAR["bar"] or show_toolbar()
    try:
        return bar.findChild(StudioToolbarNuke) if bar is not None else None
    except RuntimeError:
        return None

def run(method):
    """Menu commands: call a toolbar action (opens the toolbar if needed)."""
    w = _bar_widget()
    if w is not None:
        getattr(w, method)()

def quick_save():
    run("quick_save")


# ── hooks for new nodes (installed from menu.py) ─────────────────────────────
def _on_write_created():
    w = nuke.thisNode()
    bar = _bar_widget()
    if bar is not None and w is not None:
        try: bar.prepare_write(w)
        except Exception as e: print(f"[STM] new write: {e}")

def create_read():
    """R / Image ▸ Read: Nuke's Read, with the file browser opened in the current folder."""
    bar = _bar_widget()
    try: start = bar.read_start_dir() if bar is not None else None
    except Exception: start = None
    if not start:
        return nuke.createNode("Read")               # Nuke's own behaviour
    files = nuke.getClipname("Read File(s)", default=_fwd(start) + "/", multiple=True)
    if not files: return None
    if isinstance(files, str): files = [files]
    node = None
    for f in files:
        node = nuke.createNode("Read", inpanel=False)
        node["file"].fromUserText(f)
    return node

def install_hooks():
    nuke.addOnUserCreate(_on_write_created, nodeClass="Write")
    try:
        nuke.menu("Nodes").addCommand("Image/Read", "studiotoolbar_nuke.create_read()", "r", icon="Read.png")
    except Exception as e:
        print(f"[STM] Read command: {e}")


# ── updates + about ──────────────────────────────────────────────────────────
_UPDATE = {"info": None}

class _Notifier(QtCore.QObject):
    found = QtCore.Signal(object)

_NOTIFIER = {"obj": None}

def check_updates(force=False):
    """Once a day (or now with force): look for a newer release in the background."""
    import threading, datetime
    today = datetime.date.today().isoformat()
    if not force:
        if not ncfg_bool("nuke_check_updates"): return
        if P.load_state().get("nuke_update_checked") == today: 
            last = P.load_state().get("nuke_update_seen")      # still show what we found today
            if last and U.newer(last.get("version"), VERSION): _on_update_found(last)
            return
    if _NOTIFIER["obj"] is None:
        _NOTIFIER["obj"] = _Notifier()
        _NOTIFIER["obj"].found.connect(_on_update_found)
    def work():
        info = U.latest()
        if info is None: return
        info = dict(info, checked=today)
        try: _NOTIFIER["obj"].found.emit(info)              # saved on the main thread
        except RuntimeError: pass
    threading.Thread(target=work, daemon=True).start()

def _on_update_found(info):
    if info and info.get("checked"):
        P.save_state({"nuke_update_checked": info["checked"], "nuke_update_seen": info})
    if not info or not U.newer(info.get("version"), VERSION):
        _UPDATE["info"] = None; return
    _UPDATE["info"] = info
    w = _bar_widget_if_open()
    if w is not None:
        w._set_status(f"Update {info['version']} available", Q.C_WARN, "Click here to update")

def _bar_widget_if_open():
    bar = _TOOLBAR["bar"]
    try:
        return bar.findChild(StudioToolbarNuke) if bar is not None else None
    except RuntimeError:
        return None

def update_now(parent=None, info=None):
    """Ask, download the release zip and copy it over the toolbar's folder."""
    info = info or _UPDATE["info"]
    if not info: return False
    box = QtWidgets.QMessageBox(QtWidgets.QMessageBox.Question, "Update Studio Toolbar",
        f"Update Studio Toolbar for Nuke from {VERSION} to {info['version']}?\n\n"
        f"The files in\n{_fwd(PLUGIN_ROOT)}\nwill be replaced. Everyone who loads the toolbar "
        "from this folder gets the update.\n\nRestart Nuke afterwards.",
        QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.Cancel, parent)
    if box.exec() != QtWidgets.QMessageBox.Yes: return False
    QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.WaitCursor)
    try:
        U.install(info["url"], PLUGIN_ROOT)
    except Exception as e:
        QtWidgets.QApplication.restoreOverrideCursor()
        QtWidgets.QMessageBox.warning(parent, "Update Studio Toolbar",
            f"The update couldn't be installed:\n{e}\n\nYou can download it from\n{info.get('page', U.REPO_URL)}")
        return False
    QtWidgets.QApplication.restoreOverrideCursor()
    _UPDATE["info"] = None
    w = _bar_widget_if_open()
    if w is not None: w._set_status(f"Updated to {info['version']} · restart Nuke", Q.C_OK, _fwd(PLUGIN_ROOT))
    QtWidgets.QMessageBox.information(parent, "Update Studio Toolbar",
        f"Updated to {info['version']}.\nRestart Nuke to use it.")
    return True


class AboutPanel(QtWidgets.QWidget):
    """Logo, name, version, repo, author — quiet and centered."""

    def __init__(self, parent=None, with_buttons=True):
        super().__init__(parent)
        S = Q.S
        L = QtWidgets.QVBoxLayout(self); L.setContentsMargins(0, S(6), 0, S(6)); L.setSpacing(S(4))
        if os.path.isfile(ICON):
            logo = QtWidgets.QLabel()
            logo.setPixmap(QtGui.QPixmap(ICON).scaled(S(52), S(52), QtCore.Qt.KeepAspectRatio,
                                                        QtCore.Qt.SmoothTransformation))
            logo.setAlignment(QtCore.Qt.AlignHCenter)
            L.addWidget(logo); L.addSpacing(S(4))
        def line(text, obj=None, rich=False):
            l = QtWidgets.QLabel(text); l.setAlignment(QtCore.Qt.AlignHCenter)
            if obj: l.setObjectName(obj)
            if rich: l.setTextFormat(QtCore.Qt.RichText); l.setOpenExternalLinks(True)
            L.addWidget(l); return l
        t = line("Studio Toolbar for Nuke"); f = t.font(); f.setBold(True); f.setPointSizeF(f.pointSizeF() * 1.1); t.setFont(f)
        line(f"Version {VERSION}", "hint")
        L.addSpacing(S(6))
        line(f'<a style="color:{Q.MX_TEXT};" href="{U.REPO_URL}">github.com/{U.REPO}</a>', rich=True)
        line("Javi Bravo", "hint")


class UpdatesRow(QtWidgets.QWidget):
    """[Check for updates]  result  [Update to x.y.z]"""

    def __init__(self, parent=None):
        super().__init__(parent)
        S = Q.S
        row = QtWidgets.QHBoxLayout(self); row.setContentsMargins(0, S(4), 0, S(2)); row.setSpacing(S(10))
        self.check = QtWidgets.QPushButton("Check for updates"); self.check.clicked.connect(self.check_now)
        self.result = QtWidgets.QLabel(""); self.result.setObjectName("hint")
        self.upd = QtWidgets.QPushButton("Update"); self.upd.setVisible(False); self.upd.clicked.connect(self._update)
        row.addWidget(self.check); row.addWidget(self.result, 1); row.addWidget(self.upd)
        self._info = None
        if _UPDATE["info"]: self._show(_UPDATE["info"])

    def _show(self, info):
        if info and U.newer(info["version"], VERSION):
            self._info = info
            self.result.setText(f"Version {info['version']} is available.")
            self.upd.setText(f"Update to {info['version']}"); self.upd.setVisible(True)
        else:
            self.result.setText(f"You have the latest version ({VERSION}).")
            self.upd.setVisible(False)

    def check_now(self, wait=False):
        """Asks GitHub in a helper thread, so Nuke never waits on the network.
        wait=True blocks until the answer (tests)."""
        import threading
        self.check.setEnabled(False); self.result.setText("Checking…")
        if not hasattr(self, "_note"):
            self._note = _Notifier(); self._note.found.connect(self._got)
        note = self._note
        def work():
            info = U.latest()
            try: note.found.emit(info or {})
            except RuntimeError: pass
        t = threading.Thread(target=work, daemon=True); t.start()
        if wait:
            t.join(10); QtWidgets.QApplication.processEvents()

    def _got(self, info):
        try:
            self.check.setEnabled(True)
            if not info:
                self.result.setText("Couldn't reach GitHub. Try again later."); return
            P.save_state({"nuke_update_seen": info})
            _on_update_found(info)
            self._show(info)
        except RuntimeError:
            pass

    def _update(self):
        if update_now(self.window(), self._info):
            self.upd.setVisible(False); self.result.setText("Updated — restart Nuke to use it.")


class AboutDialog(QtWidgets.QDialog):
    """About + updates on its own (used when the toolbar isn't open)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("About Studio Toolbar")
        self.setStyleSheet(Q._dialog_style())
        S = Q.S
        L = QtWidgets.QVBoxLayout(self); L.setContentsMargins(S(28), S(20), S(28), S(18)); L.setSpacing(S(10))
        L.addWidget(AboutPanel(self))
        self.row = UpdatesRow(self); L.addWidget(self.row)
        close = QtWidgets.QPushButton("Close"); close.clicked.connect(self.accept)
        h = QtWidgets.QHBoxLayout(); h.addStretch(); h.addWidget(close); L.addLayout(h)
        # names the tests and older code use
        self.result, self.upd = self.row.result, self.row.upd
        self._check = lambda: self.row.check_now(wait=True)


def about(check=False):
    """Studio Toolbar ▸ About / Check for Updates: Pipeline Setup on its Updates page."""
    w = _bar_widget()
    if w is None:
        dlg = AboutDialog(_main_window())
        if check: QtCore.QTimer.singleShot(0, dlg._check)
        dlg.exec(); return
    w.open_setup("Updates", check=check)
