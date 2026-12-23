# SPDX-License-Identifier: GPL-3.0-or-later
"""Paths: from curves and edges to lines of points, measured along their length."""
import bisect
import math
import bpy
from mathutils import Vector
from mathutils.geometry import interpolate_bezier

CORNER = math.radians(20)


def lines_of(ob):
    """[(points in world space, closed)] for every spline of a curve object."""
    out = []
    m = ob.matrix_world
    for index, sp in enumerate(ob.data.splines):
        if sp.type == "BEZIER":
            bp = sp.bezier_points
            pairs = list(zip(bp, bp[1:])) + ([(bp[-1], bp[0])] if sp.use_cyclic_u and len(bp) > 1 else [])
            pts = [bp[0].co.copy()] if len(bp) else []
            for a, b in pairs:
                if a.handle_right_type == "VECTOR" and b.handle_left_type == "VECTOR":
                    pts.append(b.co.copy())
                else:
                    pts += [p.copy() for p in interpolate_bezier(a.co, a.handle_right, b.handle_left, b.co, max(2, sp.resolution_u + 1))[1:]]
            if sp.use_cyclic_u and len(bp) > 1:
                pts.pop()
        elif sp.type == "NURBS":
            pts = _nurbs(ob, index)
        else:
            pts = [p.co.to_3d() for p in sp.points]
        pts = clean([m @ p for p in pts], sp.use_cyclic_u)
        if len(pts) > 1:
            out.append((pts, sp.use_cyclic_u and len(pts) > 2))
    return out


def _nurbs(ob, index):
    """Points on a NURBS spline, worked out by Blender, without the thickness of the curve."""
    cu = ob.data.copy()
    tmp = bpy.data.objects.new("RF_tmp", cu)
    try:
        for i in reversed(range(len(cu.splines))):
            if i != index:
                cu.splines.remove(cu.splines[i])
        cu.bevel_mode = "ROUND"
        cu.bevel_depth = cu.extrude = cu.offset = 0
        cu.bevel_factor_start, cu.bevel_factor_end = 0, 1
        me = tmp.to_mesh()
        pts = [v.co.copy() for v in me.vertices] if me else []
        tmp.to_mesh_clear()
    finally:
        bpy.data.objects.remove(tmp)
        bpy.data.curves.remove(cu)
    return pts


def clean(pts, closed=False):
    """Without points that lie on or straight above each other."""
    out = []
    for p in pts:
        if not out or (p - out[-1]).to_2d().length > 0.001:
            out.append(p)
    if closed and len(out) > 1 and (out[0] - out[-1]).to_2d().length <= 0.001:
        out.pop()
    return out


def chains(edges):
    """Joins edges (pairs of indices) into chains: [(indices, closed)]. Forks start a new chain."""
    near = {}
    for a, b in edges:
        near.setdefault(a, []).append(b)
        near.setdefault(b, []).append(a)
    left = {frozenset(e) for e in edges}
    out = []

    def walk(a, b):
        left.discard(frozenset((a, b)))
        c = [a, b]
        while len(near[c[-1]]) == 2:
            n = next((x for x in near[c[-1]] if frozenset((c[-1], x)) in left), None)
            if n is None:
                break
            left.discard(frozenset((c[-1], n)))
            c.append(n)
        return c
    for v in sorted(near):
        if len(near[v]) != 2:
            for w in near[v]:
                if frozenset((v, w)) in left:
                    out.append((walk(v, w), False))
    while left:
        a, b = sorted(min(left, key=sorted))
        c = walk(a, b)
        closed = c[0] == c[-1]
        out.append((c[:-1] if closed else c, closed))
    return out


def sides(pts, closed):
    """For every point: horizontal direction to its right, stretched so that corners keep their width."""
    n = len(pts)
    dirs = [(pts[(i + 1) % n] - pts[i]).to_2d().normalized() for i in range(n if closed else n - 1)]
    out = []
    for i in range(n):
        b = dirs[i] if i < len(dirs) else dirs[-1]
        a = dirs[i - 1] if i or closed else b
        ra, rb = Vector((a.y, -a.x)), Vector((b.y, -b.x))
        m = ra + rb
        if m.length < 0.35:  # Turns back: no pointed corner
            out.append(rb.to_3d())
            continue
        m.normalize()
        out.append((m / max(m.dot(rb), 0.3)).to_3d())
    return out


def shift(pts, closed, dist):
    return clean([p + s * dist for p, s in zip(pts, sides(pts, closed))], closed) if dist else pts


class Line:
    """A line of points that can be asked for the place at a distance from its start."""

    def __init__(self, pts, closed):
        if closed:
            turn = next((i for i in range(len(pts)) if self._turns(pts[i - 1], pts[i], pts[(i + 1) % len(pts)])), 0)
            pts = pts[turn:] + pts[:turn]
        self.closed = closed
        self.pts = list(pts)
        self.ring = self.pts + ([self.pts[0]] if closed else [])
        self.at = [0.0]
        for a, b in zip(self.ring, self.ring[1:]):
            self.at.append(self.at[-1] + (b - a).length)
        self.length = self.at[-1]

    @staticmethod
    def _turns(a, b, c):
        u, v = b - a, c - b
        return u.length > 0 and v.length > 0 and u.angle(v) > CORNER

    def _seg(self, d):
        return min(max(bisect.bisect_right(self.at, d) - 1, 0), len(self.ring) - 2)

    def point(self, d):
        i = self._seg(d)
        return self.ring[i].lerp(self.ring[i + 1], (d - self.at[i]) / (self.at[i + 1] - self.at[i]))

    def yaw(self, d):
        """Direction at d. On a corner: halfway between both sides."""
        i = self._seg(d)
        v = (self.ring[i + 1] - self.ring[i]).to_2d().normalized()
        for k in (i, i + 1):
            if abs(self.at[k] - d) < 1e-4:
                before = k - 1 if k else (len(self.ring) - 2 if self.closed else None)
                after = k if k < len(self.ring) - 1 else (0 if self.closed else None)
                if before is not None and after is not None:
                    w = sum(((self.ring[s + 1] - self.ring[s]).to_2d().normalized() for s in (before, after)), Vector((0, 0)))
                    if w.length > 0.2:
                        v = w
                break
        return math.atan2(v.y, v.x)

    def part(self, a, b):
        """The points from distance a to distance b."""
        return clean([self.point(a)] + [p for p, d in zip(self.ring, self.at) if a + 1e-4 < d < b - 1e-4] + [self.point(b)])

    def corners(self):
        """Distances of the start, all sharp corners and the end."""
        r = self.ring
        return [0.0] + [self.at[i] for i in range(1, len(r) - 1) if self._turns(r[i - 1], r[i], r[i + 1])] + [self.length]

    def posts(self, spacing):
        """Distances of the posts: on corners, and evenly in between."""
        out = [0.0]
        c = self.corners()
        for a, b in zip(c, c[1:]):
            n = max(1, math.ceil((b - a) / spacing - 1e-4))
            out += [a + (b - a) * i / n for i in range(1, n + 1)]
        return out

    def on_ground(self, spacing, height_at):
        """A new line whose posts stand on the ground, straight in between. height_at(point) is a height or None."""
        d = self.posts(spacing)
        z = []
        for x in d:
            p = self.point(x)
            h = height_at(p)
            z.append(p.z if h is None else h)
        if self.closed:
            z[-1] = z[0]
        stops = sorted(set(d) | set(self.at))
        pts = []
        for x in stops:
            if pts and x - pts[-1][0] < 1e-3:
                continue
            i = min(max(bisect.bisect_right(d, x) - 1, 0), len(d) - 2)
            p = self.point(x)
            p.z = z[i] + (z[i + 1] - z[i]) * (x - d[i]) / (d[i + 1] - d[i])
            pts.append((x, p))
        new = object.__new__(Line)
        new.closed = self.closed
        new.ring = [p for _, p in pts]
        new.pts = new.ring[:-1] if self.closed else new.ring
        new.at = [0.0]
        for a, b in zip(new.ring, new.ring[1:]):
            new.at.append(new.at[-1] + (b - a).length)
        new.length = new.at[-1]
        near = {round(x, 6): i for i, (x, _) in enumerate(pts)}
        posts = [new.at[near[min(near, key=lambda k: abs(k - x))]] for x in d]
        new.posts = lambda _spacing: posts
        return new
