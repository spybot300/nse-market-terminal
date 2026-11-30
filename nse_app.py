import datetime
import hmac
from pathlib import Path
import time
from zoneinfo import ZoneInfo
import pandas as pd
import streamlit as st
from nse import NSE

IST = ZoneInfo("Asia/Kolkata")


def now_ist() -> datetime.datetime:
    return datetime.datetime.now(IST)


st.set_page_config(
    page_title="NSE Terminal | Live Chain, Delta & Orderbook",
    page_icon="🇮🇳",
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


@st.cache_data(ttl=4)
def fetch_nse_chain(symbol: str, selected_expiry: str):
    try:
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
    st.session_state["nse_orderbook"].insert(0, {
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
    })
    st.session_state["nse_last_sym"] = symbol
    st.session_state["nse_last_exp"] = expiry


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


# Session Defaults
st.session_state.setdefault("nse_tab", "NSE Live")
st.session_state.setdefault("nse_orderbook", [])
st.session_state.setdefault("nse_capital", 1000000.0)
st.session_state.setdefault("nse_ticket", None)
st.session_state.setdefault("nse_skip_reconcile", False)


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


# Top Nav
nav_cols = st.columns([1.5, 0.9, 1.1, 1.3, 4.2, 1.0], vertical_alignment="center")
with nav_cols[0]:
    st.markdown('<div class="brand-title">🇮🇳 NSE TERMINAL</div>', unsafe_allow_html=True)
for idx, t_name in enumerate(["NSE Live", "Delta Calculation", "Orderbook"]):
    with nav_cols[idx + 1]:
        if st.session_state["nse_tab"] == t_name:
            st.markdown('<div class="active-tab-marker"></div>', unsafe_allow_html=True)
        lbl = f"Orderbook ({len(st.session_state['nse_orderbook'])})" if (t_name == "Orderbook" and st.session_state["nse_orderbook"]) else t_name
        if st.button(lbl, key=f"top_tab_nse_{t_name}", width="stretch"):
            st.session_state["nse_tab"] = t_name
            st.session_state["nse_ticket"] = None
            st.rerun()
with nav_cols[5]:
    if st.button("🔄 REFRESH", key="nse_hdr_ref", width="stretch"):
        st.cache_data.clear()
        st.rerun()

st.markdown('<div class="nav-divider"></div>', unsafe_allow_html=True)

active_tab = st.session_state["nse_tab"]
modal_open = st.session_state.get("nse_ticket") is not None

c1, c2, c3, c4, c5 = st.columns([1.0, 1.0, 0.9, 1.2, 2.9], vertical_alignment="bottom")
with c1:
    strike_cnt = st.selectbox("Strikes (±)", [3, 5, 7, 10], index=1)
with c2:
    st.markdown('<div class="ctrl-micro-label">Stream</div>', unsafe_allow_html=True)
    auto_stream = st.toggle("Auto-Refresh", value=True)
with c3:
    refresh_sec = st.selectbox("Interval (s)", [2, 3, 5, 10, 15], index=2)
with c4:
    st.markdown('<div class="ctrl-micro-label">IST Clock</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="status-pill">🟢 {now_ist().strftime("%H:%M:%S")} IST</div>', unsafe_allow_html=True)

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
        m5.metric("PCR", f"{pcr:.2f}")
        m6.metric("MAX PAIN", f"{mp:,}")

        strikes = [atm + i * step for i in range(-strike_cnt, strike_cnt + 1)] if atm else sorted(d["strikes_map"].keys())[:11]
        rows = []
        for s in strikes:
            item = d["strikes_map"].get(s, {})
            ce, pe = item.get("CE", {}), item.get("PE", {})
            rows.append({
                "CE OI": ce.get("openInterest", 0),
                "CE CHG": direct_price_change(ce),
                "CE LTP": ce.get("lastPrice", 0.0),
                "STRIKE": s,
                "PE LTP": pe.get("lastPrice", 0.0),
                "PE CHG": direct_price_change(pe),
                "PE OI": pe.get("openInterest", 0),
            })
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True, height=490)

    render_nse_live_view()

elif active_tab == "Delta Calculation":
    nse_keys = list(NSE_INDICES.keys())
    pref_sym = st.session_state.get("nse_last_sym") if st.session_state.get("nse_last_sym") in nse_keys else "NIFTY"
    if "nse_delta_sym" not in st.session_state:
        st.session_state["nse_delta_sym"] = pref_sym

    with c5:
        d1, d2, d3 = st.columns([1.0, 1.3, 0.7], vertical_alignment="bottom")
        with d1:
            delta_sym = st.selectbox("Symbol", nse_keys, key="nse_delta_sym")
        chain_init = fetch_nse_chain(delta_sym, "AUTO")
        exp_opts = chain_init["expiries"] if (chain_init.get("ok") and chain_init.get("expiries")) else ["01-Dec-2026"]
        with d2:
            delta_exp = st.selectbox("Expiry", exp_opts, index=0, key=f"nse_delta_exp_{delta_sym}")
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
        _, atm_b, lmap = get_nse_ltp_map([])
        strikes = [atm_b + i * step_val for i in range(-strike_cnt, strike_cnt + 1)]
        _, _, lmap = get_nse_ltp_map(strikes)
        init_df = pd.DataFrame([
            {"CE Qty": 0, "CE Entry": 0.0, "CE LTP": lmap.get(s, (0.0, 0.0))[0], "STRIKE": s, "PE LTP": lmap.get(s, (0.0, 0.0))[1], "PE Entry": 0.0, "PE Qty": 0}
            for s in strikes
        ])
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

else:
    ob_df = pd.DataFrame(st.session_state["nse_orderbook"])
    open_rows = []
    open_mtm_sum = 0.0
    for k, val in st.session_state.items():
        if k.startswith("nse_delta_df_") and isinstance(val, pd.DataFrame):
            parts = k.replace("nse_delta_df_", "", 1).split("_", 1)
            sym, exp = parts[0], (parts[1] if len(parts) > 1 else "")
            lot_s = int(st.session_state.get(f"nse_lot_{sym}", NSE_INDICES.get(sym, {}).get("lot", 65)))
            for _, r in val.iterrows():
                s_i = int(round(float(r["STRIKE"])))
                for ot, qc, ec, lc in (("CE", "CE Qty", "CE Entry", "CE LTP"), ("PE", "PE Qty", "PE Entry", "PE LTP")):
                    nq = int(r.get(qc) or 0)
                    if nq != 0:
                        ae, ll = float(r.get(ec) or 0.0), float(r.get(lc) or 0.0)
                        mtm = round((ll - ae) * nq * lot_s, 2)
                        open_mtm_sum += mtm
                        open_rows.append({"Symbol": sym, "Expiry": exp, "Strike": s_i, "Type": ot, "Side": "BUY" if nq > 0 else "SELL", "Net Lots": nq, "Avg Entry": ae, "Live LTP": ll, "Open MTM (₹)": mtm})

    realized_sum = float(pd.to_numeric(ob_df["Realized P&L"], errors="coerce").fillna(0.0).sum()) if not ob_df.empty else 0.0
    net_mtm = round(open_mtm_sum + realized_sum, 2)
    cap = float(st.session_state["nse_capital"])
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("NET EQUITY", f"₹{cap + net_mtm:,.2f}")
    m2.metric("OPEN MTM P&L", f"₹{open_mtm_sum:+,.2f}")
    m3.metric("REALIZED P&L", f"₹{realized_sum:+,.2f}")
    m4.metric("NET MTM P&L", f"₹{net_mtm:+,.2f}")

    st.markdown(f"#### 🟢 Open NSE Positions ({len(open_rows)})")
    if open_rows:
        st.dataframe(pd.DataFrame(open_rows), width="stretch", hide_index=True)
    else:
        st.info("No open NSE positions.")

    st.markdown(f"#### 📜 NSE Orderbook ({len(ob_df)})")
    if not ob_df.empty:
        st.dataframe(ob_df, width="stretch", hide_index=True, height=360)
        if st.button("🗑️ Clear NSE Orderbook"):
            st.session_state["nse_orderbook"] = []
            st.rerun()
