# Mission scene: two original stylized figures, moonlit mountain fog.
# Args: width height samples frame_start frame_end outdir
import bpy, sys, math, os, random

argv = sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
W   = int(argv[0]) if len(argv) > 0 else 540
H   = int(argv[1]) if len(argv) > 1 else 960
SMP = int(argv[2]) if len(argv) > 2 else 32
FS  = int(argv[3]) if len(argv) > 3 else 1
FE  = int(argv[4]) if len(argv) > 4 else 72
OUT = argv[5] if len(argv) > 5 else "frames_mission"
os.makedirs(OUT, exist_ok=True)
random.seed(42)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = 'CYCLES'
sc.cycles.samples = SMP
sc.cycles.use_denoising = True
sc.render.resolution_x, sc.render.resolution_y, sc.render.fps = W, H, 24
sc.frame_start, sc.frame_end = FS, FE
sc.render.image_settings.file_format = 'PNG'
sc.render.filepath = os.path.join(OUT, "m_")

# night sky world
w = bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
bg = w.node_tree.nodes["Background"]
bg.inputs[0].default_value = (0.008, 0.012, 0.03, 1.0)
bg.inputs[1].default_value = 1.0

def mat(name, color, emit=None, estr=0.0, metallic=0.0, rough=0.6):
    m = bpy.data.materials.new(name); m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Metallic"].default_value = metallic
    p.inputs["Roughness"].default_value = rough
    if emit:
        p.inputs["Emission Color"].default_value = (*emit, 1)
        p.inputs["Emission Strength"].default_value = estr
    return m

JACKET = mat("jacket", (0.025, 0.03, 0.045), rough=0.75)
PANTS  = mat("pants", (0.02, 0.022, 0.03), rough=0.8)
SKIN   = mat("skin", (0.55, 0.42, 0.34), rough=0.55)
MASK   = mat("mask", (0.015, 0.015, 0.02), rough=0.5)
HAT    = mat("hat", (0.02, 0.022, 0.03), rough=0.85)
HAIR   = mat("hair", (0.03, 0.025, 0.02), rough=0.9)
ROCK   = mat("rock", (0.05, 0.055, 0.075), rough=0.95)
MOUNT  = mat("mount", (0.03, 0.04, 0.07), rough=1.0)
MOONM  = mat("moon", (0.9, 0.93, 1.0), emit=(0.85, 0.9, 1.0), estr=14.0)

def smooth(o):
    if o.type == 'MESH':
        for f in o.data.polygons: f.use_smooth = True
    return o

def bevel(o, wdt=0.04):
    m = o.modifiers.new("b", 'BEVEL'); m.width = wdt; m.segments = 3
    return o

def cube(loc, scale, material, parent=None, bev=0.04, name=""):
    bpy.ops.mesh.primitive_cube_add(location=loc)
    o = bpy.context.object; o.name = name; o.scale = scale
    bpy.ops.object.transform_apply(scale=True)
    if bev: bevel(o, bev)
    o.data.materials.append(material)
    if parent:
        mw = o.matrix_world.copy(); o.parent = parent; o.matrix_world = mw
    return o

def sph(loc, scale, material, parent=None, name=""):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1, segments=24, ring_count=16, location=loc)
    o = bpy.context.object; o.name = name; o.scale = scale
    bpy.ops.object.transform_apply(scale=True)
    smooth(o); o.data.materials.append(material)
    if parent:
        mw = o.matrix_world.copy(); o.parent = parent; o.matrix_world = mw
    return o

def cyl(loc, radius, depth, material, parent=None, name=""):
    bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=depth, location=loc)
    o = bpy.context.object; o.name = name
    smooth(o); o.data.materials.append(material)
    if parent:
        mw = o.matrix_world.copy(); o.parent = parent; o.matrix_world = mw
    return o

def empty(name, loc):
    o = bpy.data.objects.new(name, None); o.location = loc
    sc.collection.objects.link(o); return o

def link(o, parent):
    mw = o.matrix_world.copy(); o.parent = parent; o.matrix_world = mw

# ---- figure builder (original stylized humanoid) ----
def build_figure(facing, masked=False, bucket_hat=False):
    # build at origin, move root afterwards
    root = empty("fig", (0, 0, 0))
    for dx in (-0.16, 0.16):
        cube((dx, 0, 0.55), (0.13, 0.14, 0.55), PANTS, root, 0.05)
        cube((dx, -0.05, 0.06), (0.14, 0.24, 0.06), PANTS, root, 0.02)
    cube((0, 0, 1.35), (0.34, 0.22, 0.5), JACKET, root, 0.1)
    cube((0, 0, 1.78), (0.28, 0.2, 0.09), JACKET, root, 0.03)
    armL = empty("armL", (-0.42, 0, 1.68)); link(armL, root)
    armR = empty("armR", (0.42, 0, 1.68)); link(armR, root)
    for piv, wx in ((armL, -0.42), (armR, 0.42)):
        cyl((wx, 0, 1.3), 0.09, 0.7, JACKET, piv)
        sph((wx, 0, 0.92), (0.08, 0.08, 0.1), SKIN, piv)
    hp = empty("head", (0, 0, 2.05)); link(hp, root)
    sph((0, 0, 2.12), (0.21, 0.2, 0.23), SKIN if not masked else MASK, hp)
    if masked:
        cube((0, -0.17, 2.08), (0.17, 0.06, 0.18), MASK, hp, 0.05)
    else:
        sph((0, 0.02, 2.24), (0.22, 0.2, 0.14), HAIR, hp)
        EYE = mat("eye_"+str(facing), (0.02,0.02,0.025), rough=0.3)
        sph((-0.075, -0.17, 2.13), (0.032, 0.02, 0.045), EYE, hp)
        sph((0.075, -0.17, 2.13), (0.032, 0.02, 0.045), EYE, hp)
        cube((0, -0.19, 2.05), (0.03, 0.035, 0.05), SKIN, hp, 0.01)
    if bucket_hat:
        cyl((0, 0, 2.32), 0.24, 0.16, HAT, hp)
        bpy.ops.mesh.primitive_cone_add(radius1=0.34, radius2=0.25, depth=0.08, location=(0, 0, 2.26))
        brim = bpy.context.object; smooth(brim); brim.data.materials.append(HAT)
        link(brim, hp)
    root.rotation_euler = (0, 0, facing)
    return root, hp, armL, armR

figA, headA, armLA, armRA = build_figure(math.radians(-18), masked=True, bucket_hat=True)
figA.location = (0.85, 0.2, 0)
figB, headB, armLB, armRB = build_figure(math.radians(22), masked=False)
figB.location = (-0.9, -0.1, 0)

# phone in A's right hand (will raise to ear)
bpy.context.view_layer.update()
hp_w = armRA.matrix_world.translation
phone = cube((hp_w.x, hp_w.y, hp_w.z - 0.76), (0.045, 0.02, 0.09), mat("phone",(0.01,0.01,0.015),rough=0.3), armRA, 0.01)

# ---- set ----
# rocky ground with noise bump
bpy.ops.mesh.primitive_plane_add(size=120, location=(0,0,0))
g = bpy.context.object
gm = mat("ground", (0.04, 0.045, 0.06), rough=0.95)
gm.use_nodes = True
gnt = gm.node_tree; gp = gnt.nodes["Principled BSDF"]
noise = gnt.nodes.new("ShaderNodeTexNoise"); noise.inputs["Scale"].default_value = 2.2
noise.inputs["Detail"].default_value = 5.0; noise.inputs["Roughness"].default_value = 0.8
bump = gnt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.5
bump.inputs["Distance"].default_value = 0.4
gnt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
gnt.links.new(bump.outputs["Normal"], gp.inputs["Normal"])
g.data.materials.append(gm)

# mountain silhouettes
for i, (mx_, my_, ms, mh) in enumerate([(-22, 34, 16, 9), (5, 40, 20, 12), (24, 32, 14, 8), (-6, 48, 26, 14)]):
    bpy.ops.mesh.primitive_cone_add(radius1=ms, radius2=0.5, depth=mh, location=(mx_, my_, mh/2 - 0.5))
    mo = bpy.context.object; mo.data.materials.append(MOUNT)

# moon
bpy.ops.mesh.primitive_uv_sphere_add(radius=3.0, segments=32, ring_count=24, location=(10, 30, 9))
moon = bpy.context.object; moon.data.materials.append(MOONM); smooth(moon)

# moon light (cool key) + faint warm counter + soft fill
def area(name, loc, energy, color, size, rot):
    d = bpy.data.lights.new(name,'AREA'); d.energy=energy; d.color=color; d.shape='DISK'; d.size=size
    o = bpy.data.objects.new(name, d); o.location=loc; o.rotation_euler=rot
    sc.collection.objects.link(o)
area("moonkey", (6, 8, 9), 1200, (0.55, 0.65, 1.0), 5.0, (math.radians(35), 0, math.radians(30)))
area("fill", (-5, -4, 4), 250, (0.4, 0.5, 0.9), 4.0, (math.radians(60), 0, math.radians(-140)))
area("warm", (3, -2, 2), 120, (1.0, 0.65, 0.35), 2.0, (math.radians(70), 0, math.radians(120)))

# fog volume
bpy.ops.mesh.primitive_cube_add(size=2, location=(0, 8, 5))
fogc = bpy.context.object; fogc.scale = (40, 40, 7)
bpy.ops.object.transform_apply(scale=True)
fm = bpy.data.materials.new("fog"); fm.use_nodes = True
fnt = fm.node_tree
for n in list(fnt.nodes): fnt.nodes.remove(n)
outn = fnt.nodes.new("ShaderNodeOutputMaterial")
vol = fnt.nodes.new("ShaderNodeVolumePrincipled")
vol.inputs["Density"].default_value = 0.008
vol.inputs["Color"].default_value = (0.35, 0.45, 0.65, 1)
fnt.links.new(vol.outputs["Volume"], outn.inputs["Volume"])
fogc.data.materials.append(fm); fogc.display_type = 'WIRE'

# camera: portrait, low angle, slow push-in + slight arc
camd = bpy.data.cameras.new("cam"); cam = bpy.data.objects.new("cam", camd)
sc.collection.objects.link(cam); sc.camera = cam
camd.lens = 42
camd.dof.use_dof = True; camd.dof.focus_object = headA; camd.dof.aperture_fstop = 2.8
tgt = bpy.data.objects.new("target", None); tgt.location = (0.1, 0, 1.55)
sc.collection.objects.link(tgt)
con = cam.constraints.new('TRACK_TO'); con.target = tgt
con.track_axis = 'TRACK_NEGATIVE_Z'; con.up_axis = 'UP_Y'

total = FE - FS + 1
for f in range(FS, FE+1):
    u = (f-FS)/max(1, total-1)
    t = (f-FS)/24.0
    # A raises phone to ear over first 40%
    raise_u = min(1.0, u/0.4)
    armRA.rotation_euler = (math.radians(-118)*raise_u, 0, math.radians(38)*raise_u)
    phone.rotation_euler = (0, 0, 0)
    # B turns head toward A over 20%-60%
    turn_u = min(1.0, max(0.0, (u-0.2)/0.4))
    headB.rotation_euler = (0, 0, math.radians(20)*turn_u)
    # subtle idle sway
    figA.location.z = 0.01*math.sin(t*2*math.pi*0.4)
    figB.location.z = 0.012*math.sin(t*2*math.pi*0.4 + 1.5)
    for o in (armRA, headB, figA, figB):
        o.keyframe_insert("location", frame=f)
        o.keyframe_insert("rotation_euler", frame=f)
    cam.location = (1.7 - 0.6*u, -4.6 + 0.8*u, 1.45 + 0.15*u)
    cam.keyframe_insert("location", frame=f)

sc.view_settings.look = 'AgX - Medium High Contrast'
ro = os.environ.get("RENDER_ONLY")
if ro:
    sc.frame_set(int(ro))
    sc.render.filepath = os.path.join(OUT, "m_only.png")
    bpy.ops.render.render(write_still=True)
else:
    bpy.ops.render.render(animation=True)
print("MISSION DONE")
