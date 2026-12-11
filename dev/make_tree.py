"""Fake pipeline tree for the tests:
<root>/VFX-MOR/010/MOR_010_0010/{3D,Comp,_input/<take>}/…"""
import os, sys, time

def touch(p, t=None):
    os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "w").close()
    if t: os.utime(p, (t, t))

def make(root):
    now = time.time()
    for proj, seqs in {"MOR": ["010", "020"], "SHR": ["100"]}.items():
        pdir = os.path.join(root, f"VFX-{proj}")
        for x in ("3D", "FOOTAGE"): os.makedirs(os.path.join(pdir, x), exist_ok=True)
        for s in seqs:
            for n in (10, 20, 30):
                shot = os.path.join(pdir, s, f"{proj}_{s}_{n:04d}")
                for t in ("1_matchmove", "8_lighting"):
                    for sub in ("1_projects", "2_review", "3_publish"):
                        os.makedirs(os.path.join(shot, "3D", t, sub), exist_ok=True)
                for sub in ("0_assets", "1_projects", "2_prerenders", "3_review", "4_publish"):
                    os.makedirs(os.path.join(shot, "Comp", sub), exist_ok=True)
    shot = os.path.join(root, "VFX-MOR", "010", "MOR_010_0010")
    for i, f in enumerate(["MOR_010_0010_comp_v001.nk", "MOR_010_0010_comp_v002.nk",
                           "MOR_010_0010_comp_keying_v004.nk"]):
        touch(os.path.join(shot, "Comp", "1_projects", f), now + i)
    for f in range(1001, 1011):
        touch(os.path.join(shot, "_input", "aPlate", f"MOR_010_0010_aPlate_v01.{f}.exr"))
        touch(os.path.join(shot, "_input", "cleanplate", f"MOR_010_0010_clean_v01.{f}.exr"))
        touch(os.path.join(shot, "3D", "8_lighting", "3_publish", "MOR_010_0010_lighting_v003",
                           f"MOR_010_0010_lighting_v003_{f}.exr"))
    touch(os.path.join(shot, "_input", "editref", "MOR_010_0010_editref_v01.mov"))
    touch(os.path.join(shot, "_input", "Look_Files", "MOR_show_look.cube"))
    touch(os.path.join(shot, "_input", "Look_Files", "MOR_010_0010_grade.cdl"))
    touch(os.path.join(shot, "3D", "1_matchmove", "3_publish", "MOR_010_0010_camera_v001.abc"))
    touch(os.path.join(shot, "3D", "1_matchmove", "3_publish", "MOR_010_0010_camera_v001.nk"))
    os.makedirs(os.path.join(root, "VFX-MOR", "010", "MOR_010_0020", "DMP"), exist_ok=True)
    os.makedirs(os.path.join(root, "VFX-MOR", "010", "notashot"), exist_ok=True)       # hidden by {project}_*
    os.makedirs(os.path.join(root, "VFX-MOR", "edit"), exist_ok=True)                  # hidden by [0-9]*
    touch(os.path.join(shot, "3D", "8_lighting", "1_projects", "MOR_010_0010_lighting_v002.nk"), now - 50)
    return root

if __name__ == "__main__":
    make(sys.argv[1])
