import datetime
from pathlib import Path
import pandas as pd
import streamlit as st
from nse import NSE
import hmac

def check_password():
    """Require password login when APP_PASSWORD is configured in Streamlit Secrets."""
    secret_pwd = "Pooru@1991"
    try:
        secret_pwd = st.secrets.get("APP_PASSWORD", "Pooru@1991")
    except Exception:
        pass

    if not secret_pwd:
        return True  # No password set locally -> open directly

    if st.session_state.get("authenticated"):
        return True

    st.markdown("## 🔒 Private Market Terminal")
    pwd = st.text_input("Enter Terminal Password", type="password")
    if st.button("Unlock Terminal", type="primary"):
        if hmac.compare_digest(pwd, secret_pwd):
            st.session_state["authenticated"] = True
            st.rerun()
        else:
            st.error("Incorrect password.")
    return False

if not check_password():
    st.stop()

# --- Page Config ---
st.set_page_config(
    page_title="NSE Live Option Chain Terminal",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

# --- Dark Navy & Gold Terminal Theme ---
st.markdown(
    """
    <style>
    .stApp { background-color: #0E1726; color: #E2E8F0; }
    section[data-testid="stSidebar"] { background-color: #162238; }
    div[data-testid="stMetric"] {
        background-color: #1B2A4A;
        border: 1px solid #2D4263;
        border-radius: 8px;
        padding: 10px 14px;
    }
    div[data-testid="stMetricLabel"] { color: #94A3B8 !important; font-size: 0.8rem !important; }
    div[data-testid="stMetricValue"] { color: #F8FAFC !important; font-size: 1.25rem !important; }
    .terminal-banner {
        background: linear-gradient(90deg, #1B365D 0%, #2C4D75 100%);
        padding: 12px 18px;
        border-radius: 8px;
        border-left: 5px solid #F59E0B;
        margin-bottom: 14px;
        font-weight: 600;
        color: #FFFFFF;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

DATA_DIR = Path(__file__).resolve().parent / "nse_cache"
DATA_DIR.mkdir(exist_ok=True)

NSE_INDICES = {
    "NIFTY": {"step": 50},
    "BANKNIFTY": {"step": 100},
    "FINNIFTY": {"step": 50},
}

@st.cache_resource
def get_nse_client():
    return NSE(download_folder=DATA_DIR)

@st.cache_data(ttl=4)
def fetch_nse_chain(symbol: str, selected_expiry: str):
    nse = get_nse_client()
    raw = nse.option_chain(symbol)
    records = raw.get("records", {})
    filtered = raw.get("filtered", {})
    exps = records.get("expiryDates", [])
    active_exp = exps[0] if (selected_expiry == "AUTO" and exps) else selected_expiry

    rec_rows = records.get("data", [])
    matching = [r for r in rec_rows if r.get("expiryDate") == active_exp]
    if not matching:
        matching = filtered.get("data", []) or rec_rows

    spot = records.get("underlyingValue", 0)
    if not spot:
        for r in matching:
            val = r.get("CE", {}).get("underlyingValue") or r.get("PE", {}).get("underlyingValue")
            if val:
                spot = val
                break

    strikes_map = {}
    tot_ce, tot_pe = 0, 0
    for item in matching:
        s = int(round(float(item.get("strikePrice", 0))))
        strikes_map[s] = item
        tot_ce += item.get("CE", {}).get("openInterest", 0) or 0
        tot_pe += item.get("PE", {}).get("openInterest", 0) or 0

    if tot_ce == 0 and isinstance(filtered.get("CE"), dict):
        tot_ce = filtered["CE"].get("totOI", 0) or 0
    if tot_pe == 0 and isinstance(filtered.get("PE"), dict):
        tot_pe = filtered["PE"].get("totOI", 0) or 0

    return {
        "spot": spot,
        "expiries": exps[:8],
        "active_exp": active_exp,
        "strikes_map": strikes_map,
        "tot_ce": tot_ce,
        "tot_pe": tot_pe,
    }

def direct_price_change(opt_dict):
    if not opt_dict:
        return None
    if isinstance(opt_dict.get("change"), (int, float)):
        return round(float(opt_dict["change"]), 2)
    lp, prev = opt_dict.get("lastPrice"), opt_dict.get("previousClose")
    if isinstance(lp, (int, float)) and isinstance(prev, (int, float)) and prev > 0:
        return round(float(lp) - float(prev), 2)
    return None

def calculate_max_pain(strikes_map):
    strikes = sorted(strikes_map.keys())
    if not strikes:
        return 0
    best_strike, min_loss = strikes[0], None
    for exp_price in strikes:
        loss = sum(
            ((exp_price - s) * (d.get("CE", {}).get("openInterest", 0) or 0) if exp_price > s else 0)
            + ((s - exp_price) * (d.get("PE", {}).get("openInterest", 0) or 0) if exp_price < s else 0)
            for s, d in strikes_map.items()
        )
        if min_loss is None or loss < min_loss:
            min_loss, best_strike = loss, exp_price
    return best_strike

# --- Sidebar Controls ---
with st.sidebar:
    st.markdown("## ⚙️ NSE Terminal Controls")
    strike_cnt = st.select_slider("Strikes Around ATM (±)", options=[3, 5, 7, 10, 12, 15], value=5)
    auto_stream = st.toggle("Live Auto-Refresh", value=True)
    refresh_sec = st.slider("Refresh Interval (sec)", 2, 15, 5)

    if st.button("🔄 REFRESH NOW", width="stretch", type="primary"):
        st.cache_data.clear()
        st.rerun()

# --- Top Selectors ---
col1, col2 = st.columns([1, 1])
with col1:
    nse_sym = st.selectbox("Index", list(NSE_INDICES.keys()), index=0)
with col2:
    init_data = fetch_nse_chain(nse_sym, "AUTO")
    exp_options = init_data["expiries"] or ["AUTO"]
    nse_exp = st.selectbox("Option Expiry", exp_options, index=0)

# --- Live Option Chain Fragment ---
@st.fragment(run_every=refresh_sec if auto_stream else None)
def render_nse_terminal():
    now_str = datetime.datetime.now().strftime("%H:%M:%S")
    data = fetch_nse_chain(nse_sym, nse_exp)
    spot = data["spot"]
    step = NSE_INDICES[nse_sym]["step"]
    atm = int(round(float(spot) / step) * step) if spot else 0
    pcr = round(data["tot_pe"] / data["tot_ce"], 2) if data["tot_ce"] > 0 else 0
    max_pain = calculate_max_pain(data["strikes_map"])

    st.markdown(
        f'<div class="terminal-banner">🇮🇳 {nse_sym} ({data["active_exp"]}) &nbsp;|&nbsp; LIVE NSE OPTION CHAIN &nbsp;|&nbsp; SYNC: {now_str}</div>',
        unsafe_allow_html=True,
    )

    m1, m2, m3, m4, m5, m6 = st.columns(6)
    m1.metric("SPOT LTP", f"{spot:,.2f}")
    m2.metric("ATM STRIKE", f"{atm:,}")
    m3.metric("TOTAL CE OI", f"{data['tot_ce']:,}")
    m4.metric("TOTAL PE OI", f"{data['tot_pe']:,}")
    m5.metric("PCR", f"{pcr:.2f}")
    m6.metric("MAX PAIN", f"{max_pain:,}")

    target_strikes = (
        [atm + (i * step) for i in range(-strike_cnt, strike_cnt + 1)]
        if atm
        else sorted(data["strikes_map"].keys())[:11]
    )

    rows = []
    for s in target_strikes:
        item = data["strikes_map"].get(s, {})
        ce, pe = item.get("CE", {}), item.get("PE", {})
        rows.append({
            "CE OI": ce.get("openInterest", 0),
            "CE OI CHG": ce.get("changeinOpenInterest", 0),
            "CE VOL": ce.get("totalTradedVolume", 0),
            "CE IV": ce.get("impliedVolatility", 0.0),
            "CE CHG": direct_price_change(ce),
            "CE LTP": ce.get("lastPrice", 0.0),
            "STRIKE": s,
            "PE LTP": pe.get("lastPrice", 0.0),
            "PE CHG": direct_price_change(pe),
            "PE IV": pe.get("impliedVolatility", 0.0),
            "PE VOL": pe.get("totalTradedVolume", 0),
            "PE OI CHG": pe.get("changeinOpenInterest", 0),
            "PE OI": pe.get("openInterest", 0),
        })

    df = pd.DataFrame(rows)

    def style_chain(row):
        styles = [""] * len(row)
        if row["STRIKE"] == atm:
            styles = ["background-color: #423618; color: #FDE68A; font-weight: bold"] * len(row)
        else:
            styles[6] = "background-color: #1E293B; font-weight: bold; color: #38BDF8"
        for col_name in ("CE CHG", "PE CHG", "CE OI CHG", "PE OI CHG"):
            idx = df.columns.get_loc(col_name)
            val = row[col_name]
            if isinstance(val, (int, float)):
                if val > 0:
                    styles[idx] += "; color: #4ADE80; font-weight: 600"
                elif val < 0:
                    styles[idx] += "; color: #F87171; font-weight: 600"
        return styles

    st.dataframe(
        df.style.apply(style_chain, axis=1).format({
            "CE OI": "{:,.0f}",
            "CE OI CHG": "{:+,.0f}",
            "CE VOL": "{:,.0f}",
            "CE IV": "{:.2f}",
            "CE CHG": "{:+.2f}",
            "CE LTP": "{:,.2f}",
            "STRIKE": "{:,.0f}",
            "PE LTP": "{:,.2f}",
            "PE CHG": "{:+.2f}",
            "PE IV": "{:.2f}",
            "PE VOL": "{:,.0f}",
            "PE OI CHG": "{:+,.0f}",
            "PE OI": "{:,.0f}",
        }, na_rep="-"),
        width="stretch",
        hide_index=True,
        height=470,
    )

render_nse_terminal()
