"""Generate iOS-style rounded icons (PNG, ICO, ICNS) from the square source."""

from __future__ import annotations

from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "assets"
SRC_ICON = ASSETS_DIR / "icon_source.png"


def apply_ios_rounded_mask(img: Image.Image, size: int) -> Image.Image:
    """Resize to size x size and apply a smooth supersampled iOS-style rounded mask (~22.37% radius)."""
    resized = img.convert("RGBA").resize((size, size), Image.Resampling.LANCZOS)
    scale = 4
    hi_size = size * scale
    radius = int(round(hi_size * 0.2237))

    mask_hi = Image.new("L", (hi_size, hi_size), 0)
    draw = ImageDraw.Draw(mask_hi)
    draw.rounded_rectangle([(0, 0), (hi_size - 1, hi_size - 1)], radius=radius, fill=255)
    mask = mask_hi.resize((size, size), Image.Resampling.LANCZOS)

    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.paste(resized, (0, 0), mask)
    return out


def main() -> int:
    if not SRC_ICON.is_file():
        raise FileNotFoundError(f"Source icon not found: {SRC_ICON}")

    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    src = Image.open(SRC_ICON)

    icon_512 = apply_ios_rounded_mask(src, 512)
    icon_512.save(ROOT / "icon.png", format="PNG")
    icon_512.save(ASSETS_DIR / "icon.png", format="PNG")

    icon_256 = apply_ios_rounded_mask(src, 256)
    icon_256.save(ASSETS_DIR / "icon_256.png", format="PNG")

    # Windows multi-size .ico
    icon_512.save(
        ASSETS_DIR / "icon.ico",
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )

    # macOS .icns
    icon_1024 = apply_ios_rounded_mask(src, 1024)
    icon_1024.save(ASSETS_DIR / "icon.icns", format="ICNS")

    print("Generated iOS-rounded icons in:", ASSETS_DIR)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
