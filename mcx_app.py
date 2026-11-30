import datetime
import hmac
import json
import random
import re
import string
import threading
import time
from zoneinfo import ZoneInfo
import pandas as pd
import requests
import streamlit as st
from websocket import WebSocketApp

IST = ZoneInfo("Asia/Kolkata")


def now_ist() -> datetime.datetime:
    return datetime.datetime.now(IST)


st.set_page_config(
    page_title="MCX Terminal | Live Commodities, Delta & Orderbook",
    page_icon="🥇",
    layout="wide",
    initial_sidebar_state="collapsed",
)

if "pending_widget_sync" in st.session_state:
    _pending = st.session_state.pop("pending_widget_sync", {})
    for _wk, _wv in _pending.items():
        st.session_state[_wk] = _wv


def check_password():
    secret_pwd = ""
    try:
        secret_pwd = st.secrets.get("APP_PASSWORD", "")
    except Exception:
        pass
    if not secret_pwd or st.session_state.get("authenticated"):
        return True

    st.markdown("## 🔒 Private MCX Terminal")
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
    section[data-testid="stSidebar"],
    button[kind="header"],
    div[data-testid="collapsedControl"] {
        display: none !important;
    }
    .stApp {
        background-color: #0E1726;
        color: #E2E8F0;
    }
    .block-container {
        padding-top: 2.5rem !important;
        padding-bottom: 3.0rem !important;
        padding-left: 1.4rem !important;
        padding-right: 1.4rem !important;
        max-width: 100% !important;
    }
    div[data-testid="stHorizontalBlock"] {
        align-items: center !important;
    }
    /* Remove + / - steppers from st.number_input */
    div[data-testid="stNumberInput"] button[aria-label="Increment value"],
    div[data-testid="stNumberInput"] button[aria-label="Decrement value"],
    div[data-testid="stNumberInput"] div[data-testid="stNumberInputStepDown"],
    div[data-testid="stNumberInput"] div[data-testid="stNumberInputStepUp"] {
        display: none !important;
    }
    div[data-testid="stNumberInput"] input {
        text-align: right;
    }
    .brand-title {
        font-size: 1.05rem;
        font-weight: 800;
        color: #F8FAFC;
        height: 40px;
        display: flex;
        align-items: center;
        white-space: nowrap;
    }
    div[class*="st-key-top_tab_"] button {
        background: transparent !important;
        border: none !important;
        border-bottom: 3px solid transparent !important;
        border-radius: 0px !important;
        color: #94A3B8 !important;
        font-weight: 600 !important;
        font-size: 0.92rem !important;
        height: 40px !important;
        min-height: 40px !important;
        white-space: nowrap !important;
        box-shadow: none !important;
    }
    div[data-testid="stColumn"]:has(.active-tab-marker) div[class*="st-key-top_tab_"] button {
        color: #F59E0B !important;
        border-bottom: 3px solid #F59E0B !important;
        font-weight: 700 !important;
    }
    .status-pill {
        background-color: #162238;
        border: 1px solid #2D4263;
        border-radius: 8px;
        height: 40px;
        padding: 0 10px;
        font-size: 0.82rem;
        color: #CBD5E1;
        display: flex;
        align-items: center;
        justify-content: center;
        white-space: nowrap;
    }
    .ctrl-micro-label {
        font-size: 0.80rem;
        font-weight: 500;
        color: #94A3B8;
        margin-bottom: 4px;
        line-height: 1.2;
    }
    .nav-divider {
        border-bottom: 1px solid #1E293B;
        margin-top: 8px;
        margin-bottom: 12px;
    }
    div[class*="st-key-btn_buy_"] button {
        background-color: #16A34A !important;
        border: 1px solid #22C55E !important;
        color: #FFFFFF !important;
        font-weight: 800 !important;
        font-size: 0.78rem !important;
        height: 30px !important;
        min-height: 30px !important;
        padding: 0 4px !important;
        border-radius: 5px !important;
    }
    div[class*="st-key-btn_sell_"] button {
        background-color: #DC2626 !important;
        border: 1px solid #EF4444 !important;
        color: #FFFFFF !important;
        font-weight: 800 !important;
        font-size: 0.78rem !important;
        height: 30px !important;
        min-height: 30px !important;
        padding: 0 4px !important;
        border-radius: 5px !important;
    }
    .ladder-strike-cell {
        background-color: #1B2A4A;
        border: 1px solid #2D4263;
        border-radius: 5px;
        height: 30px;
        display: flex;
        align-items: center;
        justify-content: center;
        font-weight: 800;
        font-size: 0.85rem;
        color: #38BDF8;
    }
    .ladder-strike-atm {
        background-color: #423618;
        border: 1px solid #F59E0B;
        border-radius: 5px;
        height: 30px;
        display: flex;
        align-items: center;
        justify-content: center;
        font-weight: 800;
        font-size: 0.85rem;
        color: #FDE68A;
    }
    .ladder-val-cell {
        background-color: #131D31;
        border-radius: 5px;
        height: 30px;
        display: flex;
        align-items: center;
        justify-content: flex-end;
        padding: 0 8px;
        font-size: 0.83rem;
        color: #E2E8F0;
        font-variant-numeric: tabular-nums;
    }
    .ladder-hdr {
        font-size: 0.74rem;
        font-weight: 700;
        color: #94A3B8;
        text-align: center;
        padding-bottom: 4px;
        border-bottom: 1px solid #1E293B;
        margin-bottom: 4px;
    }
    div[data-testid="stMetric"] {
        background-color: #152036;
        border: 1px solid #263859;
        border-radius: 8px;
        padding: 12px 16px;
        height: 100px !important;
        display: flex;
        flex-direction: column;
        justify-content: center;
    }
    .summary-card {
        border-radius: 7px;
        height: 54px;
        padding: 6px 12px;
        display: flex;
        flex-direction: column;
        justify-content: center;
        align-items: flex-end;
    }
    .summary-card-label { font-size: 0.68rem; font-weight: 600; opacity: 0.88; }
    .summary-card-val { font-size: 1.05rem; font-weight: 800; }
    .ce-total-box { background: linear-gradient(90deg, #065F46 0%, #10B981 100%); border: 1.5px solid #3B82F6; color: #FFFFFF; }
    .pe-total-box { background: linear-gradient(90deg, #991B1B 0%, #EF4444 100%); border: 1.5px solid #EF4444; color: #FFFFFF; }
    .net-diff-box { background-color: #152036; border: 1.5px solid #38BDF8; color: #F8FAFC; }
    .mtm-pos-box { background-color: #0B2E22; border: 1.5px solid #22C55E; color: #4ADE80; }
    .mtm-neg-box { background-color: #321218; border: 1.5px solid #EF4444; color: #F87171; }
    @media (max-width: 768px) {
        .block-container { padding-left: 0.65rem !important; padding-right: 0.65rem !important; }
        div[data-testid="stMetric"] { height: 82px !important; padding: 8px 10px; }
    }
    </style>
    """,
    unsafe_allow_html=True,
)

MCX_COMMODITIES = {
    "GOLD": {"root": "GOLD", "fut": "MCX:GOLD1!", "step": 1000, "lot": 100, "short_margin": 180000.0, "fallback": "MCX:GOLDG2027"},
    "GOLDM": {"root": "GOLDM", "fut": "MCX:GOLDM1!", "step": 500, "lot": 10, "short_margin": 20000.0, "fallback": "MCX:GOLDMF2027"},
    "SILVER": {"root": "SILVER", "fut": "MCX:SILVER1!", "step": 1000, "lot": 30, "short_margin": 195000.0, "fallback": "MCX:SILVERH2027"},
    "SILVERM": {"root": "SILVERM", "fut": "MCX:SILVERM1!", "step": 1000, "lot": 5, "short_margin": 35000.0, "fallback": "MCX:SILVERMG2027"},
    "CRUDEOIL": {"root": "CRUDEOIL", "fut": "MCX:CRUDEOIL1!", "step": 50, "lot": 100, "short_margin": 95000.0, "fallback": "MCX:CRUDEOILF2027"},
    "NATURALGAS": {"root": "NATURALGAS", "fut": "MCX:NATURALGAS1!", "step": 5, "lot": 1250, "short_margin": 85000.0, "fallback": "MCX:NATURALGASF2027"},
}


@st.cache_data(ttl=600)
def discover_mcx_prefixes(root_symbol: str, approx_price: float = 0.0):
    prefixes = {}
    strikes = []
    queries = [f"MCX:{root_symbol}", root_symbol]
    if approx_price > 0:
        hint = int(round(approx_price / 100) * 100) if approx_price > 1000 else int(round(approx_price))
        queries.append(f"{root_symbol} {hint}")
    pat = re.compile(rf"^({re.escape(root_symbol)}[A-Z0-9]+?)([CP])(\d+(?:\.\d+)?)$")
    for q in queries:
        for s_type in ("options", "undefined"):
            try:
                url = (
                    f"https://symbol-search.tradingview.com/symbol_search/v3/"
                    f"?text={requests.utils.quote(q)}&hl=0&exchange=MCX&lang=en&search_type={s_type}&domain=production"
                )
                resp = requests.get(url, headers={"Origin": "https://www.tradingview.com", "User-Agent": "Mozilla/5.0"}, timeout=7)
                data = resp.json()
                items = data.get("symbols", []) if isinstance(data, dict) else data
                for it in items:
                    sym = str(it.get("symbol", "")).replace("<em>", "").replace("</em>", "")
                    m = pat.match(sym)
                    if m:
                        pref = f"MCX:{m.group(1)}"
                        if "2025" not in pref:
                            prefixes[pref] = pref
                            strikes.append(float(m.group(3)))
            except Exception:
                pass
    inferred_step = None
    uniq = sorted(set(strikes))
    if len(uniq) >= 2:
        diffs = [round(uniq[i + 1] - uniq[i], 2) for i in range(len(uniq) - 1) if (uniq[i + 1] - uniq[i]) > 0]
        if diffs:
            inferred_step = int(min(diffs)) if min(diffs).is_integer() else min(diffs)
    return prefixes, inferred_step


def resolve_tv_token(session_id: str) -> str:
    if not session_id:
        return "unauthorized_user_token"
    try:
        resp = requests.get(
            "https://www.tradingview.com/disclaimer/",
            cookies={"sessionid": session_id.strip()},
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=8,
        )
        m = re.search(r'"auth_token"\s*:\s*"([^"]+)"', resp.text)
        if m:
            return m.group(1)
    except Exception:
        pass
    return "unauthorized_user_token"


@st.cache_resource
def get_mcx_ws_store(session_id: str = ""):
    token = resolve_tv_token(session_id)
    store = {
        "quotes": {},
        "desired": {cfg["fut"] for cfg in MCX_COMMODITIES.values()},
        "subscribed": set(),
        "ws": None,
        "session": "",
        "connected": False,
        "last_tick_ts": 0.0,
        "auth_status": "Connected" if token != "unauthorized_user_token" else "Guest Stream",
    }

    def gen_sess():
        return "qs_" + "".join(random.choices(string.ascii_lowercase + string.digits, k=12))

    def send_cmd(ws, fn, args):
        payload = json.dumps({"m": fn, "p": args}, separators=(",", ":"))
        ws.send(f"~m~{len(payload)}~m~{payload}")

    def loop():
        while True:
            try:
                sess = gen_sess()
                store["session"] = sess
                store["subscribed"] = set()
                store["connected"] = False

                def on_open(ws):
                    store["ws"] = ws
                    store["connected"] = True
                    store["last_tick_ts"] = time.time()
                    send_cmd(ws, "set_auth_token", [token])
                    send_cmd(ws, "quote_create_session", [sess])
                    send_cmd(ws, "quote_set_fields", [sess, "lp", "ch", "chp", "volume", "open_price", "high_price", "low_price", "prev_close_price"])
                    syms = list(store["desired"])
                    if syms:
                        send_cmd(ws, "quote_add_symbols", [sess] + syms)
                        store["subscribed"].update(syms)

                def on_message(ws, msg):
                    store["last_tick_ts"] = time.time()
                    if "~h~" in msg:
                        ws.send(msg)
                        return
                    for part in re.split(r"~m~\d+~m~", msg):
                        if not part:
                            continue
                        try:
                            obj = json.loads(part)
                            if obj.get("m") == "qsd":
                                p = obj.get("p", [])
                                if len(p) >= 2 and isinstance(p[1], dict):
                                    sym = p[1].get("n")
                                    status = p[1].get("s")
                                    vals = p[1].get("v", {})
                                    if sym and status != "error":
                                        store["quotes"].setdefault(sym, {}).update(vals)
                        except Exception:
                            pass

                def on_error(ws, err):
                    store["connected"] = False

                def on_close(ws, *args):
                    store["connected"] = False
                    store["ws"] = None

                ws_app = WebSocketApp(
                    "wss://data.tradingview.com/socket.io/websocket",
                    header={"Origin": "https://www.tradingview.com", "User-Agent": "Mozilla/5.0"},
                    on_open=on_open,
                    on_message=on_message,
                    on_error=on_error,
                    on_close=on_close,
                )
                ws_app.run_forever(ping_interval=15, ping_timeout=8)
            except Exception:
                pass
            time.sleep(1.5)

    threading.Thread(target=loop, daemon=True).start()
    return store


def sync_mcx_tickers(store, tickers):
    valid = [t for t in tickers if t]
    if not valid:
        return
    store["desired"].update(valid)
    ws = store.get("ws")
    sess = store.get("session")
    if ws and store.get("connected") and store.get("last_tick_ts", 0) > 0:
        if (time.time() - store["last_tick_ts"]) > 25:
            try:
                ws.close()
            except Exception:
                pass
            store["connected"] = False
            store["subscribed"].clear()
            return
    if not ws or not sess or not store.get("connected"):
        return
    missing = [t for t in valid if t not in store["subscribed"]]
    if missing:
        try:
            for i in range(0, len(missing), 30):
                chunk = missing[i : i + 30]
                payload = json.dumps({"m": "quote_add_symbols", "p": [sess] + chunk}, separators=(",", ":"))
                ws.send(f"~m~{len(payload)}~m~{payload}")
                store["subscribed"].update(chunk)
        except Exception:
            store["subscribed"].clear()


def queue_widget_sync(state_key: str, df: pd.DataFrame):
    pending = st.session_state.setdefault("pending_widget_sync", {})
    for _, r in df.iterrows():
        if pd.notna(r["STRIKE"]):
            s_i = int(round(float(r["STRIKE"])))
            pending[f"mcx_ceq_{state_key}_{s_i}"] = int(r["CE Qty"] or 0)
            pending[f"mcx_cee_{state_key}_{s_i}"] = float(r["CE Entry"] or 0.0)
            pending[f"mcx_peq_{state_key}_{s_i}"] = int(r["PE Qty"] or 0)
            pending[f"mcx_pee_{state_key}_{s_i}"] = float(r["PE Entry"] or 0.0)


def classify_transition(prev_q: int, new_q: int):
    diff = int(new_q) - int(prev_q)
    if diff == 0:
        return None, 0, ""
    side = "BUY" if diff > 0 else "SELL"
    lots = abs(diff)
    if prev_q == 0:
        tag = "NEW ENTRY"
    elif new_q == 0:
        tag = "FULL EXIT"
    elif (prev_q > 0 and new_q < 0) or (prev_q < 0 and new_q > 0):
        tag = "FLIP"
    elif abs(new_q) > abs(prev_q):
        tag = "SCALE-IN"
    else:
        tag = "PARTIAL EXIT"
    return side, lots, tag


def calc_realized_pnl(prev_q: int, prev_e: float, new_q: int, exec_px: float, lot_sz: int) -> float:
    if prev_q == 0 or prev_e <= 0 or exec_px <= 0:
        return 0.0
    if (prev_q > 0 and new_q < 0) or (prev_q < 0 and new_q > 0):
        closed_lots = abs(prev_q)
    elif abs(new_q) < abs(prev_q):
        closed_lots = abs(prev_q) - abs(new_q)
    else:
        return 0.0
    if prev_q > 0:
        return round((exec_px - prev_e) * closed_lots * lot_sz, 2)
    return round((prev_e - exec_px) * closed_lots * lot_sz, 2)


def calc_avg_entry(prev_q: int, prev_e: float, new_q: int, edited_e: float, exec_px: float) -> float:
    ref_px = exec_px if exec_px > 0 else (edited_e if edited_e > 0 else prev_e)
    if new_q == 0:
        return 0.0
    if abs(edited_e - prev_e) > 1e-6 and edited_e > 0:
        return round(edited_e, 2)
    if prev_q == 0 or ((prev_q > 0 and new_q < 0) or (prev_q < 0 and new_q > 0)):
        return round(ref_px, 2)
    if new_q == prev_q:
        return round(prev_e if prev_e > 0 else ref_px, 2)
    old_abs, new_abs = abs(prev_q), abs(new_q)
    base_e = prev_e if prev_e > 0 else ref_px
    if new_abs > old_abs:
        return round(((old_abs * base_e) + ((new_abs - old_abs) * ref_px)) / new_abs, 2)
    return round(((old_abs * base_e) - ((old_abs - new_abs) * ref_px)) / new_abs, 2)


def log_mcx_order(symbol, contract, strike, opt_type, action, order_type, lots, lot_sz, price, tag, realized=0.0):
    if lots <= 0:
        return
    st.session_state["mcx_orderbook"].insert(0, {
        "Order ID": f"MCX-{len(st.session_state['mcx_orderbook']) + 1001}",
        "Time": now_ist().strftime("%H:%M:%S"),
        "Symbol": symbol,
        "Contract": contract,
        "Strike": int(strike),
        "Type": opt_type,
        "Action": action,
        "Order Type": order_type,
        "Lots": int(lots),
        "Lot Size": int(lot_sz),
        "Total Qty": int(lots) * int(lot_sz),
        "Price": round(float(price), 2),
        "Value (₹)": round(float(price) * int(lots) * int(lot_sz), 2),
        "Realized P&L": 0.0 if pd.isna(realized) else round(float(realized), 2),
        "Tag": tag,
        "Status": "EXECUTED",
    })
    st.session_state["mcx_last_sym"] = symbol
    st.session_state["mcx_last_contract"] = contract


def apply_mcx_leg_order(state_key: str, strike: int, opt_type: str, new_qty: int, new_entry: float, exec_px: float):
    if state_key not in st.session_state:
        return
    df_t = st.session_state[state_key].copy()
    q_col = "CE Qty" if opt_type == "CE" else "PE Qty"
    e_col = "CE Entry" if opt_type == "CE" else "PE Entry"
    l_col = "CE LTP" if opt_type == "CE" else "PE LTP"
    for idx, r in df_t.iterrows():
        if pd.notna(r["STRIKE"]) and int(round(float(r["STRIKE"]))) == int(strike):
            df_t.at[idx, q_col] = int(new_qty)
            df_t.at[idx, e_col] = float(new_entry)
            if exec_px > 0:
                df_t.at[idx, l_col] = float(exec_px)
            break
    st.session_state[state_key] = df_t
    pending = st.session_state.setdefault("pending_widget_sync", {})
    if opt_type == "CE":
        pending[f"mcx_ceq_{state_key}_{int(strike)}"] = int(new_qty)
        pending[f"mcx_cee_{state_key}_{int(strike)}"] = float(new_entry)
    else:
        pending[f"mcx_peq_{state_key}_{int(strike)}"] = int(new_qty)
        pending[f"mcx_pee_{state_key}_{int(strike)}"] = float(new_entry)
    st.session_state["mcx_skip_reconcile"] = True


st.session_state.setdefault("mcx_tab", "MCX Live")
st.session_state.setdefault("mcx_orderbook", [])
st.session_state.setdefault("mcx_capital", 1000000.0)
st.session_state.setdefault("mcx_ticket", None)
st.session_state.setdefault("mcx_skip_reconcile", False)

secret_tv = ""
try:
    secret_tv = st.secrets.get("TV_SESSION_ID", "")
except Exception:
    pass
st.session_state.setdefault("mcx_tv_session", secret_tv)
ws_store = get_mcx_ws_store(st.session_state["mcx_tv_session"])


def close_mcx_ticket():
    st.session_state["mcx_ticket"] = None


@st.dialog("MCX Place Order", width="small", on_dismiss=close_mcx_ticket)
def show_mcx_ticket():
    tkt = st.session_state.get("mcx_ticket")
    if not tkt:
        return
    tid = tkt["id"]
    sym, ctr, strike, opt_t = tkt["symbol"], tkt["contract"], int(tkt["strike"]), tkt["opt_type"]
    ltp, lot_sz, s_key = float(tkt["ltp"]), int(tkt["lot_size"]), tkt["state_key"]
    cur_q, cur_e = int(tkt["cur_qty"]), float(tkt["cur_entry"])

    st.markdown(f"### {sym} {strike:,} {opt_t} · `{ctr}`")

    if cur_q != 0:
        sq_side = "SELL" if cur_q > 0 else "BUY"
        sq_lots = abs(cur_q)
        if st.button(f"🛑 EXIT ALL — Auto {sq_side} +{sq_lots} Lots @ Market", key=f"mcx_exit_all_{tid}", width="stretch"):
            sq_px = ltp if ltp > 0 else cur_e
            realized = calc_realized_pnl(cur_q, cur_e, 0, sq_px, lot_sz)
            apply_mcx_leg_order(s_key, strike, opt_t, 0, 0.0, sq_px)
            log_mcx_order(sym, ctr, strike, opt_t, sq_side, "EXIT ALL (MKT)", sq_lots, lot_sz, sq_px, "FULL EXIT", realized)
            st.session_state["mcx_ticket"] = None
            st.rerun(scope="app")
        st.markdown("---")

    side = st.radio("Side", ["SELL", "BUY"], index=0 if tkt["side"] == "SELL" else 1, horizontal=True, key=f"mcx_tkt_side_{tid}")
    otype = st.radio("Order Type", ["Market", "Limit", "Stop"], horizontal=True, key=f"mcx_tkt_otype_{tid}")
    c1, c2 = st.columns(2)
    with c1:
        lots = st.number_input("Lots", min_value=1, value=1, step=1, key=f"mcx_tkt_lots_{tid}")
    with c2:
        if otype == "Market":
            px = st.number_input("Market LTP", value=max(ltp, 0.05), disabled=True, format="%.2f", key=f"mcx_tkt_mpx_{tid}")
        else:
            px = st.number_input(f"{otype} Price", min_value=0.05, value=max(ltp, 0.05), step=0.50, format="%.2f", key=f"mcx_tkt_lpx_{tid}")

    new_q = cur_q + (int(lots) if side == "BUY" else -int(lots))
    _, _, tag = classify_transition(cur_q, new_q)
    new_avg = calc_avg_entry(cur_q, cur_e, new_q, cur_e, float(px))
    realized = calc_realized_pnl(cur_q, cur_e, new_q, float(px), lot_sz)
    st.caption(f"Trade Value: **₹{float(px) * int(lots) * lot_sz:,.2f}** • Position: **{cur_q:+d} → {new_q:+d}** ({tag}) • Avg: **₹{new_avg:,.2f}**")

    if st.button(f"{side} {lots} {sym} {strike:,} {opt_t} {otype.upper()}", type="primary", width="stretch", key=f"mcx_tkt_sub_{tid}"):
        apply_mcx_leg_order(s_key, strike, opt_t, new_q, new_avg, float(px))
        log_mcx_order(sym, ctr, strike, opt_t, side, otype.upper(), int(lots), lot_sz, float(px), tag or "ORDER", realized)
        st.session_state["mcx_ticket"] = None
        st.rerun(scope="app")


# Top Nav
nav_cols = st.columns([1.5, 0.9, 1.1, 1.3, 3.0, 1.1, 1.0], vertical_alignment="center")
with nav_cols[0]:
    st.markdown('<div class="brand-title">🥇 MCX TERMINAL</div>', unsafe_allow_html=True)
for idx, t_name in enumerate(["MCX Live", "Delta Calculation", "Orderbook"]):
    with nav_cols[idx + 1]:
        if st.session_state["mcx_tab"] == t_name:
            st.markdown('<div class="active-tab-marker"></div>', unsafe_allow_html=True)
        lbl = f"Orderbook ({len(st.session_state['mcx_orderbook'])})" if (t_name == "Orderbook" and st.session_state["mcx_orderbook"]) else t_name
        if st.button(lbl, key=f"top_tab_mcx_{t_name}", width="stretch"):
            st.session_state["mcx_tab"] = t_name
            st.session_state["mcx_ticket"] = None
            st.rerun()
with nav_cols[5]:
    with st.popover("🔑 TV Session", width="stretch"):
        new_sid = st.text_input("sessionid", value=st.session_state["mcx_tv_session"], type="password")
        if st.button("Apply", type="primary", width="stretch"):
            st.session_state["mcx_tv_session"] = new_sid
            st.cache_resource.clear()
            st.rerun()
        if st.button("🔌 Reconnect Socket", width="stretch"):
            if ws_store.get("ws"):
                try:
                    ws_store["ws"].close()
                except Exception:
                    pass
            ws_store["connected"] = False
            ws_store["subscribed"].clear()
            st.rerun()
with nav_cols[6]:
    if st.button("🔄 REFRESH", key="mcx_hdr_ref", width="stretch"):
        st.cache_data.clear()
        st.rerun()

st.markdown('<div class="nav-divider"></div>', unsafe_allow_html=True)

active_tab = st.session_state["mcx_tab"]
modal_open = st.session_state.get("mcx_ticket") is not None

c1, c2, c3, c4, c5 = st.columns([1.0, 1.0, 0.9, 1.2, 2.9], vertical_alignment="bottom")
with c1:
    strike_cnt = st.selectbox("Strikes (±)", [3, 5, 7, 10], index=1)
with c2:
    st.markdown('<div class="ctrl-micro-label">Stream</div>', unsafe_allow_html=True)
    auto_stream = st.toggle("Auto-Refresh", value=True)
with c3:
    refresh_sec = st.selectbox("Interval (s)", [1, 2, 5, 10], index=0)
with c4:
    st.markdown('<div class="ctrl-micro-label">IST Clock</div>', unsafe_allow_html=True)
    dot = "🟢" if ws_store["connected"] else "🟡"
    st.markdown(f'<div class="status-pill">{dot} {now_ist().strftime("%H:%M:%S")} IST</div>', unsafe_allow_html=True)

if active_tab == "MCX Live":
    with c5:
        m1, m2, m3 = st.columns([1.0, 1.2, 0.7], vertical_alignment="bottom")
        with m1:
            mcx_sym = st.selectbox("Commodity", list(MCX_COMMODITIES.keys()), index=0)
        cfg = MCX_COMMODITIES[mcx_sym]
        sync_mcx_tickers(ws_store, [cfg["fut"]])
        q_hint = ws_store["quotes"].get(cfg["fut"], {}).get("lp") or 0.0
        prefs, inf_step = discover_mcx_prefixes(cfg["root"], float(q_hint))
        pref_list = list(prefs.keys()) if prefs else [cfg["fallback"]]
        with m2:
            ctr_prefix = st.selectbox("Contract", pref_list, index=0, key=f"mcx_ctr_{mcx_sym}")
        with m3:
            step_val = st.number_input("Step", min_value=1, value=int(inf_step or cfg["step"]), step=50, key=f"mcx_step_{mcx_sym}")

    @st.fragment(run_every=refresh_sec if auto_stream else None)
    def render_mcx_live_view():
        sync_mcx_tickers(ws_store, [cfg["fut"]])
        qf = ws_store["quotes"].get(cfg["fut"], {})
        fut_lp = float(qf.get("lp") or qf.get("prev_close_price") or 0.0)
        atm = int(round(fut_lp / step_val) * step_val) if fut_lp > 0 else 0
        strikes = [atm + i * step_val for i in range(-strike_cnt, strike_cnt + 1)] if atm else []
        if strikes:
            sync_mcx_tickers(ws_store, [f"{ctr_prefix}{side}{s}" for s in strikes for side in ("C", "P")])

        k1, k2, k3, k4 = st.columns(4)
        k1.metric("FUTURES LTP", f"{fut_lp:,.2f}" if fut_lp else "Waiting...", f"{now_ist().strftime('%H:%M:%S')} IST")
        k2.metric("ATM STRIKE", f"{atm:,}" if atm else "-")
        k3.metric("HIGH / LOW", f"{qf.get('high_price', 0.0):,.2f} / {qf.get('low_price', 0.0):,.2f}")
        k4.metric("VOLUME", f"{qf.get('volume', 0):,.0f}")

        if strikes:
            rows = []
            for s in strikes:
                ce = ws_store["quotes"].get(f"{ctr_prefix}C{s}", {})
                pe = ws_store["quotes"].get(f"{ctr_prefix}P{s}", {})
                rows.append({
                    "CE VOL": ce.get("volume", 0),
                    "CE CHG": ce.get("ch", 0.0),
                    "CE LTP": ce.get("lp") or ce.get("prev_close_price") or 0.0,
                    "STRIKE": s,
                    "PE LTP": pe.get("lp") or pe.get("prev_close_price") or 0.0,
                    "PE CHG": pe.get("ch", 0.0),
                    "PE VOL": pe.get("volume", 0),
                })
            st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True, height=490)

    render_mcx_live_view()

elif active_tab == "Delta Calculation":
    mcx_keys = list(MCX_COMMODITIES.keys())
    pref_sym = st.session_state.get("mcx_last_sym") if st.session_state.get("mcx_last_sym") in mcx_keys else "GOLDM"
    if "mcx_delta_sym" not in st.session_state:
        st.session_state["mcx_delta_sym"] = pref_sym

    with c5:
        d1, d2, d3 = st.columns([1.0, 1.3, 0.7], vertical_alignment="bottom")
        with d1:
            delta_sym = st.selectbox("Commodity", mcx_keys, key="mcx_delta_sym")
        cfg = MCX_COMMODITIES[delta_sym]
        sync_mcx_tickers(ws_store, [cfg["fut"]])
        q_hint = ws_store["quotes"].get(cfg["fut"], {}).get("lp") or 0.0
        prefs, inf_step = discover_mcx_prefixes(cfg["root"], float(q_hint))
        pref_list = list(prefs.keys()) if prefs else [cfg["fallback"]]
        last_ctr = st.session_state.get("mcx_last_contract")
        ctr_key = f"mcx_delta_ctr_{delta_sym}"
        if ctr_key not in st.session_state and last_ctr in pref_list:
            st.session_state[ctr_key] = last_ctr
        with d2:
            delta_ctr = st.selectbox("Contract", pref_list, key=ctr_key)
        with d3:
            lot_sz = st.number_input("Lot Size", min_value=1, value=cfg["lot"], step=1, key=f"mcx_lot_{delta_sym}")

    step_val = int(inf_step or cfg["step"])
    state_key = f"mcx_delta_df_{delta_sym}_{delta_ctr}"

    def get_mcx_ltp_map(s_list):
        sync_mcx_tickers(ws_store, [cfg["fut"]])
        qf = ws_store["quotes"].get(cfg["fut"], {})
        ref_px = float(qf.get("lp") or qf.get("prev_close_price") or 125500.0)
        atm_v = int(round(ref_px / step_val) * step_val)
        if s_list:
            sync_mcx_tickers(ws_store, [f"{delta_ctr}{side}{int(round(float(s)))}" for s in s_list for side in ("C", "P")])
        out = {}
        for s in s_list:
            s_i = int(round(float(s)))
            qc = ws_store["quotes"].get(f"{delta_ctr}C{s_i}", {})
            qp = ws_store["quotes"].get(f"{delta_ctr}P{s_i}", {})
            out[s_i] = (
                float(qc.get("lp") or qc.get("prev_close_price") or 0.0),
                float(qp.get("lp") or qp.get("prev_close_price") or 0.0),
            )
        return ref_px, atm_v, out

    tb1, tb2 = st.columns([1.0, 1.0])
    with tb1:
        if st.button("🧹 Clear Qty", width="stretch"):
            df_c = st.session_state[state_key].copy()
            df_c["CE Qty"], df_c["CE Entry"], df_c["PE Qty"], df_c["PE Entry"] = 0, 0.0, 0, 0.0
            st.session_state[state_key] = df_c
            queue_widget_sync(state_key, df_c)
            st.session_state["mcx_skip_reconcile"] = True
            st.rerun()
    with tb2:
        reset_ladder = st.button("🔄 Reset Around ATM", width="stretch")

    if state_key not in st.session_state or reset_ladder:
        _, atm_b, _ = get_mcx_ltp_map([])
        strikes = [atm_b + i * step_val for i in range(-strike_cnt, strike_cnt + 1)]
        _, _, lmap = get_mcx_ltp_map(strikes)
        init_df = pd.DataFrame([
            {"CE Qty": 0, "CE Entry": 0.0, "CE LTP": lmap.get(s, (0.0, 0.0))[0], "STRIKE": s, "PE LTP": lmap.get(s, (0.0, 0.0))[1], "PE Entry": 0.0, "PE Qty": 0}
            for s in strikes
        ])
        st.session_state[state_key] = init_df
        queue_widget_sync(state_key, init_df)
        st.session_state["mcx_skip_reconcile"] = True

    if modal_open:
        show_mcx_ticket()

    @st.fragment(run_every=refresh_sec if (auto_stream and not modal_open) else None)
    def render_mcx_delta_ladder():
        df_prev = st.session_state[state_key].copy()
        ref_px, atm_v, lmap = get_mcx_ltp_map(df_prev["STRIKE"].tolist())
        if not st.session_state.get("mcx_ticket"):
            for idx, r in df_prev.iterrows():
                s_i = int(round(float(r["STRIKE"])))
                if s_i in lmap:
                    if lmap[s_i][0] > 0:
                        df_prev.at[idx, "CE LTP"] = lmap[s_i][0]
                    if lmap[s_i][1] > 0:
                        df_prev.at[idx, "PE LTP"] = lmap[s_i][1]
            st.session_state[state_key] = df_prev

        st.caption(f"Fut LTP: **{ref_px:,.2f}** • ATM: **{atm_v:,}** • Sync: **{now_ist().strftime('%H:%M:%S')} IST**")
        hdrs = ["CE B", "CE S", "CE Qty", "CE Entry", "CE LTP", "STRIKE", "PE LTP", "PE Entry", "PE Qty", "PE B", "PE S"]
        hcols = st.columns([0.42, 0.42, 0.85, 0.85, 0.80, 0.90, 0.80, 0.85, 0.85, 0.42, 0.42])
        for hc, ht in zip(hcols, hdrs):
            hc.markdown(f'<div class="ladder-hdr">{ht}</div>', unsafe_allow_html=True)

        skip_rec = st.session_state.pop("mcx_skip_reconcile", False)
        rec_df = df_prev.copy()
        changed = False

        for idx, r in df_prev.iterrows():
            s_i = int(round(float(r["STRIKE"])))
            ceq, cee, cel = int(r["CE Qty"] or 0), float(r["CE Entry"] or 0.0), float(r["CE LTP"] or 0.0)
            pel, pee, peq = float(r["PE LTP"] or 0.0), float(r["PE Entry"] or 0.0), int(r["PE Qty"] or 0)
            rc = st.columns([0.42, 0.42, 0.85, 0.85, 0.80, 0.90, 0.80, 0.85, 0.85, 0.42, 0.42])

            with rc[0]:
                if st.button("B", key=f"btn_buy_mce_{state_key}_{s_i}", width="stretch"):
                    st.session_state["mcx_ticket"] = {"id": f"mb_{s_i}_{int(time.time()*1000)}", "symbol": delta_sym, "contract": delta_ctr, "strike": s_i, "opt_type": "CE", "side": "BUY", "ltp": cel, "lot_size": int(lot_sz), "state_key": state_key, "cur_qty": ceq, "cur_entry": cee}
                    st.rerun(scope="app")
            with rc[1]:
                if st.button("S", key=f"btn_sell_mce_{state_key}_{s_i}", width="stretch"):
                    st.session_state["mcx_ticket"] = {"id": f"ms_{s_i}_{int(time.time()*1000)}", "symbol": delta_sym, "contract": delta_ctr, "strike": s_i, "opt_type": "CE", "side": "SELL", "ltp": cel, "lot_size": int(lot_sz), "state_key": state_key, "cur_qty": ceq, "cur_entry": cee}
                    st.rerun(scope="app")
            with rc[2]:
                nceq = st.number_input("CE Qty", step=1, format="%d", label_visibility="collapsed", key=f"mcx_ceq_{state_key}_{s_i}")
            with rc[3]:
                ncee = st.number_input("CE Entry", step=0.50, format="%.2f", label_visibility="collapsed", key=f"mcx_cee_{state_key}_{s_i}")
            with rc[4]:
                st.markdown(f'<div class="ladder-val-cell">{cel:,.2f}</div>', unsafe_allow_html=True)
            with rc[5]:
                cls = "ladder-strike-atm" if s_i == atm_v else "ladder-strike-cell"
                st.markdown(f'<div class="{cls}">{s_i:,}</div>', unsafe_allow_html=True)
            with rc[6]:
                st.markdown(f'<div class="ladder-val-cell">{pel:,.2f}</div>', unsafe_allow_html=True)
            with rc[7]:
                npee = st.number_input("PE Entry", step=0.50, format="%.2f", label_visibility="collapsed", key=f"mcx_pee_{state_key}_{s_i}")
            with rc[8]:
                npeq = st.number_input("PE Qty", step=1, format="%d", label_visibility="collapsed", key=f"mcx_peq_{state_key}_{s_i}")
            with rc[9]:
                if st.button("B", key=f"btn_buy_mpe_{state_key}_{s_i}", width="stretch"):
                    st.session_state["mcx_ticket"] = {"id": f"mpb_{s_i}_{int(time.time()*1000)}", "symbol": delta_sym, "contract": delta_ctr, "strike": s_i, "opt_type": "PE", "side": "BUY", "ltp": pel, "lot_size": int(lot_sz), "state_key": state_key, "cur_qty": peq, "cur_entry": pee}
                    st.rerun(scope="app")
            with rc[10]:
                if st.button("S", key=f"btn_sell_mpe_{state_key}_{s_i}", width="stretch"):
                    st.session_state["mcx_ticket"] = {"id": f"mps_{s_i}_{int(time.time()*1000)}", "symbol": delta_sym, "contract": delta_ctr, "strike": s_i, "opt_type": "PE", "side": "SELL", "ltp": pel, "lot_size": int(lot_sz), "state_key": state_key, "cur_qty": peq, "cur_entry": pee}
                    st.rerun(scope="app")

            if not st.session_state.get("mcx_ticket") and not skip_rec:
                if int(nceq) != ceq or abs(float(ncee) - cee) > 1e-6:
                    u_e = calc_avg_entry(ceq, cee, int(nceq), float(ncee), cel)
                    rec_df.at[idx, "CE Qty"], rec_df.at[idx, "CE Entry"] = int(nceq), u_e
                    st.session_state.setdefault("pending_widget_sync", {})[f"mcx_cee_{state_key}_{s_i}"] = float(u_e)
                    if int(nceq) != ceq:
                        act, dl, tg = classify_transition(ceq, int(nceq))
                        log_mcx_order(delta_sym, delta_ctr, s_i, "CE", act, "DIRECT", dl, int(lot_sz), cel, tg, calc_realized_pnl(ceq, cee, int(nceq), cel, int(lot_sz)))
                    changed = True
                if int(npeq) != peq or abs(float(npee) - pee) > 1e-6:
                    u_e = calc_avg_entry(peq, pee, int(npeq), float(npee), pel)
                    rec_df.at[idx, "PE Qty"], rec_df.at[idx, "PE Entry"] = int(npeq), u_e
                    st.session_state.setdefault("pending_widget_sync", {})[f"mcx_pee_{state_key}_{s_i}"] = float(u_e)
                    if int(npeq) != peq:
                        act, dl, tg = classify_transition(peq, int(npeq))
                        log_mcx_order(delta_sym, delta_ctr, s_i, "PE", act, "DIRECT", dl, int(lot_sz), pel, tg, calc_realized_pnl(peq, pee, int(npeq), pel, int(lot_sz)))
                    changed = True

        if changed:
            st.session_state[state_key] = rec_df.copy()
            st.rerun(scope="app")

        rec_df["CE MTM"] = (rec_df["CE LTP"] - rec_df["CE Entry"]) * rec_df["CE Qty"] * float(lot_sz)
        rec_df["PE MTM"] = (rec_df["PE LTP"] - rec_df["PE Entry"]) * rec_df["PE Qty"] * float(lot_sz)
        rec_df["CE Val"] = rec_df["CE LTP"] * rec_df["CE Qty"].abs() * float(lot_sz)
        rec_df["PE Val"] = rec_df["PE LTP"] * rec_df["PE Qty"].abs() * float(lot_sz)
        pos_df = rec_df[(rec_df["CE Qty"] != 0) | (rec_df["PE Qty"] != 0)]

        st.markdown(f"#### 📌 Active MCX Positions ({len(pos_df)})")
        if not pos_df.empty:
            st.dataframe(pos_df[["CE MTM", "CE Val", "CE Qty", "CE Entry", "CE LTP", "STRIKE", "PE LTP", "PE Entry", "PE Qty", "PE Val", "PE MTM"]], width="stretch", hide_index=True)

        ce_s, pe_s = float(pos_df["CE Val"].sum()), float(pos_df["PE Val"].sum())
        tot_m = float(pos_df["CE MTM"].sum() + pos_df["PE MTM"].sum())
        s1, s2, s3, s4 = st.columns(4)
        s1.markdown(f'<div class="summary-card ce-total-box"><div class="summary-card-label">CE TOTAL</div><div class="summary-card-val">{ce_s:,.2f}</div></div>', unsafe_allow_html=True)
        s2.markdown(f'<div class="summary-card pe-total-box"><div class="summary-card-label">PE TOTAL</div><div class="summary-card-val">{pe_s:,.2f}</div></div>', unsafe_allow_html=True)
        s3.markdown(f'<div class="summary-card net-diff-box"><div class="summary-card-label">NET DIFF</div><div class="summary-card-val">{ce_s - pe_s:+,.2f}</div></div>', unsafe_allow_html=True)
        s4.markdown(f'<div class="summary-card {"mtm-pos-box" if tot_m >= 0 else "mtm-neg-box"}"><div class="summary-card-label">OPEN MTM</div><div class="summary-card-val">₹{tot_m:+,.2f}</div></div>', unsafe_allow_html=True)

    render_mcx_delta_ladder()

else:
    ob_df = pd.DataFrame(st.session_state["mcx_orderbook"])
    open_rows = []
    open_mtm_sum = 0.0
    for k, val in st.session_state.items():
        if k.startswith("mcx_delta_df_") and isinstance(val, pd.DataFrame):
            rest = k.replace("mcx_delta_df_", "", 1)
            sym = rest.split("_", 1)[0]
            ctr = rest.split("_", 1)[1] if "_" in rest else ""
            lot_s = int(st.session_state.get(f"mcx_lot_{sym}", MCX_COMMODITIES.get(sym, {}).get("lot", 10)))
            for _, r in val.iterrows():
                s_i = int(round(float(r["STRIKE"])))
                for ot, qc, ec, lc in (("CE", "CE Qty", "CE Entry", "CE LTP"), ("PE", "PE Qty", "PE Entry", "PE LTP")):
                    nq = int(r.get(qc) or 0)
                    if nq != 0:
                        ae, ll = float(r.get(ec) or 0.0), float(r.get(lc) or 0.0)
                        mtm = round((ll - ae) * nq * lot_s, 2)
                        open_mtm_sum += mtm
                        open_rows.append({"Symbol": sym, "Contract": ctr, "Strike": s_i, "Type": ot, "Side": "BUY" if nq > 0 else "SELL", "Net Lots": nq, "Avg Entry": ae, "Live LTP": ll, "Open MTM (₹)": mtm})

    realized_sum = float(pd.to_numeric(ob_df["Realized P&L"], errors="coerce").fillna(0.0).sum()) if not ob_df.empty else 0.0
    net_mtm = round(open_mtm_sum + realized_sum, 2)
    cap = float(st.session_state["mcx_capital"])
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("NET EQUITY", f"₹{cap + net_mtm:,.2f}")
    m2.metric("OPEN MTM P&L", f"₹{open_mtm_sum:+,.2f}")
    m3.metric("REALIZED P&L", f"₹{realized_sum:+,.2f}")
    m4.metric("NET MTM P&L", f"₹{net_mtm:+,.2f}")

    st.markdown(f"#### 🟢 Open MCX Positions ({len(open_rows)})")
    if open_rows:
        st.dataframe(pd.DataFrame(open_rows), width="stretch", hide_index=True)
    else:
        st.info("No open MCX positions.")

    st.markdown(f"#### 📜 MCX Orderbook ({len(ob_df)})")
    if not ob_df.empty:
        st.dataframe(ob_df, width="stretch", hide_index=True, height=360)
        if st.button("🗑️ Clear MCX Orderbook"):
            st.session_state["mcx_orderbook"] = []
            st.rerun()
