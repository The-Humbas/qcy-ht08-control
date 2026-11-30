from __future__ import annotations

from pathlib import Path
from PIL import Image, ImageDraw


def create_icon_image(size: int = 256) -> Image.Image:
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    pad = int(size * 0.06)
    radius = int(size * 0.22)
    draw.rounded_rectangle(
        [pad, pad, size - pad, size - pad],
        radius=radius,
        fill=(255, 249, 239, 255),
        outline=(182, 154, 99, 255),
        width=max(2, size // 28),
    )

    cx = size // 2
    cy = int(size * 0.43)
    bud_r = int(size * 0.14)
    offset_x = int(size * 0.185)
    stem_w = max(4, int(size * 0.082))
    stem_h = int(size * 0.27)

    charcoal = (28, 25, 21, 255)
    gold = (182, 154, 99, 255)

    for sign in (-1, 1):
        bx = cx + sign * offset_x
        draw.ellipse([bx - bud_r, cy - bud_r, bx + bud_r, cy + bud_r], fill=charcoal)
        draw.rounded_rectangle(
            [bx - stem_w // 2, cy, bx + stem_w // 2, bx + stem_w // 2 + stem_h],
            radius=stem_w // 2,
            fill=charcoal,
        )
        dot_r = max(2, bud_r // 3)
        draw.ellipse([bx - dot_r, cy - dot_r, bx + dot_r, cy + dot_r], fill=gold)

    wave_y = int(size * 0.79)
    wave_w = int(size * 0.34)
    line_w = max(2, size // 36)
    draw.arc(
        [cx - wave_w, wave_y - int(size * 0.05), cx + wave_w, wave_y + int(size * 0.05)],
        start=195,
        end=345,
        fill=gold,
        width=line_w,
    )

    return img


def ensure_icon_file(output_path: Path, overwrite: bool = False) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if overwrite or not output_path.exists():
        img = create_icon_image(256)
        img.save(
            output_path,
            format="ICO",
            sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
        )
    return output_path
