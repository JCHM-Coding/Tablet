"""File > Defaults > "Save Startup File (Tablet Mode)".

The add-on being enabled and its "Start in tablet mode" setting are user
PREFERENCES: they are not stored in a startup file. This entry does the three
things that make Blender open straight into the tablet mode:
  1. turns "Start in tablet mode" on,
  2. saves the preferences (so that the add-on stays enabled with it),
  3. saves the current file as the startup file, leaving the tablet mode for a
     moment so that the file is saved with Blender's normal layout (a file
     saved while the area is in fullscreen would open that way)."""

import bpy


class NOMAD_OT_save_startup(bpy.types.Operator):
    bl_idname = "nomad.save_startup"
    bl_label = "Save Startup File (Tablet Mode)"
    bl_description = ("Turn on 'Start in tablet mode', save the preferences "
                      "and save this file as the startup file")

    def execute(self, context):
        from . import modal
        entry = context.preferences.addons.get(__package__)
        if entry is None:
            self.report({'ERROR'}, "The add-on is not enabled")
            return {'CANCELLED'}
        entry.preferences.autostart = True
        try:
            bpy.ops.wm.save_userpref()
        except RuntimeError as exc:
            self.report({'WARNING'}, f"Preferences not saved: {exc}")
        was_running = modal.running
        if was_running:
            modal.restore_ui(context)          # normal layout for the file

        def _save():
            try:
                from .sculpt_popups import _view3d_override
                win, area, region = _view3d_override()
                if win is not None:
                    with bpy.context.temp_override(window=win, area=area,
                                                   region=region):
                        bpy.ops.wm.save_homefile()
                else:
                    bpy.ops.wm.save_homefile()
                print("NomadUI: startup file saved (tablet mode on start)")
            except RuntimeError as exc:
                print(f"NomadUI: startup file not saved: {exc}")
            if was_running:
                modal.start_deferred(0.3)      # back to the tablet mode
            return None
        bpy.app.timers.register(_save, first_interval=1.2 if was_running
                                else 0.1)
        self.report({'INFO'}, "Saving the startup file...")
        return {'FINISHED'}


def _menu(self, context):
    self.layout.separator()
    self.layout.operator("nomad.save_startup", icon='FILE_TICK')


def register():
    bpy.utils.register_class(NOMAD_OT_save_startup)
    menu = getattr(bpy.types, "TOPBAR_MT_file_defaults", None)
    if menu is None:
        print("NomadUI: TOPBAR_MT_file_defaults not found")
        return
    try:
        menu.append(_menu)
    except (AttributeError, RuntimeError) as exc:
        print(f"NomadUI: file menu: {exc!r}")


def unregister():
    menu = getattr(bpy.types, "TOPBAR_MT_file_defaults", None)
    if menu is not None:
        try:
            menu.remove(_menu)
        except (AttributeError, ValueError, RuntimeError):
            pass
    try:
        bpy.utils.unregister_class(NOMAD_OT_save_startup)
    except RuntimeError:
        pass