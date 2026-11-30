from datetime import datetime, time
import streamlit as st

from 판독_로직 import (
    주체별_5일평단_분석,
    판독기_실행,
)

st.set_page_config(
    page_title="한화오션(042660) 판독기",
    page_icon="📊",
    layout="centered",
)

st.title("📊 한화오션(042660) 모바일 판독기")
st.caption("08:00~08:50 프리마켓 · 09:00~ 정규장 · 외국인/기관 5일 평단가 판독")

# 1. 시간대 및 기본 기준선 설정
col_t1, col_t2 = st.columns(2)
with col_t1:
    모드 = st.selectbox("판독 시간대 모드", ["자동(현재시각)", "프리마켓(08:35)", "정규장(09:20)"])
with col_t2:
    기준가_850 = st.number_input("08:50 프리마켓 기준가", value=46550, step=50)

if 모드 == "프리마켓(08:35)":
    기준_dt = datetime(2026, 12, 1, 8, 35)
elif 모드 == "정규장(09:20)":
    기준_dt = datetime(2026, 12, 1, 9, 20)
else:
    기준_dt = datetime.now()

# 2. 실시간/복기 수치 입력 (추후 키움 REST API 값으로 치환)
with st.expander("수치 입력 / 테스트 (프리마켓 · 정규장)", expanded=False):
    st.markdown("**[08:00~08:50 프리마켓 입력]**")
    p_col1, p_col2, p_col3 = st.columns(3)
    with p_col1:
        삼전_선물 = st.number_input("삼전무기한선물(%)", value=1.20, step=0.10, format="%.2f")
        한화_시초 = st.number_input("한화 시초가", value=46550, step=50)
    with p_col2:
        삼전_시초 = st.number_input("삼전 시초(%)", value=1.00, step=0.10, format="%.2f")
        전일_기준 = st.number_input("전일 기준가", value=46550, step=50)
    with p_col3:
        한화_프리_현재 = st.number_input("한화 현재가(프리)", value=46700, step=50)
        공매도_주 = st.number_input("공매도(주)", value=0, step=100)

    f_col1, f_col2, f_col3 = st.columns(3)
    with f_col1:
        프리_강도 = st.number_input("프리 체결강도(%)", value=112.4, step=0.5, format="%.1f")
    with f_col2:
        프리_프로그 = st.number_input("프리 프로그램(주)", value=3200, step=500)
    with f_col3:
        프리_거래량 = st.number_input("프리 거래량(주)", value=85000, step=5000)

    신규_주체_입력 = st.text_input("5일간 거래 없던 신규 주체(쉼표 구분)", value="")

    st.divider()
    st.markdown("**[09:00~ 정규장 입력]**")
    r_col1, r_col2, r_col3 = st.columns(3)
    with r_col1:
        코스피_외인 = st.number_input("코스피 외인(억)", value=4200.0, step=100.0)
        한화_정규_현재 = st.number_input("한화 현재가(정규)", value=46900, step=50)
    with r_col2:
        삼전_선물_외인 = st.number_input("삼전선물 외인(계약)", value=1850, step=100)
        정규_강도 = st.number_input("정규 체결강도(%)", value=118.5, step=0.5, format="%.1f")
    with r_col3:
        한화_선물_등락 = st.number_input("한화선물(%)", value=0.85, step=0.10, format="%.2f")
        미결제_증감 = st.number_input("미결제약정 증감", value=420, step=50)

    v_col1, v_col2, v_col3 = st.columns(3)
    with v_col1:
        정규_프로그 = st.number_input("정규 프로그램(주)", value=14500, step=1000)
    with v_col2:
        현재_거래량 = st.number_input("현재 거래량(주)", value=620000, step=10000)
    with v_col3:
        전일_동시간_거래량 = st.number_input("전일 동시간 거래량", value=480000, step=10000)

    j_col1, j_col2 = st.columns(2)
    with j_col1:
        jpm_당일 = st.number_input("JP모간 당일순매수", value=24000, step=1000)
    with j_col2:
        jpm_5일평단 = st.number_input("JP모간 5일평단", value=43100.0, step=100.0)

# 3. 외국인·기관 5일 평단가 상세 계산
현재가_참고 = 한화_정규_현재 if 기준_dt.time() >= time(9, 0) else 한화_프리_현재

외인_5일_목록 = [
    주체별_5일평단_분석(
        주체명="JP모간서울",
        구분="외국인창구",
        현재가=현재가_참고,
        당일_순매수=int(jpm_당일),
        일별_순매수수량=[40000, 55000, -10000, 85000, int(jpm_당일)],
        일별_기준가=[42500, 43100, 43400, 44650, 현재가_참고],
    ),
    주체별_5일평단_분석(
        주체명="메릴린치",
        구분="외국인창구",
        현재가=현재가_참고,
        당일_순매수=-8000,
        일별_순매수수량=[12000, -5000, 8000, -15000, -8000],
        일별_기준가=[42500, 43100, 43400, 44650, 현재가_참고],
    ),
]

기관_5일_목록 = [
    주체별_5일평단_분석(
        주체명="금융투자",
        구분="기관주체",
        현재가=현재가_참고,
        당일_순매수=12000,
        일별_순매수수량=[-20000, -30000, -10000, 140000, 12000],
        일별_기준가=[42500, 43100, 43400, 44650, 현재가_참고],
    ),
    주체별_5일평단_분석(
        주체명="투신",
        구분="기관주체",
        현재가=현재가_참고,
        당일_순매수=3000,
        일별_순매수수량=[-5000, -10000, -5000, 35000, 3000],
        일별_기준가=[42500, 43100, 43400, 44650, 현재가_참고],
    ),
]

프리마켓_입력 = {
    "삼전_무기한선물_등락률": 삼전_선물,
    "삼전_시초_등락률": 삼전_시초,
    "한화_시초가": int(한화_시초),
    "전일기준가": int(전일_기준),
    "한화_현재가": int(한화_프리_현재),
    "체결강도": 프리_강도,
    "프로그램_순매수": int(프리_프로그),
    "거래량": int(프리_거래량),
    "주체_순매수": {
        "개인": -12000,
        "기관계": 8500,
        "JP모간서울": int(jpm_당일),
        "메릴린치": -8000,
    },
    "주체_5일평단": {
        "개인": 45200.0,
        "기관계": 44691.0,
    },
    "신규_주체_목록": [x.strip() for x in 신규_주체_입력.split(",") if x.strip()],
    "공매도_수량": int(공매도_주),
}

정규장_입력 = {
    "코스피_외인_순매수억": 코스피_외인,
    "삼전선물_외인_순매수": int(삼전_선물_외인),
    "한화선물_등락률": 한화_선물_등락,
    "미결제약정_증감": int(미결제_증감),
    "프로그램_순매수": int(정규_프로그),
    "한화_현재가": int(한화_정규_현재),
    "프리마켓_8시50_가": int(기준가_850),
    "체결강도": 정규_강도,
    "현재_거래량": int(현재_거래량),
    "전일_동시간_거래량": int(전일_동시간_거래량),
    "jp모간_순매수": int(jpm_당일),
    "jp모간_5일평단": float(jpm_5일평단),
    "외국인_5일_상세": 외인_5일_목록,
    "기관_5일_상세": 기관_5일_목록,
}

# 4. 판독 카드 출력
st.subheader("핵심 판독")
항목들 = 판독기_실행(
    now_dt=기준_dt,
    프리마켓_입력=프리마켓_입력,
    정규장_입력=정규장_입력,
)

for item in 항목들:
    st.markdown(f"**{item.이모지} [{item.단계}] {item.라벨}**")
    st.write(item.내용)
    st.divider()

# 5. 외국인 · 기관 5일 평단가 한눈에 보기
st.subheader("외국인 · 기관 5일 평단가")
for info in 외인_5일_목록 + 기관_5일_목록:
    아이콘 = "🔴" if info.상태 == "평단위_방어" else ("🟡" if info.상태 == "평단위_차익주의" else "🔵")
    st.write(f"{아이콘} {info.요약문}")
