"""지사랑골프모임 - 자동 조편성 시스템"""

import streamlit as st
from utils.data_manager import migrate_all

# CSV→Excel 자동 마이그레이션 (최초 1회)
migrate_all()

st.set_page_config(
    page_title="지사랑골프모임",
    page_icon="\u26f3",
    layout="wide",
    initial_sidebar_state="expanded",
)

from utils.styles import inject_css
inject_css()

# 사이드바 공통 영역
with st.sidebar:
    st.title("\u26f3 지사랑골프모임")
    st.caption("동부산CC | HILL \u00b7 LAKE \u00b7 VALLEY")
    st.divider()

# 메인 페이지
st.header("\u26f3 지사랑골프모임")
st.markdown("좌측 사이드바에서 메뉴를 선택하세요.")

st.markdown("")

col1, col2, col3 = st.columns(3)

with col1:
    st.markdown(
        """<div style="background:#f8f9fa; border:1px solid #e2e6ea;
        border-radius:8px; padding:1.25rem; border-top:3px solid #13355b;
        min-height:140px;">
        <h3 style="margin:0 0 0.5rem 0; color:#13355b; font-size:1.1rem;">
        \U0001F465 회원관리</h3>
        <p style="color:#666; font-size:0.9rem; margin:0;">
        회원 목록 조회, 추가, 수정, 삭제<br>
        <span style="color:#999; font-size:0.8rem;">클릭하여 수정 \u00b7 다이얼로그 폼</span></p>
        </div>""",
        unsafe_allow_html=True,
    )

with col2:
    st.markdown(
        """<div style="background:#f8f9fa; border:1px solid #e2e6ea;
        border-radius:8px; padding:1.25rem; border-top:3px solid #1958a0;
        min-height:140px;">
        <h3 style="margin:0 0 0.5rem 0; color:#13355b; font-size:1.1rem;">
        \u26f3 조편성</h3>
        <p style="color:#666; font-size:0.9rem; margin:0;">
        라운딩 설정, 자동 조편성, 내보내기<br>
        <span style="color:#999; font-size:0.8rem;">5000회 최적화 \u00b7 수동 조정</span></p>
        </div>""",
        unsafe_allow_html=True,
    )

with col3:
    st.markdown(
        """<div style="background:#f8f9fa; border:1px solid #e2e6ea;
        border-radius:8px; padding:1.25rem; border-top:3px solid #3b5f8a;
        min-height:140px;">
        <h3 style="margin:0 0 0.5rem 0; color:#13355b; font-size:1.1rem;">
        \U0001F4CB 조편성이력</h3>
        <p style="color:#666; font-size:0.9rem; margin:0;">
        과거 조편성 결과 조회 및 통계<br>
        <span style="color:#999; font-size:0.8rem;">참가 빈도 \u00b7 동반 빈도</span></p>
        </div>""",
        unsafe_allow_html=True,
    )
