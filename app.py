import datetime
import hmac
import json
import random
import re
import string
import threading
import time
from pathlib import Path
import pandas as pd
import requests
import streamlit as st
from nse import NSE
from websocket import WebSocketApp

st.set_page_config(
    page_title="Live Market Terminal",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

# --- Optional Password Gate ---
def check_password():
    secret_pwd = "Pooru@1991"
    try:
        secret_pwd = st.secrets.get("APP_PASSWORD", "")
    except Exception:
        pass
    if not secret_pwd or st.session_state.get("authenticated"):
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

DATA_DIR = Path("/tmp/nse_cache")
DATA_DIR.mkdir(exist_ok=True)

NSE_INDICES = {"NIFTY": {"step": 50}, "BANKNIFTY": {"step": 100}, "FINNIFTY": {"step": 50}}
TV_INSTRUMENTS = {
    "NIFTY (TV 1s)": {"spot": "NSE:NIFTY", "fut": "NSE:NIFTY1!", "opt_prefix": "NSE:NIFTY", "step": 50, "default_exp": "261201"},
    "BANKNIFTY (TV 1s)": {"spot": "NSE:BANKNIFTY", "fut": "NSE:BANKNIFTY1!", "opt_prefix": "NSE:BANKNIFTY", "step": 100, "default_exp": "261230"},
    "SENSEX (BSE 1s)": {"spot": "BSE:SENSEX", "fut": "BSE:SENSEX1!", "opt_prefix": "BSE:SENSEX", "step": 100, "default_exp": "261203"},
    "GOLD (MCX 1s)": {"spot": "MCX:GOLD1!", "fut": "MCX:GOLD1!", "opt_prefix": "MCX:GOLD", "step": 500, "default_exp": "261224"},
    "SILVER (MCX 1s)": {"spot": "MCX:SILVER1!", "fut": "MCX:SILVER1!", "opt_prefix": "MCX:SILVER", "step": 1000, "default_exp": "261224"},
    "CRUDEOIL (MCX 1s)": {"spot": "MCX:CRUDEOIL1!", "fut": "MCX:CRUDEOIL1!", "opt_prefix": "MCX:CRUDEOIL", "step": 50, "default_exp": "261216"},
    "NATURALGAS (MCX 1s)": {"spot": "MCX:NATURALGAS1!", "fut": "MCX:NATURALGAS1!", "opt_prefix": "MCX:NATURALGAS", "step": 5, "default_exp": "261223"},
}

@st.cache_resource
def get_nse_client():
    return NSE(download_folder=DATA_DIR)

@st.cache_data(ttl=5)
def fetch_nse_safe(symbol: str, selected_expiry: str):
    try:
        nse = get_nse_client()
        raw = nse.option_chain(symbol)
        records = raw.get("records", {})
        filtered = raw.get("filtered", {})
        exps = records.get("expiryDates", [])
        active_exp = exps[0] if (selected_expiry == "AUTO" and exps) else selected_expiry
        rec_rows = records.get("data", [])
        matching = [r for r in rec_rows if r.get("expiryDate") == active_exp] or filtered.get("data", []) or rec_rows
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
        return {"ok": True, "spot": spot, "expiries": exps[:8], "active_exp": active_exp, "strikes_map": strikes_map, "tot_ce": tot_ce, "tot_pe": tot_pe}
    except Exception as e:
        return {"ok": False, "error": str(e)}

@st.cache_resource
def get_tv_store():
    store = {"quotes": {}, "subscribed": set(), "ws": None, "session": ""}

    def worker():
        while True:
            try:
                sess = "qs_" + "".join(random.choices(string.ascii_lowercase + string.digits, k=12))
                store["session"] = sess
                store["subscribed"] = set()

                def send_msg(ws, func, args):
                    p = json.dumps({"m": func, "p": args})
                    ws.send(f"~m~{len(p)}~m~{p}")

                def on_open(ws):
                    store["ws"] = ws
                    send_msg(ws, "set_auth_token", ["unauthorized_user_token"])
                    send_msg(ws, "quote_create_session", [sess])
                    send_msg(ws, "quote_set_fields", [sess, "lp", "ch", "chp", "volume", "high_price", "low_price"])

                def on_message(ws, message):
                    if "~h~" in message:
                        ws.send(message)
                        return
                    for part in re.split(r"~m~\d+~m~", message):
                        if part:
                            try:
                                obj = json.loads(part)
                                if obj.get("m") == "qsd" and len(obj.get("p", [])) >= 2:
                                    sym = obj["p"][1].get("n")
                                    if sym:
                                        store["quotes"].setdefault(sym, {}).update(obj["p"][1].get("v", {}))
                            except Exception:
                                pass

                ws_app = WebSocketApp(
                    "wss://data.tradingview.com/socket.io/websocket",
                    header={"Origin": "https://www.tradingview.com"},
                    on_open=on_open,
                    on_message=on_message,
                )
                ws_app.run_forever(ping_interval=20, ping_timeout=10)
            except Exception:
                pass
            time.sleep(2)

    threading.Thread(target=worker, daemon=True).start()
    return store

def ensure_tv_subs(store, tickers):
    ws, sess = store.get("ws"), store.get("session")
    if not ws or not sess:
        return
    missing = [t for t in tickers if t and t not in store["subscribed"]]
    if missing:
        try:
            p = json.dumps({"m": "quote_add_symbols", "p": [sess] + missing})
            ws.send(f"~m~{len(p)}~m~{p}")
            store["subscribed"].update(missing)
        except Exception:
            store["subscribed"].clear()

def direct_chg(d):
    if not d:
        return None
    if isinstance(d.get("change"), (int, float)):
        return round(float(d["change"]), 2)
    lp, prev = d.get("lastPrice"), d.get("previousClose")
    if isinstance(lp, (int, float)) and isinstance(prev, (int, float)) and prev > 0:
        return round(float(lp) - float(prev), 2)
    return None

# --- Sidebar ---
with st.sidebar:
    st.markdown("## ⚙️ Terminal Controls")
    mode = st.radio("Feed Source", ["⚡ TradingView 1s Live (Cloud-Safe)", "🇮🇳 NSE Option Chain (OI + IV)"], index=0)
    strike_cnt = st.select_slider("Strikes Around ATM (±)", options=[3, 5, 7, 10, 12], value=5)
    auto_stream = st.toggle("Live Auto-Refresh", value=True)
    refresh_sec = st.slider("Refresh Interval (sec)", 1, 15, 2 if "TradingView" in mode else 5)
    if st.button("🔄 REFRESH NOW", width="stretch", type="primary"):
        st.cache_data.clear()
        st.rerun()

if "TradingView" in mode:
    tv_store = get_tv_store()
    c1, c2 = st.columns([1, 1])
    with c1:
        tv_name = st.selectbox("Instrument", list(TV_INSTRUMENTS.keys()), index=0)
    with c2:
        opt_code = st.text_input("Option Expiry Code (YYMMDD)", value=TV_INSTRUMENTS[tv_name]["default_exp"], key=f"exp_{tv_name}")

    @st.fragment(run_every=refresh_sec if auto_stream else None)
    def render_tv():
        now_str = datetime.datetime.now().strftime("%H:%M:%S")
        cfg = TV_INSTRUMENTS[tv_name]
        ensure_tv_subs(tv_store, [cfg["spot"], cfg["fut"]])
        q_spot = tv_store["quotes"].get(cfg["spot"], {})
        q_fut = tv_store["quotes"].get(cfg["fut"], {})
        spot_lp, fut_lp = q_spot.get("lp", 0), q_fut.get("lp", 0)
        step = cfg["step"]
        ref = fut_lp or spot_lp
        atm = int(round(float(ref) / step) * step) if ref else 0

        target_strikes = [atm + (i * step) for i in range(-strike_cnt, strike_cnt + 1)] if atm else []
        ensure_tv_subs(tv_store, [f"{cfg['opt_prefix']}{opt_code}{side}{s}" for s in target_strikes for side in ("C", "P")])

        st.markdown(f'<div class="terminal-banner">⚡ {tv_name} ({opt_code}) &nbsp;|&nbsp; CLOUD STREAM &nbsp;|&nbsp; SYNC: {now_str}</div>', unsafe_allow_html=True)
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("SPOT LTP", f"{spot_lp:,.2f}" if spot_lp else "Connecting...", f"{q_spot.get('ch', 0):+.2f}" if q_spot.get("ch") is not None else None)
        m2.metric("FUTURES LTP", f"{fut_lp:,.2f}" if fut_lp else "Connecting...", f"{q_fut.get('ch', 0):+.2f}" if q_fut.get("ch") is not None else None)
        m3.metric("ATM STRIKE", f"{atm:,}" if atm else "-")
        m4.metric("FUT VOLUME", f"{q_fut.get('volume', 0):,.0f}")

        if target_strikes:
            rows = []
            for s in target_strikes:
                ce = tv_store["quotes"].get(f"{cfg['opt_prefix']}{opt_code}C{s}", {})
                pe = tv_store["quotes"].get(f"{cfg['opt_prefix']}{opt_code}P{s}", {})
                rows.append({
                    "CE VOL": ce.get("volume", 0), "CE CHG": ce.get("ch", 0.0), "CE LTP": ce.get("lp", 0.0),
                    "STRIKE": s,
                    "PE LTP": pe.get("lp", 0.0), "PE CHG": pe.get("ch", 0.0), "PE VOL": pe.get("volume", 0),
                })
            df = pd.DataFrame(rows)
            st.dataframe(
                df.style.apply(lambda r: ["background-color: #423618; color: #FDE68A; font-weight: bold"] * len(r) if r["STRIKE"] == atm else [""] * len(r), axis=1).format({
                    "CE VOL": "{:,.0f}", "CE CHG": "{:+.2f}", "CE LTP": "{:,.2f}", "STRIKE": "{:,.0f}",
                    "PE LTP": "{:,.2f}", "PE CHG": "{:+.2f}", "PE VOL": "{:,.0f}",
                }, na_rep="-"),
                width="stretch",
                hide_index=True,
                height=460,
            )

    render_tv()

else:
    nse_sym = st.selectbox("Index", list(NSE_INDICES.keys()), index=0)
    data = fetch_nse_safe(nse_sym, "AUTO")
    if not data["ok"]:
        st.error(f"NSE India blocked or timed out from this cloud server IP: `{data['error']}`")
        st.info("Switch to **⚡ TradingView 1s Live (Cloud-Safe)** in the left sidebar—it works from any cloud server without Indian IP restrictions.")
    else:
        nse_exp = st.selectbox("Option Expiry", data["expiries"] or ["AUTO"], index=0)
        @st.fragment(run_every=refresh_sec if auto_stream else None)
        def render_nse():
            now_str = datetime.datetime.now().strftime("%H:%M:%S")
            d = fetch_nse_safe(nse_sym, nse_exp)
            if not d["ok"]:
                st.warning(f"NSE Sync Warning: {d['error']}")
                return
            spot = d["spot"]
            step = NSE_INDICES[nse_sym]["step"]
            atm = int(round(float(spot) / step) * step) if spot else 0
            pcr = round(d["tot_pe"] / d["tot_ce"], 2) if d["tot_ce"] > 0 else 0
            st.markdown(f'<div class="terminal-banner">🇮🇳 {nse_sym} ({d["active_exp"]}) &nbsp;|&nbsp; SYNC: {now_str}</div>', unsafe_allow_html=True)
            m1, m2, m3, m4, m5 = st.columns(5)
            m1.metric("SPOT LTP", f"{spot:,.2f}")
            m2.metric("ATM STRIKE", f"{atm:,}")
            m3.metric("TOTAL CE OI", f"{d['tot_ce']:,}")
            m4.metric("TOTAL PE OI", f"{d['tot_pe']:,}")
            m5.metric("PCR", f"{pcr:.2f}")
            target_strikes = [atm + (i * step) for i in range(-strike_cnt, strike_cnt + 1)] if atm else sorted(d["strikes_map"].keys())[:11]
            rows = []
            for s in target_strikes:
                item = d["strikes_map"].get(s, {})
                ce, pe = item.get("CE", {}), item.get("PE", {})
                rows.append({
                    "CE OI": ce.get("openInterest", 0), "CE OI CHG": ce.get("changeinOpenInterest", 0),
                    "CE IV": ce.get("impliedVolatility", 0.0), "CE CHG": direct_chg(ce), "CE LTP": ce.get("lastPrice", 0.0),
                    "STRIKE": s,
                    "PE LTP": pe.get("lastPrice", 0.0), "PE CHG": direct_chg(pe), "PE IV": pe.get("impliedVolatility", 0.0),
                    "PE OI CHG": pe.get("changeinOpenInterest", 0), "PE OI": pe.get("openInterest", 0),
                })
            df = pd.DataFrame(rows)
            st.dataframe(df, width="stretch", hide_index=True, height=460)
        render_nse()
