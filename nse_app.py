import datetime
import hmac
import time
from pathlib import Path
from zoneinfo import ZoneInfo
import pandas as pd
import requests
import streamlit as st
import streamlit.components.v1 as components
from nse import NSE

IST = ZoneInfo("Asia/Kolkata")


def now_ist() -> datetime.datetime:
    return datetime.datetime.now(IST)


st.set_page_config(
    page_title="NSE Terminal | Live Chain, ODIN Desk, Delta & Orderbook",
    page_icon="🇮🇳",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# Flush queued widget state updates BEFORE rendering widgets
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

    st.markdown("## 🔒 Private NSE Terminal")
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
        font-size: 0.90rem !important;
        height: 40px !important;
        min-height: 40px !important;
        white-space: nowrap !important;
        box-shadow: none !important;
    }
    div[class*="st-key-top_tab_"] button:hover {
        color: #F8FAFC !important;
        border-bottom: 3px solid #475569 !important;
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
    /* ODIN Excel-Grid & Docked Order Strip */
    .odin-bar-hdr {
        background: linear-gradient(90deg, #132238 0%, #1B3152 100%);
        border: 1px solid #2D4263;
        border-radius: 6px;
        padding: 6px 12px;
        font-size: 0.82rem;
        font-weight: 700;
        color: #93C5FD;
        margin-bottom: 6px;
        display: flex;
        justify-content: space-between;
        align-items: center;
    }
    .odin-excel-wrap {
        max-height: 310px;
        overflow: auto;
        border: 1px solid #334155;
        border-radius: 4px;
        background-color: #0B1322;
        margin-bottom: 10px;
    }
    table.odin-excel-grid {
        width: 100%;
        border-collapse: collapse;
        font-size: 0.80rem;
        font-variant-numeric: tabular-nums;
    }
    table.odin-excel-grid th {
        position: sticky;
        top: 0;
        background-color: #1E293B;
        color: #E2E8F0;
        border: 1px solid #334155;
        padding: 5px 8px;
        text-align: right;
        font-weight: 700;
        white-space: nowrap;
        z-index: 2;
    }
    table.odin-excel-grid th:nth-child(-n+5) {
        text-align: left;
    }
    table.odin-excel-grid td {
        border: 1px solid #1E293B;
        padding: 4px 8px;
        text-align: right;
        color: #E2E8F0;
        white-space: nowrap;
    }
    table.odin-excel-grid td:nth-child(-n+5) {
        text-align: left;
    }
    table.odin-excel-grid tr.odin-row {
        cursor: pointer;
    }
    table.odin-excel-grid tr.odin-row:hover {
        background-color: #16243B;
    }
    table.odin-excel-grid tr.odin-selected {
        background-color: #1E3A8A !important;
        outline: 1.5px solid #60A5FA;
    }
    table.odin-excel-grid tr.odin-selected td {
        color: #FFFFFF !important;
        font-weight: 700;
    }
    .pos-tick { color: #4ADE80 !important; font-weight: 700; }
    .neg-tick { color: #F87171 !important; font-weight: 700; }

    div[class*="st-key-odin_f1_buy"] button {
        background-color: #1D4ED8 !important;
        border: 1px solid #3B82F6 !important;
        color: #FFFFFF !important;
        font-weight: 800 !important;
        height: 38px !important;
    }
    div[class*="st-key-odin_f2_sell"] button {
        background-color: #DC2626 !important;
        border: 1px solid #EF4444 !important;
        color: #FFFFFF !important;
        font-weight: 800 !important;
        height: 38px !important;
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
    div[class*="st-key-nse_exit_all_"] button {
        background-color: #B45309 !important;
        border: 1.5px solid #F59E0B !important;
        color: #FFFFFF !important;
        font-weight: 800 !important;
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
    .summary-card-label {
        font-size: 0.68rem;
        font-weight: 600;
        opacity: 0.88;
    }
    .summary-card-val {
        font-size: 1.05rem;
        font-weight: 800;
    }
    .ce-total-box { background: linear-gradient(90deg, #065F46 0%, #10B981 100%); border: 1.5px solid #3B82F6; color: #FFFFFF; }
    .pe-total-box { background: linear-gradient(90deg, #991B1B 0%, #EF4444 100%); border: 1.5px solid #EF4444; color: #FFFFFF; }
    .net-diff-box { background-color: #152036; border: 1.5px solid #38BDF8; color: #F8FAFC; }
    .delta-pct-box { background-color: #000000; border: 1.5px solid #F59E0B; color: #FDE68A; }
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

DATA_DIR = Path("/tmp/nse_only_cache")
DATA_DIR.mkdir(exist_ok=True)

NSE_INDICES = {
    "NIFTY": {"step": 50, "lot": 65, "short_margin": 115000.0},
    "BANKNIFTY": {"step": 100, "lot": 30, "short_margin": 135000.0},
    "FINNIFTY": {"step": 50, "lot": 65, "short_margin": 105000.0},
}


@st.cache_resource
def get_nse_client():
    return NSE(download_folder=DATA_DIR)


@st.cache_resource
def get_nse_http_session():
    sess = requests.Session()
    sess.headers.update(
        {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/131.0.0.0 Safari/537.36"
            ),
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "en-US,en;q=0.9",
            "Referer": "https://www.nseindia.com/option-chain",
            "Origin": "https://www.nseindia.com",
            "Connection": "keep-alive",
        }
    )
    try:
        sess.get("https://www.nseindia.com", timeout=8)
        sess.get("https://www.nseindia.com/option-chain", timeout=8)
    except Exception:
        pass
    return sess


def _fetch_nse_option_chain_json(symbol: str) -> dict:
    sess = get_nse_http_session()
    api_url = f"https://www.nseindia.com/api/option-chain-indices?symbol={symbol}"
    resp = sess.get(api_url, timeout=10)
    if resp.status_code in (401, 403):
        sess.get("https://www.nseindia.com/option-chain", timeout=8)
        resp = sess.get(api_url, timeout=10)
    resp.raise_for_status()
    return resp.json()


@st.cache_data(ttl=4)
def fetch_nse_chain(symbol: str, selected_expiry: str):
    try:
        try:
            raw = _fetch_nse_option_chain_json(symbol)
        except Exception:
            nse = get_nse_client()
            raw = nse.option_chain(symbol)

        records = raw.get("records", {})
        filtered = raw.get("filtered", {})
        exps = records.get("expiryDates", [])
        active_exp = exps[0] if (selected_expiry == "AUTO" and exps) else selected_expiry

        rec_rows = records.get("data", [])
        matching = [r for r in rec_rows if r.get("expiryDate") == active_exp] or filtered.get("data", []) or rec_rows
        spot = float(records.get("underlyingValue") or 0.0)
        if not spot:
            for r in matching:
                val = r.get("CE", {}).get("underlyingValue") or r.get("PE", {}).get("underlyingValue")
                if val:
                    spot = float(val)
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


def queue_widget_sync(state_key: str, df: pd.DataFrame):
    pending = st.session_state.setdefault("pending_widget_sync", {})
    for _, r in df.iterrows():
        if pd.notna(r["STRIKE"]):
            s_int = int(round(float(r["STRIKE"])))
            pending[f"nse_ceq_{state_key}_{s_int}"] = int(r["CE Qty"] or 0)
            pending[f"nse_cee_{state_key}_{s_int}"] = float(r["CE Entry"] or 0.0)
            pending[f"nse_peq_{state_key}_{s_int}"] = int(r["PE Qty"] or 0)
            pending[f"nse_pee_{state_key}_{s_int}"] = float(r["PE Entry"] or 0.0)


def classify_transition(prev_qty: int, new_qty: int):
    diff = int(new_qty) - int(prev_qty)
    if diff == 0:
        return None, 0, ""
    side = "BUY" if diff > 0 else "SELL"
    lots = abs(diff)
    if prev_qty == 0:
        tag = "NEW ENTRY"
    elif new_qty == 0:
        tag = "FULL EXIT"
    elif (prev_qty > 0 and new_qty < 0) or (prev_qty < 0 and new_qty > 0):
        tag = "FLIP"
    elif abs(new_qty) > abs(prev_qty):
        tag = "SCALE-IN"
    else:
        tag = "PARTIAL EXIT"
    return side, lots, tag


def calc_realized_pnl(prev_qty: int, prev_entry: float, new_qty: int, exec_px: float, lot_sz: int) -> float:
    if prev_qty == 0 or prev_entry <= 0 or exec_px <= 0:
        return 0.0
    if (prev_qty > 0 and new_qty < 0) or (prev_qty < 0 and new_qty > 0):
        closed_lots = abs(prev_qty)
    elif abs(new_qty) < abs(prev_qty):
        closed_lots = abs(prev_qty) - abs(new_qty)
    else:
        return 0.0
    if prev_qty > 0:
        return round((exec_px - prev_entry) * closed_lots * lot_sz, 2)
    return round((prev_entry - exec_px) * closed_lots * lot_sz, 2)


def calc_avg_entry(prev_qty: int, prev_entry: float, new_qty: int, edited_entry: float, exec_px: float) -> float:
    ref_px = exec_px if exec_px > 0 else (edited_entry if edited_entry > 0 else prev_entry)
    if new_qty == 0:
        return 0.0
    if abs(edited_entry - prev_entry) > 1e-6 and edited_entry > 0:
        return round(edited_entry, 2)
    if prev_qty == 0 or ((prev_qty > 0 and new_qty < 0) or (prev_qty < 0 and new_qty > 0)):
        return round(ref_px, 2)
    if new_qty == prev_qty:
        return round(prev_entry if prev_entry > 0 else ref_px, 2)
    old_abs, new_abs = abs(prev_qty), abs(new_qty)
    base_ent = prev_entry if prev_entry > 0 else ref_px
    if new_abs > old_abs:
        return round(((old_abs * base_ent) + ((new_abs - old_abs) * ref_px)) / new_abs, 2)
    return round(((old_abs * base_ent) - ((old_abs - new_abs) * ref_px)) / new_abs, 2)


def log_nse_order(symbol, expiry, strike, opt_type, action, order_type, lots, lot_sz, price, tag, realized=0.0):
    if lots <= 0:
        return
    st.session_state["nse_orderbook"].insert(
        0,
        {
            "Order ID": f"NSE-{len(st.session_state['nse_orderbook']) + 1001}",
            "Time": now_ist().strftime("%H:%M:%S"),
            "Symbol": symbol,
            "Expiry": expiry,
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
        },
    )
    st.session_state["nse_last_sym"] = symbol
    st.session_state["nse_last_exp"] = expiry


def ensure_nse_delta_df(symbol: str, expiry: str, strike_cnt: int = 5):
    state_key = f"nse_delta_df_{symbol}_{expiry}"
    if state_key not in st.session_state:
        step_v = NSE_INDICES[symbol]["step"]
        ch = fetch_nse_chain(symbol, expiry)
        smap = ch.get("strikes_map", {}) if ch.get("ok") else {}
        spot_v = float(ch.get("spot") or 25850.0)
        atm_v = int(round(spot_v / step_v) * step_v)
        strikes = [atm_v + i * step_v for i in range(-strike_cnt, strike_cnt + 1)]
        rows = []
        for s in strikes:
            it = smap.get(s, {})
            rows.append(
                {
                    "CE Qty": 0,
                    "CE Entry": 0.0,
                    "CE LTP": float(it.get("CE", {}).get("lastPrice") or 0.0),
                    "STRIKE": s,
                    "PE LTP": float(it.get("PE", {}).get("lastPrice") or 0.0),
                    "PE Entry": 0.0,
                    "PE Qty": 0,
                }
            )
        st.session_state[state_key] = pd.DataFrame(rows)
    return state_key


def execute_nse_terminal_order(symbol: str, expiry: str, strike: int, opt_type: str, side: str, order_type: str, lots: int, price: float):
    state_key = ensure_nse_delta_df(symbol, expiry)
    df_t = st.session_state[state_key].copy()
    lot_sz = int(st.session_state.get(f"nse_lot_{symbol}", NSE_INDICES[symbol]["lot"]))
    q_col = "CE Qty" if opt_type == "CE" else "PE Qty"
    e_col = "CE Entry" if opt_type == "CE" else "PE Entry"
    l_col = "CE LTP" if opt_type == "CE" else "PE LTP"

    match = df_t[df_t["STRIKE"] == int(strike)]
    if match.empty:
        new_row = {"CE Qty": 0, "CE Entry": 0.0, "CE LTP": 0.0, "STRIKE": int(strike), "PE LTP": 0.0, "PE Entry": 0.0, "PE Qty": 0}
        df_t = pd.concat([df_t, pd.DataFrame([new_row])], ignore_index=True).sort_values("STRIKE").reset_index(drop=True)
        match = df_t[df_t["STRIKE"] == int(strike)]

    idx = match.index[0]
    cur_q = int(df_t.at[idx, q_col] or 0)
    cur_e = float(df_t.at[idx, e_col] or 0.0)
    new_q = cur_q + (int(lots) if side == "BUY" else -int(lots))
    _, _, tag = classify_transition(cur_q, new_q)
    new_avg = calc_avg_entry(cur_q, cur_e, new_q, cur_e, float(price))
    realized = calc_realized_pnl(cur_q, cur_e, new_q, float(price), lot_sz)

    df_t.at[idx, q_col] = int(new_q)
    df_t.at[idx, e_col] = float(new_avg)
    if price > 0:
        df_t.at[idx, l_col] = float(price)
    st.session_state[state_key] = df_t

    pending = st.session_state.setdefault("pending_widget_sync", {})
    if opt_type == "CE":
        pending[f"nse_ceq_{state_key}_{int(strike)}"] = int(new_q)
        pending[f"nse_cee_{state_key}_{int(strike)}"] = float(new_avg)
    else:
        pending[f"nse_peq_{state_key}_{int(strike)}"] = int(new_q)
        pending[f"nse_pee_{state_key}_{int(strike)}"] = float(new_avg)
    st.session_state["nse_skip_reconcile"] = True

    log_nse_order(symbol, expiry, strike, opt_type, side, order_type, int(lots), lot_sz, float(price), tag or "ORDER", realized)


def apply_nse_leg_order(state_key: str, strike: int, opt_type: str, new_qty: int, new_entry: float, exec_px: float):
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
        pending[f"nse_ceq_{state_key}_{int(strike)}"] = int(new_qty)
        pending[f"nse_cee_{state_key}_{int(strike)}"] = float(new_entry)
    else:
        pending[f"nse_peq_{state_key}_{int(strike)}"] = int(new_qty)
        pending[f"nse_pee_{state_key}_{int(strike)}"] = float(new_entry)
    st.session_state["nse_skip_reconcile"] = True


def collect_nse_open_positions():
    open_rows = []
    open_mtm_sum = 0.0
    for k, val in st.session_state.items():
        if k.startswith("nse_delta_df_") and isinstance(val, pd.DataFrame):
            parts = k.replace("nse_delta_df_", "", 1).split("_", 1)
            sym, exp = parts[0], (parts[1] if len(parts) > 1 else "")
            lot_s = int(st.session_state.get(f"nse_lot_{sym}", NSE_INDICES.get(sym, {}).get("lot", 65)))
            ch = fetch_nse_chain(sym, exp)
            smap = ch.get("strikes_map", {}) if ch.get("ok") else {}
            for _, r in val.iterrows():
                s_i = int(round(float(r["STRIKE"])))
                for ot, qc, ec, lc in (("CE", "CE Qty", "CE Entry", "CE LTP"), ("PE", "PE Qty", "PE Entry", "PE LTP")):
                    nq = int(r.get(qc) or 0)
                    if nq != 0:
                        ae = float(r.get(ec) or 0.0)
                        live_px = float(smap.get(s_i, {}).get(ot, {}).get("lastPrice") or r.get(lc) or ae)
                        mtm = round((live_px - ae) * nq * lot_s, 2)
                        open_mtm_sum += mtm
                        open_rows.append(
                            {
                                "state_key": k,
                                "Symbol": sym,
                                "Expiry": exp,
                                "Strike": s_i,
                                "Type": ot,
                                "Side": "BUY" if nq > 0 else "SELL",
                                "Net Lots": nq,
                                "Lot Size": lot_s,
                                "Total Qty": abs(nq) * lot_s,
                                "Avg Entry": round(ae, 2),
                                "Live LTP": round(live_px, 2),
                                "Open MTM (₹)": mtm,
                            }
                        )
    return pd.DataFrame(open_rows), round(open_mtm_sum, 2)


# Session Defaults
st.session_state.setdefault("nse_tab", "NSE Live")
st.session_state.setdefault("nse_orderbook", [])
st.session_state.setdefault("nse_capital", 1000000.0)
st.session_state.setdefault("nse_ticket", None)
st.session_state.setdefault("nse_skip_reconcile", False)
st.session_state.setdefault("odin_watchlist", [])
st.session_state.setdefault("odin_row_idx", 0)
st.session_state.setdefault("odin_hotkey_action", "")


def close_nse_ticket():
    st.session_state["nse_ticket"] = None


@st.dialog("NSE Place Order", width="small", on_dismiss=close_nse_ticket)
def show_nse_ticket():
    tkt = st.session_state.get("nse_ticket")
    if not tkt:
        return
    tid = tkt["id"]
    sym, exp, strike, opt_t = tkt["symbol"], tkt["expiry"], int(tkt["strike"]), tkt["opt_type"]
    ltp, lot_sz, s_key = float(tkt["ltp"]), int(tkt["lot_size"]), tkt["state_key"]
    cur_q, cur_e = int(tkt["cur_qty"]), float(tkt["cur_entry"])

    st.markdown(f"### {sym} {strike:,} {opt_t} · `{exp}`")

    if cur_q != 0:
        sq_side = "SELL" if cur_q > 0 else "BUY"
        sq_lots = abs(cur_q)
        if st.button(f"🛑 EXIT ALL — Auto {sq_side} +{sq_lots} Lots @ Market", key=f"nse_exit_all_{tid}", width="stretch"):
            sq_px = ltp if ltp > 0 else cur_e
            realized = calc_realized_pnl(cur_q, cur_e, 0, sq_px, lot_sz)
            apply_nse_leg_order(s_key, strike, opt_t, 0, 0.0, sq_px)
            log_nse_order(sym, exp, strike, opt_t, sq_side, "EXIT ALL (MKT)", sq_lots, lot_sz, sq_px, "FULL EXIT", realized)
            st.session_state["nse_ticket"] = None
            st.rerun(scope="app")
        st.markdown("---")

    side = st.radio("Side", ["SELL", "BUY"], index=0 if tkt["side"] == "SELL" else 1, horizontal=True, key=f"nse_tkt_side_{tid}")
    otype = st.radio("Order Type", ["Market", "Limit", "Stop"], horizontal=True, key=f"nse_tkt_otype_{tid}")
    c1, c2 = st.columns(2)
    with c1:
        lots = st.number_input("Lots", min_value=1, value=1, step=1, key=f"nse_tkt_lots_{tid}")
    with c2:
        if otype == "Market":
            px = st.number_input("Market LTP", value=max(ltp, 0.05), disabled=True, format="%.2f", key=f"nse_tkt_mpx_{tid}")
        else:
            px = st.number_input(f"{otype} Price", min_value=0.05, value=max(ltp, 0.05), step=0.05, format="%.2f", key=f"nse_tkt_lpx_{tid}")

    new_q = cur_q + (int(lots) if side == "BUY" else -int(lots))
    _, _, tag = classify_transition(cur_q, new_q)
    new_avg = calc_avg_entry(cur_q, cur_e, new_q, cur_e, float(px))
    realized = calc_realized_pnl(cur_q, cur_e, new_q, float(px), lot_sz)
    st.caption(f"Trade Value: **₹{float(px) * int(lots) * lot_sz:,.2f}** • Position: **{cur_q:+d} → {new_q:+d}** ({tag}) • Avg: **₹{new_avg:,.2f}**")

    if st.button(f"{side} {lots} {sym} {strike:,} {opt_t} {otype.upper()}", type="primary", width="stretch", key=f"nse_tkt_sub_{tid}"):
        apply_nse_leg_order(s_key, strike, opt_t, new_q, new_avg, float(px))
        log_nse_order(sym, exp, strike, opt_t, side, otype.upper(), int(lots), lot_sz, float(px), tag or "ORDER", realized)
        st.session_state["nse_ticket"] = None
        st.rerun(scope="app")


# =====================================================================
# TOP NAVIGATION BAR (NSE Live | Terminal | Delta Calculation | Orderbook)
# =====================================================================
nav_cols = st.columns([1.45, 0.85, 0.85, 1.15, 1.15, 3.55, 1.0], vertical_alignment="center")
with nav_cols[0]:
    st.markdown('<div class="brand-title">🇮🇳 NSE TERMINAL</div>', unsafe_allow_html=True)

TABS = ["NSE Live", "Terminal", "Delta Calculation", "Orderbook"]
for idx, t_name in enumerate(TABS):
    with nav_cols[idx + 1]:
        if st.session_state["nse_tab"] == t_name:
            st.markdown('<div class="active-tab-marker"></div>', unsafe_allow_html=True)
        lbl = f"Orderbook ({len(st.session_state['nse_orderbook'])})" if (t_name == "Orderbook" and st.session_state["nse_orderbook"]) else t_name
        if st.button(lbl, key=f"top_tab_nse_{t_name}", width="stretch"):
            st.session_state["nse_tab"] = t_name
            st.session_state["nse_ticket"] = None
            st.rerun()

with nav_cols[6]:
    if st.button("🔄 REFRESH", key="nse_hdr_ref", width="stretch"):
        st.cache_data.clear()
        st.rerun()

st.markdown('<div class="nav-divider"></div>', unsafe_allow_html=True)

active_tab = st.session_state["nse_tab"]
modal_open = st.session_state.get("nse_ticket") is not None

c1, c2, c3, c4, c5 = st.columns([1.0, 1.0, 0.9, 1.2, 2.9], vertical_alignment="bottom")
with c1:
    strike_cnt = st.selectbox("Strikes (±)", [3, 5, 7, 10, 12], index=1)
with c2:
    st.markdown('<div class="ctrl-micro-label">Stream</div>', unsafe_allow_html=True)
    auto_stream = st.toggle("Auto-Refresh", value=True)
with c3:
    refresh_sec = st.selectbox("Interval (s)", [2, 3, 5, 10, 15], index=2)
with c4:
    st.markdown('<div class="ctrl-micro-label">IST Clock</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="status-pill">🟢 {now_ist().strftime("%H:%M:%S")} IST</div>', unsafe_allow_html=True)

# =====================================================================
# TAB 1: NSE LIVE (OI Change + IV + PCR + Highlighted ATM Strike)
# =====================================================================
if active_tab == "NSE Live":
    with c5:
        s1, s2 = st.columns(2, vertical_alignment="bottom")
        with s1:
            nse_sym = st.selectbox("Index", list(NSE_INDICES.keys()), index=0)
        init_d = fetch_nse_chain(nse_sym, "AUTO")
        with s2:
            exp_opts = init_d["expiries"] if (init_d.get("ok") and init_d.get("expiries")) else ["01-Dec-2026"]
            nse_exp = st.selectbox("Expiry", exp_opts, index=0)

    @st.fragment(run_every=refresh_sec if auto_stream else None)
    def render_nse_live_view():
        d = fetch_nse_chain(nse_sym, nse_exp)
        if not d.get("ok"):
            st.warning(f"NSE API notice: {d.get('error', 'Unable to fetch')}")
            return

        spot = d["spot"]
        step = NSE_INDICES[nse_sym]["step"]
        atm = int(round(spot / step) * step) if spot else 0
        pcr = round(d["tot_pe"] / d["tot_ce"], 2) if d["tot_ce"] > 0 else 0.0
        mp = calculate_max_pain(d["strikes_map"])

        m1, m2, m3, m4, m5, m6 = st.columns(6)
        m1.metric("SPOT LTP", f"{spot:,.2f}", f"{now_ist().strftime('%H:%M:%S')} IST")
        m2.metric("ATM STRIKE", f"{atm:,}")
        m3.metric("TOTAL CE OI", f"{d['tot_ce']:,}")
        m4.metric("TOTAL PE OI", f"{d['tot_pe']:,}")
        m5.metric("PCR", f"{pcr:.2f}", "Bullish" if pcr >= 1.0 else "Bearish")
        m6.metric("MAX PAIN", f"{mp:,}")

        strikes = [atm + i * step for i in range(-strike_cnt, strike_cnt + 1)] if atm else sorted(d["strikes_map"].keys())[:11]
        rows = []
        for s in strikes:
            item = d["strikes_map"].get(s, {})
            ce, pe = item.get("CE", {}), item.get("PE", {})
            rows.append(
                {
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
                }
            )

        df = pd.DataFrame(rows)

        def style_nse_chain(row):
            styles = [""] * len(row)
            if int(row["STRIKE"]) == atm:
                styles = ["background-color: #423618; color: #FDE68A; font-weight: bold"] * len(row)
            else:
                strike_idx = df.columns.get_loc("STRIKE")
                styles[strike_idx] = "background-color: #1B2A4A; font-weight: bold; color: #38BDF8"

            for col_name in ("CE CHG", "PE CHG", "CE OI CHG", "PE OI CHG"):
                idx = df.columns.get_loc(col_name)
                val = row[col_name]
                if isinstance(val, (int, float)):
                    if val > 0:
                        styles[idx] += "; color: #4ADE80; font-weight: 700"
                    elif val < 0:
                        styles[idx] += "; color: #F87171; font-weight: 700"
            return styles

        st.dataframe(
            df.style.apply(style_nse_chain, axis=1).format(
                {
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
                },
                na_rep="-",
            ),
            width="stretch",
            hide_index=True,
            height=500,
        )

    render_nse_live_view()

# =====================================================================
# TAB 2: EXCEL-STYLE ODIN TERMINAL DESK (Arrow Keys + F1/F2 Hotkeys)
# =====================================================================
elif active_tab == "Terminal":
    with c5:
        t1, t2 = st.columns(2, vertical_alignment="bottom")
        with t1:
            term_sym = st.selectbox("Default Index", list(NSE_INDICES.keys()), index=0, key="odin_idx_dd")
        term_init = fetch_nse_chain(term_sym, "AUTO")
        with t2:
            term_exp_opts = term_init["expiries"] if (term_init.get("ok") and term_init.get("expiries")) else ["01-Dec-2026"]
            term_exp = st.selectbox("Default Expiry", term_exp_opts, index=0, key=f"odin_exp_dd_{term_sym}")

    if not st.session_state["odin_watchlist"]:
        step0 = NSE_INDICES[term_sym]["step"]
        spot0 = float(term_init.get("spot") or 25850.0)
        atm0 = int(round(spot0 / step0) * step0)
        seed_items = []
        for offset in (-2, -1, 0, 1, 2):
            st_k = atm0 + offset * step0
            seed_items.append({"symbol": term_sym, "expiry": term_exp, "strike": st_k, "opt_type": "CE"})
            seed_items.append({"symbol": term_sym, "expiry": term_exp, "strike": st_k, "opt_type": "PE"})
        st.session_state["odin_watchlist"] = seed_items

    with st.expander("➕ Add Scrip to ODIN Market Watch", expanded=False):
        aw1, aw2, aw3, aw4, aw5 = st.columns([1.0, 1.2, 1.0, 0.8, 1.0], vertical_alignment="bottom")
        with aw1:
            add_sym = st.selectbox("Index", list(NSE_INDICES.keys()), key="odin_add_sym")
        add_ch = fetch_nse_chain(add_sym, "AUTO")
        add_exps = add_ch["expiries"] if (add_ch.get("ok") and add_ch.get("expiries")) else [term_exp]
        with aw2:
            add_exp = st.selectbox("Expiry", add_exps, key=f"odin_add_exp_{add_sym}")
        with aw3:
            add_step = NSE_INDICES[add_sym]["step"]
            add_atm = int(round(float(add_ch.get("spot") or 25850.0) / add_step) * add_step)
            add_strike = st.number_input("Strike", min_value=100, value=add_atm, step=add_step, key=f"odin_add_str_{add_sym}")
        with aw4:
            add_type = st.selectbox("Opt Type", ["CE", "PE"], key="odin_add_type")
        with aw5:
            if st.button("Add Scrip", type="primary", width="stretch"):
                entry = {"symbol": add_sym, "expiry": add_exp, "strike": int(add_strike), "opt_type": add_type}
                if entry not in st.session_state["odin_watchlist"]:
                    st.session_state["odin_watchlist"].append(entry)
                st.rerun()

    wlist = st.session_state["odin_watchlist"]
    max_idx = max(0, len(wlist) - 1)
    cur_sel_idx = min(max(0, int(st.session_state.get("odin_row_idx", 0))), max_idx)
    st.session_state["odin_row_idx"] = cur_sel_idx

    # Keyboard bridge: Up/Down arrow selects scrip, F1 = BUY, F2 = SELL
    key_bridge_html = f"""
    <script>
    (function() {{
        const maxRow = {max_idx};
        let selRow = {cur_sel_idx};
        function triggerStreamlitInput(inputEl, val) {{
            if (!inputEl) return;
            const nativeSetter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set;
            nativeSetter.call(inputEl, String(val));
            inputEl.dispatchEvent(new Event('input', {{ bubbles: true }}));
            inputEl.dispatchEvent(new Event('change', {{ bubbles: true }}));
        }}
        function setRowInDOM(newIdx) {{
            selRow = Math.max(0, Math.min(maxRow, newIdx));
            const doc = window.parent.document;
            const rows = doc.querySelectorAll('table.odin-excel-grid tr.odin-row');
            rows.forEach((r, i) => r.classList.toggle('odin-selected', i === selRow));
            const target = doc.querySelector('input[aria-label="ODIN_ROW_SYNC"]');
            if (target) triggerStreamlitInput(target, selRow);
        }}
        function fireHotkey(code) {{
            const doc = window.parent.document;
            const target = doc.querySelector('input[aria-label="ODIN_HOTKEY_SYNC"]');
            if (target) triggerStreamlitInput(target, code + "_" + Date.now());
        }}
        if (!window.parent.__odinKeyHandlerAttached) {{
            window.parent.__odinKeyHandlerAttached = true;
            window.parent.document.addEventListener('keydown', function(e) {{
                const tag = (e.target && e.target.tagName) ? e.target.tagName.toLowerCase() : '';
                if (tag === 'input' || tag === 'textarea' || tag === 'select') return;
                if (e.key === 'ArrowDown') {{
                    e.preventDefault();
                    setRowInDOM(selRow + 1);
                }} else if (e.key === 'ArrowUp') {{
                    e.preventDefault();
                    setRowInDOM(selRow - 1);
                }} else if (e.key === 'F1') {{
                    e.preventDefault();
                    fireHotkey('F1_BUY');
                }} else if (e.key === 'F2') {{
                    e.preventDefault();
                    fireHotkey('F2_SELL');
                }}
            }}, true);
        }}
    }})();
    </script>
    """
    components.html(key_bridge_html, height=0)

    # Hidden sync inputs for ArrowUp/ArrowDown and F1/F2 hotkeys
    hs1, hs2 = st.columns(2)
    with hs1:
        row_sync_val = st.text_input("ODIN_ROW_SYNC", value=str(cur_sel_idx), label_visibility="collapsed", key="odin_row_bridge_inp")
    with hs2:
        hk_sync_val = st.text_input("ODIN_HOTKEY_SYNC", value="", label_visibility="collapsed", key="odin_hk_bridge_inp")

    if row_sync_val.isdigit():
        parsed_r = min(max(0, int(row_sync_val)), max_idx)
        if parsed_r != st.session_state["odin_row_idx"]:
            st.session_state["odin_row_idx"] = parsed_r
            st.rerun()

    hotkey_side = ""
    if hk_sync_val.startswith("F1_BUY_") and hk_sync_val != st.session_state.get("last_handled_hk"):
        st.session_state["last_handled_hk"] = hk_sync_val
        hotkey_side = "BUY"
    elif hk_sync_val.startswith("F2_SELL_") and hk_sync_val != st.session_state.get("last_handled_hk"):
        st.session_state["last_handled_hk"] = hk_sync_val
        hotkey_side = "SELL"

    # Fetch live quotes for Market Watch
    chain_cache = {}
    for item in wlist:
        key_se = (item["symbol"], item["expiry"])
        if key_se not in chain_cache:
            chain_cache[key_se] = fetch_nse_chain(item["symbol"], item["expiry"])

    mw_rows = []
    scrip_labels = []
    scrip_lookup = {}

    for item in wlist:
        sym_w, exp_w, str_w, opt_w = item["symbol"], item["expiry"], int(item["strike"]), item["opt_type"]
        ch_w = chain_cache.get((sym_w, exp_w), {})
        leg = ch_w.get("strikes_map", {}).get(str_w, {}).get(opt_w, {}) if ch_w.get("ok") else {}

        ltp_v = float(leg.get("lastPrice") or 0.0)
        chg_v = float(direct_price_change(leg) or 0.0)
        pchg_v = float(leg.get("pChange") or 0.0)
        bid_p = float(leg.get("bidprice") or ltp_v)
        bid_q = int(leg.get("bidQty") or 0)
        ask_p = float(leg.get("askPrice") or ltp_v)
        ask_q = int(leg.get("askQty") or 0)
        vol_v = int(leg.get("totalTradedVolume") or 0)
        oi_v = int(leg.get("openInterest") or 0)
        oichg_v = int(leg.get("changeinOpenInterest") or 0)
        iv_v = float(leg.get("impliedVolatility") or 0.0)

        lbl = f"{sym_w} {exp_w} {str_w:,} {opt_w}"
        scrip_labels.append(lbl)
        scrip_lookup[lbl] = {
            "symbol": sym_w,
            "expiry": exp_w,
            "strike": str_w,
            "opt_type": opt_w,
            "ltp": ltp_v,
        }
        mw_rows.append(
            {
                "Exch": "NFO",
                "Symbol": sym_w,
                "Expiry": exp_w,
                "Strike": f"{str_w:,}",
                "Type": opt_w,
                "Bid Qty": f"{bid_q:,}",
                "Bid": f"{bid_p:,.2f}",
                "Ask": f"{ask_p:,.2f}",
                "Ask Qty": f"{ask_q:,}",
                "LTP": f"{ltp_v:,.2f}",
                "Chg": f"{chg_v:+.2f}",
                "Chg %": f"{pchg_v:+.2f}%",
                "Volume": f"{vol_v:,}",
                "OI": f"{oi_v:,}",
                "OI Chg": f"{oichg_v:+,.0f}",
                "IV": f"{iv_v:.2f}",
                "_chg_num": chg_v,
                "_oichg_num": oichg_v,
            }
        )

    st.markdown(
        f'<div class="odin-bar-hdr"><span>📊 ODIN EXCEL MARKET WATCH — Use ↑ / ↓ Arrows &amp; F1 (BUY) / F2 (SELL)</span><span>Sync: {now_ist().strftime("%H:%M:%S")} IST</span></div>',
        unsafe_allow_html=True,
    )

    cols_vis = ["Exch", "Symbol", "Expiry", "Strike", "Type", "Bid Qty", "Bid", "Ask", "Ask Qty", "LTP", "Chg", "Chg %", "Volume", "OI", "OI Chg", "IV"]
    th_html = "".join(f"<th>{c}</th>" for c in cols_vis)
    tr_parts = []
    for r_i, r_obj in enumerate(mw_rows):
        sel_cls = "odin-row odin-selected" if r_i == st.session_state["odin_row_idx"] else "odin-row"
        cells = []
        for c_name in cols_vis:
            val_s = r_obj[c_name]
            extra_cls = ""
            if c_name in ("Chg", "Chg %"):
                extra_cls = ' class="pos-tick"' if r_obj["_chg_num"] > 0 else (' class="neg-tick"' if r_obj["_chg_num"] < 0 else "")
            elif c_name == "OI Chg":
                extra_cls = ' class="pos-tick"' if r_obj["_oichg_num"] > 0 else (' class="neg-tick"' if r_obj["_oichg_num"] < 0 else "")
            cells.append(f"<td{extra_cls}>{val_s}</td>")
        tr_parts.append(f'<tr class="{sel_cls}" data-row="{r_i}">' + "".join(cells) + "</tr>")

    excel_table_html = f'<div class="odin-excel-wrap"><table class="odin-excel-grid"><thead><tr>{th_html}</tr></thead><tbody>' + "".join(tr_parts) + "</tbody></table></div>"
    st.markdown(excel_table_html, unsafe_allow_html=True)

    # Sync dropdown with active arrow-selected row
    active_lbl = scrip_labels[st.session_state["odin_row_idx"]]
    if st.session_state.get("odin_sel_scrip") != active_lbl:
        st.session_state["odin_sel_scrip"] = active_lbl

    st.markdown(
        '<div class="odin-bar-hdr"><span>⚡ ODIN RAPID ORDER ENTRY (F1 BUY / F2 SELL)</span><span>Instant Paper Execution</span></div>',
        unsafe_allow_html=True,
    )

    oc1, oc2, oc3, oc4, oc5, oc6 = st.columns([2.1, 0.9, 0.75, 0.9, 0.85, 0.85], vertical_alignment="bottom")
    with oc1:
        sel_scrip_lbl = st.selectbox("Select Watchlist Contract", scrip_labels, key="odin_sel_scrip")
        idx_from_dd = scrip_labels.index(sel_scrip_lbl)
        if idx_from_dd != st.session_state["odin_row_idx"]:
            st.session_state["odin_row_idx"] = idx_from_dd
    sel_meta = scrip_lookup[sel_scrip_lbl]
    with oc2:
        odin_otype = st.selectbox("Order Type", ["MARKET", "LIMIT", "STOP"], key="odin_ord_type")
    with oc3:
        odin_lots = st.number_input("Lots", min_value=1, value=1, step=1, key="odin_ord_lots")
    with oc4:
        def_px = max(float(sel_meta["ltp"]), 0.05)
        odin_px = st.number_input(
            "Price",
            min_value=0.05,
            value=def_px,
            step=0.05,
            format="%.2f",
            disabled=(odin_otype == "MARKET"),
            key=f"odin_ord_px_{sel_scrip_lbl}_{odin_otype}",
        )
    exec_price = def_px if odin_otype == "MARKET" else float(odin_px)

    if hotkey_side:
        execute_nse_terminal_order(
            sel_meta["symbol"],
            sel_meta["expiry"],
            sel_meta["strike"],
            sel_meta["opt_type"],
            hotkey_side,
            odin_otype,
            int(odin_lots),
            exec_price,
        )
        st.toast(f"{hotkey_side} {odin_lots} Lots {sel_scrip_lbl} @ ₹{exec_price:.2f}", icon="⚡")
        st.rerun(scope="app")

    with oc5:
        if st.button("F1 BUY", key="odin_f1_buy", width="stretch"):
            execute_nse_terminal_order(
                sel_meta["symbol"],
                sel_meta["expiry"],
                sel_meta["strike"],
                sel_meta["opt_type"],
                "BUY",
                odin_otype,
                int(odin_lots),
                exec_price,
            )
            st.toast(f"F1 BUY {odin_lots} Lots {sel_scrip_lbl} @ ₹{exec_price:.2f}", icon="🔵")
            st.rerun(scope="app")
    with oc6:
        if st.button("F2 SELL", key="odin_f2_sell", width="stretch"):
            execute_nse_terminal_order(
                sel_meta["symbol"],
                sel_meta["expiry"],
                sel_meta["strike"],
                sel_meta["opt_type"],
                "SELL",
                odin_otype,
                int(odin_lots),
                exec_price,
            )
            st.toast(f"F2 SELL {odin_lots} Lots {sel_scrip_lbl} @ ₹{exec_price:.2f}", icon="🔴")
            st.rerun(scope="app")

# =====================================================================
# TAB 3: DELTA CALCULATION (Auto-Restores Open Index + No Steppers)
# =====================================================================
elif active_tab == "Delta Calculation":
    nse_keys = list(NSE_INDICES.keys())
    open_df_check, _ = collect_nse_open_positions()
    if not open_df_check.empty:
        pref_sym = str(open_df_check.iloc[0]["Symbol"])
        pref_exp = str(open_df_check.iloc[0]["Expiry"])
    else:
        pref_sym = st.session_state.get("nse_last_sym") if st.session_state.get("nse_last_sym") in nse_keys else "NIFTY"
        pref_exp = st.session_state.get("nse_last_exp") or ""

    if "nse_delta_sym" not in st.session_state:
        st.session_state["nse_delta_sym"] = pref_sym

    with c5:
        d1, d2, d3 = st.columns([1.0, 1.3, 0.7], vertical_alignment="bottom")
        with d1:
            delta_sym = st.selectbox("Symbol", nse_keys, key="nse_delta_sym")
        chain_init = fetch_nse_chain(delta_sym, "AUTO")
        exp_opts = chain_init["expiries"] if (chain_init.get("ok") and chain_init.get("expiries")) else ["01-Dec-2026"]
        exp_key = f"nse_delta_exp_{delta_sym}"
        if exp_key not in st.session_state and pref_sym == delta_sym and pref_exp in exp_opts:
            st.session_state[exp_key] = pref_exp
        with d2:
            delta_exp = st.selectbox("Expiry", exp_opts, key=exp_key)
        with d3:
            lot_sz = st.number_input("Lot Size", min_value=1, value=NSE_INDICES[delta_sym]["lot"], step=1, key=f"nse_lot_{delta_sym}")

    state_key = f"nse_delta_df_{delta_sym}_{delta_exp}"
    step_val = NSE_INDICES[delta_sym]["step"]

    def get_nse_ltp_map(s_list):
        ch = fetch_nse_chain(delta_sym, delta_exp)
        smap = ch.get("strikes_map", {}) if ch.get("ok") else {}
        spot_v = float(ch.get("spot") or 25850.0)
        atm_v = int(round(spot_v / step_val) * step_val)
        out = {}
        for s in s_list:
            s_i = int(round(float(s)))
            it = smap.get(s_i, {})
            out[s_i] = (float(it.get("CE", {}).get("lastPrice") or 0.0), float(it.get("PE", {}).get("lastPrice") or 0.0))
        return spot_v, atm_v, out

    tb1, tb2 = st.columns([1.0, 1.0])
    with tb1:
        if st.button("🧹 Clear Qty", width="stretch"):
            df_c = st.session_state[state_key].copy()
            df_c["CE Qty"], df_c["CE Entry"], df_c["PE Qty"], df_c["PE Entry"] = 0, 0.0, 0, 0.0
            st.session_state[state_key] = df_c
            queue_widget_sync(state_key, df_c)
            st.session_state["nse_skip_reconcile"] = True
            st.rerun()
    with tb2:
        reset_ladder = st.button("🔄 Reset Around ATM", width="stretch")

    if state_key not in st.session_state or reset_ladder:
        _, atm_b, _ = get_nse_ltp_map([])
        strikes = [atm_b + i * step_val for i in range(-strike_cnt, strike_cnt + 1)]
        _, _, lmap = get_nse_ltp_map(strikes)
        init_df = pd.DataFrame(
            [
                {"CE Qty": 0, "CE Entry": 0.0, "CE LTP": lmap.get(s, (0.0, 0.0))[0], "STRIKE": s, "PE LTP": lmap.get(s, (0.0, 0.0))[1], "PE Entry": 0.0, "PE Qty": 0}
                for s in strikes
            ]
        )
        st.session_state[state_key] = init_df
        queue_widget_sync(state_key, init_df)
        st.session_state["nse_skip_reconcile"] = True

    if modal_open:
        show_nse_ticket()

    @st.fragment(run_every=refresh_sec if (auto_stream and not modal_open) else None)
    def render_nse_delta_ladder():
        df_prev = st.session_state[state_key].copy()
        spot_v, atm_v, lmap = get_nse_ltp_map(df_prev["STRIKE"].tolist())
        if not st.session_state.get("nse_ticket"):
            for idx, r in df_prev.iterrows():
                s_i = int(round(float(r["STRIKE"])))
                if s_i in lmap:
                    if lmap[s_i][0] > 0:
                        df_prev.at[idx, "CE LTP"] = lmap[s_i][0]
                    if lmap[s_i][1] > 0:
                        df_prev.at[idx, "PE LTP"] = lmap[s_i][1]
            st.session_state[state_key] = df_prev

        st.caption(f"Spot: **{spot_v:,.2f}** • ATM: **{atm_v:,}** • Sync: **{now_ist().strftime('%H:%M:%S')} IST**")
        hdrs = ["CE B", "CE S", "CE Qty", "CE Entry", "CE LTP", "STRIKE", "PE LTP", "PE Entry", "PE Qty", "PE B", "PE S"]
        hcols = st.columns([0.42, 0.42, 0.85, 0.85, 0.80, 0.90, 0.80, 0.85, 0.85, 0.42, 0.42])
        for hc, ht in zip(hcols, hdrs):
            hc.markdown(f'<div class="ladder-hdr">{ht}</div>', unsafe_allow_html=True)

        skip_rec = st.session_state.pop("nse_skip_reconcile", False)
        rec_df = df_prev.copy()
        changed = False

        for idx, r in df_prev.iterrows():
            s_i = int(round(float(r["STRIKE"])))
            ceq, cee, cel = int(r["CE Qty"] or 0), float(r["CE Entry"] or 0.0), float(r["CE LTP"] or 0.0)
            pel, pee, peq = float(r["PE LTP"] or 0.0), float(r["PE Entry"] or 0.0), int(r["PE Qty"] or 0)
            rc = st.columns([0.42, 0.42, 0.85, 0.85, 0.80, 0.90, 0.80, 0.85, 0.85, 0.42, 0.42])

            with rc[0]:
                if st.button("B", key=f"btn_buy_nce_{state_key}_{s_i}", width="stretch"):
                    st.session_state["nse_ticket"] = {"id": f"nb_{s_i}_{int(time.time()*1000)}", "symbol": delta_sym, "expiry": delta_exp, "strike": s_i, "opt_type": "CE", "side": "BUY", "ltp": cel, "lot_size": int(lot_sz), "state_key": state_key, "cur_qty": ceq, "cur_entry": cee}
                    st.rerun(scope="app")
            with rc[1]:
                if st.button("S", key=f"btn_sell_nce_{state_key}_{s_i}", width="stretch"):
                    st.session_state["nse_ticket"] = {"id": f"ns_{s_i}_{int(time.time()*1000)}", "symbol": delta_sym, "expiry": delta_exp, "strike": s_i, "opt_type": "CE", "side": "SELL", "ltp": cel, "lot_size": int(lot_sz), "state_key": state_key, "cur_qty": ceq, "cur_entry": cee}
                    st.rerun(scope="app")
            with rc[2]:
                nceq = st.number_input("CE Qty", step=1, format="%d", label_visibility="collapsed", key=f"nse_ceq_{state_key}_{s_i}")
            with rc[3]:
                ncee = st.number_input("CE Entry", step=0.05, format="%.2f", label_visibility="collapsed", key=f"nse_cee_{state_key}_{s_i}")
            with rc[4]:
                st.markdown(f'<div class="ladder-val-cell">{cel:,.2f}</div>', unsafe_allow_html=True)
            with rc[5]:
                cls = "ladder-strike-atm" if s_i == atm_v else "ladder-strike-cell"
                st.markdown(f'<div class="{cls}">{s_i:,}</div>', unsafe_allow_html=True)
            with rc[6]:
                st.markdown(f'<div class="ladder-val-cell">{pel:,.2f}</div>', unsafe_allow_html=True)
            with rc[7]:
                npee = st.number_input("PE Entry", step=0.05, format="%.2f", label_visibility="collapsed", key=f"nse_pee_{state_key}_{s_i}")
            with rc[8]:
                npeq = st.number_input("PE Qty", step=1, format="%d", label_visibility="collapsed", key=f"nse_peq_{state_key}_{s_i}")
            with rc[9]:
                if st.button("B", key=f"btn_buy_npe_{state_key}_{s_i}", width="stretch"):
                    st.session_state["nse_ticket"] = {"id": f"npb_{s_i}_{int(time.time()*1000)}", "symbol": delta_sym, "expiry": delta_exp, "strike": s_i, "opt_type": "PE", "side": "BUY", "ltp": pel, "lot_size": int(lot_sz), "state_key": state_key, "cur_qty": peq, "cur_entry": pee}
                    st.rerun(scope="app")
            with rc[10]:
                if st.button("S", key=f"btn_sell_npe_{state_key}_{s_i}", width="stretch"):
                    st.session_state["nse_ticket"] = {"id": f"nps_{s_i}_{int(time.time()*1000)}", "symbol": delta_sym, "expiry": delta_exp, "strike": s_i, "opt_type": "PE", "side": "SELL", "ltp": pel, "lot_size": int(lot_sz), "state_key": state_key, "cur_qty": peq, "cur_entry": pee}
                    st.rerun(scope="app")

            if not st.session_state.get("nse_ticket") and not skip_rec:
                if int(nceq) != ceq or abs(float(ncee) - cee) > 1e-6:
                    u_e = calc_avg_entry(ceq, cee, int(nceq), float(ncee), cel)
                    rec_df.at[idx, "CE Qty"], rec_df.at[idx, "CE Entry"] = int(nceq), u_e
                    st.session_state.setdefault("pending_widget_sync", {})[f"nse_cee_{state_key}_{s_i}"] = float(u_e)
                    if int(nceq) != ceq:
                        act, dl, tg = classify_transition(ceq, int(nceq))
                        log_nse_order(delta_sym, delta_exp, s_i, "CE", act, "DIRECT", dl, int(lot_sz), cel, tg, calc_realized_pnl(ceq, cee, int(nceq), cel, int(lot_sz)))
                    changed = True
                if int(npeq) != peq or abs(float(npee) - pee) > 1e-6:
                    u_e = calc_avg_entry(peq, pee, int(npeq), float(npee), pel)
                    rec_df.at[idx, "PE Qty"], rec_df.at[idx, "PE Entry"] = int(npeq), u_e
                    st.session_state.setdefault("pending_widget_sync", {})[f"nse_pee_{state_key}_{s_i}"] = float(u_e)
                    if int(npeq) != peq:
                        act, dl, tg = classify_transition(peq, int(npeq))
                        log_nse_order(delta_sym, delta_exp, s_i, "PE", act, "DIRECT", dl, int(lot_sz), pel, tg, calc_realized_pnl(peq, pee, int(npeq), pel, int(lot_sz)))
                    changed = True

        if changed:
            st.session_state[state_key] = rec_df.copy()
            st.rerun(scope="app")

        rec_df["CE MTM"] = (rec_df["CE LTP"] - rec_df["CE Entry"]) * rec_df["CE Qty"] * float(lot_sz)
        rec_df["PE MTM"] = (rec_df["PE LTP"] - rec_df["PE Entry"]) * rec_df["PE Qty"] * float(lot_sz)
        rec_df["CE Val"] = rec_df["CE LTP"] * rec_df["CE Qty"].abs() * float(lot_sz)
        rec_df["PE Val"] = rec_df["PE LTP"] * rec_df["PE Qty"].abs() * float(lot_sz)
        pos_df = rec_df[(rec_df["CE Qty"] != 0) | (rec_df["PE Qty"] != 0)]

        st.markdown(f"#### 📌 Active NSE Positions ({len(pos_df)})")
        if not pos_df.empty:
            st.dataframe(pos_df[["CE MTM", "CE Val", "CE Qty", "CE Entry", "CE LTP", "STRIKE", "PE LTP", "PE Entry", "PE Qty", "PE Val", "PE MTM"]], width="stretch", hide_index=True)

        ce_s, pe_s = float(pos_df["CE Val"].sum()), float(pos_df["PE Val"].sum())
        tot_m = float(pos_df["CE MTM"].sum() + pos_df["PE MTM"].sum())
        s1, s2, s3, s4 = st.columns(4)
        s1.markdown(f'<div class="summary-card ce-total-box"><div class="summary-card-label">CE TOTAL</div><div class="summary-card-val">{ce_s:,.2f}</div></div>', unsafe_allow_html=True)
        s2.markdown(f'<div class="summary-card pe-total-box"><div class="summary-card-label">PE TOTAL</div><div class="summary-card-val">{pe_s:,.2f}</div></div>', unsafe_allow_html=True)
        s3.markdown(f'<div class="summary-card net-diff-box"><div class="summary-card-label">NET DIFF</div><div class="summary-card-val">{ce_s - pe_s:+,.2f}</div></div>', unsafe_allow_html=True)
        s4.markdown(f'<div class="summary-card {"mtm-pos-box" if tot_m >= 0 else "mtm-neg-box"}"><div class="summary-card-label">OPEN MTM</div><div class="summary-card-val">₹{tot_m:+,.2f}</div></div>', unsafe_allow_html=True)

    render_nse_delta_ladder()

# =====================================================================
# TAB 4: ORDERBOOK (Open Positions on Top + Live & Booked MTM)
# =====================================================================
else:
    ob_df = pd.DataFrame(st.session_state["nse_orderbook"])
    open_df, open_mtm_sum = collect_nse_open_positions()
    realized_sum = float(pd.to_numeric(ob_df["Realized P&L"], errors="coerce").fillna(0.0).sum()) if not ob_df.empty else 0.0
    net_mtm = round(open_mtm_sum + realized_sum, 2)
    cap = float(st.session_state["nse_capital"])

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("NET EQUITY", f"₹{cap + net_mtm:,.2f}")
    m2.metric("OPEN MTM P&L", f"₹{open_mtm_sum:+,.2f}")
    m3.metric("REALIZED P&L", f"₹{realized_sum:+,.2f}")
    m4.metric("NET MTM P&L", f"₹{net_mtm:+,.2f}")

    hdr_o1, hdr_o2 = st.columns([3.5, 1.0], vertical_alignment="center")
    with hdr_o1:
        st.markdown(f"#### 🟢 Open NSE Positions ({len(open_df)})")
    with hdr_o2:
        if not open_df.empty:
            if st.button("🛑 Square Off All", key="ob_nse_sq_all", width="stretch"):
                for _, op in open_df.iterrows():
                    cur_q = int(op["Net Lots"])
                    sq_side = "SELL" if cur_q > 0 else "BUY"
                    sq_lots = abs(cur_q)
                    lp = float(op["Live LTP"])
                    lot_s = int(op["Lot Size"])
                    realized = calc_realized_pnl(cur_q, float(op["Avg Entry"]), 0, lp, lot_s)
                    apply_nse_leg_order(op["state_key"], int(op["Strike"]), op["Type"], 0, 0.0, lp)
                    log_nse_order(op["Symbol"], op["Expiry"], int(op["Strike"]), op["Type"], sq_side, "SQUARE OFF", sq_lots, lot_s, lp, "FULL EXIT", realized)
                st.rerun(scope="app")

    if not open_df.empty:
        st.dataframe(open_df.drop(columns=["state_key"]), width="stretch", hide_index=True)
    else:
        st.info("No open NSE positions.")

    st.markdown(f"#### 📜 NSE Orderbook ({len(ob_df)})")
    if not ob_df.empty:
        st.dataframe(ob_df, width="stretch", hide_index=True, height=360)
        if st.button("🗑️ Clear NSE Orderbook"):
            st.session_state["nse_orderbook"] = []
            st.rerun()
