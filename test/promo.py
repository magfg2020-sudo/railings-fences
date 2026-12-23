"""Listing pictures. blender -b --factory-startup -P promo.py -- shot outdir"""
import bpy, sys, os, math
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [here, os.path.join(os.path.dirname(here), 'scale-people')]
from mathutils import Vector, noise
import railings_fences as A; A.register()
from scale_people import figure as F
shot, out = sys.argv[sys.argv.index('--') + 1:][:2]
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
C = bpy.context; sc = C.scene; S = sc.railings_fences
def mat(n, c, r=.8):
    m = bpy.data.materials.new(n); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (*c, 1); b.inputs['Roughness'].default_value = r; return m
WALL, DARK, GROUND, GRASS = mat('w', (.80, .79, .76)), mat('d', (.10, .12, .14), .25), mat('g', (.56, .55, .53)), mat('gr', (.20, .27, .08), .95)
OR, GR = (.90, .20, .03, 1), (.05, .07, .09, 1)
def box(x0, x1, y0, y1, z0, z1, m=WALL):
    bpy.ops.mesh.primitive_cube_add(size=1, location=((x0+x1)/2, (y0+y1)/2, (z0+z1)/2)); o = C.object; o.scale = (x1-x0, y1-y0, z1-z0); o.data.materials.append(m); return o
def one(x, y, z=0, yaw=0, **k): return F.add(C, location=(x, y, z), turn=math.radians(yaw), **k)
def rail(style, pts, closed=False, ground=None, **k):
    S.style = style; o = A.make_railing(C, A.new_path(C, [([Vector(p) for p in pts], closed)])); s = o.railings_fences
    for a, v in k.items(): setattr(s, a, v)
    if ground: s.ground = ground
    return o
def cam(loc, at, lens=35, ortho=None):
    c = bpy.data.objects.new('c', bpy.data.cameras.new('c')); sc.collection.objects.link(c); sc.camera = c; c.location = loc
    c.rotation_euler = (Vector(at) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); c.data.lens = lens
    if ortho: c.data.type = 'ORTHO'; c.data.ortho_scale = ortho
def sun(x, z, e):
    l = bpy.data.objects.new('s', bpy.data.lights.new('s', 'SUN')); l.data.energy = e; l.data.angle = .03; l.rotation_euler = (math.radians(x), 0, math.radians(z)); sc.collection.objects.link(l)
def world(c, s):
    sc.world.use_nodes = True; b = sc.world.node_tree.nodes['Background']; b.inputs[0].default_value = (*c, 1); b.inputs[1].default_value = s
sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'; sc.render.resolution_x, sc.render.resolution_y = 1920, 1080; sc.eevee.taa_render_samples = 64
try: sc.eevee.use_raytracing = True
except AttributeError: pass
if shot in ('hero', 'without'):
    box(-60, 60, -40, 60, -.2, 0, GROUND); box(-60, 60, -9.6, -5.2, 0, .06, GRASS)
    for i in range(6): box(-2.5, 2.5, -.35 * (6 - i), .1, 0, .17 * (i + 1))
    box(-9, 9, 0, 10, 0, 1.02); box(-8, 8, 5, 5.15, 1.02, 4.6, DARK)
    for x in (-8, -4.8, -1.6, 1.6, 4.8, 8): box(x - .12, x + .12, 1.0, 1.24, 1.02, 4.6)
    box(-9.4, 9.4, .4, 10, 4.6, 5.0); box(-3, 9, 4, 10, 5.0, 8.2); box(-1.8, 7.8, 3.95, 4.05, 5.1, 7.5, DARK); box(-3.5, 9.4, 3.2, 10, 8.2, 8.5)
    if shot == 'hero':
        rail('BARS', [(-8.92, 5, 1.02), (-8.92, .08, 1.02), (-2.42, .08, 1.02), (-2.42, -2.0, 0)]); rail('BARS', [(8.92, 5, 1.02), (8.92, .08, 1.02), (2.42, .08, 1.02), (2.42, -2.0, 0)])
        rail('GLASS', [(-9.3, 9, 5), (-9.3, .5, 5), (9.3, .5, 5), (9.3, 4, 5)])
        rail('PICKET', [(-16, -5.6, .06), (-2.2, -5.6, .06)]); rail('PICKET', [(2.2, -5.6, .06), (16, -5.6, .06)])
    one(-.7, -4.2, 0, 180, kind='WOMAN', outfit='COAT', headwear='BUN', pose='WALK', color=OR); one(.3, -4.5, 0, 175, kind='CHILD', pose='WALK', color=OR)
    one(-5.2, .8, 1.02, 10, pose='RELAXED', color=OR); one(-6.2, 1.3, 5.0, 10, kind='WOMAN', pose='ARMS_CROSSED', color=OR); one(5.4, 1.0, 1.02, -15, pose='PHONE', color=OR)
    sun(50, 48, 5.2); world((.50, .68, .92), .30); cam((-7.4, -13.5, 2.3), (-.3, 0, 2.75), 28)
elif shot == 'styles':
    box(-60, 60, -20, 40, -.2, 0, mat('p', (.42, .47, .50))); sun(48, -35, 4.6); world((.7, .8, .95), .4)
    for i, st in enumerate(A.B.STYLES):
        x, y = (i % 3) * 5.2, -(i // 3) * 4.6; rail(st, [(x, y, 0), (x + 3.4, y, 0), (x + 3.4, y + 1.6, 0)])
    one(4.45, .5, 0, -15, color=OR); cam((-3, -22, 13), (6.5, -1.7, .45), ortho=16.4)
elif shot == 'terrain':
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=200, y_subdivisions=200, size=90, location=(0, 30, 0)); g = C.object; g.data.materials.append(GRASS)
    for v in g.data.vertices: v.co.z = 4.2 * noise.noise(Vector((v.co.x * .055, v.co.y * .055, 3))) + .5 * noise.noise(Vector((v.co.x * .17, v.co.y * .17, 9)))
    g.data.polygons.foreach_set('use_smooth', [True] * len(g.data.polygons)); C.view_layer.update(); f = A.B.ground_height(C, g)
    pts = [(-9 + 22 * t + 3.5 * math.sin(t * 7), 1 + 46 * t, 0) for t in [i / 40 for i in range(41)]]; rail('RANCH', pts, ground=g, sink=.2)
    one(-4.4, 6.0, f(Vector((-4.4, 6.0, 0))), 60, pose='HANDS_ON_HIPS' if 'HANDS_ON_HIPS' in F.POSES else 'RELAXED', color=OR) if hasattr(F, 'POSES') else one(-4.4, 6, f(Vector((-4.4, 6, 0))), 60, color=OR)
    sun(62, 60, 4.6); world((.50, .68, .92), .45); z = f(Vector((-14, -8, 0))); cam((-15.5, -5, z + 3.2), (-1, 14, z + 1.3), 40)
elif shot == 'icon':
    box(-30, 30, -30, 30, -.2, 0, mat('i', (.93, .90, .84))); S.style = 'BARS'; rail('BARS', [(-.95, 0, 0), (.75, 0, 0), (.75, 1.7, 0)], gap=.2, bar=.035, post=.09, rail_size=.10, spacing=1.7)
    for m in bpy.data.materials:
        if m.name == 'RF Metal': m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = OR; m.node_tree.nodes['Principled BSDF'].inputs['Metallic'].default_value = 0
    sun(48, -35, 4.2); world((.7, .8, .95), .4); cam((-4, -8, 5), (.12, .35, .5), ortho=2.75); sc.render.resolution_x = sc.render.resolution_y = 256
sc.render.filepath = os.path.join(os.path.abspath(out), shot + '.png'); bpy.ops.render.render(write_still=True)
