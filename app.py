import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(page_title="BTC Live Chart", layout="wide")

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

tradingview_html = """
<div class="tradingview-widget-container" style="height: 85vh; width: 100%;">
  <div id="tradingview_btc" style="height: 100%; width: 100%;"></div>
  <script type="text/javascript" src="https://tradingview.com"></script>
  <script type="text/javascript">
  new TradingView.widget({
    "autosize": true,
    "symbol": "BINANCE:BTCUSDT",
    "interval": "60",
    "timezone": "Asia/Kolkata",
    "theme": "dark",
    "style": "1",
    "locale": "en",
    "enable_publishing": false,
    "allow_symbol_change": false,
    "hide_side_toolbar": false,
    "container_id": "tradingview_btc"
  });
  </script>
</div>
"""

components.html(tradingview_html, height=750)
