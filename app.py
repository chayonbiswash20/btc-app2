import json
import requests
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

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
def fetch_candles_safe(tf):
    cb_granularity = {
        "15min": 900,
        "30min": 1800,
        "1h": 3600,
        "4h": 21600,
        "1D": 86400,
        "1Month": 86400,
    }
    gran = cb_granularity[tf]
    host = "api.exchange." + "coinbase.com"
    url = f"https://{host}/products/BTC-USD/candles"
    headers = {"User-Agent": "Mozilla/5.0"}

    all_rows = []
    batches = 12 if tf in ["1D", "1Month"] else 2
    end_ts = int(pd.Timestamp.now(tz="UTC").timestamp())

    for _ in range(batches):
        start_ts = end_ts - (300 * gran)
        params = {
            "granularity": gran,
            "start": pd.to_datetime(start_ts, unit="s", utc=True).isoformat(),
            "end": pd.to_datetime(end_ts, unit="s", utc=True).isoformat(),
        }
        r = requests.get(url, params=params, headers=headers, timeout=10)
        if r.status_code != 200:
            break
        data = r.json()
        if not data or not isinstance(data, list):
            break
        all_rows.extend(data)
        end_ts = start_ts

    if not all_rows:
        return pd.DataFrame()

    df = pd.DataFrame(all_rows, columns=["time", "low", "high", "open", "close", "volume"])
    df = df.drop_duplicates(subset=["time"]).sort_values("time").reset_index(drop=True)

    df["ts"] = df["time"].astype(int) + 19800
    for c in ["open", "high", "low", "close"]:
        df[c] = df[c].astype(float)

    if tf == "1Month":
        df["dt"] = pd.to_datetime(df["ts"], unit="s")
        df = (
            df.set_index("dt")
            .resample("ME")
            .agg({"ts": "first", "open": "first", "high": "max", "low": "min", "close": "last"})
            .dropna()
            .reset_index(drop=True)
        )

    return df[["ts", "open", "high", "low", "close"]]


try:
    df = fetch_candles_safe(tf_label)

    if df.empty:
        st.warning("Data load nahi ho paya, page refresh karein.")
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
    lw_cdn = "https://unpkg.com" + "lightweight-charts@4.1.3/dist/lightweight-charts.standalone.production.js"

    chart_html = f"""<!DOCTYPE html>
<html>
<head>
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <script src="{lw_cdn}"></script>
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
</html>"""

    components.html(chart_html, height=610)

except Exception as e:
    st.error(f"Error: {e}")
