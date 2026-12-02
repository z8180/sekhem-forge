# Cinematic 3D title scene, headless Cycles CPU. Args after --:
# width height samples frame_start frame_end outdir
import bpy, sys, math, os

argv = sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
W   = int(argv[0]) if len(argv) > 0 else 960
H   = int(argv[1]) if len(argv) > 1 else 540
SMP = int(argv[2]) if len(argv) > 2 else 48
FS  = int(argv[3]) if len(argv) > 3 else 1
FE  = int(argv[4]) if len(argv) > 4 else 24
OUT = argv[5] if len(argv) > 5 else "frames"
os.makedirs(OUT, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = 'CYCLES'
sc.cycles.samples = SMP
sc.cycles.use_denoising = True
sc.render.resolution_x = W
sc.render.resolution_y = H
sc.render.fps = 24
sc.frame_start, sc.frame_end = FS, FE
sc.render.image_settings.file_format = 'PNG'
sc.render.filepath = os.path.join(OUT, "f_")

# World: near-black with a faint cold blue
w = bpy.data.worlds.new("W"); sc.world = w
w.use_nodes = True
nt = w.node_tree
bg = nt.nodes["Background"]
bg.inputs[1].default_value = 0.35
import os as _os
hdri = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "env_1k.hdr")
if _os.path.exists(hdri):
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(hdri)
    bg.inputs[1].default_value = 0.6
    dark = nt.nodes.new("ShaderNodeBackground")
    dark.inputs[0].default_value = (0.004, 0.006, 0.012, 1.0)
    dark.inputs[1].default_value = 1.0
    lp = nt.nodes.new("ShaderNodeLightPath")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs[0], mix.inputs[1])
    nt.links.new(dark.outputs[0], mix.inputs[2])
    nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs[0])
    out = nt.nodes.get("World Output")
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
else:
    bg.inputs[0].default_value = (0.004, 0.006, 0.012, 1.0)

def mat_principled(name, color, metallic=0.0, rough=0.4, emit=None, estr=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*color, 1.0)
    p.inputs["Metallic"].default_value = metallic
    p.inputs["Roughness"].default_value = rough
    if emit:
        p.inputs["Emission Color"].default_value = (*emit, 1.0)
        p.inputs["Emission Strength"].default_value = estr
    return m

gold = mat_principled("gold", (0.83, 0.55, 0.18), metallic=1.0, rough=0.22)
dark = mat_principled("dark", (0.01, 0.012, 0.02), metallic=0.2, rough=0.25)

# 3D title text
bpy.ops.object.text_add(location=(0, 0, 0.35))
t = bpy.context.object
t.data.body = "SEKHEM FORGE"
t.data.align_x = 'CENTER'
t.data.align_y = 'CENTER'
t.data.extrude = 0.12
t.data.bevel_depth = 0.02
t.data.bevel_resolution = 3
t.data.size = 1.15
t.data.materials.append(gold)
t.rotation_euler = (math.radians(90), 0, 0)

# Subtitle strip
bpy.ops.object.text_add(location=(0, -0.15, -0.55))
s = bpy.context.object
s.data.body = "C I N E M A T I C   S U I T E"
s.data.align_x = 'CENTER'
s.data.size = 0.28
s.data.extrude = 0.02
s.data.materials.append(mat_principled("glow", (0.2,0.5,1.0), emit=(0.25,0.55,1.0), estr=4.0))
s.rotation_euler = (math.radians(90), 0, 0)

# Ground plane (subtle reflective)
bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, -1.0))
bpy.context.object.data.materials.append(dark)

# Lights: warm key, cold rim, soft fill
def area(name, loc, energy, color, size):
    d = bpy.data.lights.new(name, 'AREA'); d.energy = energy; d.color = color; d.shape='DISK'; d.size=size
    o = bpy.data.objects.new(name, d); o.location = loc
    sc.collection.objects.link(o)
    return o

area("key", (4.5, -3.0, 6.0), 700, (1.0, 0.62, 0.32), 4.0)
area("rim", (-5.0, 2.5, 4.0), 1100, (0.25, 0.5, 1.0), 3.0)
area("fill", (0, -6.0, 1.0), 250, (0.9, 0.9, 1.0), 5.0)

# Camera with DOF and slow push-in + slight orbit
camd = bpy.data.cameras.new("cam"); cam = bpy.data.objects.new("cam", camd)
sc.collection.objects.link(cam); sc.camera = cam
cam.location = (0, -11.0, 2.2)
tgt = bpy.data.objects.new("target", None)
tgt.location = (0, 0, 0.1)
sc.collection.objects.link(tgt)
con = cam.constraints.new('TRACK_TO')
con.target = tgt
con.track_axis = 'TRACK_NEGATIVE_Z'
con.up_axis = 'UP_Y'
camd.lens = 35
camd.dof.use_dof = True
camd.dof.focus_object = t
camd.dof.aperture_fstop = 3.2

total = FE - FS + 1
for f in range(FS, FE + 1):
    u = (f - FS) / max(1, total - 1)
    # push-in from 9.5 to 7.2 with a gentle arc
    d = 11.0 - 2.5 * u
    ang = math.radians(-4 + 8 * u)
    cam.location = (d * math.sin(ang), -d * math.cos(ang), 2.2 - 0.6 * u)
    cam.keyframe_insert("location", frame=f)
    # text rises subtly
    t.location.z = 0.35 + 0.1 * u
    t.keyframe_insert("location", frame=f)

# Cinematic grade via color management
sc.view_settings.look = 'AgX - Medium High Contrast'

bpy.ops.render.render(animation=True)
print("RENDER DONE")
