#!/usr/bin/env python3
"""Generate minimal stub shared libraries so the `bpy` (Blender-as-Python-module)
wheel can be imported on a slim headless image that lacks X11/OpenGL system libs.

Background
----------
The manylinux `bpy` wheel links against libXrender/libXfixes/libXi/libxkbcommon/
libSM/libICE/libGL. On this sandbox those are absent and apt is blocked (only
github.com / npm / PyPI hosts are reachable). For a *headless Cycles-CPU + glTF*
workflow Blender never actually calls X11/GL functions -- the libraries only need
to exist so the dynamic linker can resolve them. We therefore emit stub .so files
exporting exactly the symbols Blender references (as no-ops), with the correct
soname and (for xkbcommon) symbol version. This is validated by a real Cycles
render + GLB export in scripts/smoke tests.

GPU compute libs (libcuda/libamdhip64/libze_loader) and the lazily-loaded
USD/MaterialX GL libs are intentionally NOT stubbed: leaving them absent makes
OpenImageDenoise cleanly fall back to CPU and avoids fake GPU devices.

Run: .venv/bin/python scripts/make_headless_stubs.py
Output: vendor/headless-libs/*.so  (add to LD_LIBRARY_PATH when running bpy)
"""
import os, re, glob, subprocess, sys, shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "vendor", "headless-libs")

def find_bpy_dir():
    # locate site-packages/bpy inside the venv
    cands = glob.glob(os.path.join(ROOT, ".venv", "lib", "python*", "site-packages", "bpy"))
    if cands:
        return cands[0]
    import importlib.util
    spec = importlib.util.find_spec("bpy")
    if spec and spec.submodule_search_locations:
        return list(spec.submodule_search_locations)[0]
    raise SystemExit("bpy package not found; run scripts/setup_env.sh first")

def nm_symbols(so, defined):
    flag = "--defined-only" if defined else "--undefined-only"
    out = subprocess.run(["nm", "-D", flag, so], capture_output=True, text=True).stdout
    syms = set()
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 2:
            syms.add(parts[-1].split("@")[0])
    return syms

def main():
    bpy_dir = find_bpy_dir()
    os.makedirs(OUT, exist_ok=True)
    sos = [s for s in glob.glob(os.path.join(bpy_dir, "**", "*.so*"), recursive=True) if os.path.isfile(s)]
    undef = set()
    for so in sos:
        undef |= nm_symbols(so, defined=False)
    provided = set()
    for lib in ["libX11.so.6", "libXext.so.6", "libxcb.so.1", "libXau.so.6", "libXdmcp.so.6"]:
        p = os.path.join("/usr/lib/x86_64-linux-gnu", lib)
        if os.path.exists(p):
            provided |= nm_symbols(p, defined=True)

    # libXi carries legacy names (XOpenDevice, _XiGetDevicePresenceNotifyEvent, ...)
    xi_syms = sorted(s for s in undef if (s.startswith("X") or s.startswith("_Xi") or s.startswith("XI")) and s not in provided)
    xkb_syms = sorted(s for s in undef if s.startswith("xkb_"))
    xfixes_syms = sorted(s for s in undef if s.startswith("XFixes"))
    gl_syms = sorted(s for s in undef if (re.match(r"^gl[A-Z]", s) or s.startswith("glX")) and s not in provided)

    specs = {
        "libXrender.so.1": [],            # DT_NEEDED only, no referenced symbols
        "libXfixes.so.3": xfixes_syms,
        "libXi.so.6": xi_syms,
        "libSM.so.6": [],                 # DT_NEEDED only
        "libICE.so.6": [],                # DT_NEEDED only
        "libGL.so.1": gl_syms,
        "libxkbcommon.so.0": xkb_syms,
    }
    tmp = os.path.join(ROOT, "work", "stub_src")
    os.makedirs(tmp, exist_ok=True)
    for soname, syms in specs.items():
        c = os.path.join(tmp, soname + ".c")
        with open(c, "w") as f:
            f.write("/* auto-generated headless stub -- see scripts/make_headless_stubs.py */\n")
            for s in syms:
                f.write(f"void {s}(void) {{}}\n")
        cmd = ["gcc", "-shared", "-fPIC", f"-Wl,-soname,{soname}", "-o", os.path.join(OUT, soname), c]
        if soname == "libxkbcommon.so.0":
            vmap = os.path.join(tmp, "xkb.map")
            with open(vmap, "w") as f:
                f.write("V_0.5.0 { global: xkb_*; local: *; };\n")
            cmd += [f"-Wl,--version-script={vmap}"]
        subprocess.run(cmd, check=True)
        print(f"built {soname}: {len(syms)} symbols")
    print("STUBS OK ->", OUT)

if __name__ == "__main__":
    main()
