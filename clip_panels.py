# Movie Clip Editor: what the Video Sequencer got.
#   - a "Render" tab in the sidebar (N panel) with Render and Output,
#   - a button (header and sidebar) that turns on the Dope Sheet that the 3D
#     view uses (clip_dope.py).
# The editor itself is swapped in by editors.py ("Movie Clip Editor" and
# "Mask Editor" in the Editors popup, with the "back to 3D" button).
import bpy

from .sequencer_panels import _native


class NOMAD_PT_clip_dope(bpy.types.Panel):
    bl_label = "Dope Sheet"
    bl_idname = "NOMAD_PT_clip_dope"
    bl_space_type = 'CLIP_EDITOR'
    bl_region_type = 'UI'
    bl_category = "Render"

    def draw(self, context):
        l = self.layout
        row = l.row()
        row.scale_y = 1.4
        row.prop(context.scene, "nomad_clip_dope", text="Dope Sheet",
                 toggle=True, icon='ACTION')


class NOMAD_PT_clip_render(bpy.types.Panel):
    bl_label = "Render"
    bl_idname = "NOMAD_PT_clip_render"
    bl_space_type = 'CLIP_EDITOR'
    bl_region_type = 'UI'
    bl_category = "Render"

    def draw(self, context):
        l = self.layout
        l.use_property_split = True
        l.prop(context.scene.render, "engine", text="Engine")
        if not _native(l, context, "render", (("Film",),
                                              ("Color Management",))):
            l.label(text="Film / Color Management not found", icon='INFO')


class NOMAD_PT_clip_output(bpy.types.Panel):
    bl_label = "Output"
    bl_idname = "NOMAD_PT_clip_output"
    bl_space_type = 'CLIP_EDITOR'
    bl_region_type = 'UI'
    bl_category = "Render"
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        l = self.layout
        l.use_property_split = True
        drew = _native(l, context, "output", (
            ("Format",), ("Frame Range",), ("Stereoscopy",), ("Output",),
            ("Metadata",), ("Post Processing",)))
        drew = _native(l, context, "scene", (("Audio",),)) or drew
        if not drew:
            l.label(text="Output panels not found", icon='INFO')





# Clip Editor equivalents of the Dope Sheet popups. The source panels are
# VIEW_3D/WINDOW panels and cannot be invoked when that editor replaces the
# viewport.
_POPUP_SOURCES = (
    "NOMAD_PT_ds_action", "NOMAD_PT_ds_slot", "NOMAD_PT_ds_side",
    "NOMAD_PT_ds_mode", "NOMAD_PT_ds_view", "NOMAD_PT_ds_key",
    "NOMAD_PT_ds_pivot", "NOMAD_PT_ds_snap", "NOMAD_PT_ds_prop",
    "NOMAD_PT_gr_select", "NOMAD_PT_gr_marker", "NOMAD_PT_gr_channel",
    "NOMAD_PT_gr_filters", "NOMAD_PT_tl_search", "NOMAD_PT_tl_filters",
)
_POPUP_IDS = {}
_POPUP_CLASSES = []


def register_dope_popups():
    for source_name in _POPUP_SOURCES:
        source = getattr(bpy.types, source_name, None)
        if source is None:
            print(f"NomadUI Clip Dope Sheet: missing panel {source_name}")
            continue
        popup_id = "NOMAD_CLIP_PT_" + source_name.removeprefix("NOMAD_PT_")
        if hasattr(bpy.types, popup_id):
            _POPUP_IDS[source_name] = popup_id
            continue
        attrs = {
            "bl_label": source.bl_label, "bl_idname": popup_id,
            "bl_space_type": 'CLIP_EDITOR', "bl_region_type": 'WINDOW',
            "draw": source.draw,
        }
        if hasattr(source, "bl_options"):
            attrs["bl_options"] = source.bl_options
        cls = type(popup_id, (bpy.types.Panel,), attrs)
        try:
            bpy.utils.register_class(cls)
        except (RuntimeError, ValueError) as exc:
            print(f"NomadUI Clip Dope Sheet: {popup_id}: {exc}")
            continue
        _POPUP_IDS[source_name] = popup_id
        _POPUP_CLASSES.append(cls)


def open_dope_popup(source_name):
    popup_id = _POPUP_IDS.get(source_name)
    if popup_id is None:
        print(f"NomadUI Clip Dope Sheet: popup unavailable: {source_name}")
        return

    def _run():
        C = bpy.context
        for win in C.window_manager.windows:
            for area in win.screen.areas:
                if area.type != 'CLIP_EDITOR':
                    continue
                region = next((r for r in area.regions
                               if r.type == 'WINDOW'), None)
                if region is None:
                    continue
                try:
                    from . import top_bar
                    with C.temp_override(window=win, screen=win.screen,
                                         area=area, region=region):
                        top_bar._clip_ctx[0] = True
                        try:
                            bpy.ops.wm.call_panel(
                                'INVOKE_DEFAULT', name=popup_id,
                                keep_open=True)
                        finally:
                            top_bar._clip_ctx[0] = False
                except (RuntimeError, AttributeError, ReferenceError) as exc:
                    print(f"NomadUI Clip Dope Sheet popup {popup_id}: {exc}")
                return None
        print("NomadUI Clip Dope Sheet: no visible Movie Clip Editor area")
        return None

    try:
        bpy.app.timers.register(_run, first_interval=0.01)
    except (RuntimeError, ValueError):
        pass


CLASSES = (NOMAD_PT_clip_dope, NOMAD_PT_clip_render, NOMAD_PT_clip_output)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    register_dope_popups()


def unregister():
    for cls in reversed(_POPUP_CLASSES):
        try:
            bpy.utils.unregister_class(cls)
        except RuntimeError:
            pass
    _POPUP_CLASSES.clear()
    _POPUP_IDS.clear()
    for cls in reversed(CLASSES):
        try:
            bpy.utils.unregister_class(cls)
        except RuntimeError:
            pass
