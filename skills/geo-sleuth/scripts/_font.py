"""Label font shared by the contact sheets: the first installed CJK-capable font, or the file GEO_FONT names."""
from __future__ import annotations

import os

from PIL import ImageFont

# CJK-capable fonts (place names may be in any script), tried in order; GEO_FONT can point at any other font file.
_FONT_PATHS = (
    "C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/msyhbd.ttc",
    "C:/Windows/Fonts/simhei.ttf", "C:/Windows/Fonts/simsun.ttc",
    "/System/Library/Fonts/STHeiti Medium.ttc", "/System/Library/Fonts/Hiragino Sans GB.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
)


def _font(size: int):
    for p in (os.environ.get("GEO_FONT", "").strip(), *_FONT_PATHS):
        if not p:
            continue
        try:
            return ImageFont.truetype(p, size)
        except Exception:
            continue
    return ImageFont.load_default()
