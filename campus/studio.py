"""Run inside a fresh Blender 4.5 session. Set CAMPUS_RENDER=1 for stills."""
import bpy, os, json, math
from pathlib import Path
from mathutils import Vector
root=Path(__file__).resolve().parent
site=json.loads((root/'site.json').read_text(encoding='utf8'))
scene=bpy.context.scene
if set(o.name for o in scene.objects)-{'Camera','Light','Cube'}:
    raise RuntimeError('Use a fresh Blender scene')
for obj in list(scene.objects):bpy.data.objects.remove(obj,do_unlink=True)
scene.name='MIT Manipal | Campus exterior study'
scene.unit_settings.system='METRIC'
scene['source']=site['credit']
scene['elevations']='Estimated, relative to Student Plaza'
bpy.ops.import_scene.gltf(filepath=str(root/'exteriors.glb'),merge_vertices=False)
def collection(name):
    group=bpy.data.collections.new(name)
    scene.collection.children.link(group)
    return group
def move(obj,group):
    for c in list(obj.users_collection):c.objects.unlink(obj)
    group.objects.link(obj)
groups={k:collection(k) for k in ['Academic','Residential','Support','Site','Student Plaza reference','Cameras']}
for b in json.loads((root/'envelopes.json').read_text(encoding='utf8')):
    o=bpy.data.objects[b['name']]
    o['source_id']=b['id']
    for k in ['metres','base','floors','levelsSource']:o[k]=b[k]
    move(o,groups['Residential' if b['style'] in ['gold','clay','tower'] else 'Academic' if b['name'].startswith(('AB','Central','NLH','Chemical','KEF')) else 'Support'])
for name in ['Contour and roads','Hostel drive kerbs','Basketball Courts',"Student's Sports Park"]:
    move(bpy.data.objects[name],groups['Site'])
bpy.ops.object.select_all(action='DESELECT')
for o in scene.objects:o.select_set(True)
bpy.context.view_layer.objects.active=bpy.data.objects['AB1']
bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY',center='BOUNDS')
bpy.ops.object.select_all(action='DESELECT')
# Link the current playable plaza only for context, never bake it into a tile.
bpy.ops.import_scene.gltf(filepath=str(root.parent/'public/models/mit-student-plaza.glb'))
for obj in list(bpy.context.selected_objects):
    move(obj,groups['Student Plaza reference'])
    if not obj.parent:obj.rotation_euler.z=math.radians(-117)
scene.world.use_nodes=True
scene.world.node_tree.nodes.get('Background').inputs[0].default_value=(.57,.7,.88,1)
scene.world.node_tree.nodes.get('Background').inputs[1].default_value=.65
bpy.ops.object.light_add(type='SUN',rotation=(.48,-.62,-.3))
sun=bpy.context.object
sun.data.energy=3.2
sun.data.angle=.12
sun.data.color=(1,.91,.78)
move(sun,groups['Cameras'])
scene.render.engine='CYCLES'
scene.cycles.samples=4
scene.cycles.max_bounces=2
scene.cycles.use_denoising=True
scene.render.resolution_percentage=100
scene.render.film_transparent=False
scene.view_settings.view_transform='AgX'
scene.view_settings.look='AgX - Medium High Contrast'
def camera(name,xyz,focus,width):
    bpy.ops.object.camera_add(location=xyz)
    o=bpy.context.object;o.name="View "+name
    o.rotation_euler=(Vector(focus)-o.location).to_track_quat('-Z','Y').to_euler()
    o.data.type='ORTHO';o.data.ortho_scale=width;o.data.clip_end=5000
    move(o,groups['Cameras'])
    return o
views=[
    camera('AB1',(-140,765,149),(-38,596,16),194),
    camera('Academic district',(-391,348,395),(4,542,5),440),
    camera('Hostel ridge',(112,-505,166),(322,-186,-15),355),
    camera('Student Plaza aerial',(-254,-100,211),(26,8,3),245),
    camera('Campus',(-534,-941,1590),(97,0,0),1800)]
def closeup(label,eye,aim,lens):
    o=camera(label,eye,aim,80)
    o.data.type='PERSP'
    o.data.lens=lens
    return o
scene.camera=views[-1]
views.extend([
  closeup('Main building',(-87,686,13),(-62,641,14),37),
  closeup('Food Court 1',(26,-20,5),(65,16,4),24),
  closeup('AB5',(-32.3,650.9,6.5),(.96,674.65,10),36),
  closeup('IC',(-46,477.7,12),(-63,452,19),19),
  closeup('Block 14',(187,-248,1),(230,-230,12),26),
])
scene.render.resolution_x=1400;scene.render.resolution_y=1700
for area in bpy.context.screen.areas:
    if area.type=='VIEW_3D':
        space=area.spaces.active
        space.clip_end=5000
        space.overlay.show_overlays=False
        space.region_3d.view_distance=230
        space.region_3d.view_location=(-30,591,16)
        space.region_3d.view_rotation=views[0].rotation_euler.to_quaternion()
        space.shading.type='SOLID'
        space.shading.color_type='TEXTURE'
        space.shading.show_cavity=True
        space.shading.show_shadows=True
bpy.ops.object.select_all(action='DESELECT')
bpy.ops.file.pack_all()
bpy.context.preferences.filepaths.save_version=0 if bpy.app.background else bpy.context.preferences.filepaths.save_version
bpy.ops.wm.save_as_mainfile(filepath=str(root/'MIT-Manipal-Exteriors.blend'),compress=True)
if os.getenv('CAMPUS_RENDER'):
    for i,cam in enumerate(views):
        if os.getenv('VIEWS') and str(i) not in os.getenv('VIEWS').split(','):continue
        scene.camera=cam
        scene.render.resolution_x=1400 if i==4 else 1152
        scene.render.resolution_y=1700 if i==4 else 768
        sun.rotation_euler=(.54,.61,1.85) if i in (5,8) else (.48,-.62,-.3)
        scene.render.filepath=str(root/('view-'+str(i)+'.png'))
        bpy.ops.render.render(write_still=True)
