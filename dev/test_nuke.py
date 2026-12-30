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
    def setInput(self, i, n): self.inputs = getattr(self, "inputs", {}); self.inputs[i] = n
    def input(self, i): return getattr(self, "inputs", {}).get(i)
class Root(Node):
    path = ""; mod = False
    def name(self): return self.path or "Root"
    def modified(self): return self.mod
ROOT = Root("Root", first_frame=1, last_frame=100, format="HD_1080")
nuke.root = lambda: ROOT
KNOBS = {"Read": dict(file="", first=1, last=1), "OCIOCDLTransform": dict(read_from_file=False, file=""),
         "OCIOFileTransform": dict(file=""), "Write": dict(file="", file_type="", create_directories=False),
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
nuke.IMAGE, nuke.SCRIPT, nuke.GEO = 1, 2, 4
FAVS = {}
nuke.addFavoriteDir = lambda name, path, typ=0, tooltip="", **k: FAVS.__setitem__(name, path)
def removeFavoriteDir(name, *a):
    FAVS.pop(name, None)
nuke.removeFavoriteDir = removeFavoriteDir
class _Viewer:
    def __init__(self): self.n = Node("Viewer", viewerProcess="sRGB (ACES)")
    def activeInput(self): return 0
    def node(self): return self.n
VIEWER = _Viewer()
nuke.activeViewer = lambda: VIEWER
RENDERS = []
nuke.nodes = types.SimpleNamespace(Write=lambda **k: Node("Write", **{**dict(file="", file_type="", transformType="scene",
                                   display="", view="", _jpeg_quality=0.75), **k}))
def execute(w, a, b):
    RENDERS.append({k: v.v for k, v in w.k.items()} | {"src": w.input(0).name(), "frame": a})
    open(w["file"].value(), "w").close()
nuke.execute = execute
nuke.frame = lambda: 1001
UC = []
nuke.addOnUserCreate = lambda f, nodeClass=None: UC.append((f, nodeClass))
THIS = {}
nuke.thisNode = lambda: THIS.get("n")
CLIP = {}
nuke.getClipname = lambda msg, default=None, multiple=False: (CALLS.append(("getClipname", default)), CLIP.get("ret"))[1]
MENU = []
nuke.menu = lambda name: types.SimpleNamespace(addCommand=lambda *a, **k: MENU.append(a))
sys.modules["nuke"] = nuke

from PySide6 import QtWidgets, QtCore
app = QtWidgets.QApplication([])
import studiotoolbar_nuke as T, stm_pipeline as P, stm_qt as Q_
# defaults list every folder (any studio layout); this tree uses Wanka's, loaded from the example preset
assert P.PIPELINE_DEFAULTS["seq_show"] == "" and P.PIPELINE_DEFAULTS["shot_show"] == "" and P.PIPELINE_DEFAULTS["shot_hide"] == ""
assert P.PIPELINE_DEFAULTS["project_prefix"] == "" and P.PIPELINE_DEFAULTS["seq_exclude"] == ""
# no prefix: every folder under the root is a project, found back from a path
assert "VFX-MOR" in P.list_projects() and "FOOTAGE" in P.list_sequences("VFX-MOR") and "notashot" in P.list_shots("VFX-MOR", "010")
assert P.project_of(SHOT) == "VFX-MOR" and P.parse_path(SHOT + "/3D/7_fx/1_projects/a.nk")["task"] == "7_fx"
assert T.parse_script(SHOT + "/Comp/1_projects/a.nk")["project"] == "VFX-MOR" and P.project_of("/elsewhere/VFX-MOR/010") == ""
os.makedirs(os.path.join(root, "$RECYCLE.BIN")); assert "$RECYCLE.BIN" not in P.list_projects(); os.rmdir(os.path.join(root, "$RECYCLE.BIN"))
assert json.load(open(P.CONFIG_PATH)) == {"defaults_version": 4}     # new install: marked, open defaults
E = P.EXAMPLE_SETUP
assert [d["name"] for d in json.loads(E["departments"])] == ["3D", "DMP", "Comp"] and json.loads(E["task_projects_subs"])["8_lighting"][2:5] == ["lightrig", "import", "refs"]
P.save_cfg({k: E[k] for k in ("project_prefix", "seq_show", "seq_exclude", "shot_show")})   # this tree is laid out like the example
# an existing install (state file, config without those keys) keeps the old defaults; saved values win
_keep = open(P.CONFIG_PATH).read()
json.dump({"tasks": "1_matchmove,7_fx", "shot_show": "SH*"}, open(P.CONFIG_PATH, "w")); open(P.STATE_PATH, "a").close()
P._MIGRATED["done"] = False; P._CFG_CACHE["data"] = None
c = P.cfg(); saved = json.load(open(P.CONFIG_PATH))
assert c["project_prefix"] == "VFX-" and c["seq_show"] == "[0-9]*" and c["shot_show"] == "SH*" and saved["defaults_version"] == 4 and json.loads(c["task_projects_subs"])["8_lighting"][2:5] == ["lightrig", "import", "refes"] and [d["name"] for d in P.departments(c)] == ["3D", "Comp", "DMP"], saved
P._MIGRATED["done"] = False; P.cfg(); assert json.load(open(P.CONFIG_PATH)) == saved      # only once
open(P.CONFIG_PATH, "w").write(_keep); P._CFG_CACHE["data"] = None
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
check([w.dept_cb.itemText(i) for i in range(w.dept_cb.count())] == ["3D", "Comp"], "depts: every shot folder in Setup order, _input left out")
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
check([w.dept_cb.itemText(i) for i in range(w.dept_cb.count())] == ["3D", "DMP", "Comp"], "0020 lists 3D, DMP, Comp (Setup order)")
w._update_attention()
check(w.get_btn.property("attention") is True, "GET turns amber when the script is elsewhere")
w.get_from_file(); w._update_attention()
check(w.shot_cb.currentText() == "MOR_010_0010" and w.dept_cb.currentText() == "Comp"
      and not w.get_btn.property("attention"), "GET fills the dropdowns from the script")
check([w.seq_cb.itemText(i) for i in range(w.seq_cb.count())] == ["010", "020"], "seq filter [0-9]* (edit hidden)")

# OPEN from the recent menu
def open_sections():
    w._fill_open_menu(); out, cur = {}, None
    for a in w._open_menu.actions():
        if a.isSeparator(): continue
        if not a.isEnabled() and a.text().isupper(): cur = a.text().split(" IN ")[0]; out[cur] = []; continue
        if cur and a.isEnabled(): out[cur].append(a)
    return out
sec = open_sections()
check(len(sec["VERSIONS"]) == 4, "open menu lists the 4 versions of this folder")
check([a.text().split()[0] for a in sec["RECENT SCRIPTS"]] == ["MOR_010_0010_comp_v003.nk"], "the quick save is in Recent scripts")
acts = sec["VERSIONS"]
acts[-1].trigger()
check(("clear",) in CALLS and CALLS[-1][0] == "open", "open loads in this session (clear + open)")

# IMPORT
w._fill_import_menu()
labels = [a.text() for a in w._import_menu.actions()]
check(any("aPlate_v01.####.exr 1001-1010" in l for l in labels), "plates listed as sequences")
check(any("cleanplate" in l for l in labels), "plate subfolders listed")
check(any("lighting" in l and "v003" in l for l in labels), "3D renders listed")
check(any("camera_v001.abc" in l for l in labels) and any("camera_v001.nk" in l for l in labels), "cameras listed")
FOLDED = {}
def import_sections():
    w._fill_import_menu(); out, cur = {}, None; FOLDED.clear()
    for a in w._import_menu.actions():
        if a.isSeparator(): continue
        if a.menu() is not None:                      # collapsed section: a submenu "TITLE   (n)"
            title = a.text().split("   (")[0]; FOLDED[title] = a.menu()
            out[title] = [x.text().strip() for x in a.menu().actions() if x.isEnabled()]; cur = None; continue
        if not a.isEnabled() and a.text().isupper(): cur = a.text(); out[cur] = []; continue
        if cur: out[cur].append(a.text().strip())
    return out
def all_actions():
    acts = []
    for a in w._import_menu.actions():
        acts += a.menu().actions() if a.menu() is not None else [a]
    return acts
sec = import_sections()
check(list(sec)[:3] == ["PLATES", "REFERENCES", "LOOK"], "IMPORT groups go right under Plates")
check(not any("editref" in x for x in sec["PLATES"]) and any("editref  /  MOR_010_0010_editref_v01.mov" in x for x in sec["REFERENCES"]),
      "editref → REFERENCES (out of Plates)")
check(sorted(sec["LOOK"]) == ["Look_Files  /  MOR_010_0010_grade.cdl", "Look_Files  /  MOR_show_look.cube"], "Look_Files → LOOK, with its LUT / CDL files")
check("LOOK" in FOLDED and "REFERENCES" not in FOLDED and FOLDED["LOOK"].menuAction().text() == "LOOK   (2)",
      "LOOK collapsed by default (one line, opens on hover)")
next(a for a in all_actions() if a.text().strip().endswith(".cdl")).trigger()
check(NODES[-1].cls == "OCIOCDLTransform" and NODES[-1]["read_from_file"].value() is True
      and NODES[-1]["file"].value().endswith("Look_Files/MOR_010_0010_grade.cdl"), ".cdl → OCIOCDLTransform reading the file")
next(a for a in all_actions() if a.text().strip().endswith(".cube")).trigger()
check(NODES[-1].cls == "OCIOFileTransform" and NODES[-1]["file"].value().endswith(".cube"), ".cube → OCIOFileTransform")
P.save_cfg({"nuke_import_groups_on": False}); sec = import_sections()
check("REFERENCES" not in sec and any("editref" in x for x in sec["PLATES"]) and not any(".cube" in x for x in sec["PLATES"]),
      "groups off → everything back in Plates (no LUTs)")
P.save_cfg({"nuke_import_groups_on": True, "nuke_import_collapsed": "3D renders, Cameras / geo"}); sec = import_sections()
check(set(FOLDED) == {"LOOK", "3D RENDERS", "CAMERAS / GEO"} and any("lighting" in x for x in sec["3D RENDERS"]),
      "built-in sections can be collapsed too")
cam = next(a for a in FOLDED["CAMERAS / GEO"].actions() if a.text().endswith(".abc")); n0 = len(NODES); cam.trigger()
check(len(NODES) == n0 + 1 and NODES[-1].cls == "Camera3", "a collapsed camera still imports")
P.save_cfg({"nuke_import_collapsed": ""})
NODES.clear()
next(a for a in w._import_menu.actions() if "aPlate" in a.text()).trigger()
r = NODES[-1]
check(r.cls == "Read" and r["file"].value().endswith("aPlate_v01.####.exr") and r["last"].value() == 1010, "Read from plate")
check(ROOT["first_frame"].value() == 1001 and ROOT["last_frame"].value() == 1010, "first Read sets the script range")
import_sections(); next(a for a in all_actions() if a.text().strip().endswith(".abc")).trigger()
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
P.save_cfg({"nuke_render_ext": "dpx"})
c = json.load(open(P.CONFIG_PATH))
check(c["tasks"] == "1_matchmove,7_fx" and c["nuke_render_ext"] == "dpx", "shared config keeps both")
P.save_cfg({"nuke_render_ext": "exr"})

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

# SNAPSHOT — Pipeline Setup ▸ Output (2_review → Comp's 3_review), Max's name parts
ROOT.path = J("VFX-MOR/010/MOR_010_0010/Comp/1_projects/MOR_010_0010_comp_v003.nk")
w.get_from_file(); app.processEvents()
grade = Node("Grade", "Grade1"); VIEWER.n.setInput(0, grade)
w.snapshot()
snap = J("VFX-MOR/010/MOR_010_0010/Comp/3_review/snapshots/MOR_010_0010_comp_v003_Grade1_v001.jpg")
check(os.path.isfile(snap), "snapshot → Comp/3_review/snapshots/<script>_<viewed node>_v001.jpg")
check(P.cfg()["thumb_subdir"] == "snapshots" and P.task_projects_subs("8_lighting") == ["textures", "hdri", "lightrig", "import", "refs", "cache"]
      and P.task_projects_subs("1_matchmove") == ["footage", "scan", "undistort", "import"] and P.task_projects_subs("3_retopo") == [], "Wanka defaults (snapshots, task subfolders)")
r = RENDERS[-1]
check(r["src"] == "Grade1" and r["frame"] == 1001 and r["transformType"] == "display"
      and r["display"] == "ACES" and r["view"] == "sRGB" and r["file_type"] == "jpeg", "rendered with the Viewer's display transform")
check(not [n for n in NODES if n.cls == "Write" and n["file"].value() == snap.replace("\\", "/")], "temporary Write removed")
w.snapshot(); check(os.path.isfile(snap.replace("_v001.jpg", "_v002.jpg")), "next snapshot → _v002")
P.save_cfg({"thumb_subdir": "captures", "nuke_snap_shot": True, "nuke_snap_script": False})
w.dept_cb.setCurrentText("3D"); w.task_cb.setCurrentText("8_lighting"); app.processEvents()
w.snapshot()
check(os.path.isfile(J("VFX-MOR/010/MOR_010_0010/3D/8_lighting/2_review/captures/MOR_010_0010_Grade1_v001.jpg")),
      "3D task → 2_review/captures, name parts from the Setup")
P.save_cfg({"thumb_subdir": "snapshots", "nuke_snap_shot": False, "nuke_snap_script": True})
P.save_cfg({"snap_inc_maxfile": False, "snap_inc_camera": False})          # the 3D apps' parts don't touch Nuke's
w.dept_cb.setCurrentText("Comp"); app.processEvents(); w.snapshot()
check(os.path.isfile(J("VFX-MOR/010/MOR_010_0010/Comp/3_review/snapshots/MOR_010_0010_comp_v003_Grade1_v003.jpg")), "Nuke's name parts are its own")
P.save_cfg({"thumb_subfolder": "7_review"}); w.snapshot()
check(os.path.isfile(J("VFX-MOR/010/MOR_010_0010/Comp/3_review/snapshots/MOR_010_0010_comp_v003_Grade1_v004.jpg")),
      "Save into matched without its number (7_review → 3_review)")
P.save_cfg({"thumb_subfolder": "2_review", "snap_inc_maxfile": True, "snap_inc_camera": True})
w.dept_cb.setCurrentText("3D"); w.task_cb.setCurrentText("8_lighting"); app.processEvents()

# favorites + new Read / Write
check(FAVS.get("STM Here", "").endswith("3D/8_lighting/") and FAVS.get("STM Shot", "").endswith("MOR_010_0010/"),
      "file browser favorites follow the dropdowns")
w.dept_cb.setCurrentText("Comp"); app.processEvents()
check(FAVS["STM Here"].endswith("MOR_010_0010/Comp/"), "favorites update on change")
T.install_hooks()
check(UC and UC[-1][1] == "Write" and MENU and MENU[-1][0] == "Image/Read" and MENU[-1][2] == "r", "hooks installed (Write callback, R)")
T._TOOLBAR["bar"] = types.SimpleNamespace(findChild=lambda cls: w)
ROOT.path = ""
nw0 = Node("Write", "Write4", **KNOBS["Write"]); THIS["n"] = nw0; UC[-1][0]()
check(nw0["file"].value() == J("VFX-MOR/010/MOR_010_0010") + "/", "new Write opens in the shot folder (default)")
P.save_cfg({"nuke_write_start": "render"})
nw = Node("Write", "Write5", **KNOBS["Write"]); THIS["n"] = nw; UC[-1][0]()
check(nw["file"].value() == J("VFX-MOR/010/MOR_010_0010/Comp/4_publish/MOR_010_0010_comp_v001/MOR_010_0010_comp_v001_####.exr"),
      "new Write in an untitled script → <shot>_comp_v001 in publish")
ROOT.path = J("VFX-MOR/010/MOR_010_0010/Comp/1_projects/MOR_010_0010_comp_keying_v004.nk")
nw2 = Node("Write", "Write_precomp", **KNOBS["Write"]); THIS["n"] = nw2; UC[-1][0]()
check("2_prerenders/MOR_010_0010_comp_keying_precomp_v004/" in nw2["file"].value(), "new Write follows the script (precomp → prerenders)")
P.save_cfg({"nuke_write_start": "shot"})
CLIP["ret"] = [J("VFX-MOR/010/MOR_010_0010/_input/aPlate/MOR_010_0010_aPlate_v01.####.exr 1001-1010")]
NODES.clear(); T.create_read()
check(("getClipname", J("VFX-MOR/010/MOR_010_0010") + "/") in CALLS[-2:] and NODES[-1]["last"].value() == 1010,
      "R opens in the shot folder (default) and creates the Read")
for place, rel in (("here", "Comp"), ("master", "Comp/1_projects"), ("review", "Comp/3_review"),
                   ("publish", "Comp/4_publish"), ("plates", "_input")):
    P.save_cfg({"nuke_read_start": place}); T.create_read()
    check(("getClipname", J("VFX-MOR/010/MOR_010_0010/" + rel) + "/") in CALLS[-2:], f"Read opens in: {place} → {rel}")
P.save_cfg({"nuke_read_start": "shot"})
T._TOOLBAR["bar"] = None

# Pipeline Setup, unified: Project · Departments (has tasks?) · Tasks · Task folders · Output · Nuke
def setup():
    return T.setup_dialog(w)
def items(lw): return [lw.item(i).text() for i in range(lw.count())]
dlg = setup()
check(items(dlg.nav) == ["Project", "Departments", "Tasks", "Output", "Nuke", "Updates"],
      "pages: Project · Departments · Tasks · Output · Nuke · Updates")
check(dlg._master_of(dlg.sub_list, default=False) == "1_projects", "Tasks ▸ 3D's master folder ticked (1_projects)")
check((dlg.ed_seq_show.text(), dlg.ed_shot_show.text(), dlg.ed_exclude.text()) == ("[0-9]*", "{project}_*", "3D,SOURCE,FOOTAGE,AUDIO,RENDER"),
      "Project ▸ Folder filters preset ([0-9]* · {project}_* · Hide = the old 'Not sequences')")
check(items(dlg.dept_list) == ["3D", "DMP", "Comp"], "Departments lists 3D too")
check(dlg.chk_snap_camera.text() == "Node" and dlg.chk_snap_maxfile.text() == "Script filename"
      and dlg.chk_snap_maxfile.isChecked() and dlg.chk_snap_camera.isChecked() and not dlg.chk_snap_shot.isChecked()
      and dlg._snap_preview_lbl.text() == "scriptname_Grade1_v001.jpg", "Output ▸ snapshot parts in Nuke: Script filename + Node")
check("1001" in dlg.render_sep_cb.itemText(0) and "0001" not in dlg.render_sep_cb.itemText(1), "frame example 1001")
d3 = Q_.PipelineSetupDialog(w, host="Max")
check(d3.chk_snap_camera.text() == "Camera / view" and d3._snap_keys["view"] == "snap_inc_camera", "3D apps keep their own parts")
check(dlg.thumb_sub_cb.currentText() == "2_review", "Output ▸ Save into keeps its value (2_review)")
dlg.dept_list.setCurrentRow(0)
check(dlg.chk_has_tasks.isChecked() and not dlg.chk_has_tasks.isEnabled() and dlg._dept_stack.currentIndex() == 1, "3D: has tasks, fixed")
dlg.dept_list.setCurrentRow(2)
check(not dlg.chk_has_tasks.isChecked() and items(dlg.dsub_list)[:2] == ["0_assets", "1_projects"], "Comp: no tasks, its subfolders")
check(dlg._master_of(dlg.dsub_list, default=False) == "1_projects", "Comp's master folder ticked (1_projects, not 0_assets)")
check(dlg._dinner_title.text().strip() == "Inside  1_projects".strip(), "Comp: lower half = inside its master")
dlg.ed_new_dinner.setText("refs"); dlg._add_item(dlg.dinner_list, dlg.ed_new_dinner)
# a new department with tasks
dlg.ed_new_dept.setText("FX2"); dlg._add_item(dlg.dept_list, dlg.ed_new_dept)
dlg.dept_list.setCurrentRow(3); dlg.chk_has_tasks.setChecked(True)
check([dlg.tdept_cb.itemText(i) for i in range(dlg.tdept_cb.count())] == ["3D", "FX2"], "Tasks ▸ Department lists 3D and FX2")
dlg.tdept_cb.setCurrentText("FX2")
check(items(dlg.task_list) == [] and items(dlg.sub_list) == ["1_projects", "2_review", "3_publish"], "Tasks page follows the department")
dlg.ed_new_sub.setText("work"); dlg._add_item(dlg.sub_list, dlg.ed_new_sub)
dlg.sub_list.item(3).setCheckState(QtCore.Qt.Checked)
check(dlg._master_of(dlg.sub_list, default=False) == "work" and dlg.sub_list.item(0).checkState() == QtCore.Qt.Unchecked,
      "tick another master folder (only one)")
dlg.sub_list.item(3).setCheckState(QtCore.Qt.Unchecked)
check(dlg._master_of(dlg.sub_list, default=False) == "work", "the master can't be unticked (always one)")
for tname in ("1_sim", "2_render"): dlg.task_list.addItem(tname)
dlg.task_list.setCurrentRow(0); dlg.psub_list.clear(); dlg.psub_list.addItem("cache")
dlg.tdept_cb.setCurrentText("3D")
check(items(dlg.task_list) == ["1_matchmove", "7_fx"], "back to 3D's tasks")
dlg.tdept_cb.setCurrentText("FX2")
check(items(dlg.task_list) == ["1_sim", "2_render"], "FX2's tasks kept while switching")
# delete 3D → stays
dlg.dept_list.setCurrentRow(0)
QtWidgets.QMessageBox.question = lambda *a, **k: QtWidgets.QMessageBox.Ok
QtWidgets.QMessageBox.information = lambda *a, **k: 0
dlg._del_item(dlg.dept_list, "department"); app.processEvents()
check("3D" in items(dlg.dept_list), "3D can't be removed")
dlg.dept_list.setCurrentRow(items(dlg.dept_list).index("Comp"))
dlg.ed_shot_show.setText(""); dlg.ed_plates.setText("_input")
dlg._save_and_accept()
fx = P.department("FX2")
check(fx and fx["has_tasks"] and fx["tasks"] == [("1_sim", ["cache"]), ("2_render", ["textures"])]
      and fx["folders"] == ["1_projects", "2_review", "3_publish", "work"] and fx["master"] == "work",
      "FX2 saved with its tasks, folders and master")
c = json.load(open(P.CONFIG_PATH))
check(c["tasks"] == "1_matchmove,7_fx" and c["sub_projects"] == "1_projects", "3D still in the classic keys (Max reads them)")
check(T.nuke_depts() == {"Comp": ["0_assets", "1_projects", "2_prerenders", "3_review", "4_publish"],
                         "DMP": ["1_projects", "2_review", "3_publish"]}, "departments without tasks")
check(P.department("Comp")["inner"] == ["refs"], "Comp's inner folders saved")
import shutil as _sh; _sh.rmtree(J("VFX-MOR/010/MOR_010_0030/Comp"), ignore_errors=True)
w.shot_cb.setCurrentText("MOR_010_0030"); app.processEvents(); w._create_dept("Comp")
check(os.path.isdir(J("VFX-MOR/010/MOR_010_0030/Comp/1_projects/refs")) and os.path.isdir(J("VFX-MOR/010/MOR_010_0030/Comp/4_publish")),
      "+ Comp → its subfolders + refs inside the master")
w._populate_shots()
check("notashot" in [w.shot_cb.itemText(i) for i in range(w.shot_cb.count())], "empty Shot Show = every folder (universal)")
# FX2 in the toolbar: + creates a task, DEPT/TASK work like 3D
w.shot_cb.setCurrentText("MOR_010_0010"); app.processEvents()
w._create_task("1_sim", "FX2"); app.processEvents()
check(os.path.isdir(J("VFX-MOR/010/MOR_010_0010/FX2/1_sim/work/cache")) and os.path.isdir(J("VFX-MOR/010/MOR_010_0010/FX2/1_sim/3_publish")),
      "+ FX2 task → its subfolders go inside the master (work/cache) + the other folders")
check((w.dept_cb.currentText(), w.task_cb.currentText()) == ("FX2", "1_sim") and w.task_cb.isEnabled(), "FX2 › 1_sim in the dropdowns")
check(os.path.basename(w._next_path()) == "MOR_010_0010_sim_v001.nk" and os.path.dirname(w._next_path()).endswith("work"),
      "scripts go to the master folder, named <shot>_sim_v###")
w.dept_cb.setCurrentText("Comp"); app.processEvents()
dlg = setup(); dlg.ed_shot_show.setText("{project}_*"); dlg.ed_plates.setText("plates/main")
host = dlg._host_page; host.size.setCurrentIndex(host.size.findData("normal")); host.colors.setCurrentIndex(host.colors.findData("max"))
host.write_start.setCurrentIndex(host.write_start.findData("render")); host.read_start.setCurrentIndex(host.read_start.findData("plates"))
check(host.groups.rowCount() == 2 and host.groups.item(0, 0).text() == "REFERENCES"
      and host.groups.item(1, 2).checkState() == QtCore.Qt.Checked and host.groups.item(0, 2).checkState() == QtCore.Qt.Unchecked,
      "Nuke page ▸ IMPORT groups preset (LOOK collapsed)")
host._add_group("Mattes", "matte", True); host.fold_chks["Plates"].setChecked(True)
dlg._save_and_accept()
check(P.plates_rel() == "plates/main" and w._dirs()["plates"].replace("\\", "/").endswith("MOR_010_0010/plates/main"), "plates folder from Departments")
check(T.import_groups() == [("REFERENCES", ["editref", "refs", "refe", "art"]), ("LOOK", ["look_files", "look"]), ("MATTES", ["matte"])],
      "Nuke page ▸ IMPORT groups table saved (new MATTES group)")
check(T.collapsed_sections() == {"look", "mattes", "plates"}, "collapsed groups and sections saved")
P.save_cfg({"nuke_import_collapsed": ""})
check(T.size_mode() == "normal" and T.theme_mode() == "max" and host.size_changed and host.theme_changed
      and T.ncfg("nuke_write_start") == "render" and T.ncfg("nuke_read_start") == "plates", "Nuke page: size, colors, Read / Write start")
check(P.department("FX2")["tasks"][0][0] == "1_sim", "reopening and saving keeps FX2")
dlg = setup(); host = dlg._host_page; host.size.setCurrentIndex(host.size.findData("small")); host.colors.setCurrentIndex(0)
host.write_start.setCurrentIndex(0); host.read_start.setCurrentIndex(0); dlg.ed_plates.setText("_input"); dlg._save_and_accept()
w._populate_shots(); T.restyle()
check("notashot" not in [w.shot_cb.itemText(i) for i in range(w.shot_cb.count())] and T.size_mode() == "small", "back to the presets")
c = json.load(open(P.CONFIG_PATH)); c.pop("departments"); c["nuke_depts"] = json.dumps({"Comp": ["1_projects"]})
json.dump(c, open(P.CONFIG_PATH, "w")); P._CFG_CACHE["data"] = None
check([d["name"] for d in P.departments()] == ["3D", "Comp"] and T.nuke_depts() == {"Comp": ["1_projects"]}, "reads the 0.4 'nuke_depts' key too (3D added)")
P.save_cfg({"departments": json.dumps([{"name": "3D", "has_tasks": True},
            {"name": "Comp", "has_tasks": False, "folders": ["0_assets", "1_projects", "2_prerenders", "3_review", "4_publish"]},
            {"name": "DMP", "has_tasks": False, "folders": ["1_projects", "2_review", "3_publish"]}])})
dlg = T.setup_dialog(None); dlg.show()
for i, name in ((0, "project"), (1, "departments"), (2, "tasks"), (3, "output"), (4, "nuke"), (5, "updates")):
    dlg.nav.setCurrentRow(i); app.processEvents(); dlg.grab().save(os.path.join(OUT, f"nuke_setup_{name}.png"))
dlg.nav.setCurrentRow(1); dlg.dept_list.setCurrentRow(2); app.processEvents(); dlg.grab().save(os.path.join(OUT, "nuke_setup_departments_comp.png"))
dlg.close()

# OPEN ▾ › Recent scripts: any project / shot, newest first, jumps the dropdowns
P.save_state({"nuke_recent": []})
a_ = J("VFX-MOR/010/MOR_010_0010/Comp/1_projects/MOR_010_0010_comp_v002.nk")
b_ = J("VFX-MOR/010/MOR_010_0010/3D/8_lighting/1_projects/MOR_010_0010_lighting_v002.nk")
ROOT.mod = False
w._load(a_); w._load(b_)
for cb in list(CBS["save"]): cb()                    # Nuke's own Save also counts
w.shot_cb.setCurrentText("MOR_010_0030"); app.processEvents()
rec = open_sections()["RECENT SCRIPTS"]
check([a.toolTip() for a in rec] == [b_.replace("\\", "/"), a_.replace("\\", "/")] and "MOR  ›  MOR_010_0010" in rec[0].text(),
      "Recent scripts from other shots, newest first, with project › shot")
rec[1].trigger()
check(ROOT.path == a_ and (w.shot_cb.currentText(), w.dept_cb.currentText()) == ("MOR_010_0010", "Comp"),
      "picking one opens it and the dropdowns jump to its shot")
check(open_sections()["RECENT SCRIPTS"][0].toolTip() == a_.replace("\\", "/"), "reopened script moves to the top")
os.remove(b_); check(len(open_sections()["RECENT SCRIPTS"]) == 1, "missing files are left out")
for pth in (J("VFX-SHR/100/SHR_100_0020/Comp/1_projects/SHR_100_0020_comp_v007.nk"),
            J("VFX-MOR/020/MOR_020_0030/Comp/1_projects/MOR_020_0030_comp_v002.nk")):
    open(pth, "w").close(); T.add_recent(pth)

# FREEZE GUARDS
# IMPORT reads only the newest MAX_VERSIONS version folders of each task
lit = J("VFX-MOR/010/MOR_010_0010/3D/8_lighting/3_publish")
for vv in range(4, 10):
    for f in (1001, 1002): open(os.path.join(os.makedirs(f"{lit}/MOR_010_0010_lighting_v{vv:03d}", exist_ok=True) or lit,
                                          f"MOR_010_0010_lighting_v{vv:03d}", f"MOR_010_0010_lighting_v{vv:03d}_{f}.exr"), "w").close()
w.shot_cb.setCurrentText("MOR_010_0010"); w.dept_cb.setCurrentText("Comp"); app.processEvents()
sec = import_sections()
vers = sorted(x.split("lighting_v")[1][:3] for x in sec.get("3D RENDERS", []) if "lighting_v" in x)
check(vers == ["006", "007", "008", "009"], f"IMPORT reads only the newest {T.MAX_VERSIONS} versions per task ({vers})")
# the 1 s timer doesn't touch the disk for the dept kind
calls = []; _dk = T.dept_kind; T.dept_kind = lambda *a: (calls.append(a), _dk(*a))[1]
for _ in range(5): w._update_attention()
T.dept_kind = _dk
check(len(calls) <= 1, f"timer: dept kind cached ({len(calls)} disk checks in 5 ticks)")
# a dead root doesn't freeze: empty dropdowns + background retry
_reach = P.reachable; P.reachable = lambda path, timeout=3.0: False
w._populate_projects()
check(w.project_cb.count() == 0 and w._status_log[0][1] == "Root not reachable" and w._root_timer.isActive(),
      "root not reachable → no freeze, status + retry every 20 s")
P.reachable = _reach; w._root_back(w._base)
check(w.project_cb.count() > 0 and not w._root_timer.isActive() and w._status_log[0][1] == "Root back online", "root back → dropdowns filled")
import time as _t0
t0 = _t0.time(); ok_r = P.reachable(root, 3.0); dt = _t0.time() - t0
check(ok_r and dt < 1, "reachable() answers fast for a live folder")
w.get_from_file(quiet=True); app.processEvents()

# UPDATES + ABOUT
import stm_update as U, zipfile as _zf, io as _io, time as _time
rel = json.dumps({"tag_name": "v9.1.0", "html_url": "https://github.com/x/releases/tag/v9.1.0",
                  "assets": [{"name": "StudioToolbar-nuke-9.1.0.zip", "browser_download_url": "https://x/zip"}]}).encode()
info = U.latest(fetch=lambda url: rel)
check(info == {"version": "9.1.0", "url": "https://x/zip", "page": "https://github.com/x/releases/tag/v9.1.0"}, "latest release read from GitHub's JSON")
check(U.newer("0.7.1", "0.7.0") and U.newer("0.10.0", "0.9.9") and not U.newer("0.7.0", "0.7.0"), "version compare")
check(U.latest(fetch=lambda url: (_ for _ in ()).throw(OSError("offline"))) is None, "offline → no update, no error")
def mkzip(files):
    b = _io.BytesIO()
    with _zf.ZipFile(b, "w") as z:
        for n, d in files.items(): z.writestr(n, d)
    return b.getvalue()
inst = tempfile.mkdtemp(); open(os.path.join(inst, "menu.py"), "w").write("old"); open(os.path.join(inst, "local.txt"), "w").write("mine")
n = U.install("https://x/zip", inst, fetch=lambda u: mkzip({"StudioToolbar-nuke/menu.py": "new", "StudioToolbar-nuke/python/a.py": "A"}))
check(n == 2 and open(os.path.join(inst, "menu.py")).read() == "new" and open(os.path.join(inst, "python", "a.py")).read() == "A"
      and open(os.path.join(inst, "local.txt")).read() == "mine", "install: files replaced, nothing else touched")
for bad, why in (({"x/../../evil.py": "x", "x/menu.py": ""}, "'..' in the zip refused"), ({"x/readme.txt": ""}, "a zip without menu.py refused")):
    try: U.install("u", inst, fetch=lambda u, b=bad: mkzip(b)); ok_ = False
    except ValueError: ok_ = True
    check(ok_, why)
T._TOOLBAR["bar"] = types.SimpleNamespace(findChild=lambda cls: w)
U_latest = U.latest; U.latest = lambda *a, **k: info
T.check_updates(force=True)
for _ in range(50):
    app.processEvents(); _time.sleep(0.02)
    if T._UPDATE["info"]: break
app.processEvents()
check(T._UPDATE["info"] and w._status_log[0][1] == "Update 9.1.0 available", "found in the background → status 'Update 9.1.0 available'")
check(w._status_menu().actions()[0].text() == "Update to 9.1.0…", "status history offers 'Update to 9.1.0…'")
GOT = {}
U_install = U.install; U.install = lambda url, root, fetch=None: GOT.setdefault("args", (url, root)) and 3
QtWidgets.QMessageBox.exec = lambda self: QtWidgets.QMessageBox.Yes
QtWidgets.QMessageBox.information = lambda *a, **k: 0
check(T.update_now(w) and GOT["args"] == ("https://x/zip", T.PLUGIN_ROOT) and not T._UPDATE["info"]
      and "restart Nuke" in w._status_log[0][1], "Update → installs into the toolbar's folder, asks to restart")
dlg = T.AboutDialog(None)
txt = " ".join(l.text() for l in dlg.findChildren(QtWidgets.QLabel))
check(f"Version {T.VERSION}" in txt and "github.com/javibravo-vfx/StudioToolbar-nuke" in txt and "Javi Bravo" in txt, "About: name, version, repo, author")
U.latest = lambda *a, **k: {"version": T.VERSION, "url": "u", "page": "p"}; dlg._check()
check(dlg.result.text().startswith("You have the latest version") and not dlg.upd.isVisible(), "About ▸ Check for updates: up to date")
U.latest = lambda *a, **k: info; dlg.show(); dlg._check(); app.processEvents()
check(dlg.result.text() == "Version 9.1.0 is available." and dlg.upd.isVisible(), "About ▸ Check for updates: newer version + Update button")
dlg.grab().save(os.path.join(OUT, "nuke_about.png")); dlg.close()
U.install = U_install; T._UPDATE["info"] = None; T._TOOLBAR["bar"] = None
d = T.setup_dialog(w)
names = [d.nav.item(i).text() for i in range(d.nav.count())]
txt = " ".join(l.text() for l in d.findChildren(QtWidgets.QLabel))
check(names[-1] == "Updates" and "Javi Bravo" in txt and f"Version {T.VERSION}" in txt
      and d._host_page.updates.check.text() == "Check for updates", "Pipeline Setup ▸ Updates: about + update buttons")
U.latest = lambda *a, **k: info; d._host_page.updates.check_now(wait=True)
check(d._host_page.updates.upd.text() == "Update to 9.1.0" and not d._host_page.updates.upd.isHidden(), "Updates page finds 9.1.0")
U.latest = U_latest; T._UPDATE["info"] = None
d._host_page.check_updates.setChecked(False); d._save_and_accept()
check(not T.ncfg_bool("nuke_check_updates"), "Nuke page ▸ Check for updates when Nuke starts")
P.save_cfg({"nuke_check_updates": True})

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
# init.py loads the folders of tools/ with an addon.json; a broken one doesn't stop the rest
_it = tempfile.mkdtemp(); _paths = []
for _n, _f in (("Good", "addon.json"), ("Broken", "addon.json"), ("NotATool", "readme.txt"), ("Zeta", "addon.json")):
    os.makedirs(os.path.join(_it, "tools", _n)); open(os.path.join(_it, "tools", _n, _f), "w").write("{}")
def _add(p):
    if p.endswith("/Broken"): raise RuntimeError("broken")
    _paths.append(os.path.basename(p))
import nuke as _nuke
_old_add = getattr(_nuke, "pluginAddPath", None); _nuke.pluginAddPath = _add
_src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "init.py"), encoding="utf-8").read()
exec(compile(_src, "init.py", "exec"), {"__file__": os.path.join(_it, "init.py")})
check(_paths == ["Good", "Zeta"], f"init.py loads the tools with an addon.json, skips the broken one ({_paths})")
exec(compile(_src, "init.py", "exec"), {"__file__": os.path.join(tempfile.mkdtemp(), "init.py")})
check(_paths == ["Good", "Zeta"], "no tools folder → nothing to load, no error")
# the toolbar's line in the user's menu.py: init.py never runs, menu.py loads what is missing (once)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "python"))
import stm_tools as _st
_old_pp = getattr(_nuke, "pluginPath", None); _nuke.pluginPath = lambda: []
open(os.path.join(_it, "tools", "Zeta", "init.py"), "w").write("import os; os.environ['STM_ZETA'] = '1'")
_paths.clear(); check(_st.load_missing(os.path.join(_it, "tools")) == ["Good", "Zeta"] == _paths and os.environ.get("STM_ZETA") == "1",
                      "menu.py loads the tools init.py didn't, with their init.py")
_nuke.pluginPath = lambda: [os.path.join(_it, "tools", n) for n in ("Good", "Zeta")]
_paths.clear(); check(_st.load_missing(os.path.join(_it, "tools")) == [] == _paths, "tools already loaded aren't loaded twice")
check(_st.load_missing(os.path.join(_it, "nothing")) == [], "menu.py without a tools folder → no error")
_nuke.pluginPath = _old_pp
_nuke.pluginAddPath = _old_add

w.cleanup()
print(f"\n{ok} checks OK")
