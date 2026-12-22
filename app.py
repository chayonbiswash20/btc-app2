import time
import requests
import pandas as pd
import streamlit as st
import plotly.graph_objects as go

st.set_page_config(page_title="BTC Live Terminal (IST)", layout="wide")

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

@st.cache_data(ttl=10)
def fetch_candles(tf):
    kraken_tf = {
        "15min": 15,
        "30min": 30,
        "1h": 60,
        "4h": 240,
        "1D": 1440,
        "1Month": 10080,
    }
    interval = kraken_tf[tf]
    host = "api." + "kraken.com"
    url = f"https://{host}/0/public/OHLC"

    r = requests.get(
        url,
        params={"pair": "XBTUSD", "interval": interval},
        headers={"User-Agent": "Mozilla/5.0"},
        timeout=15,
    )
    r.raise_for_status()
    res = r.json()

    if res.get("error"):
        raise Exception(res["error"])

    pair_key = [k for k in res["result"].keys() if k != "last"][0]
    raw_data = res["result"][pair_key]

    df = pd.DataFrame(
        raw_data,
        columns=["time", "open", "high", "low", "close", "vwap", "volume", "count"],
    )
    df["time"] = pd.to_numeric(df["time"])
    for col in ["open", "high", "low", "close"]:
        df[col] = df[col].astype(float)

    # Time ko UTC+5:30 (Asia/Kolkata) mein badalna
    df["IST Time"] = pd.to_datetime(df["time"], unit="s", utc=True).dt.tz_convert("Asia/Kolkata")
    df = df.sort_values("IST Time").reset_index(drop=True)

    if tf == "1Month":
        df = (
            df.set_index("IST Time")
            .resample("ME")
            .agg({"open": "first", "high": "max", "low": "min", "close": "last"})
            .dropna()
            .reset_index()
        )
    else:
        df = df.tail(150).reset_index(drop=True)

    return df

try:
    df = fetch_candles(tf_label)
    live_price = df["close"].iloc[-1]

    with col4:
        st.metric(label="BTC/USD Live (IST - Kolkata)", value=f"${live_price:,.1f}")

    # Red & Green Candlestick Chart banana
    fig = go.Figure()

    fig.add_trace(
        go.Candlestick(
            x=df["IST Time"],
            open=df["open"],
            high=df["high"],
            low=df["low"],
            close=df["close"],
            name="BTC/USD",
            increasing_line_color="#26a69a",
            decreasing_line_color="#ef5350",
        )
    )

    # Indicators add karna
    if "EMA 9" in selected_indicators:
        df["EMA 9"] = df["close"].ewm(span=9, adjust=False).mean()
        fig.add_trace(go.Scatter(x=df["IST Time"], y=df["EMA 9"], mode="lines", name="EMA 9", line=dict(color="#29b6f6", width=1.5)))

    if "EMA 21" in selected_indicators:
        df["EMA 21"] = df["close"].ewm(span=21, adjust=False).mean()
        fig.add_trace(go.Scatter(x=df["IST Time"], y=df["EMA 21"], mode="lines", name="EMA 21", line=dict(color="#ffa726", width=1.5)))

    if "EMA 48" in selected_indicators:
        df["EMA 48"] = df["close"].ewm(span=48, adjust=False).mean()
        fig.add_trace(go.Scatter(x=df["IST Time"], y=df["EMA 48"], mode="lines", name="EMA 48", line=dict(color="#ab47bc", width=1.5)))

    if "Bollinger Bands" in selected_indicators:
        sma20 = df["close"].rolling(20).mean()
        std20 = df["close"].rolling(20).std()
        fig.add_trace(go.Scatter(x=df["IST Time"], y=sma20 + (2 * std20), mode="lines", name="BB Upper", line=dict(color="rgba(150,150,150,0.5)", width=1)))
        fig.add_trace(go.Scatter(x=df["IST Time"], y=sma20 - (2 * std20), mode="lines", name="BB Lower", line=dict(color="rgba(150,150,150,0.5)", width=1)))

    fig.update_layout(
        template="plotly_dark",
        xaxis_rangeslider_visible=False,
        height=600,
        margin=dict(l=10, r=10, t=10, b=10),
        xaxis_title="Time (UTC+5:30 Kolkata)",
        yaxis_title="Price (USD)",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )

    st.plotly_chart(fig, use_container_width=True)

except Exception as e:
    st.error(f"Error: {e}")

time.sleep(15)
st.rerun()
