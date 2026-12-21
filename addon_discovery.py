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

    # Blender Extensions may expose an enabled identifier which is not
    # returned by addon_utils.modules() on every Blender version.
    known = {name for name, _label in records}
    for name in sorted(enabled - known):
        records.append((name, name.rsplit(".", 1)[-1].replace("_", " ").title()))
    return records


def _owner(module_name, records):
    # Prefer the full registered module name. Blender Extensions can expose
    # their enabled id as "bl_ext.<repo>.<addon>" while classes inside the
    # extension report a shorter module path such as "<addon>.panels".
    matches = [(name, label) for name, label in records
               if module_name == name or module_name.startswith(name + ".")]
    if matches:
        return max(matches, key=lambda item: len(item[0]))

    module_root = module_name.split(".", 1)[0]
    aliases = [(name, label) for name, label in records
               if module_root == name.rsplit(".", 1)[-1]]
    # Do not guess if two enabled add-ons have the same short module name.
    return aliases[0] if len(aliases) == 1 else None


def _sidebar_panel_candidates():
    candidates = []
    for cls in _walk_subclasses(bpy.types.Panel):
        if (getattr(cls, "bl_space_type", "") != 'VIEW_3D'
                or getattr(cls, "bl_region_type", "") != 'UI'
                or not getattr(cls, "bl_category", "")):
            continue
        rna = getattr(cls, "bl_rna", None)
        ident = (getattr(cls, "bl_idname", "")
                 or getattr(rna, "identifier", "")
                 or getattr(cls, "__name__", ""))
        candidates.append((
            str(getattr(cls, "__module__", "")),
            str(ident),
            str(getattr(cls, "bl_label", "") or ""),
            str(getattr(cls, "bl_category", "")),
        ))
    return sorted(candidates, key=lambda item: (item[0], item[1]))


def _groups(kind):
    records = _addon_records()
    groups = {}
    base = bpy.types.Panel if kind == "panels" else bpy.types.WorkSpaceTool

    for cls in _walk_subclasses(base):
        owner = _owner(getattr(cls, "__module__", ""), records)
        if owner is None:
            continue

        # These integrations are intentionally excluded from Tablet.
        # RetopoFlow currently fails during tool activation in Blender 5.4;
        # BoxCutter and HardOps were removed after integration problems.
        addon_id = owner[0].rsplit(".", 1)[-1].casefold()
        if addon_id in {"retopoflow", "boxcutter", "hardops"}:
            continue

        if kind == "panels":
            # Tablet has its own UI, and Ucupaint keeps its dedicated
            # integration. Neither should be duplicated in the Add-ons menu.
            if addon_id in {"tablet", "ucupaint"}:
                continue
            if (getattr(cls, "bl_space_type", "") != 'VIEW_3D'
                    or getattr(cls, "bl_region_type", "") != 'UI'
                    or not getattr(cls, "bl_category", "")):
                continue
            label = str(getattr(cls, "bl_label", "") or "").strip()
            category = str(getattr(cls, "bl_category", "") or "").strip()
            # glTF Material Variants is a panel, not a standalone N-panel tab.
            if (addon_id == "io_scene_gltf2"
                    and label.casefold() == "gltf material variants"):
                continue
            rna = getattr(cls, "bl_rna", None)
            ident = (getattr(cls, "bl_idname", "")
                     or getattr(rna, "identifier", "")
                     or getattr(cls, "__name__", ""))
            label = label or str(ident)
            if not ident or not label or not category:
                continue
            item = (label, str(ident), category)
        else:
            if getattr(cls, "bl_space_type", "") != 'VIEW_3D':
                continue
            ident = getattr(cls, "bl_idname", "")
            label = getattr(cls, "bl_label", "") or ident
            if not ident or not label or ident.startswith("builtin."):
                continue
            item = (str(label), str(ident),
                    str(getattr(cls, "bl_context_mode", "") or ""))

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


def _mode_matches(tool_mode, current_mode):
    """Treat tools without a declared mode as available in every mode."""
    if not tool_mode:
        return True
    return tool_mode == current_mode


def _draw_q_addon_tools(self, context):
    groups = tool_groups()
    layout = self.layout
    layout.separator()
    layout.label(text="Add-on Tools", icon='PLUGIN')

    if not groups:
        layout.label(text="No add-on toolbar tools detected", icon='INFO')
    else:
        seen_tool_ids = set()
        for addon_name, _module, tools in groups:
            available = [
                item for item in tools
                if _mode_matches(item[2], context.mode)
                and item[1] not in seen_tool_ids
            ]
            if not available:
                continue

            layout.label(text=addon_name, icon='TOOL_SETTINGS')
            for label, tool_id, _mode in available:
                seen_tool_ids.add(tool_id)
                op = layout.operator("wm.tool_set_by_id", text=label,
                                     icon='TOOL_SETTINGS')
                op.name = tool_id
                op.space_type = 'VIEW_3D'
            layout.separator()

    layout.separator()
    layout.operator(NOMAD_OT_addon_diagnostics.bl_idname,
                    text="Discovery Diagnostics...", icon='INFO')


class NOMAD_MT_quick_favorites(bpy.types.Menu):
    """Tablet Q menu: native Quick Favorites plus discovered add-on tools."""
    bl_idname = "NOMAD_MT_quick_favorites"
    bl_label = "Quick Favorites"

    def draw(self, context):
        layout = self.layout
        layout.operator("wm.call_menu", text="Quick Favorites").name = "SCREEN_MT_user_menu"
        layout.separator()
        _draw_q_addon_tools(self, context)


class NOMAD_OT_addon_diagnostics(bpy.types.Operator):
    """Show which enabled add-on panels and toolbar tools Tablet discovers."""
    bl_idname = "nomad.addon_discovery_diagnostics"
    bl_label = "Tablet: Add-on Discovery Diagnostics"

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self, width=720)

    def _snapshot(self):
        return _addon_records(), sidebar_groups(), tool_groups()

    def draw(self, context):
        layout = self.layout
        addons, panels, tools = self._snapshot()
        panel_count = sum(len(items) for _label, _module, items in panels)
        tool_count = sum(len(items) for _label, _module, items in tools)

        col = layout.column(align=True)
        col.label(text=f"Enabled add-ons recognized: {len(addons)}", icon='PLUGIN')
        col.label(text=f"Sidebar panels detected: {panel_count}", icon='PANEL_CLOSE')
        col.label(text=f"Toolbar tools detected: {tool_count}", icon='TOOL_SETTINGS')

        box = layout.box()
        box.label(text="Sidebar panels", icon='PANEL_CLOSE')
        if not panels:
            box.label(text="No add-on sidebar panels detected", icon='INFO')
        for addon_label, module, items in panels:
            group = box.column(align=True)
            group.label(text=f"{addon_label}  [{module}]", icon='PLUGIN')
            for label, panel_id, category in items:
                group.label(text=f"{label}  ·  {category}  ({panel_id})")

        box = layout.box()
        box.label(text="Toolbar tools", icon='TOOL_SETTINGS')
        if not tools:
            box.label(text="No add-on toolbar tools detected", icon='INFO')
        for addon_label, module, items in tools:
            group = box.column(align=True)
            group.label(text=f"{addon_label}  [{module}]", icon='PLUGIN')
            for label, tool_id, mode in items:
                suffix = f"  ·  {mode}" if mode else ""
                group.label(text=f"{label}{suffix}  ({tool_id})")

        box = layout.box()
        box.label(text="Enabled add-on modules")
        if not addons:
            box.label(text="No enabled add-on modules found", icon='INFO')
        for module, label in addons:
            box.label(text=f"{label}  [{module}]")

    def execute(self, context):
        addons, panels, tools = self._snapshot()
        candidates = _sidebar_panel_candidates()
        panel_count = sum(len(items) for _label, _module, items in panels)
        tool_count = sum(len(items) for _label, _module, items in tools)
        print("\n========== Tablet Add-on Discovery ==========")
        print(f"View 3D sidebar panel classes visible: {len(candidates)}")
        if not panels and candidates:
            print("  Unmatched sidebar panel candidates:")
            for module, panel_id, label, category in candidates:
                print(f"  CANDIDATE: {label or panel_id} · {category} [{module}] ({panel_id})")
        print(f"Enabled add-ons recognized: {len(addons)}")
        for module, label in addons:
            print(f"  ADDON: {label} [{module}]")
        print(f"Sidebar panels detected: {panel_count}")
        for label, module, items in panels:
            for name, panel_id, category in items:
                print(f"  PANEL: {label} [{module}] / {name} ({category}) [{panel_id}]")
        print(f"Toolbar tools detected: {tool_count}")
        for label, module, items in tools:
            for name, tool_id, mode in items:
                print(f"  TOOL: {label} [{module}] / {name} ({mode or 'all modes'}) [{tool_id}]")
        print("========== End Tablet Add-on Discovery ==========")
        self.report({'INFO'}, f"Detected {panel_count} panels and {tool_count} tools; full report printed to the system console")
        return {'FINISHED'}


CLASSES = (NOMAD_OT_open_addon_panel, NOMAD_MT_addon_panels, NOMAD_MT_quick_favorites, NOMAD_OT_addon_diagnostics)


def register():
    print("Tablet add-on discovery: register() entered")
    registered = []
    failed = []
    for cls in CLASSES:
        existing = getattr(bpy.types, cls.__name__, None)
        if existing is cls:
            registered.append(cls.__name__ + " (already registered)")
            continue
        if existing is not None:
            try:
                bpy.utils.unregister_class(existing)
            except (RuntimeError, TypeError) as exc:
                print(f"Tablet add-on discovery: could not replace {cls.__name__}: {exc}")
        try:
            bpy.utils.register_class(cls)
            registered.append(cls.__name__)
        except (RuntimeError, ValueError, TypeError) as exc:
            failed.append(cls.__name__)
            print(f"Tablet add-on discovery: could not register {cls.__name__}: {exc}")

    print("Tablet add-on discovery: class registration complete; "
          f"registered={registered}, failed={failed}")

    print("Tablet add-on discovery: register() finished")


def unregister():
    for cls in reversed(CLASSES):
        try:
            bpy.utils.unregister_class(cls)
        except RuntimeError:
            pass
