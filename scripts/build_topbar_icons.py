"""Render bundled Blender 5.3 UI SVGs to transparent PNGs.

Requires CairoSVG and Pillow only when rebuilding the assets; Blender users
do not need either package.
Run: python -m pip install cairosvg pillow && python scripts/build_topbar_icons.py
"""
from io import BytesIO
from pathlib import Path
import xml.etree.ElementTree as ET

import cairosvg
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "assets" / "icons_svg"
DEST = ROOT / "assets" / "topbar_icons"
SIZE = 64
SVG_NS = "{http://www.w3.org/2000/svg}"


def render_source(svg):
    """Remove Inkscape editor metadata, including its page background.

    The Blender SVGs are editor documents as well as artwork. The pagecolor
    stored in sodipodi:namedview is not part of the icon and must never become
    pixels in the transparent overlay texture.
    """
    root = ET.parse(svg).getroot()
    for node in list(root):
        if node.tag.endswith("}namedview"):
            root.remove(node)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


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

        with Image.open(target) as rendered:
            if rendered.mode != "RGBA":
                raise RuntimeError(
                    f"{target.name}: expected RGBA output, got {rendered.mode}"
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
                    f"{target.name}: invalid transparent icon texture; "
                    f"alpha range={(alpha_min, alpha_max)}, corners={corners}"
                )
            transparent_pixels = sum(value == 0 for value in alpha.getdata())
        print(
            f"Rendered {target.relative_to(ROOT)}: "
            f"{transparent_pixels}/{SIZE * SIZE} transparent pixels"
        )


if __name__ == "__main__":
    main()
