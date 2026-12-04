"""Our Dope Sheet (the scrub / timeline strip of the 3D view, with its Dope
Sheet mode) inside the Movie Clip Editor.

A button of the Clip Editor (header and sidebar, see clip_panels.py) turns it
on. The strip is drawn at the bottom of the editor by a draw handler of
SpaceClipEditor, and the tablet mode's modal handler sends it the events that
land on that strip (modal.py): only the strip is ours, the rest of the editor
keeps working with Blender's own tools."""

import traceback

import bpy
import gpu

from . import drawing, panels, safety, style, top_bar

_handle = [None]
_last = [None]                 # (area pointer) of a press that started a drag
_warned = [False]


def _redraw(self=None, context=None):
    for win in bpy.context.window_manager.windows:
        for area in win.screen.areas:
            area.tag_redraw()


def _window_region(area):
    return next((r for r in area.regions if r.type == 'WINDOW'), None)


def active(context):
    from . import modal
    return bool(modal.running and getattr(context.scene, "nomad_clip_dope",
                                          False))


def _draw():
    if safety.no_window():
        return
    ctx = bpy.context
    area, region = ctx.area, ctx.region
    if (area is None or area.type != 'CLIP_EDITOR' or region is None
            or region.type != 'WINDOW' or not active(ctx)):
        return
    s = style.ui_scale()
    drawing.SCALE = s
    w, h = region.width / s, region.height / s
    top_bar._clip_ctx[0] = True
    gpu.state.blend_set('ALPHA')
    gpu.matrix.push()
    try:
        gpu.matrix.scale((s, s))
        top_bar.draw_scrub(w, h, ctx)
    except Exception:
        if not _warned[0]:                 # once, not on every redraw
            _warned[0] = True
            traceback.print_exc()
    finally:
        gpu.matrix.pop()
        top_bar._clip_ctx[0] = False
        drawing.SCALE = 1.0
    gpu.state.blend_set('NONE')


def _under(context, x, y):
    """The Clip Editor window region under the pointer (window pixels)."""
    for area in context.screen.areas:
        if area.type != 'CLIP_EDITOR':
            continue
        region = _window_region(area)
        if (region is not None and region.x <= x < region.x + region.width
                and region.y <= y < region.y + region.height):
            return area, region
    return None, None


def event(context, event, op):
    """Called by the modal handler. True when the event was ours."""
    if not active(context):
        return False
    s = style.ui_scale()
    dragging = top_bar.drag_state is not None and _last[0] is not None
    area, region = _under(context, event.mouse_x, event.mouse_y)
    if area is None and dragging:
        area = _last[0]
        region = _window_region(area)
    if area is None or region is None:
        return False
    mx = (event.mouse_x - region.x) / s
    my = (event.mouse_y - region.y) / s
    top_bar._clip_ctx[0] = True
    try:
        if event.type == 'MOUSEMOVE':
            top_bar.mouse = panels.mouse = (mx, my)
            if dragging:
                top_bar.scrub_drag(area, mx, my)
                area.tag_redraw()
                return True
            return False
        if event.type == 'LEFTMOUSE' and event.value == 'PRESS':
            if my > top_bar.timeline_height(context) + 6:
                return False                  # the editor, not the strip
            top_bar.mouse = panels.mouse = (mx, my)
            if top_bar.scrub_click(area, mx, my, op):
                _last[0] = area
                area.tag_redraw()
                return True
            return False
        if event.type == 'LEFTMOUSE' and event.value == 'RELEASE' and dragging:
            top_bar.scrub_release()
            _last[0] = None
            area.tag_redraw()
            return True
        if event.type in {'WHEELUPMOUSE', 'WHEELDOWNMOUSE'}:
            if my > top_bar.timeline_height(context) + 6:
                return False
            from . import timeline_ext
            d = 1 if event.type == 'WHEELUPMOUSE' else -1
            if timeline_ext.wheel(area, region, mx, my, d):
                area.tag_redraw()
                return True
    finally:
        top_bar._clip_ctx[0] = False
    return False


def register():
    bpy.types.Scene.nomad_clip_dope = bpy.props.BoolProperty(
        name="Dope Sheet", default=False, update=_redraw,
        description="Show the Dope Sheet strip (the one of the 3D view) at "
                    "the bottom of the Movie Clip Editor")
    try:
        _handle[0] = bpy.types.SpaceClipEditor.draw_handler_add(
            _draw, (), 'WINDOW', 'POST_PIXEL')
    except (AttributeError, RuntimeError) as exc:
        print(f"NomadUI clip dope sheet: {exc!r}")


def unregister():
    if _handle[0] is not None:
        try:
            bpy.types.SpaceClipEditor.draw_handler_remove(_handle[0], 'WINDOW')
        except (ValueError, RuntimeError):
            pass
        _handle[0] = None
    if hasattr(bpy.types.Scene, "nomad_clip_dope"):
        del bpy.types.Scene.nomad_clip_dope