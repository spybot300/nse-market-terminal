import datetime
import hmac
import json
import random
import re
import string
import threading
import time
from pathlib import Path
from zoneinfo import ZoneInfo
import pandas as pd
import requests
import streamlit as st
from nse import NSE
from websocket import WebSocketApp

# --- IST Timezone Helper (Fixes UTC server clock on Streamlit Cloud) ---
IST = ZoneInfo("Asia/Kolkata")

def now_ist() -> datetime.datetime:
    return datetime.datetime.now(IST)

# --- Page Config (Collapsed sidebar + Wide layout) ---
st.set_page_config(
    page_title="Market Terminal | NSE & MCX Live",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# --- 1. FLUSH PENDING WIDGET SYNCS AT THE VERY TOP (BEFORE ANY WIDGET RENDERS) ---
if "pending_widget_sync" in st.session_state:
    _pending = st.session_state.pop("pending_widget_sync", {})
    for _wk, _wv in _pending.items():
        st.session_state[_wk] = _wv

# --- Password Gate (Uses st.secrets["APP_PASSWORD"] on Cloud) ---
def check_password():
    secret_pwd = ""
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

# --- Responsive Device Layout + Precision Terminal CSS ---
st.markdown(
    """
    <style>
    /* Hide left sidebar & collapse control completely */
    section[data-testid="stSidebar"],
    button[kind="header"],
    div[data-testid="collapsedControl"] {
        display: none !important;
    }

    /* Main dark background & responsive container padding */
    .stApp {
        background-color: #0E1726;
        color: #E2E8F0;
    }
    .block-container {
        padding-top: 2.5rem !important;
        padding-bottom: 3.2rem !important;
        padding-left: 1.5rem !important;
        padding-right: 1.5rem !important;
        max-width: 100% !important;
    }

    /* Vertically center every column inside horizontal blocks */
    div[data-testid="stHorizontalBlock"] {
        align-items: center !important;
    }

    /* Remove + / - stepper buttons from all st.number_input widgets */
    div[data-testid="stNumberInput"] button[aria-label="Increment value"],
    div[data-testid="stNumberInput"] button[aria-label="Decrement value"],
    div[data-testid="stNumberInput"] div[data-testid="stNumberInputStepDown"],
    div[data-testid="stNumberInput"] div[data-testid="stNumberInputStepUp"] {
        display: none !important;
    }
    div[data-testid="stNumberInput"] input {
        text-align: right;
    }

    /* Top Header Brand Title */
    .brand-title {
        font-size: 1.05rem;
        font-weight: 800;
        letter-spacing: 0.5px;
        color: #F8FAFC;
        height: 40px;
        display: flex;
        align-items: center;
        white-space: nowrap;
    }

    /* Flat Borderless Top Navigation Tabs */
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
        padding: 0 4px !important;
        white-space: nowrap !important;
        box-shadow: none !important;
        transition: color 0.15s ease, border-color 0.15s ease;
    }
    div[class*="st-key-top_tab_"] button:hover {
        color: #F8FAFC !important;
        border-bottom: 3px solid #475569 !important;
        background: transparent !important;
    }

    /* Active Tab Gold Underline */
    div[data-testid="stColumn"]:has(.active-tab-marker) div[class*="st-key-top_tab_"] button {
        color: #F59E0B !important;
        border-bottom: 3px solid #F59E0B !important;
        font-weight: 700 !important;
    }

    /* Uniform 40px height for right-side header buttons & popovers */
    div[class*="st-key-hdr_"] button,
    div[data-testid="stPopover"] > button {
        height: 40px !important;
        min-height: 40px !important;
        border-radius: 8px !important;
        background-color: #162238 !important;
        border: 1px solid #2D4263 !important;
        color: #E2E8F0 !important;
        font-size: 0.84rem !important;
        font-weight: 600 !important;
        white-space: nowrap !important;
    }

    /* Uniform 40px status pill */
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
        gap: 6px;
        white-space: nowrap;
    }

    /* Micro-label above non-selectbox controls */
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

    /* Compact Row B (Buy) & S (Sell) Buttons */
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
    div[class*="st-key-btn_buy_"] button:hover {
        background-color: #15803D !important;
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
    div[class*="st-key-btn_sell_"] button:hover {
        background-color: #B91C1C !important;
    }

    /* Exit All Square-Off Button Inside Place Order Modal */
    div[class*="st-key-tkt_exit_all_"] button {
        background-color: #B45309 !important;
        border: 1.5px solid #F59E0B !important;
        color: #FFFFFF !important;
        font-weight: 800 !important;
    }
    div[class*="st-key-tkt_exit_all_"] button:hover {
        background-color: #92400E !important;
    }

    /* Strike Cell Pill inside Combined Ladder */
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

    /* Equal-Height Metric Cards */
    div[data-testid="stMetric"] {
        background-color: #152036;
        border: 1px solid #263859;
        border-radius: 8px;
        padding: 12px 16px;
        height: 104px !important;
        min-height: 104px !important;
        display: flex;
        flex-direction: column;
        justify-content: center;
    }
    div[data-testid="stMetricLabel"] {
        color: #94A3B8 !important;
        font-size: 0.78rem !important;
        margin-bottom: 2px !important;
    }
    div[data-testid="stMetricValue"] {
        color: #F8FAFC !important;
        font-size: 1.32rem !important;
        line-height: 1.2 !important;
    }
    div[data-testid="stMetricDelta"] {
        margin-top: 2px !important;
    }

    /* Compact Small Summary Boxes (54px height) */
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
        letter-spacing: 0.4px;
        opacity: 0.88;
        line-height: 1.1;
    }
    .summary-card-val {
        font-size: 1.05rem;
        font-weight: 800;
        line-height: 1.2;
    }
    .ce-total-box {
        background: linear-gradient(90deg, #065F46 0%, #10B981 100%);
        border: 1.5px solid #3B82F6;
        color: #FFFFFF;
    }
    .pe-total-box {
        background: linear-gradient(90deg, #991B1B 0%, #EF4444 100%);
        border: 1.5px solid #EF4444;
        color: #FFFFFF;
    }
    .net-diff-box {
        background-color: #152036;
        border: 1.5px solid #38BDF8;
        color: #F8FAFC;
    }
    .delta-pct-box {
        background-color: #000000;
        border: 1.5px solid #F59E0B;
        color: #FDE68A;
    }
    .mtm-pos-box {
        background-color: #0B2E22;
        border: 1.5px solid #22C55E;
        color: #4ADE80;
    }
    .mtm-neg-box {
        background-color: #321218;
        border: 1.5px solid #EF4444;
        color: #F87171;
    }

    /* Order Ticket Modal Top Split Cards */
    .ticket-sell-card {
        background: linear-gradient(180deg, #3F151D 0%, #2B1016 100%);
        border-radius: 8px;
        padding: 10px 14px;
        text-align: left;
    }
    .ticket-buy-card {
        background: linear-gradient(180deg, #132F54 0%, #0F2340 100%);
        border-radius: 8px;
        padding: 10px 14px;
        text-align: right;
    }
    .ticket-info-box {
        background-color: #162238;
        border: 1px solid #2D4263;
        border-radius: 8px;
        padding: 10px 14px;
        margin: 8px 0;
        font-size: 0.86rem;
    }

    /* --- AUTO RESOLUTION: TABLET (<= 1199px) --- */
    @media (max-width: 1199px) {
        .block-container {
            padding-left: 1.0rem !important;
            padding-right: 1.0rem !important;
        }
        div[data-testid="stMetricValue"] {
            font-size: 1.12rem !important;
        }
    }

    /* --- AUTO RESOLUTION: MOBILE VIEWPORTS (<= 768px) --- */
    @media (max-width: 768px) {
        .block-container {
            padding-top: 0.65rem !important;
            padding-bottom: 2.5rem !important;
            padding-left: 0.65rem !important;
            padding-right: 0.65rem !important;
        }
        .brand-title {
            font-size: 0.92rem;
            height: 34px;
        }
        div[class*="st-key-top_tab_"] button {
            font-size: 0.78rem !important;
            height: 34px !important;
            min-height: 34px !important;
        }
        .status-pill {
            height: 34px;
            font-size: 0.74rem;
            padding: 0 7px;
        }
        div[data-testid="stMetric"] {
            height: 82px !important;
            min-height: 82px !important;
            padding: 8px 10px;
        }
        div[data-testid="stMetricValue"] {
            font-size: 1.0rem !important;
        }
        .summary-card {
            height: 48px;
            padding: 4px 8px;
        }
        .summary-card-val {
            font-size: 0.92rem;
        }
        .ladder-strike-cell, .ladder-strike-atm, .ladder-val-cell {
            height: 28px;
            font-size: 0.76rem;
            padding: 0 5px;
        }
        div[class*="st-key-btn_buy_"] button,
        div[class*="st-key-btn_sell_"] button {
            height: 28px !important;
            min-height: 28px !important;
            font-size: 0.72rem !important;
        }
    }
    </style>
    """,
    unsafe_allow_html=True,
)

DATA_DIR = Path("/tmp/nse_cache")
DATA_DIR.mkdir(exist_ok=True)

NSE_INDICES = {
    "NIFTY": {
        "step": 50,
        "lot": 65,
        "tv_spot": "NSE:NIFTY",
        "tv_fut": "NSE:NIFTY1!",
        "tv_opt": "NSE:NIFTY",
        "exp_map": {
            "01-Dec-2026": "261201",
            "08-Dec-2026": "261208",
            "15-Dec-2026": "261215",
            "22-Dec-2026": "261222",
            "29-Dec-2026": "261229",
        },
    },
    "BANKNIFTY": {
        "step": 100,
        "lot": 30,
        "tv_spot": "NSE:BANKNIFTY",
        "tv_fut": "NSE:BANKNIFTY1!",
        "tv_opt": "NSE:BANKNIFTY",
        "exp_map": {
            "30-Dec-2026": "261230",
            "27-Jan-2027": "270127",
            "24-Feb-2027": "270224",
        },
    },
    "FINNIFTY": {
        "step": 50,
        "lot": 65,
        "tv_spot": "NSE:FINNIFTY",
        "tv_fut": "NSE:FINNIFTY1!",
        "tv_opt": "NSE:FINNIFTY",
        "exp_map": {
            "29-Dec-2026": "261229",
            "26-Jan-2027": "270126",
        },
    },
}

# Active MCX Option Contracts for Dec 2026 / Jan-Feb 2027
MCX_COMMODITIES = {
    "GOLD (MCX)": {"root": "GOLD", "fut": "MCX:GOLD1!", "step": 1000, "lot": 100, "fallback_prefix": "MCX:GOLDG2027"},
    "GOLDM (MCX)": {"root": "GOLDM", "fut": "MCX:GOLDM1!", "step": 500, "lot": 10, "fallback_prefix": "MCX:GOLDMF2027"},
    "SILVER (MCX)": {"root": "SILVER", "fut": "MCX:SILVER1!", "step": 1000, "lot": 30, "fallback_prefix": "MCX:SILVERH2027"},
    "SILVERM (MCX)": {"root": "SILVERM", "fut": "MCX:SILVERM1!", "step": 1000, "lot": 5, "fallback_prefix": "MCX:SILVERMG2027"},
    "CRUDEOIL (MCX)": {"root": "CRUDEOIL", "fut": "MCX:CRUDEOIL1!", "step": 50, "lot": 100, "fallback_prefix": "MCX:CRUDEOILF2027"},
    "NATURALGAS (MCX)": {"root": "NATURALGAS", "fut": "MCX:NATURALGAS1!", "step": 5, "lot": 1250, "fallback_prefix": "MCX:NATURALGASF2027"},
}

DELTA_INSTRUMENTS = {
    "NIFTY": {"source": "NSE", "sym": "NIFTY", "root": "NIFTY", "step": 50, "lot": 65, "short_margin": 115000.0, "tv_ref": "NSE:NIFTY1!", "tv_opt": "NSE:NIFTY", "exp_map": NSE_INDICES["NIFTY"]["exp_map"]},
    "BANKNIFTY": {"source": "NSE", "sym": "BANKNIFTY", "root": "BANKNIFTY", "step": 100, "lot": 30, "short_margin": 135000.0, "tv_ref": "NSE:BANKNIFTY1!", "tv_opt": "NSE:BANKNIFTY", "exp_map": NSE_INDICES["BANKNIFTY"]["exp_map"]},
    "FINNIFTY": {"source": "NSE", "sym": "FINNIFTY", "root": "FINNIFTY", "step": 50, "lot": 65, "short_margin": 105000.0, "tv_ref": "NSE:FINNIFTY1!", "tv_opt": "NSE:FINNIFTY", "exp_map": NSE_INDICES["FINNIFTY"]["exp_map"]},
    "GOLD": {"source": "MCX", "sym": "GOLD", "root": "GOLD", "step": 1000, "lot": 100, "short_margin": 180000.0, "tv_ref": "MCX:GOLD1!", "tv_opt": "MCX:GOLDG2027", "exp_map": {"MCX:GOLDG2027": "MCX:GOLDG2027"}},
    "GOLDM": {"source": "MCX", "sym": "GOLDM", "root": "GOLDM", "step": 500, "lot": 10, "short_margin": 20000.0, "tv_ref": "MCX:GOLDM1!", "tv_opt": "MCX:GOLDMF2027", "exp_map": {"MCX:GOLDMF2027": "MCX:GOLDMF2027"}},
    "SILVER": {"source": "MCX", "sym": "SILVER", "root": "SILVER", "step": 1000, "lot": 30, "short_margin": 195000.0, "tv_ref": "MCX:SILVER1!", "tv_opt": "MCX:SILVERH2027", "exp_map": {"MCX:SILVERH2027": "MCX:SILVERH2027"}},
    "SILVERM": {"source": "MCX", "sym": "SILVERM", "root": "SILVERM", "step": 1000, "lot": 5, "short_margin": 35000.0, "tv_ref": "MCX:SILVERM1!", "tv_opt": "MCX:SILVERMG2027", "exp_map": {"MCX:SILVERMG2027": "MCX:SILVERMG2027"}},
    "CRUDEOIL": {"source": "MCX", "sym": "CRUDEOIL", "root": "CRUDEOIL", "step": 50, "lot": 100, "short_margin": 95000.0, "tv_ref": "MCX:CRUDEOIL1!", "tv_opt": "MCX:CRUDEOILF2027", "exp_map": {"MCX:CRUDEOILF2027": "MCX:CRUDEOILF2027"}},
    "NATURALGAS": {"source": "MCX", "sym": "NATURALGAS", "root": "NATURALGAS", "step": 5, "lot": 1250, "short_margin": 85000.0, "tv_ref": "MCX:NATURALGAS1!", "tv_opt": "MCX:NATURALGASF2027", "exp_map": {"MCX:NATURALGASF2027": "MCX:NATURALGASF2027"}},
}

@st.cache_data(ttl=900)
def discover_tv_mcx_prefixes(root_symbol: str, approx_price: float = 0.0):
    prefixes = {}
    strikes_found = []
    raw_matches = []

    queries = [f"MCX:{root_symbol}", root_symbol]
    if approx_price > 0:
        hint = int(round(approx_price / 100) * 100) if approx_price > 1000 else int(round(approx_price))
        queries.append(f"{root_symbol} {hint}")

    pat = re.compile(rf"^({re.escape(root_symbol)}[A-Z0-9]+?)([CP])(\d+(?:\.\d+)?)$")

    for q_text in queries:
        for s_type in ("options", "undefined"):
            try:
                url = (
                    f"https://symbol-search.tradingview.com/symbol_search/v3/"
                    f"?text={requests.utils.quote(q_text)}&hl=0&exchange=MCX&lang=en&search_type={s_type}&domain=production"
                )
                resp = requests.get(
                    url,
                    headers={"Origin": "https://www.tradingview.com", "User-Agent": "Mozilla/5.0"},
                    timeout=8,
                )
                data = resp.json()
                items = data.get("symbols", []) if isinstance(data, dict) else data
                for it in items:
                    sym = str(it.get("symbol", "")).replace("<em>", "").replace("</em>", "")
                    desc = str(it.get("description", "")).replace("<em>", "").replace("</em>", "")
                    m = pat.match(sym)
                    if m:
                        pref = f"MCX:{m.group(1)}"
                        if "2025" in pref:
                            continue
                        label = f"{pref} ({desc})" if desc else pref
                        prefixes[pref] = label
                        strikes_found.append(float(m.group(3)))
                        if len(raw_matches) < 6:
                            raw_matches.append(f"MCX:{sym}")
            except Exception:
                pass

    inferred_step = None
    uniq_s = sorted(set(strikes_found))
    if len(uniq_s) >= 2:
        diffs = [round(uniq_s[i + 1] - uniq_s[i], 2) for i in range(len(uniq_s) - 1) if (uniq_s[i + 1] - uniq_s[i]) > 0]
        if diffs:
            inferred_step = int(min(diffs)) if min(diffs).is_integer() else min(diffs)

    return prefixes, inferred_step, raw_matches

def nse_date_to_yymmdd(date_str: str) -> str:
    for fmt in ("%d-%b-%Y", "%d-%B-%Y", "%Y-%m-%d"):
        try:
            dt = datetime.datetime.strptime(date_str.strip(), fmt)
            return dt.strftime("%y%m%d")
        except Exception:
            pass
    return "261201"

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
    initial_symbols = {cfg["fut"] for cfg in MCX_COMMODITIES.values()} | {"NSE:NIFTY1!", "NSE:BANKNIFTY1!", "NSE:NIFTY", "NSE:BANKNIFTY"}
    store = {
        "quotes": {},
        "invalid": set(),
        "desired": set(initial_symbols),
        "subscribed": set(),
        "ws": None,
        "session": "",
        "connected": False,
        "last_tick_ts": 0.0,
        "last_error": "",
        "auth_status": "Connected" if auth_token != "unauthorized_user_token" else "Guest Stream",
    }

    def gen_session():
        return "qs_" + "".join(random.choices(string.ascii_lowercase + string.digits, k=12))

    def send_msg(ws, func, args):
        payload = json.dumps({"m": func, "p": args}, separators=(",", ":"))
        ws.send(f"~m~{len(payload)}~m~{payload}")

    def worker():
        while True:
            try:
                sess = gen_session()
                store["session"] = sess
                store["subscribed"] = set()
                store["connected"] = False

                def on_open(ws):
                    store["ws"] = ws
                    store["connected"] = True
                    store["last_tick_ts"] = time.time()
                    store["last_error"] = ""
                    send_msg(ws, "set_auth_token", [auth_token])
                    send_msg(ws, "quote_create_session", [sess])
                    send_msg(
                        ws,
                        "quote_set_fields",
                        [sess, "lp", "ch", "chp", "volume", "open_price", "high_price", "low_price", "prev_close_price"],
                    )
                    syms = list(store["desired"])
                    if syms:
                        send_msg(ws, "quote_add_symbols", [sess] + syms)
                        store["subscribed"].update(syms)

                def on_message(ws, message):
                    store["last_tick_ts"] = time.time()
                    if "~h~" in message:
                        ws.send(message)
                        return
                    for part in re.split(r"~m~\d+~m~", message):
                        if not part:
                            continue
                        try:
                            obj = json.loads(part)
                            m_type = obj.get("m")
                            if m_type == "qsd":
                                p = obj.get("p", [])
                                if len(p) >= 2 and isinstance(p[1], dict):
                                    sym = p[1].get("n")
                                    status = p[1].get("s")
                                    vals = p[1].get("v", {})
                                    if sym:
                                        if status == "error":
                                            store["invalid"].add(sym)
                                        else:
                                            store["invalid"].discard(sym)
                                            store["quotes"].setdefault(sym, {}).update(vals)
                            elif m_type == "protocol_error":
                                store["last_error"] = str(obj.get("p", ""))
                        except Exception:
                            pass

                def on_error(ws, err):
                    store["last_error"] = str(err)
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
            except Exception as e:
                store["last_error"] = str(e)
            time.sleep(1.5)

    threading.Thread(target=worker, daemon=True).start()
    return store

def ensure_tv_subscriptions(store, tickers):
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
                chunk = missing[i:i + 30]
                payload = json.dumps({"m": "quote_add_symbols", "p": [sess] + chunk}, separators=(",", ":"))
                ws.send(f"~m~{len(payload)}~m~{payload}")
                store["subscribed"].update(chunk)
        except Exception:
            store["subscribed"].clear()

@st.cache_data(ttl=4)
def fetch_nse_api_chain(symbol: str, selected_expiry: str):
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

        if tot_ce == 0 and isinstance(filtered.get("CE"), dict):
            tot_ce = filtered["CE"].get("totOI", 0) or 0
        if tot_pe == 0 and isinstance(filtered.get("PE"), dict):
            tot_pe = filtered["PE"].get("totOI", 0) or 0

        return {"ok": True, "spot": spot, "expiries": exps[:8], "active_exp": active_exp, "strikes_map": strikes_map, "tot_ce": tot_ce, "tot_pe": tot_pe}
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

# --- Safe Queue-Based Widget Sync Helper ---
def queue_ladder_widget_sync(state_key: str, df: pd.DataFrame):
    pending = st.session_state.setdefault("pending_widget_sync", {})
    for _, r in df.iterrows():
        if pd.notna(r["STRIKE"]):
            s_int = int(round(float(r["STRIKE"])))
            pending[f"inp_ceq_{state_key}_{s_int}"] = int(r["CE Qty"] or 0)
            pending[f"inp_cee_{state_key}_{s_int}"] = float(r["CE Entry"] or 0.0)
            pending[f"inp_peq_{state_key}_{s_int}"] = int(r["PE Qty"] or 0)
            pending[f"inp_pee_{state_key}_{s_int}"] = float(r["PE Entry"] or 0.0)

# --- Auto-Lock, Weighted Average Entry, Realized P&L & Orderbook Logging Engine ---
def classify_order_transition(prev_qty: int, new_qty: int):
    prev_q = int(prev_qty)
    new_q = int(new_qty)
    diff = new_q - prev_q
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

def compute_realized_pnl_for_transition(prev_qty: int, prev_entry: float, new_qty: int, exec_price: float, lot_size: int) -> float:
    prev_q = int(prev_qty)
    new_q = int(new_qty)
    p_ent = float(prev_entry or 0.0)
    px = float(exec_price or 0.0)
    if prev_q == 0 or p_ent <= 0 or px <= 0:
        return 0.0

    if (prev_q > 0 and new_q < 0) or (prev_q < 0 and new_q > 0):
        closed_lots = abs(prev_q)
    elif abs(new_q) < abs(prev_q):
        closed_lots = abs(prev_q) - abs(new_q)
    else:
        return 0.0

    if prev_q > 0:
        return round((px - p_ent) * closed_lots * int(lot_size), 2)
    else:
        return round((p_ent - px) * closed_lots * int(lot_size), 2)

def compute_updated_avg_entry(prev_qty: int, prev_entry: float, new_qty: int, edited_entry: float, exec_price: float) -> float:
    prev_q = int(prev_qty)
    new_q = int(new_qty)
    p_ent = float(prev_entry or 0.0)
    e_ent = float(edited_entry or 0.0)
    px = float(exec_price or 0.0)
    ref_px = px if px > 0 else (e_ent if e_ent > 0 else p_ent)

    if new_q == 0:
        return 0.0

    if abs(e_ent - p_ent) > 1e-6 and e_ent > 0:
        return round(e_ent, 2)

    if prev_q == 0:
        return round(ref_px, 2)

    if (prev_q > 0 and new_q < 0) or (prev_q < 0 and new_q > 0):
        return round(ref_px, 2)

    if new_q == prev_q:
        return round(p_ent if p_ent > 0 else ref_px, 2)

    old_abs = abs(prev_q)
    new_abs = abs(new_q)
    base_ent = p_ent if p_ent > 0 else ref_px

    if new_abs > old_abs:
        added_lots = new_abs - old_abs
        avg_px = ((old_abs * base_ent) + (added_lots * ref_px)) / new_abs
        return round(avg_px, 2)

    exited_lots = old_abs - new_abs
    eff_avg_px = ((old_abs * base_ent) - (exited_lots * ref_px)) / new_abs
    return round(eff_avg_px, 2)

def record_orderbook_entry(
    symbol: str,
    expiry: str,
    strike: int,
    opt_type: str,
    action: str,
    order_type: str,
    lots: int,
    lot_size: int,
    price: float,
    tag: str,
    realized_pnl: float = 0.0,
    sl_price: float = 0.0,
    tp_price: float = 0.0,
):
    if lots <= 0:
        return
    sl_tp_parts = []
    if sl_price > 0:
        sl_tp_parts.append(f"SL:{sl_price:.2f}")
    if tp_price > 0:
        sl_tp_parts.append(f"TP:{tp_price:.2f}")
    sl_tp_str = " | ".join(sl_tp_parts) if sl_tp_parts else "-"

    safe_realized = 0.0 if pd.isna(realized_pnl) else round(float(realized_pnl), 2)
    safe_price = 0.0 if pd.isna(price) else round(float(price), 2)

    entry = {
        "Order ID": f"ORD-{len(st.session_state['orderbook']) + 1001}",
        "Time": now_ist().strftime("%H:%M:%S"),
        "Symbol": symbol,
        "Expiry": expiry,
        "Strike": int(strike),
        "Type": opt_type,
        "Action": action,
        "Order Type": order_type,
        "Lots": int(lots),
        "Lot Size": int(lot_size),
        "Total Qty": int(lots) * int(lot_size),
        "Price": safe_price,
        "Value (₹)": round(safe_price * int(lots) * int(lot_size), 2),
        "Realized P&L": safe_realized,
        "SL / TP": sl_tp_str,
        "Tag": tag,
        "Status": "EXECUTED",
    }
    st.session_state["orderbook"].insert(0, entry)
    if symbol in DELTA_INSTRUMENTS:
        st.session_state["last_traded_sym"] = symbol
        st.session_state["last_traded_exp"] = expiry

def get_live_option_ltp(symbol: str, expiry_label: str, strike: int, opt_type: str) -> float:
    inst_cfg = DELTA_INSTRUMENTS.get(symbol)
    if not inst_cfg:
        return 0.0
    s_int = int(round(float(strike)))
    if inst_cfg["source"] == "NSE":
        chain = fetch_nse_api_chain(inst_cfg["sym"], expiry_label)
        if chain.get("ok"):
            leg = chain["strikes_map"].get(s_int, {}).get(opt_type, {})
            lp = float(leg.get("lastPrice") or 0.0)
            if lp > 0:
                return lp
        tv_exp = inst_cfg["exp_map"].get(expiry_label) or nse_date_to_yymmdd(expiry_label)
        tkr = f"{inst_cfg['tv_opt']}{tv_exp}{opt_type[0]}{s_int}"
    else:
        pref = expiry_label if expiry_label.startswith("MCX:") else inst_cfg["tv_opt"]
        tkr = f"{pref}{opt_type[0]}{s_int}"

    ensure_tv_subscriptions(tv_store, [tkr])
    q = tv_store["quotes"].get(tkr, {})
    return float(q.get("lp") or q.get("prev_close_price") or 0.0)

# --- Paper Trading Portfolio, Pending Limit/Stop & Auto SL/TP Engine ---
def apply_single_strike_order(
    state_key: str,
    strike: int,
    opt_type: str,
    new_signed_qty: int,
    new_avg_entry: float,
    exec_price: float,
):
    if state_key not in st.session_state:
        return
    df_target = st.session_state[state_key].copy()
    qty_col = "CE Qty" if opt_type == "CE" else "PE Qty"
    ent_col = "CE Entry" if opt_type == "CE" else "PE Entry"
    ltp_col = "CE LTP" if opt_type == "CE" else "PE LTP"

    for idx, r in df_target.iterrows():
        if pd.notna(r["STRIKE"]) and int(round(float(r["STRIKE"]))) == int(strike):
            df_target.at[idx, qty_col] = int(new_signed_qty)
            df_target.at[idx, ent_col] = float(new_avg_entry)
            if exec_price > 0:
                df_target.at[idx, ltp_col] = float(exec_price)
            break

    st.session_state[state_key] = df_target

    pending = st.session_state.setdefault("pending_widget_sync", {})
    if opt_type == "CE":
        pending[f"inp_ceq_{state_key}_{int(strike)}"] = int(new_signed_qty)
        pending[f"inp_cee_{state_key}_{int(strike)}"] = float(new_avg_entry)
    else:
        pending[f"inp_peq_{state_key}_{int(strike)}"] = int(new_signed_qty)
        pending[f"inp_pee_{state_key}_{int(strike)}"] = float(new_avg_entry)

    st.session_state["skip_inline_reconcile_once"] = True

def process_pending_and_sl_tp_triggers():
    still_pending = []
    for p_ord in st.session_state.get("pending_orders", []):
        cur_lp = get_live_option_ltp(p_ord["symbol"], p_ord["expiry"], p_ord["strike"], p_ord["opt_type"])
        if cur_lp <= 0:
            still_pending.append(p_ord)
            continue

        otype = p_ord["order_type"]
        side = p_ord["side"]
        trig = float(p_ord["trigger_price"])
        triggered = False

        if otype == "LIMIT":
            if (side == "BUY" and cur_lp <= trig) or (side == "SELL" and cur_lp >= trig):
                triggered = True
        elif otype == "STOP":
            if (side == "BUY" and cur_lp >= trig) or (side == "SELL" and cur_lp <= trig):
                triggered = True

        if triggered:
            s_key = p_ord["state_key"]
            s_int = int(p_ord["strike"])
            opt_t = p_ord["opt_type"]
            lot_sz = int(p_ord["lot_size"])
            cur_q, cur_e = 0, 0.0
            if s_key in st.session_state:
                df_s = st.session_state[s_key]
                match = df_s[df_s["STRIKE"] == s_int]
                if not match.empty:
                    cur_q = int(match.iloc[0]["CE Qty" if opt_t == "CE" else "PE Qty"] or 0)
                    cur_e = float(match.iloc[0]["CE Entry" if opt_t == "CE" else "PE Entry"] or 0.0)

            delta_q = int(p_ord["lots"]) if side == "BUY" else -int(p_ord["lots"])
            new_q = cur_q + delta_q
            _, _, tag = classify_order_transition(cur_q, new_q)
            new_avg = compute_updated_avg_entry(cur_q, cur_e, new_q, cur_e, trig)
            realized = compute_realized_pnl_for_transition(cur_q, cur_e, new_q, trig, lot_sz)

            apply_single_strike_order(s_key, s_int, opt_t, new_q, new_avg, trig)
            if new_q != 0 and (p_ord.get("sl_price", 0) > 0 or p_ord.get("tp_price", 0) > 0):
                st.session_state["active_sl_tp"][f"{s_key}_{s_int}_{opt_t}"] = {
                    "sl": float(p_ord.get("sl_price", 0.0)),
                    "tp": float(p_ord.get("tp_price", 0.0)),
                }
            record_orderbook_entry(
                symbol=p_ord["symbol"], expiry=p_ord["expiry"], strike=s_int, opt_type=opt_t,
                action=side, order_type=f"{otype} (FILLED)", lots=int(p_ord["lots"]), lot_size=lot_sz,
                price=trig, tag=tag or "LIMIT/STOP", realized_pnl=realized,
                sl_price=float(p_ord.get("sl_price", 0.0)), tp_price=float(p_ord.get("tp_price", 0.0)),
            )
            st.toast(f"Triggered {otype} {side} {p_ord['lots']} Lots {p_ord['symbol']} {s_int} {opt_t} @ ₹{trig:.2f}!", icon="⚡")
        else:
            still_pending.append(p_ord)

    st.session_state["pending_orders"] = still_pending

    sl_tp_map = st.session_state.get("active_sl_tp", {})
    for leg_key in list(sl_tp_map.keys()):
        rules = sl_tp_map[leg_key]
        sl_px = float(rules.get("sl") or 0.0)
        tp_px = float(rules.get("tp") or 0.0)
        if sl_px <= 0 and tp_px <= 0:
            continue

        parts = leg_key.rsplit("_", 2)
        if len(parts) != 3:
            continue
        s_key, s_str, opt_t = parts[0], parts[1], parts[2]
        s_int = int(s_str)
        if s_key not in st.session_state:
            continue

        df_s = st.session_state[s_key]
        match = df_s[df_s["STRIKE"] == s_int]
        if match.empty:
            continue

        cur_q = int(match.iloc[0]["CE Qty" if opt_t == "CE" else "PE Qty"] or 0)
        cur_e = float(match.iloc[0]["CE Entry" if opt_t == "CE" else "PE Entry"] or 0.0)
        if cur_q == 0:
            del sl_tp_map[leg_key]
            continue

        meta = s_key.replace("delta_combined_", "", 1).split("_", 1)
        sym, exp = meta[0], (meta[1] if len(meta) > 1 else "")
        lot_sz = int(st.session_state.get(f"delta_lot_{sym}", DELTA_INSTRUMENTS.get(sym, {}).get("lot", 1)))
        cur_lp = get_live_option_ltp(sym, exp, s_int, opt_t)
        if cur_lp <= 0:
            continue

        hit_reason = ""
        if cur_q > 0:
            if sl_px > 0 and cur_lp <= sl_px:
                hit_reason = "SL HIT"
            elif tp_px > 0 and cur_lp >= tp_px:
                hit_reason = "TP HIT"
        else:
            if sl_px > 0 and cur_lp >= sl_px:
                hit_reason = "SL HIT"
            elif tp_px > 0 and cur_lp <= tp_px:
                hit_reason = "TP HIT"

        if hit_reason:
            sq_side = "SELL" if cur_q > 0 else "BUY"
            sq_lots = abs(cur_q)
            realized = compute_realized_pnl_for_transition(cur_q, cur_e, 0, cur_lp, lot_sz)
            apply_single_strike_order(s_key, s_int, opt_t, 0, 0.0, cur_lp)
            record_orderbook_entry(
                symbol=sym, expiry=exp, strike=s_int, opt_type=opt_t,
                action=sq_side, order_type=hit_reason, lots=sq_lots, lot_size=lot_sz,
                price=cur_lp, tag="FULL EXIT", realized_pnl=realized,
            )
            del sl_tp_map[leg_key]
            st.toast(f"{hit_reason}: Squared off {sym} {s_int} {opt_t} @ ₹{cur_lp:.2f} (P&L: ₹{realized:+,.2f})", icon="🎯")

def collect_all_open_positions():
    open_rows = []
    total_open_mtm = 0.0
    total_used_margin = 0.0

    for k, val in st.session_state.items():
        if not (k.startswith("delta_combined_") and isinstance(val, pd.DataFrame)):
            continue
        meta = k.replace("delta_combined_", "", 1).split("_", 1)
        sym = meta[0]
        exp = meta[1] if len(meta) > 1 else ""
        inst_cfg = DELTA_INSTRUMENTS.get(sym, {})
        lot_sz = int(st.session_state.get(f"delta_lot_{sym}", inst_cfg.get("lot", 1)))
        short_margin_lot = float(inst_cfg.get("short_margin", 100000.0))

        for _, r in val.iterrows():
            if pd.isna(r.get("STRIKE")):
                continue
            s_int = int(round(float(r["STRIKE"])))
            for opt_t, q_col, e_col, l_col in (
                ("CE", "CE Qty", "CE Entry", "CE LTP"),
                ("PE", "PE Qty", "PE Entry", "PE LTP"),
            ):
                net_lots = int(r.get(q_col) or 0)
                if net_lots == 0:
                    continue
                avg_e = float(r.get(e_col) or 0.0)
                live_lp = get_live_option_ltp(sym, exp, s_int, opt_t)
                if live_lp <= 0:
                    live_lp = float(r.get(l_col) or avg_e)

                tot_qty = abs(net_lots) * lot_sz
                side_str = "BUY" if net_lots > 0 else "SELL"
                open_mtm = round((live_lp - avg_e) * net_lots * lot_sz, 2)
                total_open_mtm += open_mtm

                if net_lots > 0:
                    used_m = avg_e * tot_qty
                else:
                    used_m = short_margin_lot * abs(net_lots)
                total_used_margin += used_m

                sl_tp_info = st.session_state.get("active_sl_tp", {}).get(f"{k}_{s_int}_{opt_t}", {})
                sl_v = float(sl_tp_info.get("sl") or 0.0)
                tp_v = float(sl_tp_info.get("tp") or 0.0)
                sl_tp_lbl = " | ".join(([f"SL:{sl_v:.2f}"] if sl_v > 0 else []) + ([f"TP:{tp_v:.2f}"] if tp_v > 0 else [])) or "-"

                open_rows.append({
                    "state_key": k,
                    "Symbol": sym,
                    "Expiry": exp,
                    "Strike": s_int,
                    "Type": opt_t,
                    "Side": side_str,
                    "Net Lots": net_lots,
                    "Lot Size": lot_sz,
                    "Total Qty": tot_qty,
                    "Avg Entry": round(avg_e, 2),
                    "Live LTP": round(live_lp, 2),
                    "Margin Used (₹)": round(used_m, 2),
                    "SL / TP": sl_tp_lbl,
                    "Open MTM (₹)": open_mtm,
                })

    return pd.DataFrame(open_rows), round(total_open_mtm, 2), round(total_used_margin, 2)

def resolve_preferred_delta_target():
    """Returns (preferred_symbol, preferred_expiry) based on open trades or last traded symbol."""
    open_df, _, _ = collect_all_open_positions()
    last_sym = st.session_state.get("last_traded_sym")
    last_exp = st.session_state.get("last_traded_exp")

    if not open_df.empty:
        if last_sym and not open_df[open_df["Symbol"] == last_sym].empty:
            match_rows = open_df[open_df["Symbol"] == last_sym]
            return str(last_sym), str(match_rows.iloc[0]["Expiry"])
        first_open = open_df.iloc[0]
        return str(first_open["Symbol"]), str(first_open["Expiry"])

    if last_sym in DELTA_INSTRUMENTS:
        return str(last_sym), str(last_exp or "")

    saved_sym = st.session_state.get("saved_delta_sym")
    saved_exp = st.session_state.get("saved_delta_exp")
    if saved_sym in DELTA_INSTRUMENTS:
        return str(saved_sym), str(saved_exp or "")

    return "NIFTY", ""

# --- Session State Init ---
if "active_tab" not in st.session_state:
    st.session_state["active_tab"] = "NSE Live"
if "delta_presets" not in st.session_state:
    st.session_state["delta_presets"] = {}
if "orderbook" not in st.session_state:
    st.session_state["orderbook"] = []
if "pending_orders" not in st.session_state:
    st.session_state["pending_orders"] = []
if "active_sl_tp" not in st.session_state:
    st.session_state["active_sl_tp"] = {}
if "virtual_capital" not in st.session_state:
    st.session_state["virtual_capital"] = 1000000.0
if "order_ticket" not in st.session_state:
    st.session_state["order_ticket"] = None
if "skip_inline_reconcile_once" not in st.session_state:
    st.session_state["skip_inline_reconcile_once"] = False

secret_tv_id = ""
try:
    secret_tv_id = st.secrets.get("TV_SESSION_ID", "")
except Exception:
    pass
if "tv_session_val" not in st.session_state:
    st.session_state["tv_session_val"] = secret_tv_id

tv_store = get_tv_store(st.session_state["tv_session_val"])

# Evaluate any pending Limit/Stop orders & SL/TP triggers on every cycle
process_pending_and_sl_tp_triggers()

# =====================================================================
# TRADINGVIEW-STYLE ORDER TICKET MODAL (With Auto Square-Off "Exit All")
# =====================================================================
def close_order_ticket():
    st.session_state["order_ticket"] = None

@st.dialog("Place Paper Order", width="small", on_dismiss=close_order_ticket)
def show_order_ticket_modal():
    tkt = st.session_state.get("order_ticket")
    if not tkt:
        return

    tkt_id = tkt["id"]
    sym = tkt["symbol"]
    exp = tkt["expiry"]
    strike = int(tkt["strike"])
    opt_type = tkt["opt_type"]
    live_ltp = float(tkt["ltp"])
    lot_sz = int(tkt["lot_size"])
    state_key = tkt["state_key"]
    cur_signed_qty = int(tkt["cur_qty"])
    cur_entry = float(tkt["cur_entry"])

    st.markdown(f"### {sym} {strike:,} {opt_type} &nbsp;·&nbsp; `{exp}`")

    if cur_signed_qty != 0:
        pos_dir = "LONG (BUY)" if cur_signed_qty > 0 else "SHORT (SELL)"
        sq_side = "SELL" if cur_signed_qty > 0 else "BUY"
        sq_lots = abs(cur_signed_qty)
        open_mtm = (live_ltp - cur_entry) * cur_signed_qty * lot_sz if (live_ltp > 0 and cur_entry > 0) else 0.0

        st.markdown(
            f'<div class="ticket-info-box" style="border-color:#F59E0B;">'
            f'<div style="display:flex;justify-content:space-between;"><span>Open Position ({strike:,} {opt_type}):</span><b>{cur_signed_qty:+d} Lots ({pos_dir}) @ ₹{cur_entry:,.2f}</b></div>'
            f'<div style="display:flex;justify-content:space-between;"><span>Live Open MTM:</span><b style="color:{"#4ADE80" if open_mtm >= 0 else "#F87171"};">₹{open_mtm:+,.2f}</b></div>'
            f'</div>',
            unsafe_allow_html=True,
        )

        if st.button(
            f"🛑 EXIT ALL — Auto {sq_side} +{sq_lots} Lots @ Market (Square Off → 0)",
            key=f"tkt_exit_all_{tkt_id}",
            width="stretch",
        ):
            sq_px = live_ltp if live_ltp > 0 else cur_entry
            realized = compute_realized_pnl_for_transition(cur_signed_qty, cur_entry, 0, sq_px, lot_sz)

            apply_single_strike_order(state_key, strike, opt_type, 0, 0.0, sq_px)
            st.session_state["active_sl_tp"].pop(f"{state_key}_{strike}_{opt_type}", None)
            record_orderbook_entry(
                symbol=sym,
                expiry=exp,
                strike=strike,
                opt_type=opt_type,
                action=sq_side,
                order_type="EXIT ALL (MKT)",
                lots=int(sq_lots),
                lot_size=lot_sz,
                price=float(sq_px),
                tag="FULL EXIT",
                realized_pnl=realized,
            )
            st.session_state["order_ticket"] = None
            st.toast(f"Squared Off {strike:,} {opt_type} ({sq_side} {sq_lots} Lots @ ₹{sq_px:.2f}) | Realized: ₹{realized:+,.2f}", icon="🛑")
            st.rerun(scope="app")

        st.markdown("---")

    default_side_idx = 0 if tkt["side"] == "SELL" else 1
    chosen_side = st.radio(
        "Order Side",
        ["SELL", "BUY"],
        index=default_side_idx,
        horizontal=True,
        key=f"tkt_side_radio_{tkt_id}",
    )

    sc1, sc2 = st.columns(2)
    with sc1:
        sell_border = "2px solid #EF4444" if chosen_side == "SELL" else "1px solid #334155"
        st.markdown(
            f'<div class="ticket-sell-card" style="border:{sell_border};"><div style="color:#F87171;font-weight:700;font-size:0.82rem;">Sell (Short / Exit)</div>'
            f'<div style="color:#FFFFFF;font-weight:800;font-size:1.25rem;">{live_ltp:,.2f}</div></div>',
            unsafe_allow_html=True,
        )
    with sc2:
        buy_border = "2px solid #3B82F6" if chosen_side == "BUY" else "1px solid #334155"
        st.markdown(
            f'<div class="ticket-buy-card" style="border:{buy_border};"><div style="color:#60A5FA;font-weight:700;font-size:0.82rem;">Buy (Long / Cover)</div>'
            f'<div style="color:#FFFFFF;font-weight:800;font-size:1.25rem;">{live_ltp:,.2f}</div></div>',
            unsafe_allow_html=True,
        )

    order_type = st.radio("Order Type", ["Market", "Limit", "Stop"], horizontal=True, key=f"tkt_otype_{tkt_id}")

    c_lots, c_px = st.columns(2)
    with c_lots:
        default_lots = abs(cur_signed_qty) if ((cur_signed_qty < 0 and chosen_side == "BUY") or (cur_signed_qty > 0 and chosen_side == "SELL")) else 1
        order_lots = st.number_input("Lots", min_value=1, value=max(1, default_lots), step=1, key=f"tkt_lots_{tkt_id}")
    with c_px:
        if order_type == "Market":
            exec_px = st.number_input("Market LTP", value=max(live_ltp, 0.05), disabled=True, format="%.2f", key=f"tkt_mkt_px_{tkt_id}")
        else:
            exec_px = st.number_input(f"{order_type} Price", min_value=0.05, value=max(live_ltp, 0.05), step=0.05, format="%.2f", key=f"tkt_lmt_px_{tkt_id}")

    delta_signed = int(order_lots) if chosen_side == "BUY" else -int(order_lots)
    new_signed_qty = cur_signed_qty + delta_signed
    _, _, preview_tag = classify_order_transition(cur_signed_qty, new_signed_qty)
    preview_avg = compute_updated_avg_entry(cur_signed_qty, cur_entry, new_signed_qty, cur_entry, exec_px)
    preview_realized = compute_realized_pnl_for_transition(cur_signed_qty, cur_entry, new_signed_qty, exec_px, lot_sz)
    trade_val = float(exec_px) * int(order_lots) * lot_sz
    short_m_lot = float(DELTA_INSTRUMENTS.get(sym, {}).get("short_margin", 100000.0))
    req_margin = trade_val if chosen_side == "BUY" else (short_m_lot * int(order_lots))

    st.markdown(
        f"""
        <div class="ticket-info-box">
            <div style="display:flex;justify-content:space-between;"><span>Trade Value / Est. Margin:</span><b>₹{trade_val:,.2f} / ₹{req_margin:,.2f}</b></div>
            <div style="display:flex;justify-content:space-between;"><span>Total Qty ({order_lots} × {lot_sz}):</span><b>{order_lots * lot_sz:,}</b></div>
            <div style="display:flex;justify-content:space-between;"><span>Current → New Position:</span><b>{cur_signed_qty:+d} Lots → {new_signed_qty:+d} Lots ({preview_tag})</b></div>
            <div style="display:flex;justify-content:space-between;"><span>Resulting Avg Entry:</span><b>₹{preview_avg:,.2f}</b></div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.expander("Exits (Take Profit / Stop Loss)", expanded=False):
        tp_on = st.toggle("Take profit price", value=False, key=f"tkt_tp_on_{tkt_id}")
        tp_val = st.number_input("TP Price", min_value=0.05, value=round(max(live_ltp * 1.2, 0.10), 2), step=0.5, disabled=not tp_on, key=f"tkt_tp_val_{tkt_id}") if tp_on else 0.0
        sl_on = st.toggle("Stop loss price", value=False, key=f"tkt_sl_on_{tkt_id}")
        sl_val = st.number_input("SL Price", min_value=0.05, value=round(max(live_ltp * 0.8, 0.05), 2), step=0.5, disabled=not sl_on, key=f"tkt_sl_val_{tkt_id}") if sl_on else 0.0

    btn_label = f"{chosen_side} {order_lots} {sym} {strike:,} {opt_type} {order_type.upper()}"
    b_col1, b_col2 = st.columns([2.2, 1.0])
    with b_col1:
        submit_clicked = st.button(btn_label, type="primary", width="stretch", key=f"tkt_submit_{tkt_id}")
    with b_col2:
        cancel_clicked = st.button("Cancel", width="stretch", key=f"tkt_cancel_{tkt_id}")

    if cancel_clicked:
        st.session_state["order_ticket"] = None
        st.rerun(scope="app")

    if submit_clicked:
        if order_type == "Market":
            apply_single_strike_order(state_key, strike, opt_type, new_signed_qty, preview_avg, float(exec_px))
            if new_signed_qty == 0:
                st.session_state["active_sl_tp"].pop(f"{state_key}_{strike}_{opt_type}", None)
            elif sl_val > 0 or tp_val > 0:
                st.session_state["active_sl_tp"][f"{state_key}_{strike}_{opt_type}"] = {"sl": float(sl_val), "tp": float(tp_val)}

            record_orderbook_entry(
                symbol=sym,
                expiry=exp,
                strike=strike,
                opt_type=opt_type,
                action=chosen_side,
                order_type="MARKET",
                lots=int(order_lots),
                lot_size=lot_sz,
                price=float(exec_px),
                tag=preview_tag or "ORDER",
                realized_pnl=preview_realized,
                sl_price=float(sl_val),
                tp_price=float(tp_val),
            )
            st.toast(f"{chosen_side} {order_lots} Lots {sym} {strike} {opt_type} @ ₹{exec_px:.2f} executed!", icon="✅")
        else:
            st.session_state["pending_orders"].insert(0, {
                "pending_id": f"PND-{len(st.session_state['pending_orders']) + 501}",
                "time": now_ist().strftime("%H:%M:%S"),
                "state_key": state_key,
                "symbol": sym,
                "expiry": exp,
                "strike": strike,
                "opt_type": opt_type,
                "side": chosen_side,
                "order_type": order_type.upper(),
                "lots": int(order_lots),
                "lot_size": lot_sz,
                "trigger_price": round(float(exec_px), 2),
                "sl_price": float(sl_val),
                "tp_price": float(tp_val),
            })
            st.toast(f"{order_type.upper()} {chosen_side} {order_lots} Lots @ ₹{exec_px:.2f} queued in Pending Orders!", icon="⏳")

        st.session_state["order_ticket"] = None
        st.rerun(scope="app")

# =====================================================================
# ROW 1: UNIFORM TOP NAVIGATION BAR (5 Clickable Tabs + Zero Sidebar)
# =====================================================================
nav_cols = st.columns([1.35, 0.78, 0.78, 0.98, 1.15, 0.98, 0.17, 1.50, 0.9, 0.9], vertical_alignment="center")

with nav_cols[0]:
    st.markdown('<div class="brand-title">📈 MARKET TERMINAL</div>', unsafe_allow_html=True)

TABS = ["NSE Live", "MCX Live", "MCX Watchlist", "Delta Calculation", "Orderbook"]
for idx, tab_name in enumerate(TABS):
    with nav_cols[idx + 1]:
        is_active = st.session_state["active_tab"] == tab_name
        if is_active:
            st.markdown('<div class="active-tab-marker"></div>', unsafe_allow_html=True)
        label_txt = f"Orderbook ({len(st.session_state['orderbook'])})" if (tab_name == "Orderbook" and st.session_state["orderbook"]) else tab_name
        if st.button(label_txt, key=f"top_tab_{tab_name}", width="stretch"):
            st.session_state["active_tab"] = tab_name
            st.session_state["order_ticket"] = None
            st.rerun()

with nav_cols[7]:
    dot = "🟢" if tv_store["connected"] else "🟡"
    st.markdown(
        f'<div class="status-pill">{dot} TV Session: <b>{tv_store["auth_status"]}</b></div>',
        unsafe_allow_html=True,
    )

with nav_cols[8]:
    with st.popover("🔑 Session", width="stretch"):
        new_tv_id = st.text_input(
            "TradingView sessionid cookie",
            value=st.session_state["tv_session_val"],
            type="password",
            help="Auto-loaded from TV_SESSION_ID in Streamlit Secrets, or paste here.",
        )
        if st.button("Apply Session ID", type="primary", width="stretch"):
            st.session_state["tv_session_val"] = new_tv_id
            st.cache_resource.clear()
            st.rerun()
        if st.button("🔌 Reconnect Live Socket", width="stretch"):
            ws_obj = tv_store.get("ws")
            if ws_obj:
                try:
                    ws_obj.close()
                except Exception:
                    pass
            tv_store["connected"] = False
            tv_store["subscribed"].clear()
            st.toast("Reconnecting TradingView WebSocket...", icon="🔄")
            st.rerun()

with nav_cols[9]:
    if st.button("🔄 REFRESH", key="hdr_refresh", width="stretch"):
        st.cache_data.clear()
        st.rerun()

st.markdown('<div class="nav-divider"></div>', unsafe_allow_html=True)

# =====================================================================
# ROW 2: UNIFORM HORIZONTAL CONTROL STRIP (All Widgets 40px High)
# =====================================================================
active_tab = st.session_state["active_tab"]
modal_is_open = st.session_state.get("order_ticket") is not None

ctrl1, ctrl2, ctrl3, ctrl4, ctrl5 = st.columns([1.05, 1.05, 0.95, 1.15, 2.8], vertical_alignment="bottom")

with ctrl1:
    strike_cnt = st.selectbox("Strikes Around ATM (±)", [3, 5, 7, 10, 12], index=1)

with ctrl2:
    st.markdown('<div class="ctrl-micro-label">Stream Mode</div>', unsafe_allow_html=True)
    auto_stream = st.toggle("Auto-Refresh", value=True)

with ctrl3:
    default_idx = 2 if active_tab == "NSE Live" else 0
    refresh_sec = st.selectbox("Interval (sec)", [1, 2, 5, 10, 15], index=default_idx)

with ctrl4:
    st.markdown('<div class="ctrl-micro-label">Feed Status (IST)</div>', unsafe_allow_html=True)
    if modal_is_open:
        state_badge = "⏸️ Paused (Order Ticket)"
    elif auto_stream:
        state_badge = f"🟢 Live • {now_ist().strftime('%H:%M:%S')}"
    else:
        state_badge = "⏸️ Paused"
    st.markdown(f'<div class="status-pill">{state_badge}</div>', unsafe_allow_html=True)

# =====================================================================
# VIEW 1: NSE LIVE
# =====================================================================
if active_tab == "NSE Live":
    with ctrl5:
        s_col1, s_col2 = st.columns([1, 1], vertical_alignment="bottom")
        with s_col1:
            nse_sym = st.selectbox("Symbol", list(NSE_INDICES.keys()), index=0)
        init_data = fetch_nse_api_chain(nse_sym, "AUTO")
        with s_col2:
            exp_list = init_data["expiries"] if (init_data["ok"] and init_data["expiries"]) else list(NSE_INDICES[nse_sym]["exp_map"].keys())
            nse_exp = st.selectbox("Expiry", exp_list, index=0)

    if init_data["ok"]:
        @st.fragment(run_every=refresh_sec if auto_stream else None)
        def render_nse_api_terminal():
            now_str = now_ist().strftime("%H:%M:%S")
            data = fetch_nse_api_chain(nse_sym, nse_exp)
            if not data["ok"]:
                st.warning(f"NSE API Sync Warning: {data['error']}")
                return

            spot = data["spot"]
            step = NSE_INDICES[nse_sym]["step"]
            atm = int(round(float(spot) / step) * step) if spot else 0
            pcr = round(data["tot_pe"] / data["tot_ce"], 2) if data["tot_ce"] > 0 else 0
            max_pain = calculate_max_pain(data["strikes_map"])

            m1, m2, m3, m4, m5, m6 = st.columns(6)
            m1.metric("SPOT LTP", f"{spot:,.2f}", f"Sync {now_str} IST")
            m2.metric("ATM STRIKE", f"{atm:,}")
            m3.metric("TOTAL CE OI", f"{data['tot_ce']:,}")
            m4.metric("TOTAL PE OI", f"{data['tot_pe']:,}")
            m5.metric("PCR", f"{pcr:.2f}", "Bullish" if pcr >= 1 else "Bearish")
            m6.metric("MAX PAIN", f"{max_pain:,}")

            target_strikes = [atm + (i * step) for i in range(-strike_cnt, strike_cnt + 1)] if atm else sorted(data["strikes_map"].keys())[:11]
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
                    styles[6] = "background-color: #1B2A4A; font-weight: bold; color: #38BDF8"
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
                height=510,
            )

        render_nse_api_terminal()
    else:
        st.warning(f"NSE API blocked on cloud server IP (`{init_data['error']}`). Streaming {nse_sym} via TradingView 1s feed:")
        cfg = NSE_INDICES[nse_sym]
        tv_exp = cfg["exp_map"].get(nse_exp, "261201")

        @st.fragment(run_every=refresh_sec if auto_stream else None)
        def render_nse_tv_fallback():
            now_str = now_ist().strftime("%H:%M:%S")
            ensure_tv_subscriptions(tv_store, [cfg["tv_spot"], cfg["tv_fut"]])
            q_spot = tv_store["quotes"].get(cfg["tv_spot"], {})
            q_fut = tv_store["quotes"].get(cfg["tv_fut"], {})
            spot_lp, fut_lp = q_spot.get("lp", 0), q_fut.get("lp", 0)
            step = cfg["step"]
            ref = spot_lp or fut_lp
            atm = int(round(float(ref) / step) * step) if ref else 0
            target_strikes = [atm + (i * step) for i in range(-strike_cnt, strike_cnt + 1)] if atm else []
            ensure_tv_subscriptions(tv_store, [f"{cfg['tv_opt']}{tv_exp}{side}{s}" for s in target_strikes for side in ("C", "P")])

            m1, m2, m3 = st.columns(3)
            m1.metric("SPOT LTP", f"{spot_lp:,.2f}" if spot_lp else "Connecting...", f"Sync {now_str} IST")
            m2.metric("FUTURES LTP", f"{fut_lp:,.2f}" if fut_lp else "Connecting...")
            m3.metric("ATM STRIKE", f"{atm:,}" if atm else "-")
            if target_strikes:
                rows = [
                    {
                        "CE VOL": tv_store["quotes"].get(f"{cfg['tv_opt']}{tv_exp}C{s}", {}).get("volume", 0),
                        "CE CHG": tv_store["quotes"].get(f"{cfg['tv_opt']}{tv_exp}C{s}", {}).get("ch", 0.0),
                        "CE LTP": tv_store["quotes"].get(f"{cfg['tv_opt']}{tv_exp}C{s}", {}).get("lp", 0.0),
                        "STRIKE": s,
                        "PE LTP": tv_store["quotes"].get(f"{cfg['tv_opt']}{tv_exp}P{s}", {}).get("lp", 0.0),
                        "PE CHG": tv_store["quotes"].get(f"{cfg['tv_opt']}{tv_exp}P{s}", {}).get("ch", 0.0),
                        "PE VOL": tv_store["quotes"].get(f"{cfg['tv_opt']}{tv_exp}P{s}", {}).get("volume", 0),
                    }
                    for s in target_strikes
                ]
                df = pd.DataFrame(rows)
                st.dataframe(
                    df.style.apply(lambda r: ["background-color: #423618; color: #FDE68A; font-weight: bold"] * len(r) if r["STRIKE"] == atm else [""] * len(r), axis=1).format({
                        "CE VOL": "{:,.0f}", "CE CHG": "{:+.2f}", "CE LTP": "{:,.2f}", "STRIKE": "{:,.0f}",
                        "PE LTP": "{:,.2f}", "PE CHG": "{:+.2f}", "PE VOL": "{:,.0f}",
                    }),
                    width="stretch",
                    hide_index=True,
                    height=500,
                )

        render_nse_tv_fallback()

# =====================================================================
# VIEW 2: MCX LIVE
# =====================================================================
elif active_tab == "MCX Live":
    with ctrl5:
        m_col1, m_col2, m_col3 = st.columns([1.1, 1.3, 0.7], vertical_alignment="bottom")
        with m_col1:
            mcx_name = st.selectbox("MCX Commodity", list(MCX_COMMODITIES.keys()), index=0)
        cfg = MCX_COMMODITIES[mcx_name]
        ensure_tv_subscriptions(tv_store, [cfg["fut"]])
        q_fut_hint = tv_store["quotes"].get(cfg["fut"], {}).get("lp") or 0
        disc_prefixes, disc_step, raw_matches = discover_tv_mcx_prefixes(cfg["root"], float(q_fut_hint))
        if not disc_prefixes:
            disc_prefixes = {cfg["fallback_prefix"]: cfg["fallback_prefix"]}
        with m_col2:
            sel_prefix = st.selectbox(
                "Option Contract",
                list(disc_prefixes.keys()),
                format_func=lambda k: disc_prefixes[k],
                index=0,
                key=f"mcx_pref_dd_{mcx_name}",
            )
        with m_col3:
            step_val = st.number_input("Step", min_value=1, value=int(disc_step or cfg["step"]), step=50, key=f"mcx_step_{mcx_name}")

    opt_prefix = st.text_input("Active Option Ticker Prefix (Editable Override)", value=sel_prefix, key=f"mcx_pref_txt_{mcx_name}_{sel_prefix}")

    @st.fragment(run_every=refresh_sec if auto_stream else None)
    def render_mcx_chain():
        now_str = now_ist().strftime("%H:%M:%S")
        ensure_tv_subscriptions(tv_store, [cfg["fut"]])

        q_fut = tv_store["quotes"].get(cfg["fut"], {})
        fut_lp = q_fut.get("lp") or q_fut.get("prev_close_price") or 0
        atm = int(round(float(fut_lp) / step_val) * step_val) if fut_lp else 0

        target_strikes = [atm + (i * step_val) for i in range(-strike_cnt, strike_cnt + 1)] if atm else []
        opt_tickers = [f"{opt_prefix}{side}{s}" for s in target_strikes for side in ("C", "P")]
        ensure_tv_subscriptions(tv_store, opt_tickers)

        if raw_matches:
            st.caption(f"Discovered TradingView Option Symbols: `{', '.join(raw_matches[:4])}`")

        m1, m2, m3, m4 = st.columns(4)
        m1.metric(
            "FUTURES LTP",
            f"{fut_lp:,.2f}" if fut_lp else "Connecting...",
            f"{q_fut.get('ch', 0):+.2f} ({q_fut.get('chp', 0):+.2f}%) • {now_str} IST" if q_fut.get("ch") is not None else f"{now_str} IST",
        )
        m2.metric("ATM STRIKE", f"{atm:,}" if atm else "-")
        m3.metric("DAY HIGH / LOW", f"{q_fut.get('high_price', 0):,.2f} / {q_fut.get('low_price', 0):,.2f}")
        m4.metric("FUT VOLUME", f"{q_fut.get('volume', 0):,.0f}")

        if target_strikes:
            rows = []
            for s in target_strikes:
                ce = tv_store["quotes"].get(f"{opt_prefix}C{s}", {})
                pe = tv_store["quotes"].get(f"{opt_prefix}P{s}", {})
                rows.append({
                    "CE HIGH": ce.get("high_price", 0.0),
                    "CE LOW": ce.get("low_price", 0.0),
                    "CE VOL": ce.get("volume", 0),
                    "CE CHG": ce.get("ch", 0.0),
                    "CE LTP": ce.get("lp") or ce.get("prev_close_price") or 0.0,
                    "STRIKE": s,
                    "PE LTP": pe.get("lp") or pe.get("prev_close_price") or 0.0,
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
                    styles[5] = "background-color: #1B2A4A; font-weight: bold; color: #38BDF8"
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
                    "CE CHG": "{:+.2f}", "CE LTP": "{:,.2f}", "STRIKE": "{:,.0f}",
                    "PE LTP": "{:,.2f}", "PE CHG": "{:+.2f}", "PE VOL": "{:,.0f}",
                    "PE LOW": "{:,.2f}", "PE HIGH": "{:,.2f}",
                }, na_rep="-"),
                width="stretch",
                hide_index=True,
                height=500,
            )

    render_mcx_chain()

# =====================================================================
# VIEW 3: MCX WATCHLIST
# =====================================================================
elif active_tab == "MCX Watchlist":
    with ctrl5:
        st.markdown('<div class="ctrl-micro-label">Active Feed</div>', unsafe_allow_html=True)
        st.markdown('<div class="status-pill">📊 Live MCX Futures Overview (GOLD, GOLDM, SILVER, SILVERM, CRUDEOIL, NATURALGAS)</div>', unsafe_allow_html=True)

    @st.fragment(run_every=refresh_sec if auto_stream else None)
    def render_mcx_watchlist():
        now_str = now_ist().strftime("%H:%M:%S")
        ensure_tv_subscriptions(tv_store, [cfg["fut"] for cfg in MCX_COMMODITIES.values()])

        watch_rows = []
        for label, cfg in MCX_COMMODITIES.items():
            q = tv_store["quotes"].get(cfg["fut"], {})
            lp = q.get("lp") or q.get("prev_close_price") or 0.0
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
                "SYNC (IST)": now_str,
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
            height=330,
        )

    render_mcx_watchlist()

# =====================================================================
# VIEW 4: DELTA CALCULATION (Auto-Restores Open Symbol + No Stepper)
# =====================================================================
elif active_tab == "Delta Calculation":
    pref_sym, pref_exp = resolve_preferred_delta_target()
    sym_keys = list(DELTA_INSTRUMENTS.keys())

    # Seed durable widget state before rendering so open/active symbol is selected automatically
    if "delta_sym_dd" not in st.session_state:
        st.session_state["delta_sym_dd"] = pref_sym if pref_sym in sym_keys else sym_keys[0]
    elif pref_sym in sym_keys and st.session_state.get("last_traded_sym") == pref_sym:
        st.session_state["delta_sym_dd"] = pref_sym

    with ctrl5:
        d_col1, d_col2, d_col3 = st.columns([1.0, 1.3, 0.7], vertical_alignment="bottom")
        with d_col1:
            delta_sym = st.selectbox("Symbol", sym_keys, key="delta_sym_dd")
        inst_cfg = DELTA_INSTRUMENTS[delta_sym]

        nse_live_data = fetch_nse_api_chain(inst_cfg["sym"], "AUTO") if inst_cfg["source"] == "NSE" else {"ok": False}
        if inst_cfg["source"] == "NSE" and nse_live_data.get("ok") and nse_live_data.get("expiries"):
            exp_options = nse_live_data["expiries"]
            disc_step = None
        elif inst_cfg["source"] == "MCX":
            ensure_tv_subscriptions(tv_store, [inst_cfg["tv_ref"]])
            q_hint = tv_store["quotes"].get(inst_cfg["tv_ref"], {}).get("lp") or 0
            disc_prefixes, disc_step, _ = discover_tv_mcx_prefixes(inst_cfg["root"], float(q_hint))
            exp_options = list(disc_prefixes.keys()) if disc_prefixes else list(inst_cfg["exp_map"].keys())
            inst_cfg["exp_map"].update(disc_prefixes)
        else:
            exp_options = list(inst_cfg["exp_map"].keys())
            disc_step = None

        exp_dd_key = f"delta_exp_dd_{delta_sym}"
        target_exp = pref_exp if (pref_sym == delta_sym and pref_exp in exp_options) else (st.session_state.get("saved_delta_exp") if (st.session_state.get("saved_delta_sym") == delta_sym and st.session_state.get("saved_delta_exp") in exp_options) else exp_options[0])
        if exp_dd_key not in st.session_state and target_exp in exp_options:
            st.session_state[exp_dd_key] = target_exp

        with d_col2:
            delta_exp_label = st.selectbox("Expiry / Contract", exp_options, key=exp_dd_key)
        with d_col3:
            lot_size = st.number_input("Lot Size", min_value=1, value=int(inst_cfg["lot"]), step=1, key=f"delta_lot_{delta_sym}")

    st.session_state["saved_delta_sym"] = delta_sym
    st.session_state["saved_delta_exp"] = delta_exp_label

    if inst_cfg["source"] == "MCX":
        active_mcx_prefix = delta_exp_label if delta_exp_label.startswith("MCX:") else inst_cfg["tv_opt"]
        tv_exp_code = ""
    else:
        active_mcx_prefix = ""
        tv_exp_code = inst_cfg["exp_map"].get(delta_exp_label) or nse_date_to_yymmdd(delta_exp_label)

    def get_live_spot_and_atm(step_size: int):
        ref_spot = 0.0
        if inst_cfg["source"] == "NSE":
            chain = fetch_nse_api_chain(inst_cfg["sym"], delta_exp_label)
            if chain.get("ok") and chain.get("spot"):
                ref_spot = float(chain["spot"])
        if ref_spot <= 0:
            ensure_tv_subscriptions(tv_store, [inst_cfg["tv_ref"]])
            q_ref = tv_store["quotes"].get(inst_cfg["tv_ref"], {})
            ref_spot = float(q_ref.get("lp") or q_ref.get("prev_close_price") or (25850 if "NIFTY" in delta_sym else 125500))
        atm_strike = int(round(ref_spot / step_size) * step_size) if ref_spot > 0 else 0
        return ref_spot, atm_strike

    def fetch_combined_ltp_map(strikes_list):
        out = {}
        clean_strikes = [int(round(float(s))) for s in strikes_list if pd.notna(s)]
        if not clean_strikes:
            return out

        if inst_cfg["source"] == "NSE":
            chain = fetch_nse_api_chain(inst_cfg["sym"], delta_exp_label)
            if chain.get("ok"):
                smap = chain["strikes_map"]
                for s in clean_strikes:
                    item = smap.get(s, {})
                    ce_ltp = float(item.get("CE", {}).get("lastPrice") or 0.0)
                    pe_ltp = float(item.get("PE", {}).get("lastPrice") or 0.0)
                    out[s] = (ce_ltp, pe_ltp)
                return out
            tickers = [f"{inst_cfg['tv_opt']}{tv_exp_code}{side}{s}" for s in clean_strikes for side in ("C", "P")]
        else:
            tickers = [f"{active_mcx_prefix}{side}{s}" for s in clean_strikes for side in ("C", "P")]

        ensure_tv_subscriptions(tv_store, tickers)
        for s in clean_strikes:
            prefix = f"{inst_cfg['tv_opt']}{tv_exp_code}" if inst_cfg["source"] == "NSE" else active_mcx_prefix
            q_ce = tv_store["quotes"].get(f"{prefix}C{s}", {})
            q_pe = tv_store["quotes"].get(f"{prefix}P{s}", {})
            ce_ltp = float(q_ce.get("lp") or q_ce.get("prev_close_price") or 0.0)
            pe_ltp = float(q_pe.get("lp") or q_pe.get("prev_close_price") or 0.0)
            out[s] = (ce_ltp, pe_ltp)
        return out

    state_key = f"delta_combined_{delta_sym}_{delta_exp_label}"
    active_step = disc_step or inst_cfg["step"]

    # Action Toolbar: Fetch LTP, Clear Qty, Reset Ladder, Save / Load Presets
    b1, b2, b3, b4, b5, b6 = st.columns([1.05, 0.95, 1.15, 0.85, 0.85, 0.85], vertical_alignment="center")
    with b1:
        manual_fetch_btn = st.button("⚡ Fetch Live LTP Only", width="stretch", type="primary")
    with b2:
        clear_qty_btn = st.button("🧹 Clear All Qty", width="stretch")
    with b3:
        rebuild_clicked = st.button("🔄 Reset Ladder Around ATM", width="stretch")
    with b4:
        preset_slot = st.selectbox("Preset Slot", ["Preset 1", "Preset 2", "Preset 3"], label_visibility="collapsed", key="delta_preset_slot")
    with b5:
        save_preset_btn = st.button("💾 Save Preset", width="stretch")
    with b6:
        load_preset_btn = st.button("📂 Load Preset", width="stretch")

    if state_key not in st.session_state or rebuild_clicked:
        _, atm_base = get_live_spot_and_atm(active_step)
        strikes = [atm_base + (i * active_step) for i in range(-strike_cnt, strike_cnt + 1)]
        ltp_map = fetch_combined_ltp_map(strikes)

        init_df = pd.DataFrame([
            {
                "CE Qty": 0,
                "CE Entry": 0.0,
                "CE LTP": ltp_map.get(s, (0.0, 0.0))[0],
                "STRIKE": s,
                "PE LTP": ltp_map.get(s, (0.0, 0.0))[1],
                "PE Entry": 0.0,
                "PE Qty": 0,
            }
            for s in strikes
        ])
        st.session_state[state_key] = init_df
        queue_ladder_widget_sync(state_key, init_df)
        st.session_state["skip_inline_reconcile_once"] = True

    if clear_qty_btn:
        df_clr = st.session_state[state_key].copy()
        df_clr["CE Qty"] = 0
        df_clr["CE Entry"] = 0.0
        df_clr["PE Qty"] = 0
        df_clr["PE Entry"] = 0.0
        st.session_state[state_key] = df_clr
        queue_ladder_widget_sync(state_key, df_clr)
        st.session_state["skip_inline_reconcile_once"] = True
        st.rerun()

    preset_full_key = f"{state_key}_{preset_slot}"
    if save_preset_btn:
        st.session_state["delta_presets"][preset_full_key] = {
            "df": st.session_state[state_key].copy(),
            "lot_size": int(lot_size),
            "saved_at": now_ist().strftime("%H:%M:%S"),
        }
        st.toast(f"Saved {delta_sym} ({delta_exp_label}) to {preset_slot}!", icon="💾")

    if load_preset_btn:
        if preset_full_key in st.session_state["delta_presets"]:
            saved_obj = st.session_state["delta_presets"][preset_full_key]
            restored_df = saved_obj["df"].copy()
            ltp_map = fetch_combined_ltp_map(restored_df["STRIKE"].tolist())
            for idx, r in restored_df.iterrows():
                s_val = r["STRIKE"]
                if pd.notna(s_val):
                    s_int = int(round(float(s_val)))
                    if s_int in ltp_map:
                        c_lp, p_lp = ltp_map[s_int]
                        if c_lp > 0:
                            restored_df.at[idx, "CE LTP"] = c_lp
                        if p_lp > 0:
                            restored_df.at[idx, "PE LTP"] = p_lp
            st.session_state[state_key] = restored_df
            queue_ladder_widget_sync(state_key, restored_df)
            st.session_state["skip_inline_reconcile_once"] = True
            st.toast(f"Loaded {preset_slot} (saved at {saved_obj['saved_at']} IST)!", icon="📂")
            st.rerun()
        else:
            st.warning(f"No saved positions found in {preset_slot} for {delta_sym} ({delta_exp_label}).")

    if manual_fetch_btn:
        df_cur = st.session_state[state_key].copy()
        ltp_map = fetch_combined_ltp_map(df_cur["STRIKE"].tolist())
        for idx, r in df_cur.iterrows():
            s_val = r["STRIKE"]
            if pd.notna(s_val):
                s_int = int(round(float(s_val)))
                if s_int in ltp_map:
                    c_lp, p_lp = ltp_map[s_int]
                    if c_lp > 0:
                        df_cur.at[idx, "CE LTP"] = c_lp
                    if p_lp > 0:
                        df_cur.at[idx, "PE LTP"] = p_lp
        st.session_state[state_key] = df_cur
        st.rerun()

    if modal_is_open:
        show_order_ticket_modal()

    @st.fragment(run_every=refresh_sec if (auto_stream and not modal_is_open) else None)
    def render_combined_delta_sheet():
        now_str = now_ist().strftime("%H:%M:%S")
        live_spot, live_atm = get_live_spot_and_atm(active_step)
        df_prev = st.session_state[state_key].copy()

        if not st.session_state.get("order_ticket"):
            ltp_map = fetch_combined_ltp_map(df_prev["STRIKE"].tolist())
            for idx, r in df_prev.iterrows():
                s_val = r["STRIKE"]
                if pd.notna(s_val):
                    s_int = int(round(float(s_val)))
                    if s_int in ltp_map:
                        c_lp, p_lp = ltp_map[s_int]
                        if c_lp > 0:
                            df_prev.at[idx, "CE LTP"] = c_lp
                        if p_lp > 0:
                            df_prev.at[idx, "PE LTP"] = p_lp
            st.session_state[state_key] = df_prev

        st.caption(
            f"🟢 **Live LTP Auto-Sync Active** (`{now_str} IST`) • Spot: **{live_spot:,.2f}** • ATM Strike: **{live_atm:,}** "
            f"(Click **B** / **S** for Paper Order Ticket & **Exit All** or edit **CE Qty** / **PE Qty** directly)"
        )

        hdr_cols = st.columns([0.42, 0.42, 0.85, 0.85, 0.80, 0.90, 0.80, 0.85, 0.85, 0.42, 0.42], vertical_alignment="center")
        headers = ["CE B", "CE S", "CE Qty", "CE Entry", "CE LTP", "STRIKE", "PE LTP", "PE Entry", "PE Qty", "PE B", "PE S"]
        for hc, htxt in zip(hdr_cols, headers):
            hc.markdown(f'<div class="ladder-hdr">{htxt}</div>', unsafe_allow_html=True)

        skip_reconcile = st.session_state.pop("skip_inline_reconcile_once", False)
        reconciled_df = df_prev.copy()
        any_direct_change = False

        for idx, row in df_prev.iterrows():
            s_int = int(round(float(row["STRIKE"])))
            ce_q = int(row["CE Qty"] or 0)
            ce_e = float(row["CE Entry"] or 0.0)
            ce_l = float(row["CE LTP"] or 0.0)
            pe_l = float(row["PE LTP"] or 0.0)
            pe_e = float(row["PE Entry"] or 0.0)
            pe_q = int(row["PE Qty"] or 0)

            rc = st.columns([0.42, 0.42, 0.85, 0.85, 0.80, 0.90, 0.80, 0.85, 0.85, 0.42, 0.42], vertical_alignment="center")

            with rc[0]:
                if st.button("B", key=f"btn_buy_ce_{state_key}_{s_int}", width="stretch"):
                    st.session_state["order_ticket"] = {
                        "id": f"ce_b_{s_int}_{int(time.time() * 1000)}",
                        "symbol": delta_sym, "expiry": delta_exp_label, "strike": s_int, "opt_type": "CE",
                        "side": "BUY", "ltp": ce_l, "lot_size": int(lot_size), "state_key": state_key,
                        "cur_qty": ce_q, "cur_entry": ce_e,
                    }
                    st.rerun(scope="app")
            with rc[1]:
                if st.button("S", key=f"btn_sell_ce_{state_key}_{s_int}", width="stretch"):
                    st.session_state["order_ticket"] = {
                        "id": f"ce_s_{s_int}_{int(time.time() * 1000)}",
                        "symbol": delta_sym, "expiry": delta_exp_label, "strike": s_int, "opt_type": "CE",
                        "side": "SELL", "ltp": ce_l, "lot_size": int(lot_size), "state_key": state_key,
                        "cur_qty": ce_q, "cur_entry": ce_e,
                    }
                    st.rerun(scope="app")

            ceq_key = f"inp_ceq_{state_key}_{s_int}"
            if ceq_key not in st.session_state:
                st.session_state[ceq_key] = ce_q
            with rc[2]:
                new_ce_q = st.number_input(
                    "CE Qty", step=1, format="%d", label_visibility="collapsed",
                    key=ceq_key,
                )

            cee_key = f"inp_cee_{state_key}_{s_int}"
            if cee_key not in st.session_state:
                st.session_state[cee_key] = ce_e
            with rc[3]:
                new_ce_e = st.number_input(
                    "CE Entry", step=0.05, format="%.2f", label_visibility="collapsed",
                    key=cee_key,
                )

            with rc[4]:
                st.markdown(f'<div class="ladder-val-cell">{ce_l:,.2f}</div>', unsafe_allow_html=True)

            with rc[5]:
                s_cls = "ladder-strike-atm" if (live_atm > 0 and s_int == live_atm) else "ladder-strike-cell"
                st.markdown(f'<div class="{s_cls}">{s_int:,}</div>', unsafe_allow_html=True)

            with rc[6]:
                st.markdown(f'<div class="ladder-val-cell">{pe_l:,.2f}</div>', unsafe_allow_html=True)

            pee_key = f"inp_pee_{state_key}_{s_int}"
            if pee_key not in st.session_state:
                st.session_state[pee_key] = pe_e
            with rc[7]:
                new_pe_e = st.number_input(
                    "PE Entry", step=0.05, format="%.2f", label_visibility="collapsed",
                    key=pee_key,
                )

            peq_key = f"inp_peq_{state_key}_{s_int}"
            if peq_key not in st.session_state:
                st.session_state[peq_key] = pe_q
            with rc[8]:
                new_pe_q = st.number_input(
                    "PE Qty", step=1, format="%d", label_visibility="collapsed",
                    key=peq_key,
                )

            with rc[9]:
                if st.button("B", key=f"btn_buy_pe_{state_key}_{s_int}", width="stretch"):
                    st.session_state["order_ticket"] = {
                        "id": f"pe_b_{s_int}_{int(time.time() * 1000)}",
                        "symbol": delta_sym, "expiry": delta_exp_label, "strike": s_int, "opt_type": "PE",
                        "side": "BUY", "ltp": pe_l, "lot_size": int(lot_size), "state_key": state_key,
                        "cur_qty": pe_q, "cur_entry": pe_e,
                    }
                    st.rerun(scope="app")
            with rc[10]:
                if st.button("S", key=f"btn_sell_pe_{state_key}_{s_int}", width="stretch"):
                    st.session_state["order_ticket"] = {
                        "id": f"pe_s_{s_int}_{int(time.time() * 1000)}",
                        "symbol": delta_sym, "expiry": delta_exp_label, "strike": s_int, "opt_type": "PE",
                        "side": "SELL", "ltp": pe_l, "lot_size": int(lot_size), "state_key": state_key,
                        "cur_qty": pe_q, "cur_entry": pe_e,
                    }
                    st.rerun(scope="app")

            if not st.session_state.get("order_ticket") and not skip_reconcile:
                if int(new_ce_q) != ce_q or abs(float(new_ce_e) - ce_e) > 1e-6:
                    upd_ce_e = compute_updated_avg_entry(ce_q, ce_e, int(new_ce_q), float(new_ce_e), ce_l)
                    reconciled_df.at[idx, "CE Qty"] = int(new_ce_q)
                    reconciled_df.at[idx, "CE Entry"] = upd_ce_e
                    st.session_state.setdefault("pending_widget_sync", {})[cee_key] = float(upd_ce_e)
                    if int(new_ce_q) != ce_q:
                        act, d_lots, tag = classify_order_transition(ce_q, int(new_ce_q))
                        realized = compute_realized_pnl_for_transition(ce_q, ce_e, int(new_ce_q), ce_l, int(lot_size))
                        record_orderbook_entry(delta_sym, delta_exp_label, s_int, "CE", act, "DIRECT", d_lots, int(lot_size), ce_l, tag, realized_pnl=realized)
                    any_direct_change = True

                if int(new_pe_q) != pe_q or abs(float(new_pe_e) - pe_e) > 1e-6:
                    upd_pe_e = compute_updated_avg_entry(pe_q, pe_e, int(new_pe_q), float(new_pe_e), pe_l)
                    reconciled_df.at[idx, "PE Qty"] = int(new_pe_q)
                    reconciled_df.at[idx, "PE Entry"] = upd_pe_e
                    st.session_state.setdefault("pending_widget_sync", {})[pee_key] = float(upd_pe_e)
                    if int(new_pe_q) != pe_q:
                        act, d_lots, tag = classify_order_transition(pe_q, int(new_pe_q))
                        realized = compute_realized_pnl_for_transition(pe_q, pe_e, int(new_pe_q), pe_l, int(lot_size))
                        record_orderbook_entry(delta_sym, delta_exp_label, s_int, "PE", act, "DIRECT", d_lots, int(lot_size), pe_l, tag, realized_pnl=realized)
                    any_direct_change = True

        if any_direct_change:
            st.session_state[state_key] = reconciled_df.copy()
            st.rerun(scope="app")

        calc_df = reconciled_df.copy()
        calc_df["CE Qty"] = calc_df["CE Qty"].fillna(0).astype(int)
        calc_df["PE Qty"] = calc_df["PE Qty"].fillna(0).astype(int)
        ce_ltp = calc_df["CE LTP"].fillna(0.0)
        pe_ltp = calc_df["PE LTP"].fillna(0.0)
        ce_ent = calc_df["CE Entry"].fillna(0.0)
        pe_ent = calc_df["PE Entry"].fillna(0.0)

        calc_df["CE Formula"] = ce_ltp * calc_df["CE Qty"].abs() * float(lot_size)
        calc_df["PE Formula"] = pe_ltp * calc_df["PE Qty"].abs() * float(lot_size)
        calc_df["CE MTM"] = (ce_ltp - ce_ent) * calc_df["CE Qty"] * float(lot_size)
        calc_df["PE MTM"] = (pe_ltp - pe_ent) * calc_df["PE Qty"] * float(lot_size)

        active_pos_df = calc_df[(calc_df["CE Qty"] != 0) | (calc_df["PE Qty"] != 0)].copy()

        display_cols = [
            "CE MTM", "CE Formula", "CE Qty", "CE Entry", "CE LTP",
            "STRIKE",
            "PE LTP", "PE Entry", "PE Qty", "PE Formula", "PE MTM",
        ]

        st.markdown(f"#### 📌 Active Created Positions ({len(active_pos_df)})")

        if active_pos_df.empty:
            st.info("No active positions created yet. Click **B** / **S** on any strike row or enter a non-zero **CE Qty** / **PE Qty** above.")
        else:
            def style_combined_out(row):
                styles = [""] * len(row)
                is_atm = (live_atm > 0) and (int(round(float(row["STRIKE"]))) == live_atm)
                if is_atm:
                    styles = ["background-color: #423618; color: #FDE68A; font-weight: bold"] * len(row)
                else:
                    styles[5] = "background-color: #1B2A4A; font-weight: bold; color: #38BDF8"

                for idx in (0, 10):
                    val = row.iloc[idx]
                    if isinstance(val, (int, float)):
                        if val > 0:
                            styles[idx] += "; color: #4ADE80; font-weight: 700"
                        elif val < 0:
                            styles[idx] += "; color: #F87171; font-weight: 700"
                return styles

            dynamic_height = min(380, max(110, (len(active_pos_df) + 1) * 38))
            st.dataframe(
                active_pos_df[display_cols].style.apply(style_combined_out, axis=1).format({
                    "CE MTM": "₹{:+,.2f}",
                    "CE Formula": "{:,.2f}",
                    "CE Qty": "{:+,d}",
                    "CE Entry": "{:,.2f}",
                    "CE LTP": "{:,.2f}",
                    "STRIKE": "{:,.0f}",
                    "PE LTP": "{:,.2f}",
                    "PE Entry": "{:,.2f}",
                    "PE Qty": "{:+,d}",
                    "PE Formula": "{:,.2f}",
                    "PE MTM": "₹{:+,.2f}",
                }, na_rep="-"),
                width="stretch",
                hide_index=True,
                height=dynamic_height,
            )

        ce_sum = float(active_pos_df["CE Formula"].sum())
        pe_sum = float(active_pos_df["PE Formula"].sum())
        net_diff = ce_sum - pe_sum
        delta_pct = ((ce_sum - pe_sum) / ce_sum * 100.0) if ce_sum != 0 else 0.0
        tot_mtm = float(active_pos_df["CE MTM"].sum() + active_pos_df["PE MTM"].sum())
        mtm_cls = "mtm-pos-box" if tot_mtm >= 0 else "mtm-neg-box"

        st.markdown("<div style='height: 6px;'></div>", unsafe_allow_html=True)
        s1, s2, s3, s4, s5 = st.columns(5)
        with s1:
            st.markdown(
                f'<div class="summary-card ce-total-box"><div class="summary-card-label">CE TOTAL</div><div class="summary-card-val">{ce_sum:,.2f}</div></div>',
                unsafe_allow_html=True,
            )
        with s2:
            st.markdown(
                f'<div class="summary-card pe-total-box"><div class="summary-card-label">PE TOTAL</div><div class="summary-card-val">{pe_sum:,.2f}</div></div>',
                unsafe_allow_html=True,
            )
        with s3:
            st.markdown(
                f'<div class="summary-card net-diff-box"><div class="summary-card-label">NET DIFF (CE − PE)</div><div class="summary-card-val">{net_diff:+,.2f}</div></div>',
                unsafe_allow_html=True,
            )
        with s4:
            st.markdown(
                f'<div class="summary-card delta-pct-box"><div class="summary-card-label">DELTA %</div><div class="summary-card-val">{delta_pct:+.2f}%</div></div>',
                unsafe_allow_html=True,
            )
        with s5:
            st.markdown(
                f'<div class="summary-card {mtm_cls}"><div class="summary-card-label">LIVE MTM P&L</div><div class="summary-card-val">₹{tot_mtm:+,.2f}</div></div>',
                unsafe_allow_html=True,
            )

    render_combined_delta_sheet()

# =====================================================================
# VIEW 5: ORDERBOOK & PAPER PORTFOLIO TAB (Open Positions on Top + Wallet)
# =====================================================================
else:
    ob_list = st.session_state["orderbook"]
    ob_df = pd.DataFrame(ob_list) if ob_list else pd.DataFrame(
        columns=[
            "Order ID", "Time", "Symbol", "Expiry", "Strike", "Type", "Action",
            "Order Type", "Lots", "Lot Size", "Total Qty", "Price", "Value (₹)",
            "Realized P&L", "SL / TP", "Tag", "Status",
        ]
    )

    with ctrl5:
        f1, f2, f3, f4 = st.columns([0.95, 0.85, 0.95, 0.95], vertical_alignment="bottom")
        with f1:
            sym_choices = ["All"] + sorted(ob_df["Symbol"].unique().tolist()) if not ob_df.empty else ["All"]
            ob_sym_filter = st.selectbox("Filter Symbol", sym_choices, index=0)
        with f2:
            ob_side_filter = st.selectbox("Filter Side", ["All", "BUY", "SELL"], index=0)
        with f3:
            st.markdown('<div class="ctrl-micro-label">Paper Capital</div>', unsafe_allow_html=True)
            with st.popover("💰 Wallet", width="stretch"):
                new_cap = st.number_input("Starting Virtual Capital (₹)", min_value=10000.0, value=float(st.session_state["virtual_capital"]), step=50000.0)
                if st.button("Update Capital", type="primary", width="stretch"):
                    st.session_state["virtual_capital"] = float(new_cap)
                    st.rerun()
                if st.button("🔄 Reset Entire Paper Account", width="stretch"):
                    st.session_state["orderbook"] = []
                    st.session_state["pending_orders"] = []
                    st.session_state["active_sl_tp"] = {}
                    for k in list(st.session_state.keys()):
                        if k.startswith("delta_combined_") and isinstance(st.session_state[k], pd.DataFrame):
                            df_r = st.session_state[k].copy()
                            df_r["CE Qty"] = 0
                            df_r["CE Entry"] = 0.0
                            df_r["PE Qty"] = 0
                            df_r["PE Entry"] = 0.0
                            st.session_state[k] = df_r
                            queue_ladder_widget_sync(k, df_r)
                    st.rerun()
        with f4:
            st.markdown('<div class="ctrl-micro-label">History</div>', unsafe_allow_html=True)
            if st.button("🗑️ Clear History", width="stretch"):
                st.session_state["orderbook"] = []
                st.rerun()

    @st.fragment(run_every=refresh_sec if auto_stream else None)
    def render_live_orderbook():
        process_pending_and_sl_tp_triggers()

        open_pos_df, total_open_mtm, total_used_margin = collect_all_open_positions()
        if not open_pos_df.empty and ob_sym_filter != "All":
            open_pos_df = open_pos_df[open_pos_df["Symbol"] == ob_sym_filter]
        if not open_pos_df.empty and ob_side_filter != "All":
            open_pos_df = open_pos_df[open_pos_df["Side"] == ob_side_filter]

        filtered_ob = ob_df.copy()
        if not filtered_ob.empty:
            if ob_sym_filter != "All":
                filtered_ob = filtered_ob[filtered_ob["Symbol"] == ob_sym_filter]
            if ob_side_filter != "All":
                filtered_ob = filtered_ob[filtered_ob["Action"] == ob_side_filter]

        realized_total = float(pd.to_numeric(filtered_ob["Realized P&L"], errors="coerce").fillna(0.0).sum()) if not filtered_ob.empty else 0.0
        net_mtm_total = round(total_open_mtm + realized_total, 2)
        start_cap = float(st.session_state["virtual_capital"])
        net_equity = round(start_cap + net_mtm_total, 2)
        avail_margin = round(max(0.0, net_equity - total_used_margin), 2)

        om1, om2, om3, om4, om5, om6 = st.columns(6)
        om1.metric("NET PAPER EQUITY", f"₹{net_equity:,.2f}", f"Cap ₹{start_cap:,.0f}")
        om2.metric("AVAILABLE MARGIN", f"₹{avail_margin:,.2f}")
        om3.metric("USED MARGIN", f"₹{total_used_margin:,.2f}")
        om4.metric("OPEN MTM P&L", f"₹{total_open_mtm:+,.2f}")
        om5.metric("REALIZED P&L", f"₹{realized_total:+,.2f}")
        om6.metric("NET MTM P&L", f"₹{net_mtm_total:+,.2f}")

        hdr_l, hdr_r = st.columns([3.5, 1.0], vertical_alignment="center")
        with hdr_l:
            st.markdown(f"#### 🟢 Open Positions ({len(open_pos_df)})")
        with hdr_r:
            if not open_pos_df.empty:
                if st.button("🛑 Square Off All Open", key="ob_sq_all_open", width="stretch"):
                    for _, op in open_pos_df.iterrows():
                        s_key = op["state_key"]
                        s_int = int(op["Strike"])
                        opt_t = op["Type"]
                        cur_q = int(op["Net Lots"])
                        cur_e = float(op["Avg Entry"])
                        lp = float(op["Live LTP"])
                        lot_sz = int(op["Lot Size"])
                        sq_side = "SELL" if cur_q > 0 else "BUY"
                        sq_lots = abs(cur_q)
                        realized = compute_realized_pnl_for_transition(cur_q, cur_e, 0, lp, lot_sz)
                        apply_single_strike_order(s_key, s_int, opt_t, 0, 0.0, lp)
                        st.session_state["active_sl_tp"].pop(f"{s_key}_{s_int}_{opt_t}", None)
                        record_orderbook_entry(
                            symbol=op["Symbol"], expiry=op["Expiry"], strike=s_int, opt_type=opt_t,
                            action=sq_side, order_type="SQUARE OFF ALL", lots=sq_lots, lot_size=lot_sz,
                            price=lp, tag="FULL EXIT", realized_pnl=realized,
                        )
                    st.toast("All open positions squared off!", icon="🛑")
                    st.rerun(scope="app")

        if open_pos_df.empty:
            st.info("No open positions currently active. Create positions in **Delta Calculation** using **B** / **S** or **Qty**.")
        else:
            open_cols = [
                "Symbol", "Expiry", "Strike", "Type", "Side", "Net Lots", "Lot Size",
                "Total Qty", "Avg Entry", "Live LTP", "Margin Used (₹)", "SL / TP", "Open MTM (₹)",
            ]
            show_open = open_pos_df[open_cols]

            def style_open_pos(row):
                styles = [""] * len(row)
                side_idx = show_open.columns.get_loc("Side")
                mtm_idx = show_open.columns.get_loc("Open MTM (₹)")
                if row["Side"] == "BUY":
                    styles[side_idx] = "color: #4ADE80; font-weight: 800"
                else:
                    styles[side_idx] = "color: #F87171; font-weight: 800"

                m_val = row["Open MTM (₹)"]
                if isinstance(m_val, (int, float)):
                    if m_val > 0:
                        styles[mtm_idx] = "color: #4ADE80; font-weight: 800"
                    elif m_val < 0:
                        styles[mtm_idx] = "color: #F87171; font-weight: 800"
                return styles

            open_h = min(300, max(110, (len(show_open) + 1) * 38))
            st.dataframe(
                show_open.style.apply(style_open_pos, axis=1).format({
                    "Strike": "{:,.0f}",
                    "Net Lots": "{:+,d}",
                    "Lot Size": "{:,d}",
                    "Total Qty": "{:,d}",
                    "Avg Entry": "₹{:,.2f}",
                    "Live LTP": "₹{:,.2f}",
                    "Margin Used (₹)": "₹{:,.2f}",
                    "Open MTM (₹)": "₹{:+,.2f}",
                }),
                width="stretch",
                hide_index=True,
                height=open_h,
            )

        pend_list = st.session_state.get("pending_orders", [])
        if pend_list:
            st.markdown(f"#### ⏳ Pending Limit / Stop Orders ({len(pend_list)})")
            p_df = pd.DataFrame(pend_list)[["pending_id", "time", "symbol", "expiry", "strike", "opt_type", "side", "order_type", "lots", "trigger_price", "sl_price", "tp_price"]]
            p_df.columns = ["Pending ID", "Time (IST)", "Symbol", "Expiry", "Strike", "Type", "Action", "Order Type", "Lots", "Trigger Price", "SL", "TP"]
            st.dataframe(p_df, width="stretch", hide_index=True, height=min(220, (len(p_df) + 1) * 38))
            if st.button("❌ Cancel All Pending Orders"):
                st.session_state["pending_orders"] = []
                st.rerun(scope="app")

        st.markdown(f"#### 📜 Executed Orderbook ({len(filtered_ob)})")

        with st.expander("➕ Log Manual Order Entry", expanded=False):
            mc1, mc2, mc3, mc4, mc5, mc6, mc7 = st.columns([1.0, 1.1, 0.9, 0.7, 0.8, 0.8, 0.9], vertical_alignment="bottom")
            with mc1:
                m_sym = st.selectbox("Symbol", list(DELTA_INSTRUMENTS.keys()), key="ob_m_sym")
            with mc2:
                m_exp = st.text_input("Expiry", value="01-Dec-2026", key="ob_m_exp")
            with mc3:
                m_strike = st.number_input("Strike", min_value=1, value=25850, step=50, key="ob_m_strike")
            with mc4:
                m_type = st.selectbox("Type", ["CE", "PE"], key="ob_m_type")
            with mc5:
                m_act = st.selectbox("Action", ["BUY", "SELL"], key="ob_m_act")
            with mc6:
                m_lots = st.number_input("Lots", min_value=1, value=1, step=1, key="ob_m_lots")
            with mc7:
                m_px = st.number_input("Price", min_value=0.05, value=100.0, step=0.5, key="ob_m_px")

            if st.button("Add Order to Orderbook", type="primary"):
                m_lot_sz = DELTA_INSTRUMENTS[m_sym]["lot"]
                record_orderbook_entry(m_sym, m_exp, int(m_strike), m_type, m_act, "MANUAL", int(m_lots), int(m_lot_sz), float(m_px), "MANUAL ENTRY")
                st.rerun(scope="app")

        if filtered_ob.empty:
            st.info("No executed orders recorded yet.")
        else:
            live_ltps = []
            row_pnls = []
            for _, r in filtered_ob.iterrows():
                tag = str(r.get("Tag") or "")
                exec_px = float(pd.to_numeric(r.get("Price"), errors="coerce") or 0.0)
                tot_q = int(pd.to_numeric(r.get("Total Qty"), errors="coerce") or 0)
                act = str(r.get("Action") or "BUY")
                cur_lp = get_live_option_ltp(str(r["Symbol"]), str(r["Expiry"]), int(r["Strike"]), str(r["Type"]))
                if cur_lp <= 0:
                    cur_lp = exec_px
                live_ltps.append(round(cur_lp, 2))

                if tag in ("FULL EXIT", "PARTIAL EXIT", "FLIP"):
                    raw_r = pd.to_numeric(r.get("Realized P&L"), errors="coerce")
                    row_pnls.append(0.0 if pd.isna(raw_r) else round(float(raw_r), 2))
                else:
                    signed_units = tot_q if act == "BUY" else -tot_q
                    row_pnls.append(round((cur_lp - exec_px) * signed_units, 2))

            filtered_ob["Live LTP"] = live_ltps
            filtered_ob["MTM / Realized (₹)"] = row_pnls

            ordered_cols = [
                "Order ID", "Time", "Symbol", "Expiry", "Strike", "Type", "Action",
                "Order Type", "Lots", "Lot Size", "Total Qty", "Price", "Live LTP",
                "Value (₹)", "MTM / Realized (₹)", "SL / TP", "Tag", "Status",
            ]
            show_df = filtered_ob[ordered_cols]

            def style_orderbook(row):
                styles = [""] * len(row)
                act_idx = show_df.columns.get_loc("Action")
                mtm_idx = show_df.columns.get_loc("MTM / Realized (₹)")
                if row["Action"] == "BUY":
                    styles[act_idx] = "color: #4ADE80; font-weight: 800"
                elif row["Action"] == "SELL":
                    styles[act_idx] = "color: #F87171; font-weight: 800"

                m_val = row["MTM / Realized (₹)"]
                if isinstance(m_val, (int, float)):
                    if m_val > 0:
                        styles[mtm_idx] = "color: #4ADE80; font-weight: 800"
                    elif m_val < 0:
                        styles[mtm_idx] = "color: #F87171; font-weight: 800"
                return styles

            st.dataframe(
                show_df.style.apply(style_orderbook, axis=1).format({
                    "Strike": "{:,.0f}",
                    "Lots": "{:,d}",
                    "Lot Size": "{:,d}",
                    "Total Qty": "{:,d}",
                    "Price": "{:,.2f}",
                    "Live LTP": "{:,.2f}",
                    "Value (₹)": "₹{:,.2f}",
                    "MTM / Realized (₹)": "₹{:+,.2f}",
                }),
                width="stretch",
                hide_index=True,
                height=360,
            )

            csv_bytes = show_df.to_csv(index=False).encode("utf-8")
            st.download_button(
                "📥 Export Orderbook CSV",
                data=csv_bytes,
                file_name=f"orderbook_{now_ist().strftime('%Y%m%d_%H%M%S')}.csv",
                mime="text/csv",
            )

    render_live_orderbook()
