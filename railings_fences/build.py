# SPDX-License-Identifier: GPL-3.0-or-later
"""Builds the mesh of a railing or a fence from its settings and its path."""
import math
import bpy
from mathutils import Vector
from . import path as P

FRAME, FILL, GLASS = 0, 1, 2
Z = Vector((0, 0, 1))

STYLES = {
    # height, spacing, post, handrail, rail size, round, gap, bar, lines, material
    "BARS": dict(height=1.0, spacing=1.5, post=0.04, rail=True, rail_size=0.042, round=True, gap=0.10, bar=0.014, lines=1, mats=("Metal", "Metal", "Glass")),
    "LINES": dict(height=1.0, spacing=1.5, post=0.042, rail=True, rail_size=0.042, round=True, gap=0.10, bar=0.010, lines=6, mats=("Metal", "Metal", "Glass")),
    "GLASS": dict(height=1.0, spacing=1.4, post=0.04, rail=True, rail_size=0.042, round=True, gap=0.02, bar=0.012, lines=1, mats=("Metal", "Metal", "Glass")),
    "PICKET": dict(height=1.0, spacing=2.0, post=0.09, rail=False, rail_size=0.07, round=False, gap=0.05, bar=0.075, lines=2, mats=("White Paint", "White Paint", "Glass")),
    "RANCH": dict(height=1.3, spacing=2.4, post=0.12, rail=False, rail_size=0.12, round=False, gap=0.10, bar=0.14, lines=3, mats=("Wood", "Wood", "Glass")),
    "BOARDS": dict(height=1.8, spacing=2.0, post=0.10, rail=True, rail_size=0.12, round=False, gap=0.008, bar=0.12, lines=2, mats=("Wood", "Wood", "Glass")),
}


class Pieces:
    def __init__(self, origin):
        self.origin = origin
        self.verts, self.faces, self.mats, self.smooth = [], [], [], []

    def add(self, verts, faces, mat, smooth=False):
        n = len(self.verts)
        self.verts += [v - self.origin for v in verts]
        self.faces += [tuple(i + n for i in f) for f in faces]
        self.mats += [mat] * len(faces)
        self.smooth += [smooth] * len(faces)

    def prism(self, base, yaw, outline, z0, z1, mat, smooth=False):
        """Upright piece with an outline (along, across) round base."""
        c, s = math.cos(yaw), math.sin(yaw)
        flat = [base + Vector((x * c - y * s, x * s + y * c, 0)) for x, y in outline]
        n = len(flat)
        low, high = [p + Z * z0 for p in flat], [p + Z * z1 for p in flat]
        walls = [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)]
        if smooth:
            self.add(low + high, walls, mat, True)
            self.add(low + high, [tuple(reversed(range(n))), tuple(range(n, 2 * n))], mat)
        else:
            self.add(low + high, walls + [tuple(reversed(range(n))), tuple(range(n, 2 * n))], mat)

    def picket(self, base, yaw, width, thick, z0, z1, point, mat):
        """Flat board with a pointed top."""
        along, across = Vector((math.cos(yaw), math.sin(yaw), 0)), Vector((-math.sin(yaw), math.cos(yaw), 0))
        shape = [(-width / 2, z0), (width / 2, z0), (width / 2, z1 - point), (0, z1), (-width / 2, z1 - point)]
        front = [base + along * x + Z * z - across * thick / 2 for x, z in shape]
        back = [p + across * thick for p in front]
        self.add(front + back, [(0, 1, 2, 3, 4), (9, 8, 7, 6, 5)] + [(i, i + 5, (i + 1) % 5 + 5, (i + 1) % 5) for i in range(5)], mat)

    def sweep(self, pts, closed, profile, mat, smooth=False):
        """Carries a profile (across, up) along points. The profile runs counterclockwise seen from behind."""
        n, m = len(pts), len(profile)
        if n < 2:
            return
        verts = [p + s * x + Z * z for p, s in zip(pts, P.sides(pts, closed)) for x, z in profile]
        rings = n if closed else n - 1
        self.add(verts, [(i * m + j, (i + 1) % n * m + j, (i + 1) % n * m + (j + 1) % m, i * m + (j + 1) % m) for i in range(rings) for j in range(m)], mat, smooth)
        if not closed:
            self.add(verts[:m] + verts[-m:], [tuple(range(m)), tuple(reversed(range(m, 2 * m)))], mat)


def circle(r, n=12):
    return [(r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n)) for i in range(n)]


def rect(w, h, z=0.0):
    return [(-w / 2, z - h / 2), (w / 2, z - h / 2), (w / 2, z + h / 2), (-w / 2, z + h / 2)]


def _line(out, ln, s):
    """One fence along one line."""
    H, style, half = s.height, s.style, s.post / 2
    posts = ln.posts(s.spacing)
    stand = posts[:-1] if ln.closed else posts
    wood = style in {"PICKET", "RANCH", "BOARDS"}
    top = H - s.rail_size if s.rail and not wood else H
    if s.rail:
        if wood:
            out.sweep(ln.pts, ln.closed, rect(max(s.rail_size, s.post * 1.15), 0.03, H + 0.015), FRAME)
        elif s.round:
            out.sweep(ln.pts, ln.closed, [(x, z + H - s.rail_size / 2) for x, z in circle(s.rail_size / 2, 16)], FRAME, True)
        else:
            out.sweep(ln.pts, ln.closed, rect(s.rail_size, s.rail_size, H - s.rail_size / 2), FRAME)
    for d in stand:
        # Under a handrail the post ends inside it
        z1 = H + (0.05 if wood and not s.rail else 0) - (s.rail_size / 2 if s.rail and not wood else 0)
        if s.round and not wood:
            out.prism(ln.point(d), ln.yaw(d), circle(half), -s.sink, z1, FRAME, True)
        else:
            out.prism(ln.point(d), ln.yaw(d), rect(s.post, s.post), -s.sink, z1, FRAME)
    low = 0.08
    if style == "BARS":
        out.sweep(ln.pts, ln.closed, rect(s.bar * 1.6, 0.02, low), FRAME)
        if not s.rail:
            out.sweep(ln.pts, ln.closed, rect(s.bar * 1.6, 0.02, H - 0.01), FRAME)
    elif style == "LINES":
        step = (top - low) / (s.lines + (0 if not s.rail else 0.0)) if s.lines else 0
        for i in range(s.lines):
            z = low + step * i if s.rail else low + (H - low - s.bar / 2) * (i / max(1, s.lines - 1))
            out.sweep(ln.pts, ln.closed, [(x, y + z) for x, y in circle(s.bar / 2, 8)], FILL, True)
    elif style == "RANCH":
        room = H - s.bar - 0.15
        for i in range(s.lines):
            z = H - s.bar / 2 - 0.02 - (room * i / max(1, s.lines - 1) if s.lines > 1 else 0)
            out.sweep(ln.pts, ln.closed, rect(0.03, s.bar, z), FILL)
    elif wood:
        for z in (0.22 * H, 0.78 * H):
            out.sweep(ln.pts, ln.closed, rect(0.035, 0.07, z), FRAME)
    # Between the posts
    for a, b in zip(posts, posts[1:]):
        a, b = a + half, b - half
        if b - a < 0.02:
            continue
        if style == "GLASS":
            edge = min(s.gap, (b - a) / 4)
            out.sweep(ln.part(a + edge, b - edge), False, rect(s.bar, top - low - 0.03, (top + low - 0.03) / 2 + 0.015), GLASS)
        elif style in {"BARS", "PICKET", "BOARDS"}:
            n = max(0, math.ceil((b - a - s.gap) / (s.bar + s.gap) - 1e-4))
            free = (b - a - n * s.bar) / (n + 1)
            if free < 0:
                n -= 1
                free = (b - a - n * s.bar) / (n + 1)
            for i in range(n):
                d = a + free * (i + 1) + s.bar * (i + 0.5)
                p, yaw = ln.point(d), ln.yaw(d)
                if style == "BARS":
                    out.prism(p, yaw, circle(s.bar / 2, 8) if s.round else rect(s.bar, s.bar), low, top + (0.005 if s.rail else 0), FILL, s.round)
                else:
                    # On the outer face of the two rails
                    p = p + Vector((math.sin(yaw), -math.cos(yaw), 0)) * 0.028
                    out.picket(p, yaw, s.bar, 0.02, 0.05, H, min(s.bar * 0.55, 0.05) if style == "PICKET" else 0.0001, FILL)


def ground_height(context, ob):
    """Function: point -> height of the object's surface there, or None."""
    from mathutils.bvhtree import BVHTree
    deps = context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(deps)
    me = ev.to_mesh()
    if me is None or not me.polygons:
        ev.to_mesh_clear()
        return lambda p: None
    verts = [ob.matrix_world @ v.co for v in me.vertices]
    tree = BVHTree.FromPolygons(verts, [tuple(p.vertices) for p in me.polygons])
    ev.to_mesh_clear()
    top = max(v.z for v in verts) + 1

    def at(p):
        hit = tree.ray_cast(Vector((p.x, p.y, top)), -Z)[0]
        return hit.z if hit else None
    return at


def material(name):
    key = "RF " + name
    mat = bpy.data.materials.get(key)
    if mat:
        return mat
    mat = bpy.data.materials.new(key)
    if bpy.app.version < (5, 0, 0):
        mat.use_nodes = True
    sh = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    col, rough, metal = {"Metal": ((0.035, 0.038, 0.042), 0.45, 0.6), "Wood": ((0.27, 0.13, 0.055), 0.7, 0), "White Paint": ((0.80, 0.79, 0.76), 0.5, 0), "Glass": ((0.75, 0.90, 0.88), 0.03, 0)}[name]
    sh.inputs["Base Color"].default_value = (*col, 1)
    sh.inputs["Roughness"].default_value = rough
    sh.inputs["Metallic"].default_value = metal
    mat.diffuse_color = (*col, 1)
    if name == "Glass":
        # See-through without render settings to change
        sh.inputs["Alpha"].default_value = 0.22
        mat.diffuse_color = (*col, 0.3)
        if hasattr(mat, "surface_render_method"):
            mat.surface_render_method = "BLENDED"
    return mat


def rebuild(context, ob):
    """Makes the mesh of a railing object again. Returns False if its path is gone or too short."""
    s = ob.railings_fences
    if not s.path or s.path.type != "CURVE":
        return False
    lines = P.lines_of(s.path)
    if not lines:
        return False
    height_at = ground_height(context, s.ground) if s.ground else None
    origin = lines[0][0][0].copy()
    out = Pieces(origin)
    for pts, closed in lines:
        pts = P.shift(pts, closed, s.offset)
        if len(pts) < 2:
            continue
        ln = P.Line(pts, closed)
        if height_at:
            ln = ln.on_ground(s.spacing, height_at)
        _line(out, ln, s)
    me = ob.data
    me.clear_geometry()
    me.from_pydata(out.verts, [], out.faces)
    me.polygons.foreach_set("material_index", out.mats)
    me.polygons.foreach_set("use_smooth", out.smooth)
    uv = me.uv_layers.new(name="UVMap")
    data = [0.0] * (2 * len(me.loops))
    for p in me.polygons:
        n = p.normal
        # Along the longest direction of the face, in metres
        flat = Vector((-n.y, n.x, 0))
        u = flat.normalized() if flat.length > 0.3 else Vector((1, 0, 0))
        v = n.cross(u)
        for li in p.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            data[2 * li], data[2 * li + 1] = co.dot(u), co.dot(v)
    uv.data.foreach_set("uv", data)
    me.update()
    ob.matrix_world.identity()
    ob.location = origin
    ob.rotation_euler = (0, 0, 0)
    ob.scale = (1, 1, 1)
    return True
