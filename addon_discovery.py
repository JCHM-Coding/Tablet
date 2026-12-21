"""Discover enabled add-on tools and View 3D sidebar panels for Tablet.

The registry is read dynamically so add-ons installed or enabled later are
picked up without maintaining a hard-coded integration list.
"""
import addon_utils
import bpy


def _walk_subclasses(base):
    seen = set()
    stack = list(base.__subclasses__())
    while stack:
        cls = stack.pop()
        if cls in seen:
            continue
        seen.add(cls)
        yield cls
        try:
            stack.extend(cls.__subclasses__())
        except TypeError:
            pass


def _addon_records():
    enabled = set()
    try:
        enabled = set(bpy.context.preferences.addons.keys())
    except (AttributeError, RuntimeError):
        return []
    records = []
    try:
        modules = addon_utils.modules()
    except Exception:
        modules = ()
    for module in modules:
        name = getattr(module, "__name__", "")
        if name not in enabled:
            continue
        info = getattr(module, "bl_info", {}) or {}
        label = str(info.get("name") or name.rsplit(".", 1)[-1])
        records.append((name, label))
    # Extension modules may be enabled under a nested identifier. Keep
    # their exact enabled module names as a fallback.
    known = {name for name, _label in records}
    for name in sorted(enabled - known):
        records.append((name, name.rsplit(".", 1)[-1].replace("_", " ").title()))
    return records


def _owner(module_name, records):
    matches = [(name, label) for name, label in records
               if module_name == name or module_name.startswith(name + ".")]
    return max(matches, key=lambda item: len(item[0])) if matches else None


def _groups(kind):
    records = _addon_records()
    groups = {}
    base = bpy.types.Panel if kind == "panels" else bpy.types.WorkSpaceTool
    for cls in _walk_subclasses(base):
        module_name = getattr(cls, "__module__", "")
        owner = _owner(module_name, records)
        if owner is None:
            continue
        if kind == "panels":
            if (getattr(cls, "bl_space_type", "") != 'VIEW_3D'
                    or getattr(cls, "bl_region_type", "") != 'UI'
                    or not getattr(cls, "bl_category", "")):
                continue
            ident = getattr(cls, "bl_idname", "")
            label = getattr(cls, "bl_label", "") or ident
            if not ident or not label:
                continue
            item = (str(label), str(ident), str(getattr(
                cls, "bl_category", "")))
        else:
            if getattr(cls, "bl_space_type", "") != 'VIEW_3D':
                continue
            ident = getattr(cls, "bl_idname", "")
            label = getattr(cls, "bl_label", "") or ident
            if not ident or not label or ident.startswith("builtin."):
                continue
            item = (str(label), str(ident),
                    str(getattr(cls, "bl_context_mode", ""))
                    )
        groups.setdefault(owner, {})[item[1]] = item
    result = []
    for owner, items in groups.items():
        ordered = sorted(items.values(), key=lambda item: item[0].casefold())
        if ordered:
            result.append((owner[1], owner[0], ordered))
    return sorted(result, key=lambda item: item[0].casefold())


def sidebar_groups():
    return _groups("panels")


def tool_groups():
    return _groups("tools")


def has_sidebar_panels():
    return bool(sidebar_groups())


class NOMAD_OT_open_addon_panel(bpy.types.Operator):
    bl_idname = "nomad.open_addon_panel"
    bl_label = "Open Add-on Panel"
    bl_options = {'INTERNAL'}

    panel_id: bpy.props.StringProperty()

    def execute(self, context):
        panel_id = self.panel_id

        def _run():
            try:
                bpy.ops.wm.call_panel('INVOKE_DEFAULT', name=panel_id,
                                      keep_open=True)
            except (RuntimeError, AttributeError) as exc:
                print(f"Tablet add-on panel {panel_id}: {exc}")
            return None

        try:
            bpy.app.timers.register(_run, first_interval=0.01)
        except RuntimeError:
            return {'CANCELLED'}
        return {'FINISHED'}


class NOMAD_MT_addon_panels(bpy.types.Menu):
    bl_idname = "NOMAD_MT_addon_panels"
    bl_label = "Add-ons"

    def draw(self, context):
        layout = self.layout
        groups = sidebar_groups()
        if not groups:
            layout.label(text="No add-on sidebar panels", icon='INFO')
            return
        for addon_name, _module, panels in groups:
            layout.label(text=addon_name, icon='PLUGIN')
            for label, panel_id, category in panels:
                op = layout.operator("nomad.open_addon_panel",
                                     text=f"{label}  ·  {category}",
                                     icon='PANEL_CLOSE')
                op.panel_id = panel_id
            layout.separator()


def _draw_q_addon_tools(self, context):
    groups = tool_groups()
    if not groups:
        return
    layout = self.layout
    layout.separator()
    layout.label(text="Add-on Tools", icon='PLUGIN')
    for addon_name, _module, tools in groups:
        available = [item for item in tools
                     if not item[2] or item[2] in {
                         context.mode, 'OBJECT' if context.mode == 'OBJECT'
                         else context.mode}]
        if not available:
            continue
        layout.label(text=addon_name, icon='TOOL_SETTINGS')
        for label, tool_id, _mode in available:
            op = layout.operator("wm.tool_set_by_id", text=label,
                                 icon='TOOL_SETTINGS')
            op.name = tool_id
            op.space_type = 'VIEW_3D'
        layout.separator()


CLASSES = (NOMAD_OT_open_addon_panel, NOMAD_MT_addon_panels)


def register():
    for cls in CLASSES:
        try:
            bpy.utils.register_class(cls)
        except RuntimeError:
            pass
    menu = getattr(bpy.types, "SCREEN_MT_user_menu", None)
    if menu is not None:
        try:
            menu.append(_draw_q_addon_tools)
        except Exception as exc:
            print(f"Tablet add-on Q menu: {exc}")


def unregister():
    menu = getattr(bpy.types, "SCREEN_MT_user_menu", None)
    if menu is not None:
        try:
            menu.remove(_draw_q_addon_tools)
        except Exception:
            pass
    for cls in reversed(CLASSES):
        try:
            bpy.utils.unregister_class(cls)
        except RuntimeError:
            pass
