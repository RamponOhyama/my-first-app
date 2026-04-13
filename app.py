"""Streamlit app for real-time basketball shot tracking."""
from __future__ import annotations

from pathlib import Path
import sys
from typing import Any, Dict, List

import pandas as pd
import streamlit as st

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from components import shot_canvas
from storage import write_csv
from zone import load_default_zones, classify_point

st.set_page_config(page_title="シュートトラッカー", layout="wide")
st.title("🏀 シュートトラッカー")

SHOTS_COLUMNS = ["player", "x", "y", "result", "zone"]


# ---------------------------------------------------------------------------
# Session state helpers
# ---------------------------------------------------------------------------

def _init() -> None:
    if "roster" not in st.session_state:
        st.session_state["roster"]: List[str] = []
    if "shots" not in st.session_state:
        st.session_state["shots"]: List[Dict[str, Any]] = []
    if "pending" not in st.session_state:
        st.session_state["pending"] = None  # {"x": float, "y": float}


_init()


# ---------------------------------------------------------------------------
# Roster page
# ---------------------------------------------------------------------------

def page_roster() -> None:
    st.subheader("Roster: 選手登録")

    with st.form("add_player_form", clear_on_submit=True):
        name = st.text_input("選手名")
        submitted = st.form_submit_button("追加")

    if submitted:
        name = name.strip()
        if not name:
            st.warning("選手名を入力してください。")
        elif name in st.session_state["roster"]:
            st.warning(f"「{name}」はすでに登録されています。")
        else:
            st.session_state["roster"].append(name)
            st.success(f"「{name}」を追加しました。")

    roster = st.session_state["roster"]
    if not roster:
        st.info("選手がまだ登録されていません。")
        return

    st.markdown("#### 登録済み選手")
    for i, player in enumerate(roster):
        col_name, col_del = st.columns([4, 1])
        col_name.write(player)
        if col_del.button("削除", key=f"del_{i}"):
            st.session_state["roster"].pop(i)
            st.rerun()


# ---------------------------------------------------------------------------
# Record page
# ---------------------------------------------------------------------------

def page_record() -> None:
    st.subheader("Record: シュート記録")

    roster = st.session_state["roster"]
    if not roster:
        st.warning("先に Roster ページで選手を登録してください。")
        return

    col_court, col_form = st.columns([2, 1])

    with col_court:
        st.caption("コートをタップしてシュート位置を指定してください。")
        tap = shot_canvas()

    if tap is not None:
        st.session_state["pending"] = {"x": tap["x"], "y": tap["y"]}

    with col_form:
        pending = st.session_state["pending"]

        if pending is None:
            st.info("コートをタップすると記録フォームが表示されます。")
        else:
            st.markdown(
                f"**位置** x={pending['x']:.0f}, y={pending['y']:.0f}"
            )

            player = st.selectbox("選手", roster, key="record_player")
            result = st.radio("結果", ["成功", "失敗"], horizontal=True, key="record_result")

            col_confirm, col_cancel = st.columns(2)

            if col_confirm.button("確定", type="primary"):
                zones = load_default_zones()
                zone = classify_point(pending["x"], pending["y"], zones)
                result_str = "MAKE" if result == "成功" else "MISS"
                st.session_state["shots"].append(
                    {
                        "player": player,
                        "x": round(pending["x"], 1),
                        "y": round(pending["y"], 1),
                        "result": result_str,
                        "zone": zone,
                    }
                )
                st.session_state["pending"] = None
                st.rerun()

            if col_cancel.button("キャンセル"):
                st.session_state["pending"] = None
                st.rerun()

        st.divider()

        shots = st.session_state["shots"]
        st.markdown(f"**記録数**: {len(shots)} 件")

        if shots:
            last = shots[-1]
            st.caption(
                f"最新: {last['player']} / {last['zone']} / {last['result']}"
            )
            if st.button("最後の記録を取り消す", type="secondary"):
                st.session_state["shots"].pop()
                st.rerun()


# ---------------------------------------------------------------------------
# Summary page
# ---------------------------------------------------------------------------

def page_summary() -> None:
    st.subheader("Summary: 集計")

    shots = st.session_state["shots"]
    if not shots:
        st.warning("Record ページでシュートを記録してください。")
        return

    df = pd.DataFrame(shots, columns=SHOTS_COLUMNS)

    # --- Filters ---
    with st.sidebar:
        st.header("フィルタ")
        players = sorted(df["player"].unique().tolist())
        selected_players = st.multiselect("選手", players, default=players)
        zones = sorted(df["zone"].unique().tolist())
        selected_zones = st.multiselect("ゾーン", zones, default=zones)

    filtered = df[
        df["player"].isin(selected_players) & df["zone"].isin(selected_zones)
    ]

    if filtered.empty:
        st.warning("該当するデータがありません。")
        return

    # --- Zone summary ---
    st.markdown("#### ゾーン別集計")
    zone_summary = (
        filtered.groupby("zone")
        .agg(attempts=("result", "count"), makes=("result", lambda s: (s == "MAKE").sum()))
        .assign(**{"FG%": lambda d: (d["makes"] / d["attempts"] * 100).round(1).astype(str) + "%"})
        .sort_values("attempts", ascending=False)
    )
    st.dataframe(zone_summary)

    # --- Player summary ---
    st.markdown("#### 選手別集計")
    player_summary = (
        filtered.groupby("player")
        .agg(attempts=("result", "count"), makes=("result", lambda s: (s == "MAKE").sum()))
        .assign(**{"FG%": lambda d: (d["makes"] / d["attempts"] * 100).round(1).astype(str) + "%"})
        .sort_values("attempts", ascending=False)
    )
    st.dataframe(player_summary)

    # --- Raw data & export ---
    with st.expander("全記録を見る"):
        st.dataframe(filtered)

    st.download_button(
        label="CSVダウンロード",
        data=write_csv(filtered),
        file_name="shots.csv",
        mime="text/csv",
    )


# ---------------------------------------------------------------------------
# Navigation
# ---------------------------------------------------------------------------

page = st.selectbox("ページ", ("Roster", "Record", "Summary"))

if page == "Roster":
    page_roster()
elif page == "Record":
    page_record()
else:
    page_summary()
