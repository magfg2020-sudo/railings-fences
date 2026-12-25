# SPDX-License-Identifier: GPL-3.0-or-later
"""Railings and Fences: along clicks, curves and edges."""
from math import cos, pi, sin

import bmesh
import bpy
import gpu
from bpy.app.handlers import persistent
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty, PointerProperty
from bpy_extras import view3d_utils
from gpu_extras.batch import batch_for_shader
from mathutils import Vector
from . import build as B
from . import path as P

STYLE = [("BARS", "Upright bars", "Railing with thin upright bars"), ("LINES", "Cables", "Railing with horizontal cables or rods"), ("GLASS", "Glass", "Railing with glass panels"),
         ("PICKET", "Picket fence", "Pointed boards"), ("RANCH", "Ranch fence", "Horizontal boards"), ("BOARDS", "Board fence", "Closed fence of upright boards")]
_quiet = False


def _apply_style(s):
    global _quiet
    _quiet = True
    try:
        for k, v in B.STYLES[s.style].items():
            if k != "mats":
                setattr(s, k, v)
    finally:
        _quiet = False


def _materials(ob):
    """Sets our materials, but leaves those that the user has chosen."""
    want = B.STYLES[ob.railings_fences.style]["mats"]
    me = ob.data
    while len(me.materials) < 3:
        me.materials.append(None)
    for i, name in enumerate(want):
        if me.materials[i] is None or me.materials[i].name.startswith("RF "):
            me.materials[i] = B.material(name)


def _changed(self, context):
    ob = self.id_data
    if not _quiet and isinstance(ob, bpy.types.Object) and self.path:
        B.rebuild(context, ob)


def _style_changed(self, context):
    if _quiet:
        return
    _apply_style(self)
    ob = self.id_data
    if isinstance(ob, bpy.types.Object) and self.path:
        _materials(ob)
        B.rebuild(context, ob)


def _is_ground(self, ob):
    return ob.type == "MESH" and not ob.railings_fences.path


class RAILINGS_settings(bpy.types.PropertyGroup):
    path: PointerProperty(name="Path", type=bpy.types.Object)
    style: EnumProperty(name="Style", items=STYLE, update=_style_changed)
    height: FloatProperty(name="Height", default=1.0, min=0.1, soft_max=3, max=20, unit="LENGTH", update=_changed)
    spacing: FloatProperty(name="Posts every", default=1.5, min=0.2, soft_max=5, max=100, unit="LENGTH", update=_changed, description="Largest distance between posts. Corners always get one")
    post: FloatProperty(name="Post size", default=0.04, min=0.005, soft_max=0.3, max=2, unit="LENGTH", update=_changed)
    rail: BoolProperty(name="Handrail", default=True, update=_changed, description="On wooden fences: a board on top")
    rail_size: FloatProperty(name="Handrail size", default=0.042, min=0.005, soft_max=0.2, max=2, unit="LENGTH", update=_changed)
    round: BoolProperty(name="Round metal", default=True, update=_changed, description="Off: square")
    gap: FloatProperty(name="Largest gap", default=0.10, min=0.001, soft_max=0.5, max=5, unit="LENGTH", update=_changed, description="Largest opening between bars or boards")
    bar: FloatProperty(name="Bar size", default=0.014, min=0.002, soft_max=0.3, max=2, unit="LENGTH", update=_changed)
    lines: IntProperty(name="Rows", default=1, min=1, max=40, update=_changed)
    sink: FloatProperty(name="Posts go down", default=0.0, min=0, soft_max=1, max=10, unit="LENGTH", update=_changed, description="Longer posts, to reach into the ground or down the side of a floor")
    offset: FloatProperty(name="Sideways", default=0.0, soft_min=-1, soft_max=1, unit="LENGTH", update=_changed, description="Moves the railing to the right or left of its path")
    ground: PointerProperty(name="Stand on", type=bpy.types.Object, poll=_is_ground, update=_changed, description="Every post stands on this object, for example terrain")


def railings_on(path):
    return [o for o in bpy.data.objects if o.type == "MESH" and o.railings_fences.path == path]


def current(context):
    """The railing in use: the active object, or the one on the active path."""
    ob = context.object
    if ob is None:
        return None
    if ob.type == "MESH" and ob.railings_fences.path:
        return ob
    if ob.type == "CURVE":
        return next(iter(railings_on(ob)), None)
    return None


def _object_mode(context):
    if context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")


def _select(context, ob):
    for o in context.selected_objects:
        o.select_set(False)
    if ob.visible_get():
        ob.select_set(True)
        context.view_layer.objects.active = ob


def make_railing(context, path):
    """New railing object on a curve object, with the settings of the scene."""
    global _quiet
    src = context.scene.railings_fences
    ob = bpy.data.objects.new("Railing" if src.style in {"BARS", "LINES", "GLASS"} else "Fence", bpy.data.meshes.new("Railing"))
    (path.users_collection[0] if path.users_collection else context.scene.collection).objects.link(ob)
    s = ob.railings_fences
    _quiet = True
    try:
        for k in s.bl_rna.properties.keys():
            if k not in {"rna_type", "name", "path"}:
                setattr(s, k, getattr(src, k))
        s.path = path
    finally:
        _quiet = False
    ob.lock_location = ob.lock_rotation = ob.lock_scale = (True, True, True)
    _materials(ob)
    context.view_layer.update()
    B.rebuild(context, ob)
    return ob


def new_path(context, lines, name="Railing Path"):
    """Curve object made of straight lines: [(world points, closed)]."""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    ob = bpy.data.objects.new(name, cu)
    context.scene.collection.objects.link(ob)
    ob.location = lines[0][0][0]
    fill_path(ob, lines)
    return ob


def fill_path(ob, lines):
    cu = ob.data
    cu.splines.clear()
    for pts, closed in lines:
        sp = cu.splines.new("POLY")
        sp.points.add(len(pts) - 1)
        for p, co in zip(sp.points, pts):
            p.co = (*(co - ob.location), 1)
        sp.use_cyclic_u = closed


class RAILINGS_OT_draw(bpy.types.Operator):
    bl_idname = "railings.draw"
    bl_label = "Draw with Clicks"
    bl_description = "Click from corner to corner, or hold the button and drag a point to its place. Points near a corner of an object snap to it"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return context.area is not None and context.area.type == "VIEW_3D"

    def invoke(self, context, _event):
        _object_mode(context)
        self.area = context.area
        self.pts = []
        self.path = self.railing = self.hover = self.held = None   # held: where the button went down
        self.dragged = False
        self.dots = bpy.types.SpaceView3D.draw_handler_add(self._draw, (context,), "WINDOW", "POST_PIXEL")
        context.window.cursor_modal_set("CROSSHAIR")
        self._text()
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def _text(self):
        self.area.header_text_set(f"Click from corner to corner, hold to drag ({len(self.pts)})   |   Click the first point: close   |   Backspace: remove the last one   |   Enter or right click: done   |   Esc: cancel")

    def _draw(self, context):
        """Dots on the points and under the mouse, and a line to the next point."""
        if context.area != self.area:
            return
        def flat(p):
            return view3d_utils.location_3d_to_region_2d(context.region, context.region_data, p)
        shader = gpu.shader.from_builtin("UNIFORM_COLOR")
        def paint(kind, pts, colour):
            shader.uniform_float("color", colour)
            batch_for_shader(shader, kind, {"pos": [(p[0], p[1], 0) for p in pts]}).draw(shader)
        def dot(c, size, colour):
            ring = [c + Vector((cos(a * pi / 8), sin(a * pi / 8))) * size for a in range(17)]
            paint("TRIS", [p for a, b in zip(ring, ring[1:]) for p in (c, a, b)], colour)
        gpu.state.blend_set("ALPHA")
        shader.bind()
        places = [q for q in map(flat, self.pts) if q]
        mouse = flat(self.hover) if self.hover and self.held is None else None
        if mouse and places and flat(self.pts[-1]):
            paint("LINES", [places[-1], mouse], (1, .55, .1, .9))
        for q in places + [mouse] * bool(mouse):
            dot(q, 6, (0, 0, 0, .7))
            dot(q, 4, (1, .55, .1, 1) if q is mouse else (1, 1, 1, 1))
        gpu.state.blend_set("NONE")

    def _show(self, context, closed=False):
        if len(self.pts) < 2:
            self._drop()
            return
        if self.path is None:
            self.path = new_path(context, [(self.pts, closed)])
            self.railing = make_railing(context, self.path)
        else:
            fill_path(self.path, [(self.pts, closed)])
            B.rebuild(context, self.railing)

    def _drop(self):
        if self.path:
            me, cu = self.railing.data, self.path.data
            bpy.data.objects.remove(self.railing)
            bpy.data.objects.remove(self.path)
            bpy.data.meshes.remove(me)
            bpy.data.curves.remove(cu)
            self.path = self.railing = None

    def cancel(self, context):
        self._end(context, False)

    def _end(self, context, keep):
        bpy.types.SpaceView3D.draw_handler_remove(self.dots, "WINDOW")
        self.area.tag_redraw()
        context.window.cursor_modal_restore()
        self.area.header_text_set(None)
        if not keep:
            self._drop()
        if not self.railing:
            return {"CANCELLED"}
        _select(context, self.railing)
        return {"FINISHED"}

    def modal(self, context, event):
        press = event.value in {"PRESS", "DOUBLE_CLICK"}
        if event.type == "ESC" and press:
            return self._end(context, False)
        if event.type in {"RIGHTMOUSE", "RET", "NUMPAD_ENTER"} and press:
            return self._end(context, True)
        if press and (event.type == "BACK_SPACE" or (event.type == "Z" and (event.ctrl or event.oskey))):
            self.held = None
            if self.pts:
                self.pts.pop()
                self._show(context)
                self._text()
            return {"RUNNING_MODAL"}
        if event.type not in {"LEFTMOUSE", "MOUSEMOVE"} or self.area.spaces.active.type != "VIEW_3D":
            return {"PASS_THROUGH"}
        x, y = event.mouse_x, event.mouse_y
        region = next(r for r in self.area.regions if r.type == "WINDOW")
        rv3d = self.area.spaces.active.region_3d
        xy = Vector((x - region.x, y - region.y))
        first = view3d_utils.location_3d_to_region_2d(region, rv3d, self.pts[0]) if self.pts else None
        at_first = first is not None and (first - xy).length < 12

        def find():
            return self.pts[0].copy() if at_first and len(self.pts) > (3 if self.held else 2) else under_mouse(context, region, rv3d, xy, {self.railing} if self.railing else set())

        if self.held is not None:
            if event.type == "MOUSEMOVE":
                if self.dragged or (xy - self.held).length > 3:
                    self.dragged = True
                    p = find()
                    if p is not None and (len(self.pts) < 2 or (p - self.pts[-2]).to_2d().length > 0.01):
                        self.pts[-1] = p
                        self._show(context)
                        self.area.tag_redraw()
            elif event.value == "RELEASE":
                self.held = None
                if self.dragged and at_first and len(self.pts) > 3:
                    self.pts.pop()
                    self._show(context, True)
                    return self._end(context, True)
                self.area.tag_redraw()
            return {"RUNNING_MODAL"}
        hit = [r.type for r in self.area.regions if r.width > 1 and r.height > 1 and r.x <= x < r.x + r.width and r.y <= y < r.y + r.height]
        if event.type == "MOUSEMOVE":
            self.hover = find() if hit == ["WINDOW"] else None
            self.area.tag_redraw()
            return {"PASS_THROUGH"}
        if not press or hit != ["WINDOW"]:
            return {"PASS_THROUGH"}
        if len(self.pts) > 2 and at_first:
            self._show(context, True)
            return self._end(context, True)
        p = find()
        if p is None:
            self.report({"WARNING"}, "Nothing there")
        elif not self.pts or (p - self.pts[-1]).to_2d().length > 0.01:
            self.pts.append(p)
            self.held, self.dragged = xy, False
            self._show(context)
            self._text()
            self.area.tag_redraw()
        return {"RUNNING_MODAL"}


def _hit(context, region, rv3d, xy, skip):
    """(point, corners of the face) under the mouse, or None. Our railings are looked through."""
    d = view3d_utils.region_2d_to_vector_3d(region, rv3d, xy)
    start = view3d_utils.region_2d_to_origin_3d(region, rv3d, xy)
    deps = context.evaluated_depsgraph_get()
    for _ in range(100):
        ok, p, _, face, ob, m = context.scene.ray_cast(deps, start, d)
        if not ok:
            return None
        if ob.original not in skip and not (ob.original.type == "MESH" and ob.original.railings_fences.path):
            me = ob.data
            return p, [m @ me.vertices[i].co for i in me.polygons[face].vertices] if ob.type == "MESH" and 0 <= face < len(me.polygons) else []
        start = p + d * 0.001
    return None


def under_mouse(context, region, rv3d, xy, skip=()):
    """Point on the scene under the mouse, or on height 0. Snaps to corners of faces close to the mouse, also from just outside."""
    first = _hit(context, region, rv3d, xy, skip)
    hits = [first] + [_hit(context, region, rv3d, xy + Vector((10 * x, 10 * y)), skip) for x, y in ((1, 0), (-1, 0), (0, 1), (0, -1), (.7, .7), (-.7, .7), (.7, -.7), (-.7, -.7))]
    near = []
    for v in (v for h in hits if h for v in h[1]):
        q = view3d_utils.location_3d_to_region_2d(region, rv3d, v)
        if q and (q - xy).length < 14:
            near.append(((q - xy).length, v))
    if near:
        return min(near, key=lambda t: t[0])[1]
    if first:
        return first[0]
    d = view3d_utils.region_2d_to_vector_3d(region, rv3d, xy)
    o = view3d_utils.region_2d_to_origin_3d(region, rv3d, xy)
    if o.z * d.z >= 0:
        return None
    return o + d * (-o.z / d.z)


class RAILINGS_OT_along(bpy.types.Operator):
    bl_idname = "railings.along"
    bl_label = "Along Selection"
    bl_description = "Railing along the selected curves, or along the selected edges of a mesh"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        ob = context.object
        return ob is not None and (context.mode == "EDIT_MESH" or any(o.type == "CURVE" for o in context.selected_objects))

    def execute(self, context):
        made = []
        if context.mode == "EDIT_MESH":
            lines = []
            for ob in context.objects_in_mode:
                bm = bmesh.from_edit_mesh(ob.data)
                pairs = [(e.verts[0].index, e.verts[1].index) for e in bm.edges if e.select]
                at = {v.index: ob.matrix_world @ v.co for v in bm.verts}
                for idx, closed in P.chains(pairs):
                    pts = P.clean([at[i] for i in idx], closed)
                    if len(pts) > 1:
                        lines.append((pts, closed and len(pts) > 2))
            if not lines:
                self.report({"ERROR"}, "Select edges that are not upright")
                return {"CANCELLED"}
            _object_mode(context)
            made.append(make_railing(context, new_path(context, lines)))
        else:
            for ob in [o for o in context.selected_objects if o.type == "CURVE"]:
                if railings_on(ob):
                    continue
                if P.lines_of(ob):
                    made.append(make_railing(context, ob))
            if not made:
                self.report({"ERROR"}, "The selected curves already have a railing or are too short")
                return {"CANCELLED"}
        _select(context, made[-1])
        return {"FINISHED"}


class RAILINGS_OT_straight(bpy.types.Operator):
    bl_idname = "railings.straight"
    bl_label = "Straight Piece"
    bl_description = "A railing of 4 m at the 3D cursor. Edit its path to change it"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        _object_mode(context)
        c = context.scene.cursor.location
        _select(context, make_railing(context, new_path(context, [([c.copy(), c + Vector((4, 0, 0))], False)])))
        return {"FINISHED"}


class RAILINGS_OT_path(bpy.types.Operator):
    bl_idname = "railings.edit_path"
    bl_label = "Edit Path"
    bl_description = "Selects the path and starts editing it. The railing follows when you leave Edit Mode"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" and current(context) is not None

    def execute(self, context):
        path = current(context).railings_fences.path
        if not path.visible_get():
            self.report({"ERROR"}, "The path is hidden or in another scene")
            return {"CANCELLED"}
        _select(context, path)
        bpy.ops.object.mode_set(mode="EDIT")
        return {"FINISHED"}


class RAILINGS_OT_plain(bpy.types.Operator):
    bl_idname = "railings.plain"
    bl_label = "Make Plain Mesh"
    bl_description = "Ends the link to the path, so that you can move and model the railing by hand"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" and current(context) is not None

    def execute(self, context):
        ob = current(context)
        ob.railings_fences.path = None
        ob.lock_location = ob.lock_rotation = ob.lock_scale = (False, False, False)
        _select(context, ob)
        return {"FINISHED"}


class RAILINGS_PT_main(bpy.types.Panel):
    bl_label = "Railings and Fences"
    bl_idname = "RAILINGS_PT_main"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Railings"

    def draw(self, context):
        lay = self.layout
        ob = current(context)
        col = lay.column(align=True)
        col.scale_y = 1.3
        col.operator("railings.draw", icon="GREASEPENCIL")
        col.operator("railings.along", icon="EDGESEL")
        col.operator("railings.straight", icon="ADD")
        s = ob.railings_fences if ob else context.scene.railings_fences
        lay.label(text=f"Settings of {ob.name}" if ob else "Settings for the next one", icon="OBJECT_DATA" if ob else "SETTINGS")
        col = lay.column()
        col.use_property_split = True
        col.use_property_decorate = False
        wood = s.style in {"PICKET", "RANCH", "BOARDS"}
        rows = ["style", "height", "spacing", "post", "rail"]
        if s.rail:
            rows.append("rail_size")
        if not wood:
            rows.append("round")
        rows += {"BARS": ["bar", "gap"], "LINES": ["bar", "lines"], "GLASS": ["bar", "gap"], "PICKET": ["bar", "gap"], "RANCH": ["bar", "lines"], "BOARDS": ["bar", "gap"]}[s.style]
        rows += ["offset", "sink", "ground"]
        names = {"GLASS": {"bar": "Glass thickness", "gap": "Gap at the posts"}, "LINES": {"bar": "Cable size"}, "PICKET": {"bar": "Board width"}, "RANCH": {"bar": "Board height"}, "BOARDS": {"bar": "Board width"}}.get(s.style, {})
        for r in rows:
            if r in names:
                col.prop(s, r, text=names[r])
            else:
                col.prop(s, r)
        if ob:
            col = lay.column(align=True)
            col.operator("railings.edit_path", icon="CURVE_DATA")
            col.operator("railings.plain", icon="MESH_DATA")


# The railing follows its path. Work is done in a timer: handlers must not change data.
_wait = set()


@persistent
def _watch(_scene, deps):
    for u in deps.updates:
        o = u.id
        if isinstance(o, bpy.types.Object) and o.type == "CURVE" and (u.is_updated_geometry or u.is_updated_transform):
            _wait.add(o.original.name)
    if _wait and not bpy.app.timers.is_registered(_follow):
        bpy.app.timers.register(_follow, first_interval=0.05)


def _follow():
    context = bpy.context
    if context.mode != "OBJECT":
        return 0.3
    names = set(_wait)
    _wait.clear()
    for ob in list(bpy.data.objects):
        if ob.type == "MESH" and ob.library is None and ob.data.library is None and ob.railings_fences.path and ob.railings_fences.path.name in names:
            key = repr([([tuple(round(c, 5) for c in p) for p in pts], closed) for pts, closed in P.lines_of(ob.railings_fences.path)])
            if ob.get("rf_path") != key:
                ob["rf_path"] = key
                B.rebuild(context, ob)
    return None


CLASSES = (RAILINGS_settings, RAILINGS_OT_draw, RAILINGS_OT_along, RAILINGS_OT_straight, RAILINGS_OT_path, RAILINGS_OT_plain, RAILINGS_PT_main)


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)
    bpy.types.Object.railings_fences = PointerProperty(type=RAILINGS_settings)
    bpy.types.Scene.railings_fences = PointerProperty(type=RAILINGS_settings)
    bpy.app.handlers.depsgraph_update_post.append(_watch)


def unregister():
    if _watch in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.remove(_watch)
    if bpy.app.timers.is_registered(_follow):
        bpy.app.timers.unregister(_follow)
    del bpy.types.Scene.railings_fences
    del bpy.types.Object.railings_fences
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)
