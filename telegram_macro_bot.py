import os
import requests
import feedparser
from datetime import datetime

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]
FRED_API_KEY = os.environ.get("FRED_API_KEY", "")


def get_treasury_yields():
    if not FRED_API_KEY:
        return ["미 10년물·2년물: FRED 키 미설정"]
    parts = []
    for label, series_id in [("미 10년물", "DGS10"), ("미 2년물", "DGS2")]:
        url = (
            f"https://api.stlouisfed.org/fred/series/observations"
            f"?series_id={series_id}&api_key={FRED_API_KEY}&file_type=json"
            f"&sort_order=desc&limit=2"
        )
        try:
            obs = requests.get(url, timeout=10).json().get("observations", [])
            valid = [o for o in obs if o["value"] != "."]
            if len(valid) >= 2:
                curr, prev = float(valid[0]["value"]), float(valid[1]["value"])
                diff_bp = round((curr - prev) * 100, 1)
                parts.append(f"{label} {curr:.2f}% ({diff_bp:+.1f}bp)")
            elif valid:
                parts.append(f"{label} {float(valid[0]['value']):.2f}%")
        except Exception:
            continue
    return parts or ["금리 조회 실패"]


RSS_FEEDS = {
    "연준/매크로": "https://www.federalreserve.gov/feeds/press_all.xml",
    "데이터센터/전력": "https://www.datacenterdynamics.com/en/rss/",
    "반도체/테크": "https://www.tomshardware.com/feeds/all",
    "국제/지정학": "https://feeds.bbci.co.uk/news/world/rss.xml",
}

KEYWORDS = [
    "rate", "yield", "treasury", "inflation", "fomc", "fed",
    "data center", "power", "grid", "transformer", "hbm", "memory", "micron", "nvidia",
    "war", "strike", "sanction", "tariff", "strait", "ship"
]


def fetch_filtered_news(limit=6):
    picked = []
    seen = set()
    for category, url in RSS_FEEDS.items():
        try:
            feed = feedparser.parse(url)
            for entry in feed.entries[:10]:
                title = (entry.get("title") or "").strip()
                link = (entry.get("link") or "").strip()
                if not title or link in seen:
                    continue
                if any(kw in title.lower() for kw in KEYWORDS):
                    seen.add(link)
                    picked.append(f"[{category}] {title}\n{link}")
                if len(picked) >= limit:
                    return picked
        except Exception:
            continue
    return picked


def send_telegram(text):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": CHAT_ID,
        "text": text[:3900],
        "disable_web_page_preview": True,
    }
    res = requests.post(url, json=payload, timeout=10)
    print("전송 결과:", res.status_code, res.text)


if __name__ == "__main__":
    yields = get_treasury_yields()
    news_list = fetch_filtered_news()

    now_str = datetime.now().strftime("%m/%d %H:%M")
    header = f"📊 매크로·섹터 속보 ({now_str})\n"
    rate_line = " | ".join(yields) + "\n\n"
    body = "\n\n".join(news_list) if news_list else "특이 키워드 뉴스 없음"

    send_telegram(header + rate_line + body)
