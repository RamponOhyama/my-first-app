"""Reusable Streamlit UI components."""
from __future__ import annotations

from pathlib import Path
from typing import Optional

import streamlit as st
from streamlit_drawable_canvas import st_canvas
from PIL import Image


CANVAS_WIDTH = 400


def shot_canvas(image_path: str = "court.png") -> Optional[dict]:
    """Render an interactive court canvas and return the last tapped point or None."""

    path = Path(image_path)
    if not path.exists():
        st.error("court.png が見つかりません。")
        return None

    court = Image.open(path)
    orig_w, orig_h = court.size
    scale = CANVAS_WIDTH / orig_w
    canvas_height = int(orig_h * scale)

    result = st_canvas(
        background_image=court,
        height=canvas_height,
        width=CANVAS_WIDTH,
        drawing_mode="point",
        point_display_radius=6,
        stroke_color="#FF4B4B",
        key="shot_canvas",
    )

    if (
        result.json_data is not None
        and result.json_data.get("objects")
    ):
        last = result.json_data["objects"][-1]
        # st_canvas returns coordinates in canvas space; scale back to image space
        x = last["left"] / scale
        y = last["top"] / scale
        return {"x": x, "y": y, "scale": scale}

    return None
