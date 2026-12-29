"""The picture of the application (POC_027A).

The tray of the system and the installer use the same drawing: a little
girl with a remote in her hands.  The picture is drawn large and made
smaller afterwards, so the small sizes stay smooth.

The drawing comes from a picture file, so it can be changed without
touching the code.  When the file is not there, a simple face is drawn,
so the program still has an icon.
"""

from __future__ import annotations

from pathlib import Path
import sys


# The name of the picture of the application.
PICTURE_NAME = "MiVibeRemote.ico"

# The colours of the drawing that is made when the picture is not there.
BODY_TOP = (247, 190, 122)
BODY_BOTTOM = (232, 146, 66)
BODY_EDGE = (176, 98, 34)
INK = (58, 33, 14)
CHEEK = (240, 141, 141, 120)
HIGHLIGHT = (255, 250, 240, 235)


def picture_path() -> Path:
    """The file of the picture, in the source and in the package.

    The picture is kept in the icon file, so there is one file to carry
    and one file to change when the picture is changed.
    """

    return icon_path()


def draw_icon(size: int = 64):
    """The picture of the application, in the size that is asked for.

    The picture of the file is made smaller, so the small sizes stay
    smooth.  A simple face is drawn when the picture file is not there,
    so the program always has an icon.
    """

    from PIL import Image

    side = max(16, int(size))
    picture = picture_path()
    if picture.is_file():
        try:
            with Image.open(picture) as image:
                return image.convert("RGBA").resize((side, side), Image.LANCZOS)
        except Exception as exc:  # noqa: BLE001 - the drawing is the answer
            _log(f"the picture could not be read, so a face is drawn: {exc}")
    return draw_a_face(side)



def _log(message: str) -> None:
    """Write a line in the log of the program."""

    import sys

    print(f"APP ICON {message}", file=sys.stderr, flush=True)


def draw_a_face(size: int = 64):
    """Draw a simple face, for when the picture file is not there."""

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
                point(0.40) + point(0.020),
                point(centre) - eye + point(0.022) + shine * 2,
                point(0.40) + point(0.020) + shine * 2,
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


def write_icon(
    path: Path,
    sizes: tuple[int, ...] = (16, 24, 32, 48, 64, 128, 256),
    source: Path | None = None,
) -> Path:
    """Write the icon of the application and return the path.

    The picture comes from `source`, or from the icon file of the
    program.  The picture of the file that is written is never read, so
    the icon cannot be filled with the drawing of the fallback face by
    accident.
    """

    from PIL import Image

    path.parent.mkdir(parents=True, exist_ok=True)
    origin = source if source is not None else picture_path()
    if not origin.is_file():
        _log(f"the picture is not there, so a face is drawn: {origin}")
        images = [draw_icon(size) for size in sizes]
        images[-1].save(path, format="ICO", sizes=[(size, size) for size in sizes])
        return path
    with Image.open(origin) as image:
        picture = image.convert("RGBA")
        images = [
            picture.resize((size, size), Image.LANCZOS) for size in sizes
        ]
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
