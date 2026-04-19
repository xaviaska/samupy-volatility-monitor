import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import plotly.express as px
import datetime
from streamlit_autorefresh import st_autorefresh

# -----------------------------
# CONFIG
# -----------------------------
tickers = ["VXX", "VIXY", "UVXY"]
start_date = "2020-01-01"

# decay log (model propi)
decay_log = {
    "UVXY": -0.003250,
    "VIXY": -0.001766,
    "VXX": -0.001723
}

decay_factor = {k: np.exp(v) for k, v in decay_log.items()}

# -----------------------------
# FUNCIONS
# -----------------------------
@st.cache_data
def get_raw_series(ticker):
    df = yf.Ticker(ticker).history(
        start=start_date,
        auto_adjust=False
    )
    
    df = df.reset_index()
    df["Date"] = pd.to_datetime(df["Date"])
    
    df = df[["Date", "Adj Close", "Stock Splits"]]
    
    splits = df["Stock Splits"].replace(0, 1)
    factor = splits[::-1].cumprod()[::-1]
    
    df["Raw Close"] = df["Adj Close"] * factor
    df["Ticker"] = ticker
    
    return df


def compute_threshold(df):
    split_days = df[df["Stock Splits"] != 0].copy()
    split_days["Prev Raw Close"] = df["Raw Close"].shift(1).loc[split_days.index]
    
    return split_days["Prev Raw Close"].median()


def days_to_split(current_price, threshold, decay):
    if current_price <= threshold:
        return 0
    
    if decay >= 1 or decay <= 0:
        return None
    
    t = np.log(threshold / current_price) / np.log(decay)
    
    return int(max(t, 0))


def risk_label(days):
    if days is None:
        return "⚪ Unknown"
    elif days == 0:
        return "🔴 Imminent"
    elif days < 30:
        return "🔴 High"
    elif days < 90:
        return "🟡 Medium"
    else:
        return "🟢 Low"


# -----------------------------
# UI
# -----------------------------
st.set_page_config(layout="wide")

st.title("📉 Volatility Split Monitor - by Samupy")

st.markdown(
    "### 🧠 Samupy · Volatility Research\n"
    "🔗 [samupy.com](https://samupy.com)"
)

st.caption(
    "Monitor and estimate reverse splits in volatility ETFs using decay-based models."
)

# auto-refresh cada hora
st_autorefresh(interval=3600 * 1000, key="datarefresh")

# botó refresh manual
if st.button("🔄 Refresh data"):
    st.cache_data.clear()
    st.rerun()

# timestamp
st.caption(f"Last update: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

# -----------------------------
# DATA PIPELINE
# -----------------------------
dfs = []
thresholds = {}
predictions = {}
current_prices = {}

for t in tickers:
    df = get_raw_series(t)
    dfs.append(df)
    
    threshold = compute_threshold(df)
    thresholds[t] = threshold
    
    current_price = df["Raw Close"].iloc[-1]
    current_prices[t] = current_price
    
    decay = decay_factor[t]
    predictions[t] = days_to_split(current_price, threshold, decay)

data_all = pd.concat(dfs)

# -----------------------------
# CARDS
# -----------------------------
cols = st.columns(3)

for i, t in enumerate(tickers):
    with cols[i]:
        st.subheader(t)
        
        st.metric("Current Price", f"{current_prices[t]:.2f}")
        st.metric("Threshold", f"{thresholds[t]:.2f}")
        st.metric("Days to Split", predictions[t])
        
        distance = current_prices[t] / thresholds[t]
        st.write(f"Distance: **{distance:.2f}x**")
        
        st.write(f"Risk: {risk_label(predictions[t])}")

# -----------------------------
# GRÀFIC
# -----------------------------
st.subheader("📊 Raw Price (log scale)")

fig = px.line(
    data_all,
    x="Date",
    y="Raw Close",
    color="Ticker",
    log_y=True
)

st.plotly_chart(fig, use_container_width=True)

# -----------------------------
# SPLIT TABLES
# -----------------------------
st.subheader("📋 Split History")

for t in tickers:
    df = data_all[data_all["Ticker"] == t].copy()
    
    split_days = df[df["Stock Splits"] != 0].copy()
    split_days["Prev Raw Close"] = df["Raw Close"].shift(1).loc[split_days.index]
    
    st.write(f"### {t}")
    st.dataframe(split_days[["Date", "Stock Splits", "Prev Raw Close"]])

# -----------------------------
# FOOTER
# -----------------------------
st.markdown("---")

st.markdown(
    "📊 More tools and volatility research → [samupy.com](https://samupy.com)"
)