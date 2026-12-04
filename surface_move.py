"""Move on Surface (and Move on Surface + Normals).

Started by the armed tool of the Options popup (see edit_ops.py): the press in
the viewport starts it and the release confirms it, like the other drag tools.

Why not transform.translate with snapping: it only moves when there is another
surface under the pointer, so with a single object "nothing happens". This
one follows the surface under the pointer (any object that is not being moved)
and, where there is none, it moves in the plane of the view like a plain move.

Object mode (selected objects) and Edit Mesh (selected vertices). Other modes
fall back to Blender's own snapping."""

import bpy
import bmesh
from bpy_extras import view3d_utils
from mathutils import Matrix, Vector
from mathutils.geometry import intersect_line_plane

_MAX_SKIP = 8                      # surfaces of the moved objects to look past


def _fallback(context, align):
    """Modes that are not handled here: Blender's own snapping."""
    kw = {"snap": True, "snap_elements": {'FACE_PROJECT'},
          "release_confirm": True}
    if align:
        kw["snap_align"] = True
    try:
        bpy.ops.transform.translate('INVOKE_DEFAULT', **kw)
    except (TypeError, RuntimeError):
        bpy.ops.transform.translate('INVOKE_DEFAULT', snap=True,
                                    release_confirm=True)


class NOMAD_OT_surface_move(bpy.types.Operator):
    bl_idname = "nomad.surface_move"
    bl_label = "Move on Surface"
    bl_description = ("Drag the selection over the surfaces under the "
                      "pointer (release to confirm, Esc cancels)")
    bl_options = {'REGISTER', 'UNDO', 'BLOCKING'}

    align: bpy.props.BoolProperty(
        name="Align to Normal", default=False,
        description="Rotate the selection so that its Z axis follows the "
                    "normal of the surface")

    # -- helpers ---------------------------------------------------------
    def _ray(self, event):
        co = (event.mouse_region_x, event.mouse_region_y)
        origin = view3d_utils.region_2d_to_origin_3d(self._region,
                                                     self._rv3d, co)
        direction = view3d_utils.region_2d_to_vector_3d(self._region,
                                                        self._rv3d, co)
        return origin, direction.normalized()

    def _surface(self, context, origin, direction):
        """(point, normal) of the first surface that is not being moved."""
        depsgraph = context.evaluated_depsgraph_get()
        scene = context.scene
        for _ in range(_MAX_SKIP):
            hit, loc, nor, _idx, obj, _mat = scene.ray_cast(
                depsgraph, origin, direction)
            if not hit:
                return None
            if obj is not None and obj.original.name in self._moving:
                origin = loc + direction * 1e-4      # look behind it
                continue
            return loc.copy(), nor.normalized()
        return None

    def _target(self, context, event):
        """New position of the anchor and the rotation to apply (or None)."""
        origin, direction = self._ray(event)
        found = self._surface(context, origin, direction)
        if found is not None:
            point, normal = found
            rot = None
            if self.align and normal.length > 0.0:
                rot = self._z0.rotation_difference(normal).to_matrix()
            return point, rot
        # nothing under the pointer: slide in the plane of the view
        view_dir = (self._rv3d.view_rotation @ Vector((0.0, 0.0, -1.0)))
        p = intersect_line_plane(origin, origin + direction,
                                 self._anchor0, view_dir)
        if p is None:
            return self._anchor0.copy(), None
        return self._anchor0 + (p - self._p0), None

    # -- per mode: remember, apply, restore ------------------------------
    def _setup(self, context, event):
        mode = context.mode
        self._mode = mode
        if mode == 'OBJECT':
            objs = list(context.selected_objects)
            if not objs and context.active_object is not None:
                objs = [context.active_object]
            if not objs:
                return False
            active = context.active_object or objs[0]
            self._moving = {o.name for o in objs}
            self._objs = [(o, o.matrix_world.copy()) for o in objs]
            self._anchor0 = active.matrix_world.translation.copy()
            self._z0 = (active.matrix_world.to_3x3()
                        @ Vector((0.0, 0.0, 1.0))).normalized()
            return True
        if mode == 'EDIT_MESH':
            self._edit = []
            self._moving = set()
            total, count = Vector((0.0, 0.0, 0.0)), 0
            for obj in context.objects_in_mode_unique_data:
                if obj.type != 'MESH':
                    continue
                bm = bmesh.from_edit_mesh(obj.data)
                verts = [(v, v.co.copy()) for v in bm.verts if v.select]
                if not verts:
                    continue
                mw = obj.matrix_world
                for _v, co in verts:
                    total += mw @ co
                    count += 1
                self._edit.append((obj, bm, verts))
                self._moving.add(obj.name)
            if not count:
                return False
            self._anchor0 = total / count
            active = context.edit_object
            self._z0 = ((active.matrix_world.to_3x3() @ Vector((0, 0, 1)))
                        .normalized() if active is not None
                        else Vector((0.0, 0.0, 1.0)))
            return True
        return False

    def _apply(self, context, point, rot):
        a0 = self._anchor0
        if self._mode == 'OBJECT':
            if rot is None:
                lift = Matrix.Translation(point - a0)
            else:
                lift = (Matrix.Translation(point) @ rot.to_4x4()
                        @ Matrix.Translation(-a0))
            for obj, m0 in self._objs:
                obj.matrix_world = lift @ m0
            return
        for obj, bm, verts in self._edit:
            mw, inv = obj.matrix_world, obj.matrix_world.inverted()
            for v, co0 in verts:
                w0 = mw @ co0
                w = (point + rot @ (w0 - a0)) if rot is not None \
                    else (w0 + (point - a0))
                v.co = inv @ w
            bmesh.update_edit_mesh(obj.data, loop_triangles=True,
                                   destructive=False)

    def _restore(self, context):
        if self._mode == 'OBJECT':
            for obj, m0 in self._objs:
                obj.matrix_world = m0
        else:
            for obj, bm, verts in self._edit:
                for v, co0 in verts:
                    v.co = co0
                bmesh.update_edit_mesh(obj.data, loop_triangles=True,
                                       destructive=False)

    # -- operator --------------------------------------------------------
    def invoke(self, context, event):
        rv3d = context.region_data
        if (context.area is None or context.area.type != 'VIEW_3D'
                or rv3d is None or not self._setup(context, event)):
            _fallback(context, self.align)
            return {'FINISHED'}
        self._region, self._rv3d = context.region, rv3d
        origin, direction = self._ray(event)
        view_dir = rv3d.view_rotation @ Vector((0.0, 0.0, -1.0))
        p0 = intersect_line_plane(origin, origin + direction,
                                  self._anchor0, view_dir)
        self._p0 = p0 if p0 is not None else self._anchor0.copy()
        self._apply(context, *self._target(context, event))
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def modal(self, context, event):
        if event.type in {'ESC', 'RIGHTMOUSE'} and event.value == 'PRESS':
            self._restore(context)
            context.area.tag_redraw()
            return {'CANCELLED'}
        if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
            return {'FINISHED'}
        if event.type == 'MOUSEMOVE':
            self._apply(context, *self._target(context, event))
            context.area.tag_redraw()
        return {'RUNNING_MODAL'}


CLASSES = (NOMAD_OT_surface_move,)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(CLASSES):
        try:
            bpy.utils.unregister_class(cls)
        except RuntimeError:
            pass