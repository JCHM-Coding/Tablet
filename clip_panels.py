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





CLASSES = (NOMAD_PT_clip_dope, NOMAD_PT_clip_render, NOMAD_PT_clip_output)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(CLASSES):
        try:
            bpy.utils.unregister_class(cls)
        except RuntimeError:
            pass