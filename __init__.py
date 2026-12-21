bl_info = {
    "name": "Tablet",
    "author": "",
    "version": (0, 5, 0),
    "blender": (5, 3, 0),
    "location": "View3D > Sidebar > Nomad",
    "description": "Tablet-style custom viewport interface",
    "category": "Interface",
}

import time
import traceback

import bpy
import gpu
from bpy.app.handlers import persistent

from . import (safety, drawing, top_bar, modal, panels, addon_discovery, modifiers_panel,
               outliner_panel, sculpt_popups, material_panel,
               render_view_panels, color_overlay, brush_shelf, tool_sidebar,
               expand, sculpt_panels, object_panels, mesh_panels,
               pose_panels, gp_panels, texture_panels, paint_panels,
               curve_panels, data_panels, sequencer_panels, clip_dope, viewport_ui,
               outliner_gpu, fav_bar, asset_gpu, assets_panels, editors, anim_options,
               style, fav_bar, nav_gizmo, timeline_ext, graph_ext, nla_ext, driver_ext,
               requirements, pose_assets, requirements, pose_assets, clip_panels, graph_panels, ds_panels, dope_gp, edit_ops, surface_move, startup_save, graph_ext)

MODULES = (addon_discovery, modifiers_panel, outliner_panel, sculpt_popups, material_panel,
           render_view_panels, color_overlay, brush_shelf, tool_sidebar,
           expand, sculpt_panels, object_panels, mesh_panels, pose_panels,
           gp_panels, texture_panels, paint_panels, curve_panels,
           data_panels, sequencer_panels, clip_dope, viewport_ui, outliner_gpu,
           asset_gpu, pose_assets, assets_panels, editors, timeline_ext,
           anim_options, fav_bar, nla_ext, driver_ext, graph_panels,
           ds_panels, dope_gp, edit_ops, surface_move, startup_save, clip_panels)

MODULES = tuple(dict.fromkeys(MODULES))
# ----------------------------------------------------------------------
# Operators, menus, preferences
# ----------------------------------------------------------------------

class NOMAD_OT_stub(bpy.types.Operator):
    """Placeholder for features that are not connected yet."""
    bl_idname = "nomad.stub"
    bl_label = "Placeholder"
    bl_options = {'REGISTER'}

    message: bpy.props.StringProperty(default="")

    def execute(self, context):
        self.report({'INFO'}, f"{self.message}: coming soon")
        return {'FINISHED'}


class NOMAD_OT_toggle_overlays(bpy.types.Operator):
    """Toggle the viewport overlays."""
    bl_idname = "nomad.toggle_overlays"
    bl_label = "Overlays on/off"
    bl_options = {'REGISTER'}

    def execute(self, context):
        for area in context.screen.areas:
            if area.type == 'VIEW_3D':
                space = area.spaces.active
                space.overlay.show_overlays = not space.overlay.show_overlays
                area.tag_redraw()
        return {'FINISHED'}


class NOMAD_MT_modes(bpy.types.Menu):
    bl_idname = "NOMAD_MT_modes"
    bl_label = "Mode"

    # Use Blender's own mode icons rather than the generic mode_set icon.
    MODES = {
        'MESH': [
            ('OBJECT', "Object Mode", 'OBJECT_DATAMODE'),
            ('EDIT', "Edit Mode", 'EDITMODE_HLT'),
            ('SCULPT', "Sculpt Mode", 'SCULPTMODE_HLT'),
            ('VERTEX_PAINT', "Vertex Paint", 'VPAINT_HLT'),
            ('WEIGHT_PAINT', "Weight Paint", 'WPAINT_HLT'),
            ('TEXTURE_PAINT', "Texture Paint", 'TPAINT_HLT'),
        ],
        'ARMATURE': [
            ('OBJECT', "Object Mode", 'OBJECT_DATAMODE'),
            ('EDIT', "Edit Mode", 'EDITMODE_HLT'),
            ('POSE', "Pose Mode", 'POSE_HLT'),
        ],
        'CURVE': [
            ('OBJECT', "Object Mode", 'OBJECT_DATAMODE'),
            ('EDIT', "Edit Mode", 'EDITMODE_HLT'),
        ],
        'SURFACE': [
            ('OBJECT', "Object Mode", 'OBJECT_DATAMODE'),
            ('EDIT', "Edit Mode", 'EDITMODE_HLT'),
        ],
        'FONT': [
            ('OBJECT', "Object Mode", 'OBJECT_DATAMODE'),
            ('EDIT', "Edit Mode", 'EDITMODE_HLT'),
        ],
        'META': [
            ('OBJECT', "Object Mode", 'OBJECT_DATAMODE'),
            ('EDIT', "Edit Mode", 'EDITMODE_HLT'),
        ],
        'LATTICE': [
            ('OBJECT', "Object Mode", 'OBJECT_DATAMODE'),
            ('EDIT', "Edit Mode", 'EDITMODE_HLT'),
        ],
        'CURVES': [
            ('OBJECT', "Object Mode", 'OBJECT_DATAMODE'),
            ('SCULPT', "Sculpt Mode", 'SCULPTMODE_HLT'),
            ('EDIT', "Edit Mode", 'EDITMODE_HLT'),
        ],
        'POINTCLOUD': [
            ('OBJECT', "Object Mode", 'OBJECT_DATAMODE'),
            ('EDIT', "Edit Mode", 'EDITMODE_HLT'),
        ],
        'GREASEPENCIL': [
            ('OBJECT', "Object Mode", 'OBJECT_DATAMODE'),
            ('EDIT_GREASE_PENCIL', "Edit Mode", 'EDITMODE_HLT'),
            ('SCULPT_GREASE_PENCIL', "Sculpt Mode", 'SCULPTMODE_HLT'),
            ('PAINT_GREASE_PENCIL', "Draw Mode", 'GREASEPENCIL'),
            ('VERTEX_GREASE_PENCIL', "Vertex Paint", 'VPAINT_HLT'),
            ('WEIGHT_GREASE_PENCIL', "Weight Paint", 'WPAINT_HLT'),
        ],
        'GPENCIL': [
            ('OBJECT', "Object Mode", 'OBJECT_DATAMODE'),
            ('EDIT_GPENCIL', "Edit Mode", 'EDITMODE_HLT'),
            ('SCULPT_GPENCIL', "Sculpt Mode", 'SCULPTMODE_HLT'),
            ('PAINT_GPENCIL', "Draw Mode", 'GREASEPENCIL'),
            ('VERTEX_GPENCIL', "Vertex Paint", 'VPAINT_HLT'),
            ('WEIGHT_GPENCIL', "Weight Paint", 'WPAINT_HLT'),
        ],
    }

    def draw(self, context):
        layout = self.layout
        obj = context.active_object
        if obj is None:
            layout.label(text="No active object")
            return

        modes = self.MODES.get(obj.type)
        if modes is None:
            modes = [('OBJECT', "Object Mode", 'OBJECT_DATAMODE')]

        for mode, label, icon in modes:
            op = layout.operator("object.mode_set", text=label, icon=icon)
            op.mode = mode


class NOMAD_PT_panel(bpy.types.Panel):
    bl_label = "Tablet"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Tablet"

    def draw(self, context):
        layout = self.layout
        if context.scene.nomad_ui_active:
            layout.operator("nomad.toggle_off",
                            text="Exit Tablet Mode", icon='X')
        else:
            layout.operator("nomad.start",
                            text="Start Tablet Mode", icon='PLAY')



_LAYOUT_PREF_FIELDS = (
    "nomad_sidebar_left", "nomad_undo_pos",
    "nomad_nav_gizmo", "nomad_nav_gizmo_corner", "nomad_color_overlay",
    "nomad_picker_corner", "nomad_picker_palette", "nomad_fav_bar",
    "nomad_fav_side",
)


def _sync_layout_preferences(prefs, _context=None):
    """Mirror global add-on settings to legacy Scene properties."""
    for scene in bpy.data.scenes:
        for name in _LAYOUT_PREF_FIELDS:
            if hasattr(scene, name):
                try:
                    setattr(scene, name, getattr(prefs, name))
                except (AttributeError, TypeError, ValueError, RuntimeError):
                    pass


def _migrate_layout_preferences():
    """Import the previous file-local layout once, then make prefs authoritative."""
    entry = bpy.context.preferences.addons.get(__package__)
    if entry is None:
        return
    prefs = entry.preferences
    if not getattr(prefs, "layout_migrated", False):
        scene = bpy.context.scene
        legacy = {}
        if scene is not None:
            for name in _LAYOUT_PREF_FIELDS:
                if hasattr(scene, name):
                    legacy[name] = getattr(scene, name)
        # Capture first: update callbacks mirror values to all scenes.
        for name, value in legacy.items():
            setattr(prefs, name, value)
        prefs.layout_migrated = True
        _sync_layout_preferences(prefs)
        try:
            bpy.ops.wm.save_userpref()
        except (RuntimeError, AttributeError):
            pass
    else:
        _sync_layout_preferences(prefs)


class NomadPreferences(bpy.types.AddonPreferences):
    bl_idname = __package__

    autostart: bpy.props.BoolProperty(
        name="Start in tablet mode",
        description="Enter the tablet mode automatically when Blender "
                    "starts or a file is opened",
        default=False)
    tl_h_dope: bpy.props.FloatProperty(
        name="Dope Sheet", default=4.0, min=2.0, max=12.0,
        description="Height, as a multiple of the compact timeline")
    tl_h_graph: bpy.props.FloatProperty(
        name="Graph Editor", default=4.0, min=2.0, max=12.0,
        description="Height, as a multiple of the compact timeline")
    tl_h_nla: bpy.props.FloatProperty(
        name="NLA", default=4.0, min=2.0, max=12.0,
        description="Height, as a multiple of the compact timeline")
    tl_h_drivers: bpy.props.FloatProperty(
        name="Drivers", default=4.0, min=2.0, max=12.0,
        description="Height, as a multiple of the compact timeline")
    ui_scale_override: bpy.props.FloatProperty(
        name="Interface scale", default=0.0, min=0.0, max=8.0,
        description="Scale of the tablet interface. 0 = automatic: it "
                    "follows the DPI of the screen and Blender's "
                    "Resolution Scale, like Blender's own windows. Type a "
                    "value (for example 2.0) if the buttons look too small "
                    "or too large next to the native windows")
    asset_tile: bpy.props.IntProperty(
        name="Asset browser cell size", default=62, min=40, max=160,
        subtype='PIXEL',
        description="Size of the preview cells of the asset browser "
                    "(objects, materials, poses...)")
    brush_cell: bpy.props.FloatProperty(
        name="Brush browser cell size", default=5.0, min=3.0, max=10.0,
        description="Size of the thumbnails of the brush browser and the "
                    "favorites popup")

    # Global layout settings; Scene values below are compatibility mirrors.
    nomad_sidebar_left: bpy.props.BoolProperty(
        name="Tool Sidebar on Left", default=False,
        update=_sync_layout_preferences)
    nomad_undo_pos: bpy.props.EnumProperty(
        name="Undo / Redo Position", default='CENTER',
        items=[('CENTER', "Center", ""), ('LEFT', "Left", ""),
               ('RIGHT', "Right", "")],
        update=_sync_layout_preferences)
    nomad_nav_gizmo: bpy.props.BoolProperty(
        name="Navigate Gizmo", default=True,
        update=_sync_layout_preferences)
    nomad_nav_gizmo_corner: bpy.props.EnumProperty(
        name="Navigate Gizmo Position", default='TOP_RIGHT',
        items=[('TOP_RIGHT', "Top Right", ""), ('TOP_LEFT', "Top Left", "")],
        update=_sync_layout_preferences)
    nomad_color_overlay: bpy.props.BoolProperty(
        name="Color Picker", default=True,
        update=_sync_layout_preferences)
    nomad_picker_corner: bpy.props.EnumProperty(
        name="Color Picker Position", default='BOTTOM_RIGHT',
        items=[('BOTTOM_RIGHT', "Bottom Right", ""),
               ('BOTTOM_LEFT', "Bottom Left", ""),
               ('TOP_RIGHT', "Top Right", ""),
               ('TOP_LEFT', "Top Left", "")],
        update=_sync_layout_preferences)
    nomad_picker_palette: bpy.props.EnumProperty(
        name="Palette", default='BELOW',
        items=[('BELOW', "Below", ""), ('ABOVE', "Above", "")],
        update=_sync_layout_preferences)
    nomad_fav_bar: bpy.props.BoolProperty(
        name="Favorites Bar", default=False,
        update=_sync_layout_preferences)
    nomad_fav_side: bpy.props.EnumProperty(
        name="Favorites Position", default='BOTTOM',
        items=[('BOTTOM', "Bottom", ""), ('TOP', "Top", ""),
               ('LEFT', "Left", ""), ('RIGHT', "Right", "")],
        update=_sync_layout_preferences)
    layout_migrated: bpy.props.BoolProperty(
        name="Legacy layout migrated", default=False, options={'HIDDEN'})

    def draw(self, context):
        from . import requirements
        l = self.layout
        l.prop(self, "autostart")

        l.operator("nomad.save_startup", text="Save Tablet Preferences",
                   icon='FILE_TICK')
        box = l.box()
        box.label(text="Tablet interface layout")
        col = box.column(align=True)
        col.prop(self, "nomad_sidebar_left")
        col.separator()
        col.prop(self, "nomad_undo_pos", text="Undo / Redo")
        col.prop(self, "nomad_nav_gizmo", text="Navigate Gizmo")
        col.prop(self, "nomad_nav_gizmo_corner", text="Gizmo Position")
        col.separator()
        col.prop(self, "nomad_color_overlay", text="Color Picker")
        col.prop(self, "nomad_picker_corner", text="Picker Position")
        col.prop(self, "nomad_picker_palette", text="Palette")
        col.separator()
        col.prop(self, "nomad_fav_bar", text="Favorites Bar")
        col.prop(self, "nomad_fav_side", text="Favorites Position")

        box = l.box()
        box.label(text="Interface scale (0 = automatic)")
        box.prop(self, "ui_scale_override")
        box.label(text=f"In use: x{style.ui_scale():.2f}   "
                       f"(Blender: x{context.preferences.system.ui_scale:.2f})"
                  if hasattr(context.preferences.system, "ui_scale")
                  else f"In use: x{style.ui_scale():.2f}")

        box = l.box()
        box.label(text="Timeline editors height (x the compact timeline)")
        col = box.column(align=True)
        for name in ("tl_h_dope", "tl_h_graph", "tl_h_nla", "tl_h_drivers"):
            col.prop(self, name)

        box = l.box()
        box.label(text="Asset browsers")
        col = box.column(align=True)
        col.prop(self, "asset_tile")
        col.prop(self, "brush_cell")

        box = l.box()
        box.label(text="Required add-ons")
        for label, token in requirements.REQUIRED:
            row = box.row()
            if requirements.enabled(token):
                row.label(text=f"{label}: enabled", icon='CHECKMARK')
                continue
            row.alert = True
            row.label(text=f"{label} is not enabled", icon='ERROR')
            mod = requirements.module_name(token)
            if mod:
                row.alert = False
                op = row.operator("preferences.addon_enable", text="Enable")
                op.module = mod
            else:
                row.label(text="(not installed)")
        box.label(text="Without them, the related features are disabled "
                       "or hidden.")


CLASSES = (NomadPreferences, NOMAD_OT_stub, NOMAD_OT_toggle_overlays,
           modal.NOMAD_OT_modal, modal.NOMAD_OT_start,
           modal.NOMAD_OT_toggle_off, NOMAD_MT_modes, NOMAD_PT_panel)


_handle = None
_post_pending = [False]
_quad_log = [0]
_timers = []
_registered = False
_module_retry_counts = {}
_module_retry_timers = []
# State captured before Blender replaces the current .blend data/UI.
_load_state = {"active": False, "screen": None, "load_ui": None}
_pending_load = {"keep_active": False, "new_file": False}


# ----------------------------------------------------------------------
# Startup / load / save (nothing runs before the UI exists)
# ----------------------------------------------------------------------

def _ready():
    """True once Blender has a real window with a sized 3D viewport."""
    try:
        wm = bpy.context.window_manager
        if wm is None or not wm.windows:
            return False
        found = False
        for win in wm.windows:
            if win.screen is None:
                return False
            for a in win.screen.areas:
                if a.type == 'VIEW_3D':
                    r = next((r for r in a.regions
                              if r.type == 'WINDOW'), None)
                    if r is not None and r.width > 0 and r.height > 0:
                        found = True
        return found
    except Exception:
        return False


def _when_ready(fn, first=3.0, tries=240):
    count = [0]

    def _run():
        if safety.exiting():
            return None
        count[0] += 1
        if _ready():
            try:
                fn()
                return None
            except Exception:
                traceback.print_exc()
                # A sized viewport can exist before every Blender UI service
                # is ready. Retry transient callback failures instead of
                # silently abandoning addon initialization.
                return 0.5 if count[0] < tries else None
        return 0.5 if count[0] < tries else None
    _timers.append(_run)
    try:
        bpy.app.timers.register(_run, first_interval=first, persistent=True)
    except (RuntimeError, ValueError):
        pass


def _autostart_wanted():
    try:
        return bool(bpy.context.preferences.addons[
            __package__].preferences.autostart)
    except (KeyError, AttributeError):
        return False


def _start_modal():
    try:
        modal.start_deferred()
    except Exception as exc:
        print(f"NomadUI autostart: {exc!r}")


# The tablet mode does not start until the first click has been released
# (that click closes Blender's splash screen). Nothing else is considered.
_CLICKS = {'LEFTMOUSE', 'RIGHTMOUSE', 'MIDDLEMOUSE'}
_gate = {"click": False}         # True from register() until that click


def _start_after_wait():
    if not modal.running and _autostart_wanted():
        _start_modal()
    return None


class NOMAD_OT_wait_splash(bpy.types.Operator):
    """Passes every event through until the first click is released, then
    starts the tablet mode."""
    bl_idname = "nomad.wait_splash"
    bl_label = "Wait for the First Click"
    bl_options = {'INTERNAL'}

    def invoke(self, context, event):
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def modal(self, context, event):
        if safety.exiting() or not _gate["click"]:
            return {'CANCELLED', 'PASS_THROUGH'}
        if event.type not in _CLICKS or event.value != 'RELEASE':
            return {'PASS_THROUGH'}
        _gate["click"] = False
        try:
            bpy.app.timers.register(_start_after_wait, first_interval=0.3)
        except (RuntimeError, ValueError):
            pass
        return {'FINISHED', 'PASS_THROUGH'}


def _wait_for_click():
    try:
        win, area, region = sculpt_popups._view3d_override()
        if area is None:
            raise RuntimeError("no 3D View")
        with bpy.context.temp_override(window=win, area=area, region=region):
            bpy.ops.nomad.wait_splash('INVOKE_DEFAULT')
    except Exception as exc:
        print(f"NomadUI first-click wait: {exc!r}")
        _gate["click"] = False
        _start_modal()


def _remove_new_file_workspaces():
    """Keep the general workspace set lean in a new Tablet file."""
    targets = [ws for ws in bpy.data.workspaces
               if ws.name.casefold() in {"vfx", "video editing"}]
    if not targets:
        return
    fallback = next((ws for ws in bpy.data.workspaces
                     if ws not in targets and ws.name == "Layout"), None)
    if fallback is None:
        fallback = next((ws for ws in bpy.data.workspaces
                         if ws not in targets), None)
    for window in bpy.context.window_manager.windows:
        try:
            if window.workspace in targets and fallback is not None:
                window.workspace = fallback
        except (AttributeError, RuntimeError, TypeError):
            pass
    for workspace in targets:
        try:
            bpy.data.workspaces.remove(workspace, do_unlink=True)
        except (ReferenceError, RuntimeError, TypeError):
            try:
                bpy.data.workspaces.remove(workspace)
            except (ReferenceError, RuntimeError, TypeError):
                pass


def _post_load():
    """Restore Tablet after a file operation, once Blender's UI exists."""
    try:
        _migrate_layout_preferences()
    except Exception:
        traceback.print_exc()

    # The loaded file's scene flag is authoritative for Open with Load UI
    # and Recover. A preserved screen means Open was performed without Load UI.
    loaded_active = False
    try:
        loaded_active = any(
            getattr(sc, "nomad_ui_active", False) for sc in bpy.data.scenes)
    except Exception:
        pass
    keep_active = loaded_active or _pending_load["keep_active"]
    is_new_file = _pending_load["new_file"]
    _pending_load["keep_active"] = False
    _pending_load["new_file"] = False
    _load_state["active"] = False
    _load_state["screen"] = None
    _load_state["load_ui"] = None

    modal.running = False
    modal._want_exit = False
    try:
        for sc in bpy.data.scenes:
            sc.nomad_ui_active = False
    except Exception:
        pass

    viewport_ui.reset()
    try:
        brush_shelf.purge_all()
    except Exception as exc:
        print(f"NomadUI purge: {exc!r}")

    if is_new_file:
        _remove_new_file_workspaces()

    if keep_active:
        # A manually active Tablet session must resume immediately after a
        # file operation. The splash-click gate is only for Blender startup.
        _gate["click"] = False
        _start_modal()
    elif _autostart_wanted():
        if _gate["click"]:
            _wait_for_click()
        else:
            _start_modal()
    elif modal.any_fullscreen():
        modal.exit_fullscreen_deferred()

    # Release manual starts only after all post-load cleanup is complete.
    _post_pending[0] = False


def _schedule_post_load(first=0.1):
    if _post_pending[0]:
        return
    _post_pending[0] = True
    _when_ready(_post_load, first=first)


def _cancel_timers():
    for fn in _timers:
        try:
            bpy.app.timers.unregister(fn)
        except (ValueError, RuntimeError):
            pass
    _timers.clear()


def _cancel_module_retry_timers():
    for fn in _module_retry_timers:
        try:
            bpy.app.timers.unregister(fn)
        except (ValueError, RuntimeError):
            pass
    _module_retry_timers.clear()
    _module_retry_counts.clear()


def _register_module(mod, retry=True):
    """Register a module, retrying transient startup failures safely."""
    fn = getattr(mod, "register", None)
    if fn is None:
        return True
    try:
        fn()
        _module_retry_counts.pop(mod.__name__, None)
        return True
    except Exception:
        print(f"NomadUI: register failed in {mod.__name__}; will retry")
        traceback.print_exc()
        # A module may have registered some classes before failing. Roll back
        # that partial state before another attempt.
        cleanup = getattr(mod, "unregister", None)
        if cleanup is not None:
            try:
                cleanup()
            except Exception:
                traceback.print_exc()
        if retry and not safety.exiting():
            count = _module_retry_counts.get(mod.__name__, 0) + 1
            _module_retry_counts[mod.__name__] = count
            if count <= 5:
                def _retry(target=mod):
                    if safety.exiting():
                        return None
                    if _register_module(target, retry=False):
                        return None
                    attempts = _module_retry_counts.get(target.__name__, 0)
                    if attempts < 5:
                        _module_retry_counts[target.__name__] = attempts + 1
                        return 0.75
                    print(f"NomadUI: giving up registering {target.__name__}")
                    return None
                _module_retry_timers.append(_retry)
                try:
                    bpy.app.timers.register(_retry, first_interval=0.75,
                                            persistent=True)
                except (RuntimeError, ValueError):
                    pass
        return False


def _register_class_once(cls):
    """Avoid duplicate RNA registrations after an interrupted enable cycle."""
    existing = getattr(bpy.types, cls.__name__, None)
    if existing is cls:
        return
    if existing is not None:
        try:
            bpy.utils.unregister_class(existing)
        except (RuntimeError, TypeError):
            pass
    bpy.utils.register_class(cls)


@persistent
def _on_load_pre(*_args):
    """Remember Tablet and the current screen before Blender loads a file."""
    # Keep the explicit activation intent even if Blender has already
    # cancelled the modal operator while preparing to load the next file.
    active = bool(_load_state["active"] or modal.running)
    try:
        active = active or any(
            getattr(sc, "nomad_ui_active", False) for sc in bpy.data.scenes)
    except Exception:
        pass
    screen_ptr = None
    try:
        window = bpy.context.window
        if window is not None and window.screen is not None:
            screen_ptr = window.screen.as_pointer()
    except (AttributeError, ReferenceError, RuntimeError):
        pass
    # Read the Open File operator's Load UI option before Blender tears
    # down the operator context. This is more reliable than comparing screen
    # pointers, which can change when Tablet owns a maximized/fullscreen area.
    load_ui = None
    try:
        active_operator = bpy.context.active_operator
        if active_operator and active_operator.bl_idname == "WM_OT_open_mainfile":
            load_ui = bool(active_operator.load_ui)
    except (AttributeError, ReferenceError, RuntimeError):
        pass
    if load_ui is None:
        try:
            for operator in reversed(list(bpy.context.window_manager.operators)):
                if operator.bl_idname == "WM_OT_open_mainfile":
                    load_ui = bool(operator.load_ui)
                    break
        except (AttributeError, ReferenceError, RuntimeError, TypeError):
            pass

    _load_state["active"] = active
    _load_state["screen"] = screen_ptr
    _load_state["load_ui"] = load_ui
    # Latch the pre-load intent separately: File > New can trigger more than
    # one load handler, and the factory-startup callback may run after another
    # callback has already reset the transient load state.
    _pending_load["keep_active"] = (
        _pending_load["keep_active"] or active)


@persistent
def _on_load(*_args):
    modal.running = False
    modal._want_exit = False

    # If Blender kept the current screen, this was Open with Load UI disabled.
    # When Load UI is enabled, the incoming file's saved scene flag decides.
    same_screen = False
    try:
        window = bpy.context.window
        same_screen = (
            _load_state["screen"] is not None and
            window is not None and window.screen is not None and
            window.screen.as_pointer() == _load_state["screen"])
    except (AttributeError, ReferenceError, RuntimeError):
        pass
    load_ui = _load_state.get("load_ui")
    _pending_load["keep_active"] = bool(
        _pending_load["keep_active"] or
        (_load_state["active"] and
         (load_ui is False or (load_ui is None and same_screen))))

    filepath = str(_args[0]) if _args else ""
    if filepath and filepath.replace("\\", "/").rsplit("/", 1)[-1].casefold() in {
            "startup.blend", "factory-startup.blend"}:
        _pending_load["new_file"] = True
        _pending_load["keep_active"] = _load_state["active"]

    if _gate["click"]:
        _schedule_post_load(first=1.5)
        return
    _cancel_timers()
    _post_pending[0] = False
    _schedule_post_load(first=1.5)


@persistent
def _on_factory_startup(*_args):
    """File > New may load Blender's factory startup workspace set."""
    _pending_load["new_file"] = True
    _pending_load["keep_active"] = (
        _pending_load["keep_active"] or _load_state["active"])
    modal.running = False
    modal._want_exit = False
    _cancel_timers()
    _post_pending[0] = False
    _schedule_post_load(first=1.5)


@persistent
def _on_save_pre(*_args):
    """Never write the hidden overlays / temporary brushes into a file."""
    try:
        viewport_ui.restore_native(bpy.context)
        brush_shelf.purge_all()
    except Exception:
        pass


@persistent
def _on_save_post(*_args):
    if modal.running and not safety.exiting():
        try:
            viewport_ui.hide_native(bpy.context)
        except Exception:
            pass



# ----------------------------------------------------------------------
# Drawing
# ----------------------------------------------------------------------

def _guard(fn):
    try:
        fn()
    except Exception:
        traceback.print_exc()


def _draw_all():
    """Draw handler: top bar, bars, pickers, browsers (scaled). In Quad
    View each of the 4 regions draws the whole UI shifted by its own
    offset, so every region shows only its part of one continuous UI."""
    if safety.exiting():
        return
    ctx = bpy.context
    area = ctx.area
    if not area or area.type != 'VIEW_3D':
        return
    if not getattr(ctx.scene, "nomad_ui_active", False) or not modal.running:
        return
    regs = [r for r in area.regions if r.type == 'WINDOW']
    if not regs:
        return

    s = style.ui_scale()
    drawing.SCALE = s                    # crisp text at any DPI (drawing.py)
    ox = oy = 0.0
    if len(regs) > 1:
        ux, uy, uw, uh = style.union(regs)
        w, h = uw / s, uh / s
        here = ctx.region
        if here is not None:
            ox, oy = here.x - ux, here.y - uy
        if _quad_log[0] < 4:
            _quad_log[0] += 1
            print(f"NomadUI quad draw: region=({here.x},{here.y},"
                  f"{here.width},{here.height}) union=({ux},{uy},{uw},{uh}) "
                  f"viewport={tuple(gpu.state.viewport_get())}")
    else:
        w, h = regs[0].width / s, regs[0].height / s
    mx, my = panels.mouse               # already in scaled units (modal)
    panels.hover_tip = None

    gpu.state.blend_set('ALPHA')
    gpu.state.depth_test_set('NONE')
    gpu.matrix.push()
    try:
        gpu.matrix.translate((-ox, -oy))
        gpu.matrix.scale((s, s))
        _guard(top_bar.draw)
        for fn in (lambda: style.draw_groups(ctx, w, h),
                   lambda: viewport_ui.draw_info(ctx, w, h),
                   lambda: panels.draw_bottom(ctx, w, h, mx, my),
                   lambda: panels.draw_side(ctx, w, h, mx, my),
                   lambda: color_overlay.draw(ctx, w, h, mx, my),
                   lambda: fav_bar.draw(ctx, w, h, mx, my),
                   lambda: asset_gpu.draw(ctx, w, h, mx, my),
                   lambda: outliner_gpu.draw(ctx, w, h, mx, my),
                   lambda: edit_ops.draw(ctx, w, h),
                   lambda: viewport_ui.draw_tooltip(ctx, w, h, mx, my)):
            _guard(fn)
    finally:
        gpu.matrix.pop()
        drawing.SCALE = 1.0              # other draw handlers do not scale
    gpu.state.blend_set('NONE')


# ----------------------------------------------------------------------
# Register
# ----------------------------------------------------------------------

def register():
    global _handle, _registered
    if _registered:
        return

    if not hasattr(bpy.types.Scene, "nomad_ui_active"):
        bpy.types.Scene.nomad_ui_active = bpy.props.BoolProperty(default=False)
    if not hasattr(bpy.types.Scene, "nomad_scrub_visible"):
        bpy.types.Scene.nomad_scrub_visible = bpy.props.BoolProperty(
            default=False)
    if not hasattr(bpy.types.Scene, "nomad_color_overlay"):
        bpy.types.Scene.nomad_color_overlay = bpy.props.BoolProperty(
            name="Color Picker", default=True)
    if not hasattr(bpy.types.Scene, "nomad_nav_gizmo"):
        bpy.types.Scene.nomad_nav_gizmo = bpy.props.BoolProperty(
            name="Navigate Gizmo", default=True)
    if not hasattr(bpy.types.Scene, "nomad_fav_bar"):
        bpy.types.Scene.nomad_fav_bar = bpy.props.BoolProperty(
            name="Favorites Bar", default=False)
    if not hasattr(bpy.types.Scene, "nomad_undo_pos"):
        bpy.types.Scene.nomad_undo_pos = bpy.props.EnumProperty(
            name="Undo / Redo Position", default='CENTER',
            description="Where the Undo / Redo pill sits at the bottom",
            items=[('CENTER', "Center", ""), ('LEFT', "Left", ""),
                   ('RIGHT', "Right", "")])
    if not hasattr(bpy.types.Scene, "nomad_nav_gizmo_corner"):
        bpy.types.Scene.nomad_nav_gizmo_corner = bpy.props.EnumProperty(
            name="Navigate Gizmo Position", default='TOP_RIGHT',
            description="Top corner of the viewport for the navigation gizmo",
            items=[('TOP_RIGHT', "Top Right", ""), ('TOP_LEFT', "Top Left", "")])
    for cls in CLASSES + (NOMAD_OT_wait_splash,):
        _register_class_once(cls)

    for mod in MODULES:
        _register_module(mod)

    if _handle is None:
        _handle = bpy.types.SpaceView3D.draw_handler_add(
            _draw_all, (), 'WINDOW', 'POST_PIXEL')

    for handlers, callback in (
            (bpy.app.handlers.load_pre, _on_load_pre),
            (bpy.app.handlers.load_post, _on_load),
            (bpy.app.handlers.load_factory_startup_post, _on_factory_startup),
            (bpy.app.handlers.save_pre, _on_save_pre),
            (bpy.app.handlers.save_post, _on_save_post)):
        if callback not in handlers:
            handlers.append(callback)
    _gate["click"] = True
    _schedule_post_load(first=0.1)
    # UI-dependent wrappers must be installed only after Blender has created
    # a real, sized viewport. This avoids startup timing failures.
    _when_ready(style.install, first=0.5, tries=120)
    _registered = True


def unregister():
    global _handle, _registered

    if safety.quitting():
        return          # Blender is closing: touch nothing at all

    _cancel_timers()
    _cancel_module_retry_timers()
    _post_pending[0] = False

    for lst, fn in ((bpy.app.handlers.load_pre, _on_load_pre),
                    (bpy.app.handlers.load_post, _on_load),
                    (bpy.app.handlers.load_factory_startup_post, _on_factory_startup),
                    (bpy.app.handlers.save_pre, _on_save_pre),
                    (bpy.app.handlers.save_post, _on_save_post)):
        if fn in lst:
            lst.remove(fn)



    if _handle:
        try:
            bpy.types.SpaceView3D.draw_handler_remove(_handle, 'WINDOW')
        except (ValueError, RuntimeError):
            pass
        _handle = None

    was_running = modal.running
    try:
        for sc in bpy.data.scenes:
            sc.nomad_ui_active = False
    except Exception:
        pass
    modal.running = False
    try:
        viewport_ui.restore_native(bpy.context)
    except Exception:
        pass
    if was_running or modal.any_fullscreen():
        modal.exit_fullscreen_deferred()

    for mod in reversed(MODULES):
        fn = getattr(mod, "unregister", None)
        if fn is None:
            continue
        try:
            fn()
        except Exception:
            traceback.print_exc()

    try:
        drawing.free_offscreens()
    except Exception:
        pass
    try:
        from . import icons
        icons.free_ui_icons()
    except Exception:
        pass
    for cls in reversed(CLASSES + (NOMAD_OT_wait_splash,)):
        try:
            bpy.utils.unregister_class(cls)
        except RuntimeError:
            pass
    _registered = False
    for name in ("nomad_ui_active", "nomad_scrub_visible",
                 "nomad_color_overlay", "nomad_nav_gizmo",
                 "nomad_fav_bar", "nomad_undo_pos",
                 "nomad_nav_gizmo_corner"):
        if hasattr(bpy.types.Scene, name):
            delattr(bpy.types.Scene, name)


if __name__ == "__main__":
    register()