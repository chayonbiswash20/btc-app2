import time
import requests
import pandas as pd
import streamlit as st
import plotly.graph_objects as go

st.set_page_config(page_title="BTC Live Chart (IST)", layout="wide")

# Screen ka extra gap kam karne ke liye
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

# Upar time frame chunne ke liye chota option
col1, col2 = st.columns([1, 5])
with col1:
    tf = st.selectbox("Timeframe", ["1m", "5m", "15m", "1h", "4h", "1d"], index=3)

@st.cache_data(ttl=10)
def fetch_candles(resolution):
    end = int(time.time())
    # Timeframe ke hisab se pichla data mangwana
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
        
    # Time ko UTC se UTC+5:30 (Asia/Kolkata) mein badalna
    df["ist_time"] = pd.to_datetime(df["time"], unit="s", utc=True).dt.tz_convert("Asia/Kolkata")
    
    for col in ["open", "high", "low", "close"]:
        df[col] = df[col].astype(float)
    return df

try:
    df = fetch_candles(tf)
    live_price = df["close"].iloc[-1]
    
    with col2:
        st.metric(label="BTCUSD Live Price (Delta Exchange)", value=f"${live_price:,.1f}")

    # Interactive Candlestick Chart
    fig = go.Figure(
        data=[
            go.Candlestick(
                x=df["ist_time"],
                open=df["open"],
                high=df["high"],
                low=df["low"],
                close=df["close"],
                increasing_line_color="#26a69a",
                decreasing_line_color="#ef5350",
            )
        ]
    )

    fig.update_layout(
        template="plotly_dark",
        xaxis_rangeslider_visible=False,
        height=650,
        margin=dict(l=10, r=10, t=10, b=10),
        xaxis_title="Time (IST - UTC+5:30 Kolkata)",
        yaxis_title="Price (USD)",
    )

    st.plotly_chart(fig, use_container_width=True)

except Exception as e:
    st.error(f"Data load karne mein error aaya: {e}")

# Har 15 second mein chart ko apne aap live update karne ke liye
time.sleep(15)
st.rerun()
