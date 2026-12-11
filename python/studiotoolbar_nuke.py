# -*- coding: utf-8 -*-
"""
Studio Toolbar for NUKE — pipeline navigation for comp
Author: Javi Bravo (VFX)

Same folder rules, config, look and Setup dialog as Studio Toolbar for MAX / Maya / Houdini /
Blender (~/.studio-toolbar/pipeline_config.ini, pipeline_presets.json and pipeline_state.ini).
Comp lives next to 3D inside each shot:

    <root>/<prefix><PROJECT>/<SEQ>/<SHOT>/Comp/1_projects/<SHOT>_comp_v###.nk
                                          /Comp/2_prerenders · 3_review · 4_publish
                                          /_input/plates          (plates)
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
  ⚙                  Pipeline Setup (shared) · Nuke Setup (Nuke)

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

VERSION = "0.4.3"
NK_EXTS = (".nk",)
STATUS_WIDEST = "Writes set v003 · 12 nodes (selected)"

IMG_EXTS = (".exr", ".dpx", ".cin", ".tif", ".tiff", ".png", ".jpg", ".jpeg", ".tga", ".hdr", ".psd")
MOV_EXTS = (".mov", ".mp4", ".mxf", ".avi")
CAM_EXTS = (".abc", ".fbx", ".nk")
MOVIE_TYPES = ("mov", "mov64", "ffmpeg", "mp4", "mxf")
EXT_OF = {"jpeg": "jpg", "tiff": "tif", "targa": "tga", "cineon": "cin"}

# ── Nuke-only keys in the shared pipeline_config.ini (the other toolbars keep them) ─
NUKE_DEFAULTS = {
    "nuke_depts": json.dumps({
        "Comp": ["0_assets", "1_projects", "2_prerenders", "3_review", "4_publish"],
        "DMP":  ["1_projects", "2_review", "3_publish"],
    }),
    "nuke_plates": "_input/plates",
    "nuke_render_ext": "exr",
}

def ncfg(key):
    return P.cfg().get(key, NUKE_DEFAULTS[key])

def nuke_depts():
    """{dept: [subfolders]} in order."""
    raw = ncfg("nuke_depts")
    try:
        data = json.loads(raw) if isinstance(raw, str) else raw
        out = {str(k): [str(s) for s in v] for k, v in data.items() if str(k).strip()}
        if out: return out
    except Exception:
        pass
    return json.loads(NUKE_DEFAULTS["nuke_depts"])

# Sequence / shot filters, like VFX Explorer (Settings › Pipeline): comma-separated patterns,
# wildcards * ? [0-9], case-insensitive, {project} = the project code. Empty Show = every folder.
FILTER_DEFAULTS = {"seq_show": "[0-9]*", "seq_hide": "", "shot_show": "{project}_*", "shot_hide": ""}

def _pats(key):
    v = P.cfg().get(key)
    v = FILTER_DEFAULTS[key] if v is None else v
    return [x.strip() for x in str(v).replace("\n", ",").split(",") if x.strip()]

def match_any(name, patterns, project=""):
    import fnmatch
    n = name.lower()
    return any(fnmatch.fnmatchcase(n, pat.replace("{project}", project or "").replace("{PROJECT}", project or "").lower())
               for pat in patterns)

def _filter(dirs, show, hide, project):
    if show: dirs = [d for d in dirs if match_any(d, show, project)]
    if hide: dirs = [d for d in dirs if not match_any(d, hide, project)]
    return dirs

def list_sequences(project, base=None):
    if not project: return []
    dirs = [d for d in P.listdirs(P.project_dir(project, base)) if not d.startswith(".")]
    return _filter(dirs, _pats("seq_show"), _pats("seq_hide") + P.seq_exclude(), project)

def list_shots(project, seq, base=None):
    if not (project and seq): return []
    dirs = [d for d in P.listdirs(os.path.join(P.project_dir(project, base), seq)) if not d.startswith(".")]
    return _filter(dirs, _pats("shot_show"), _pats("shot_hide"), project)

ROLES = {
    "projects":   ("project", "script", "work"),
    "prerenders": ("prerender", "precomp", "pre_render"),
    "review":     ("review", "daily", "dailies"),
    "publish":    ("publish", "final", "output", "delivery"),
}

def dept_kind(dept_dir, dept):
    """'task': the dept holds tasks (3D/8_lighting/1_projects) · 'stage': it goes straight to its
    work folders (Comp/1_projects, DMP/2_review)."""
    if (dept or "").lower() == P.DEPT_FOLDER.lower(): return "task"
    if any(k.lower() == (dept or "").lower() for k in nuke_depts()): return "stage"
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

def _seq_entries(folder):
    """Image sequences and movies in a folder: [(label, nuke_text)] — nuke_text is what Read's
    file knob takes from the user ('…/plate.####.exr 1001-1100')."""
    if not folder or not os.path.isdir(folder): return []
    try:
        names = nuke.getFileNameList(_fwd(folder)) or []
    except Exception:
        names = []
    out = []
    for n in sorted(names, key=str.lower):
        fname = n.split(" ")[0]
        if fname.lower().endswith(IMG_EXTS + MOV_EXTS):
            out.append((n, _fwd(os.path.join(folder, fname)) + n[len(fname):]))
    return out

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
        nuke.addOnScriptSave(self._update_attention)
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
        L.addWidget(self.add_btn); L.addSpacing(Q.S(2)); L.addWidget(self.folder_btn)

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
        self.setup_btn = Q.mini_btn("gear", "Pipeline Setup (shared with Max, Maya, Houdini, Blender) · Nuke Setup")
        self.setup_btn.clicked.connect(self._show_setup_menu)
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
        m = QtWidgets.QMenu(self)
        if not self._status_log:
            m.addAction("No actions yet").setEnabled(False)
        else:
            Q.menu_header(m, "Last actions — click to copy the path")
        for when, text, detail in self._status_log:
            a = m.addAction(f"{when}   {text}" + (f"      {detail}" if detail else ""))
            if detail:
                a.triggered.connect(lambda c=False, d=detail: QtWidgets.QApplication.clipboard().setText(d))
        m.exec(QtGui.QCursor.pos())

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

    @staticmethod
    def _fill(cb, items, wanted=None):
        cb.blockSignals(True)
        cb.clear(); cb.addItems(items)
        hit = next((i for i in items if wanted and i.lower() == wanted.lower()), None)
        if hit: cb.setCurrentText(hit)
        cb.setEnabled(bool(items))
        cb.blockSignals(False)

    def _populate_projects(self):
        self._fill(self.project_cb, P.list_projects(self._base), self.state.get("project"))
        self._populate_sequences()

    def _populate_sequences(self):
        self._fill(self.seq_cb, list_sequences(self.project_cb.currentText(), self._base),
                   self.state.get("sequence"))
        self._populate_shots()

    def _populate_shots(self):
        p, s = self.project_cb.currentText(), self.seq_cb.currentText()
        self._fill(self.shot_cb, list_shots(p, s, self._base), self.state.get("shot"))
        self._populate_depts()

    def list_depts(self):
        """Every folder in the shot (Comp, 3D, DMP…): Setup order first, then the rest.
        Folders starting with _ or . (_input…) are left out."""
        p, s, sh, _ = self.sel()
        sd = P.shot_dir(p, s, sh, self._base)
        if not sd: return []
        dirs = [d for d in P.listdirs(sd) if not d.startswith(("_", "."))]
        order = [n.lower() for n in nuke_depts()] + [P.DEPT_FOLDER.lower()]
        return sorted(dirs, key=lambda d: (order.index(d.lower()) if d.lower() in order else len(order), d.lower()))

    def _populate_depts(self):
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
        dd = self.dept_dir()
        return bool(dd) and dept_kind(dd, self.dept_cb.currentText()) == "task"

    def _populate_tasks(self):
        """Tasks of the dept (3D › 8_lighting). Keeps the last task when the new shot has it."""
        if self.is_task_dept():
            self._fill(self.task_cb, P.listdirs(self.dept_dir()), self.state.get("nuke_task"))
        else:
            self._fill(self.task_cb, [])
        self._remember()

    # ── folders of the selection ──────────────────────────────────────────────
    def dept_subs(self, dept):
        """Template subfolders of a dept (Nuke Setup), or the task subfolders (Pipeline Setup) for 3D."""
        if (dept or "").lower() == P.DEPT_FOLDER.lower():
            return P.subfolders()
        cfg = nuke_depts()
        return next((v for k, v in cfg.items() if k.lower() == (dept or "").lower()), [])

    def _dirs(self):
        p, s, sh, d = self.sel()
        shot = P.shot_dir(p, s, sh, self._base)
        out = {"shot": shot, "dept": None, "work": None, "projects": None, "prerenders": None,
               "review": None, "publish": None, "plates": None}
        if not shot: return out
        out["plates"] = os.path.join(shot, *[x for x in ncfg("nuke_plates").replace("\\", "/").split("/") if x])
        if not d: return out
        dd = os.path.join(shot, d)
        out["dept"] = dd
        if self.is_task_dept():
            t = self.task()
            if not t: return out
            work, tmpl = os.path.join(dd, t), P.subfolders()
        else:
            work, tmpl = dd, self.dept_subs(d)
        out["work"] = work
        # roles from what's on disk first, then from the Setup template
        subs = P.listdirs(work) + tmpl
        for role in ("projects", "prerenders", "review", "publish"):
            name = find_role(subs, role)
            out[role] = os.path.join(work, _existing(work, name)) if name else None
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
            self.get_from_file(quiet=True); self._update_attention()
        except RuntimeError:
            self.cleanup()

    def cleanup(self):
        for fn, cb in ((nuke.removeOnScriptLoad, self._on_script_load),
                       (nuke.removeOnScriptSave, self._update_attention)):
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
        for name, subs in nuke_depts().items():
            done = name.lower() in have
            a = m.addAction(("✓  " if done else "") + f"{name}      " + ", ".join(subs))
            a.setEnabled(not done)
            a.triggered.connect(lambda c=False, n=name: self._create_dept(n))
        three_d = os.path.join(sd, _existing(sd, P.DEPT_FOLDER))
        have_t = {t.lower() for t in P.listdirs(three_d)}
        sub = m.addMenu(f"{P.DEPT_FOLDER} task")
        for t in P.tasks_template():
            a = sub.addAction(("✓  " if t.lower() in have_t else "     ") + t)
            a.setEnabled(t.lower() not in have_t)
            a.triggered.connect(lambda c=False, tt=t: self._create_task(tt))
        plates = self._dirs()["plates"]
        m.addSeparator()
        a = m.addAction(("✓  " if os.path.isdir(plates) else "") + _fwd(ncfg("nuke_plates")) + "      plates")
        a.setEnabled(not os.path.isdir(plates))
        a.triggered.connect(lambda: self._make(plates, "Plates folder created"))
        m.exec(self.add_btn.mapToGlobal(QtCore.QPoint(0, self.add_btn.height())))

    def _create_dept(self, dept):
        p, s, sh, _ = self.sel()
        d = os.path.join(P.shot_dir(p, s, sh, self._base), dept)
        try:
            os.makedirs(d, exist_ok=True)
            for sub in self.dept_subs(dept):
                os.makedirs(os.path.join(d, sub), exist_ok=True)
        except Exception as e:
            self._set_status("Create folder error", Q.C_ERR); print(f"[STM] create dept: {e}"); return
        self.state["nuke_dept"] = dept
        self._populate_depts()
        self._set_status(f"{dept} created", Q.C_OK, _fwd(d))

    def _create_task(self, task):
        p, s, sh, _ = self.sel()
        try:
            d = P.create_task(p, s, sh, task, self._base)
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
        folder = self._dirs()["projects"]
        files = P.list_scenes(folder, NK_EXTS)
        if not files:
            m.addAction("No scripts here yet").setEnabled(False); return
        Q.menu_header(m, "Recent in " + "  ›  ".join(x for x in (self.dept_cb.currentText(), self.task()) if x))
        current = os.path.normcase(os.path.normpath(_script_path())) if _script_path() else ""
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

        def seq_section(title, folder, deep=True):
            Q.menu_header(m, title)
            items = []
            if folder and os.path.isdir(folder):
                items = [("", e) for e in _seq_entries(folder)]
                if deep:
                    for sub in P.listdirs(folder):
                        items += [(sub, e) for e in _seq_entries(os.path.join(folder, sub))]
            if not items:
                m.addAction("    nothing yet").setEnabled(False)
            for sub, (label, text) in items[:25]:
                a = m.addAction(("    " + sub + "  /  " if sub else "    ") + label)
                a.triggered.connect(lambda c=False, t=text: self.import_read(t))

        seq_section("Plates", d["plates"])
        if d["dept"] and d["prerenders"] and d["prerenders"] != d["publish"]:
            seq_section("Prerenders", d["prerenders"])

        # 3D renders + cameras: <shot>/3D/<task>/<publish>/
        three_d = os.path.join(d["shot"], _existing(d["shot"], P.DEPT_FOLDER))
        pub_name = P.cfg().get("sub_publish", "3_publish")
        renders, cams = [], []
        for task in P.listdirs(three_d):
            pub = os.path.join(three_d, task, pub_name)
            if not os.path.isdir(pub): continue
            for sub in P.listdirs(pub):
                renders += [(task, sub, e) for e in _seq_entries(os.path.join(pub, sub))]
            for root, dirs, files in self._walk2(pub):
                cams += [(task, os.path.join(root, f)) for f in files if f.lower().endswith(CAM_EXTS)]
        Q.menu_header(m, "3D renders")
        if not renders: m.addAction("    nothing yet").setEnabled(False)
        for task, sub, (label, text) in renders[:25]:
            m.addAction(f"    {P.task_clean(task)}  /  {label}") \
             .triggered.connect(lambda c=False, t=text: self.import_read(t))
        Q.menu_header(m, "Cameras / geo")
        if not cams: m.addAction("    nothing yet").setEnabled(False)
        cams.sort(key=lambda x: os.path.getmtime(x[1]), reverse=True)
        for task, path in cams[:15]:
            m.addAction(f"    {P.task_clean(task)}  /  {os.path.basename(path)}") \
             .triggered.connect(lambda c=False, pp=path: self.import_camera(pp))

        m.addSeparator()
        m.addAction("Script range && format from selected Read").triggered.connect(self.match_root_to_read)

    @staticmethod
    def _walk2(top):
        """os.walk limited to two levels (publish/ and publish/<version>/)."""
        base = top.rstrip("\\/").count(os.sep)
        for root, dirs, files in os.walk(top):
            yield root, dirs, files
            if root.count(os.sep) - base >= 1:
                dirs[:] = []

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

    def write_targets(self, writes):
        """(targets, (version, pad)) for the given Writes, or (None, reason).
        target = dict(write, folder, base, ext, movie)."""
        cur = _script_path()
        if not cur:
            return None, "Save the script first"
        d = self._dirs()
        if not d["work"]:
            return None, "Select a dept / task first"
        raw = os.path.splitext(os.path.basename(cur))[0]
        if self.shotname_chk.isChecked():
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
    def _show_setup_menu(self):
        m = QtWidgets.QMenu(self)
        m.addAction(Q.mini_icon("gear"), "Pipeline Setup…  (shared with Max, Maya, Houdini, Blender)") \
         .triggered.connect(self.open_setup)
        m.addAction(Q.mini_icon("gear"), "Nuke Setup…  (filters, departments, plates)").triggered.connect(self.open_comp_setup)
        m.addSeparator()
        a = m.addAction("Nuke colors  (off = Studio Toolbar / Max look)")
        a.setCheckable(True); a.setChecked(theme_mode() == "nuke")
        a.toggled.connect(self.set_theme)
        m.exec(self.setup_btn.mapToGlobal(QtCore.QPoint(0, self.setup_btn.height())))

    def set_theme(self, nuke_colors):
        P.save_state({"nuke_theme": "nuke" if nuke_colors else "max"})
        restyle()
        self._set_status("Nuke colors" if nuke_colors else "Max colors", Q.C_OK)

    def open_setup(self):
        dlg = Q.PipelineSetupDialog(self, host="Nuke", version=VERSION, scene_label="Script filename")
        if dlg.exec():
            self._after_setup("Setup saved")

    def open_comp_setup(self):
        dlg = CompSetupDialog(self)
        if dlg.exec():
            if getattr(dlg, "size_changed", False):
                QtCore.QTimer.singleShot(0, rebuild)      # new sizes: rebuild the bar
            else:
                self._after_setup("Nuke setup saved")

    def _after_setup(self, msg):
        self._base = P.pipeline_base(_script_path() or None)
        self._populate_projects()
        self._set_status(msg, Q.C_OK)


class CompSetupDialog(QtWidgets.QDialog):
    """Nuke-only keys, saved in the shared pipeline_config.ini (the other toolbars keep them)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Nuke Setup  —  Studio Toolbar for NUKE  v{VERSION}")
        self.setStyleSheet(Q._dialog_style())
        self.setMinimumWidth(Q.S(560))
        L = QtWidgets.QVBoxLayout(self)
        L.setContentsMargins(Q.S(16), Q.S(14), Q.S(16), Q.S(14)); L.setSpacing(Q.S(6))

        def hint(t):
            l = QtWidgets.QLabel(t); l.setWordWrap(True); l.setStyleSheet(f"color:{Q.MX_TEXT_DIM};"); return l

        L.addWidget(QtWidgets.QLabel("Folder filters  (comma-separated · wildcards * ? [0-9] · {project} = project code)"))
        grid = QtWidgets.QGridLayout(); grid.setHorizontalSpacing(Q.S(8)); grid.setVerticalSpacing(Q.S(4))
        self.filters = {}
        for r, (lvl, label) in enumerate((("seq", "Sequence / Episode"), ("shot", "Shot"))):
            grid.addWidget(QtWidgets.QLabel(label), r, 0)
            for c, kind in enumerate(("show", "hide")):
                key = f"{lvl}_{kind}"
                e = QtWidgets.QLineEdit(", ".join(_pats(key)))
                e.setPlaceholderText("Show: all folders" if kind == "show" else "Hide: none")
                e.setToolTip(("Show only the folders that match" if kind == "show" else "Hide the folders that match")
                             + "\ne.g. Wanka: seq [0-9]* · shot {project}_*  —  other studios: EP*, SQ*, sh*…")
                self.filters[key] = e
                grid.addWidget(QtWidgets.QLabel(kind.capitalize()), r, 1 + c * 2)
                grid.addWidget(e, r, 2 + c * 2)
        L.addLayout(grid)
        L.addWidget(hint("Sequences are also hidden by the Pipeline Setup's exclude list (3D, FOOTAGE…). "
                         "Saved in the shared config."))
        L.addSpacing(Q.S(8))
        L.addWidget(QtWidgets.QLabel("Departments (one per line — name: subfolders)"))
        self.depts = QtWidgets.QPlainTextEdit()
        self.depts.setPlainText("\n".join(f"{k}: {', '.join(v)}" for k, v in nuke_depts().items()))
        self.depts.setFixedHeight(Q.S(90))
        self.depts.setStyleSheet(f"QPlainTextEdit {{ color: {Q.MX_TEXT}; background-color: {Q.MX_BG_INPUT};"
                                 f" border: 1px solid {Q.MX_BORDER}; }}")
        L.addWidget(self.depts)
        L.addWidget(hint("Templates for + (the DEPT dropdown lists every folder of the shot; 3D uses its "
                         "tasks from the Pipeline Setup). Subfolders are found by name: "
                         "…project… = scripts · …prerender… = prerenders · …review… = mov / dailies · "
                         "…publish… = final renders."))
        L.addSpacing(Q.S(8))
        L.addWidget(QtWidgets.QLabel("Plates folder (inside the shot)"))
        self.plates = QtWidgets.QLineEdit(_fwd(ncfg("nuke_plates")))
        L.addWidget(self.plates)
        L.addSpacing(Q.S(8))
        L.addWidget(QtWidgets.QLabel("Toolbar size"))
        self.size = QtWidgets.QComboBox()
        for key, label in (("small", "Small — one point under Nuke's text, compact (default)"),
                           ("normal", "Normal — Nuke's text size"), ("large", "Large")):
            self.size.addItem(label, key)
        self.size.setCurrentIndex(max(0, self.size.findData(size_mode())))
        L.addWidget(self.size)
        L.addSpacing(Q.S(8))
        L.addWidget(QtWidgets.QLabel("Render format for Writes without one"))
        self.ext = QtWidgets.QComboBox(); self.ext.addItems(["exr", "dpx", "tiff", "png"])
        self.ext.setCurrentText(str(ncfg("nuke_render_ext")))
        L.addWidget(self.ext)
        L.addSpacing(Q.S(10))
        bb = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Save | QtWidgets.QDialogButtonBox.Cancel)
        bb.accepted.connect(self._save); bb.rejected.connect(self.reject)
        L.addWidget(bb)

    def _save(self):
        data = {}
        for line in self.depts.toPlainText().splitlines():
            name, _, subs = line.partition(":")
            if name.strip():
                data[name.strip()] = [s.strip() for s in subs.split(",") if s.strip()]
        if not data:
            QtWidgets.QMessageBox.warning(self, "Nuke Setup", "At least one department is required."); return
        try:
            P.save_cfg({**{k: e.text().strip() for k, e in self.filters.items()},
                        "nuke_depts": json.dumps(data),
                        "nuke_plates": self.plates.text().strip().strip("/\\") or "_input/plates",
                        "nuke_render_ext": self.ext.currentText()})
        except Exception as e:
            QtWidgets.QMessageBox.critical(self, "Nuke Setup", f"Could not save the config:\n{e}"); return
        self.size_changed = self.size.currentData() != size_mode()
        P.save_state({"nuke_ui_size": self.size.currentData()})
        self.accept()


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
