import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import plotly.express as px

# -----------------------------
# CONFIG
# -----------------------------
tickers = ["VXX", "VIXY", "UVXY"]
start_date = "2020-01-01"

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


# -----------------------------
# UI HEADER
# -----------------------------
st.set_page_config(layout="wide")

st.title("📉 Samupy · Volatility Split Monitor")

st.markdown("🧠 **Samupy Volatility Research** · [samupy.com](https://samupy.com)")

st.caption(
    "Estimate reverse split timing in volatility ETFs using decay-based models."
)

if st.button("🔄 Refresh data"):
    st.cache_data.clear()
    st.rerun()

st.divider()

# -----------------------------
# DATA PIPELINE (IMPORTANT)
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
# ORDENAR PER URGÈNCIA
# -----------------------------
sorted_tickers = sorted(
    tickers,
    key=lambda t: predictions[t] if predictions[t] is not None else 999
)

# -----------------------------
# CARDS
# -----------------------------
cols = st.columns(len(sorted_tickers))

for i, t in enumerate(sorted_tickers):
    with cols[i]:
        st.subheader(t)

        st.metric("Price", f"{current_prices[t]:.2f}")
        st.metric("Threshold", f"{thresholds[t]:.2f}")
        st.metric("Days to Split", predictions[t])

        distance = current_prices[t] / thresholds[t]
        st.metric("Distance", f"{distance:.2f}x")

        # semàfor visual
        days = predictions[t]

        if days is None:
            st.info("⚪ No clear decay regime")
        elif days == 0:
            st.error("🔴 Split imminent")
        elif days < 30:
            st.error("🔴 High risk")
        elif days < 90:
            st.warning("🟡 Medium risk")
        else:
            st.success("🟢 Low risk")

st.divider()

# -----------------------------
# GRÀFICS PER ETF (NET I LLEGIBLE)
# -----------------------------
st.subheader("📊 Raw Price vs Threshold")

for t in sorted_tickers:
    subset = data_all[data_all["Ticker"] == t]

    st.write(f"### {t}")

    fig = px.line(
        subset,
        x="Date",
        y="Raw Close",
        log_y=False,
        title=None
    )

    # línia de threshold
    fig.add_hline(
        y=thresholds[t],
        line_dash="dot",
        annotation_text="Threshold",
        annotation_position="top left"
    )

    # millores visuals
    fig.update_layout(
        margin=dict(l=10, r=10, t=10, b=10),
        height=300,
        showlegend=False
    )

    st.plotly_chart(fig, use_container_width=True)

st.caption(
    "Reverse splits typically occur when price approaches a structural threshold."
)

st.divider()

# -----------------------------
# SPLITS (NET)
# -----------------------------
st.subheader("📋 Recent Splits")

for t in tickers:
    df = data_all[data_all["Ticker"] == t].copy()

    split_days = df[df["Stock Splits"] != 0].copy()
    split_days["Prev Raw Close"] = df["Raw Close"].shift(1).loc[split_days.index]

    st.write(f"### {t}")
    st.dataframe(
        split_days[["Date", "Stock Splits", "Prev Raw Close"]].tail(5),
        use_container_width=True
    )

# -----------------------------
# FOOTER
# -----------------------------
st.divider()

st.markdown(
    "📊 More tools & research → [samupy.com](https://samupy.com)"
)