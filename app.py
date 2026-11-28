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

# --- Page Config (Must be first Streamlit call) ---
st.set_page_config(
    page_title="NSE & MCX Live Market Terminal",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

# --- Password Gate (Uses st.secrets["APP_PASSWORD"] on Cloud) ---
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

DATA_DIR = Path("/tmp/nse_cache")
DATA_DIR.mkdir(exist_ok=True)

# --- NSE Indices Config (Direct NSE API) ---
NSE_INDICES = {
    "NIFTY": {"step": 50, "tv_spot": "NSE:NIFTY", "tv_fut": "NSE:NIFTY1!", "tv_opt": "NSE:NIFTY", "tv_exp": "261201"},
    "BANKNIFTY": {"step": 100, "tv_spot": "NSE:BANKNIFTY", "tv_fut": "NSE:BANKNIFTY1!", "tv_opt": "NSE:BANKNIFTY", "tv_exp": "261230"},
    "FINNIFTY": {"step": 50, "tv_spot": "NSE:FINNIFTY", "tv_fut": "NSE:FINNIFTY1!", "tv_opt": "NSE:FINNIFTY", "tv_exp": "261229"},
}

# --- MCX Commodities Only (Authenticated TradingView Session ID) ---
MCX_COMMODITIES = {
    "GOLD (MCX)": {"fut": "MCX:GOLD1!", "opt_prefix": "MCX:GOLD", "step": 500, "default_exp": "261224"},
    "GOLDM (MCX)": {"fut": "MCX:GOLDM1!", "opt_prefix": "MCX:GOLDM", "step": 500, "default_exp": "261224"},
    "SILVER (MCX)": {"fut": "MCX:SILVER1!", "opt_prefix": "MCX:SILVER", "step": 1000, "default_exp": "261224"},
    "SILVERM (MCX)": {"fut": "MCX:SILVERM1!", "opt_prefix": "MCX:SILVERM", "step": 1000, "default_exp": "261224"},
    "CRUDEOIL (MCX)": {"fut": "MCX:CRUDEOIL1!", "opt_prefix": "MCX:CRUDEOIL", "step": 50, "default_exp": "261216"},
    "NATURALGAS (MCX)": {"fut": "MCX:NATURALGAS1!", "opt_prefix": "MCX:NATURALGAS", "step": 5, "default_exp": "261223"},
}

# --- TradingView Session ID -> Auth Token Resolver ---
def resolve_tv_auth_token(session_id: str) -> str:
    if not session_id:
        return "unauthorized_user_token"
    try:
        resp = requests.get(
            "https://www.tradingview.com/disclaimer/",
            cookies={"sessionid": session_id.strip()},
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0.0.0 Safari/537.36"},
            timeout=10,
        )
        m = re.search(r'"auth_token"\s*:\s*"([^"]+)"', resp.text)
        if m:
            return m.group(1)
    except Exception:
        pass
    return "unauthorized_user_token"

@st.cache_resource
def get_nse_client():
    return NSE(download_folder=DATA_DIR)

@st.cache_resource
def get_tv_store(session_id: str = ""):
    auth_token = resolve_tv_auth_token(session_id)
    store = {
        "quotes": {},
        "subscribed": set(),
        "ws": None,
        "session": "",
        "auth_status": "Authenticated TV Session (Real-Time)" if auth_token != "unauthorized_user_token" else "Guest TV Stream (Add TV_SESSION_ID)",
    }

    def gen_session():
        return "qs_" + "".join(random.choices(string.ascii_lowercase + string.digits, k=12))

    def send_msg(ws, func, args):
        payload = json.dumps({"m": func, "p": args})
        ws.send(f"~m~{len(payload)}~m~{payload}")

    def worker():
        while True:
            try:
                sess = gen_session()
                store["session"] = sess
                store["subscribed"] = set()

                def on_open(ws):
                    store["ws"] = ws
                    send_msg(ws, "set_auth_token", [auth_token])
                    send_msg(ws, "quote_create_session", [sess])
                    send_msg(
                        ws,
                        "quote_set_fields",
                        [sess, "lp", "ch", "chp", "volume", "open_price", "high_price", "low_price", "prev_close_price"],
                    )

                def on_message(ws, message):
                    if "~h~" in message:
                        ws.send(message)
                        return
                    for part in re.split(r"~m~\d+~m~", message):
                        if not part:
                            continue
                        try:
                            obj = json.loads(part)
                            if obj.get("m") == "qsd":
                                p = obj.get("p", [])
                                if len(p) >= 2 and isinstance(p[1], dict):
                                    sym = p[1].get("n")
                                    vals = p[1].get("v", {})
                                    if sym:
                                        store["quotes"].setdefault(sym, {}).update(vals)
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

def ensure_tv_subscriptions(store, tickers):
    ws = store.get("ws")
    sess = store.get("session")
    if not ws or not sess:
        return
    missing = [t for t in tickers if t and t not in store["subscribed"]]
    if missing:
        try:
            payload = json.dumps({"m": "quote_add_symbols", "p": [sess] + missing})
            ws.send(f"~m~{len(payload)}~m~{payload}")
            store["subscribed"].update(missing)
        except Exception:
            store["subscribed"].clear()

# --- NSE API Option Chain Fetcher ---
@st.cache_data(ttl=5)
def fetch_nse_api_chain(symbol: str, selected_expiry: str):
    try:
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
            "ok": True,
            "spot": spot,
            "expiries": exps[:8],
            "active_exp": active_exp,
            "strikes_map": strikes_map,
            "tot_ce": tot_ce,
            "tot_pe": tot_pe,
        }
    except Exception as e:
        return {"ok": False, "error": str(e)}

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
secret_tv_id = ""
try:
    secret_tv_id = st.secrets.get("TV_SESSION_ID", "")
except Exception:
    pass

with st.sidebar:
    st.markdown("## ⚙️ Terminal Controls")
    terminal_view = st.radio(
        "Select Terminal",
        [
            "🇮🇳 NSE Live (NSE API: OI + IV + PCR)",
            "🥇 MCX Live (TV Session ID: 1s Chain)",
            "📊 All MCX Watchlist (1s Overview)",
        ],
        index=0,
    )
    strike_cnt = st.select_slider("Strikes Around ATM (±)", options=[3, 5, 7, 10, 12], value=5)
    auto_stream = st.toggle("Live Auto-Refresh", value=True)
    default_sec = 5 if "NSE Live" in terminal_view else 1
    refresh_sec = st.slider("Refresh Interval (sec)", 1, 15, default_sec)

    with st.expander("🔑 TradingView Session ID (MCX)", expanded=not bool(secret_tv_id)):
        tv_session_input = st.text_input(
            "TV sessionid cookie",
            value=secret_tv_id,
            type="password",
            help="Loaded automatically from TV_SESSION_ID in Streamlit Secrets, or paste here for real-time MCX ticks.",
        )

    if st.button("🔄 REFRESH NOW", width="stretch", type="primary"):
        st.cache_data.clear()
        st.rerun()

# --- VIEW 1: NSE Live (Direct NSE API + Automatic TV Fallback if Cloud IP Blocked) ---
if "NSE Live" in terminal_view:
    nse_sym = st.selectbox("Index", list(NSE_INDICES.keys()), index=0)
    init_data = fetch_nse_api_chain(nse_sym, "AUTO")

    if init_data["ok"]:
        nse_exp = st.selectbox("Option Expiry", init_data["expiries"] or ["AUTO"], index=0)

        @st.fragment(run_every=refresh_sec if auto_stream else None)
        def render_nse_api_terminal():
            now_str = datetime.datetime.now().strftime("%H:%M:%S")
            data = fetch_nse_api_chain(nse_sym, nse_exp)
            if not data["ok"]:
                st.warning(f"NSE API Sync Warning: {data['error']}")
                return

            spot = data["spot"]
            step = NSE_INDICES[nse_sym]["step"]
            atm = int(round(float(spot) / step) * step) if spot else 0
            pcr = round(data["tot_pe"] / data["tot_ce"], 2) if data["tot_ce"] > 0 else 0
            max_pain = calculate_max_pain(data["strikes_map"])

            st.markdown(
                f'<div class="terminal-banner">🇮🇳 {nse_sym} ({data["active_exp"]}) &nbsp;|&nbsp; DIRECT NSE API FEED &nbsp;|&nbsp; SYNC: {now_str}</div>',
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

            def style_nse_chain(row):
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
                df.style.apply(style_nse_chain, axis=1).format({
                    "CE OI": "{:,.0f}", "CE OI CHG": "{:+,.0f}", "CE VOL": "{:,.0f}",
                    "CE IV": "{:.2f}", "CE CHG": "{:+.2f}", "CE LTP": "{:,.2f}",
                    "STRIKE": "{:,.0f}",
                    "PE LTP": "{:,.2f}", "PE CHG": "{:+.2f}", "PE IV": "{:.2f}",
                    "PE VOL": "{:,.0f}", "PE OI CHG": "{:+,.0f}", "PE OI": "{:,.0f}",
                }, na_rep="-"),
                width="stretch",
                hide_index=True,
                height=470,
            )

        render_nse_api_terminal()

    else:
        # Automatic Cloud Fallback when NSE Akamai blocks non-Indian datacenter IP
        st.warning(f"NSE API blocked on this cloud server IP (`{init_data['error']}`). Switching to live TradingView 1s stream for {nse_sym}:")
        tv_store = get_tv_store(tv_session_input)
        cfg = NSE_INDICES[nse_sym]
        tv_exp = st.text_input("Expiry Code (YYMMDD)", value=cfg["tv_exp"], key=f"tv_fb_{nse_sym}")

        @st.fragment(run_every=1 if auto_stream else None)
        def render_nse_tv_fallback():
            now_str = datetime.datetime.now().strftime("%H:%M:%S")
            ensure_tv_subscriptions(tv_store, [cfg["tv_spot"], cfg["tv_fut"]])
            q_spot = tv_store["quotes"].get(cfg["tv_spot"], {})
            q_fut = tv_store["quotes"].get(cfg["tv_fut"], {})
            spot_lp = q_spot.get("lp", 0)
            fut_lp = q_fut.get("lp", 0)
            step = cfg["step"]
            ref = spot_lp or fut_lp
            atm = int(round(float(ref) / step) * step) if ref else 0

            target_strikes = [atm + (i * step) for i in range(-strike_cnt, strike_cnt + 1)] if atm else []
            ensure_tv_subscriptions(tv_store, [f"{cfg['tv_opt']}{tv_exp}{side}{s}" for s in target_strikes for side in ("C", "P")])

            st.markdown(
                f'<div class="terminal-banner">🇮🇳 {nse_sym} ({tv_exp}) &nbsp;|&nbsp; {tv_store["auth_status"]} &nbsp;|&nbsp; SYNC: {now_str}</div>',
                unsafe_allow_html=True,
            )
            m1, m2, m3 = st.columns(3)
            m1.metric("SPOT LTP", f"{spot_lp:,.2f}" if spot_lp else "Connecting...", f"{q_spot.get('ch', 0):+.2f}" if q_spot.get("ch") is not None else None)
            m2.metric("FUTURES LTP", f"{fut_lp:,.2f}" if fut_lp else "Connecting...", f"{q_fut.get('ch', 0):+.2f}" if q_fut.get("ch") is not None else None)
            m3.metric("ATM STRIKE", f"{atm:,}" if atm else "-")

            if target_strikes:
                rows = []
                for s in target_strikes:
                    ce = tv_store["quotes"].get(f"{cfg['tv_opt']}{tv_exp}C{s}", {})
                    pe = tv_store["quotes"].get(f"{cfg['tv_opt']}{tv_exp}P{s}", {})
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

        render_nse_tv_fallback()

# --- VIEW 2: MCX Live (Authenticated TradingView Session ID 1s Option Chain) ---
elif "MCX Live" in terminal_view:
    tv_store = get_tv_store(tv_session_input)
    c1, c2 = st.columns([1, 1])
    with c1:
        mcx_name = st.selectbox("MCX Commodity", list(MCX_COMMODITIES.keys()), index=0)
    with c2:
        default_code = MCX_COMMODITIES[mcx_name]["default_exp"]
        opt_code = st.text_input("Option Expiry Code (YYMMDD)", value=default_code, key=f"exp_{mcx_name}")

    @st.fragment(run_every=refresh_sec if auto_stream else None)
    def render_mcx_chain():
        now_str = datetime.datetime.now().strftime("%H:%M:%S")
        cfg = MCX_COMMODITIES[mcx_name]
        ensure_tv_subscriptions(tv_store, [cfg["fut"]])

        q_fut = tv_store["quotes"].get(cfg["fut"], {})
        fut_lp = q_fut.get("lp", 0)
        step = cfg["step"]
        atm = int(round(float(fut_lp) / step) * step) if fut_lp else 0

        target_strikes = [atm + (i * step) for i in range(-strike_cnt, strike_cnt + 1)] if atm else []
        opt_tickers = []
        for s in target_strikes:
            opt_tickers.append(f"{cfg['opt_prefix']}{opt_code}C{s}")
            opt_tickers.append(f"{cfg['opt_prefix']}{opt_code}P{s}")
        ensure_tv_subscriptions(tv_store, opt_tickers)

        st.markdown(
            f'<div class="terminal-banner">🥇 {mcx_name} ({opt_code}) &nbsp;|&nbsp; {tv_store["auth_status"]} &nbsp;|&nbsp; SYNC: {now_str}</div>',
            unsafe_allow_html=True,
        )

        m1, m2, m3, m4 = st.columns(4)
        m1.metric(
            "FUTURES LTP",
            f"{fut_lp:,.2f}" if fut_lp else "Connecting...",
            f"{q_fut.get('ch', 0):+.2f} ({q_fut.get('chp', 0):+.2f}%)" if q_fut.get("ch") is not None else None,
        )
        m2.metric("ATM STRIKE", f"{atm:,}" if atm else "-")
        m3.metric("DAY HIGH / LOW", f"{q_fut.get('high_price', 0):,.2f} / {q_fut.get('low_price', 0):,.2f}")
        m4.metric("FUT VOLUME", f"{q_fut.get('volume', 0):,.0f}")

        if target_strikes:
            rows = []
            for s in target_strikes:
                ce = tv_store["quotes"].get(f"{cfg['opt_prefix']}{opt_code}C{s}", {})
                pe = tv_store["quotes"].get(f"{cfg['opt_prefix']}{opt_code}P{s}", {})
                rows.append({
                    "CE HIGH": ce.get("high_price", 0.0),
                    "CE LOW": ce.get("low_price", 0.0),
                    "CE VOL": ce.get("volume", 0),
                    "CE CHG": ce.get("ch", 0.0),
                    "CE LTP": ce.get("lp", 0.0),
                    "STRIKE": s,
                    "PE LTP": pe.get("lp", 0.0),
                    "PE CHG": pe.get("ch", 0.0),
                    "PE VOL": pe.get("volume", 0),
                    "PE LOW": pe.get("low_price", 0.0),
                    "PE HIGH": pe.get("high_price", 0.0),
                })
            df = pd.DataFrame(rows)

            def style_mcx_chain(row):
                styles = [""] * len(row)
                if row["STRIKE"] == atm:
                    styles = ["background-color: #423618; color: #FDE68A; font-weight: bold"] * len(row)
                else:
                    styles[5] = "background-color: #1E293B; font-weight: bold; color: #38BDF8"
                for col_name in ("CE CHG", "PE CHG"):
                    idx = df.columns.get_loc(col_name)
                    val = row[col_name]
                    if isinstance(val, (int, float)):
                        if val > 0:
                            styles[idx] += "; color: #4ADE80; font-weight: 600"
                        elif val < 0:
                            styles[idx] += "; color: #F87171; font-weight: 600"
                return styles

            st.dataframe(
                df.style.apply(style_mcx_chain, axis=1).format({
                    "CE HIGH": "{:,.2f}", "CE LOW": "{:,.2f}", "CE VOL": "{:,.0f}",
                    "CE CHG": "{:+.2f}", "CE LTP": "{:,.2f}",
                    "STRIKE": "{:,.0f}",
                    "PE LTP": "{:,.2f}", "PE CHG": "{:+.2f}",
                    "PE VOL": "{:,.0f}", "PE LOW": "{:,.2f}", "PE HIGH": "{:,.2f}",
                }, na_rep="-"),
                width="stretch",
                hide_index=True,
                height=460,
            )

    render_mcx_chain()

# --- VIEW 3: All 6 MCX Commodities Live Watchlist ---
else:
    tv_store = get_tv_store(tv_session_input)

    @st.fragment(run_every=refresh_sec if auto_stream else None)
    def render_mcx_watchlist():
        now_str = datetime.datetime.now().strftime("%H:%M:%S")
        ensure_tv_subscriptions(tv_store, [cfg["fut"] for cfg in MCX_COMMODITIES.values()])

        st.markdown(
            f'<div class="terminal-banner">📊 ALL MCX COMMODITIES LIVE WATCHLIST &nbsp;|&nbsp; {tv_store["auth_status"]} &nbsp;|&nbsp; SYNC: {now_str}</div>',
            unsafe_allow_html=True,
        )

        watch_rows = []
        for label, cfg in MCX_COMMODITIES.items():
            q = tv_store["quotes"].get(cfg["fut"], {})
            lp = q.get("lp", 0.0)
            step = cfg["step"]
            atm = int(round(float(lp) / step) * step) if lp else 0
            watch_rows.append({
                "COMMODITY": label,
                "TICKER": cfg["fut"],
                "LTP": lp,
                "CHG": q.get("ch", 0.0),
                "CHG %": q.get("chp", 0.0),
                "ATM STRIKE": atm,
                "OPEN": q.get("open_price", 0.0),
                "HIGH": q.get("high_price", 0.0),
                "LOW": q.get("low_price", 0.0),
                "PREV CLOSE": q.get("prev_close_price", 0.0),
                "VOLUME": q.get("volume", 0),
            })

        wdf = pd.DataFrame(watch_rows)

        def style_watch(row):
            styles = [""] * len(row)
            for col_name in ("CHG", "CHG %"):
                idx = wdf.columns.get_loc(col_name)
                val = row[col_name]
                if isinstance(val, (int, float)):
                    if val > 0:
                        styles[idx] = "color: #4ADE80; font-weight: bold"
                    elif val < 0:
                        styles[idx] = "color: #F87171; font-weight: bold"
            return styles

        st.dataframe(
            wdf.style.apply(style_watch, axis=1).format({
                "LTP": "{:,.2f}", "CHG": "{:+.2f}", "CHG %": "{:+.2f}%",
                "ATM STRIKE": "{:,.0f}", "OPEN": "{:,.2f}", "HIGH": "{:,.2f}",
                "LOW": "{:,.2f}", "PREV CLOSE": "{:,.2f}", "VOLUME": "{:,.0f}",
            }, na_rep="-"),
            width="stretch",
            hide_index=True,
            height=300,
        )

    render_mcx_watchlist()
