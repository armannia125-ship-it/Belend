"""Enable already-installed MPFB extension and create a human. Diagnostics on.
PIPELINE VALIDATION ONLY -- neutral human, not a likeness."""
import sys, os, time, math, socket, faulthandler
socket.setdefaulttimeout(3)
# Hard-block any non-loopback network connect so blocked hosts can never hang us.
_orig_connect = socket.socket.connect
def _guarded_connect(self, address):
    try:
        host = address[0]
    except Exception:
        host = ""
    if host not in ("127.0.0.1", "::1", "localhost", ""):
        raise OSError("network blocked in headless sandbox: %r" % (address,))
    return _orig_connect(self, address)
socket.socket.connect = _guarded_connect
faulthandler.dump_traceback_later(150, exit=True)
def log(*a): print(*a, flush=True)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
log("STEP 0 import bpy")
import bpy
bpy.context.preferences.system.use_online_access = False
log("STEP 1 addon_enable")
t0=time.time()
bpy.ops.preferences.addon_enable(module="bl_ext.user_default.mpfb")
log("addon_enable OK %.2fs"%(time.time()-t0))
import importlib
hs = importlib.import_module("bl_ext.user_default.mpfb.services.humanservice")
HumanService = hs.HumanService
log("STEP 2 create_human")
t0=time.time()
human = HumanService.create_human()
log("create_human OK %.2fs verts=%d faces=%d"%(time.time()-t0, len(human.data.vertices), len(human.data.polygons)))
log("STEP 3 add_builtin_rig default")
t0=time.time()
rig = HumanService.add_builtin_rig(human, "default")
log("rig OK %.2fs bones=%d"%(time.time()-t0, len(rig.data.bones) if rig else 0))
log("shape keys:", len(human.data.shape_keys.key_blocks) if human.data.shape_keys else 0)
log("STEP 4 export GLB")
glb=os.path.join(ROOT,"work","smoke_human.glb")
bpy.ops.export_scene.gltf(filepath=glb, export_format='GLB', export_skins=True, export_morph=True)
log("GLB OK bytes=%d"%os.path.getsize(glb))
log("STEP 5 render")
from mathutils import Vector
bb=[human.matrix_world @ Vector(c) for c in human.bound_box]
xs=[v.x for v in bb]; ys=[v.y for v in bb]; zs=[v.z for v in bb]
cx=(min(xs)+max(xs))/2; cy=(min(ys)+max(ys))/2; cz=(min(zs)+max(zs))/2; height=max(zs)-min(zs)
cd=bpy.data.cameras.new("Cam"); cam=bpy.data.objects.new("Cam",cd); bpy.context.collection.objects.link(cam)
cam.location=(cx,cy-height*1.7,cz); cam.rotation_euler=(math.radians(90),0,0); cd.lens=50
bpy.context.scene.camera=cam
lt=bpy.data.objects.new("Key",bpy.data.lights.new("Key",'AREA')); bpy.context.collection.objects.link(lt)
lt.location=(cx+2,cy-3,cz+2); lt.data.energy=500; lt.data.size=3
sc=bpy.context.scene; sc.render.engine='CYCLES'; sc.cycles.device='CPU'; sc.cycles.samples=16; sc.cycles.use_denoising=True
sc.render.resolution_x=320; sc.render.resolution_y=448
sc.render.filepath=os.path.join(ROOT,"work","smoke_human_front.png"); sc.render.image_settings.file_format='PNG'
t0=time.time(); bpy.ops.render.render(write_still=True); log("RENDER OK %.2fs"%(time.time()-t0))
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT,"work","smoke_human.blend"))
log("SMOKE TEST PASSED")
faulthandler.cancel_dump_traceback_later()
