"""Shared helpers for running Blender (bpy) + MPFB headlessly in this sandbox.

Import this module FIRST (before `import bpy`) and call guard_network() so that
any probe to a non-allowed host fails fast instead of hanging the process.
After `import bpy`, call enable_mpfb() to load the MPFB extension and get services.
"""
import os, socket, importlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MPFB_MODULE = "bl_ext.user_default.mpfb"

def guard_network(timeout=3):
    """Block non-loopback connects; cap socket timeouts. Prevents hangs on blocked hosts."""
    socket.setdefaulttimeout(timeout)
    if getattr(socket.socket.connect, "_guarded", False):
        return
    orig = socket.socket.connect
    def guarded(self, address):
        try:
            host = address[0]
        except Exception:
            host = ""
        if host not in ("127.0.0.1", "::1", "localhost", ""):
            raise OSError("network blocked in headless sandbox: %r" % (address,))
        return orig(self, address)
    guarded._guarded = True
    socket.socket.connect = guarded

def disable_online_access(bpy):
    try:
        bpy.context.preferences.system.use_online_access = False
    except Exception:
        pass

def enable_mpfb(bpy):
    """Enable the installed MPFB extension and return a dict of service classes."""
    disable_online_access(bpy)
    bpy.ops.preferences.addon_enable(module=MPFB_MODULE)
    def svc(name, key):
        return getattr(importlib.import_module(f"{MPFB_MODULE}.services.{name}"), key)
    return {
        "HumanService": svc("humanservice", "HumanService"),
        "TargetService": svc("targetservice", "TargetService"),
        "RigService": svc("rigservice", "RigService"),
        "MaterialService": svc("materialservice", "MaterialService"),
        "AssetService": svc("assetservice", "AssetService"),
        "LocationService": svc("locationservice", "LocationService"),
        "SystemService": svc("systemservice", "SystemService"),
        "ObjectProperties": getattr(importlib.import_module(f"{MPFB_MODULE}.entities.objectproperties"), "HumanObjectProperties"),
    }

def clean_scene(bpy):
    bpy.ops.wm.read_factory_settings(use_empty=True)

def finish(code=0):
    """Exit immediately, bypassing bpy's slow/hanging atexit leak detector.
    Call ONLY after all renders/exports/saves are complete and flushed."""
    import sys
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(code)
