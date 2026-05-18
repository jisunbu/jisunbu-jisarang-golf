"""공통 CSS 스타일 - vision_mx 디자인 시스템 적용."""

import streamlit as st

# ── 색상 팔레트 ────────────────────────────────────────────────
NAVY = "#13355b"
NAVY_LIGHT = "#1958a0"
NAVY_DARK = "#0f2c4a"
SUCCESS = "#16a34a"
DANGER = "#dc2626"
WARNING = "#d97706"
INFO = "#0891b2"

CUSTOM_CSS = """
<style>
/* ── 사이드바 ───────────────────────────────────────── */
section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #13355b 0%, #1958a0 100%);
    width: 14rem !important;
    min-width: 14rem !important;
}
section[data-testid="stSidebar"] * {
    color: #fff !important;
}
section[data-testid="stSidebar"] .stMarkdown a { color: #a3c4f3 !important; }
section[data-testid="stSidebar"] hr { border-color: rgba(255,255,255,0.2) !important; }

/* 사이드바 네비게이션 링크 */
section[data-testid="stSidebar"] a[data-testid="stSidebarNavLink"] {
    border-radius: 6px;
    margin: 2px 4px;
    padding: 0.5rem 0.75rem;
    transition: background 0.2s ease;
}
section[data-testid="stSidebar"] a[data-testid="stSidebarNavLink"]:hover {
    background: rgba(255,255,255,0.12) !important;
}
section[data-testid="stSidebar"] a[data-testid="stSidebarNavLink"][aria-current="page"] {
    background: rgba(255,255,255,0.2) !important;
    font-weight: 600;
}

/* ── 메인 콘텐츠 폭 확장 + 상단 여백 축소 ────────────── */
section.main > div.block-container {
    max-width: 100% !important;
    padding-top: 1.5rem !important;
    padding-left: 0.5rem !important;
    padding-right: 0.5rem !important;
}

/* ── 메인 헤더 ──────────────────────────────────────── */
h1, h2 {
    color: #13355b !important;
    font-weight: 700;
    letter-spacing: -0.02em;
}
h3 {
    color: #1958a0 !important;
    font-weight: 600;
}

/* ── 메트릭 카드 ────────────────────────────────────── */
div[data-testid="stMetric"] {
    background: #f8f9fa;
    border: 1px solid #e2e6ea;
    border-left: 4px solid #13355b;
    border-radius: 6px;
    padding: 0.75rem 1rem;
}
div[data-testid="stMetric"] label {
    color: #666 !important;
    font-size: 0.8125rem;
    font-weight: 500;
}
div[data-testid="stMetric"] [data-testid="stMetricValue"] {
    color: #13355b !important;
    font-weight: 700;
}

/* ── 버튼 ───────────────────────────────────────────── */
button[kind="primary"] {
    background: #13355b !important;
    border: none !important;
    border-radius: 4px !important;
    transition: all 0.2s ease !important;
}
button[kind="primary"]:hover {
    background: #0f2c4a !important;
    transform: translateY(-1px);
    box-shadow: 0 2px 8px rgba(19, 53, 91, 0.3);
}
button[kind="secondary"] {
    border: 1px solid #ddd !important;
    border-radius: 4px !important;
    color: #333 !important;
    transition: all 0.2s ease !important;
}
button[kind="secondary"]:hover {
    background: #f0f0f0 !important;
    transform: translateY(-1px);
}

/* ── 데이터프레임 / 테이블 ──────────────────────────── */
div[data-testid="stDataFrame"] {
    border: 1px solid #e2e6ea;
    border-radius: 6px;
    overflow: hidden;
    width: 100% !important;
}
div[data-testid="stDataFrame"] > div {
    width: 100% !important;
}
div[data-testid="stDataFrame"] [data-testid="glideDataEditor"] {
    font-size: 0.82rem !important;
    width: 100% !important;
}

/* ── Expander ───────────────────────────────────────── */
details[data-testid="stExpander"] {
    border: 1px solid #e2e6ea !important;
    border-radius: 6px !important;
    background: #fff;
}
details[data-testid="stExpander"] summary {
    font-weight: 600;
    color: #13355b;
}

/* ── 탭 ─────────────────────────────────────────────── */
button[data-baseweb="tab"] {
    color: #666 !important;
    font-weight: 500;
    border-bottom: 2px solid transparent !important;
    transition: all 0.2s ease;
}
button[data-baseweb="tab"][aria-selected="true"] {
    color: #13355b !important;
    font-weight: 700;
    border-bottom: 2px solid #13355b !important;
}

/* ── 다이얼로그 ─────────────────────────────────────── */
div[data-testid="stDialog"] > div {
    border-radius: 8px !important;
    box-shadow: 0 8px 30px rgba(0, 0, 0, 0.15) !important;
}

/* ── 인풋 포커스 ────────────────────────────────────── */
input:focus, textarea:focus {
    border-color: #13355b !important;
    box-shadow: 0 0 0 3px rgba(19, 53, 91, 0.1) !important;
}

/* ── 정보 박스 ──────────────────────────────────────── */
div[data-testid="stAlert"] {
    border-radius: 6px;
}

/* ── 캡션 ───────────────────────────────────────────── */
div[data-testid="stCaptionContainer"] {
    color: #999;
    font-size: 0.8125rem;
}

/* ── 디바이더 ───────────────────────────────────────── */
hr {
    border-color: #e2e6ea !important;
}

/* ── 다운로드 버튼 ──────────────────────────────────── */
a[data-testid="stDownloadButton"] button {
    border: 1px solid #13355b !important;
    color: #13355b !important;
    border-radius: 4px !important;
}
a[data-testid="stDownloadButton"] button:hover {
    background: #13355b !important;
    color: #fff !important;
}

/* ── 콤팩트 체크박스 (조편성 참가자 선택) ─────────────── */
.compact-checks div[data-testid="stCheckbox"] {
    margin-bottom: -0.6rem;
}
.compact-checks div[data-testid="stCheckbox"] label {
    font-size: 0.78rem !important;
    padding: 0.15rem 0 !important;
}
.compact-checks div[data-testid="stCheckbox"] label span {
    font-size: 0.78rem !important;
}

/* ── 콤팩트 입력 (조편성 설정) ────────────────────────── */
.compact-inputs label {
    font-size: 0.75rem !important;
    margin-bottom: 0 !important;
}
.compact-inputs input, .compact-inputs select {
    font-size: 0.82rem !important;
    padding: 0.25rem 0.5rem !important;
}
.compact-inputs div[data-baseweb="select"] {
    font-size: 0.82rem !important;
}
.compact-inputs p {
    font-size: 0.82rem !important;
}
</style>
"""


def inject_css():
    """모든 페이지에서 호출하여 공통 CSS를 주입한다."""
    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)
