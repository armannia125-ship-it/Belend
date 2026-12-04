"""Headless MPFB2 smoke test with diagnostics. PIPELINE VALIDATION ONLY (neutral human, not a likeness)."""
import sys, os, time, math, socket, faulthandler
# Prevent any network probe to non-allowed hosts from hanging the process.
socket.setdefaulttimeout(5)
faulthandler.dump_traceback_later(120, exit=True)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "vendor", "mpfb2", "src"))
def log(*a): print(*a, flush=True)
log("STEP 0: importing bpy")
import bpy
try:
    bpy.context.preferences.system.use_online_access = False
    log("online_access disabled")
except Exception as e:
    log("online_access warn:", e)
bpy.ops.wm.read_factory_settings(use_empty=True)
log("STEP 1: importing mpfb")
import mpfb
log("STEP 2: mpfb.register()")
mpfb.register()
log("STEP 3: register done; importing services")
from mpfb.services.humanservice import HumanService
from mpfb.services.locationservice import LocationService
log("mpfb data dir:", LocationService.get_mpfb_data(""))
log("STEP 4: create_human()")
t0 = time.time()
human = HumanService.create_human()
log("create_human OK %.2fs verts=%d faces=%d" % (time.time()-t0, len(human.data.vertices), len(human.data.polygons)))
log("STEP 5: add_builtin_rig(default)")
t0 = time.time()
rig = HumanService.add_builtin_rig(human, "default")
log("rig OK %.2fs bones=%d" % (time.time()-t0, len(rig.data.bones) if rig else 0))
log("shape keys:", len(human.data.shape_keys.key_blocks) if human.data.shape_keys else 0)
log("STEP 6: camera + render setup")
from mathutils import Vector
bb = [human.matrix_world @ Vector(c) for c in human.bound_box]
xs=[v.x for v in bb]; ys=[v.y for v in bb]; zs=[v.z for v in bb]
cx=(min(xs)+max(xs))/2; cy=(min(ys)+max(ys))/2; cz=(min(zs)+max(zs))/2; height=max(zs)-min(zs)
cam_data=bpy.data.cameras.new("Cam"); cam=bpy.data.objects.new("Cam",cam_data); bpy.context.collection.objects.link(cam)
cam.location=(cx, cy-height*1.7, cz); cam.rotation_euler=(math.radians(90),0,0); cam_data.lens=50
bpy.context.scene.camera=cam
lt=bpy.data.objects.new("Key",bpy.data.lights.new("Key",'AREA')); bpy.context.collection.objects.link(lt)
lt.location=(cx+2,cy-3,cz+2); lt.data.energy=500; lt.data.size=3
sc=bpy.context.scene
sc.render.engine='CYCLES'; sc.cycles.device='CPU'; sc.cycles.samples=16; sc.cycles.use_denoising=True
sc.render.resolution_x=320; sc.render.resolution_y=448
sc.render.filepath=os.path.join(ROOT,"work","smoke_human_front.png"); sc.render.image_settings.file_format='PNG'
log("STEP 7: rendering")
t0=time.time()
bpy.ops.render.render(write_still=True)
log("RENDER OK %.2fs"%(time.time()-t0))
log("STEP 8: export GLB")
glb=os.path.join(ROOT,"work","smoke_human.glb")
bpy.ops.export_scene.gltf(filepath=glb, export_format='GLB', export_skins=True, export_morph=True)
log("GLB OK bytes=%d"%os.path.getsize(glb))
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT,"work","smoke_human.blend"))
log("SMOKE TEST PASSED")
faulthandler.cancel_dump_traceback_later()
