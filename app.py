import time
import requests
import pandas as pd
import streamlit as st

st.set_page_config(page_title="BTC Live Chart (IST)", layout="wide")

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

col1, col2 = st.columns([1, 5])
with col1:
    tf = st.selectbox("Timeframe", ["1m", "5m", "15m", "1h", "4h", "1d"], index=3)

@st.cache_data(ttl=10)
def fetch_candles(resolution):
    end = int(time.time())
    sec_map = {"1m": 60, "5m": 300, "15m": 900, "1h": 3600, "4h": 14400, "1d": 86400}
    start = end - (200 * sec_map[resolution])
    
    r = requests.get(
        f"{BASE_URL}/v2/history/candles",
        params={"resolution": resolution, "symbol": SYMBOL, "start": start, "end": end},
        timeout=15,
    )
    r.raise_for_status()
    df = pd.DataFrame(r.json()["result"]).sort_values("time").reset_index(drop=True)
    
    if df["time"].iloc[-1] > 1e11:
        df["time"] = df["time"] // 1000
        
    # UTC+5:30 (Asia/Kolkata) time conversion
    df["IST Time"] = pd.to_datetime(df["time"], unit="s", utc=True).dt.tz_convert("Asia/Kolkata")
    df["close"] = df["close"].astype(float)
    return df

try:
    df = fetch_candles(tf)
    live_price = df["close"].iloc[-1]
    
    with col2:
        st.metric(label="BTCUSD Live Price (IST - Kolkata)", value=f"${live_price:,.1f}")

    chart_df = df.set_index("IST Time")[["close"]]
    st.line_chart(chart_df, height=580, use_container_width=True)

except Exception as e:
    st.error(f"Data load karne mein error aaya: {e}")

time.sleep(15)
st.rerun()
