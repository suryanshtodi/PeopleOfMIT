"""Cloth simulation of the cut garments: blender -b -P drape.py -- name [name ...]. Reads cut/<name>.npz, writes drape/<name>.npz with the settled vertices."""
import bpy, sys, os, numpy as np, time
TMP = os.environ.get('PEOPLE_TMP', 'E:/mitgame/tmp/people'); os.makedirs(TMP + '/drape', exist_ok=True)
def mesh(name, v, f):
    m = bpy.data.meshes.new(name); m.from_pydata(np.stack([v[:, 0], -v[:, 2], v[:, 1]], 1).tolist(), [], f.tolist()); m.update(); o = bpy.data.objects.new(name, m); bpy.context.scene.collection.objects.link(o); return o
for name in sys.argv[sys.argv.index('--') + 1:]:
    t0 = time.time(); bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; z = np.load(f'{TMP}/cut/{name}.npz'); g = lambda k, d: float(z['c_' + k]) if 'c_' + k in z else d
    body = mesh('body', z['body'], z['bodyf'])
    if 'posed_body' in z:                                   # the arms sink while the cloth settles, so sleeves slide down as on a person
        body.shape_key_add(name='Basis'); k = body.shape_key_add(name='down'); q = z['posed_body']; k.data.foreach_set('co', np.stack([q[:, 0], -q[:, 2], q[:, 1]], 1).astype('f').ravel()); k.value = 0; k.keyframe_insert('value', frame=4); k.value = 1; k.keyframe_insert('value', frame=26)
    body.modifiers.new('c', 'COLLISION'); body.collision.thickness_outer = g('gap', .004); body.collision.cloth_friction = g('friction', 6); body.collision.damping = .9
    v, f = z['v'], z['f']; o = mesh('cloth', v, f); n = len(v)
    # pins hold the collar and the waistband, as elastic and buttons do
    if 'pin' in z: pin = z['pin']
    else:
        E = np.sort(np.stack([f, np.roll(f, -1, 1)], 2).reshape(-1, 2), 1); u, c = np.unique(E, axis=0, return_counts=True); rim = np.unique(u[c == 1]); top = v[rim][:, 1].max(); up = rim[v[rim][:, 1] > top - .11]; mid = v[up].mean(0); pin = np.zeros(n)
        d = np.min(np.linalg.norm(v[:, None] - v[up][None, ::3], axis=2), 1); pin = np.clip(1.2 - d / .022, 0, 1) * (d < .03)
    vg = o.vertex_groups.new(name='pin')
    for i in np.nonzero(pin > .01)[0]: vg.add([int(i)], float(pin[i]), 'REPLACE')
    longer = z['stretch'].max() > 0 or g('grow', 0)
    if longer:
        # a longer rest shape: the cloth has more length than room, so it folds
        o.shape_key_add(name='Basis'); k = o.shape_key_add(name='rest'); q = v.copy(); top = v[:, 1].max(); s = z['stretch']; q[:, 1] = v[:, 1] - s; q *= 1 + g('grow', 0); k.data.foreach_set('co', np.stack([q[:, 0], -q[:, 2], q[:, 1]], 1).astype('f').ravel()); k.value = 0
    m = o.modifiers.new('cloth', 'CLOTH'); s = m.settings; s.quality = int(g('quality', 5)); s.mass = g('mass', .25); s.tension_stiffness = s.compression_stiffness = g('stiff', 14); s.shear_stiffness = g('shear', 6); s.bending_stiffness = g('bend', .4); s.bending_model = 'ANGULAR'
    s.tension_damping = s.compression_damping = 6; s.shear_damping = 4; s.bending_damping = .5; s.air_damping = 1.5; s.vertex_group_mass = 'pin'; s.pin_stiffness = 1.
    if longer: s.rest_shape_key = o.data.shape_keys.key_blocks['rest']
    c = m.collision_settings; c.collision_quality = 2; c.distance_min = g('gap', .004); c.use_self_collision = g('self', 0) > 0; c.self_distance_min = .003; c.self_friction = 4
    frames = int(g('frames', 48 if 'posed_body' in z else 34)); m.point_cache.frame_end = frames + 5; sc.frame_end = frames
    for fr in range(1, frames + 1): sc.frame_set(fr)
    e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh(); q = np.empty(n * 3, 'f'); e.vertices.foreach_get('co', q); q = q.reshape(-1, 3); q = np.stack([q[:, 0], q[:, 2], -q[:, 1]], 1)
    np.savez(f'{TMP}/drape/{name}.npz', v=q, f=f, color=z['color']); print('DRAPED', name, f'{time.time()-t0:.0f}s', 'moved', np.linalg.norm(q - v, axis=1).mean().round(4), np.linalg.norm(q - v, axis=1).max().round(3), flush=True)
