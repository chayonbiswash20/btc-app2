import time
import requests
import pandas as pd
import streamlit as st

st.set_page_config(page_title="BTC Live Terminal (IST)", layout="wide")

# Screen ka extra upar-niche ka gap kam karne ke liye
st.markdown(
    """
    <style>
        .block-container {
            padding-top: 1rem;
            padding-bottom: 0rem;
            padding-left: 1rem;
            padding-right: 1rem;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

BASE_URL = "https://delta.exchange"
SYMBOL = "BTCUSD"

# Top Control Bar: Timeframe | Indicators | Strategy | Live Price
col1, col2, col3, col4 = st.columns([1.2, 2.2, 1.5, 1.5])

with col1:
    tf_label = st.selectbox(
        "Timeframe",
        ["15min", "30min", "1h", "4h", "1D", "1Month"],
        index=2,
    )

with col2:
    selected_indicators = st.multiselect(
        "Indicators",
        ["EMA 9", "EMA 21", "EMA 48", "Bollinger Bands"],
        default=["EMA 9", "EMA 21"],
    )

with col3:
    strategy = st.selectbox(
        "Strategy",
        ["None (Abhi Khali Hai)"],
        index=0,
    )

# Timeframe ko API format mein badalna
tf_map = {
    "15min": ("15m", 900),
    "30min": ("30m", 1800),
    "1h": ("1h", 3600),
    "4h": ("4h", 14400),
    "1D": ("1d", 86400),
    "1Month": ("1w", 604800),  # 1M ke liye weekly/monthly candles ka data
}

resolution, sec_per_candle = tf_map[tf_label]


@st.cache_data(ttl=10)
def fetch_candles(res, step_sec, is_monthly=False):
    end = int(time.time())
    count = 300 if is_monthly else 200
    start = end - (count * step_sec)

    r = requests.get(
        f"{BASE_URL}/v2/history/candles",
        params={"resolution": res, "symbol": SYMBOL, "start": start, "end": end},
        timeout=15,
    )
    r.raise_for_status()
    data = r.json().get("result", [])
    df = pd.DataFrame(data).sort_values("time").reset_index(drop=True)

    if df["time"].iloc[-1] > 1e11:
        df["time"] = df["time"] // 1000

    # Time ko UTC+5:30 (Asia/Kolkata) mein badalna
    df["IST Time"] = pd.to_datetime(df["time"], unit="s", utc=True).dt.tz_convert("Asia/Kolkata")
    for col in ["open", "high", "low", "close"]:
        df[col] = df[col].astype(float)

    # Agar 1Month chuna hai to candles ko monthly resample karna
    if is_monthly:
        df = (
            df.set_index("IST Time")
            .resample("ME")
            .agg({"open": "first", "high": "max", "low": "min", "close": "last"})
            .dropna()
            .reset_index()
        )

    return df


try:
    is_month = tf_label == "1Month"
    df = fetch_candles(resolution, sec_per_candle, is_monthly=is_month)
    live_price = df["close"].iloc[-1]

    with col4:
        st.metric(label="BTCUSD Live (IST)", value=f"${live_price:,.1f}")

    # Indicators calculate karna
    chart_cols = ["close"]
    if "EMA 9" in selected_indicators:
        df["EMA 9"] = df["close"].ewm(span=9, adjust=False).mean()
        chart_cols.append("EMA 9")
    if "EMA 21" in selected_indicators:
        df["EMA 21"] = df["close"].ewm(span=21, adjust=False).mean()
        chart_cols.append("EMA 21")
    if "EMA 48" in selected_indicators:
        df["EMA 48"] = df["close"].ewm(span=48, adjust=False).mean()
        chart_cols.append("EMA 48")
    if "Bollinger Bands" in selected_indicators:
        sma20 = df["close"].rolling(20).mean()
        std20 = df["close"].rolling(20).std()
        df["BB Upper"] = sma20 + (2 * std20)
        df["BB Lower"] = sma20 - (2 * std20)
        chart_cols.extend(["BB Upper", "BB Lower"])

    # Live Chart dikhana (Bina extra library ke)
    chart_data = df.set_index("IST Time")[chart_cols]
    st.line_chart(chart_data, height=560, use_container_width=True)

except Exception as e:
    st.error(f"Data load karne mein dikkat aayi: {e}")

# Har 15 second mein chart ko live refresh karna
time.sleep(15)
st.rerun()
