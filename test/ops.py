"""Presses every button and measures the result. blender -b --factory-startup -P ops.py -- file.zip"""
import bpy, sys, math, time, bmesh
from mathutils import Vector
bpy.ops.extensions.package_install_files(filepath=sys.argv[sys.argv.index('--') + 1], repo='user_default', enable_on_install=True, overwrite=True)
import importlib; A = importlib.import_module('bl_ext.user_default.railings_fences'); B, P = A.B, A.P
C = bpy.context; sc = C.scene
for o in list(sc.objects): bpy.data.objects.remove(o)
def clean_up():
    for o in list(sc.objects): bpy.data.objects.remove(o)
    C.view_layer.update()
def world(o): C.view_layer.update(); return [o.matrix_world @ v.co for v in o.data.vertices]
def check(o, closed_ok=True):
    """Every piece is a closed solid with its faces outwards."""
    bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    seen, bad = set(), 0
    for v in bm.verts:
        if v in seen: continue
        st, isl = [v], set()
        while st:
            x = st.pop()
            if x in isl: continue
            isl.add(x); st += [e.other_vert(x) for e in x.link_edges]
        seen |= isl; fs = {f for x in isl for f in x.link_faces}
        vol = sum(f.calc_center_median().dot(f.normal) * f.calc_area() for f in fs) / 3; c = sum((x.co for x in isl), Vector()) / len(isl)
        vol = sum((f.calc_center_median() - c).dot(f.normal) * f.calc_area() for f in fs)
        if vol <= 0: bad += 1
    open_edges = [e for e in bm.edges if len(e.link_faces) == 1]; bm.free()
    assert not bad, ('inside out', bad); assert not open_edges, ('open edges', len(open_edges))
    assert len(o.data.uv_layers) == 1 and len(o.data.materials) == 3
for st in B.STYLES:
    sc.railings_fences.style = st; sc.cursor.location = (0, 0, 0); bpy.ops.railings.straight(); o = C.object; s = o.railings_fences
    w = world(o); z = [v.z for v in w]; x = [v.x for v in w]; h = B.STYLES[st]['height']
    print(st, len(o.data.polygons), 'faces', round(min(z), 3), round(max(z), 3)); check(o); assert abs(min(z)) < 1e-4 and h - .001 <= max(z) <= h + .051, st
    assert abs(min(x) + B.STYLES[st]['post'] / 2) < .01 and abs(max(x) - 4 - B.STYLES[st]['post'] / 2) < .01, (min(x), max(x))
    clean_up()
# Gaps between bars never exceed the setting
sc.railings_fences.style = 'BARS'
for gap in (.05, .09, .1, .11, .3):
    for L in (.3, .77, 1.5, 3.1):
        sc.railings_fences.gap = gap; p = A.new_path(C, [([Vector((0, 0, 0)), Vector((L, 0, 0))], False)]); o = A.make_railing(C, p); s = o.railings_fences
        xs = sorted({round(v.x, 4) for v in world(o) if .3 < v.z < .97 or abs(v.z - .958) < .02}); big = 0
        iv = []; bm = bmesh.new(); bm.from_mesh(o.data)
        posts = P.Line(P.lines_of(p)[0][0], False).posts(s.spacing); bm.free()
        # upright pieces: their x ranges
        ups = {}
        for f in o.data.polygons:
            vs = [o.matrix_world @ o.data.vertices[i].co for i in f.vertices]
            if max(v.z for v in vs) - min(v.z for v in vs) > .5: k = round(sum(v.x for v in vs) / len(vs), 1); iv.append((min(v.x for v in vs), max(v.x for v in vs)))
        iv.sort(); end = iv[0][1]
        for a, b in iv: big = max(big, a - end); end = max(end, b)
        assert big <= gap + 1e-4, (gap, L, big); clean_up()
print('OK gaps')
# Corners, closed loop, curves
sc.railings_fences.style = 'BARS'; sq = [Vector(p) for p in ((0, 0, 0), (4, 0, 0), (4, 3, 0), (0, 3, 0))]
for st in B.STYLES:
    sc.railings_fences.style = st; o = A.make_railing(C, A.new_path(C, [(sq, True)])); check(o); clean_up()
ln = P.Line(sq, True); d = ln.posts(1.5); print('posts on 4 x 3 loop', len(d) - 1); assert len(d) - 1 == 10 and all(any((ln.point(x) - q).length < 1e-4 for x in d) for q in sq)
for kind in ('bezier_circle', 'nurbs_circle', 'nurbs_path', 'bezier_curve'):
    getattr(bpy.ops.curve, 'primitive_' + kind + '_add')(radius=3); c = C.object
    real = c.evaluated_get(C.evaluated_depsgraph_get()).to_mesh(); rv = [v.co.copy() for v in real.vertices]; mine = [c.matrix_world.inverted() @ p for p in P.lines_of(c)[0][0]]
    off = max(min((m - v).length for v in rv) for m in mine); print(kind, len(mine), 'off by', round(off, 3)); assert off < .12
    ends = max(min((m - v).length for m in mine) for v in (rv[0], rv[-1])); assert ends < .1, ends
    bpy.ops.railings.along(); check(C.object); assert C.object.railings_fences.path == c
    c.select_set(True); C.view_layer.objects.active = c
    try: bpy.ops.railings.along(); assert 0
    except RuntimeError: pass
    clean_up()
# Edges of a mesh
bpy.ops.mesh.primitive_cube_add(size=2, location=(0, 0, 1)); cube = C.object; bpy.ops.object.mode_set(mode='EDIT'); bm = bmesh.from_edit_mesh(cube.data)
for e in bm.edges: e.select_set(all(v.co.z > 0 for v in e.verts))
bmesh.update_edit_mesh(cube.data); bpy.ops.railings.along(); o = C.object; w = world(o); assert abs(min(v.z for v in w) - 2) < 1e-4 and o.railings_fences.path.data.splines[0].use_cyclic_u; check(o); clean_up()
assert sorted(len(c) for c, _ in P.chains([(0, 1), (1, 2), (1, 3), (3, 4)])) == [2, 2, 3]
# Slope: height stays the same everywhere
sc.railings_fences.style = 'GLASS'; o = A.make_railing(C, A.new_path(C, [([Vector((0, 0, 0)), Vector((4, 0, 2.4))], False)])); check(o); tops = [v.z - v.x * .6 for v in world(o)]; print('slope top', round(max(tops), 3)); assert .99 < max(tops) < 1.03
clean_up()
# Terrain: every post stands on it
bpy.ops.mesh.primitive_grid_add(x_subdivisions=80, y_subdivisions=80, size=20); g = C.object
for v in g.data.vertices: v.co.z = math.sin(v.co.x * .6) + .4 * math.cos(v.co.y)
sc.railings_fences.style = 'RANCH'; o = A.make_railing(C, A.new_path(C, [([Vector((-8, -5, 5)), Vector((8, -5, 5)), Vector((8, 6, 5))], False)])); o.railings_fences.ground = g; C.view_layer.update(); check(o)
f = B.ground_height(C, g); low = {}
for v in world(o):
    k = (round(v.x), round(v.y)); 
    if v.z < low.get(k, (9e9,))[0]: low[k] = (v.z, f(v))
ln = P.Line([Vector((-8, -5, 5)), Vector((8, -5, 5)), Vector((8, 6, 5))], False).on_ground(2.4, f); err = max(abs(ln.point(d).z - f(ln.point(d))) for d in ln.posts(0)); print('posts to ground', round(err, 4)); assert err < .001
clean_up()
# Live settings, own material stays, following, plain mesh
sc.railings_fences.style = 'BARS'; bpy.ops.railings.straight(); o = C.object; s = o.railings_fences; mine = bpy.data.materials.new('mine'); o.data.materials[1] = mine
s.height = 1.4; assert abs(max(v.z for v in world(o)) - 1.4) < .001; s.style = 'PICKET'; assert abs(s.height - 1.0) < 1e-6 and o.data.materials[1] == mine and o.data.materials[0].name == 'RF White Paint'
s.path.data.splines[0].points[1].co.x = 7; C.view_layer.update(); A._wait.add(s.path.name); A._follow(); assert max(v.x for v in world(o)) > 7
s.path.location.y = 5; C.view_layer.update(); assert s.path.name in A._wait, 'handler'; A._follow(); assert min(v.y for v in world(o)) > 4.8
s.offset = .5; assert max(v.y for v in world(o)) < 4.7; s.offset = 0
bpy.ops.railings.edit_path(); assert C.mode == 'EDIT_CURVE'; bpy.ops.object.mode_set(mode='OBJECT'); C.view_layer.objects.active = o; o.select_set(True)
bpy.ops.railings.plain(); assert s.path is None and not o.lock_location[0]; s.height = 2
clean_up(); t = time.time(); sc.railings_fences.style = 'BARS'; o = A.make_railing(C, A.new_path(C, [([Vector((0, 0, 0)), Vector((100, 0, 0))], False)])); print('100 m', len(o.data.polygons), 'faces', round(time.time() - t, 2), 's')
bpy.ops.wm.save_as_mainfile(filepath=bpy.app.tempdir + 'x.blend'); bpy.ops.wm.open_mainfile(filepath=bpy.app.tempdir + 'x.blend'); o = next(o for o in bpy.data.objects if o.railings_fences.path); o.railings_fences.height = 1.2
bpy.ops.preferences.addon_disable(module='bl_ext.user_default.railings_fences'); print('ALL OK', bpy.app.version_string)
