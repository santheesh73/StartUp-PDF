"""Draw the app icon in all sizes. Run from `mobile/`: python3 tool/make_icons.py"""

import re
from pathlib import Path

from PIL import Image, ImageDraw

RED = (220, 38, 38, 255)
WHITE = (255, 255, 255, 255)
BIG = 2048


def page(share: float) -> Image.Image:
    """A white page with a folded corner. Its height is `share` of the picture."""
    image = Image.new("RGBA", (BIG, BIG), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    height = BIG * share
    width = height * 0.76
    x, y = (BIG - width) / 2, (BIG - height) / 2
    fold = width * 0.3
    draw.rounded_rectangle((x, y, x + width, y + height), width * 0.08, fill=WHITE)
    draw.polygon(
        [(x + width - fold, y - 2), (x + width + 2, y - 2), (x + width + 2, y + fold)],
        fill=(0, 0, 0, 0),
    )
    draw.polygon(
        [(x + width - fold, y), (x + width, y + fold), (x + width - fold, y + fold)],
        fill=(254, 202, 202, 255),
    )
    for i, length in enumerate((0.62, 0.62, 0.38)):
        top = y + height * (0.46 + i * 0.15)
        draw.rounded_rectangle(
            (x + width * 0.19, top, x + width * (0.19 + length), top + height * 0.065),
            height * 0.03,
            fill=RED,
        )
    return image


def save(image: Image.Image, path: Path, size: int, alpha: bool = True) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    result = image.resize((size, size), Image.Resampling.LANCZOS)
    (result if alpha else result.convert("RGB")).save(path)


def main() -> None:
    square = Image.new("RGBA", (BIG, BIG), RED)
    square.alpha_composite(page(0.56))
    mask = Image.new("L", (BIG, BIG), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, BIG, BIG), BIG * 0.2, fill=255)
    rounded = square.copy()
    rounded.putalpha(mask)

    res = Path("android/app/src/main/res")
    for name, size in {"m": 48, "h": 72, "xh": 96, "xxh": 144, "xxxh": 192}.items():
        save(rounded, res / f"mipmap-{name}dpi/ic_launcher.png", size)
        # Android cuts the outer third of this picture into its own shape
        save(page(0.38), res / f"mipmap-{name}dpi/ic_launcher_foreground.png", size * 108 // 48)
        save(rounded, res / f"drawable-{name}dpi/launch_logo.png", size * 2)

    icons = Path("ios/Runner/Assets.xcassets/AppIcon.appiconset")
    for path in icons.glob("*.png"):
        points, scale = re.search(r"-([\d.]+)x[\d.]+@(\d)x", path.name).groups()
        save(square, path, round(float(points) * int(scale)), alpha=False)
    launch = Path("ios/Runner/Assets.xcassets/LaunchImage.imageset")
    for name, scale in {"LaunchImage": 1, "LaunchImage@2x": 2, "LaunchImage@3x": 3}.items():
        save(rounded, launch / f"{name}.png", 96 * scale)


if __name__ == "__main__":
    main()
