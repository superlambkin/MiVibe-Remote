"""The picture of the application is made into the icon (POC_027A).

The picture comes from the browser of Gemini, so it is put into the icon
file of the program.  The icon has every size that Windows asks for,
and it is the one file that is carried, so the tray, the taskbar and
the installer all show the same picture.
"""

from __future__ import annotations

from pathlib import Path
import sys


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from standalone.app_icon import write_icon


# The folder where the picture of the application is kept.
ASSETS = SOURCE / "bridges" / "xiaomi" / "assets"

# The icon that Windows and the installer use.
ICON = ASSETS / "MiVibeRemote.ico"


def save_picture(source: Path, target: Path = ICON) -> Path:
    """Put the picture into the icon file and return the path.

    The picture of the browser can be any picture, so it is made square
    and every size is made from it.  The white of the corners is made
    clear, so the icon does not look like a white square in the tray.
    """

    from PIL import Image

    target.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(source) as image:
        picture = image.convert("RGBA")
        # The picture is made square, so the icon is not stretched.
        side = max(picture.size)
        square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
        square.paste(
            picture,
            ((side - picture.width) // 2, (side - picture.height) // 2),
        )
        square = _clear_the_corners(square)
        sizes = (16, 24, 32, 48, 64, 128, 256)
        images = [
            square.resize((size, size), Image.LANCZOS) for size in sizes
        ]
        images[-1].save(target, format="ICO", sizes=[(s, s) for s in sizes])
    return target


def _clear_the_corners(picture):
    """Make the white that reaches the corners of the picture clear.

    Only the white that is joined to a corner is made clear, so the
    white of the girl stays.
    """

    from PIL import Image

    width, height = picture.size
    pixels = picture.load()
    seen: set[tuple[int, int]] = set()

    def is_white(point: tuple[int, int]) -> bool:
        red, green, blue, _alpha = pixels[point]
        return red > 236 and green > 236 and blue > 236

    def walk(point: tuple[int, int]) -> None:
        stack = [point]
        while stack:
            x, y = stack.pop()
            if (x, y) in seen or not (0 <= x < width and 0 <= y < height):
                continue
            if not is_white((x, y)):
                continue
            seen.add((x, y))
            pixels[x, y] = (255, 255, 255, 0)
            stack.append((x + 1, y))
            stack.append((x - 1, y))
            stack.append((x, y + 1))
            stack.append((x, y - 1))

    for corner in ((0, 0), (width - 1, 0), (0, height - 1), (width - 1, height - 1)):
        walk(corner)
    return picture


def build_icon(icon: Path = ICON, source: Path | None = None) -> Path:
    """Make the icon of the program from the picture and return the path.

    The picture comes from `source`.  The file that is written is never
    read, so the icon of the program cannot be filled with the drawing
    of the fallback face by accident.
    """

    return write_icon(icon, source=source)


def main() -> int:
    if len(sys.argv) < 2:
        print("the picture of the browser is needed", file=sys.stderr)
        return 2
    source = Path(sys.argv[1])
    if not source.is_file():
        print(f"the picture is not there: {source}", file=sys.stderr)
        return 2
    icon = save_picture(source)
    print(icon)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
