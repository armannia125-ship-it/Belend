"""Install MPFB2 as a proper Blender extension (headless) and verify it loads.
Run: LD_LIBRARY_PATH=vendor/headless-libs .venv/bin/python scripts/install_mpfb_extension.py
"""
import sys, os, zipfile, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import blender_headless as bh
bh.guard_network()  # must run before bpy import; makes remote repo-sync fail fast
ROOT = bh.ROOT
import bpy
bh.disable_online_access(bpy)

SRC = os.path.join(ROOT, "vendor", "mpfb2", "src", "mpfb")
ZIP = os.path.join(ROOT, "work", "mpfb_extension.zip")
os.makedirs(os.path.dirname(ZIP), exist_ok=True)
with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as z:
    for base, _dirs, files in os.walk(SRC):
        for fn in files:
            full = os.path.join(base, fn)
            z.write(full, os.path.relpath(full, SRC))
print("zip built:", os.path.getsize(ZIP), "bytes", flush=True)

installed = False
try:
    bpy.ops.extensions.package_install_files(filepath=ZIP, repo="user_default")
    installed = True
    print("package_install_files OK", flush=True)
except Exception as e:
    print("package_install_files failed (%s); falling back to manual copy" % e, flush=True)

repo_dir = bpy.utils.user_resource('EXTENSIONS', path="user_default", create=True)
dest = os.path.join(repo_dir, "mpfb")
if not installed or not os.path.exists(os.path.join(dest, "blender_manifest.toml")):
    shutil.copytree(SRC, dest, dirs_exist_ok=True)
    print("manual copy ->", dest, flush=True)

svc = bh.enable_mpfb(bpy)
print("addon_enable OK", flush=True)
human = svc["HumanService"].create_human()
print("verify create_human OK verts=%d" % len(human.data.vertices), flush=True)
print("MPFB EXTENSION INSTALL PASSED", flush=True)
bh.finish(0)
