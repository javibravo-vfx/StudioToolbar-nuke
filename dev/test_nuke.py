"""Fake `nuke`, build the real toolbar with PySide6 offscreen, test it and save PNGs.
    pip install PySide6-Essentials
    QT_QPA_PLATFORM=offscreen python dev/test_nuke.py [out_dir]
"""
import os, sys, types, tempfile, re, json
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[1] if len(sys.argv) > 1 else HERE
home = tempfile.mkdtemp(); os.environ["HOME"] = home; os.environ["USERPROFILE"] = home
root = tempfile.mkdtemp(); os.environ["STM_ROOT"] = root
sys.path.insert(0, HERE); import make_tree; make_tree.make(root)
sys.path.insert(0, os.path.join(HERE, "..", "python"))
J = lambda *p: os.path.join(root, *p).replace("\\", "/")
SHOT = J("VFX-MOR", "010", "MOR_010_0010")

# ── fake nuke ─────────────────────────────────────────────────────────────────
nuke = types.ModuleType("nuke"); nuke.GUI = True
CALLS, NODES, CBS = [], [], {"load": [], "save": []}
class Knob:
    def __init__(self, node, v=""): self.node, self.v = node, v
    def value(self): return self.v
    def setValue(self, v): self.v = v
    def fromUserText(self, t):
        m = re.match(r"^(.*?)(?: (\d+)-(\d+))?$", t)
        self.v = m.group(1)
        if m.group(2): self.node["first"].v, self.node["last"].v = int(m.group(2)), int(m.group(3))
class Fmt:
    def __init__(self, w, h, n=None): self.w, self.h, self.n = w, h, n
    def width(self): return self.w
    def height(self): return self.h
    def pixelAspect(self): return 1.0
    def name(self): return self.n
class Node:
    def __init__(self, cls, name=None, **knobs):
        self.cls, self.nm, self.sel = cls, name or f"{cls}{len(NODES)+1}", False
        self.k = {n: Knob(self, v) for n, v in knobs.items()}
    def __getitem__(self, n): return self.k[n]
    def knob(self, n): return self.k.get(n)
    def Class(self): return self.cls
    def name(self): return self.nm
    def setSelected(self, s): self.sel = s
    def isSelected(self): return self.sel
    def format(self): return Fmt(4096, 2160)
class Root(Node):
    path = ""; mod = False
    def name(self): return self.path or "Root"
    def modified(self): return self.mod
ROOT = Root("Root", first_frame=1, last_frame=100, format="HD_1080")
nuke.root = lambda: ROOT
KNOBS = {"Read": dict(file="", first=1, last=1), "Write": dict(file="", file_type="", create_directories=False),
         "Camera3": dict(read_from_file=False, file="")}
def createNode(cls, inpanel=True):
    n = Node(cls, **KNOBS.get(cls, {})); NODES.append(n); CALLS.append(("create", cls)); return n
nuke.createNode = createNode
nuke.allNodes = lambda cls=None: [n for n in NODES if cls is None or n.cls == cls]
nuke.selectedNodes = lambda cls=None: [n for n in NODES if n.sel and (cls is None or n.cls == cls)]
nuke.delete = lambda n: NODES.remove(n)
nuke.nodePaste = lambda p: CALLS.append(("paste", p))
nuke.addFormat = lambda s: CALLS.append(("addFormat", s))
def getFileNameList(d):
    seqs, out = {}, []
    for f in sorted(os.listdir(d)):
        if os.path.isdir(os.path.join(d, f)): continue
        m = re.match(r"^(.*?)(\d{4})(\.\w+)$", f)
        if m: seqs.setdefault(m.group(1) + "####" + m.group(3), []).append(int(m.group(2)))
        else: out.append(f)
    return out + [f"{k} {min(v)}-{max(v)}" for k, v in seqs.items()]
nuke.getFileNameList = getFileNameList
UI_RET = {}
nuke.getFilename = lambda *a, **k: (CALLS.append(("getFilename", a, k)), UI_RET.get("file"))[1]
def scriptOpen(p): CALLS.append(("open", p)); ROOT.path = p; [cb() for cb in CBS["load"]]
def scriptSaveAs(p, overwrite=-1): CALLS.append(("saveas", p)); open(p, "w").close(); ROOT.path = p
nuke.scriptOpen, nuke.scriptSaveAs = scriptOpen, scriptSaveAs
def scriptClear(): CALLS.append(("clear",)); NODES.clear(); ROOT.path = ""
nuke.scriptClear = scriptClear
nuke.scriptSave = lambda: CALLS.append(("save",))
nuke.addOnScriptLoad = lambda f: CBS["load"].append(f)
nuke.addOnScriptSave = lambda f: CBS["save"].append(f)
nuke.removeOnScriptLoad = lambda f: CBS["load"].remove(f)
nuke.removeOnScriptSave = lambda f: CBS["save"].remove(f)
sys.modules["nuke"] = nuke

from PySide6 import QtWidgets, QtCore
app = QtWidgets.QApplication([])
import studiotoolbar_nuke as T, stm_pipeline as P, stm_qt as Q_
from PySide6 import QtGui
QtWidgets.QMessageBox.exec = lambda self: QtWidgets.QMessageBox.Discard   # answer dialogs in tests

ok = 0
def check(cond, msg):
    global ok
    assert cond, msg; ok += 1; print("  ✓", msg)

w = T.StudioToolbarNuke(); w.resize(1500, 36); w.show(); app.processEvents()
check(w.project_cb.currentText() == "MOR", "projects listed")
check([w.seq_cb.itemText(i) for i in range(w.seq_cb.count())] == ["010", "020"], "sequences filtered (FOOTAGE/3D out)")
check(w.shot_cb.currentText() == "MOR_010_0010", "shot")
check("notashot" not in [w.shot_cb.itemText(i) for i in range(w.shot_cb.count())], "shot filter {project}_*")
check([w.dept_cb.itemText(i) for i in range(w.dept_cb.count())] == ["Comp", "3D"], "depts: every shot folder, _input left out")
check(not w.task_cb.isEnabled(), "Comp has no task dropdown")
check(w.dept_cb.currentText() == "Comp", "dept defaults to Comp")
d = w._dirs()
check(d["projects"].endswith("Comp/1_projects".replace("/", os.sep)) and d["publish"].endswith("4_publish")
      and d["prerenders"].endswith("2_prerenders") and d["review"].endswith("3_review"), "Comp roles by name")

# SAVE: untitled script → <shot>_comp_v003
nxt = w._next_path()
check(os.path.basename(nxt) == "MOR_010_0010_comp_v003.nk", f"next version {os.path.basename(nxt)}")
w.quick_save()
check(ROOT.path.endswith("MOR_010_0010_comp_v003.nk") and os.path.isfile(ROOT.path), "quick save writes v003")
# a script with its own description keeps it
ROOT.path = J("VFX-MOR/010/MOR_010_0010/Comp/1_projects/MOR_010_0010_comp_keying_v004.nk")
check(os.path.basename(w._next_path()) == "MOR_010_0010_comp_keying_v005.nk", "version-up keeps the description")

# GET from another shot
w.shot_cb.setCurrentText("MOR_010_0020"); app.processEvents()
check([w.dept_cb.itemText(i) for i in range(w.dept_cb.count())] == ["Comp", "DMP", "3D"], "0020 lists Comp, DMP, 3D (Setup order)")
w._update_attention()
check(w.get_btn.property("attention") is True, "GET turns amber when the script is elsewhere")
w.get_from_file(); w._update_attention()
check(w.shot_cb.currentText() == "MOR_010_0010" and w.dept_cb.currentText() == "Comp"
      and not w.get_btn.property("attention"), "GET fills the dropdowns from the script")
check([w.seq_cb.itemText(i) for i in range(w.seq_cb.count())] == ["010", "020"], "seq filter [0-9]* (edit hidden)")

# OPEN from the recent menu
w._fill_open_menu()
acts = [a for a in w._open_menu.actions() if a.isEnabled()]
check(len(acts) == 4, "open menu lists the 4 scripts")
acts[-1].trigger()
check(("clear",) in CALLS and CALLS[-1][0] == "open", "open loads in this session (clear + open)")

# IMPORT
w._fill_import_menu()
labels = [a.text() for a in w._import_menu.actions()]
check(any("aPlate_v01.####.exr 1001-1010" in l for l in labels), "plates listed as sequences")
check(any("cleanplate" in l for l in labels), "plate subfolders listed")
check(any("lighting" in l and "v003" in l for l in labels), "3D renders listed")
check(any("camera_v001.abc" in l for l in labels) and any("camera_v001.nk" in l for l in labels), "cameras listed")
NODES.clear()
next(a for a in w._import_menu.actions() if "aPlate" in a.text()).trigger()
r = NODES[-1]
check(r.cls == "Read" and r["file"].value().endswith("aPlate_v01.####.exr") and r["last"].value() == 1010, "Read from plate")
check(ROOT["first_frame"].value() == 1001 and ROOT["last_frame"].value() == 1010, "first Read sets the script range")
next(a for a in w._import_menu.actions() if a.text().strip().endswith(".abc")).trigger()
check(NODES[-1].cls == "Camera3" and NODES[-1]["read_from_file"].value() is True, "camera from .abc")

# SET WRITES
ROOT.path = J("VFX-MOR/010/MOR_010_0010/Comp/1_projects/MOR_010_0010_comp_v003.nk")
NODES.clear()
wm = Node("Write", "Write1", **KNOBS["Write"]); wp = Node("Write", "Write_precomp_bg", **KNOBS["Write"])
wv = Node("Write", "Write_review", file="", file_type="mov", create_directories=False)
NODES.extend([wm, wp, wv])
w.set_writes()
pub = J("VFX-MOR/010/MOR_010_0010/Comp")
check(wm["file"].value() == f"{pub}/4_publish/MOR_010_0010_comp_v003/MOR_010_0010_comp_v003_####.exr", "main write → publish")
check(wp["file"].value() == f"{pub}/2_prerenders/MOR_010_0010_comp_precomp_bg_v003/MOR_010_0010_comp_precomp_bg_v003_####.exr", "'pre' write → prerenders")
check(wv["file"].value() == f"{pub}/3_review/MOR_010_0010_comp_v003.mov", "mov write → review")
check(wm["file_type"].value() == "exr" and wm["create_directories"].value() is True, "exr + create directories")
# existing renders → New version
os.makedirs(J("VFX-MOR/010/MOR_010_0010/Comp/4_publish/MOR_010_0010_comp_v003"))
open(J("VFX-MOR/010/MOR_010_0010/Comp/4_publish/MOR_010_0010_comp_v003/x_1001.exr"), "w").close()
def pick_new(self):
    self._clicked = [b for b in self.buttons() if b.text() == "New version"][0]; return 0
QtWidgets.QMessageBox.exec = pick_new
QtWidgets.QMessageBox.clickedButton = lambda self: getattr(self, "_clicked", None)
w.set_writes()
check("_comp_v004/MOR_010_0010_comp_v004_####.exr" in wm["file"].value()
      and wv["file"].value().endswith("comp_v004.mov"), "existing renders → New version v004 for all")
wm.sel = True; w.shotname_chk.setChecked(True)
ROOT.path = J("VFX-MOR/010/MOR_010_0010/Comp/1_projects/MOR_010_0010_comp_keying_v004.nk")
QtWidgets.QMessageBox.exec = lambda self: 0
w.set_writes()
check(wm["file"].value().endswith("MOR_010_0010_comp_v004/MOR_010_0010_comp_v004_####.exr")
      and "(selected)" in w._status_log[0][1], "SHOT NAME + only selected")
w.shotname_chk.setChecked(False)

# 3D › task: lighting scripts, kept across shots
ROOT.path = ""
w.shot_cb.setCurrentText("MOR_010_0010"); w.dept_cb.setCurrentText("3D"); app.processEvents()
check(w.task_cb.isEnabled() and [w.task_cb.itemText(i) for i in range(w.task_cb.count())] == ["1_matchmove", "8_lighting"], "3D lists its tasks")
w.task_cb.setCurrentText("8_lighting"); app.processEvents()
check(os.path.basename(w._next_path()) == "MOR_010_0010_lighting_v003.nk"
      and "8_lighting" in w._next_path(), "lighting: next version in 3D/8_lighting/1_projects")
w.shot_cb.setCurrentText("MOR_010_0020"); app.processEvents()
check(w.dept_cb.currentText() == "3D" and w.task_cb.currentText() == "8_lighting", "changing shot keeps 3D › 8_lighting")
w.dept_cb.setCurrentText("Comp"); app.processEvents(); w.dept_cb.setCurrentText("3D"); app.processEvents()
check(w.task_cb.currentText() == "8_lighting", "Comp and back keeps the task")
ROOT.path = J("VFX-MOR/010/MOR_010_0010/3D/8_lighting/1_projects/MOR_010_0010_lighting_v002.nk")
w.dept_cb.setCurrentText("Comp"); app.processEvents()
w._update_attention(); check(w.get_btn.property("attention") is True, "GET amber: script is in 3D › lighting")
w.get_from_file(); w._update_attention()
check((w.shot_cb.currentText(), w.dept_cb.currentText(), w.task_cb.currentText()) == ("MOR_010_0010", "3D", "8_lighting")
      and not w.get_btn.property("attention"), "GET picks dept + task")
NODES.clear(); wl = Node("Write", "Write1", **KNOBS["Write"]); NODES.append(wl)
QtWidgets.QMessageBox.exec = lambda self: 0
w.set_writes()
check(wl["file"].value() == J("VFX-MOR/010/MOR_010_0010/3D/8_lighting/3_publish/MOR_010_0010_lighting_v002/MOR_010_0010_lighting_v002_####.exr"),
      "lighting write → 3D/8_lighting/3_publish")
# filters from the Setup
P.save_cfg({"shot_show": ""}); w._populate_shots()
check("notashot" in [w.shot_cb.itemText(i) for i in range(w.shot_cb.count())], "empty Show = every folder")
P.save_cfg({"shot_show": "{project}_*"}); w._populate_shots()
w.dept_cb.setCurrentText("Comp"); app.processEvents()

# + dept
w.shot_cb.setCurrentText("MOR_010_0030"); app.processEvents()
import shutil; shutil.rmtree(J("VFX-MOR/010/MOR_010_0030/Comp"))
w._populate_depts(); check([w.dept_cb.itemText(i) for i in range(w.dept_cb.count())] == ["3D"], "shot without Comp (only 3D)")
w._create_dept("Comp")
check(w.dept_cb.currentText() == "Comp" and os.path.isdir(J("VFX-MOR/010/MOR_010_0030/Comp/2_prerenders")), "+ creates Comp with subfolders")

# config: nuke keys saved in the shared file, other keys kept
P.save_cfg({"tasks": "1_matchmove,7_fx"})
P.save_cfg({"nuke_plates": "plates"})
c = json.load(open(P.CONFIG_PATH))
check(c["tasks"] == "1_matchmove,7_fx" and c["nuke_plates"] == "plates", "shared config keeps both")
P.save_cfg({"nuke_plates": "_input/plates"})

# theme: Nuke colors by default (fallback greys when the palette isn't dark), Max look as an option
check(T.theme_mode() == "nuke" and Q_.MX_BG == "#232323", "Nuke colors by default (fallback #232323)")
pal = app.palette(); pal.setColor(QtGui.QPalette.Window, QtGui.QColor("#323232"))
pal.setColor(QtGui.QPalette.Base, QtGui.QColor("#262626")); pal.setColor(QtGui.QPalette.WindowText, QtGui.QColor("#e0e0e0"))
app.setPalette(pal); T.restyle()
check(Q_.MX_BG == "#323232" and Q_.MX_BG_INPUT == "#262626", "follows Nuke's palette (#323232)")
w.set_theme(False)
check(Q_.MX_BG == "#3c3c3c" and P.load_state()["nuke_theme"] == "max", "Max look option")
w.set_theme(True)
pal.setColor(QtGui.QPalette.Window, QtGui.QColor("#232323")); pal.setColor(QtGui.QPalette.Base, QtGui.QColor("#1b1b1b"))
pal.setColor(QtGui.QPalette.WindowText, QtGui.QColor("#c8c8c8")); app.setPalette(pal); T.restyle()

# CLOSE
ROOT.path = J("VFX-MOR/010/MOR_010_0010/Comp/1_projects/MOR_010_0010_comp_v003.nk"); ROOT.mod = False
w.close_script()
check(ROOT.path == "" and w._status_log[0][1] == "Closed MOR_010_0010_comp_v003.nk", "CLOSE clears the script")
ROOT.path = J("VFX-MOR/010/MOR_010_0010/Comp/1_projects/MOR_010_0010_comp_v003.nk"); ROOT.mod = True
QtWidgets.QMessageBox.exec = lambda self: QtWidgets.QMessageBox.Cancel
w.close_script(); check(ROOT.path != "", "CLOSE with changes → Cancel keeps it")
ROOT.mod = False
# size presets
check(T.size_mode() == "small" and abs(Q_.S(100) - 90) <= 1, "Small by default: 10% more compact")
check("font-size: %gpt" % (app.font().pointSizeF() - 1) in T.toolbar_css(), "font one point under the app's")

# ── screenshots ───────────────────────────────────────────────────────────────
ROOT.path = J("VFX-MOR/010/MOR_010_0010/Comp/1_projects/MOR_010_0010_comp_v003.nk")
w.get_from_file(); app.processEvents()
QtWidgets.QApplication.setFont(app.font())
w.resize(2576, 34); app.processEvents()
w.fit_to_viewer(); app.processEvents()
check(w.pipeline_lbl.geometry().left() >= Q_.S(40) and w.setup_btn.geometry().right() > 2576 - Q_.S(20),
      "no viewer: clear of the left toolbar, ⚙ at the right end")
check(w.shot_cb.width() == Q_.S(340), "shot dropdown grows up to its cap")
w.grab().save(os.path.join(OUT, "nuke_bar_wide.png"))
w.resize(1500, 34); app.processEvents()
w.grab().save(os.path.join(OUT, "nuke_bar.png"))
w.dept_cb.setCurrentText("3D"); w.task_cb.setCurrentText("8_lighting"); app.processEvents()
w.grab().save(os.path.join(OUT, "nuke_bar_3d.png")); w.dept_cb.setCurrentText("Comp"); app.processEvents()
w.set_theme(False); app.processEvents(); w.grab().save(os.path.join(OUT, "nuke_bar_maxlook.png")); w.set_theme(True); app.processEvents()
for name, menu, fill in (("import", w._import_menu, w._fill_import_menu), ("open", w._open_menu, w._fill_open_menu)):
    fill(); menu.adjustSize(); menu.show(); app.processEvents(); menu.grab().save(os.path.join(OUT, f"nuke_menu_{name}.png")); menu.hide()
dlg = T.CompSetupDialog(); dlg.show(); app.processEvents(); dlg.grab().save(os.path.join(OUT, "nuke_comp_setup.png"))

# toolbar on a main window
win = QtWidgets.QMainWindow(); win.resize(2576, 500)
central = QtWidgets.QWidget(); hl = QtWidgets.QHBoxLayout(central); hl.setContentsMargins(0, 0, 0, 0); hl.setSpacing(0)
nodes = QtWidgets.QLabel("|"); nodes.setFixedWidth(40)                 # Nuke's left toolbar
split = QtWidgets.QSplitter(); viewer = QtWidgets.QLabel("Viewer"); viewer.setWindowTitle("Viewer1")
props = QtWidgets.QLabel("Properties"); props.setWindowTitle("Properties")
split.addWidget(viewer); split.addWidget(props); hl.addWidget(nodes); hl.addWidget(split)
win.setCentralWidget(central)
win.show(); app.processEvents(); split.setSizes([1972, 564]); app.processEvents()
bar = T.show_toolbar(); app.processEvents()
check(bar is not None and win.toolBarArea(bar) == QtCore.Qt.TopToolBarArea, "toolbar docked on top of the main window")
tb = bar.findChild(T.StudioToolbarNuke); tb.fit_to_viewer(); app.processEvents()
x0 = viewer.mapTo(win, QtCore.QPoint(0, 0)).x(); x1 = x0 + viewer.width()
l = tb.pipeline_lbl.mapTo(win, QtCore.QPoint(0, 0)).x(); r = tb.setup_btn.mapTo(win, QtCore.QPoint(tb.setup_btn.width(), 0)).x()
check(x0 <= l <= x0 + 12 and x1 - 12 <= r <= x1, f"PIPELINE starts at the Viewer's left edge ({l} vs {x0}), ⚙ ends at its right edge ({r} vs {x1})")
split.setSizes([1400, 1136]); app.processEvents(); tb._update_attention(); app.processEvents()
r2 = tb.setup_btn.mapTo(win, QtCore.QPoint(tb.setup_btn.width(), 0)).x()
check(r2 == r, "doesn't follow panel changes on its own")
split.setSizes([1972, 564]); app.processEvents(); tb.fit_to_viewer(); app.processEvents()
win.grab().save(os.path.join(OUT, "nuke_window.png"))
w.cleanup()
print(f"\n{ok} checks OK")
