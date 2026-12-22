import time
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

with col4:
    st.write("")
    use_log = st.checkbox("Log Scale", value=False)

@st.cache_data(ttl=15)
def fetch_btc_data(tf):
    # Yahoo Finance settings har timeframe ke hisab se (100% Free, No API Key)
    yf_config = {
        "15min": ("60d", "15m"),    # Pichle 60 din ka 15min data
        "30min": ("60d", "30m"),    # Pichle 60 din ka 30min data
        "1h": ("730d", "1h"),       # Pichle 2 saal ka 1h data
        "4h": ("730d", "1h"),       # 2 saal ka 1h data lekar 4h candles banayenge
        "1D": ("10y", "1d"),        # Poore 10 saal ka daily data
        "1Month": ("10y", "1mo"),   # Poore 10 saal ka monthly data
    }

    period, interval = yf_config[tf]
    df = yf.download("BTC-USD", period=period, interval=interval, progress=False)

    if df.empty:
        raise Exception("Yahoo Finance se data nahi mila, thodi der baad try karein.")

    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    df = df.reset_index()
    time_col = "Datetime" if "Datetime" in df.columns else ("Date" if "Date" in df.columns else df.columns[0])

    # Time ko UTC+5:30 (Asia/Kolkata) mein badalna
    dt_series = pd.to_datetime(df[time_col])
    if dt_series.dt.tz is None:
        dt_series = dt_series.dt.tz_localize("UTC")
    df["IST Time"] = dt_series.dt.tz_convert("Asia/Kolkata")

    df = df.rename(columns={"Open": "open", "High": "high", "Low": "low", "Close": "close"})
    df = df[["IST Time", "open", "high", "low", "close"]].dropna().sort_values("IST Time").reset_index(drop=True)

    # 4h timeframe ke liye 1h candles ko 4h mein resample karna
    if tf == "4h":
        df = (
            df.set_index("IST Time")
            .resample("4h")
            .agg({"open": "first", "high": "max", "low": "min", "close": "last"})
            .dropna()
            .reset_index()
        )

    return df

try:
    df = fetch_btc_data(tf_label)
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
            title="Time (UTC+5:30 Kolkata) — Scroll/Zoom karke purana data dekhein",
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
