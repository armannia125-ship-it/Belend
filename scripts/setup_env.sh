#!/usr/bin/env bash
# Reproducible environment setup for the Belend Digital Twin pipeline.
# Allowed network hosts in this sandbox: github.com, codeload.github.com,
# api.github.com, registry.npmjs.org, pypi.org, files.pythonhosted.org
set -uo pipefail
cd "$(dirname "$0")/.."
ROOT="$PWD"
echo "== [1/5] Python venv =="
if [ ! -d .venv ]; then python3 -m venv .venv || exit 1; fi
.venv/bin/pip install -q --upgrade pip wheel || exit 1

echo "== [2/5] Blender as Python module (bpy) =="
if ! .venv/bin/python -c "import bpy" 2>/dev/null; then
  .venv/bin/pip install "bpy==4.5.17" || .venv/bin/pip install "bpy==4.2.23" || exit 1
fi
.venv/bin/python - <<'EOF'
import bpy
print("bpy OK:", bpy.app.version_string)
EOF

echo "== [3/5] MPFB2 (MakeHuman Plugin For Blender — base mesh, morph targets, rigs) =="
if [ ! -d vendor/mpfb2 ]; then
  git clone --depth 1 https://github.com/makehumancommunity/mpfb2 vendor/mpfb2 || exit 1
fi

echo "== [4/5] MakeHuman core assets (CC0 skins, eyes, teeth, hair meshes) =="
if [ ! -d vendor/makehuman ]; then
  git clone --depth 1 https://github.com/makehumancommunity/makehuman vendor/makehuman || exit 1
fi

echo "== [5/7] Forma (npm WASM CLI) =="
if [ ! -f package.json ]; then npm init -y >/dev/null; fi
npm install --no-audit --no-fund forma-3d@0.4.5 || exit 1

echo "== [6/7] Headless X11/GL stub libraries for bpy =="
.venv/bin/python scripts/make_headless_stubs.py || exit 1

echo "== [7/7] Install MPFB2 as a Blender extension =="
LD_LIBRARY_PATH="$ROOT/vendor/headless-libs" .venv/bin/python scripts/install_mpfb_extension.py || exit 1

echo "== SETUP DONE =="
echo "Run Blender scripts via: scripts/run_blender.sh <script.py>"
