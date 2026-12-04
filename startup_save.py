"""Save Tablet's global add-on preferences without changing startup.blend."""
import bpy


class NOMAD_OT_save_startup(bpy.types.Operator):
    bl_idname = "nomad.save_startup"
    bl_label = "Save Tablet Preferences"
    bl_description = "Save Tablet preferences only; do not modify Blender's startup file"
    bl_options = {'INTERNAL'}

    def execute(self, context):
        try:
            bpy.ops.wm.save_userpref()
        except (RuntimeError, AttributeError) as exc:
            self.report({'ERROR'}, f"Could not save preferences: {exc}")
            return {'CANCELLED'}
        self.report({'INFO'}, "Tablet preferences saved")
        return {'FINISHED'}


def register():
    bpy.utils.register_class(NOMAD_OT_save_startup)


def unregister():
    try:
        bpy.utils.unregister_class(NOMAD_OT_save_startup)
    except RuntimeError:
        pass
