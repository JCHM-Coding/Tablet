"""Render bundled Blender 5.3 UI SVGs to PNGs for Tablet's GPU overlay.

Requires CairoSVG only when rebuilding the assets; Blender users do not need it.
Run: python -m pip install cairosvg && python scripts/build_topbar_icons.py
"""
from pathlib import Path

import cairosvg

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "assets" / "icons_svg"
DEST = ROOT / "assets" / "topbar_icons"
SIZE = 64


def main():
    DEST.mkdir(parents=True, exist_ok=True)
    for svg in sorted(SOURCE.glob("*.svg")):
        target = DEST / (svg.stem + ".png")
        cairosvg.svg2png(
            url=str(svg),
            write_to=str(target),
            output_width=SIZE,
            output_height=SIZE,
        )
        print(f"Rendered {target.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
