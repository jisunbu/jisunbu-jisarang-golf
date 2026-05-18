"""조편성이력 페이지 - 과거 조편성 결과 조회 및 통계"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import streamlit as st
import pandas as pd
from statistics import mean
from utils.data_manager import (
    load_round_history, get_round_dates, get_pairing_matrix, load_members,
    delete_round_by_date,
)
from utils.styles import inject_css

inject_css()

# --- 데이터 로드 ---
all_dfs = load_round_history()
round_dates = get_round_dates()

if not round_dates:
    st.warning("저장된 조편성 이력이 없습니다.")
    st.stop()

# 전체 이력 합산
all_history = pd.concat(all_dfs, ignore_index=True)

total_rounds = len(round_dates)
total_participants = len(all_history)
latest_date = round_dates[-1]

# --- 헤더 + 요약 한 줄 ---
col_hdr, col_sel, col_del = st.columns([3, 3, 0.8])
col_hdr.markdown(
    f'\U0001F4CB **조편성 이력** &nbsp;<span style="font-size:0.82rem;color:#888;">'
    f"{total_rounds}회 / 연인원 {total_participants}명 / 최근 {latest_date}</span>",
    unsafe_allow_html=True,
)

selected_date = col_sel.selectbox(
    "날짜",
    options=list(reversed(round_dates)),
    format_func=lambda d: f"{d} ({all_history[all_history['round_date'] == d].shape[0]}명)",
    label_visibility="collapsed",
)

# 삭제 확인 상태 관리
if "confirm_delete" not in st.session_state:
    st.session_state["confirm_delete"] = False

with col_del:
    if not st.session_state["confirm_delete"]:
        if st.button("\U0001F5D1\uFE0F", width="stretch", help="선택된 이력 삭제"):
            st.session_state["confirm_delete"] = True
            st.rerun()
    else:
        if st.button("\u2705 삭제확인", width="stretch"):
            if delete_round_by_date(selected_date):
                st.session_state["confirm_delete"] = False
                st.toast(f"{selected_date} 이력이 삭제되었습니다.")
                st.rerun()
            else:
                st.error("삭제 실패")

if st.session_state["confirm_delete"]:
    col_warn, col_cancel = st.columns([5, 1])
    col_warn.warning(f"**{selected_date}** 이력을 삭제하시겠습니까?")
    if col_cancel.button("\u274C 취소"):
        st.session_state["confirm_delete"] = False
        st.rerun()

# --- 선택 날짜 조편성 결과 ---
if selected_date:
    round_df = all_history[all_history["round_date"] == selected_date].copy()

    if round_df.empty:
        st.info("해당 날짜의 데이터가 없습니다.")
    else:
        n_participants = len(round_df)
        groups_in_round = sorted(round_df["group_no"].unique())
        n_groups = len(groups_in_round)

        st.caption(
            f"\U0001F4C5 {selected_date} | "
            f"{n_participants}명 | {n_groups}조"
        )

        # 조별 카드 레이아웃
        n_cols_display = min(n_groups, 4)
        rows_needed = (n_groups + n_cols_display - 1) // n_cols_display

        for row_idx in range(rows_needed):
            cols = st.columns(n_cols_display)
            for col_idx in range(n_cols_display):
                group_idx = row_idx * n_cols_display + col_idx
                if group_idx >= n_groups:
                    break

                group_no = groups_in_round[group_idx]
                group_df = round_df[round_df["group_no"] == group_no]

                with cols[col_idx]:
                    course = group_df["course"].iloc[0] if "course" in group_df.columns else ""
                    tee_time = group_df["tee_time"].iloc[0] if "tee_time" in group_df.columns else ""
                    st.markdown(f"**{group_no}조** {course} {tee_time}")

                    display_data = []
                    for _, row in group_df.iterrows():
                        display_data.append({"성명": row["name"]})

                    df_display = pd.DataFrame(display_data)
                    st.dataframe(
                        df_display,
                        hide_index=True,
                        width="stretch",
                        height=35 * len(group_df) + 38,
                    )

        # PDF 다운로드
        try:
            from utils.export_helper import generate_history_pdf
            pdf_bytes = generate_history_pdf(round_df, selected_date)
            st.download_button(
                f"\U0001F4C4 {selected_date} PDF",
                data=pdf_bytes,
                file_name=f"조편성이력_{selected_date}.pdf",
                mime="application/pdf",
            )
        except Exception:
            pass

# --- 통계 (접히는 expander) ---
with st.expander("\U0001F4CA 통계"):
    tab_attend, tab_pair = st.tabs(["참가 빈도", "동반 빈도"])

    with tab_attend:
        attend_counts = (
            all_history.groupby(["member_id", "name"])
            .agg(참가횟수=("round_date", "nunique"))
            .reset_index()
            .sort_values("참가횟수", ascending=False)
            .reset_index(drop=True)
        )
        attend_counts.columns = ["No", "성명", "횟수"]
        attend_counts["참가율"] = (
            attend_counts["횟수"] / total_rounds * 100
        ).round(0).astype(int).astype(str) + "%"

        st.dataframe(
            attend_counts,
            hide_index=True,
            width="stretch",
            height=min(35 * len(attend_counts) + 40, 500),
            column_config={
                "No": st.column_config.NumberColumn(width="small"),
                "성명": st.column_config.TextColumn(width="small"),
                "횟수": st.column_config.NumberColumn(width="small"),
                "참가율": st.column_config.TextColumn(width="small"),
            },
        )

    with tab_pair:
        members = load_members()
        member_names = dict(zip(members["member_id"].astype(int), members["name"]))

        pair_matrix = get_pairing_matrix()
        if pair_matrix:
            pair_rows = []
            for (id1, id2), count in sorted(
                pair_matrix.items(), key=lambda x: x[1], reverse=True
            ):
                name1 = member_names.get(id1, str(id1))
                name2 = member_names.get(id2, str(id2))
                pair_rows.append({
                    "회원1": name1,
                    "회원2": name2,
                    "횟수": count,
                })

            pair_df = pd.DataFrame(pair_rows)
            st.dataframe(
                pair_df,
                hide_index=True,
                width="stretch",
                height=min(35 * len(pair_df) + 40, 500),
                column_config={
                    "회원1": st.column_config.TextColumn(width="small"),
                    "회원2": st.column_config.TextColumn(width="small"),
                    "횟수": st.column_config.NumberColumn(width="small"),
                },
            )
        else:
            st.caption("동반 이력이 없습니다.")
