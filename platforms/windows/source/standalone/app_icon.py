"""The picture of the application (POC_027A).

The tray of the system and the installer use the same drawing: a little
girl with a remote in her hands.  The picture comes from a picture file,
so it can be changed without touching the code.

There are five candidates, so the user can pick the one that is the
clearest.  The small sizes are the ones that matter: a pale picture
cannot be seen in the tray, so the picture of the girl is made big and
the colours are strong.
"""

from __future__ import annotations

import json
from pathlib import Path
import sys


# The name of the picture of the application.
PICTURE_NAME = "MiVibeRemote.ico"

# The names of the candidates, in the order they are shown.  The names
# are the ones of the files, so they carry no meaning of their own.
CANDIDATE_NAMES = ("pink", "orange", "silver", "brown", "yellow")

# The candidate that is used when the user has not picked one.
DEFAULT_CANDIDATE = CANDIDATE_NAMES[0]

# The name of the file where the choice of the user is kept.
CHOICE_NAME = "icon.json"

# The colours of the drawing that is made when the picture is not there.
BODY_TOP = (247, 190, 122)
BODY_BOTTOM = (232, 146, 66)
BODY_EDGE = (176, 98, 34)
INK = (58, 33, 14)
CHEEK = (240, 141, 141, 120)
HIGHLIGHT = (255, 250, 240, 235)

# The sizes that the icon file carries.
ICON_SIZES = (16, 24, 32, 48, 64, 128, 256)


def picture_path() -> Path:
    """The file of the picture, in the source and in the package.

    The picture is kept in the icon file, so there is one file to carry
    and one file to change when the picture is changed.
    """

    return icon_path()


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


def candidates_path() -> Path:
    """The folder where the candidates of the picture are kept."""

    bundle = getattr(sys, "_MEIPASS", "")
    if bundle:
        return Path(bundle) / "bridges" / "xiaomi" / "assets" / "icons"
    return (
        Path(__file__).resolve().parents[1]
        / "bridges"
        / "xiaomi"
        / "assets"
        / "icons"
    )


def choice_path() -> Path:
    """The file where the choice of the user is kept."""

    import os

    folder = Path(
        os.environ.get("APPDATA", str(Path.home()))
    ) / os.environ.get("REMOTE_BRIDGE_XIAOMI_APP_ID", "MiVibeRemote")
    return folder / CHOICE_NAME


def live_icon_path(home: Path | None = None) -> Path:
    """The icon file that the program shows.

    The file lies in the folder of the user, so it can be written while
    the program runs, and the picture that the user picked is in it.
    """

    if home is not None:
        return Path(home) / PICTURE_NAME
    import os

    folder = Path(
        os.environ.get("APPDATA", str(Path.home()))
    ) / os.environ.get("REMOTE_BRIDGE_XIAOMI_APP_ID", "MiVibeRemote")
    return folder / PICTURE_NAME


def shortcut_icon_path() -> Path | None:
    """The icon file that the shortcut of the desktop shows.

    The shortcut points at the file beside the program, so the picture
    that the user picked is written there.  There is no such file when
    the program runs from the source, so there is nothing to write.
    """

    if not getattr(sys, "frozen", False):
        return None
    return Path(sys.executable).resolve().parent / PICTURE_NAME


def candidate_names() -> tuple[str, ...]:
    """The names of the candidates, in the order they are shown."""

    return CANDIDATE_NAMES


def candidate_picture(name: str) -> Path:
    """The file of the picture of one candidate.

    The candidates are icon files, so the small sizes are already in
    them and they stay sharp in the tray.
    """

    if name not in CANDIDATE_NAMES:
        raise ValueError(f"the candidate is not known: {name}")
    return candidates_path() / f"{name}.ico"


def draw_the_candidate(name: str, size: int = 64):
    """The picture of one candidate, in the size that is asked for.

    The size that is asked for is taken from the file of the candidate,
    so the small sizes are the ones that were made for them and not a
    smaller picture that was made smaller again.
    """

    from PIL import Image

    picture = candidate_picture(name)
    side = max(16, int(size))
    if not picture.is_file():
        _log(f"the picture of {name} is not there, so a face is drawn")
        return draw_a_face(side)
    try:
        with Image.open(picture) as image:
            frames = getattr(image, "ico", None)
            if frames is not None and (side, side) in frames.sizes():
                return frames.getimage((side, side)).convert("RGBA")
            return image.convert("RGBA").resize((side, side), Image.LANCZOS)
    except Exception as exc:  # noqa: BLE001 - the drawing is the answer
        _log(f"the picture of {name} could not be read: {exc}")
        return draw_a_face(side)


def chosen_candidate(settings: Path | None = None) -> str:
    """The candidate that the user picked.

    The first candidate is used when the user has not picked one, or
    when the file with the choice is damaged.
    """

    path = settings if settings is not None else choice_path()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return DEFAULT_CANDIDATE
    name = str(data.get("candidate", ""))
    if name not in CANDIDATE_NAMES:
        return DEFAULT_CANDIDATE
    return name


def choose_candidate(name: str, settings: Path | None = None) -> str:
    """Keep the candidate that the user picked, and return its name.

    A candidate that is not known is refused, so a wrong name cannot be
    written into the file.
    """

    if name not in CANDIDATE_NAMES:
        raise ValueError(f"the candidate is not known: {name}")
    path = settings if settings is not None else choice_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps({"candidate": name}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return name


def draw_icon(size: int = 64, settings: Path | None = None):
    """The picture of the application, in the size that is asked for.

    The picture is the candidate that the user picked, so the icon of
    the tray and the icon of the window are the one that was wanted.
    """

    name = chosen_candidate(settings)
    picture = candidate_picture(name)
    if picture.is_file():
        return draw_the_candidate(name, size)
    # The candidates are not there, so the picture file of the program
    # is used, and a face is drawn when even that is not there.
    return _draw_from_the_picture_file(size)


def _draw_from_the_picture_file(size: int):
    """The picture of the program, made from the icon file."""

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


def _save_the_icon(path: Path, images: list, sizes: tuple[int, ...]) -> Path:
    """Write an icon file with every size as it is.

    Pillow makes the small sizes from the largest one when they are not
    given, and they come out soft and hard to see in the tray.  So every
    size is given, and the largest one is the first, because Pillow
    measures the others against it.
    """

    ordered = sorted(images, key=lambda image: image.size[0])
    ordered[-1].save(
        path,
        format="ICO",
        sizes=[(size, size) for size in sizes],
        append_images=ordered[:-1],
    )
    return path


def write_the_desktop_icon(
    path: Path,
    sizes: tuple[int, ...] = ICON_SIZES,
    settings: Path | None = None,
) -> Path:
    """Write the icon file of the desktop shortcut and return the path.

    The desktop shortcut shows the icon file of the program, so it has
    to carry the candidate that the user picked.  The file is written
    next to the program, so the shortcut finds it.
    """

    from PIL import Image

    name = chosen_candidate(settings)
    picture = candidate_picture(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    if picture.is_file():
        with Image.open(picture) as image:
            frames = getattr(image, "ico", None)
            available = frames.sizes() if frames is not None else set()
            images = []
            for size in sizes:
                if (size, size) in available:
                    images.append(frames.getimage((size, size)).convert("RGBA"))
                else:
                    images.append(
                        image.convert("RGBA").resize((size, size), Image.LANCZOS)
                    )
    else:
        images = [draw_a_face(size) for size in sizes]
    return _save_the_icon(path, images, sizes)


def write_the_live_icon(
    settings: Path | None = None,
    home: Path | None = None,
) -> Path:
    """Write the icon that the program shows and return the path.

    The tray and the window of the program show this file, so it
    carries the picture that the user picked.
    """

    return write_the_desktop_icon(
        live_icon_path(home), settings=settings
    )


def _log(message: str) -> None:
    """Write a line in the log of the program."""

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
    sizes: tuple[int, ...] = ICON_SIZES,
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
        return _save_the_icon(path, images, sizes)
    with Image.open(origin) as image:
        picture = image.convert("RGBA")
        images = [
            picture.resize((size, size), Image.LANCZOS) for size in sizes
        ]
    # Every size is written as it is.  Pillow would make the small sizes
    # from the largest one, and they would be soft and hard to see.
    return _save_the_icon(path, images, sizes)


def set_window_icon(title: str, settings: Path | None = None) -> bool:
    """Give the window of the application the picture of the tray.

    The taskbar shows the picture of the window, so it has to be set
    there as well.  The picture that is loaded is the one that the user
    picked, so the taskbar and the tray show the same thing.
    """

    import ctypes

    if not hasattr(ctypes, "windll"):
        return False
    user32 = ctypes.windll.user32
    path = live_icon_path()
    if not path.is_file():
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
