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
_standalone = [False]          # our own modal operator is alive
_watch_scheduled = [False]


def _redraw(self=None, context=None):
    for win in bpy.context.window_manager.windows:
        for area in win.screen.areas:
            area.tag_redraw()


def _window_region(area):
    return next((r for r in area.regions if r.type == 'WINDOW'), None)


def active(context):
    return bool(getattr(context.scene, "nomad_clip_dope", False))


def _draw():
    if safety.no_window():
        return
    ctx = bpy.context
    if (ctx.area is not None and ctx.area.type == 'CLIP_EDITOR'
            and active(ctx) and not _standalone[0]):
        from . import modal as tablet
        if not tablet.running:
            ensure_modal()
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
        # The standalone modal is launched with a window-only override. Resolve
        # the editor under the pointer and restore its full area/region context
        # before calling timeline code (which uses bpy.context internally).
        with context.temp_override(window=context.window,
                                   screen=context.window.screen,
                                   area=area, region=region):
            if event.type == 'MOUSEMOVE':
                top_bar.mouse = panels.mouse = (mx, my)
                if dragging:
                    top_bar.scrub_drag(area, mx, my)
                    area.tag_redraw()
                    return True
                return False
            if event.type == 'LEFTMOUSE' and event.value == 'PRESS':
                if my > top_bar.timeline_height(bpy.context) + 6:
                    return False                  # the editor, not the strip
                top_bar.mouse = panels.mouse = (mx, my)
                if top_bar.scrub_click(area, mx, my, op):
                    _last[0] = area
                    area.tag_redraw()
                    return True
                return False
            if (event.type == 'LEFTMOUSE' and event.value == 'RELEASE'
                    and dragging):
                top_bar.scrub_release()
                _last[0] = None
                area.tag_redraw()
                return True
            if event.type in {'WHEELUPMOUSE', 'WHEELDOWNMOUSE'}:
                if my > top_bar.timeline_height(bpy.context) + 6:
                    return False
                from . import timeline_ext
                d = 1 if event.type == 'WHEELUPMOUSE' else -1
                if timeline_ext.wheel(area, region, mx, my, d):
                    area.tag_redraw()
                    return True
    finally:
        top_bar._clip_ctx[0] = False
    return False

_feed = event          # alias: the operator's modal() shadows the name


def ensure_modal():
    """Start our own modal operator when the tablet mode is not running."""
    from . import modal as tablet
    if _standalone[0] or tablet.running or not active(bpy.context):
        return
    if _watch_scheduled[0]:
        return
    _watch_scheduled[0] = True

    def _go():
        _watch_scheduled[0] = False
        from . import modal as tablet
        if _standalone[0] or tablet.running or not active(bpy.context):
            return None
        for win in bpy.context.window_manager.windows:
            if any(a.type == 'CLIP_EDITOR' for a in win.screen.areas):
                try:
                    with bpy.context.temp_override(window=win):
                        bpy.ops.nomad.clip_dope_modal('INVOKE_DEFAULT')
                except Exception as exc:
                    print(f"NomadUI clip modal: {exc!r}")
                break
        return None

    try:
        bpy.app.timers.register(_go, first_interval=0.01)
    except (RuntimeError, ValueError):
        pass


class NOMAD_OT_clip_dope_modal(bpy.types.Operator):
    """Standalone event feed for the Clip Editor Dope Sheet (outside the
    tablet mode; inside it the tablet modal feeds the events)."""
    bl_idname = "nomad.clip_dope_modal"
    bl_label = "Clip Editor Dope Sheet"
    bl_options = {'INTERNAL'}

    def modal(self, context, event):
        from . import modal as tablet
        if not active(context) or tablet.running:
            _standalone[0] = False
            return {'CANCELLED'}       # the tablet mode takes over
        if _feed(context, event, self):
            return {'RUNNING_MODAL'}
        return {'PASS_THROUGH'}

    def invoke(self, context, event):
        _standalone[0] = True
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}


def _toggle_update(self=None, context=None):
    _redraw(self, context)
    ensure_modal()


def register():
    bpy.types.Scene.nomad_clip_dope = bpy.props.BoolProperty(
        name="Dope Sheet", default=False, update=_toggle_update,
        description="Show the Dope Sheet strip (the one of the 3D view) at "
                    "the bottom of the Movie Clip Editor")
    try:
        bpy.utils.register_class(NOMAD_OT_clip_dope_modal)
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
    try:
        bpy.utils.unregister_class(NOMAD_OT_clip_dope_modal)
    except RuntimeError:
        pass