"""내보내기 모듈 - PDF(팩스용), 카카오톡용 이미지, 엑셀 내보내기"""

import io
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
from statistics import mean

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
import pandas as pd

from utils.data_manager import FONTS_DIR, load_config
from utils.group_optimizer import Participant, GroupSlot


def _setup_korean_font():
    """한글 폰트 설정 (Windows/Linux 모두 대응)."""
    # 1. 번들 폰트(fonts/malgun.ttf) 우선 사용 — Linux(Streamlit Cloud) 대응
    bundled = FONTS_DIR / "malgun.ttf"
    if bundled.exists():
        fm.fontManager.addfont(str(bundled))
        prop = fm.FontProperties(fname=str(bundled))
        plt.rcParams["font.family"] = prop.get_name()
        plt.rcParams["axes.unicode_minus"] = False
        return

    # 2. 시스템 폰트 폴백 (Windows)
    korean_fonts = ["Malgun Gothic", "NanumGothic", "AppleGothic"]
    for font_name in korean_fonts:
        for f in fm.findSystemFonts():
            try:
                fp = fm.FontProperties(fname=f)
                if font_name.lower() in fp.get_name().lower():
                    plt.rcParams["font.family"] = fp.get_name()
                    plt.rcParams["axes.unicode_minus"] = False
                    return
            except Exception:
                continue

    # 3. 최종 폴백
    plt.rcParams["font.family"] = "sans-serif"
    plt.rcParams["axes.unicode_minus"] = False


def generate_group_image(
    groups: list[list[Participant]],
    slots: list[GroupSlot],
    round_date: str,
) -> bytes:
    """조편성 결과를 PNG 이미지로 생성."""
    _setup_korean_font()

    n_groups = len(groups)
    n_cols = min(n_groups, 2)
    n_rows = (n_groups + n_cols - 1) // n_cols

    fig, axes = plt.subplots(
        n_rows, n_cols,
        figsize=(7 * n_cols, 3.5 * n_rows + 1),
    )
    fig.suptitle(
        f"지사랑골프모임 조편성  |  {round_date}  |  동부산CC",
        fontsize=16, fontweight="bold", y=0.98,
    )

    # axes를 2D 배열로 통일
    if n_groups == 1:
        axes = [[axes]]
    elif n_rows == 1:
        axes = [axes if isinstance(axes, (list,)) else list(axes)]
    elif n_cols == 1:
        axes = [[ax] for ax in axes]

    for idx in range(n_groups):
        r = idx // n_cols
        c = idx % n_cols
        ax = axes[r][c]

        slot = slots[idx]
        group = groups[idx]

        ax.set_title(
            f"{slot.group_no}조  |  {slot.course}  {slot.tee_time}",
            fontsize=13, fontweight="bold", pad=10,
        )

        if group:
            col_labels = ["", "성명", "핸디", "구분"]
            table_data = []
            for j, p in enumerate(group, 1):
                tag = "신규" if p.is_new else ""
                table_data.append([str(j), p.name, f"{p.handicap:.0f}", tag])

            avg_h = mean(p.handicap for p in group)
            table_data.append(["", "평균", f"{avg_h:.1f}", ""])

            table = ax.table(
                cellText=table_data,
                colLabels=col_labels,
                loc="center",
                cellLoc="center",
            )
            table.auto_set_font_size(False)
            table.set_fontsize(11)
            table.scale(1.0, 1.6)

            # 헤더 스타일
            for j in range(len(col_labels)):
                cell = table[0, j]
                cell.set_facecolor("#2E7D32")
                cell.set_text_props(color="white", fontweight="bold")

            # 마지막 행 (평균) 스타일
            last_row = len(table_data)
            for j in range(len(col_labels)):
                cell = table[last_row, j]
                cell.set_facecolor("#E8F5E9")
                cell.set_text_props(fontweight="bold")

        ax.axis("off")

    # 남는 셀 비우기
    total_cells = n_rows * n_cols
    for idx in range(n_groups, total_cells):
        r = idx // n_cols
        c = idx % n_cols
        axes[r][c].axis("off")

    plt.tight_layout(rect=[0, 0, 1, 0.95])

    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    buf.seek(0)
    return buf.getvalue()


def generate_excel(
    groups: list[list[Participant]],
    slots: list[GroupSlot],
    round_date: str,
) -> bytes:
    """조편성 결과를 Excel 파일로 생성."""
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        # 전체 요약 시트
        all_rows = []
        for group, slot in zip(groups, slots):
            for p in group:
                all_rows.append({
                    "조": f"{slot.group_no}조",
                    "코스": slot.course,
                    "티타임": slot.tee_time,
                    "성명": p.name,
                    "핸디캡": p.handicap,
                    "구분": "신규" if p.is_new else "기존",
                })
        summary_df = pd.DataFrame(all_rows)
        summary_df.to_excel(writer, sheet_name="전체", index=False)

        # 조별 시트
        for group, slot in zip(groups, slots):
            if not group:
                continue
            df = pd.DataFrame([{
                "성명": p.name,
                "핸디캡": p.handicap,
                "구분": "신규" if p.is_new else "기존",
            } for p in group])

            avg_row = pd.DataFrame([{
                "성명": "평균",
                "핸디캡": mean(p.handicap for p in group),
                "구분": "",
            }])
            df = pd.concat([df, avg_row], ignore_index=True)
            sheet_name = f"{slot.group_no}조_{slot.course}"
            df.to_excel(writer, sheet_name=sheet_name, index=False)

    buf.seek(0)
    return buf.getvalue()


# --- PDF 생성 (팩스용 공식 문서) ---

_WEEKDAYS_KR = ["월요일", "화요일", "수요일", "목요일", "금요일", "토요일", "일요일"]


def _format_tee_time(tee_time: str) -> str:
    """'07:30' → '07시30분' 변환."""
    parts = tee_time.strip().split(":")
    if len(parts) == 2:
        return f"{parts[0]}시{parts[1]}분"
    return tee_time


def _format_date_kr(round_date: str) -> str:
    """'2026-05-20' → '2026년5월20일 수요일' 변환."""
    try:
        dt = datetime.strptime(round_date, "%Y-%m-%d")
    except ValueError:
        dt = date.fromisoformat(round_date)
        dt = datetime(dt.year, dt.month, dt.day)
    weekday = _WEEKDAYS_KR[dt.weekday()]
    return f"{dt.year}년{dt.month}월{dt.day}일 {weekday}"


def _get_font_path(bold: bool = False) -> str:
    """한글 폰트 경로 반환 (개발/배포 겸용)."""
    filename = "malgunbd.ttf" if bold else "malgun.ttf"
    # 프로젝트 fonts/ 디렉토리
    font_path = FONTS_DIR / filename
    if font_path.exists():
        return str(font_path)
    # 시스템 폰트 폴백 (Windows)
    sys_font = Path(f"C:/Windows/Fonts/{filename}")
    if sys_font.exists():
        return str(sys_font)
    raise FileNotFoundError(f"한글 폰트를 찾을 수 없습니다: {filename}")


def generate_pdf(
    groups: list[list[Participant]],
    slots: list[GroupSlot],
    round_date: str,
    memo: str = "",
) -> bytes:
    """팩스 전송용 PDF 생성 (동부산CC 공식 양식).

    양식:
      지사랑회 조편성 (2026년5월15일 목요일)
      수신: 동부산컨트리클럽            Fax: 055-380-7123
      ──────────────────────────────
      Lake 코스
      1조(07시00분)  박관호(88) 홍성무(85) 김정수(82) 양은석(90)
      ...
      ──────────────────────────────
      [메모 내용]
      ──────────────────────────────
      회장: 박관호  H.P. 010-9828-8055
      총무: 윤순철  H.P. 010-4588-4249
    """
    from fpdf import FPDF  # 함수 내부 import (모듈 로딩 격리)

    config = load_config()

    pdf = FPDF(orientation="P", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=False)
    pdf.add_page()

    # 폰트 등록
    font_regular = _get_font_path(bold=False)
    font_bold = _get_font_path(bold=True)
    pdf.add_font("malgun", "", font_regular, uni=True)
    pdf.add_font("malgun", "B", font_bold, uni=True)

    page_w = 210
    margin = 15
    content_w = page_w - margin * 2

    # --- 제목 ---
    pdf.set_font("malgun", "B", 18)
    title_date = _format_date_kr(round_date)
    pdf.set_xy(margin, 15)
    pdf.cell(content_w, 12, f"지사랑회 조편성 ({title_date})", align="C")

    # --- 수신/팩스 ---
    pdf.set_font("malgun", "", 11)
    cc_name = config.get("cc_name", "동부산컨트리클럽")
    fax_number = config.get("fax_number", "055-380-7123")

    pdf.set_xy(margin, 32)
    pdf.cell(content_w / 2, 7, f"수신: {cc_name}")
    pdf.set_xy(margin + content_w / 2, 32)
    pdf.cell(content_w / 2, 7, f"Fax: {fax_number}", align="R")

    # --- 구분선 (수신 아래) ---
    y = 41
    pdf.set_draw_color(0, 0, 0)
    pdf.set_line_width(0.5)
    pdf.line(margin, y, margin + content_w, y)
    y += 5

    # --- 코스별 그룹핑 ---
    course_groups: dict[str, list] = defaultdict(list)
    for slot, group in zip(slots, groups):
        course_groups[slot.course].append((slot, group))

    line_h = 7.0

    for course_name, course_entries in course_groups.items():
        # 코스 헤더
        pdf.set_font("malgun", "B", 13)
        display_course = course_name.capitalize() + " 코스"
        pdf.set_xy(margin, y)
        pdf.cell(content_w, 9, display_course, align="C")
        y += 11

        # 각 조 출력
        for slot, group in course_entries:
            if not group:
                continue
            # 조번호(시간)
            time_str = _format_tee_time(slot.tee_time)
            label = f"{slot.group_no}조({time_str})"

            pdf.set_xy(margin, y)
            pdf.set_font("malgun", "B", 11)
            pdf.cell(34, line_h, label)

            # 회원 나열
            pdf.set_font("malgun", "", 11)
            x_offset = margin + 35
            for p in group:
                member_str = f"{p.name}({p.handicap:.0f})"
                pdf.set_xy(x_offset, y)
                pdf.cell(33, line_h, member_str)
                x_offset += 33

            y += line_h + 2

        y += 5  # 코스 간 간격

    # --- 구분선 (코스 아래) ---
    pdf.set_line_width(0.5)
    pdf.line(margin, y, margin + content_w, y)
    y += 6

    # --- 메모 섹션 ---
    if memo and memo.strip():
        pdf.set_font("malgun", "B", 11)
        pdf.set_xy(margin, y)
        pdf.cell(14, 7, "메모:")
        pdf.set_font("malgun", "", 11)
        pdf.set_xy(margin + 15, y)
        pdf.multi_cell(content_w - 15, 7, memo.strip())
        y = pdf.get_y() + 4

        pdf.set_line_width(0.5)
        pdf.line(margin, y, margin + content_w, y)
        y += 8
    else:
        y += 4

    # --- 회장/총무 연락처 ---
    president_name = config.get("president_name", "박관호")
    president_phone = config.get("president_phone", "010-9828-8055")
    secretary_name = config.get("secretary_name", "윤순철")
    secretary_phone = config.get("secretary_phone", "010-4588-4249")

    pdf.set_font("malgun", "", 11)
    pdf.set_xy(margin, y)
    pdf.cell(content_w, 7, f"회장: {president_name}  H.P. {president_phone}")
    y += 8
    pdf.set_xy(margin, y)
    pdf.cell(content_w, 7, f"총무: {secretary_name}  H.P. {secretary_phone}")

    return bytes(pdf.output())


def generate_history_pdf(round_df: pd.DataFrame, round_date: str) -> bytes:
    """조편성 이력 조회 결과를 PDF로 생성."""
    from fpdf import FPDF

    pdf = FPDF(orientation="P", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=False)
    pdf.add_page()

    font_regular = _get_font_path(bold=False)
    font_bold = _get_font_path(bold=True)
    pdf.add_font("malgun", "", font_regular, uni=True)
    pdf.add_font("malgun", "B", font_bold, uni=True)

    page_w = 210
    margin = 15
    content_w = page_w - margin * 2

    # 제목
    pdf.set_font("malgun", "B", 16)
    title_date = _format_date_kr(round_date)
    pdf.set_xy(margin, 15)
    pdf.cell(content_w, 10, f"지사랑회 조편성 이력 ({title_date})", align="C")

    # 참가 인원
    n_participants = len(round_df)
    groups_in_round = sorted(round_df["group_no"].unique())
    n_groups = len(groups_in_round)

    pdf.set_font("malgun", "", 10)
    pdf.set_xy(margin, 28)
    pdf.cell(content_w, 7, f"참가자 {n_participants}명 | {n_groups}조 | 동부산CC", align="C")

    # 구분선
    y = 38
    pdf.set_draw_color(0, 0, 0)
    pdf.set_line_width(0.5)
    pdf.line(margin, y, margin + content_w, y)
    y += 5

    # 코스별 그룹핑
    course_groups: dict[str, list] = defaultdict(list)
    for group_no in groups_in_round:
        group_df = round_df[round_df["group_no"] == group_no]
        course = group_df["course"].iloc[0] if "course" in group_df.columns else ""
        tee_time = group_df["tee_time"].iloc[0] if "tee_time" in group_df.columns else ""
        names = group_df["name"].tolist()
        course_groups[course].append((group_no, tee_time, names))

    line_h = 7.0

    for course_name, entries in course_groups.items():
        if course_name:
            pdf.set_font("malgun", "B", 12)
            pdf.set_xy(margin, y)
            pdf.cell(content_w, 9, f"{course_name.capitalize()} 코스", align="C")
            y += 10

        for group_no, tee_time, names in entries:
            time_str = _format_tee_time(tee_time) if tee_time else ""
            label = f"{group_no}조({time_str})" if time_str else f"{group_no}조"

            pdf.set_xy(margin, y)
            pdf.set_font("malgun", "B", 11)
            pdf.cell(30, line_h, label)

            pdf.set_font("malgun", "", 11)
            x_offset = margin + 31
            for name in names:
                pdf.set_xy(x_offset, y)
                pdf.cell(28, line_h, name)
                x_offset += 28

            y += line_h + 2

        y += 4

    # 구분선
    pdf.set_line_width(0.5)
    pdf.line(margin, y, margin + content_w, y)

    return bytes(pdf.output())
