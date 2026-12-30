"""Quick look at .npz meshes in Blender (EEVEE): blender -b -P view.py -- out.png a.npz [b.npz ...] [az=30 el=5 h=1.0 d=3.2 size=700x900 wire]
npz: v (n,3) y up, f (m,3 or 4, -1 pads), optional uv (n,2), color (3,), tex (path), rough."""
import bpy, sys, numpy as np, math
from mathutils import Vector
args = sys.argv[sys.argv.index('--') + 1:]; out = args[0]
files = [a for a in args[1:] if a.endswith('.npz')]; opt = dict(a.split('=') if '=' in a else (a, 1) for a in args[1:] if not a.endswith('.npz'))
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
def look(v): return np.stack([v[:, 0], -v[:, 2], v[:, 1]], 1)
offset = 0
for i, f in enumerate(files):
    if f.startswith('+'): f = f[1:]; offset += float(opt.get('gap', .8))
    z = np.load(f, allow_pickle=True); v = look(z['v']); v[:, 0] += offset
    m = bpy.data.meshes.new(f); m.from_pydata(v.tolist(), [], [[int(x) for x in q if x >= 0] for q in z['f']]); m.update(); m.shade_smooth()
    if 'wire' not in opt and 'n' in z: m.normals_split_custom_set_from_vertices(look(z['n']).tolist())
    o = bpy.data.objects.new(f, m); sc.collection.objects.link(o)
    mat = bpy.data.materials.new(f); mat.use_nodes = True; b = mat.node_tree.nodes['Principled BSDF']
    c = z['color'] if 'color' in z else (.7, .55, .45); b.inputs['Base Color'].default_value = (*[float(x) for x in c], 1); b.inputs['Roughness'].default_value = float(z['rough']) if 'rough' in z else .7
    if 'uv' in z:
        l = m.uv_layers.new(); idx = np.empty(len(m.loops), int); m.loops.foreach_get('vertex_index', idx); l.data.foreach_set('uv', z['uv'][idx].astype('f').ravel())
        if 'tex' in z:
            t = mat.node_tree.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(str(z['tex'])); mat.node_tree.links.new(t.outputs[0], b.inputs['Base Color'])
            if 'alpha' in z: mat.node_tree.links.new(t.outputs[1], b.inputs['Alpha']); mat.surface_render_method = 'DITHERED'
        if 'normal' in z:
            t = mat.node_tree.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(str(z['normal'])); t.image.colorspace_settings.name = 'Non-Color'
            k = mat.node_tree.nodes.new('ShaderNodeNormalMap'); mat.node_tree.links.new(t.outputs[0], k.inputs[1]); mat.node_tree.links.new(k.outputs[0], b.inputs['Normal'])
    m.materials.append(mat)
    if 'wire' in opt: w = o.modifiers.new('w', 'WIREFRAME'); w.thickness = .0015; w.use_replace = False
az, el, d, h = [float(opt.get(k, x)) for k, x in (('az', 25), ('el', 4), ('d', 3.4), ('h', .9))]
cam = bpy.data.cameras.new('c'); cam.lens = float(opt.get('lens', 50)); co = bpy.data.objects.new('c', cam); sc.collection.objects.link(co); sc.camera = co
a, e = math.radians(az), math.radians(el); t = Vector((offset / 2 + float(opt.get('x', 0)), -float(opt.get('z', 0)), h)); co.location = t + Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))) * d
co.rotation_euler = (t - co.location).to_track_quat('-Z', 'Y').to_euler()
for loc, p, s in (((2.5, -3, 4), 220, 1.2), ((-3, -2, 2), 60, 3), ((0, 3, 3), 120, 2)):
    l = bpy.data.lights.new('l', 'AREA'); l.energy = p; l.size = s; lo = bpy.data.objects.new('l', l); lo.location = loc; lo.rotation_euler = (Vector((0, 0, 1)) - lo.location).to_track_quat('-Z', 'Y').to_euler(); sc.collection.objects.link(lo)
wd = bpy.data.worlds.new('w'); wd.use_nodes = True; wd.node_tree.nodes['Background'].inputs[0].default_value = (.55, .62, .7, 1); wd.node_tree.nodes['Background'].inputs[1].default_value = .55; sc.world = wd
sc.render.engine = 'BLENDER_EEVEE_NEXT'; sc.eevee.taa_render_samples = 24; sc.view_settings.view_transform = 'AgX'
w, hh = map(int, opt.get('size', '700x900').split('x')); sc.render.resolution_x, sc.render.resolution_y = w, hh; sc.render.filepath = out; sc.render.image_settings.file_format = 'PNG'
bpy.ops.render.render(write_still=True)
