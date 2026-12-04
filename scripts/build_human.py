"""Build the Belend digital-twin human (iteration-driven) from the reference photo.

MPFB base human -> macro -> facial morph targets -> eyes + skin + painted brow/beard
regions + fitted hair cap -> rig + expression shapes -> Cycles CPU renders -> GLB/blend.
Forma handles QA + four-view quad preview separately.

HONESTY: best-effort likeness from one front photo (not a scan); hidden body parts are
generic-plausible and labeled; hair/beard/brows are approximations refined per iteration.

Run: scripts/run_blender.sh scripts/build_human.py
"""
import sys, os, math, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import blender_headless as bh
bh.guard_network()
ROOT = bh.ROOT
import bpy, bmesh
from mathutils import Vector
bh.disable_online_access(bpy); bh.clean_scene(bpy)
svc = bh.enable_mpfb(bpy)
HumanService = svc["HumanService"]; TargetService = svc["TargetService"]
LocationService = svc["LocationService"]; MaterialService = svc["MaterialService"]
OP = svc["ObjectProperties"]
TARGETS = LocationService.get_mpfb_data("targets")
MH_DATA = os.path.join(ROOT, "vendor", "makehuman", "makehuman", "data")
OUT = os.path.join(ROOT, "deliverables"); os.makedirs(OUT, exist_ok=True)
WORK = os.path.join(ROOT, "work"); os.makedirs(WORK, exist_ok=True)
def log(*a): print(*a, flush=True)

MACRO = {"gender":1.0, "age":0.5, "caucasian":1.0, "asian":0.0, "african":0.0,
         "muscle":0.5, "weight":0.45, "height":0.5, "proportions":0.5}
FACE_TARGETS = {
    "head/head-oval.target.gz": 0.55, "head/head-scale-horiz-decr.target.gz": 0.45,
    "head/head-scale-vert-incr.target.gz": 0.16, "chin/chin-width-decr.target.gz": 0.38,
    "chin/chin-height-incr.target.gz": 0.10, "chin/chin-cleft-decr.target.gz": 0.6,
    "chin/chin-triangle.target.gz": 0.18, "cheek/l-cheek-volume-decr.target.gz": 0.35,
    "cheek/r-cheek-volume-decr.target.gz": 0.35, "cheek/l-cheek-bones-incr.target.gz": 0.10,
    "cheek/r-cheek-bones-incr.target.gz": 0.10, "forehead/forehead-scale-vert-incr.target.gz": 0.10,
    "eyebrows/eyebrows-trans-down.target.gz": 0.55, "eyebrows/eyebrows-angle-up.target.gz": 0.05,
    "nose/nose-scale-vert-incr.target.gz": 0.30, "nose/nose-hump-decr.target.gz": 0.55,
    "nose/nose-point-width-incr.target.gz": 0.26, "nose/nose-volume-incr.target.gz": 0.14,
    "nose/nose-scale-horiz-incr.target.gz": 0.08, "mouth/mouth-lowerlip-volume-incr.target.gz": 0.30,
    "mouth/mouth-cupidsbow-incr.target.gz": 0.20, "mouth/mouth-upperlip-height-decr.target.gz": 0.10,
    "eyes/l-eye-scale-incr.target.gz": 0.22, "eyes/r-eye-scale-incr.target.gz": 0.22,
    "ears/l-ear-wing-decr.target.gz": 0.20, "ears/r-ear-wing-decr.target.gz": 0.20,
    "ears/l-ear-shape-round.target.gz": 0.30, "ears/r-ear-shape-round.target.gz": 0.30,
    "asym/asym-brown-1-l.target.gz": 0.05, "asym/asym-jaw-1-r.target.gz": 0.03,
}
EXPRESSIONS = {
    "blink_L": "units/caucasian/eye-left-closure.target.gz",
    "blink_R": "units/caucasian/eye-right-closure.target.gz",
    "jaw_open": "units/caucasian/mouth-open.target.gz",
    "brow_up_L": "units/caucasian/eyebrows-left-up.target.gz",
    "brow_up_R": "units/caucasian/eyebrows-right-up.target.gz",
    "smile": "units/caucasian/mouth-upward-retraction.target.gz",
    "mouth_purse": "units/caucasian/mouth-pursing.target.gz",
}
RENDER = {"res_head": (400, 520), "samples": 28}

def centroid(human, gname):
    vg = human.vertex_groups.get(gname)
    if not vg: return None
    pts = [human.matrix_world @ v.co for v in human.data.vertices if any(g.group == vg.index for g in v.groups)]
    return Vector(tuple(sum(p[i] for p in pts)/len(pts) for i in range(3))) if pts else None

def landmarks(human):
    bb = [human.matrix_world @ Vector(c) for c in human.bound_box]
    eyeL = centroid(human,"joint-l-eye"); eyeR = centroid(human,"joint-r-eye")
    jaw = centroid(human,"joint-jaw"); mouth = centroid(human,"joint-mouth"); head = centroid(human,"joint-head")
    em = (eyeL+eyeR)/2 if eyeL and eyeR else Vector((0,-0.12,max(v.z for v in bb)-0.11))
    # Use the EVALUATED (subsurf) mesh: the rendered skull crown sits well above the cage.
    dg = bpy.context.evaluated_depsgraph_get(); he = human.evaluated_get(dg); ev_me = he.to_mesh()
    ev = [he.matrix_world @ v.co for v in ev_me.vertices]
    top = max(p.z for p in ev)
    hv = [p for p in ev if p.z > em.z-0.03]
    he.to_mesh_clear()
    lm = dict(eyeL=eyeL, eyeR=eyeR, jaw=jaw, mouth=mouth, head=head, top=top, eye_mid=em,
              minx=min(v.x for v in bb), maxx=max(v.x for v in bb),
              miny=min(v.y for v in bb), maxy=max(v.y for v in bb), minz=min(v.z for v in bb), maxz=top,
              hx0=min(v.x for v in hv), hx1=max(v.x for v in hv),
              hy0=min(v.y for v in hv), hy1=max(v.y for v in hv),
              hz0=min(v.z for v in hv), hz1=max(v.z for v in hv))
    lm["H"] = top - lm["minz"]
    log("lm eye=%s jaw=%.3f mouth=%.3f top=%.3f headY[%.3f,%.3f]" %
        (tuple(round(x,3) for x in em), jaw.z, mouth.z, top, lm["hy0"], lm["hy1"]))
    return lm

def new_obj(name, verts, faces):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.update()
    ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob)
    return ob

def mat_simple(name, color, rough, alpha=1.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    if alpha < 1.0:
        b.inputs["Alpha"].default_value = alpha
        try: m.blend_method = 'BLEND'
        except Exception: pass
    return m

def build_base():
    h = HumanService.create_human()
    for k,v in MACRO.items(): OP.set_value(k,v,entity_reference=h)
    TargetService.reapply_macro_details(h)
    log("base verts=%d" % len(h.data.vertices)); return h

def shape_face(h):
    n=0
    for rel,w in FACE_TARGETS.items():
        p=os.path.join(TARGETS,rel)
        if os.path.exists(p): TargetService.load_target(h,p,weight=w); n+=1
    log("face targets:",n)

def bake_shape_keys(h):
    """Fold macro+face-target shape keys into the base mesh so cage coords == rendered coords.
    Expression morphs are added AFTER this and stay as live shape keys."""
    if not h.data.shape_keys: return
    bpy.context.view_layer.objects.active = h
    for o in bpy.context.selected_objects: o.select_set(False)
    h.select_set(True)
    bpy.ops.object.shape_key_remove(all=True, apply_mix=True)
    h.data.update()
    log("baked shape keys; crown now %.4f" % max((h.matrix_world @ v.co).z for v in h.data.vertices))

def add_expression_shapes(h):
    n=0
    for name,rel in EXPRESSIONS.items():
        p=os.path.join(TARGETS,"expression",rel)
        if os.path.exists(p):
            TargetService.load_target(h,p,weight=0.0)
            if h.data.shape_keys: h.data.shape_keys.key_blocks[-1].name=name
            n+=1
    log("expression shapes:",n)

def add_eyes(h):
    path=os.path.join(MH_DATA,"eyes","high-poly","high-poly.mhclo")
    try:
        eyes=HumanService.add_mhclo_asset(path,h,asset_type="Eyes",subdiv_levels=1)
        m=bpy.data.materials.new("EyeBrown"); m.use_nodes=True
        nt=m.node_tree; b=nt.nodes.get("Principled BSDF"); tex=nt.nodes.new("ShaderNodeTexImage")
        img=os.path.join(MH_DATA,"eyes","materials","brown_eye.png")
        if os.path.exists(img):
            tex.image=bpy.data.images.load(img); nt.links.new(tex.outputs["Color"],b.inputs["Base Color"])
        b.inputs["Roughness"].default_value=0.12
        try: b.inputs["Coat Weight"].default_value=0.7
        except Exception: pass
        eyes.data.materials.clear(); eyes.data.materials.append(m)
        log("eyes added"); return eyes
    except Exception as e:
        log("eyes FAILED:",e); return None

def apply_skin(h):
    try:
        HumanService.set_character_skin(None,h,skin_type="LAYERED")
        m=MaterialService.get_material(h,0)
        if m and m.node_tree:
            cg=[n for n in m.node_tree.nodes if n.type=='GROUP' and 'color' in n.name.lower()]
            for g in cg:
                inp={s.name:s for s in g.inputs}
                def setc(name, val):
                    if name in inp and hasattr(inp[name],"default_value"):
                        try: inp[name].default_value=val
                        except Exception: pass
                # light-olive skin tone; enable overrides so they take effect
                setc("SkinOverride", 1.0); setc("SkinColor", (0.80,0.63,0.52,1.0))
                setc("DiffuseTextureStrength", 0.35)
                setc("LipsOverride", 1.0); setc("LipsColor", (0.66,0.40,0.36,1.0))
                setc("EyelidOverride", 1.0); setc("EyelidColor", (0.78,0.61,0.50,1.0))
        log("skin applied + tone override")
    except Exception as e:
        log("skin failed (%s); custom"%e)
        m=mat_simple("SkinCustom",(0.78,0.60,0.49),0.48)
        b=m.node_tree.nodes.get("Principled BSDF")
        try:
            b.inputs["Subsurface Weight"].default_value=0.12
            b.inputs["Subsurface Radius"].default_value=(0.36,0.16,0.10)
        except Exception: pass
        h.data.materials.clear(); h.data.materials.append(m)

def paint_region(h, mat, predicate):
    h.data.materials.append(mat)
    slot=len(h.data.materials)-1; n=0
    for p in h.data.polygons:
        c=h.matrix_world @ p.center
        if predicate(c): p.material_index=slot; n+=1
    return n

def add_eyebrows(h, lm):
    em=lm["eye_mid"]; ez=em.z; ey=em.y
    brow=mat_simple("BrowHair",(0.020,0.016,0.013),0.65)
    def pred(c):
        ax=abs(c.x)
        if not (0.006 <= ax <= 0.070): return False
        if c.y > ey+0.010: return False
        # thick, near-straight, low-set brow; dense inner head, slight taper outward
        arch=0.003*math.sin(min(max((ax-0.006)/0.064,0.0),1.0)*math.pi)
        thick=0.021 if ax<0.040 else 0.016
        z0=ez+0.010+arch; z1=z0+thick
        return z0 <= c.z <= z1
    n=paint_region(h,brow,pred); log("brow faces:",n)

def add_beard(h, lm):
    jaw=lm["jaw"]; mouth=lm["mouth"]; em=lm["eye_mid"]
    beard=mat_simple("BeardStubble",(0.05,0.038,0.03),0.8)
    # subtle stubble variation
    nt=beard.node_tree; b=nt.nodes.get("Principled BSDF")
    noise=nt.nodes.new("ShaderNodeTexNoise"); noise.inputs["Scale"].default_value=180.0
    ramp=nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color=(0.03,0.024,0.02,1); ramp.color_ramp.elements[1].color=(0.10,0.08,0.06,1)
    nt.links.new(noise.outputs["Fac"],ramp.inputs["Fac"]); nt.links.new(ramp.outputs["Color"],b.inputs["Base Color"])
    z_lo=jaw.z-0.006; front=em.y+0.024
    # lighter cheek/sideburn fade (painted first, dense overrides overlap)
    fade=mat_simple("BeardFade",(0.14,0.11,0.09),0.85)
    def fade_pred(c):
        ax=abs(c.x); dz=c.z-mouth.z
        if not (-0.004 < dz <= 0.034): return False
        if not (0.028 <= ax < 0.080): return False
        if c.y > front+0.008: return False
        return True
    nf=paint_region(h,fade,fade_pred)
    def pred(c):
        ax=abs(c.x); dz=c.z-mouth.z
        if c.y > front: return False
        if ax > 0.082: return False
        if abs(dz) < 0.008 and ax < 0.023: return False   # lip aperture only
        if dz > 0.020 and ax < 0.020: return False        # nose / septum
        dense_low = (z_lo <= c.z <= mouth.z-0.004)        # jaw + chin
        mustache  = (0.008 <= dz <= 0.022 and ax < 0.036)
        soul      = (-0.024 <= dz <= -0.008 and ax < 0.016)
        return dense_low or mustache or soul
    n=paint_region(h,beard,pred); log("beard faces:",n,"fade:",nf)

def add_clothes(h, lm):
    """Paint a navy suit + white shirt/collar onto the body (portrait context).
    Material regions on the same mesh (not separate garment geometry) — labeled approximation."""
    jaw=lm["jaw"]; neck=jaw.z-0.05
    navy=mat_simple("SuitNavy",(0.045,0.085,0.17),0.75)
    white=mat_simple("ShirtWhite",(0.88,0.88,0.90),0.6)
    def suit(c): return c.z<neck and abs(c.x)<0.30
    ns=paint_region(h,navy,suit)
    def shirt(c):
        if not (neck-0.24 < c.z < neck): return False
        if c.y > 0.0: return False
        t=(c.z-(neck-0.24))/0.24
        return abs(c.x) < 0.060*t          # V opening narrowing downward
    nw=paint_region(h,white,shirt)
    def collar(c):
        return (neck-0.05 < c.z < neck+0.005) and abs(c.x)<0.075 and c.y<0.0
    nc=paint_region(h,white,collar)
    log("suit faces:",ns,"shirt:",nw,"collar:",nc)

def add_hair(h, lm):
    # Closed ellipsoid hair cap sized to the cranium (guaranteed outward normals,
    # visible crown). Hairline shaped: high forehead, lower sides/nape, curtain bangs.
    import bmesh, math
    em=lm["eye_mid"]; ez=em.z; ey=em.y
    cx=(lm["hx0"]+lm["hx1"])/2.0
    cy=-0.063                        # measured skull-crown Y (forward of center)
    cz=ez+0.030                      # equator at temple level so volume hugs the skull
    rx=(lm["hx1"]-lm["hx0"])/2.0+0.008
    ry=(lm["hy1"]-lm["hy0"])/2.0+0.014
    rz=(lm["top"]-cz)+0.030          # top of cap sits above the crown
    bm=bmesh.new()
    bmesh.ops.create_uvsphere(bm,u_segments=48,v_segments=28,radius=1.0)
    for v in bm.verts:
        x,y,z=v.co.x*rx, v.co.y*ry, v.co.z*rz
        v.co=Vector((cx+x, cy+y, cz+z))
    # sculpt toward a center-part curtain: flatter crown, center groove, temple volume
    for v in bm.verts:
        p=v.co; ax=abs(p.x-cx)
        if p.z>cz: p.z=cz+(p.z-cz)*0.90                 # less domed
        if p.y<ey+0.02 and ax<0.016 and p.z>cz:          # center part dip
            p.z-=0.014*(1-ax/0.016)
        if cz-0.03<p.z<cz+0.03:                          # volume at temples
            p.x=cx+(p.x-cx)*1.06
    # hairline height as a function of position (world)
    def hairline(p):
        front = p.y < ey+0.015                 # toward the face
        ax=abs(p.x-cx)
        if front:
            if ax < 0.020: return ez+0.050     # center part: expose forehead
            if ax < 0.060: return ez+0.028     # curtains dip over forehead corners
            return ez+0.018
        return ez-0.030                        # sides & nape fall past the ear
    drop=[v for v in bm.verts if v.co.z < hairline(v.co)]
    bmesh.ops.delete(bm,geom=drop,context='VERTS')
    ctr=Vector((cx,cy,cz))
    bmesh.ops.holes_fill(bm,edges=[e for e in bm.edges if e.is_boundary],sides=0)
    for f in bm.faces:
        if f.normal.dot(f.calc_center_median()-ctr) < 0: f.normal_flip()
    me=bpy.data.meshes.new("Hair"); bm.to_mesh(me); bm.free()
    hair=bpy.data.objects.new("Hair",me); bpy.context.collection.objects.link(hair)
    bpy.context.view_layer.objects.active=hair
    bpy.ops.object.shade_smooth()
    m=mat_simple("HairBlack",(0.012,0.010,0.009),0.42)
    m.use_backface_culling=False
    try: m.node_tree.nodes["Principled BSDF"].inputs["Anisotropic"].default_value=0.5
    except Exception: pass
    hair.data.materials.append(m)
    log("hair cap verts=%d faces=%d rx=%.3f ry=%.3f rz=%.3f top=%.3f"%(len(me.vertices),len(me.polygons),rx,ry,rz,cz+rz))
    return hair

def add_rig(h):
    rig=HumanService.add_builtin_rig(h,"default"); log("rig bones=%d"%len(rig.data.bones)); return rig

def setup_studio(lm):
    sc=bpy.context.scene
    sc.render.engine='CYCLES'; sc.cycles.device='CPU'; sc.cycles.samples=RENDER["samples"]; sc.cycles.use_denoising=True
    try: sc.cycles.denoiser='OPENIMAGEDENOISE'
    except Exception: pass
    try:
        sc.view_settings.view_transform='Standard'; sc.view_settings.look='None'
        sc.view_settings.exposure=-1.0
    except Exception: pass
    w=bpy.data.worlds.new("World"); sc.world=w; w.use_nodes=True
    bg=w.node_tree.nodes.get("Background"); bg.inputs[0].default_value=(0.80,0.81,0.84,1); bg.inputs[1].default_value=0.12
    em=lm["eye_mid"]; top=lm["top"]
    def area(name,loc,e,s):
        lt=bpy.data.objects.new(name,bpy.data.lights.new(name,'AREA')); bpy.context.collection.objects.link(lt)
        lt.location=loc; lt.data.energy=e; lt.data.size=s
        lt.rotation_euler=(Vector(em)-Vector(loc)).normalized().to_track_quat('-Z','Y').to_euler()
    area("Key",(-1.0,em.y-1.4,top+0.25),40,1.8)
    area("Fill",(1.4,em.y-1.0,em.z+0.1),15,2.5)
    area("Rim",(0.3,lm["maxy"]+1.3,top+0.5),30,1.2)
    cd=bpy.data.cameras.new("Cam"); cam=bpy.data.objects.new("Cam",cd); bpy.context.collection.objects.link(cam); sc.camera=cam
    return cam

def render_view(cam,target,loc,lens,res,fp):
    cam.location=loc; cam.rotation_euler=(Vector(target)-Vector(loc)).normalized().to_track_quat('-Z','Y').to_euler()
    cam.data.lens=lens; sc=bpy.context.scene
    sc.render.resolution_x,sc.render.resolution_y=res; sc.render.filepath=fp; sc.render.image_settings.file_format='PNG'
    bpy.ops.render.render(write_still=True); log("rendered",os.path.basename(fp))

def composite_quad(paths,fp):
    # stitch 4 equal-size images into a 2x2 grid using numpy + bpy image (no PIL)
    import numpy as np
    imgs=[bpy.data.images.load(p) for p in paths]
    w,h=imgs[0].size
    tiles=[np.array(im.pixels[:],dtype=np.float32).reshape(h,w,4) for im in imgs]
    for im in imgs: bpy.data.images.remove(im)
    top_row=np.concatenate([tiles[0],tiles[1]],axis=1)
    bot_row=np.concatenate([tiles[2],tiles[3]],axis=1)
    grid=np.concatenate([bot_row,top_row],axis=0)   # bpy rows are bottom-to-top
    out=bpy.data.images.new("quad",width=w*2,height=h*2,alpha=True)
    out.pixels=grid.ravel().tolist()
    out.filepath_raw=fp; out.file_format='PNG'; out.save()
    bpy.data.images.remove(out)
    log("composited",os.path.basename(fp))

def render_all(h,lm):
    cam=setup_studio(lm); em=lm["eye_mid"]; top=lm["top"]
    head_c=Vector((0,em.y,(top+lm["jaw"].z)/2 + 0.01))
    # likeness check views (elevated so the hair cap is visible)
    render_view(cam,head_c,(0,em.y-0.78,head_c.z+0.38),50,RENDER["res_head"],os.path.join(WORK,"likeness_front.png"))
    render_view(cam,head_c,(-0.56,em.y-0.62,head_c.z+0.38),50,RENDER["res_head"],os.path.join(WORK,"likeness_34.png"))
    # head turnaround for the quad sheet
    hr=(300,390); qd=[]
    for name,loc in [("front",(0,em.y-0.80,head_c.z+0.30)),
                     ("side",(0.80,em.y,head_c.z+0.30)),
                     ("back",(0,em.y+0.80,head_c.z+0.30)),
                     ("tq",(-0.58,em.y-0.60,head_c.z+0.30))]:
        fp=os.path.join(WORK,"q_%s.png"%name)
        render_view(cam,head_c,loc,55,hr,fp); qd.append(fp)
    composite_quad(qd,os.path.join(OUT,"human_quad.png"))
    # full-body turnaround
    H=top-lm["minz"]; bz=(top+lm["minz"])/2; dist=H*2.6; rb=(420,720)
    body_c=Vector((0,em.y,bz))
    render_view(cam,body_c,(0,em.y-dist,bz+0.05),70,rb,os.path.join(OUT,"human_front.png"))
    render_view(cam,body_c,(dist,em.y,bz+0.05),70,rb,os.path.join(OUT,"human_side.png"))
    render_view(cam,body_c,(0,em.y+dist,bz+0.05),70,rb,os.path.join(OUT,"human_back.png"))
    render_view(cam,body_c,(dist*0.72,em.y-dist*0.72,bz+0.12),65,rb,os.path.join(OUT,"human_preview.png"))

def export_all(h):
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT,"human.glb"),export_format='GLB',export_skins=True,export_morph=True,export_yup=True)
    log("exported human.glb")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT,"human.blend")); log("saved human.blend")

def export_rigged(h):
    # Try a Rigify control rig (IK/FK + face); fall back to the default skeleton.
    ok=False
    try:
        bpy.ops.preferences.addon_enable(module="rigify")
        svc=bh.enable_mpfb(bpy)
        if svc["SystemService"].check_for_rigify():
            meta=svc["HumanService"].add_builtin_rig(h,"rigify.human")
            svc["RigService"].generate_rigify_rig(meta,meta_rig_action="hide")
            ok=True; log("rigify rig generated")
    except Exception as e:
        log("rigify unavailable, using default rig:",repr(e)[:160])
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT,"rigged_human.glb"),export_format='GLB',export_skins=True,export_morph=True,export_yup=True)
    log("exported rigged_human.glb (rigify=%s)"%ok)

def render_photo_portrait(h, lm):
    """Front portrait with the reference photo projected onto the surface (V-warped so photo
    landmarks align with our geometry). Front likeness ~ photo; geometry stays generic.
    Run AFTER exports so the GLB/blend keep the clean procedural materials."""
    ref=os.path.join(ROOT,"references","reference_front.jpg")
    if not os.path.exists(ref): log("no reference; skip photo portrait"); return
    em=lm["eye_mid"]; top=lm["top"]; jawz=lm["jaw"].z
    hc=Vector((0,em.y,(top+jawz)/2+0.01))
    cam=bpy.context.scene.camera
    loc=Vector((0,em.y-0.62,hc.z+0.00)); tgt=Vector((0,em.y,hc.z-0.03))
    cam.location=loc; cam.rotation_euler=(tgt-loc).normalized().to_track_quat('-Z','Y').to_euler()
    cam.data.lens=60; sc=bpy.context.scene; sc.render.resolution_x,sc.render.resolution_y=420,520
    bpy.context.view_layer.update()
    img=bpy.data.images.load(ref)
    me=h.data
    uv=me.uv_layers.new(name="PhotoUV"); me.uv_layers.active=uv; uv.active_render=True
    ci=cam.matrix_world.inverted(); sw=36.0; sh=36.0*520/420; f=cam.data.lens
    def camv(z):
        c=ci @ Vector((0,em.y,z)); d=-c.z
        return 0.5+0.5*(c.y/d)*(2*f/sh)
    ez=em.z; mz=lm["mouth"].z; cz=lm["jaw"].z
    knots=sorted([(camv(cz),1-840/1280),(camv(mz),1-690/1280),(camv(ez),1-455/1280),
                  (camv(ez+0.05),1-250/1280),(camv(top),1-70/1280)])
    def warp(v):
        if v<=knots[0][0]:
            (a,pa),(b,pb)=knots[0],knots[1]; s=(pb-pa)/(b-a); return pa+s*(v-a)
        if v>=knots[-1][0]:
            (a,pa),(b,pb)=knots[-2],knots[-1]; s=(pb-pa)/(b-a); return pa+s*(v-a)
        for i in range(len(knots)-1):
            a,pa=knots[i]; b,pb=knots[i+1]
            if a<=v<=b:
                t=(v-a)/(b-a); return pa+t*(pb-pa)
        return v
    for loop in me.loops:
        c=ci @ (h.matrix_world @ me.vertices[loop.vertex_index].co)
        d=-c.z
        u=0.5+0.5*(c.x/d)*(2*f/sw); v=0.5+0.5*(c.y/d)*(2*f/sh)
        uv.data[loop.index].uv=(u,warp(v))
    m=bpy.data.materials.new("PhotoFace"); m.use_nodes=True
    nt=m.node_tree; b=nt.nodes.get("Principled BSDF")
    tex=nt.nodes.new("ShaderNodeTexImage"); tex.image=img; tex.extension='EXTEND'
    uvm=nt.nodes.new("ShaderNodeUVMap"); uvm.uv_map="PhotoUV"
    nt.links.new(uvm.outputs["UV"], tex.inputs["Vector"])
    nt.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value=0.6
    me.materials.append(m); slot=len(me.materials)-1
    for p in me.polygons: p.material_index=slot
    for o in bpy.data.objects:
        if o.name.startswith("Human.high-poly"): o.hide_render=True
    sc.render.filepath=os.path.join(OUT,"human_portrait.png"); sc.render.image_settings.file_format='PNG'
    bpy.ops.render.render(write_still=True); log("rendered human_portrait.png (photo projection)")

def main():
    h=build_base(); shape_face(h); bake_shape_keys(h); add_expression_shapes(h)
    lm=landmarks(h); add_eyes(h); apply_skin(h)
    add_eyebrows(h,lm); add_beard(h,lm); add_clothes(h,lm); add_hair(h,lm); add_rig(h)
    render_all(h,lm); export_all(h); export_rigged(h)
    render_photo_portrait(h,lm)
    with open(os.path.join(WORK,"build_config.json"),"w") as f:
        json.dump({"macro":MACRO,"face_targets":FACE_TARGETS,"expressions":EXPRESSIONS},f,indent=2)
    log("BUILD ITERATION COMPLETE"); bh.finish(0)

if __name__=="__main__":
    main()
