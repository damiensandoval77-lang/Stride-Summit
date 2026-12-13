"""Render the existing SVG brand into deterministic install icons.

Requires Pillow. The source icon currently contains only a rounded rectangle
and straight-edged polygon paths. Unsupported SVG drawing commands fail rather
than silently producing a different logo. No network access is required.
"""

from pathlib import Path
import re
import xml.etree.ElementTree as ET

from PIL import Image, ImageDraw


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "assets" / "icons"
SUPERSAMPLE = 4
TOKEN = re.compile(r"[MmLlHhVvZz]|[-+]?(?:\d*\.\d+|\d+)(?:[eE][-+]?\d+)?")


def polygon_points(path):
    """Decode the absolute/relative straight path commands used by icon.svg."""
    tokens = TOKEN.findall(path)
    if TOKEN.sub("", path).strip(" ,\t\r\n"):
        raise ValueError("Unsupported SVG path command in icon.svg")
    points, position, start = [], (0.0, 0.0), None
    index, command = 0, None
    while index < len(tokens):
        if tokens[index].isalpha():
            command = tokens[index]
            index += 1
            if command in "Zz":
                if start is None:
                    raise ValueError("Path closes before its first point")
                position = start
                command = None
                continue
        if command is None:
            raise ValueError("SVG path is missing a drawing command")
        relative = command.islower()
        kind = command.upper()
        needed = 1 if kind in ("H", "V") else 2
        values = tokens[index:index + needed]
        if len(values) != needed or any(value.isalpha() for value in values):
            raise ValueError("SVG path has incomplete coordinates")
        values = [float(value) for value in values]
        index += needed
        x, y = position
        if kind == "H":
            x = values[0] + (x if relative else 0)
        elif kind == "V":
            y = values[0] + (y if relative else 0)
        elif kind in ("M", "L"):
            x = values[0] + (x if relative else 0)
            y = values[1] + (y if relative else 0)
        else:
            raise ValueError("Unsupported SVG path command")
        position = (x, y)
        points.append(position)
        if kind == "M":
            if start is not None:
                raise ValueError("Multiple SVG subpaths are not supported")
            start = position
            command = "l" if relative else "L"
    if len(points) < 3:
        raise ValueError("An icon polygon needs at least three points")
    return points


def render(source, size, content_scale=1.0):
    view = [float(value) for value in source.attrib["viewBox"].split()]
    if view != [0, 0, 512, 512]:
        raise ValueError("Expected the original 512 by 512 icon viewBox")
    # Opaque black corners let each platform apply its own icon mask.
    image = Image.new("RGB", (size * SUPERSAMPLE, size * SUPERSAMPLE), "#000000")
    draw = ImageDraw.Draw(image)
    pixel_scale = size * SUPERSAMPLE / 512
    for shape in source:
        tag = shape.tag.rsplit("}", 1)[-1]
        if tag == "rect":
            if shape.attrib.get("fill") not in ("#000", "#000000"):
                raise ValueError("Expected the original black icon background")
            continue
        if tag != "path":
            raise ValueError(f"Unsupported SVG element: {tag}")
        points = polygon_points(shape.attrib["d"])
        scaled = [
            ((256 + (x - 256) * content_scale) * pixel_scale,
             (256 + (y - 256) * content_scale) * pixel_scale)
            for x, y in points
        ]
        draw.polygon(scaled, fill=shape.attrib["fill"])
    return image.resize((size, size), Image.Resampling.LANCZOS)


def main():
    source = ET.parse(ROOT / "icon.svg").getroot()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    variants = [
        ("apple-touch-icon.png", 180, 1.0),
        ("icon-192.png", 192, 1.0),
        ("icon-512.png", 512, 1.0),
        ("icon-maskable-512.png", 512, 0.8),
    ]
    for name, size, content_scale in variants:
        render(source, size, content_scale).save(OUTPUT / name, format="PNG", compress_level=9)
        print(f"Icon: assets/icons/{name} ({size} x {size})")


if __name__ == "__main__":
    main()
