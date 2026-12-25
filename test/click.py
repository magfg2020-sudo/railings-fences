"""Draws with real mouse clicks. blender --factory-startup --enable-event-simulate -p 50 50 1100 750 -P click.py -- outdir"""
import bpy, sys, traceback, os
out = sys.argv[sys.argv.index('--') + 1]; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import railings_fences as A; A.register()
bpy.context.preferences.view.show_splash = False
bpy.context.preferences.filepaths.temporary_directory = out  # keeps the owner's recovery file
log = open(os.path.join(out, 'click.txt'), 'w'); say = lambda *a: (print(*a, file=log), log.flush())
R = lambda: [o for o in bpy.data.objects if o.railings_fences.path]
def run():
    w = bpy.context.window_manager.windows[0]; a = next(a for a in w.screen.areas if a.type == 'VIEW_3D'); r = next(r for r in a.regions if r.type == 'WINDOW')
    from bpy_extras.view3d_utils import location_3d_to_region_2d as L
    ctx = lambda: bpy.context.temp_override(window=w, area=a, region=r)
    def at(p, dx=0): q = L(r, a.spaces.active.region_3d, p); return int(r.x + q.x) + dx, int(r.y + q.y)
    def send(t, x, y, **k): w.event_simulate(t, 'PRESS', x=x, y=y, **k); yield; w.event_simulate(t, 'RELEASE', x=x, y=y, **k); yield; yield
    def click(x, y, b='LEFTMOUSE'): w.event_simulate('MOUSEMOVE', 'NOTHING', x=x, y=y); yield; yield from send(b, x, y)
    with ctx(): bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(); bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, .25)); bpy.context.object.scale = (4, 3, .5); bpy.ops.ed.undo_push(message='scene')
    yield; yield
    w.event_simulate('MOUSEMOVE', 'NOTHING', x=at((0, 0, .5))[0], y=at((0, 0, .5))[1]); yield
    with ctx(): say(bpy.ops.railings.draw('INVOKE_DEFAULT'))
    yield
    C4 = [(-2, -1.5, .5), (2, -1.5, .5), (2, 1.5, .5), (-2, 1.5, .5)]
    yield from click(*at(C4[0], 5)); say('one click', len(R())); assert not R()
    yield from click(*at(C4[1], -5)); assert len(R()) == 1; yield from click(*at(C4[2], -4)); yield from click(*at((0, 0, .5)))
    n = len(R()[0].railings_fences.path.data.splines[0].points); yield from send('BACK_SPACE', *at((0, 0, .5))); m = len(R()[0].railings_fences.path.data.splines[0].points); say('backspace', n, m); assert (n, m) == (4, 3)
    yield from click(*at(C4[3], 4)); yield from click(*at(C4[0]))
    p = R()[0].railings_fences.path; pts = [tuple(round(c, 3) for c in p.matrix_world @ q.co.to_3d()) for q in p.data.splines[0].points]; say('closed', p.data.splines[0].use_cyclic_u, pts)
    assert p.data.splines[0].use_cyclic_u and pts == C4
    with ctx():
        bpy.ops.screen.screenshot(filepath=os.path.join(out, 'click.png'))
    yield
    with ctx(): bpy.ops.ed.undo()
    yield; say('undo', len(R())); assert not R()
    with ctx(): bpy.ops.ed.redo()
    yield; assert len(R()) == 1; o = R()[0]; o.railings_fences.path.data.splines[0].points[0].co.x -= 1; o.railings_fences.path.data.update_tag(); yield; yield
    lo = min((R()[0].matrix_world @ v.co).x for v in R()[0].data.vertices); say('follows the path to', round(lo, 2)); assert lo < -2.95
    with ctx(): bpy.ops.railings.draw('INVOKE_DEFAULT')
    yield
    yield from click(*at((-1, 0, .5))); yield from click(*at((1, 0, .5))); assert len(R()) == 2
    yield from send('ESC', *at((1, 0, .5))); say('escape', len(R())); assert len(R()) == 1 and len([c for c in bpy.data.curves]) == 1
    # hold and drag: the point follows, snaps, and stays where the button is let go; a drag onto the first point closes
    def drag(a, b, let=True):
        w.event_simulate('MOUSEMOVE', 'NOTHING', x=a[0], y=a[1]); yield; w.event_simulate('LEFTMOUSE', 'PRESS', x=a[0], y=a[1]); yield
        for f in (.3, .7, 1): w.event_simulate('MOUSEMOVE', 'NOTHING', x=int(a[0] + (b[0] - a[0]) * f), y=int(a[1] + (b[1] - a[1]) * f)); yield
        if let: w.event_simulate('LEFTMOUSE', 'RELEASE', x=b[0], y=b[1]); yield; yield
    new = lambda: next(o for o in R() if o != old)
    old = R()[0]; P = lambda: [tuple(round(c, 2) for c in new().railings_fences.path.matrix_world @ q.co.to_3d()) for q in new().railings_fences.path.data.splines[0].points]
    with ctx(): bpy.ops.object.select_all(action='DESELECT'); bpy.ops.railings.draw('INVOKE_DEFAULT')
    yield
    yield from drag(at((0, 0, .5)), at(C4[0], 5)); assert len(R()) == 1; yield from drag(at((0, 0, .5)), at(C4[1], -5)); say('dragged', P()); assert P() == C4[:2]
    w.event_simulate('MOUSEMOVE', 'NOTHING', x=at((1, 1, .5))[0], y=at((1, 1, .5))[1]); yield; yield; assert P() == C4[:2]   # moving without the button changes nothing
    with ctx(): bpy.ops.screen.screenshot(filepath=os.path.join(out, 'hover.png'))
    yield; yield from click(*at((1, 1, .5))); assert len(P()) == 3; yield from send('BACK_SPACE', *at((1, 1, .5))); assert P() == C4[:2]
    yield from drag(at((1, 0, .5)), at(C4[2], -4)); yield from drag(at((0, 0, .5)), at(C4[0])); q = new().railings_fences.path.data.splines[0]; say('drag closes', q.use_cyclic_u, P()); assert q.use_cyclic_u and P() == C4[:3]
    with ctx(): bpy.ops.railings.draw('INVOKE_DEFAULT')
    yield; yield from click(*at((-1, 0, .5))); yield from drag(at((0, 0, .5)), at((1, 0, .5)), False); assert len(R()) == 3; yield from send('ESC', *at((1, 0, .5))); say('escape while dragging', len(R())); assert len(R()) == 2
    say('ALL OK')
g = run()
def tick():
    try: next(g); return .25
    except StopIteration: pass
    except Exception: say(traceback.format_exc())
    bpy.ops.wm.quit_blender()
bpy.app.timers.register(tick, first_interval=1.5)
