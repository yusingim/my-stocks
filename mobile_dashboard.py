import urllib.parse
import xml.etree.ElementTree as ET
import requests
import streamlit as st

st.set_page_config(page_title="장중 수급·연동 판독판", layout="centered")


def fetch_stock_news(query_text, limit=5):
    encoded = urllib.parse.quote(query_text)
    url = f"https://news.google.com/rss/search?q={encoded}&hl=ko&gl=KR&ceid=KR:ko"
    try:
        res = requests.get(url, timeout=5)
        if not res.ok:
            return []
        root = ET.fromstring(res.text)
        items = []
        for item in root.findall("./channel/item")[:limit]:
            title = item.findtext("title", default="")
            pub_date = item.findtext("pubDate", default="")
            link = item.findtext("link", default="")
            items.append({"title": title, "pub_date": pub_date, "link": link})
        return items
    except Exception:
        return []


def analyze_premarket(sec_perp_pct, stock_open_pct, stock_now_pct, strength, prog_net, vol_ratio, inst_net, retail_net):
    sync_ratio = (stock_open_pct / sec_perp_pct) if abs(sec_perp_pct) >= 0.1 else 0.0
    gap_from_sec = stock_now_pct - sec_perp_pct

    flow_score = 0
    if strength > 100:
        flow_score += 1
    if prog_net > 0:
        flow_score += 1
    if vol_ratio > 100:
        flow_score += 1
    if inst_net > 0:
        flow_score += 1

    diverged = abs(gap_from_sec) >= 1.2 or (sec_perp_pct >= 0.8 and stock_now_pct <= 0.1) or (sec_perp_pct <= -0.8 and stock_now_pct >= -0.1)
    return sync_ratio, gap_from_sec, flow_score, diverged


def analyze_regular_market(
    sec_fut_net,
    sec_call_bias,
    sec_oi_delta,
    sec_prog_net,
    frgn_spot,
    short_vol,
    prog_net,
    inst_net,
    retail_net,
    strength,
):
    sec_macro_bull = (sec_fut_net > 0) + (sec_call_bias == "매수 우위") + (sec_oi_delta > 0) + (sec_prog_net > 0)
    sec_macro_bear = (sec_fut_net < 0) + (sec_call_bias == "매도 우위") + (sec_oi_delta > 0) + (sec_prog_net < 0)

    stock_bull = (frgn_spot > 0) + (prog_net > 0) + (inst_net > 0) + (strength > 105)
    stock_bear = (frgn_spot < 0) + (prog_net < 0) + (inst_net < 0) + (strength < 95)

    # 삼성전자 파생·현물 방향과 개별 종목 수급의 충돌(독단 횡보/역행) 여부 판별
    decoupled = (sec_macro_bull >= 3 and stock_bull <= 1) or (sec_macro_bear >= 3 and stock_bear >= 3) or (abs(frgn_spot) < 1000 and abs(inst_net) < 1000 and strength < 98)
    return sec_macro_bull, sec_macro_bear, stock_bull, stock_bear, decoupled


st.title("삼성전자 연동·수급 판독판")
st.caption("한화오션(540주·44,450원) / 일진전기(100주·47,880원) — 매매버튼 없는 순수 판독 전용")

# 1. 글로벌/지수 선행 기준 입력 (야간 삼성전자 무기한선물 + 09:00 삼성전자 파생·수급)
with st.expander("1. 삼성전자 선행 지표 입력 (야간 무기한선물 & 09:00 파생·수급)", expanded=True):
    c1, c2 = st.columns(2)
    with c1:
        sec_perp_pct = st.number_input("야간 삼전 무기한선물 등락 (%)", step=0.1, value=1.20, format="%.2f")
        sec_fut_net = st.number_input("09:00 삼전/지수 외국인 선물 (계약)", step=100, value=1500)
        sec_oi_delta = st.number_input("선물 미결제약정 증감 (계약)", step=100, value=800)
    with c2:
        sec_call_bias = st.selectbox("삼전 콜옵션 외국인 포지션", ["매수 우위", "중립/혼조", "매도 우위"], index=0)
        sec_prog_net = st.number_input("삼전 프로그램 순매수 (억/주)", step=100, value=450)

st.divider()

# 2. 종목 선택
target_choice = st.radio("판독 종목 선택", ["전체 보기", "한화오션 (042660)", "일진전기 (103590)"], horizontal=True)

STOCKS = [
    {"code": "042660", "name": "한화오션", "avg_price": 44450, "shares": 540, "default_price": 44800},
    {"code": "103590", "name": "일진전기", "avg_price": 47880, "shares": 100, "default_price": 48200},
]

if target_choice == "한화오션 (042660)":
    STOCKS = [STOCKS[0]]
elif target_choice == "일진전기 (103590)":
    STOCKS = [STOCKS[1]]

for stk in STOCKS:
    code = stk["code"]
    name = stk["name"]
    st.subheader(f"{name} ({code}) | 보유 {stk['shares']}주 · 평단 {stk['avg_price']:,}원")

    tab_pre, tab_reg, tab_news = st.tabs(["08:00 프리마켓 연동", "09:00 정규장 수급 전이", "연동 이탈 뉴스 탐지"])

    with tab_pre:
        p1, p2 = st.columns(2)
        with p1:
            open_pct = st.number_input("08:00 시초가 등락률 (%)", step=0.1, value=0.80, format="%.2f", key=f"op_{code}")
            pre_strength = st.number_input("프리마켓 체결강도 (%)", step=1.0, value=112.0, key=f"pst_{code}")
            pre_vol_ratio = st.number_input("전일대비 거래량 비율 (%)", step=5.0, value=125.0, key=f"pvr_{code}")
        with p2:
            now_pct = st.number_input("프리마켓 현재 등락률 (%)", step=0.1, value=0.65, format="%.2f", key=f"np_{code}")
            pre_prog = st.number_input("프리마켓 프로그램 순매수 (주)", step=500, value=3500, key=f"ppg_{code}")
            pre_inst = st.number_input("프리마켓 기관 순매수 (주)", step=500, value=1200, key=f"pin_{code}")
        pre_retail = st.number_input("프리마켓 개인 순매수 (주)", step=500, value=-4700, key=f"prt_{code}")

        sync_ratio, gap_from_sec, flow_score, pre_diverged = analyze_premarket(
            sec_perp_pct, open_pct, now_pct, pre_strength, pre_prog, pre_vol_ratio, pre_inst, pre_retail
        )

        st.write(
            f"**08:00 시초가 연동률:** 삼전 무기한선물(`{sec_perp_pct:+.2f}%`) 대비 시초가(`{open_pct:+.2f}%`) → "
            f"**연동 배수 {sync_ratio:.2f}배** | 현재 괴리폭 **{gap_from_sec:+.2f}%p**"
        )
        st.write(
            f"**프리마켓 수급 스코어:** **{flow_score}/4** (체결강도 `{pre_strength}%`, 프로그램 `{pre_prog:+,}주`, "
            f"거래량비율 `{pre_vol_ratio}%`, 기관 `{pre_inst:+,}주` / 개인 `{pre_retail:+,}주`)"
        )

        if pre_diverged:
            st.warning(f"연동 이탈 감지: 삼성전자 야간선물 흐름과 {name} 프리마켓이 따로 움직입니다. '연동 이탈 뉴스 탐지' 탭을 확인하세요.")
        else:
            st.success(f"정상 연동 구간: 삼성전자 야간선물 방향성에 맞춰 {name} 시초가·수급이 동조 중입니다.")

    with tab_reg:
        r1, r2 = st.columns(2)
        with r1:
            reg_price = st.number_input("정규장 현재가 (원)", step=50, value=stk["default_price"], key=f"rp_{code}")
            frgn_spot = st.number_input("외국인 현물 순매수 (주)", step=1000, value=15000, key=f"fs_{code}")
            reg_prog = st.number_input("정규장 프로그램 순매수 (주)", step=1000, value=18000, key=f"rpg_{code}")
            reg_strength = st.number_input("정규장 체결강도 (%)", step=1.0, value=108.5, key=f"rst_{code}")
        with r2:
            short_vol = st.number_input("당일 공매도 거래량 (주)", step=500, value=4200, key=f"shv_{code}")
            reg_inst = st.number_input("기관 현물 순매수 (주)", step=1000, value=8500, key=f"rin_{code}")
            reg_retail = st.number_input("개인 현물 순매수 (주)", step=1000, value=-23500, key=f"rrt_{code}")

        pnl_pct = ((reg_price - stk["avg_price"]) / stk["avg_price"]) * 100
        sec_bull, sec_bear, stk_bull, stk_bear, reg_decoupled = analyze_regular_market(
            sec_fut_net, sec_call_bias, sec_oi_delta, sec_prog_net,
            frgn_spot, short_vol, reg_prog, reg_inst, reg_retail, reg_strength
        )

        st.write(
            f"**보유 평가:** 현재가 `{reg_price:,}원` (평단 대비 **{pnl_pct:+.2f}%**) | "
            f"삼전 파생 매수압력 **{sec_bull}/4** vs {name} 현물·수급 강도 **{stk_bull}/4**"
        )
        st.write(
            f"**수급 주체별:** 외국인 `{frgn_spot:+,}주` · 프로그램 `{reg_prog:+,}주` · "
            f"기관 `{reg_inst:+,}주` · 개인 `{reg_retail:+,}주` | 공매도 `{short_vol:,}주` · 체결강도 `{reg_strength}%`"
        )

        if reg_decoupled:
            st.warning(
                f"독단적 횡보/수급 괴리 감지: 삼성전자 파생·프로그램 수급과 달리 {name}의 외국인·기관 수급이 정체되거나 공매도가 출회 중입니다. "
                "개별 악재·수주 공백 뉴스 여부를 확인하세요."
            )
        elif sec_bull >= 3 and stk_bull >= 3:
            st.success(f"강한 동반 상승 전이: 삼성전자 선물·콜옵션·미결제약정 증가분이 {name} 외국인·프로그램 매수로 연결되고 있습니다.")
        elif sec_bear >= 3:
            st.error(f"지수 하방 압력 경계: 삼성전자 선물·옵션 매도 및 미결제약정 증가로 {name} 역시 프로그램 동반 출회 가능성이 높습니다.")
        else:
            st.info(f"중립/혼조 구간: 삼성전자 파생 수급과 {name} 개별 수급이 방향성을 탐색 중입니다.")

    with tab_news:
        st.write(f"**{name}**가 삼성전자 흐름과 다르게 독단적 횡보·급등락을 보일 때 최신 뉴스·수주·공매도 이슈를 즉시 조회합니다.")
        custom_kw = st.text_input("추가 검색 키워드 (선택)", value=f"{name} 주가 수주 공매도", key=f"kw_{code}")
        if st.button(f"{name} 최신 뉴스 탐지 실행", key=f"btn_news_{code}"):
            news_list = fetch_stock_news(custom_kw, limit=5)
            if news_list:
                for n in news_list:
                    st.markdown(f"- [{n['title']}]({n['link']})  \n  <small>{n['pub_date']}</small>", unsafe_allow_html=True)
            else:
                st.write("조회된 최신 뉴스가 없거나 네트워크 응답이 지연되었습니다.")

    st.divider()
