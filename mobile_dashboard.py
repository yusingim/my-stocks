import json
import os
from datetime import datetime
import streamlit as st

st.set_page_config(page_title="주식수 회전 수동 판독판", layout="centered")

LOG_FILE = "rotation_logs.json"

DEFAULT_WATCHLIST = {
    "042660": {
        "name": "한화오션",
        "price": 72000,
        "last_sell_price": 73500,
        "target_drop_pct": 1.8,
        "strength": 118.5,
        "program_net": 42000,
        "vol_ratio": 135.0,
        "ask_wall": 58000,
        "bid_wall": 94000,
        "shares": 180,
        "cash_reserved": 1440000,
    },
    "103590": {
        "name": "일진전기",
        "price": 38500,
        "last_sell_price": 39200,
        "target_drop_pct": 1.8,
        "strength": 106.2,
        "program_net": 18500,
        "vol_ratio": 114.0,
        "ask_wall": 31000,
        "bid_wall": 52000,
        "shares": 150,
        "cash_reserved": 1960000,
    },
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

    wall_ratio = (item["bid_wall"] / item["ask_wall"]) if item["ask_wall"] > 0 else 0.0
    bid_stronger = item["bid_wall"] > item["ask_wall"]

    rebuy_qty = (item["cash_reserved"] // item["price"]) if item["price"] > 0 else 0
    sold_equiv_qty = (item["cash_reserved"] // item["last_sell_price"]) if item["last_sell_price"] > 0 else 0
    extra_shares = max(0, rebuy_qty - sold_equiv_qty)

    rebound_ready = drop_pct >= item["target_drop_pct"] and bid_stronger and (s1 or s2)
    sell_review = drop_pct <= -1.5 and not bid_stronger

    return active_switches, drop_pct, wall_ratio, bid_stronger, rebuy_qty, extra_shares, rebound_ready, sell_review


if "stocks" not in st.session_state:
    st.session_state.stocks = json.loads(json.dumps(DEFAULT_WATCHLIST))
if "logs" not in st.session_state:
    st.session_state.logs = load_logs()

st.title("주식수 회전 수동 판독판")
st.caption("영웅문S# 호가창·수급 수치를 직접 입력해 회전 타이밍과 증가 주식수를 판독합니다.")

tab_filter = st.radio(
    "종목 선택",
    ["전체 보기", "한화오션만", "일진전기만"],
    horizontal=True,
)

target_codes = ["042660", "103590"] if tab_filter == "전체 보기" else (["042660"] if tab_filter == "한화오션만" else ["103590"])

for code in target_codes:
    item = st.session_state.stocks[code]

    st.divider()
    st.subheader(f"{item['name']} ({code})")

    with st.expander("장중 호가·수급 수치 입력 (터치해서 열기/닫기)", expanded=True):
        c1, c2 = st.columns(2)
        with c1:
            item["price"] = st.number_input("현재가 (원)", min_value=100, step=100, value=int(item["price"]), key=f"p_{code}")
            item["strength"] = st.number_input("체결강도 (%)", min_value=0.0, step=1.0, value=float(item["strength"]), key=f"st_{code}")
            item["bid_wall"] = st.number_input("하단 매수벽 잔량", min_value=0, step=1000, value=int(item["bid_wall"]), key=f"bw_{code}")
            item["shares"] = st.number_input("현재 보유주식 (주)", min_value=0, step=1, value=int(item["shares"]), key=f"sh_{code}")
        with c2:
            item["last_sell_price"] = st.number_input("기준 매도가 (원)", min_value=100, step=100, value=int(item["last_sell_price"]), key=f"ls_{code}")
            item["program_net"] = st.number_input("프로그램 순매수 (주)", step=1000, value=int(item["program_net"]), key=f"pg_{code}")
            item["ask_wall"] = st.number_input("상단 매도벽 잔량", min_value=0, step=1000, value=int(item["ask_wall"]), key=f"aw_{code}")
            item["cash_reserved"] = st.number_input("회전 확보현금 (원)", min_value=0, step=10000, value=int(item["cash_reserved"]), key=f"ca_{code}")

        c3, c4 = st.columns(2)
        with c3:
            item["target_drop_pct"] = st.number_input("목표 하락폭 기준 (%)", min_value=0.5, max_value=15.0, step=0.1, value=float(item["target_drop_pct"]), key=f"td_{code}")
        with c4:
            item["vol_ratio"] = st.number_input("전일대비 거래량 (%)", min_value=0.0, step=5.0, value=float(item["vol_ratio"]), key=f"vr_{code}")

    switches, drop_pct, wall_ratio, bid_stronger, rebuy_qty, extra_shares, rebound_ready, sell_review = analyze_flow(item)

    st.write(
        f"**판독 요약:** 기준가 대비 **{drop_pct:+.2f}%** 하락 | "
        f"매수벽/매도벽 **{wall_ratio:.2f}배** | 3대 스위치 **{switches}/3**"
    )
    st.write(
        f"**주식수 계산:** 확보현금 `{item['cash_reserved']:,}원` → 현재가 재매수 시 **{rebuy_qty}주** 매수 가능 "
        f"(기준가 대비 **+{extra_shares}주 증가**)"
    )

    if rebound_ready:
        st.success(f"저가 재매수 신호 충족! (목표 하락폭 {item['target_drop_pct']:.1f}% 이상 + 하단 매수벽 우위 + 수급 지지)")
    elif sell_review:
        st.info("상단 저항/회전 매도 검토 구간 (기준가 대비 상승 + 상단 매도벽 우위)")
    else:
        st.warning("관망/대기 구간 (하락폭 또는 매수벽·수급 반전 조건 대기)")

    b1, b2 = st.columns(2)
    with b1:
        if st.button(f"{item['name']} 10주 회전 매도 기록", key=f"sell_{code}"):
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

    with b2:
        if st.button(f"{item['name']} 저가 재매수 기록 (+{extra_shares}주)", key=f"buy_{code}"):
            cost = rebuy_qty * item["price"]
            if rebuy_qty > 0 and item["cash_reserved"] >= cost:
                item["shares"] += rebuy_qty
                item["cash_reserved"] -= cost
                st.session_state.logs.append(
                    {
                        "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        "code": code,
                        "name": item["name"],
                        "side": "REBUY_ACCUM",
                        "qty": rebuy_qty,
                        "price": item["price"],
                        "shares_after": item["shares"],
                    }
                )
                save_logs(st.session_state.logs)
                st.rerun()

st.divider()
st.subheader("실전 회전 매매 일지")
if st.session_state.logs:
    st.json(st.session_state.logs[-10:])
    csv_lines = ["time,code,name,side,qty,price,shares_after"]
    for row in st.session_state.logs:
        csv_lines.append(
            f"{row['time']},{row['code']},{row['name']},{row['side']},{row['qty']},{row['price']},{row['shares_after']}"
        )
    st.download_button(
        "일지 CSV 다운로드",
        data="\n".join(csv_lines).encode("utf-8-sig"),
        file_name="rotation_logs.csv",
        mime="text/csv",
    )
else:
    st.write("아직 기록된 회전 매매 일지가 없습니다.")
