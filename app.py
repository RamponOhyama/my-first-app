"""Streamlit app for real-time basketball shot tracking."""
from __future__ import annotations

import datetime
from pathlib import Path
import sys
from typing import Any, Dict, List

import matplotlib.pyplot as plt
import pandas as pd
from PIL import Image
import streamlit as st

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from components import shot_canvas
from storage import write_csv
from zone import load_default_zones, classify_point

st.set_page_config(page_title="シュートトラッカー", layout="wide")
st.title("🏀 シュートトラッカー")

SHOTS_COLUMNS = ["date", "player", "x", "y", "result", "zone"]


# ---------------------------------------------------------------------------
# Session state helpers
# ---------------------------------------------------------------------------

def _init() -> None:
    if "roster" not in st.session_state:
        # Each entry: {"number": int, "name": str}
        st.session_state["roster"]: List[Dict[str, Any]] = []
    if "shots" not in st.session_state:
        # Each entry: {"date", "player", "x", "y", "result", "zone"}
        st.session_state["shots"]: List[Dict[str, Any]] = []
    if "pending" not in st.session_state:
        st.session_state["pending"] = None  # {"x": float, "y": float}


_init()


def _player_label(player: Dict[str, Any]) -> str:
    return f"#{player['number']} {player['name']}"


# ---------------------------------------------------------------------------
# Roster page
# ---------------------------------------------------------------------------

def page_roster() -> None:
    st.subheader("Roster: 選手登録")

    with st.form("add_player_form", clear_on_submit=True):
        col_num, col_name = st.columns([1, 3])
        number = col_num.number_input("背番号", min_value=0, max_value=99, step=1, value=0)
        name = col_name.text_input("選手名")
        submitted = st.form_submit_button("追加")

    if submitted:
        name = name.strip()
        if not name:
            st.warning("選手名を入力してください。")
        elif any(p["name"] == name for p in st.session_state["roster"]):
            st.warning(f"「{name}」はすでに登録されています。")
        else:
            st.session_state["roster"].append({"number": int(number), "name": name})
            st.session_state["roster"].sort(key=lambda p: p["number"])
            st.success(f"「#{int(number)} {name}」を追加しました。")

    roster = st.session_state["roster"]
    if not roster:
        st.info("選手がまだ登録されていません。")
        return

    st.markdown("#### 登録済み選手")
    for i, player in enumerate(roster):
        col_num, col_name, col_del = st.columns([1, 3, 1])
        col_num.write(f"**#{player['number']}**")
        col_name.write(player["name"])
        if col_del.button("削除", key=f"del_{i}"):
            st.session_state["roster"].pop(i)
            st.rerun()


# ---------------------------------------------------------------------------
# Record page
# ---------------------------------------------------------------------------

@st.fragment
def _record_fragment(roster: list) -> None:
    col_court, col_form = st.columns([2, 1])

    with col_court:
        st.caption("コートをタップしてシュート位置を指定してください。")
        tap = shot_canvas(
            shots=st.session_state["shots"],
            pending=st.session_state["pending"],
        )

    if tap is not None:
        st.session_state["pending"] = {"x": tap["x"], "y": tap["y"]}
        st.rerun(scope="fragment")

    with col_form:
        pending = st.session_state["pending"]

        if pending is None:
            st.info("コートをタップすると記録フォームが表示されます。")
        else:
            player = st.selectbox(
                "選手",
                roster,
                format_func=_player_label,
                key="record_player",
            )
            result = st.radio("結果", ["成功", "失敗"], horizontal=True, key="record_result")

            col_confirm, col_cancel = st.columns(2)

            if col_confirm.button("確定", type="primary"):
                zones = load_default_zones()
                zone = classify_point(pending["x"], pending["y"], zones)
                result_str = "MAKE" if result == "成功" else "MISS"
                st.session_state["shots"].append(
                    {
                        "date": datetime.date.today().isoformat(),
                        "player": _player_label(player),
                        "x": round(pending["x"], 1),
                        "y": round(pending["y"], 1),
                        "result": result_str,
                        "zone": zone,
                    }
                )
                st.session_state["pending"] = None
                st.rerun(scope="fragment")

            if col_cancel.button("キャンセル"):
                st.session_state["pending"] = None
                st.rerun(scope="fragment")

        st.divider()

        shots = st.session_state["shots"]
        st.markdown(f"**記録数**: {len(shots)} 件")

        if not shots:
            return

        # Per-player shot log with individual delete
        df = pd.DataFrame(shots)
        for player_label in df["player"].unique():
            player_shots = [s for s in shots if s["player"] == player_label]
            with st.expander(f"{player_label}（{len(player_shots)} 件）"):
                for shot in reversed(player_shots):
                    idx = shots.index(shot)
                    col_info, col_del = st.columns([4, 1])
                    result_jp = "成功" if shot["result"] == "MAKE" else "失敗"
                    col_info.write(f"{shot['zone']} / {result_jp}")
                    if col_del.button("削除", key=f"del_shot_{idx}"):
                        st.session_state["shots"].pop(idx)
                        st.rerun(scope="fragment")


def page_record() -> None:
    st.subheader("Record: シュート記録")

    roster = st.session_state["roster"]
    if not roster:
        st.warning("先に Roster ページで選手を登録してください。")
        return

    _record_fragment(roster)


# ---------------------------------------------------------------------------
# Summary page
# ---------------------------------------------------------------------------

def _render_shot_chart(df: pd.DataFrame, title: str) -> None:
    """Plot shot positions on the court image."""

    try:
        court_image = Image.open("court.png")
    except FileNotFoundError:
        st.error("court.png が見つかりません。")
        return

    width, height = court_image.size
    make_df = df[df["result"] == "MAKE"]
    miss_df = df[df["result"] == "MISS"]

    fig, ax = plt.subplots(figsize=(5, 7))
    ax.imshow(court_image, extent=[0, width, height, 0])

    if not make_df.empty:
        ax.scatter(make_df["x"], make_df["y"], c="tab:green", label="MAKE", s=60, zorder=3)
    if not miss_df.empty:
        ax.scatter(miss_df["x"], miss_df["y"], c="tab:red", label="MISS", marker="x", s=60, alpha=0.8, zorder=3)

    ax.set_xlim(0, width)
    ax.set_ylim(height, 0)
    ax.set_xticks([])
    ax.set_yticks([])
    ax.legend(loc="lower right")
    ax.set_title(title, fontsize=11)
    st.pyplot(fig)
    plt.close(fig)


def page_summary() -> None:
    st.subheader("Summary: 集計")

    shots = st.session_state["shots"]
    if not shots:
        st.warning("Record ページでシュートを記録してください。")
        return

    df = pd.DataFrame(shots, columns=SHOTS_COLUMNS)

    # --- Sidebar filters ---
    with st.sidebar:
        st.header("フィルタ")
        players = sorted(df["player"].unique().tolist())
        selected_players = st.multiselect("選手", players, default=players)
        dates = sorted(df["date"].unique().tolist())
        selected_dates = st.multiselect("日付", dates, default=dates)

    filtered = df[
        df["player"].isin(selected_players) & df["date"].isin(selected_dates)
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

    # --- Shooting charts ---
    st.markdown("#### シューティングチャート")

    chart_mode = st.radio(
        "表示単位",
        ["全体", "選手別", "日付別"],
        horizontal=True,
    )

    if chart_mode == "全体":
        _render_shot_chart(filtered, "全体")

    elif chart_mode == "選手別":
        cols = st.columns(min(len(selected_players), 3))
        for col, player in zip(cols * len(selected_players), selected_players):
            with col:
                _render_shot_chart(filtered[filtered["player"] == player], player)

    else:  # 日付別
        cols = st.columns(min(len(selected_dates), 3))
        for col, date in zip(cols * len(selected_dates), selected_dates):
            with col:
                _render_shot_chart(filtered[filtered["date"] == date], date)

    # --- Export ---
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
