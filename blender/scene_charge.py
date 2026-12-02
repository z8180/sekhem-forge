import bpy, sys, math, os, random
argv = sys.argv[sys.argv.index("--")+1:]
lib, hdri, outdir = argv[0], argv[1], argv[2]
W = int(argv[3]) if len(argv)>3 else 960
H = int(argv[4]) if len(argv)>4 else 540
SMP = int(argv[5]) if len(argv)>5 else 32
FS = int(argv[6]) if len(argv)>6 else 1
FE = int(argv[7]) if len(argv)>7 else 120
os.makedirs(outdir, exist_ok=True)

bpy.ops.wm.open_mainfile(filepath=lib)
sc = bpy.data.scenes["Empty"]
bpy.context.window.scene = sc
# clear any scene objects
for o in list(sc.objects): bpy.data.objects.remove(o, do_unlink=True)

random.seed(11)
names = [c.name for c in bpy.data.collections]
pick_keywords = ["container_wall", "Chimney", "Corrugated Wall", "Corrugated Plates", "Silo", "Girder", "Barrel", "Drum"]
def find(kw):
    for n in names:
        if kw.lower() in n.lower(): return n
    return None

placed = []
def inst(coll_name, loc, rot=0.0):
    c = bpy.data.collections.get(coll_name)
    if not c: return None
    e = bpy.data.objects.new("inst_" + coll_name, None)
    e.instance_type = 'COLLECTION'; e.instance_collection = c
    e.location = loc; e.rotation_euler = (0, 0, rot)
    sc.collection.objects.link(e); placed.append(e); return e

# alley runs along Y: wall rows at x=+-4
for y in range(-6, 9, 2):
    inst(find("container_wall_straight") or find("container_wall"), (-4, y, 0), math.radians(90))
    inst(find("Corrugated Wall") or find("Corrugated Plates"), (4, y, 0), math.radians(-90))
inst(find("Chimney Industrial") or find("Chimney"), (-5, 9, 0))
inst(find("Chimney Crooked") or find("Chimney"), (5, 10, 0))
inst(find("Barrel") or find("Drum"), (-2.8, 1.5, 0))
inst(find("Drum") or find("Barrel"), (2.8, 0.5, 0))
inst(find("Barrel") or find("Drum"), (3.0, 2.0, 0))
print("PLACED:", len(placed))

# ground
bpy.ops.mesh.primitive_plane_add(size=80, location=(0,0,0))
gp = bpy.context.object
m = bpy.data.materials.new("g"); m.use_nodes = True
p = m.node_tree.nodes["Principled BSDF"]
p.inputs["Base Color"].default_value = (0.02,0.02,0.022,1)
p.inputs["Roughness"].default_value = 0.85
gp.data.materials.append(m)

# world: HDRI (dark-ish night) for reflections
w = bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
nt = w.node_tree; bg = nt.nodes["Background"]
bg.inputs[1].default_value = 0.5
if os.path.exists(hdri):
    env = nt.nodes.new("ShaderNodeTexEnvironment"); env.image = bpy.data.images.load(hdri)
    nt.links.new(env.outputs["Color"], bg.inputs["Color"])

# fog volume cube
bpy.ops.mesh.primitive_cube_add(size=2, location=(0,0,4))
fogc = bpy.context.object; fogc.scale = (30, 30, 6)
bpy.ops.object.transform_apply(scale=True)
fm = bpy.data.materials.new("fog"); fm.use_nodes = True
fnt = fm.node_tree
for n in list(fnt.nodes): fnt.nodes.remove(n)
outn = fnt.nodes.new("ShaderNodeOutputMaterial")
vol = fnt.nodes.new("ShaderNodeVolumePrincipled")
vol.inputs["Density"].default_value = 0.004
vol.inputs["Color"].default_value = (0.6, 0.65, 0.75, 1)
fnt.links.new(vol.outputs["Volume"], outn.inputs["Volume"])
fogc.data.materials.append(fm)
fogc.display_type = 'WIRE'

# lights
def area(name, loc, energy, color, size):
    d = bpy.data.lights.new(name,'AREA'); d.energy=energy; d.color=color; d.shape='DISK'; d.size=size
    o = bpy.data.objects.new(name, d); o.location=loc; sc.collection.objects.link(o)
    o.rotation_euler=(math.radians(70),0,0)
area("key",(3,-4,7), 1500, (1.0,0.6,0.3), 5.0)
area("rim",(-4,4,6), 1800, (0.3,0.5,1.0), 4.0)

# camera
camd = bpy.data.cameras.new("cam"); cam = bpy.data.objects.new("cam", camd)
sc.collection.objects.link(cam); sc.camera = cam
camd.lens = 28
tgt = bpy.data.objects.new("target", None); tgt.location = (0, 6, 1.4); sc.collection.objects.link(tgt)
con = cam.constraints.new('TRACK_TO'); con.target = tgt
con.track_axis = 'TRACK_NEGATIVE_Z'; con.up_axis = 'UP_Y'
cam.location = (0.5, -5.5, 1.7)


sc.render.engine = 'CYCLES'
sc.cycles.samples = 16
sc.cycles.use_denoising = True
sc.render.resolution_x, sc.render.resolution_y = W, H
sc.cycles.samples = SMP
sc.render.image_settings.file_format='PNG'
sc.render.filepath = os.path.join(outdir, "s_")
sc.frame_start, sc.frame_end = FS, FE
sc.view_settings.look = 'AgX - Medium High Contrast'
# dolly forward through the alley + slight drift
for f in range(FS, FE+1):
    u = (f-FS)/max(1,FE-FS)
    cam.location = (0.5 - 1.0*u, -5.5 + 6.0*u, 1.7 - 0.3*u)
    cam.keyframe_insert("location", frame=f)
    tgt.location = (0, 6, 1.4 - 0.2*u)
bpy.ops.render.render(animation=True)
print("PROBE DONE")
