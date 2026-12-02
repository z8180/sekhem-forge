# Original stylized character "Kian" - procedural, reusable. Cycles CPU.
# Args: width height samples frame_start frame_end outdir [mouth.json]
import bpy, sys, math, os, json

argv = sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
W   = int(argv[0]) if len(argv) > 0 else 960
H   = int(argv[1]) if len(argv) > 1 else 540
SMP = int(argv[2]) if len(argv) > 2 else 32
FS  = int(argv[3]) if len(argv) > 3 else 1
FE  = int(argv[4]) if len(argv) > 4 else 48
OUT = argv[5] if len(argv) > 5 else "frames_char"
MOUTH = argv[6] if len(argv) > 6 else ""
os.makedirs(OUT, exist_ok=True)

mouth_env = {}
if MOUTH and os.path.exists(MOUTH):
    mouth_env = {int(k): v for k, v in json.load(open(MOUTH)).items()}

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = 'CYCLES'
sc.cycles.samples = SMP
sc.cycles.use_denoising = True
sc.render.resolution_x, sc.render.resolution_y, sc.render.fps = W, H, 24
sc.frame_start, sc.frame_end = FS, FE
sc.render.image_settings.file_format = 'PNG'
sc.render.filepath = os.path.join(OUT, "c_")

w = bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
bg = w.node_tree.nodes["Background"]
bg.inputs[0].default_value = (0.003, 0.005, 0.01, 1.0)

def mat(name, color, emit=None, estr=0.0, metallic=0.0, rough=0.5):
    m = bpy.data.materials.new(name); m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Metallic"].default_value = metallic
    p.inputs["Roughness"].default_value = rough
    if emit:
        p.inputs["Emission Color"].default_value = (*emit, 1)
        p.inputs["Emission Strength"].default_value = estr
    return m

TEAL = mat("teal", (0.05, 0.35, 0.42), metallic=0.7, rough=0.3)
GOLD = mat("gold", (0.83, 0.55, 0.18), metallic=1.0, rough=0.25)
DARK = mat("dark", (0.02, 0.02, 0.03), rough=0.4)
EYEW = mat("eyew", (0.9, 0.95, 1.0), emit=(0.8, 0.9, 1.0), estr=2.0)
PUPIL = mat("pupil", (0.01, 0.01, 0.02), rough=0.1)
MOUTHM = mat("mouth", (0.35, 0.06, 0.1), rough=0.6)
GLOW = mat("glow", (0.83, 0.55, 0.18), emit=(0.83, 0.55, 0.18), estr=5.0)

def smooth(o):
    if o.type == 'MESH':
        for f in o.data.polygons: f.use_smooth = True
    return o

def bevel(o, wdt=0.06):
    m = o.modifiers.new("b", 'BEVEL'); m.width = wdt; m.segments = 3
    return o

parts = {}
def add(name, prim, loc, scale, material, parent=None):
    o = getattr(bpy.ops.mesh, prim)[0] if False else None
    return None

def cube(name, loc, scale, material, parent=None, bev=0.05):
    bpy.ops.mesh.primitive_cube_add(location=loc)
    o = bpy.context.object; o.name = name; o.scale = scale
    bpy.ops.object.transform_apply(scale=True)
    if bev: bevel(o, bev)
    o.data.materials.append(material)
    if parent:
        mw = o.matrix_world.copy(); o.parent = parent; o.matrix_world = mw
    parts[name] = o; return o

def sph(name, loc, scale, material, parent=None):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1, segments=24, ring_count=16, location=loc)
    o = bpy.context.object; o.name = name; o.scale = scale
    bpy.ops.object.transform_apply(scale=True)
    smooth(o); o.data.materials.append(material)
    if parent:
        mw = o.matrix_world.copy(); o.parent = parent; o.matrix_world = mw
    parts[name] = o; return o

def empty(name, loc):
    o = bpy.data.objects.new(name, None); o.location = loc
    sc.collection.objects.link(o); parts[name] = o; return o

# Root (whole character moves/bobs with this)
root = empty("root", (0, 0, 0))

# Body: torso + pelvis
torso = cube("torso", (0, 0, 1.45), (0.42, 0.28, 0.5), TEAL, root, 0.12)
chest = cube("chestplate", (0, -0.29, 1.55), (0.3, 0.02, 0.25), GOLD, torso, 0.02)
pelvis = cube("pelvis", (0, 0, 0.92), (0.34, 0.24, 0.18), DARK, root, 0.06)

# Head group on a pivot for nods
hpiv = empty("head_pivot", (0, 0, 2.15)); hpiv.parent = root
head = sph("head", (0, 0, 2.5), (0.5, 0.46, 0.48), TEAL, hpiv)
visor = cube("visor", (0, -0.4, 2.5), (0.34, 0.08, 0.14), DARK, hpiv, 0.04)

eyeL = sph("eyeL", (-0.18, -0.47, 2.52), (0.11, 0.05, 0.11), EYEW, hpiv)
eyeR = sph("eyeR", (0.18, -0.47, 2.52), (0.11, 0.05, 0.11), EYEW, hpiv)
pupL = sph("pupL", (-0.18, -0.55, 2.52), (0.065, 0.02, 0.065), PUPIL, hpiv)
pupR = sph("pupR", (0.18, -0.55, 2.52), (0.065, 0.02, 0.065), PUPIL, hpiv)
browL = cube("browL", (-0.18, -0.47, 2.72), (0.12, 0.03, 0.03), GOLD, hpiv, 0.01)
browR = cube("browR", (0.18, -0.47, 2.72), (0.12, 0.03, 0.03), GOLD, hpiv, 0.01)
mouth = sph("mouth", (0, -0.46, 2.28), (0.16, 0.05, 0.05), MOUTHM, hpiv)

# Antenna
bpy.ops.mesh.primitive_cylinder_add(radius=0.02, depth=0.35, location=(0, 0, 3.15))
ant = bpy.context.object; ant.name = "antenna"; ant.parent = hpiv
ant.data.materials.append(GOLD); parts["antenna"] = ant
sph("antip", (0, 0, 3.35), (0.06, 0.06, 0.06), GLOW, hpiv)

# Arms: pivots at shoulders, capsule below
for side, x in (("L", -0.55), ("R", 0.55)):
    piv = empty("arm_piv" + side, (x, 0, 1.85)); piv.parent = root
    a = sph("arm" + side, (x, 0, 1.45), (0.12, 0.12, 0.42), TEAL, piv)
    h = sph("hand" + side, (x, 0, 1.0), (0.13, 0.13, 0.13), GOLD, piv)
# Legs: pivots at hips
for side, x in (("L", -0.22), ("R", 0.22)):
    piv = empty("leg_piv" + side, (x, 0, 0.78)); piv.parent = root
    l = sph("leg" + side, (x, 0, 0.38), (0.13, 0.13, 0.42), DARK, piv)
    f = cube("foot" + side, (x, -0.08, 0.05), (0.14, 0.22, 0.06), GOLD, piv, 0.02)

# Ground
bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, 0))
bpy.context.object.data.materials.append(DARK)

def area(name, loc, energy, color, size):
    d = bpy.data.lights.new(name, 'AREA'); d.energy=energy; d.color=color; d.shape='DISK'; d.size=size
    o = bpy.data.objects.new(name, d); o.location=loc; sc.collection.objects.link(o)
area("key", (4.5, -4, 6), 700, (1.0, 0.7, 0.4), 4.0)
area("rim", (-5, 2, 4), 900, (0.3, 0.55, 1.0), 3.0)
area("fill", (0, -6, 1), 200, (0.9, 0.9, 1.0), 5.0)

camd = bpy.data.cameras.new("cam"); cam = bpy.data.objects.new("cam", camd)
sc.collection.objects.link(cam); sc.camera = cam
camd.lens = 45
camd.dof.use_dof = True; camd.dof.focus_object = head; camd.dof.aperture_fstop = 3.5
tgt = bpy.data.objects.new("target", None); tgt.location = (0, 0, 1.6)
sc.collection.objects.link(tgt)
con = cam.constraints.new('TRACK_TO'); con.target = tgt
con.track_axis = 'TRACK_NEGATIVE_Z'; con.up_axis = 'UP_Y'

# Expressions: (brow rot z L/R, brow dy, mouth sx, mouth sz, pupil s, head tilt)
EXPR = {
    "neutral": ((0, 0), 0.0, 1.0, 1.0, 1.0, 0.0),
    "happy":   ((math.radians(-14), math.radians(14)), 0.05, 1.5, 0.9, 1.15, math.radians(-4)),
    "angry":   ((math.radians(22), math.radians(-22)), -0.03, 0.9, 0.45, 0.85, math.radians(3)),
}

def apply_expr(e):
    (bl, br), bdy, msx, msz, ps, tilt = EXPR[e]
    browL.rotation_euler = (0, 0, bl); browR.rotation_euler = (0, 0, br)
    browL.location.y = -0.47 + bdy; browR.location.y = -0.47 + bdy
    mouth.scale = (0.16 * msx, 0.05, 0.05 * msz)
    pupL.scale = pupR.scale = (0.065 * ps, 0.02, 0.065 * ps)
    hpiv.rotation_euler = (tilt, 0, 0)

WALK_HZ = 1.6
total = FE - FS + 1
for f in range(FS, FE + 1):
    u = (f - FS) / max(1, total - 1)
    t = (f - FS) / 24.0
    # script: 1-16 walk in (neutral), 17-24 happy, 25-32 angry, 33+ talk (neutral + mouth env)
    if f <= 16:
        e = "neutral"; walking = True
        root.location.y = 6.0 * (1 - (f - FS) / max(1, 15))  # walk toward camera from y=6
    elif f <= 24: e, walking = "happy", False
    elif f <= 32: e, walking = "angry", False
    else: e, walking = "neutral", False
    apply_expr(e)
    if walking:
        sw = math.sin(t * 2 * math.pi * WALK_HZ)
        parts["leg_pivL"].rotation_euler = (math.radians(24) * sw, 0, 0)
        parts["leg_pivR"].rotation_euler = (-math.radians(24) * sw, 0, 0)
        parts["arm_pivL"].rotation_euler = (-math.radians(18) * sw, 0, 0)
        parts["arm_pivR"].rotation_euler = (math.radians(18) * sw, 0, 0)
        root.location.z = 0.04 * abs(math.cos(t * 2 * math.pi * WALK_HZ))
    else:
        for p in ("leg_pivL", "leg_pivR", "arm_pivL", "arm_pivR"):
            parts[p].rotation_euler = (0, 0, 0)
        root.location.z = 0.01 * math.sin(t * 2 * math.pi * 0.5)  # idle breath
    if f >= 33:
        open01 = mouth_env.get(f, 0.5 + 0.5 * math.sin(t * 2 * math.pi * 3))
        base = EXPR["neutral"]
        mouth.scale = (0.16, 0.05, max(0.02, 0.05 * (0.4 + 1.6 * open01)))
        hpiv.rotation_euler = (math.radians(-2) + math.radians(1.5) * math.sin(t * 2.0), 0, 0)
    for o in list(parts.values()):
        if o is not None:
            o.keyframe_insert("location", frame=f)
            o.keyframe_insert("rotation_euler", frame=f)
            if o.type == 'MESH': o.keyframe_insert("scale", frame=f)
    cam.location = (2.5 - 2.0 * u, -7.5, 2.2 - 0.4 * u)
    cam.keyframe_insert("location", frame=f)

sc.view_settings.look = 'AgX - Medium High Contrast'
bpy.ops.render.render(animation=True)
print("RENDER DONE")
