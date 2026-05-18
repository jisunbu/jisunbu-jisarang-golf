"""조편성 페이지 - 라운딩 설정 + 자동 조편성 + 수동 조정 + 내보내기 통합"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import streamlit as st
import pandas as pd
from datetime import date
from statistics import mean
from utils.data_manager import (
    load_members, is_new_member, get_pairing_matrix, save_round_result,
)
from utils.group_optimizer import (
    Participant, GroupSlot, assign_groups, swap_member, remove_member,
    calculate_cost, calculate_cost_breakdown,
    EVENT_PROFILES, EVENT_LABELS,
)
import copy
import time
from utils.styles import inject_css

inject_css()

COURSES = ["LAKE", "HILL", "VALLEY"]


def _compute_sizes(n: int, n_groups: int) -> list[int]:
    if n_groups == 0:
        return []
    base = n // n_groups
    remainder = n % n_groups
    return [base + (1 if i < remainder else 0) for i in range(n_groups)]


def _build_participants(members_df, selected_ids):
    """선택된 회원 ID로 Participant 리스트 생성."""
    participants = []
    for _, row in members_df.iterrows():
        if int(row["member_id"]) in selected_ids:
            participants.append(Participant(
                member_id=int(row["member_id"]),
                name=str(row["name"]),
                handicap=float(row["handicap_2026"]),
                is_new=is_new_member(row),
                birth_year=int(row["birth_year"]),
            ))
    return participants


def _build_slots(slots_data, n_groups):
    """슬롯 데이터로 GroupSlot 리스트 생성."""
    return [
        GroupSlot(
            group_no=i + 1,
            course=slots_data[i]["course"],
            tee_time=slots_data[i]["tee_time"],
        )
        for i in range(n_groups)
    ]


def _generate_kakao_text(groups, slots, round_date):
    """카카오톡 공유용 텍스트 생성."""
    lines = [
        "\u26f3 지사랑골프모임 조편성",
        f"\U0001F4C5 {round_date} | 동부산CC",
        "=" * 28,
    ]
    for group, slot in zip(groups, slots):
        lines.append("")
        lines.append(f"\U0001F3CC\uFE0F {slot.group_no}조 | {slot.course} {slot.tee_time}")
        lines.append("-" * 25)
        for j, p in enumerate(group, 1):
            tag = " \U0001F195" if p.is_new else ""
            lines.append(f"  {j}. {p.name} (H:{p.handicap:.0f}){tag}")
        if group:
            avg = mean(p.handicap for p in group)
            lines.append(f"  평균 핸디: {avg:.1f}")
    return "\n".join(lines)


def _save_round(groups, slots, round_date):
    """조편성 결과를 이력 CSV로 저장."""
    rows = []
    for group, slot in zip(groups, slots):
        for p in group:
            rows.append({
                "round_date": round_date,
                "member_id": p.member_id,
                "name": p.name,
                "group_no": slot.group_no,
                "course": slot.course,
                "tee_time": slot.tee_time,
            })
    df = pd.DataFrame(rows)
    save_round_result(df, round_date)


# ===== 페이지 시작 =====
st.header("\u26f3 조편성")

members = load_members()
if members.empty:
    st.warning("회원 데이터가 없습니다. 먼저 회원관리에서 회원을 등록해주세요.")
    st.stop()

# --- 1. 라운딩 설정 (expander) ---
has_result = st.session_state.get("current_groups") is not None

with st.expander("\U0001F4CB 라운딩 설정", expanded=not has_result):
    st.markdown('<div class="compact-inputs">', unsafe_allow_html=True)

    # 기본 정보 + 조별 설정을 한 줄로
    col_date, col_groups, col_event = st.columns([1.2, 0.8, 1])
    round_date_val = col_date.date_input("날짜", value=date.today())
    n_groups = col_groups.number_input(
        "조 수", min_value=2, max_value=4, value=4, step=1
    )
    event_keys = list(EVENT_LABELS.keys())
    event_type = col_event.selectbox(
        "형식",
        options=event_keys,
        format_func=lambda k: EVENT_LABELS[k],
    )

    # 조별 코스/티타임 — 2조씩 같은 코스, 기본값 LAKE/HILL
    _DEFAULT_SLOTS = [
        {"course": "LAKE", "tee_time": "07:00"},
        {"course": "LAKE", "tee_time": "07:06"},
        {"course": "HILL", "tee_time": "07:00"},
        {"course": "HILL", "tee_time": "07:06"},
    ]
    if "round_slots" not in st.session_state or len(st.session_state["round_slots"]) != n_groups:
        st.session_state["round_slots"] = [
            {"course": _DEFAULT_SLOTS[i]["course"], "tee_time": _DEFAULT_SLOTS[i]["tee_time"]}
            if i < len(_DEFAULT_SLOTS)
            else {"course": "LAKE", "tee_time": "07:00"}
            for i in range(n_groups)
        ]

    slots_data = st.session_state["round_slots"]

    slot_cols = st.columns(n_groups)
    for i in range(n_groups):
        with slot_cols[i]:
            slots_data[i]["course"] = st.selectbox(
                f"{i+1}조 코스", COURSES,
                index=COURSES.index(slots_data[i]["course"]),
                key=f"course_{i}", label_visibility="collapsed",
            )
            slots_data[i]["tee_time"] = st.text_input(
                f"{i+1}조 티타임", value=slots_data[i]["tee_time"],
                key=f"tee_{i}", label_visibility="collapsed",
            )

    st.session_state["round_slots"] = slots_data
    st.markdown('</div>', unsafe_allow_html=True)

    # 참가자 선택
    if "selected_members" not in st.session_state:
        st.session_state["selected_members"] = []

    # 체크박스 상태로부터 실제 선택 목록을 먼저 구성
    selected = []
    for _, member in members.iterrows():
        mid = int(member["member_id"])
        key = f"member_{mid}"
        if key in st.session_state:
            if st.session_state[key]:
                selected.append(mid)
        elif mid in st.session_state["selected_members"]:
            selected.append(mid)

    col_title, col_all, col_clear = st.columns([3, 1, 1])
    col_title.markdown(f"**참가자** ({len(selected)}/{len(members)})")
    if col_all.button("전체선택", key="sel_all"):
        st.session_state["selected_members"] = members["member_id"].tolist()
        for mid in members["member_id"]:
            st.session_state[f"member_{int(mid)}"] = True
        st.rerun()
    if col_clear.button("전체해제", key="sel_clear"):
        st.session_state["selected_members"] = []
        for mid in members["member_id"]:
            st.session_state[f"member_{int(mid)}"] = False
        st.rerun()

    # 회원을 5열로 콤팩트 표시
    st.markdown('<div class="compact-checks">', unsafe_allow_html=True)
    n_cols = 5
    member_rows = [members.iloc[i : i + n_cols] for i in range(0, len(members), n_cols)]

    selected = []
    for row_members in member_rows:
        chk_cols = st.columns(n_cols)
        for j, (_, member) in enumerate(row_members.iterrows()):
            mid = int(member["member_id"])
            name = member["name"]
            h26 = member["handicap_2026"]
            is_new = is_new_member(member)
            label = f"{name}({h26:.0f})"
            if is_new:
                label += "\U0001F195"

            checked = chk_cols[j].checkbox(
                label, value=(mid in st.session_state["selected_members"]), key=f"member_{mid}"
            )
            if checked:
                selected.append(mid)

    st.markdown('</div>', unsafe_allow_html=True)
    st.session_state["selected_members"] = selected

# --- 변수 준비 (expander 바깥) ---
round_date = round_date_val.isoformat()
selected_ids = st.session_state.get("selected_members", [])
n_selected = len(selected_ids)
min_required = n_groups * 2
enough = n_selected >= min_required

weights = EVENT_PROFILES.get(event_type, EVENT_PROFILES["standard"])
event_label = EVENT_LABELS.get(event_type, "일반라운딩")

# 정보 + 실행 버튼을 한 줄에
group_sizes = _compute_sizes(n_selected, n_groups) if n_selected > 0 else []
size_str = "-".join(str(s) for s in group_sizes) if group_sizes else "0"

col_info, col_btn1, col_btn2 = st.columns([3, 1.5, 1.5])
col_info.markdown(
    f"\U0001F4C5 **{round_date}** &nbsp;|&nbsp; "
    f"**{n_selected}명** ({size_str}) &nbsp;|&nbsp; "
    f"**{n_groups}조** &nbsp;|&nbsp; {event_label}"
)
run_clicked = col_btn1.button(
    "\U0001F3B2 조편성 실행", type="primary",
    width="stretch", disabled=not enough,
)
rerun_clicked = col_btn2.button(
    "\U0001F504 다시 편성", width="stretch", disabled=not enough,
)

if run_clicked or rerun_clicked:
    participants = _build_participants(members, selected_ids)
    slots = _build_slots(slots_data, n_groups)
    pairing_history = get_pairing_matrix(selected_ids)

    seed = None if rerun_clicked else 42
    with st.spinner("최적 조편성 탐색 중..."):
        groups, cost = assign_groups(
            participants, slots, pairing_history,
            iterations=5000, seed=seed, weights=weights,
        )
    st.session_state["current_groups"] = groups
    st.session_state["current_cost"] = cost
    st.session_state["current_round_date"] = round_date
    st.session_state["current_n_groups"] = n_groups
    st.session_state["current_slots_data"] = slots_data
    st.session_state["current_event_type"] = event_type
    st.rerun()

# --- 3. 결과 표시 ---
groups = st.session_state.get("current_groups")
if not groups:
    if enough:
        st.caption("위 버튼을 눌러 자동 조편성을 실행하세요.")
    st.stop()

# 결과 표시에 사용할 설정값 복원
r_date = st.session_state.get("current_round_date", round_date)
r_n_groups = st.session_state.get("current_n_groups", n_groups)
r_slots_data = st.session_state.get("current_slots_data", slots_data)
r_event_type = st.session_state.get("current_event_type", event_type)
r_weights = EVENT_PROFILES.get(r_event_type, EVENT_PROFILES["standard"])

slots = _build_slots(r_slots_data, r_n_groups)
pairing_history = get_pairing_matrix(
    list({p.member_id for g in groups for p in g})
)

cost = st.session_state.get("current_cost", 0)

# OB/YB 기준 계산
_ob_ids = set()
if r_event_type == "ob_yb_match":
    _all_p = sorted(
        [p for g in groups for p in g if p.birth_year > 0],
        key=lambda p: p.birth_year,
    )
    _ob_ids = {p.member_id for p in _all_p[: len(_all_p) // 2]}

st.divider()

# 조별 카드 레이아웃
n_cols_display = min(r_n_groups, 4)
rows_needed = (r_n_groups + n_cols_display - 1) // n_cols_display

for row_idx in range(rows_needed):
    cols = st.columns(n_cols_display)
    for col_idx in range(n_cols_display):
        group_idx = row_idx * n_cols_display + col_idx
        if group_idx >= r_n_groups:
            break
        slot = slots[group_idx]
        group = groups[group_idx]

        with cols[col_idx]:
            st.markdown(f"**{slot.group_no}조** {slot.course} {slot.tee_time}")
            if group:
                data = []
                for p in group:
                    if r_event_type == "ob_yb_match" and _ob_ids and p.birth_year > 0:
                        tag = "OB" if p.member_id in _ob_ids else "YB"
                    elif p.is_new:
                        tag = "\U0001F195"
                    else:
                        tag = ""
                    data.append({
                        "성명": p.name,
                        "H": f"{p.handicap:.0f}",
                        "": tag,
                    })
                df = pd.DataFrame(data)
                st.dataframe(df, hide_index=True, width="stretch",
                             height=35 * len(group) + 38)

                avg_h = mean(p.handicap for p in group)
                caption = f"평균H: {avg_h:.1f} | {len(group)}명"
                if r_event_type == "ob_yb_match" and _ob_ids:
                    ob_cnt = sum(1 for p in group if p.member_id in _ob_ids)
                    yb_cnt = len(group) - ob_cnt
                    caption += f" | OB:{ob_cnt} YB:{yb_cnt}"
                st.caption(caption)
            else:
                st.caption("배정 없음")

# --- 메모 + 이력저장 ---
if "round_memo" not in st.session_state:
    st.session_state["round_memo"] = ""

col_memo, col_save = st.columns([5, 1])
round_memo = col_memo.text_input(
    "\U0001F4DD 메모 (PDF에 출력)",
    value=st.session_state["round_memo"],
    placeholder="예: 중식 예약 16명, 프로샵 이용",
    key="memo_input",
)
st.session_state["round_memo"] = round_memo

with col_save:
    st.markdown("<br>", unsafe_allow_html=True)
    if st.button("\U0001F4BE 이력저장", type="primary", width="stretch"):
        _save_round(groups, slots, r_date)
        st.toast(f"{r_date} 조편성 이력이 저장되었습니다.")

# --- 4. 수동 조정 + 내보내기 ---
if "removed_members" not in st.session_state:
    st.session_state["removed_members"] = []

group_choices = [f"{i + 1}조" for i in range(r_n_groups)]

with st.expander("수동 조정 / 내보내기"):
    all_members_in_groups = [
        (p.member_id, p.name, gi)
        for gi, g in enumerate(groups)
        for p in g
    ]
    member_options = {
        f"{name} ({gi + 1}조)": (mid, gi)
        for mid, name, gi in all_members_in_groups
    }

    tab_move, tab_remove, tab_guest, tab_export = st.tabs(
        ["\U0001F504 조이동", "\u274C 제외/복귀", "\U0001F464 게스트", "\U0001F4E4 내보내기"]
    )

    # --- 탭1: 조 이동 ---
    with tab_move:
        col_m, col_t, col_go = st.columns([3, 2, 1])
        selected_member_label = col_m.selectbox(
            "이동할 회원", list(member_options.keys()), key="move_member"
        )
        target_group = col_t.selectbox("이동할 조", group_choices, key="move_target")

        if col_go.button("이동", width="stretch"):
            if selected_member_label and target_group:
                mid, _ = member_options[selected_member_label]
                target_idx = int(target_group.replace("조", "")) - 1
                new_groups = swap_member(groups, mid, target_idx)
                new_cost = calculate_cost(new_groups, pairing_history, r_weights)
                st.session_state["current_groups"] = new_groups
                st.session_state["current_cost"] = new_cost
                st.rerun()

    # --- 탭2: 회원 제외/복귀 ---
    with tab_remove:
        col_rm, col_rm_btn = st.columns([4, 1])
        rm_label = col_rm.selectbox(
            "제외할 회원", list(member_options.keys()), key="remove_member"
        )
        if col_rm_btn.button("\u274C 제외", width="stretch"):
            if rm_label:
                mid, _ = member_options[rm_label]
                new_groups, removed_p = remove_member(groups, mid)
                if removed_p:
                    st.session_state["removed_members"].append(removed_p)
                    new_cost = calculate_cost(new_groups, pairing_history, r_weights)
                    st.session_state["current_groups"] = new_groups
                    st.session_state["current_cost"] = new_cost
                    st.rerun()

        st.divider()

        removed = st.session_state.get("removed_members", [])
        ids_in_groups = {p.member_id for g in groups for p in g}
        removed_ids = {p.member_id for p in removed}

        restore_options = {}
        for i, p in enumerate(removed):
            restore_options[f"{p.name} (H:{p.handicap:.0f}) - 제외됨"] = ("removed", i, p)
        for _, row in members.iterrows():
            mid = int(row["member_id"])
            if mid not in ids_in_groups and mid not in removed_ids:
                p = Participant(
                    member_id=mid,
                    name=str(row["name"]),
                    handicap=float(row["handicap_2026"]),
                    is_new=is_new_member(row),
                    birth_year=int(row["birth_year"]),
                )
                restore_options[f"{p.name} (H:{p.handicap:.0f}) - 미참석"] = ("absent", -1, p)

        if restore_options:
            col_re, col_re_grp, col_re_btn = st.columns([3, 2, 1])
            re_label = col_re.selectbox(
                "복귀할 회원", list(restore_options.keys()), key="restore_member"
            )
            re_group = col_re_grp.selectbox(
                "배정할 조", group_choices, key="restore_target"
            )
            if col_re_btn.button("\u2705 복귀", width="stretch"):
                if re_label:
                    source, idx, participant = restore_options[re_label]
                    if source == "removed":
                        removed.pop(idx)
                        st.session_state["removed_members"] = removed
                    target_idx = int(re_group.replace("조", "")) - 1
                    new_groups = copy.deepcopy(groups)
                    new_groups[target_idx].append(participant)
                    new_cost = calculate_cost(new_groups, pairing_history, r_weights)
                    st.session_state["current_groups"] = new_groups
                    st.session_state["current_cost"] = new_cost
                    st.rerun()
        else:
            st.caption("복귀 가능한 회원이 없습니다.")

    # --- 탭3: 게스트 추가 ---
    with tab_guest:
        col_gn, col_gh, col_gg, col_gb = st.columns([3, 1.5, 1.5, 1])
        guest_name = col_gn.text_input("이름", key="guest_name")
        guest_handicap = col_gh.number_input(
            "핸디", min_value=0.0, max_value=120.0, value=90.0,
            step=1.0, key="guest_handicap"
        )
        guest_group = col_gg.selectbox(
            "조", group_choices, key="guest_target"
        )
        if col_gb.button("\U0001F464 추가", width="stretch"):
            if guest_name.strip():
                guest_id = -int(time.time() * 1000) % 100000
                guest = Participant(
                    member_id=-guest_id,
                    name=f"{guest_name.strip()}(G)",
                    handicap=float(guest_handicap),
                    is_new=False,
                    birth_year=0,
                )
                target_idx = int(guest_group.replace("조", "")) - 1
                new_groups = copy.deepcopy(groups)
                new_groups[target_idx].append(guest)
                new_cost = calculate_cost(new_groups, pairing_history, r_weights)
                st.session_state["current_groups"] = new_groups
                st.session_state["current_cost"] = new_cost
                st.rerun()
            else:
                st.warning("게스트 이름을 입력해주세요.")

    # --- 탭4: 내보내기 ---
    with tab_export:
        col_e1, col_e2, col_e3 = st.columns(3)

        with col_e1:
            try:
                from utils.export_helper import generate_pdf
                pdf_bytes = generate_pdf(groups, slots, r_date, memo=round_memo)
                st.download_button(
                    "\U0001F4C4 PDF",
                    data=pdf_bytes,
                    file_name=f"조편성_{r_date}.pdf",
                    mime="application/pdf",
                    width="stretch",
                )
            except Exception as e:
                st.error(f"PDF 실패: {e}")

        with col_e2:
            try:
                from utils.export_helper import generate_group_image
                img_bytes = generate_group_image(groups, slots, r_date)
                st.download_button(
                    "\U0001F5BC\uFE0F 이미지",
                    data=img_bytes,
                    file_name=f"조편성_{r_date}.png",
                    mime="image/png",
                    width="stretch",
                )
            except Exception as e:
                st.error(f"이미지 실패: {e}")

        with col_e3:
            try:
                from utils.export_helper import generate_excel
                excel_bytes = generate_excel(groups, slots, r_date)
                st.download_button(
                    "\U0001F4CA 엑셀",
                    data=excel_bytes,
                    file_name=f"조편성_{r_date}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    width="stretch",
                )
            except Exception as e:
                st.error(f"엑셀 실패: {e}")

        # 카카오톡 텍스트
        text = _generate_kakao_text(groups, slots, r_date)
        st.text_area("카카오톡용", value=text, height=200)
