# Real Blender tool icons from datafiles/icons/*.dat (vector triangles).
# Format: "VCO\0" + 4 header bytes, then N triangles: N*3 (x, y) uint8
# vertices followed by N*3 RGBA uint8 colours. y grows downwards.
from pathlib import Path

import bpy
import gpu
from gpu_extras.batch import batch_for_shader

# glyph -> {mode: icon name}; "*" = any mode; None = keep the glyph
ICON_MAP = {
    "▭": {"*": "ops.generic.select_box"},
    "⌖": {"PAINT_GREASE_PENCIL": None, "*": "ops.generic.cursor"},
    "✥": {"*": "ops.transform.transform"},
    "✐": {"*": "ops.gpencil.draw"},
    "↔": {"*": "ops.view3d.ruler"},
    "✚": {"*": "ops.mesh.primitive_cube_add_gizmo"},
    "◐": {"OBJECT": "ops.pose.breakdowner", "POSE": "ops.pose.breakdowner"},
    "▱": {"EDIT_GREASE_PENCIL": "ops.gpencil.edit_shear",
          "*": "ops.transform.shear"},
    "⇧": {"EDIT_MESH": "ops.mesh.extrude_region_move",
          "EDIT_ARMATURE": "ops.armature.extrude_move",
          "EDIT_CURVE": "ops.curve.extrude_move",
          "EDIT_SURFACE": "ops.curve.extrude_move",
          "EDIT_GREASE_PENCIL": "ops.gpencil.extrude_move"},
    "↺": {"EDIT_ARMATURE": "ops.armature.bone.roll",
          "EDIT_CURVE": "ops.transform.tilt",
          "EDIT_SURFACE": "ops.transform.tilt"},
    "◎": {"EDIT_CURVE": "ops.curve.radius", "EDIT_SURFACE": "ops.curve.radius",
          "EDIT_GREASE_PENCIL": "ops.gpencil.radius"},
    "✎": {"EDIT_CURVE": "ops.curve.draw", "EDIT_SURFACE": "ops.curve.draw",
          "EDIT_GREASE_PENCIL": "ops.gpencil.draw"},
    "✒": {"EDIT_CURVE": "ops.curve.pen"},
    "∿": {"*": "ops.curve.vertex_random"},
    "⌒": {"EDIT_GREASE_PENCIL": "ops.gpencil.edit_bend"},
    "▤": {"PAINT_WEIGHT": "ops.paint.weight_gradient",
          "EDIT_GREASE_PENCIL": "ops.gpencil.transform_fill"},
    "◖": {"EDIT_ARMATURE": "ops.transform.bone_size"},
    "✦": {"EDIT_MESH": "ops.mesh.loopcut_slide"},
    "◔": {"PAINT_WEIGHT": "brush.paint_weight.blur",
          "WEIGHT_GREASE_PENCIL": "brush.paint_weight.blur",
          "PAINT_VERTEX": "brush.paint_vertex.blur",
          "VERTEX_GREASE_PENCIL": "brush.paint_vertex.blur",
          "PAINT_TEXTURE": "brush.paint_texture.soften",
          "SCULPT_GREASE_PENCIL": "ops.gpencil.sculpt_blur"},
    "◍": {"PAINT_WEIGHT": "brush.paint_weight.average",
          "WEIGHT_GREASE_PENCIL": "brush.paint_weight.average",
          "PAINT_VERTEX": "brush.paint_vertex.average",
          "VERTEX_GREASE_PENCIL": "brush.paint_vertex.average",
          "SCULPT_GREASE_PENCIL": "ops.gpencil.sculpt_average"},
    "≈": {"PAINT_WEIGHT": "brush.paint_weight.smear",
          "WEIGHT_GREASE_PENCIL": "brush.paint_weight.smear",
          "PAINT_VERTEX": "brush.paint_vertex.smear",
          "VERTEX_GREASE_PENCIL": "brush.paint_vertex.smear",
          "PAINT_TEXTURE": "brush.paint_texture.smear",
          "SCULPT_GREASE_PENCIL": "ops.gpencil.sculpt_smear"},
    "⎘": {"PAINT_TEXTURE": "brush.paint_texture.clone",
          "SCULPT_GREASE_PENCIL": "ops.gpencil.sculpt_clone"},
    "◼": {"PAINT_TEXTURE": "brush.paint_texture.fill",
          "PAINT_GREASE_PENCIL": "brush.gpencil_draw.fill"},
    "⊘": {"PAINT_TEXTURE": "brush.paint_texture.mask"},
    "⌫": {"PAINT_GREASE_PENCIL": "brush.gpencil_draw.erase"},
    "◌": {"SCULPT": "ops.sculpt.border_hide"},
    "✂": {"SCULPT": "ops.sculpt.box_trim"},
    "≋": {"SCULPT": "ops.sculpt.mesh_filter"},
}

_batches = {}
_state = {"dir": None, "shader": None}


# Blender UI icon SVGs are rasterized into PNG assets by
# scripts/build_topbar_icons.py. The source SVGs are from Blender 5.3.
UI_ICON_FILES = {
    "filebrowser", "outliner", "modifier", "constraint",
    "restrict_render_off", "restrict_view_on", "material", "tool_settings", "add", "object_data",
    "armature_data", "bone_data", "object_datamode", "editmode_hlt",
    "sculptmode_hlt", "pose_hlt", "vpaint_hlt", "wpaint_hlt",
    "tpaint_hlt",
}
_ui_icon_cache = {}
_ui_icon_shader = None


def _ui_icon_path(name):
    return (Path(__file__).resolve().parent / "assets" / "topbar_icons"
            / f"{name}.png")


def _load_ui_icon(name):
    global _ui_icon_shader
    cached = _ui_icon_cache.get(name)
    if cached is False:
        return None
    if cached is not None:
        return cached

    path = _ui_icon_path(name)
    if not path.is_file():
        _ui_icon_cache[name] = False
        return None

    image = None
    try:
        image = bpy.data.images.load(str(path), check_existing=False)
        image.alpha_mode = 'STRAIGHT'

        # Inspect the alpha channel as Blender loaded it. This is deliberately
        # done once per icon, not per draw, to catch image-loader differences.
        pixels = image.pixels
        alpha_values = pixels[3::4]
        alpha_min = min(alpha_values) if alpha_values else 0.0
        alpha_max = max(alpha_values) if alpha_values else 0.0
        transparent_count = sum(value < 0.001 for value in alpha_values)
        if alpha_min > 0.001 or alpha_max < 0.999:
            print(
                f"Tablet UI icon {name!r}: loaded alpha range "
                f"{alpha_min:.3f}-{alpha_max:.3f}, "
                f"{transparent_count}/{len(alpha_values)} transparent"
            )

        texture = gpu.texture.from_image(image)
        if _ui_icon_shader is None:
            _ui_icon_shader = gpu.shader.from_builtin(
                'IMAGE')
        shader = _ui_icon_shader
        batch = batch_for_shader(shader, 'TRI_STRIP', {
            "pos": ((0, 0), (1, 0), (0, 1), (1, 1)),
            "texCoord": ((0, 0), (1, 0), (0, 1), (1, 1)),
        })
        result = (image, texture, shader, batch)
        _ui_icon_cache[name] = result
        return result
    except Exception as exc:
        if image is not None:
            try:
                bpy.data.images.remove(image)
            except (RuntimeError, ReferenceError):
                pass
        print(f"Tablet UI icon {name!r} could not be loaded: {exc}")
        _ui_icon_cache[name] = False
        return None


def free_ui_icons():
    """Release cached Blender UI icon images and GPU texture references."""
    cached = list(_ui_icon_cache.values())
    _ui_icon_cache.clear()
    global _ui_icon_shader
    _ui_icon_shader = None
    for entry in cached:
        if entry is False or entry is None:
            continue
        image = entry[0]
        try:
            bpy.data.images.remove(image)
        except (RuntimeError, ReferenceError):
            pass


def _draw_ui_icon(name, cx, cy, size):
    entry = _load_ui_icon(name)
    if entry is None:
        return False
    _image, texture, shader, batch = entry
    # Other overlay drawing code can alter GPU state between icons.
    # Reassert alpha blending immediately before sampling the PNG texture.
    gpu.state.blend_set('ALPHA')
    gpu.state.depth_test_set('NONE')
    shader.bind()
    shader.uniform_sampler("image", texture)
    gpu.matrix.push()
    try:
        gpu.matrix.translate((cx - size / 2, cy - size / 2))
        gpu.matrix.scale((size, size))
        batch.draw(shader)
    finally:
        gpu.matrix.pop()
    return True




def lookup(glyph, mode):
    entry = ICON_MAP.get(glyph)
    if not entry:
        return None
    return entry.get(mode, entry.get("*"))


def _shader():
    if _state["shader"] is None:
        _state["shader"] = gpu.shader.from_builtin('SMOOTH_COLOR')
    return _state["shader"]


def _folder():
    if _state["dir"] is None:
        try:
            _state["dir"] = Path(bpy.utils.system_resource('DATAFILES')) / "icons"
        except Exception:
            _state["dir"] = Path()
    return _state["dir"]


def _load(name):
    try:
        data = (_folder() / f"{name}.dat").read_bytes()
    except OSError:
        return None
    if data[:4] != b'VCO\x00' or (len(data) - 8) % 18:
        return None
    n = (len(data) - 8) // 18
    co = data[8:8 + n * 6]
    cl = data[8 + n * 6:]
    pos = [(co[2 * i], co[2 * i + 1]) for i in range(n * 3)]
    col = [(cl[4 * i] / 255, cl[4 * i + 1] / 255, cl[4 * i + 2] / 255,
            cl[4 * i + 3] / 255) for i in range(n * 3)]
    return batch_for_shader(_shader(), 'TRIS', {"pos": pos, "color": col})


def draw(name, cx, cy, size):
    """Draw a Blender UI or tool icon centred at (cx, cy)."""
    if name in UI_ICON_FILES:
        return _draw_ui_icon(name, cx, cy, size)
    batch = _batches.get(name, False)
    if batch is False:
        batch = _batches[name] = _load(name)
    if batch is None:
        return False
    s = size / 255.0
    gpu.matrix.push()
    try:
        gpu.matrix.translate((round(cx - size / 2), round(cy + size / 2)))
        gpu.matrix.scale((s, -s))
        batch.draw(_shader())
    finally:
        gpu.matrix.pop()
    return True


def exists(name):
    return ((name in UI_ICON_FILES and _ui_icon_path(name).is_file())
            or (_folder() / f"{name}.dat").is_file())