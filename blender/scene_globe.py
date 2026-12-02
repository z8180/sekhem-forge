# Cinematic wireframe globe, procedural, Cycles CPU. Args: width height samples frame_start frame_end outdir
import bpy, sys, math, os, random

argv = sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
W   = int(argv[0]) if len(argv) > 0 else 960
H   = int(argv[1]) if len(argv) > 1 else 540
SMP = int(argv[2]) if len(argv) > 2 else 48
FS  = int(argv[3]) if len(argv) > 3 else 1
FE  = int(argv[4]) if len(argv) > 4 else 24
OUT = argv[5] if len(argv) > 5 else "frames_globe"
os.makedirs(OUT, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = 'CYCLES'
sc.cycles.samples = SMP
sc.cycles.use_denoising = True
sc.render.resolution_x, sc.render.resolution_y, sc.render.fps = W, H, 24
sc.frame_start, sc.frame_end = FS, FE
sc.render.image_settings.file_format = 'PNG'
sc.render.filepath = os.path.join(OUT, "g_")

w = bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
bg = w.node_tree.nodes["Background"]
bg.inputs[0].default_value = (0.002, 0.003, 0.008, 1.0)

def mat(name, color, emit=None, estr=0.0, metallic=0.0, rough=0.4):
    m = bpy.data.materials.new(name); m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Metallic"].default_value = metallic
    p.inputs["Roughness"].default_value = rough
    if emit:
        p.inputs["Emission Color"].default_value = (*emit, 1)
        p.inputs["Emission Strength"].default_value = estr
    return m

# Core sphere (dark, slightly metallic)
bpy.ops.mesh.primitive_uv_sphere_add(radius=2.0, segments=48, ring_count=24, location=(0,0,0))
core = bpy.context.object
core.data.materials.append(mat("core", (0.01,0.02,0.05), metallic=0.6, rough=0.35))
bpy.ops.object.shade_smooth()

# Glowing wireframe copy (slightly larger)
bpy.ops.mesh.primitive_uv_sphere_add(radius=2.02, segments=32, ring_count=16, location=(0,0,0))
wire = bpy.context.object
wm = mat("wire", (0.1,0.4,1.0), emit=(0.15,0.5,1.0), estr=8.0)
wm.surface_render_method = 'DITHERED'
wire.data.materials.append(wm)
mod = wire.modifiers.new("w", 'WIREFRAME'); mod.thickness = 0.012

# Gold ring (orbit accent)
bpy.ops.mesh.primitive_torus_add(major_radius=2.9, minor_radius=0.02, major_segments=64, location=(0,0,0))
ring = bpy.context.object
ring.rotation_euler = (math.radians(70), 0, math.radians(20))
ring.data.materials.append(mat("ring", (0.83,0.55,0.18), emit=(0.83,0.55,0.18), estr=4.0, metallic=1.0))

# Particle stars
random.seed(7)
mesh = bpy.data.meshes.new("stars")
verts = []
for i in range(400):
    r = random.uniform(25, 60)
    th = random.uniform(0, math.pi); ph = random.uniform(0, 2*math.pi)
    verts.append((r*math.sin(th)*math.cos(ph), r*math.sin(th)*math.sin(ph), r*math.cos(th)))
mesh.from_pydata(verts, [], []); mesh.update()
stars = bpy.data.objects.new("stars", mesh); sc.collection.objects.link(stars)

def area(name, loc, energy, color, size):
    d = bpy.data.lights.new(name, 'AREA'); d.energy=energy; d.color=color; d.shape='DISK'; d.size=size
    o = bpy.data.objects.new(name, d); o.location=loc; sc.collection.objects.link(o)
area("key", (5, -4, 6), 800, (1.0, 0.65, 0.35), 4.0)
area("rim", (-5, 3, 4), 1000, (0.25, 0.5, 1.0), 3.0)

camd = bpy.data.cameras.new("cam"); cam = bpy.data.objects.new("cam", camd)
sc.collection.objects.link(cam); sc.camera = cam
camd.lens = 40
camd.dof.use_dof = True; camd.dof.focus_object = core; camd.dof.aperture_fstop = 4.0
tgt = bpy.data.objects.new("target", None); sc.collection.objects.link(tgt)
con = cam.constraints.new('TRACK_TO'); con.target = tgt
con.track_axis = 'TRACK_NEGATIVE_Z'; con.up_axis = 'UP_Y'

total = FE - FS + 1
for f in range(FS, FE+1):
    u = (f - FS) / max(1, total-1)
    ang = math.radians(-30 + 60*u)
    d = 8.5 - 1.5*u
    cam.location = (d*math.sin(ang), -d*math.cos(ang), 2.5 - 1.5*u)
    cam.keyframe_insert("location", frame=f)
    wire.rotation_euler = (0, 0, math.radians(45*u))
    wire.keyframe_insert("rotation_euler", frame=f)
    core.rotation_euler = (0, 0, math.radians(30*u))
    core.keyframe_insert("rotation_euler", frame=f)

sc.view_settings.look = 'AgX - Medium High Contrast'
bpy.ops.render.render(animation=True)
print("RENDER DONE")
