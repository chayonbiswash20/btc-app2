import time
import requests
import pandas as pd
import streamlit as st
import plotly.graph_objects as go
import yfinance as yf

st.set_page_config(page_title="BTC 10-Year Live Terminal (IST)", layout="wide")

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

# Top Control Bar: Timeframe | Indicators | Strategy | Scale | Live Price
col1, col2, col3, col4, col5 = st.columns([1.1, 2.2, 1.4, 0.9, 1.4])

with col1:
    tf_label = st.selectbox(
        "Timeframe",
        ["15min", "30min", "1h", "4h", "1D", "1Month"],
        index=4,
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

with col4:
    st.write("")
    use_log = st.checkbox("Log Scale", value=False)

@st.cache_data(ttl=20)
def fetch_10_year_history(tf):
    # 1D aur 1Month ke liye Yahoo Finance se poore 10 saal (2016-2026) ka free data
    if tf in ["1D", "1Month"]:
        interval = "1d" if tf == "1D" else "1mo"
        df = yf.download("BTC-USD", period="10y", interval=interval, progress=False)
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        df = df.reset_index()
        time_col = "Date" if "Date" in df.columns else df.columns[0]
        df["IST Time"] = pd.to_datetime(df[time_col], utc=True).dt.tz_convert("Asia/Kolkata")
        df = df.rename(columns={"Open": "open", "High": "high", "Low": "low", "Close": "close"})
        df = df[["IST Time", "open", "high", "low", "close"]].dropna().reset_index(drop=True)
        return df

    # 15min, 30min, 1h, 4h ke liye CryptoCompare (limit=2000 bina API key ke 100% free)
    host = "min-api." + "cryptocompare.com"
    headers = {"User-Agent": "Mozilla/5.0"}

    if tf in ["1h", "4h"]:
        agg = 1 if tf == "1h" else 4
        url = f"https://{host}/data/v2/histohour"
        params = {"fsym": "BTC", "tsym": "USD", "limit": 2000, "aggregate": agg}
    else:
        agg = 15 if tf == "15min" else 30
        url = f"https://{host}/data/v2/histominute"
        params = {"fsym": "BTC", "tsym": "USD", "limit": 2000, "aggregate": agg}

    r = requests.get(url, params=params, headers=headers, timeout=15)
    r.raise_for_status()
    res = r.json()

    if res.get("Response") != "Success":
        raise Exception(res.get("Message", "API se data nahi mila"))

    df = pd.DataFrame(res["Data"]["Data"])
    df = df[df["close"] > 0].drop_duplicates(subset=["time"]).reset_index(drop=True)
    df["IST Time"] = pd.to_datetime(df["time"], unit="s", utc=True).dt.tz_convert("Asia/Kolkata")
    df = df.sort_values("IST Time").reset_index(drop=True)
    return df[["IST Time", "open", "high", "low", "close"]]

try:
    df = fetch_10_year_history(tf_label)
    live_price = float(df["close"].iloc[-1])

    with col5:
        st.metric(label="BTC/USD Live (IST)", value=f"${live_price:,.1f}")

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

    if tf_label == "1Month":
        start_zoom = df["IST Time"].iloc[0]
    else:
        start_zoom = df["IST Time"].iloc[-150] if len(df) > 150 else df["IST Time"].iloc[0]
    end_zoom = df["IST Time"].iloc[-1]

    fig.update_layout(
        template="plotly_dark",
        xaxis_rangeslider_visible=False,
        height=600,
        margin=dict(l=10, r=10, t=10, b=10),
        xaxis=dict(
            title="Time (UTC+5:30 Kolkata) — Scroll/Zoom karke 10 saal peeche dekhein",
            range=[start_zoom, end_zoom],
        ),
        yaxis=dict(
            title="Price (USD)",
            type="log" if use_log else "linear",
            autorange=True,
            fixedrange=False,
        ),
        dragmode="pan",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )

    st.plotly_chart(fig, use_container_width=True, config={"scrollZoom": True})

except Exception as e:
    st.error(f"Error: {e}")

time.sleep(20)
st.rerun()
