"""Reusable Streamlit UI components."""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from PIL import Image, ImageDraw
import streamlit as st
from streamlit_image_coordinates import streamlit_image_coordinates


CANVAS_WIDTH = 400


def shot_canvas(
    shots: list[dict] | None = None,
    pending: dict | None = None,
    image_path: str = "court.png",
) -> Optional[dict]:
    """Render court with recorded shots and pending tap marker; return new tap or None.

    Parameters
    ----------
    shots:
        Confirmed shots to overlay (green = MAKE, red = MISS).
    pending:
        Unconfirmed tap position to show as a white open circle.
    image_path:
        Path to the court background image.
    """

    path = Path(image_path)
    if not path.exists():
        st.error("court.png が見つかりません。")
        return None

    court = Image.open(path).convert("RGB")
    orig_w, orig_h = court.size
    scale = CANVAS_WIDTH / orig_w
    display_w = CANVAS_WIDTH
    display_h = int(orig_h * scale)

    display_img = court.resize((display_w, display_h))
    draw = ImageDraw.Draw(display_img)

    # Overlay confirmed shots
    if shots:
        for shot in shots:
            cx = int(shot["x"] * scale)
            cy = int(shot["y"] * scale)
            r = 5
            color = (34, 197, 94) if shot["result"] == "MAKE" else (239, 68, 68)
            draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=color, outline="white")

    # Overlay pending tap as white open circle
    if pending:
        cx = int(pending["x"] * scale)
        cy = int(pending["y"] * scale)
        r = 8
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline="white", width=2)

    coords = streamlit_image_coordinates(display_img, key="shot_canvas")

    if coords is not None:
        return {
            "x": coords["x"] / scale,
            "y": coords["y"] / scale,
        }

    return None
