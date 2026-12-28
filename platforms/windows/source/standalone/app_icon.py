"""The picture of the application (POC_027A).

The tray of the system and the installer use the same drawing: a little
face on the body of the remote.  The picture is drawn large and made
smaller afterwards, so the small sizes stay smooth.
"""

from __future__ import annotations

from pathlib import Path
import sys


# The colours of the picture.
BODY_TOP = (247, 190, 122)
BODY_BOTTOM = (232, 146, 66)
BODY_EDGE = (176, 98, 34)
INK = (58, 33, 14)
CHEEK = (240, 141, 141, 120)
HIGHLIGHT = (255, 250, 240, 235)


def draw_icon(size: int = 64):
    """Draw the icon of the application and return the picture."""

    from PIL import Image, ImageDraw

    side = max(16, int(size)) * 4
    image = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)

    def point(fraction: float) -> int:
        return int(round(side * fraction))

    # The body of the remote.
    body = (point(0.04), point(0.04), point(0.96), point(0.96))
    radius = point(0.26)
    for row in range(body[1], body[3] + 1):
        share = (row - body[1]) / max(1, body[3] - body[1])
        colour = tuple(
            int(round(BODY_TOP[index] + (BODY_BOTTOM[index] - BODY_TOP[index]) * share))
            for index in range(3)
        )
        draw.rounded_rectangle(
            (body[0], row, body[2], row), radius=radius, fill=colour + (255,)
        )
    draw.rounded_rectangle(body, radius=radius, outline=BODY_EDGE + (255,), width=point(0.018))

    # The cheeks.
    cheek = point(0.075)
    for centre in (0.28, 0.72):
        draw.ellipse(
            (
                point(centre) - cheek,
                point(0.55) - cheek,
                point(centre) + cheek,
                point(0.55) + cheek,
            ),
            fill=CHEEK,
        )

    # The eyes, with a little light in them.
    eye = point(0.085)
    for centre in (0.36, 0.64):
        draw.ellipse(
            (
                point(centre) - eye,
                point(0.40) - eye,
                point(centre) + eye,
                point(0.40) + eye,
            ),
            fill=INK + (255,),
        )
        shine = point(0.028)
        draw.ellipse(
            (
                point(centre) - eye + point(0.022),
                point(0.40) - eye + point(0.020),
                point(centre) - eye + point(0.022) + shine * 2,
                point(0.40) - eye + point(0.020) + shine * 2,
            ),
            fill=HIGHLIGHT,
        )

    # The smile.
    draw.arc(
        (
            point(0.31),
            point(0.40),
            point(0.69),
            point(0.70),
        ),
        start=15,
        end=165,
        fill=INK + (255,),
        width=point(0.035),
    )

    return image.resize((max(16, int(size)), max(16, int(size))), Image.LANCZOS)


def write_icon(path: Path, sizes: tuple[int, ...] = (16, 24, 32, 48, 64, 128, 256)) -> Path:
    """Write the icon of the application and return the path."""

    path.parent.mkdir(parents=True, exist_ok=True)
    images = [draw_icon(size) for size in sizes]
    images[-1].save(path, format="ICO", sizes=[(size, size) for size in sizes])
    return path


def icon_path() -> Path:
    """The file of the icon, in the source and in the package."""

    bundle = getattr(sys, "_MEIPASS", "")
    if bundle:
        return Path(bundle) / "bridges" / "xiaomi" / "assets" / "MiVibeRemote.ico"
    return (
        Path(__file__).resolve().parents[1]
        / "bridges"
        / "xiaomi"
        / "assets"
        / "MiVibeRemote.ico"
    )


def set_window_icon(title: str) -> bool:
    """Give the window of the application the picture of the tray.

    The taskbar shows the picture of the window, so it has to be set
    there as well.
    """

    import ctypes

    if not hasattr(ctypes, "windll"):
        return False
    user32 = ctypes.windll.user32
    path = icon_path()
    if not path.is_file():
        return False
    window = user32.FindWindowW(None, title)
    if not window:
        return False
    # IMAGE_ICON | LR_LOADFROMFILE
    icon = user32.LoadImageW(None, str(path), 1, 0, 0, 0x00000010 | 0x00000040)
    if not icon:
        return False
    # WM_SETICON with the small icon and with the big one of the taskbar.
    user32.SendMessageW(window, 0x0080, icon, 0)
    user32.SendMessageW(window, 0x0080, icon, 1)
    return True


if __name__ == "__main__":
    import sys

    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("MiVibeRemote.ico")
    print(write_icon(target))
