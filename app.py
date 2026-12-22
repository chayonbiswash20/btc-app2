import time
import requests
import pandas as pd
import streamlit as st

BASE_URL = "https://api.india.delta.exchange"  # error aaye to "https://api.delta.exchange" try karo
SYMBOL = "BTCUSD"

st.set_page_config(page_title="BTC 1H Signal Monitor", layout="centered")
st.title("BTC 1H Signal Monitor")
st.caption("Sirf signal. Trade aap khud lagaoge.")


@st.cache_data(ttl=60)
def get_candles(hours=600):
    end = int(time.time())
    start = end - hours * 3600
    r = requests.get(
        f"{BASE_URL}/v2/history/candles",
        params={"resolution": "1h", "symbol": SYMBOL, "start": start, "end": end},
        timeout=15,
    )
    r.raise_for_status()
    df = pd.DataFrame(r.json()["result"]).sort_values("time").reset_index(drop=True)
    if df["time"].iloc[-1] > 1e11:  # agar milliseconds mein ho to seconds bana do
        df["time"] = df["time"] // 1000
    for col in ["open", "high", "low", "close"]:
        df[col] = df[col].astype(float)
    return df


def add_indicators(df):
    df = df.copy()
    df["ema9"] = df["close"].ewm(span=9, adjust=False).mean()
    df["ema21h"] = df["high"].ewm(span=21, adjust=False).mean().shift(1)  # offset 1
    df["ema48h"] = df["high"].ewm(span=48, adjust=False).mean().shift(1)  # offset 1
    return df


if st.button("Refresh"):
    st.cache_data.clear()
    st.rerun()

try:
    df = add_indicators(get_candles())
except Exception as e:
    st.error(f"Data nahi mila: {e}")
    st.stop()

# Last candle abhi ban raha hai, isliye use nahi karte. Signal sirf closed candle par.
closed = df.iloc[:-1]
last = closed.iloc[-1]
prev = closed.iloc[-2]

close = last["close"]
e9, e21, e48 = last["ema9"], last["ema21h"], last["ema48h"]
bullish = e9 > e21 > e48 and close > e9
bearish = e9 < e21 < e48 and close < e9
trend = "BULLISH" if bullish else "BEARISH" if bearish else "NO TREND"

st.sidebar.header("Setup")
side = st.sidebar.radio("Direction", ["Long", "Short"])
level = st.sidebar.number_input("Liquidity level (price)", min_value=0.0, value=0.0, step=10.0)

c1, c2, c3 = st.columns(3)
c1.metric("Last closed price", f"{close:,.1f}")
c2.metric("EMA 9", f"{e9:,.1f}")
c3.metric("EMA 21 / 48 (high)", f"{e21:,.0f} / {e48:,.0f}")

st.subheader(f"Trend: {trend}")

if level == 0:
    st.info("Sidebar mein liquidity level daalo.")
else:
    if side == "Long":
        trigger = bool(bullish and prev["close"] <= level < close)
    else:
        trigger = bool(bearish and prev["close"] >= level > close)

    if trigger:
        st.success(f"{side.upper()} TRIGGER. Entry reference: {close:,.1f}. Stop loss aap set karoge (rule abhi open hai).")
    else:
        st.warning("Abhi koi trigger nahi.")

# Exit check: EMA 9 aur EMA 21 ka cross (closed candle par)
diff_prev = prev["ema9"] - prev["ema21h"]
diff_now = e9 - e21
if side == "Long" and diff_prev >= 0 > diff_now:
    st.error("Exit: EMA 9 ne EMA 21 ko neeche cross kiya (agar aapki trade open hai).")
if side == "Short" and diff_prev <= 0 < diff_now:
    st.error("Exit: EMA 9 ne EMA 21 ko upar cross kiya (agar aapki trade open hai).")

chart = closed.tail(150).copy()
chart["date"] = pd.to_datetime(chart["time"], unit="s")
st.line_chart(chart.set_index("date")[["close", "ema9", "ema21h", "ema48h"]])