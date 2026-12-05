"""Render bundled Blender 5.3 UI SVGs to transparent PNGs.

Requires CairoSVG and Pillow only when rebuilding the assets; Blender users
do not need either package.
Run: python -m pip install cairosvg pillow && python scripts/build_topbar_icons.py
"""
from pathlib import Path
import xml.etree.ElementTree as ET

import cairosvg
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "assets" / "icons_svg"
DEST = ROOT / "assets" / "topbar_icons"
SIZE = 64
# Only these seven textures were reported with an opaque black matte.
MATTE_ICONS = {
    "tool_settings", "add", "object_data", "material",
    "pose_hlt", "armature_data", "bone_data",
}


def render_source(svg):
    """Remove Inkscape editor metadata, including its page background."""
    root = ET.parse(svg).getroot()
    for node in list(root):
        if node.tag.endswith("}namedview"):
            root.remove(node)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def normalize_white_icon(path):
    """Remove any dark matte while preserving the SVG's antialiased edges.

    The bundled Blender UI artwork is monochrome white. Some SVG render paths
    can leave a black matte in RGB even when the image has an alpha channel.
    Convert the white artwork's luminance into coverage and combine it with
    the existing alpha. Fully transparent/dark pixels become transparent;
    partially covered edge pixels retain smooth antialiasing.
    """
    with Image.open(path) as source_image:
        rgba = source_image.convert("RGBA")
    pixels = []
    for red, green, blue, alpha in rgba.getdata():
        coverage = max(red, green, blue)
        normalized_alpha = (alpha * coverage + 127) // 255
        pixels.append(
            (255, 255, 255, normalized_alpha)
            if normalized_alpha else (0, 0, 0, 0)
        )
    rgba.putdata(pixels)
    rgba.save(path, format="PNG")


def validate_icon(path):
    with Image.open(path) as rendered:
        if rendered.mode != "RGBA":
            raise RuntimeError(
                f"{path.name}: expected RGBA output, got {rendered.mode}"
            )
        alpha = rendered.getchannel("A")
        alpha_min, alpha_max = alpha.getextrema()
        corners = (
            alpha.getpixel((0, 0)),
            alpha.getpixel((SIZE - 1, 0)),
            alpha.getpixel((0, SIZE - 1)),
            alpha.getpixel((SIZE - 1, SIZE - 1)),
        )
        if alpha_min != 0 or alpha_max == 0 or any(corners):
            raise RuntimeError(
                f"{path.name}: invalid transparent icon texture; "
                f"alpha range={(alpha_min, alpha_max)}, corners={corners}"
            )
        transparent_pixels = sum(value == 0 for value in alpha.getdata())
        dark_visible_pixels = sum(
            1 for red, green, blue, a in rendered.getdata()
            if a and max(red, green, blue) < 16
        )
        if dark_visible_pixels:
            raise RuntimeError(
                f"{path.name}: {dark_visible_pixels} dark visible pixels "
                "remain after matte removal"
            )
    print(
        f"Rendered {path.relative_to(ROOT)}: "
        f"{transparent_pixels}/{SIZE * SIZE} transparent pixels"
    )


def main():
    DEST.mkdir(parents=True, exist_ok=True)
    for svg in sorted(SOURCE.glob("*.svg")):
        target = DEST / (svg.stem + ".png")
        cairosvg.svg2png(
            bytestring=render_source(svg),
            write_to=str(target),
            output_width=SIZE,
            output_height=SIZE,
            background_color=None,
        )
        if svg.stem in MATTE_ICONS:
            normalize_white_icon(target)
        validate_icon(target)


if __name__ == "__main__":
    main()
