"""IO helpers for reading, cleaning, and exporting shot data."""
from __future__ import annotations

import pandas as pd


def write_csv(df: pd.DataFrame) -> bytes:
    """Serialise the DataFrame into UTF-8 encoded CSV bytes."""

    return df.to_csv(index=False).encode("utf-8")
