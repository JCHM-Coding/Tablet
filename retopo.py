# RetopoFlow tools as a popup of the secondary sidebar (retopo.py).
import bpy

RF_TOOLS = (
    ("retopoflow.polypen", "PolyPen"),
    ("retopoflow.polystrips", "PolyStrips"),
    ("retopoflow.strokes", "Strokes"),
    ("retopoflow.contours", "Contours"),
    ("retopoflow.patches", "Patches"),
    ("retopoflow.tweak", "Tweak Brush"),
    ("retopoflow.relax", "Relax Brush"),
)


class NOMAD_PT_retopo(bpy.types.Panel):
    bl_label = "RetopoFlow"
    bl_idname = "NOMAD_PT_retopo"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'WINDOW'

    def draw(self, context):
        l = self.layout
        l.ui_units_x = 8
        try:
            from .tool_sidebar import _active_idname
            active = _active_idname(context)
        except Exception:
            active = None
        for tid, label in RF_TOOLS:
            row = l.row()
            row.scale_y = 1.4
            row.operator("nomad.tool_set", text=label,
                         depress=(active == tid)).name = tid


CLASSES = (NOMAD_PT_retopo,)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(CLASSES):
        try:
            bpy.utils.unregister_class(cls)
        except RuntimeError:
            pass