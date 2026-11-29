import json
import os
from datetime import datetime
import requests
import streamlit as st

st.set_page_config(page_title="주식수 회전 대시보드", layout="centered")

LOG_FILE = "rotation_logs.json"

KIWOOM_FIELD_MAP = {
    "current_price": "stck_prpr",
    "prev_diff_rate": "prdy_ctrt",
    "volume": "acml_vol",
    "prev_vol_ratio": "prdy_vrss_vol_rate",
    "execution_strength": "tday_rltv",
    "program_net_buy": "pgtr_ntby_qty",
    "short_selling": "shs_vol",
    "stock_lending": "lnd_bal_qty",
    "ask_wall": "askp_rsqn1",
    "bid_wall": "bidp_rsqn1",
}

DEFAULT_WATCHLIST = {
    "042660": {
        "name": "한화오션",
        "price": 72000,
        "change_pct": 1.4,
        "strength": 118.5,
        "program_net": 42000,
        "program_delta": 15000,
        "vol_ratio": 135.0,
        "short_sell": 12400,
        "lending": 845000,
        "ask_wall": 58000,
        "bid_wall": 94000,
        "shares": 100,
        "cash_reserved": 7200000,
        "last_sell_price": 72000,
    },
    "103590": {
        "name": "일진전기",
        "price": 38500,
        "change_pct": -0.8,
        "strength": 106.2,
        "program_net": 18500,
        "program_delta": 6200,
        "vol_ratio": 114.0,
        "short_sell": 5300,
        "lending": 412000,
        "ask_wall": 31000,
        "bid_wall": 52000,
        "shares": 150,
        "cash_reserved": 5775000,
        "last_sell_price": 38500,
    },
}

SAMSUNG_BANNER = {
    "code": "005930",
    "name": "삼성전자",
    "program_net": "+184,200주",
    "strength": "112.4%",
    "note": "시장 수급 참고 배너",
}


def load_logs():
    if os.path.exists(LOG_FILE):
        with open(LOG_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return []


def save_logs(logs):
    with open(LOG_FILE, "w", encoding="utf-8") as f:
        json.dump(logs, f, ensure_ascii=False, indent=2)


def analyze_flow(item):
    s1 = item["strength"] > 100
    s2 = item["program_net"] > 0
    s3 = item["vol_ratio"] > 100
    active_switches = sum([s1, s2, s3])

    drop_pct = 0.0
    if item["last_sell_price"] > 0:
        drop_pct = ((item["last_sell_price"] - item["price"]) / item["last_sell_price"]) * 100

    bid_stronger = item["bid_wall"] > item["ask_wall"]
    rebound_ready = drop_pct >= 1.8 and bid_stronger and (item["program_delta"] >= 0 or s1)

    return active_switches, drop_pct, bid_stronger, rebound_ready


def get_kiwoom_token(base_url, app_key, app_secret):
    if not app_key or not app_secret:
        return None
    try:
        res = requests.post(
            f"{base_url.rstrip('/')}/oauth2/token",
            json={"grant_type": "client_credentials", "appkey": app_key, "appsecret": app_secret},
            timeout=5,
        )
        if res.ok:
            return res.json().get("access_token")
    except Exception:
        return None
    return None


if "stocks" not in st.session_state:
    st.session_state.stocks = json.loads(json.dumps(DEFAULT_WATCHLIST))
if "logs" not in st.session_state:
    st.session_state.logs = load_logs()

st.title("모바일 주식수 회전 대시보드")
st.caption(
    f"{SAMSUNG_BANNER['name']}({SAMSUNG_BANNER['code']}) | "
    f"프로그램 {SAMSUNG_BANNER['program_net']} | 체결강도 {SAMSUNG_BANNER['strength']} ({SAMSUNG_BANNER['note']})"
)

base_url = st.secrets.get("KIWOOM_BASE_URL", "https://api.kiwoom.com")
app_key = st.secrets.get("KIWOOM_APP_KEY", "")
app_secret = st.secrets.get("KIWOOM_APP_SECRET", "")
token = get_kiwoom_token(base_url, app_key, app_secret)
st.info("키움 API 연결: 실전/모의 토큰 대기 (기본 시뮬레이션 데이터 표시 중)" if not token else "키움 API 토큰 연결됨")

tab_filter = st.radio(
    "종목 필터",
    ["전체 보기", "한화오션만", "일진전기만"],
    horizontal=True,
)

target_codes = []
if tab_filter == "전체 보기":
    target_codes = ["042660", "103590"]
elif tab_filter == "한화오션만":
    target_codes = ["042660"]
else:
    target_codes = ["103590"]

for code in target_codes:
    item = st.session_state.stocks[code]
    switches, drop_pct, bid_stronger, rebound_ready = analyze_flow(item)

    st.divider()
    st.subheader(f"{item['name']} ({code}) — {item['price']:,}원 ({item['change_pct']:+.2f}%)")
    st.write(
        f"3대 스위치: **{switches}/3 활성** | 체결강도 **{item['strength']}** | "
        f"프로그램 **{item['program_net']:+,}주** (Δ **{item['program_delta']:+,}**) | 거래량비율 **{item['vol_ratio']}%**"
    )
    st.write(
        f"호가벽: 하단 매수벽 **{item['bid_wall']:,}** vs 상단 매도벽 **{item['ask_wall']:,}** | "
        f"공매도 **{item['short_sell']:,}** | 대차잔고 **{item['lending']:,}**"
    )
    st.write(
        f"보유주식: **{item['shares']}주** | 확보현금: **{item['cash_reserved']:,}원** | "
        f"기준가 대비 하락폭: **{drop_pct:.2f}%** (기준 1.80% 이상)"
    )

    if rebound_ready:
        st.success("재매수 대기 신호 충족: 1.8% 이상 하락 + 하단 매수벽 우위 + 수급 반전 확인")
    else:
        st.warning("관망/대기 구간: 하락폭(1.8%+) 또는 하단 매수벽·수급 반전 조건 대기")

    col1, col2 = st.columns(2)
    with col1:
        if st.button(f"{item['name']} 10주 회전 매도", key=f"sell_{code}"):
            qty = min(10, item["shares"])
            if qty > 0:
                amount = qty * item["price"]
                item["shares"] -= qty
                item["cash_reserved"] += amount
                item["last_sell_price"] = item["price"]
                st.session_state.logs.append(
                    {
                        "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        "code": code,
                        "name": item["name"],
                        "side": "SELL_ROTATE",
                        "qty": qty,
                        "price": item["price"],
                        "shares_after": item["shares"],
                    }
                )
                save_logs(st.session_state.logs)
                st.rerun()

    with col2:
        if st.button(f"{item['name']} 저가 재매수(+주식수)", key=f"buy_{code}"):
            buy_qty = max(1, item["cash_reserved"] // item["price"])
            cost = buy_qty * item["price"]
            if buy_qty > 0 and item["cash_reserved"] >= cost:
                item["shares"] += buy_qty
                item["cash_reserved"] -= cost
                st.session_state.logs.append(
                    {
                        "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        "code": code,
                        "name": item["name"],
                        "side": "REBUY_ACCUM",
                        "qty": buy_qty,
                        "price": item["price"],
                        "shares_after": item["shares"],
                    }
                )
                save_logs(st.session_state.logs)
                st.rerun()

st.divider()
st.subheader("회전 실행 로그")
if st.session_state.logs:
    st.json(st.session_state.logs[-10:])
    csv_lines = ["time,code,name,side,qty,price,shares_after"]
    for row in st.session_state.logs:
        csv_lines.append(
            f"{row['time']},{row['code']},{row['name']},{row['side']},{row['qty']},{row['price']},{row['shares_after']}"
        )
    st.download_button(
        "로그 CSV 다운로드",
        data="\n".join(csv_lines).encode("utf-8-sig"),
        file_name="rotation_logs.csv",
        mime="text/csv",
    )
else:
    st.write("아직 기록된 회전 매매 로그가 없습니다.")
