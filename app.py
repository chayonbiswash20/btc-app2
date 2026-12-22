import time
import pandas as pd
import streamlit as st
import plotly.graph_objects as go
import yfinance as yf

st.set_page_config(page_title="BTC Live Terminal (IST)", layout="wide")

st.markdown(
    """
    <style>
        .block-container {
            padding-top: 1.5rem;
            padding-bottom: 0rem;
            padding-left: 1rem;
            padding-right: 1rem;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

# Top Control Bar: Timeframe | Indicators | Strategy | Scale | Live Price
col1, col2, col3, col4, col5 = st.columns([1.1, 2.2, 1.4, 1.0, 1.3])

with col1:
    tf_label = st.selectbox(
        "Timeframe",
        ["15min", "30min", "1h", "4h", "1D", "1Month"],
        index=0,
    )

with col2:
    selected_indicators = st.multiselect(
        "Indicators",
        ["EMA 9", "EMA 21", "EMA 48", "Bollinger Bands"],
        default=[],
    )

with col3:
    strategy = st.selectbox(
        "Strategy",
        ["None (Abhi Khali Hai)"],
        index=0,
    )

with col4:
    scale_mode = st.selectbox("Scale (A / L)", ["Auto (A)", "Log (L)"], index=0)

@st.cache_data(ttl=15)
def fetch_btc_data(tf):
    yf_config = {
        "15min": ("60d", "15m"),
        "30min": ("60d", "30m"),
        "1h": ("730d", "1h"),
        "4h": ("730d", "1h"),
        "1D": ("10y", "1d"),
        "1Month": ("10y", "1mo"),
    }

    period, interval = yf_config[tf]
    df = yf.download("BTC-USD", period=period, interval=interval, progress=False)

    if df.empty:
        raise Exception("Data load nahi ho paya, thodi der baad refresh karein.")

    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    df = df.reset_index()
    time_col = "Datetime" if "Datetime" in df.columns else ("Date" if "Date" in df.columns else df.columns[0])

    dt_series = pd.to_datetime(df[time_col])
    if dt_series.dt.tz is None:
        dt_series = dt_series.dt.tz_localize("UTC")
    df["IST Time"] = dt_series.dt.tz_convert("Asia/Kolkata")

    df = df.rename(columns={"Open": "open", "High": "high", "Low": "low", "Close": "close"})
    df = df[["IST Time", "open", "high", "low", "close"]].dropna().sort_values("IST Time").reset_index(drop=True)

    # Galat glitch/spike candles ko clean karna taaki chart chapta na ho
    df = df[(df["open"] > 0) & (df["high"] > 0) & (df["low"] > 0) & (df["close"] > 0)].reset_index(drop=True)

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
        st.metric(label="BTC/USD (IST)", value=f"${live_price:,.1f}")

    # Screen par dikhne wali aakhiri 80 candles ke hisab se exact Y-axis zoom nikalna
    visible_candles = 60 if tf_label == "1Month" else 80
    recent_df = df.tail(visible_candles)
    y_min = recent_df["low"].min()
    y_max = recent_df["high"].max()
    y_pad = (y_max - y_min) * 0.08  # Upar aur niche sirf 8% margin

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
            increasing_fillcolor="#26a69a",
            decreasing_line_color="#ef5350",
            decreasing_fillcolor="#ef5350",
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

    start_zoom = df["IST Time"].iloc[-visible_candles] if len(df) > visible_candles else df["IST Time"].iloc[0]
    end_zoom = df["IST Time"].iloc[-1]

    yaxis_settings = dict(
        title="Price (USD)",
        side="right",  # TradingView ki tarah price right side mein
        fixedrange=False,
    )

    if scale_mode == "Log (L)":
        yaxis_settings["type"] = "log"
        yaxis_settings["autorange"] = True
    else:
        yaxis_settings["type"] = "linear"
        yaxis_settings["range"] = [y_min - y_pad, y_max + y_pad]

    fig.update_layout(
        template="plotly_dark",
        xaxis_rangeslider_visible=False,
        height=620,
        margin=dict(l=10, r=50, t=10, b=10),
        xaxis=dict(
            title="Time (UTC+5:30 Kolkata)",
            range=[start_zoom, end_zoom],
            fixedrange=False,
        ),
        yaxis=yaxis_settings,
        dragmode="zoom",  # Mouse se kisi bhi area ko select karke zoom kar sakte hain
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
    )

    st.plotly_chart(
        fig,
        use_container_width=True,
        config={
            "scrollZoom": True,
            "displayModeBar": True,
            "modeBarButtonsToAdd": ["drawline", "eraseshape"],
        },
    )

except Exception as e:
    st.error(f"Error: {e}")

time.sleep(20)
st.rerun()
