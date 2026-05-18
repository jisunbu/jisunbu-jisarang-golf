"""회원관리 페이지 - 회원 목록 + 다이얼로그 기반 등록/수정/삭제"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import streamlit as st
import pandas as pd
from utils.data_manager import load_members, save_members, is_new_member
from utils.styles import inject_css

inject_css()

# 테이블 키 버전 (데이터 변경 시 증가 → 선택 상태 초기화)
if "table_ver" not in st.session_state:
    st.session_state["table_ver"] = 0


def _bump_table():
    """데이터 변경 후 테이블 선택 상태를 초기화한다."""
    st.session_state["table_ver"] += 1
    st.session_state.pop("confirm_delete_dialog", None)


# ── 신규 회원 등록 다이얼로그 ──────────────────────────────────
@st.dialog("신규 회원 등록", width="large")
def register_member_dialog():
    members = load_members()

    st.markdown(
        '<p style="color:#666; font-size:0.85rem; margin-bottom:1rem;">'
        '새 회원 정보를 입력하세요.</p>',
        unsafe_allow_html=True,
    )

    col1, col2 = st.columns(2)
    add_name = col1.text_input("성명")
    add_birth = col2.number_input(
        "출생년도", value=1975, min_value=1940, max_value=2010
    )

    col3, col4 = st.columns(2)
    add_h25 = col3.number_input(
        "25핸디 (0=없음)", value=0.0, min_value=0.0, max_value=120.0, step=1.0
    )
    add_h26 = col4.number_input(
        "26핸디", value=90.0, min_value=0.0, max_value=120.0, step=1.0
    )

    col5, col6 = st.columns(2)
    add_phone = col5.text_input("핸드폰")
    add_company = col6.text_input("직장명")

    col7, col8 = st.columns(2)
    add_type = col7.selectbox("CC회원 (동부산CC)", ["", "정회원", "준회원"])
    add_notes = col8.text_input("기타")

    st.markdown("")
    if st.button("회원 추가", type="primary", width="stretch"):
        if not add_name.strip():
            st.error("성명을 입력해주세요.")
        else:
            new_id = int(members["member_id"].max()) + 1 if not members.empty else 1
            new_row = pd.DataFrame([{
                "member_id": new_id,
                "name": add_name.strip(),
                "birth_year": add_birth,
                "handicap_2025": add_h25 if add_h25 > 0 else pd.NA,
                "handicap_2026": add_h26,
                "phone": add_phone,
                "company": add_company,
                "member_type": add_type if add_type else pd.NA,
                "notes": add_notes,
            }])
            members = pd.concat([members, new_row], ignore_index=True)
            save_members(members)
            _bump_table()
            st.session_state["toast_msg"] = f"{add_name} 회원이 추가되었습니다. (번호: {new_id})"
            st.rerun(scope="app")


# ── 회원 수정/삭제 다이얼로그 ──────────────────────────────────
@st.dialog("회원 정보 수정", width="large")
def edit_member_dialog(member_id: int):
    members = load_members()
    match = members[members["member_id"] == member_id]
    if match.empty:
        st.error("해당 회원을 찾을 수 없습니다.")
        return
    idx = match.index[0]
    row = members.loc[idx]

    st.markdown(
        f'<p style="color:#666; font-size:0.85rem; margin-bottom:1rem;">'
        f'<strong style="color:#13355b;">{row["name"]}</strong> 회원 정보를 수정합니다.</p>',
        unsafe_allow_html=True,
    )

    col_a, col_b = st.columns(2)
    new_name = col_a.text_input("성명", value=str(row["name"]))
    new_birth = col_b.number_input(
        "출생년도", value=int(row["birth_year"]),
        min_value=1940, max_value=2010
    )

    col_c, col_d = st.columns(2)
    h25_val = row["handicap_2025"] if pd.notna(row["handicap_2025"]) else 0.0
    new_h25 = col_c.number_input(
        "25핸디 (0=없음)", value=float(h25_val),
        min_value=0.0, max_value=120.0, step=1.0
    )
    new_h26 = col_d.number_input(
        "26핸디", value=float(row["handicap_2026"]),
        min_value=0.0, max_value=120.0, step=1.0
    )

    col_e, col_f = st.columns(2)
    new_phone = col_e.text_input("핸드폰", value=str(row["phone"]))
    new_company = col_f.text_input("직장명", value=str(row["company"]))

    col_g, col_h = st.columns(2)
    type_options = ["", "정회원", "준회원"]
    current_type = str(row["member_type"]) if pd.notna(row["member_type"]) else ""
    type_idx = type_options.index(current_type) if current_type in type_options else 0
    new_type = col_g.selectbox("CC회원 (동부산CC)", type_options, index=type_idx)
    new_notes = col_h.text_input("기타", value=str(row.get("notes", "")))

    st.divider()

    col_save, col_delete = st.columns([3, 1])

    if col_save.button("저장", type="primary", width="stretch"):
        members.at[idx, "name"] = new_name
        members.at[idx, "birth_year"] = new_birth
        members.at[idx, "handicap_2025"] = new_h25 if new_h25 > 0 else pd.NA
        members.at[idx, "handicap_2026"] = new_h26
        members.at[idx, "phone"] = new_phone
        members.at[idx, "company"] = new_company
        members.at[idx, "member_type"] = new_type if new_type else pd.NA
        members.at[idx, "notes"] = new_notes
        save_members(members)
        _bump_table()
        st.session_state["toast_msg"] = f"{new_name} 회원 정보가 저장되었습니다."
        st.rerun(scope="app")

    if not st.session_state.get("confirm_delete_dialog"):
        if col_delete.button("삭제", type="secondary", width="stretch"):
            st.session_state["confirm_delete_dialog"] = True
            st.rerun()
    else:
        st.warning(f"정말로 **{row['name']}** 회원을 삭제하시겠습니까?")
        col_yes, col_no = st.columns(2)
        if col_yes.button("삭제 확인", type="primary"):
            members = members[members["member_id"] != member_id].reset_index(drop=True)
            save_members(members)
            _bump_table()
            st.session_state["toast_msg"] = f"{row['name']} 회원이 삭제되었습니다."
            st.rerun(scope="app")
        if col_no.button("취소"):
            st.session_state.pop("confirm_delete_dialog", None)
            st.rerun()


# ── 메인 페이지 ────────────────────────────────────────────────
members = load_members()

total = len(members)
new_count = int(members.apply(is_new_member, axis=1).sum())
existing_count = total - new_count

# 헤더 + 요약 + 신규등록 버튼을 한 줄로
col_hdr, col_spacer, col_btn = st.columns([4, 3, 1.2])
col_hdr.markdown(
    f'\U0001F465 **회원관리** &nbsp;<span style="font-size:0.82rem;color:#888;">'
    f"전체 {total} (기존 {existing_count} / 신규 {new_count})</span>",
    unsafe_allow_html=True,
)
register_clicked = col_btn.button("\u2795 신규등록", type="primary")

# 회원 목록
edit_member_id = None

if members.empty:
    st.info("등록된 회원이 없습니다.")
else:
    display_df = members.copy()
    display_df["신규"] = display_df.apply(
        lambda r: "\U0001F195" if is_new_member(r) else "", axis=1
    )
    display_df["member_type"] = display_df["member_type"].fillna("")

    show_cols = [
        "member_id", "name", "birth_year",
        "handicap_2025", "handicap_2026",
        "phone", "company", "member_type", "신규",
    ]
    display_df = display_df[show_cols]
    display_df.columns = [
        "No", "성명", "출생",
        "25H", "26H",
        "핸드폰", "직장", "CC", "N",
    ]

    table_key = f"member_table_{st.session_state['table_ver']}"

    event = st.dataframe(
        display_df,
        width="stretch",
        hide_index=True,
        height=min(35 * len(display_df) + 40, 950),
        on_select="rerun",
        selection_mode="single-row",
        key=table_key,
        column_config={
            "No": st.column_config.NumberColumn(width=55),
            "성명": st.column_config.TextColumn(width=75),
            "출생": st.column_config.NumberColumn(width=60, format="%d"),
            "25H": st.column_config.NumberColumn(width=60),
            "26H": st.column_config.NumberColumn(width=60),
            "핸드폰": st.column_config.TextColumn(width=130),
            "직장": st.column_config.TextColumn(width=110),
            "CC": st.column_config.TextColumn(width=70),
            "N": st.column_config.TextColumn(width=45),
        },
    )

    selected_rows = event.selection.rows
    if selected_rows:
        sel_idx = selected_rows[0]
        if sel_idx < len(members):
            edit_member_id = int(members.iloc[sel_idx]["member_id"])


# ── 다이얼로그 호출 (한 번에 하나만, 버튼 우선) ──────────────
if register_clicked:
    register_member_dialog()
elif edit_member_id is not None:
    edit_member_dialog(edit_member_id)

# 토스트 메시지
if "toast_msg" in st.session_state:
    st.toast(st.session_state.pop("toast_msg"))
