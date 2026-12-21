"""Draws the loading-screen image for the portable build (Night Blue palette, as in docs/design/mockup/Splash).

Called from urdf2dt_portable.spec, so no binary image is kept in the repository.
The bootloader writes the changing status line itself, at text_pos in the spec (below the bar track).
"""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

WIDTH, HEIGHT = 560, 320
BG, BORDER, TRACK = "#0d1117", "#30363d", "#21262d"
TEXT, MUTED, ACCENT = "#e6edf3", "#8b949e", "#58a6ff"


def _font(names: list[str], size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for name in names:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def draw_splash(path: Path) -> Path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "urdf2dt-core"))
    from urdf2dt.version import APP_VERSION

    image = Image.new("RGB", (WIDTH, HEIGHT), BG)
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, WIDTH - 1, HEIGHT - 1), outline=BORDER)

    # The arm icon from the mockup (24-unit grid), scaled 3x and centred above the title.
    s, ox, oy = 3.0, WIDTH / 2 - 36, 28

    def p(x: float, y: float) -> tuple[float, float]:
        return ox + x * s, oy + y * s

    draw.line([p(3, 21), p(13, 21)], fill=ACCENT, width=4)
    draw.line([p(8, 21), p(10, 13), p(16, 9), p(20, 12)], fill=ACCENT, width=4, joint="curve")
    draw.line([p(20, 12), p(21.5, 13.5)], fill=ACCENT, width=4)
    draw.line([p(20, 12), p(21.5, 10.5)], fill=ACCENT, width=4)
    for cx, cy in ((10, 13), (16, 9)):
        x, y = p(cx, cy)
        draw.ellipse((x - 5, y - 5, x + 5, y + 5), fill=BG, outline=ACCENT, width=3)

    title = _font(["seguisb.ttf", "segoeuib.ttf", "DejaVuSans-Bold.ttf"], 36)
    body = _font(["segoeui.ttf", "DejaVuSans.ttf"], 14)
    mono = _font(["consola.ttf", "DejaVuSansMono.ttf"], 11)
    draw.text((WIDTH / 2, 136), "URDF2DT", font=title, fill=TEXT, anchor="mm")
    draw.text((WIDTH / 2, 174), "Robot kinematics, dynamics and simulation", font=body, fill=MUTED, anchor="mm")
    draw.rounded_rectangle((40, 236, WIDTH - 40, 239), radius=2, fill=TRACK)
    draw.text((40, HEIGHT - 22), f"Version {APP_VERSION}", font=mono, fill=MUTED, anchor="lm")
    draw.text((WIDTH - 40, HEIGHT - 22), "Local only · 127.0.0.1", font=mono, fill=MUTED, anchor="rm")

    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path)
    return path


def draw_icon(path: Path) -> Path:
    """The app icon (.ico, 16 to 256 px): the same arm mark on a rounded panel-coloured square."""
    size = 256
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((8, 8, size - 8, size - 8), radius=48, fill="#161b22", outline="#1f6feb", width=8)
    s, ox, oy = 9.0, 18.0, -7.0  # the 24-unit mark, scaled to fill the square

    def p(x: float, y: float) -> tuple[float, float]:
        return ox + x * s, oy + y * s

    width = 16
    draw.line([p(3, 21), p(13, 21)], fill=ACCENT, width=width)
    draw.line([p(8, 21), p(10, 13), p(16, 9), p(20, 12)], fill=ACCENT, width=width, joint="curve")
    draw.line([p(20, 12), p(21.5, 13.5)], fill=ACCENT, width=width)
    draw.line([p(20, 12), p(21.5, 10.5)], fill=ACCENT, width=width)
    for cx, cy in ((10, 13), (16, 9)):
        x, y = p(cx, cy)
        draw.ellipse((x - 16, y - 16, x + 16, y + 16), fill="#161b22", outline=ACCENT, width=10)
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    return path


if __name__ == "__main__":  # preview: python splash_image.py out_folder
    out = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
    print(draw_splash(out / "splash.png"), draw_icon(out / "urdf2dt.ico"))
