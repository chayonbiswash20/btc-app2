import json
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
import yfinance as yf

st.set_page_config(page_title="BTC Real-Time Terminal (IST)", layout="wide")

st.markdown(
    """
    <style>
        .block-container {
            padding-top: 1rem;
            padding-bottom: 0rem;
            padding-left: 0.5rem;
            padding-right: 0.5rem;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

# Top Control Bar: Timeframe | Indicators | Strategy | Scale
col1, col2, col3, col4 = st.columns([1.2, 2.2, 1.5, 1.1])

with col1:
    tf_label = st.selectbox(
        "Timeframe",
        ["15min", "30min", "1h", "4h", "1D", "1Month"],
        index=0,
    )

with col2:
    selected_indicators = st.multiselect(
        "Indicators",
        ["EMA 9", "EMA 21", "EMA 48"],
        default=["EMA 9", "EMA 21"],
    )

with col3:
    strategy = st.selectbox(
        "Strategy",
        ["None (Abhi Khali Hai)"],
        index=0,
    )

with col4:
    scale_mode = st.selectbox("Scale (A / L)", ["Auto (A)", "Log (L)"], index=0)

@st.cache_data(ttl=60)
def fetch_historical_candles(tf):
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
        return pd.DataFrame()

    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    df = df.reset_index()
    time_col = df.columns[0]

    # Safe Unix timestamp conversion + IST (+5:30 = 19800 seconds)
    dt_series = pd.to_datetime(df[time_col], utc=True)
    df["ts"] = [int(t.timestamp()) + 19800 for t in dt_series]

    df = df.rename(columns={"Open": "open", "High": "high", "Low": "low", "Close": "close"})
    df = df[["ts", "open", "high", "low", "close"]].dropna().sort_values("ts").reset_index(drop=True)
    df = df[(df["open"] > 0) & (df["close"] > 0)].reset_index(drop=True)

    if tf == "4h":
        df["dt"] = pd.to_datetime(df["ts"], unit="s")
        df = (
            df.set_index("dt")
            .resample("4h")
            .agg({"ts": "first", "open": "first", "high": "max", "low": "min", "close": "last"})
            .dropna()
            .reset_index(drop=True)
        )

    df = df.drop_duplicates(subset=["ts"]).reset_index(drop=True)
    return df

try:
    df = fetch_historical_candles(tf_label)

    if df.empty:
        st.warning("Data load ho raha hai, kripya refresh karein.")
        st.stop()

    candles_list = [
        {
            "time": int(row["ts"]),
            "open": round(float(row["open"]), 2),
            "high": round(float(row["high"]), 2),
            "low": round(float(row["low"]), 2),
            "close": round(float(row["close"]), 2),
        }
        for _, row in df.iterrows()
    ]

    ema9_list, ema21_list, ema48_list = [], [], []
    if "EMA 9" in selected_indicators:
        df["ema9"] = df["close"].ewm(span=9, adjust=False).mean()
        ema9_list = [{"time": int(r["ts"]), "value": round(float(r["ema9"]), 2)} for _, r in df.iterrows()]
    if "EMA 21" in selected_indicators:
        df["ema21"] = df["close"].ewm(span=21, adjust=False).mean()
        ema21_list = [{"time": int(r["ts"]), "value": round(float(r["ema21"]), 2)} for _, r in df.iterrows()]
    if "EMA 48" in selected_indicators:
        df["ema48"] = df["close"].ewm(span=48, adjust=False).mean()
        ema48_list = [{"time": int(r["ts"]), "value": round(float(r["ema48"]), 2)} for _, r in df.iterrows()]

    tf_seconds = {
        "15min": 900,
        "30min": 1800,
        "1h": 3600,
        "4h": 14400,
        "1D": 86400,
        "1Month": 2592000,
    }[tf_label]

    price_scale_mode = 1 if scale_mode == "Log (L)" else 0

    chart_html = f"""
    <!DOCTYPE html>
    <html>
    <head>
      <meta name="viewport" content="width=device-width, initial-scale=1.0">
      <script src="https://unpkg.com"></script>
      <style>
        body {{ margin: 0; padding: 0; background-color: #0e1117; font-family: sans-serif; overflow: hidden; }}
        #header {{
          display: flex; justify-content: space-between; align-items: center;
          padding: 8px 12px; background: #161b22; color: #e6edf3; border-bottom: 1px solid #30363d;
        }}
        #price {{ font-size: 20px; font-weight: bold; color: #26a69a; }}
        #status {{ font-size: 11px; color: #8b949e; }}
        #chart {{ width: 100%; height: 550px; }}
      </style>
    </head>
    <body>
      <div id="header">
        <div>
          <span style="font-weight:bold; font-size:14px;">BTC/USD</span>
          <span style="margin-left:6px; font-size:11px; background:#238636; padding:2px 6px; border-radius:8px;">IST +5:30</span>
        </div>
        <div id="price">Loading...</div>
        <div id="status">Connecting...</div>
      </div>
      <div id="chart"></div>

      <script>
        const chartContainer = document.getElementById('chart');
        const chart = LightweightCharts.createChart(chartContainer, {{
          width: chartContainer.clientWidth,
          height: 550,
          layout: {{
            background: {{ type: 'solid', color: '#0e1117' }},
            textColor: '#d1d4dc',
          }},
          grid: {{
            vertLines: {{ color: '#1f2937' }},
            horzLines: {{ color: '#1f2937' }},
          }},
          crosshair: {{ mode: LightweightCharts.CrosshairMode.Normal }},
          rightPriceScale: {{
            borderColor: '#30363d',
            autoScale: true,
            mode: {price_scale_mode},
          }},
          timeScale: {{
            borderColor: '#30363d',
            timeVisible: true,
            secondsVisible: false,
          }},
        }});

        const candleSeries = chart.addCandlestickSeries({{
          upColor: '#26a69a',
          downColor: '#ef5350',
          borderVisible: false,
          wickUpColor: '#26a69a',
          wickDownColor: '#ef5350',
        }});

        const candles = {json.dumps(candles_list)};
        candleSeries.setData(candles);

        const ema9Data = {json.dumps(ema9_list)};
        if (ema9Data.length > 0) {{
          const s9 = chart.addLineSeries({{ color: '#29b6f6', lineWidth: 1.5 }});
          s9.setData(ema9Data);
        }}

        const ema21Data = {json.dumps(ema21_list)};
        if (ema21Data.length > 0) {{
          const s21 = chart.addLineSeries({{ color: '#ffa726', lineWidth: 1.5 }});
          s21.setData(ema21Data);
        }}

        const ema48Data = {json.dumps(ema48_list)};
        if (ema48Data.length > 0) {{
          const s48 = chart.addLineSeries({{ color: '#ab47bc', lineWidth: 1.5 }});
          s48.setData(ema48Data);
        }}

        let lastCandle = candles[candles.length - 1];
        const tfSec = {tf_seconds};
        const priceEl = document.getElementById('price');
        const statusEl = document.getElementById('status');

        if (lastCandle) {{
          priceEl.innerText = '$' + lastCandle.close.toLocaleString('en-US', {{minimumFractionDigits: 1, maximumFractionDigits: 1}});
        }}

        // Kraken Real-Time WebSocket (0ms Tick Stream)
        function connectWebSocket() {{
          const wsHost = 'ws.' + 'kraken.com';
          const ws = new WebSocket('wss://' + wsHost);

          ws.onopen = () => {{
            statusEl.innerText = 'LIVE (0ms Tick)';
            statusEl.style.color = '#3fb950';
            ws.send(JSON.stringify({{
              event: 'subscribe',
              pair: ['XBT/USD'],
              subscription: {{ name: 'ticker' }}
            }}));
          }};

          ws.onmessage = (event) => {{
            const data = JSON.parse(event.data);
            if (Array.isArray(data) && data[1] && data[1].c) {{
              const livePrice = parseFloat(data[1].c[0]);
              const nowIstSec = Math.floor(Date.now() / 1000) + 19800;
              const candleBucket = Math.floor(nowIstSec / tfSec) * tfSec;

              priceEl.style.color = livePrice >= lastCandle.open ? '#26a69a' : '#ef5350';
              priceEl.innerText = '$' + livePrice.toLocaleString('en-US', {{minimumFractionDigits: 1, maximumFractionDigits: 1}});

              if (candleBucket > lastCandle.time) {{
                lastCandle = {{
                  time: candleBucket,
                  open: livePrice,
                  high: livePrice,
                  low: livePrice,
                  close: livePrice
                }};
              }} else {{
                lastCandle.close = livePrice;
                if (livePrice > lastCandle.high) lastCandle.high = livePrice;
                if (livePrice < lastCandle.low) lastCandle.low = livePrice;
              }}
              candleSeries.update(lastCandle);
            }}
          }};

          ws.onclose = () => {{
            statusEl.innerText = 'Reconnecting...';
            statusEl.style.color = '#d29922';
            setTimeout(connectWebSocket, 1500);
          }};
        }}

        connectWebSocket();

        window.addEventListener('resize', () => {{
          chart.applyOptions({{ width: chartContainer.clientWidth }});
        }});
      </script>
    </body>
    </html>
    """

    components.html(chart_html, height=610)

except Exception as e:
    st.error(f"Error: {e}")
