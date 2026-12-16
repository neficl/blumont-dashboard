"""
BluMont Building Services
Inspection Quality Dashboard — v5
Designed by Nefi Leite | blumontservices.com

Features:
  🔐 Login page (credentials.yaml, SHA-256 hashed)
  📊 Dashboard with location detail view + inspector/manager
  🤖 AI Assistant (Claude)
  🗺️ Locations & Google Maps
  ⚠️  Complaints — SQLite database, submit, track, resolve
  📋 Raw data export
"""

from __future__ import annotations

import hashlib
import os
import re
import unicodedata
import urllib.parse
from datetime import date, datetime
from typing import Optional, List, Dict, Tuple

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
import yaml
from rapidfuzz import process, fuzz

# SQLite complaints layer
import database as db


# ─────────────────────────────────────────────────────────────
# Brand palette
# ─────────────────────────────────────────────────────────────
NAVY     = "#0B2D6B"
BLUE     = "#1565C0"
SKY      = "#29B6F6"
WHITE    = "#FFFFFF"
BG       = "#EFF3FA"
TEXT     = "#1E293B"
MUTED    = "#64748B"
GREEN    = "#16A34A"
YELLOW   = "#D97706"
RED      = "#DC2626"
GREEN_BG = "#DCFCE7"
YELLOW_BG= "#FEF9C3"
RED_BG   = "#FEE2E2"
ORANGE   = "#EA580C"

PLOTLY_LAYOUT = dict(
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    font=dict(family="Inter, sans-serif", color=TEXT, size=12),
    margin=dict(l=10, r=10, t=40, b=10),
    xaxis=dict(gridcolor="#E2E8F0", zerolinecolor="#CBD5E1"),
    yaxis=dict(gridcolor="#E2E8F0", zerolinecolor="#CBD5E1"),
)


# ─────────────────────────────────────────────────────────────
# Complaints config  (statuses live in database.py)
# ─────────────────────────────────────────────────────────────
COMPLAINT_AREAS = [
    "Restrooms / Bathrooms",
    "Kitchen / Breakroom",
    "Common Areas / Lobby",
    "Offices",
    "Floors / Carpets",
    "Windows / Glass",
    "Walls / Surfaces",
    "Stock Supplies / Dispensers",
    "Trash / Waste Removal",
    "Dust / Cobwebs",
    "Parking / Exterior",
    "Other",
]

STATUS_OPEN        = db.STATUS_OPEN
STATUS_IN_PROGRESS = db.STATUS_IN_PROGRESS
STATUS_RESOLVED    = db.STATUS_RESOLVED
ALL_STATUSES       = [STATUS_OPEN, STATUS_IN_PROGRESS, STATUS_RESOLVED]

# ─────────────────────────────────────────────────────────────
# Auth helpers
# ─────────────────────────────────────────────────────────────

def _load_credentials() -> dict:
    # 1. Streamlit secrets (cloud deployment) — takes priority
    try:
        users = st.secrets.get("users", {})
        if users:
            return dict(users)
    except Exception:
        pass
    # 2. Local credentials.yaml (development)
    cred_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "credentials.yaml")
    try:
        with open(cred_path) as f:
            return yaml.safe_load(f).get("users", {})
    except FileNotFoundError:
        return {}


def _hash(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def _normalize_username(username: str) -> str:
    """Accept 'Nefi Leite', 'nefi leite', or 'nefi.leite' — all map to 'nefi.leite'."""
    return username.strip().lower().replace(" ", ".")


def _check_login(username: str, password: str) -> Optional[Dict]:
    users = _load_credentials()
    key = _normalize_username(username)
    user = users.get(key)
    if user and user.get("password") == _hash(password):
        return user
    return None


LOGIN_CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');
html, body, [class*="css"] {{ font-family: 'Inter', sans-serif; }}
[data-testid="stAppViewContainer"] > .main {{
    background: linear-gradient(135deg, {NAVY} 0%, {BLUE} 60%, #1976D2 100%);
    min-height: 100vh;
    display: flex; align-items: center; justify-content: center;
}}
[data-testid="block-container"] {{
    padding-top: 4rem !important;
    max-width: 420px !important;
    margin: auto;
}}
[data-testid="stSidebar"] {{ display: none; }}
[data-testid="stHeader"]  {{ display: none; }}
/* Login card inputs */
.stTextInput > div > div > input {{
    border-radius: 10px !important;
    border: 1.5px solid #CBD5E1 !important;
    padding: 0.65rem 1rem !important;
    font-size: 0.95rem !important;
}}
.stTextInput > div > div > input:focus {{
    border-color: {BLUE} !important;
    box-shadow: 0 0 0 3px rgba(21,101,192,0.15) !important;
}}
.stButton > button {{
    width: 100%; border-radius: 10px !important;
    background: {BLUE} !important; color: white !important;
    font-weight: 600 !important; font-size: 1rem !important;
    padding: 0.7rem !important; border: none !important;
    box-shadow: 0 4px 14px rgba(21,101,192,0.35) !important;
    transition: all 0.2s;
}}
.stButton > button:hover {{
    background: {NAVY} !important;
    transform: translateY(-1px);
    box-shadow: 0 6px 20px rgba(11,45,107,0.4) !important;
}}
</style>
"""


def show_login_page() -> bool:
    """
    Renders the branded login page.
    Returns True when the user successfully authenticates.
    Calls st.stop() while unauthenticated so nothing else renders.
    """
    st.markdown(LOGIN_CSS, unsafe_allow_html=True)

    # Card
    st.markdown(f"""
    <div style="
        background: white; border-radius: 24px;
        padding: 2.5rem 2.5rem 2rem;
        box-shadow: 0 25px 60px rgba(0,0,0,0.25);
        text-align: center; margin-bottom: 1rem;
    ">
        <div style="
            width: 72px; height: 72px; border-radius: 18px;
            background: linear-gradient(135deg,{NAVY},{BLUE});
            display: inline-flex; align-items: center;
            justify-content: center; font-size: 2rem;
            margin-bottom: 1.25rem; box-shadow: 0 8px 20px rgba(11,45,107,0.3);
        ">🏢</div>
        <h2 style="margin:0 0 0.25rem;color:{NAVY};font-size:1.4rem;font-weight:700;">
            BluMont Building Services
        </h2>
        <p style="margin:0 0 1.75rem;color:{MUTED};font-size:0.85rem;">
            Inspection Quality Dashboard
        </p>
    </div>
    """, unsafe_allow_html=True)

    with st.container():
        username = st.text_input("Username", placeholder="your.username")
        password = st.text_input("Password", type="password", placeholder="••••••••••")
        login_btn = st.button("Sign In →", type="primary")

    if login_btn:
        if not username or not password:
            st.error("Please enter your username and password.")
        else:
            user = _check_login(username, password)
            if user:
                st.session_state["authenticated"] = True
                st.session_state["user_name"]     = user.get("name", username)
                st.session_state["user_role"]     = user.get("role", "viewer")
                st.session_state["username"]      = _normalize_username(username)
                st.rerun()
            else:
                st.error("Incorrect username or password.")

    st.markdown(
        f"<p style='text-align:center;color:rgba(255,255,255,0.5);font-size:0.76rem;"
        f"margin-top:1.5rem;'>© 2025 BluMont Building Services · Designed by Nefi Leite</p>",
        unsafe_allow_html=True,
    )
    st.stop()
    return False


# ─────────────────────────────────────────────────────────────
# CSS
# ─────────────────────────────────────────────────────────────
CUSTOM_CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');

html, body, [class*="css"] {{ font-family: 'Inter', sans-serif; }}

[data-testid="stAppViewContainer"] > .main {{ background-color: {BG}; }}
[data-testid="block-container"] {{ padding-top: 0 !important; padding-bottom: 2rem; }}

/* Sidebar */
[data-testid="stSidebar"] {{
    background: linear-gradient(180deg, {NAVY} 0%, #1A3A7A 100%) !important;
}}
[data-testid="stSidebar"] * {{ color: rgba(255,255,255,0.90) !important; }}
[data-testid="stSidebar"] h1,[data-testid="stSidebar"] h2,[data-testid="stSidebar"] h3 {{
    color: white !important; font-weight: 600;
}}
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p {{
    color: rgba(255,255,255,0.75) !important; font-size: 0.82rem;
}}
[data-testid="stSidebar"] hr {{ border-color: rgba(255,255,255,0.15) !important; }}
[data-testid="stSidebar"] .stSlider > div {{ filter: brightness(1.5); }}

/* Tabs */
.stTabs [data-baseweb="tab-list"] {{
    gap: 4px; background: white; padding: 6px;
    border-radius: 12px; box-shadow: 0 1px 6px rgba(0,0,0,0.08); border-bottom: none;
}}
.stTabs [data-baseweb="tab"] {{
    border-radius: 8px; padding: 0.45rem 1.1rem; font-weight: 500;
    font-size: 0.88rem; color: {MUTED}; border: none !important;
    background: transparent; transition: all 0.2s;
}}
.stTabs [aria-selected="true"] {{ background: {NAVY} !important; color: white !important; }}
.stTabs [data-baseweb="tab-panel"] {{ padding-top: 1.25rem; }}

/* Metric cards */
[data-testid="metric-container"] {{
    background: white; border-radius: 14px; padding: 1.25rem 1rem !important;
    box-shadow: 0 2px 10px rgba(11,45,107,0.08); border-top: 4px solid {BLUE};
    transition: transform 0.15s, box-shadow 0.15s;
}}
[data-testid="metric-container"]:hover {{
    transform: translateY(-2px); box-shadow: 0 6px 20px rgba(11,45,107,0.14);
}}
[data-testid="metric-container"] [data-testid="stMetricValue"] {{
    font-size: 2rem !important; font-weight: 700 !important; color: {NAVY} !important;
}}
[data-testid="metric-container"] label {{
    font-size: 0.78rem !important; font-weight: 600 !important;
    text-transform: uppercase; letter-spacing: 0.06em; color: {MUTED} !important;
}}

/* Dataframes */
[data-testid="stDataFrame"] {{
    border-radius: 12px; overflow: hidden; box-shadow: 0 2px 8px rgba(0,0,0,0.06);
}}

/* Buttons */
.stButton > button {{
    border-radius: 8px; font-weight: 500; font-size: 0.87rem; transition: all 0.2s;
}}
.stButton > button:hover {{
    transform: translateY(-1px); box-shadow: 0 4px 12px rgba(21,101,192,0.25);
}}

/* Link button */
a[data-testid="stLinkButton"] button {{
    background: {BLUE} !important; color: white !important;
    border: none !important; border-radius: 8px; font-weight: 500;
}}

/* Cards */
.info-card {{
    background: white; border-radius: 14px; padding: 1.25rem 1.5rem;
    box-shadow: 0 2px 10px rgba(11,45,107,0.08); margin-bottom: 1rem;
}}
.exec-summary {{
    background: white; border-radius: 14px; padding: 1.5rem;
    box-shadow: 0 2px 10px rgba(11,45,107,0.08);
    border-left: 5px solid {BLUE}; margin-bottom: 1.5rem;
}}
.exec-summary h4 {{
    color: {NAVY}; margin: 0 0 0.75rem; font-size: 0.9rem;
    text-transform: uppercase; letter-spacing: 0.06em;
}}
.exec-summary ul {{
    margin: 0; padding-left: 1.25rem; color: {TEXT}; line-height: 1.8; font-size: 0.93rem;
}}
.exec-summary li.alert  {{ color: {RED};    font-weight: 600; }}
.exec-summary li.good   {{ color: {GREEN};  font-weight: 600; }}
.exec-summary li.warn   {{ color: {YELLOW}; font-weight: 600; }}

/* Location detail banner */
.loc-detail-banner {{
    background: linear-gradient(135deg, {NAVY} 0%, {BLUE} 100%);
    border-radius: 16px; padding: 1.5rem 2rem; margin-bottom: 1.25rem;
    box-shadow: 0 4px 16px rgba(11,45,107,0.20);
}}

/* Complaint card */
.complaint-card {{
    background: white; border-radius: 12px; padding: 1rem 1.25rem;
    box-shadow: 0 1px 6px rgba(0,0,0,0.07); margin-bottom: 0.6rem;
}}
.complaint-card.open     {{ border-left: 4px solid {RED};    }}
.complaint-card.progress {{ border-left: 4px solid {YELLOW}; }}
.complaint-card.resolved {{ border-left: 4px solid {GREEN};  opacity: 0.82; }}

.section-header {{
    font-size: 1.05rem; font-weight: 700; color: {NAVY};
    padding: 0.5rem 0; border-bottom: 2px solid {BG}; margin-bottom: 1rem;
}}

::-webkit-scrollbar {{ width: 6px; height: 6px; }}
::-webkit-scrollbar-track {{ background: #F1F5F9; border-radius: 3px; }}
::-webkit-scrollbar-thumb {{ background: #CBD5E1; border-radius: 3px; }}
</style>
"""


# ─────────────────────────────────────────────────────────────
# Helpers — data processing
# ─────────────────────────────────────────────────────────────

def normalize_col(col: str) -> str:
    return re.sub(r"\s+", " ", str(col).strip())


def to_numeric_series(s: pd.Series) -> pd.Series:
    return pd.to_numeric(
        s.astype(str).str.replace("%", "", regex=False).str.strip(), errors="coerce"
    )


def safe_datetime(df: pd.DataFrame, date_col: str, time_col: Optional[str] = None) -> pd.Series:
    if not date_col or date_col not in df.columns:
        return pd.to_datetime(pd.NaT)
    date_part = pd.to_datetime(df[date_col], errors="coerce").dt.normalize()
    if time_col and time_col in df.columns:
        t = pd.to_datetime(df[time_col], errors="coerce")
        t2 = pd.to_datetime(df[time_col].astype(str).str.strip(), errors="coerce")
        tf = t.fillna(t2)
        return date_part + (tf - tf.dt.normalize())
    return date_part


def _find_col(cols: Dict[str, str], candidates: List[str]) -> Optional[str]:
    for c in candidates:
        if c.lower() in cols:
            return cols[c.lower()]
    for c in candidates:
        for k, v in cols.items():
            if c.lower() in k:
                return v
    return None


def guess_columns(df: pd.DataFrame) -> Dict[str, Optional[str]]:
    cols = {c.lower(): c for c in df.columns}
    loc_name = _find_col(cols, ["Location (Name)", "Location Name", "Location", "Site"])
    addr_col = _find_col(cols, ["Location Name", "Address", "Location Address"])
    if not addr_col:
        addr_col = loc_name
    if not loc_name:
        loc_name = addr_col
    return {
        "location_name": loc_name,
        "location_address": addr_col,
        "full_name": _find_col(cols, ["Full name", "Full Name", "Submitted by"]),
        "inspector": _find_col(cols, ["Inspector Name", "Inspector", "Auditor"]),
        "submission_date": _find_col(cols, ["Submission Date", "Date - Date", "Date", "Inspection Date"]),
        "submission_time": _find_col(cols, ["Submission Time", "Date - Time", "Time"]),
        "overall_score": _find_col(cols, ["Overall Score", "Score", "Total Score"]),
        "status": _find_col(cols, ["Status"]),
        "notes": _find_col(cols, ["Inspector Notes / Observations (Optional)", "Notes", "Observations"]),
        "deadline": _find_col(cols, ["Deadline for Correction", "Deadline", "Due Date"]),
        "corrective_actions": _find_col(cols, ["Corrective Actions Required", "Corrective Action"]),
    }


def area_score_columns(df: pd.DataFrame) -> Dict[str, Optional[str]]:
    def find(patterns: List[str]) -> Optional[str]:
        for c in df.columns:
            if any(p.lower() in c.lower() for p in patterns):
                return c
        return None
    return {
        "Restrooms": find(["evaluation restrooms", "restrooms evaluation"]),
        "Common Areas": find(["evaluation common areas", "common areas evaluation"]),
        "Offices": find(["evaluation offices", "offices evaluation"]),
        "Breakroom": find(["evaluation breakroom", "evaluation kitchen", "breakroom evaluation"]),
    }


def add_month_week(df: pd.DataFrame, dt_col: str) -> pd.DataFrame:
    df = df.copy()
    if dt_col in df.columns:
        df["Month"] = df[dt_col].dt.to_period("M").astype(str)
        iso = df[dt_col].dt.isocalendar()
        df["Week"] = iso["year"].astype(str) + "-W" + iso["week"].astype(str).str.zfill(2)
    else:
        df["Month"] = None
        df["Week"] = None
    return df


def strip_accents(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", str(text)) if not unicodedata.combining(c))


def normalize_text(s) -> str:
    if pd.isna(s):
        return ""
    s = strip_accents(str(s)).lower()
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def normalize_inspector(name) -> str:
    if pd.isna(name):
        return "Unknown"
    raw = normalize_text(name)
    # Handle long notes accidentally stored in inspector field
    if len(raw) > 60:
        return "Unknown"
    LEO_KEYS = {"leo", "leo ferreira", "leonardo ferreira", "leonardo", "leo ", "leo  "}
    PAULA_KEYS = {
        "paula", "paula gois", "paula gois ", "paula ", "paula  ",
        "paula goes", "paula gois  "
    }
    if raw in LEO_KEYS or raw.startswith("leo"):
        return "Leonardo Ferreira"
    if raw in PAULA_KEYS or raw.startswith("paula"):
        return "Paula Góis"
    return raw.title() if raw else "Unknown"


def parse_address(raw) -> Tuple[str, str]:
    if pd.isna(raw) or not str(raw).strip():
        return ("Unknown", "")
    raw = str(raw).strip()
    m = re.match(r'^(.+?),\s*(\d[^,]*),\s*(.+?),\s*Estados Unidos.*?,\s*(\d{5})', raw)
    if m:
        street, number, city, zipcode = m.groups()
        fmt = f"{number.strip()} {street.strip()}, {city.strip()}, UT {zipcode}"
        return (fmt, "https://www.google.com/maps/search/?api=1&query=" + urllib.parse.quote(fmt))
    return (raw, "https://www.google.com/maps/search/?api=1&query=" + urllib.parse.quote(raw))


# ─────────────────────────────────────────────────────────────
# Score display helpers
# ─────────────────────────────────────────────────────────────

MAX_SCORE = 4.0
SCORE_MODE = "Percentage (0–100%)"

def fmt_score(s, mode: str) -> str:
    if pd.isna(s):
        return "N/A"
    v = float(s)
    if mode == "Percentage (0–100%)":
        return f"{v / MAX_SCORE * 100:.0f}%"
    if mode == "x / 5":
        return f"{v:.1f} / 5"
    return f"{v:.2f}"


def to_chart_val(s, mode: str) -> float:
    if pd.isna(s):
        return float("nan")
    v = float(s)
    return v / MAX_SCORE * 100 if mode == "Percentage (0–100%)" else v


def apply_score_mode(series: pd.Series, mode: str) -> pd.Series:
    if mode == "Percentage (0–100%)":
        return series / MAX_SCORE * 100
    return series


def score_range_label(mode: str) -> str:
    return "0–100%" if mode == "Percentage (0–100%)" else "1–5"


def adjusted_threshold(thr: float, mode: str) -> float:
    return thr / MAX_SCORE * 100 if mode == "Percentage (0–100%)" else thr


# ─────────────────────────────────────────────────────────────
# Location master matching
# ─────────────────────────────────────────────────────────────

@st.cache_data(show_spinner=False)
def load_locations_master(path: str = "locations_master.csv") -> pd.DataFrame:
    try:
        m = pd.read_csv(path, sep=None, engine="python", dtype=str)
        m.columns = [normalize_col(c) for c in m.columns]
        required = {"RawAddress", "RawName", "LocationCanonical", "CanonicalAddress", "MatchStatus"}
        if not required.issubset(set(m.columns)):
            return pd.DataFrame()
        if "RequiredPerMonth" not in m.columns:
            m["RequiredPerMonth"] = pd.NA
        m["RequiredPerMonth"] = pd.to_numeric(m["RequiredPerMonth"], errors="coerce")
        m["RawAddress_norm"] = m["RawAddress"].apply(normalize_text)
        m["RawName_norm"] = m["RawName"].apply(normalize_text)
        return m
    except FileNotFoundError:
        return pd.DataFrame()


def match_location(addr: str, name: str, master: pd.DataFrame, threshold: int = 90) -> Tuple[str, str, float, float, str]:
    if master.empty:
        return ("", "", float("nan"), 0.0, "NO_MASTER")
    an, nn = normalize_text(addr), normalize_text(name)

    def req(row):
        v = row.get("RequiredPerMonth", pd.NA)
        return float(v) if pd.notna(v) else float("nan")

    hit = master.loc[master["RawAddress_norm"] == an]
    if not hit.empty:
        r = hit.iloc[0]
        return (r["LocationCanonical"], r["CanonicalAddress"], req(r), 100.0, "EXACT_ADDR")
    hit = master.loc[master["RawName_norm"] == nn]
    if not hit.empty:
        r = hit.iloc[0]
        return (r["LocationCanonical"], r["CanonicalAddress"], req(r), 100.0, "EXACT_NAME")
    if an and len(an) >= 10:
        best = process.extractOne(an, master["RawAddress_norm"].tolist(), scorer=fuzz.token_sort_ratio)
        if best and best[1] >= threshold:
            r = master.iloc[best[2]]
            return (r["LocationCanonical"], r["CanonicalAddress"], req(r), float(best[1]), "FUZZY_ADDR")
    if nn and len(nn) >= 4:
        best = process.extractOne(nn, master["RawName_norm"].tolist(), scorer=fuzz.token_sort_ratio)
        if best and best[1] >= threshold:
            r = master.iloc[best[2]]
            return (r["LocationCanonical"], r["CanonicalAddress"], req(r), float(best[1]), "FUZZY_NAME")
    return ("", "", float("nan"), 0.0, "NO_MATCH")


def quality_status(avg: float, pct_below: float) -> str:
    if pd.isna(avg):
        return "Unknown"
    if avg < 3.0 or pct_below >= 40:
        return "Red"
    if avg < 3.5 or pct_below >= 15:
        return "Yellow"
    return "Green"


def status_dot(s: str) -> str:
    return {"Red": "🔴", "Yellow": "🟡", "Green": "🟢", "Unknown": "⚪"}.get(s, "⚪")


def status_color(s: str) -> str:
    return {"Red": RED, "Yellow": "#FBBF24", "Green": GREEN}.get(s, "#94A3B8")


# ─────────────────────────────────────────────────────────────
# Complaint helpers — thin wrappers over database.py
# ─────────────────────────────────────────────────────────────

def auto_complaint_from_inspection(location: str, insp_date: str, score: float,
                                   area: str, notes: str, insp_name: str) -> None:
    db.add_complaint(
        source="Inspection",
        location=location,
        date_reported=insp_date,
        area=area,
        notes=(
            f"Auto-flagged: score {score:.1f}/4 ({score/MAX_SCORE*100:.0f}%) below threshold. "
            f"Inspector: {insp_name}. Notes: {notes}"
        ),
        deadline="",
    )


# ─────────────────────────────────────────────────────────────
# AI assistant
# ─────────────────────────────────────────────────────────────

QUICK_QUESTIONS = [
    "Which 5 locations have the lowest average score right now?",
    "Which inspector has done the most inspections and what's their avg score?",
    "What are the most common issues found in the inspection notes?",
    "Which locations haven't been visited this month?",
    "List all inspections with Corrective Actions required, with deadline.",
    "Which area — Restrooms, Common Areas, Offices, or Breakroom — needs most attention?",
    "Write an executive summary of current quality for my boss.",
    "Which locations are at risk of losing the client?",
]


def build_ai_context(df: pd.DataFrame) -> str:
    lines = [
        "Company: BluMont Building Services (commercial cleaning, Utah)",
        f"Total inspections: {len(df)}",
        f"Date range: {df['InspectionDateTime'].min()} → {df['InspectionDateTime'].max()}",
        f"Unique locations: {df['LocationDisplay'].nunique()}",
        f"Avg score (raw 1–5): {df['OverallScore'].mean():.2f}",
        "",
    ]
    show = [c for c in [
        "LocationDisplay", "InspectorNormalized", "ManagerName", "InspectionDateTime",
        "OverallScore", "RestauromsScore", "Common AreasScore", "OfficesScore", "BreakroomScore",
        "Inspector Notes / Observations (Optional)", "Corrective Actions Required",
        "Deadline for Correction", "Month",
    ] if c in df.columns]
    csv_str = df[show].to_csv(index=False)
    if len(csv_str) > 9000:
        csv_str = csv_str[:9000] + "\n...(truncated)"
    lines.append("DATA:\n" + csv_str)
    return "\n".join(lines)


def ask_claude(question: str, ctx: str, api_key: str) -> str:
    try:
        import anthropic as _anth
        client = _anth.Anthropic(api_key=api_key)
        msg = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=1024,
            system=(
                "You are a sharp operations analyst for BluMont Building Services, "
                "a commercial cleaning company in Utah. Answer concisely, use bullet "
                "points or markdown tables when helpful. Be direct and actionable."
            ),
            messages=[{"role": "user", "content": f"{ctx}\n\nQuestion: {question}"}],
        )
        return msg.content[0].text
    except ImportError:
        return "❌ Run `pip install anthropic` first."
    except Exception as e:
        return f"❌ {e}"


# ─────────────────────────────────────────────────────────────
# Executive summary
# ─────────────────────────────────────────────────────────────

def build_exec_summary(f: pd.DataFrame, low_thr: float, default_rpm: int) -> List[Dict]:
    bullets: List[Dict] = []
    total = len(f)
    bullets.append({"text": f"{total} inspection{'s' if total!=1 else ''} in selected period.", "cls": ""})

    avg = f["OverallScore"].mean()
    if pd.notna(avg):
        pct = avg / MAX_SCORE * 100
        cls = "good" if avg >= 3.5 else "alert" if avg < 3.0 else "warn"
        bullets.append({"text": f"Avg quality score: {avg:.2f}/{MAX_SCORE} ({pct:.0f}%)", "cls": cls})

    loc_avg = f.groupby("LocationDisplay")["OverallScore"].mean()
    red_locs = loc_avg[loc_avg < 3.0]
    if not red_locs.empty:
        names = ", ".join(red_locs.index[:3])
        sfx = f" (+{len(red_locs)-3} more)" if len(red_locs) > 3 else ""
        bullets.append({"text": f"⚠ {len(red_locs)} location(s) below 3.0: {names}{sfx}", "cls": "alert"})
    else:
        bullets.append({"text": "All locations meeting minimum score threshold.", "cls": "good"})

    if "Corrective Actions Required" in f.columns:
        ca_total = f[f["Corrective Actions Required"].astype(str).str.lower().isin(["yes","sim","true"])].shape[0]
        ca_pct = ca_total / total * 100 if total else 0
        cls = "alert" if ca_pct > 20 else "warn" if ca_pct > 5 else "good"
        bullets.append({"text": f"Corrective actions needed: {ca_total} ({ca_pct:.0f}% of inspections)", "cls": cls})

        # 12-month improvement story
        if f["Month"].notna().any() and f["InspectionDateTime"].dt.to_period("M").nunique() >= 3:
            monthly_ca = (
                f.assign(_yr=f["InspectionDateTime"].dt.to_period("M"))
                .groupby("_yr")
                .apply(lambda g: g["Corrective Actions Required"].astype(str).str.lower().isin(["yes","sim","true"]).mean() * 100)
            )
            if len(monthly_ca) >= 2:
                first_m_pct = monthly_ca.iloc[0]
                last_m_pct  = monthly_ca.iloc[-1]
                if first_m_pct > last_m_pct:
                    drop = first_m_pct - last_m_pct
                    bullets.append({"text": f"✅ Quality improving: corrective actions dropped from {first_m_pct:.0f}% → {last_m_pct:.0f}% (↓{drop:.0f}pp since first month).", "cls": "good"})

    if f["Month"].notna().any():
        cur = f["InspectionDateTime"].dt.to_period("M").max()
        this_m = f[f["InspectionDateTime"].dt.to_period("M") == cur]
        covered = this_m["LocationDisplay"].nunique()
        total_locs = f["LocationDisplay"].nunique()
        pct_cov = covered/total_locs*100 if total_locs else 0
        cls = "good" if pct_cov>=80 else "alert" if pct_cov<50 else "warn"
        bullets.append({"text": f"Latest month: {covered}/{total_locs} locations visited ({pct_cov:.0f}% coverage).", "cls": cls})

    insp_avg = f.groupby("InspectorNormalized")["OverallScore"].agg(["mean","count"])
    insp_avg = insp_avg[insp_avg["count"] >= 5]  # only inspectors with meaningful data
    if not insp_avg.empty:
        best_name = insp_avg.sort_values("mean", ascending=False).index[0]
        best = insp_avg.loc[best_name]
        bullets.append({"text": f"Top inspector: {best_name} (avg {best['mean']:.2f}/{MAX_SCORE}, {int(best['count'])} inspections).", "cls": "good"})

    return bullets


# ─────────────────────────────────────────────────────────────
# Page setup
# ─────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="BluMont | Inspection Dashboard",
    page_icon="🏢",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Init database ────────────────────────────────────────────
db.init_db()

# ── Login gate ───────────────────────────────────────────────
if not st.session_state.get("authenticated"):
    show_login_page()   # calls st.stop() — nothing below runs

st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


# ── Header ──────────────────────────────────────────────────
st.markdown(f"""
<div style="
    background:linear-gradient(135deg,{NAVY} 0%,{BLUE} 100%);
    padding:1.75rem 2.5rem 1.5rem; border-radius:0 0 20px 20px;
    margin-bottom:1.5rem; box-shadow:0 4px 20px rgba(11,45,107,0.18);
">
  <div style="display:flex;align-items:center;gap:1.25rem;">
    <div style="width:52px;height:52px;border-radius:14px;background:rgba(255,255,255,0.15);
                display:flex;align-items:center;justify-content:center;font-size:1.7rem;flex-shrink:0;">🏢</div>
    <div>
      <h1 style="margin:0;color:white;font-size:1.55rem;font-weight:700;letter-spacing:-0.02em;">
        BluMont Building Services
      </h1>
      <p style="margin:0.2rem 0 0;color:rgba(255,255,255,0.72);font-size:0.86rem;">
        Inspection Quality Dashboard &nbsp;·&nbsp; Licensed · Insured · Reliable
      </p>
    </div>
    <div style="margin-left:auto;text-align:right;">
      <p style="margin:0;color:rgba(255,255,255,0.55);font-size:0.72rem;">Designed by</p>
      <p style="margin:0;color:white;font-size:0.86rem;font-weight:600;">Nefi Leite</p>
      <a href="https://www.blumontservices.com" style="color:rgba(255,255,255,0.6);font-size:0.72rem;text-decoration:none;">
        blumontservices.com
      </a>
    </div>
  </div>
</div>
""", unsafe_allow_html=True)


# ── Sidebar ─────────────────────────────────────────────────
with st.sidebar:
    # ── Logged-in user ──────────────────────────────────────
    user_name = st.session_state.get("user_name", "User")
    user_role = st.session_state.get("user_role", "viewer")
    st.markdown(f"""
    <div style="padding:0.75rem 0 0.5rem;">
      <p style="margin:0;font-size:0.72rem;color:rgba(255,255,255,0.5);text-transform:uppercase;letter-spacing:0.07em;">Signed in as</p>
      <p style="margin:0.1rem 0 0;font-size:0.95rem;color:white;font-weight:600;">👤 {user_name}</p>
      <p style="margin:0;font-size:0.75rem;color:rgba(255,255,255,0.55);">{user_role.title()}</p>
    </div>
    """, unsafe_allow_html=True)
    if st.button("Sign Out", use_container_width=True):
        for key in ["authenticated","user_name","user_role","username"]:
            st.session_state.pop(key, None)
        st.rerun()

    st.markdown("---")
    st.markdown("## 📂 Data Source")
    uploaded = st.file_uploader("Upload Excel (.xlsx)", type=["xlsx"])
    excel_path = st.text_input("Or file path", value="")

    st.markdown("---")
    st.markdown("## 🤖 AI Assistant")
    ai_key = st.text_input(
        "Anthropic API Key",
        value=os.environ.get("ANTHROPIC_API_KEY", ""),
        type="password",
        placeholder="sk-ant-...",
    )
    if ai_key:
        st.markdown("✅ AI ready")

    st.markdown("---")
    st.markdown("## ⚙️ Ops Settings")
    default_rpm = st.number_input("Required visits / location / month", 0, 31, 2, 1)
    fuzzy_thr = st.slider("Match strictness", 70, 98, 90, 1)

    st.markdown("---")
    st.markdown("## 🔍 Filters")


@st.cache_data(show_spinner=False)
def load_excel(f, path: str) -> pd.DataFrame:
    if f is not None:
        return pd.read_excel(f, engine="openpyxl")
    if path.strip():
        return pd.read_excel(path.strip(), engine="openpyxl")
    return pd.DataFrame()


df_raw = load_excel(uploaded, excel_path)

if df_raw.empty:
    st.markdown(f"""
    <div style="background:white;border-radius:16px;padding:3rem 2rem;text-align:center;
                box-shadow:0 2px 12px rgba(0,0,0,0.06);border:2px dashed #CBD5E1;margin-top:1rem;">
      <div style="font-size:3rem;margin-bottom:1rem;">📊</div>
      <h3 style="color:{NAVY};margin:0 0 0.5rem;">Upload your inspection report</h3>
      <p style="color:{MUTED};margin:0;">Drop your Excel file in the sidebar to get started.</p>
    </div>
    """, unsafe_allow_html=True)
    st.stop()


# ── Process data ────────────────────────────────────────────
df = df_raw.copy()
df.columns = [normalize_col(c) for c in df.columns]

mapping = guess_columns(df)
areas   = area_score_columns(df)

loc_name_col  = mapping["location_name"]  if mapping["location_name"]  and mapping["location_name"]  in df.columns else None
loc_addr_col  = mapping["location_address"] if mapping["location_address"] and mapping["location_address"] in df.columns else None
inspector_col = mapping["inspector"]      if mapping["inspector"]      and mapping["inspector"]      in df.columns else None
full_name_col = mapping["full_name"]      if mapping["full_name"]      and mapping["full_name"]      in df.columns else None
status_col    = mapping["status"]         if mapping["status"]         and mapping["status"]         in df.columns else None

df["InspectionDateTime"] = safe_datetime(df, mapping["submission_date"] or "", mapping["submission_time"])
df["InspectionDate"] = df["InspectionDateTime"].dt.date

df["OverallScore"] = (
    to_numeric_series(df[mapping["overall_score"]])
    if mapping["overall_score"] and mapping["overall_score"] in df.columns
    else pd.NA
)

for area_name, col in areas.items():
    df[f"{area_name}Score"] = to_numeric_series(df[col]) if col and col in df.columns else pd.NA

df["InspectorNormalized"] = (
    df[inspector_col].apply(normalize_inspector) if inspector_col
    else pd.Series(["Unknown"] * len(df))
)

# Manager = full_name (person who submitted the form)
df["ManagerName"] = (
    df[full_name_col].str.strip() if full_name_col
    else df["InspectorNormalized"]
)

df = add_month_week(df, "InspectionDateTime")

raw_addr = df[loc_addr_col].astype(str) if loc_addr_col else pd.Series(["Unknown"] * len(df))
raw_name = df[loc_name_col].astype(str) if loc_name_col else pd.Series([""] * len(df))
df["BuildingName"] = raw_name.str.strip()

parsed = raw_addr.apply(parse_address)
df["AddressUS"] = [p[0] for p in parsed]
df["MapsURL"]   = [p[1] for p in parsed]

master = load_locations_master()
if not master.empty:
    matched = [match_location(a, n, master, fuzzy_thr) for a, n in zip(raw_addr, raw_name)]
    df["LocationCanonical"]    = [t[0] for t in matched]
    df["LocationMatchScore"]   = [t[3] for t in matched]
    df["LocationMatchType"]    = [t[4] for t in matched]
    df["RequiredPerMonth_M"]   = [t[2] for t in matched]
else:
    df["LocationCanonical"]  = ""
    df["LocationMatchScore"] = 0.0
    df["LocationMatchType"]  = "NO_MASTER"
    df["RequiredPerMonth_M"] = float("nan")


def _display(row: pd.Series) -> str:
    if row["LocationMatchScore"] > 0 and row["LocationCanonical"]:
        return row["LocationCanonical"]
    b = row["BuildingName"]
    if b and b not in ("Unknown", "nan", ""):
        return b
    return row["AddressUS"]

df["LocationDisplay"] = df.apply(_display, axis=1)
df["RequiredPerMonth"] = df["RequiredPerMonth_M"].where(
    pd.notna(df["RequiredPerMonth_M"]), float(default_rpm)
)


# ── Sidebar filters ─────────────────────────────────────────
with st.sidebar:
    min_dt = pd.to_datetime(df["InspectionDateTime"].min(), errors="coerce")
    max_dt = pd.to_datetime(df["InspectionDateTime"].max(), errors="coerce")

    if pd.isna(min_dt) or pd.isna(max_dt):
        date_range = None
    else:
        date_range = st.date_input(
            "Date range",
            value=(min_dt.date(), max_dt.date()),
            min_value=min_dt.date(),
            max_value=max_dt.date(),
        )

    all_locs = sorted(df["LocationDisplay"].dropna().astype(str).unique())
    sel_locs = st.multiselect("Location", options=all_locs,
                              help="Select one location to see its detail view")

    all_insp = sorted(df["InspectorNormalized"].dropna().astype(str).unique())
    sel_insp = st.multiselect("Inspector / Manager", options=all_insp)

    sel_status: list = []
    if status_col:
        sel_status = st.multiselect("Status", options=sorted(df[status_col].dropna().astype(str).unique()))

    st.markdown("---")
    st.markdown("<p style='font-size:0.76rem;color:rgba(255,255,255,0.4);'>BluMont © 2025</p>",
                unsafe_allow_html=True)


# Apply filters
f = df.copy()
if date_range and len(date_range) == 2:
    s, e = date_range
    f = f[(f["InspectionDateTime"].dt.date >= s) & (f["InspectionDateTime"].dt.date <= e)]
if sel_locs:
    f = f[f["LocationDisplay"].isin(sel_locs)]
if sel_insp:
    f = f[f["InspectorNormalized"].isin(sel_insp)]
if status_col and sel_status:
    f = f[f[status_col].isin(sel_status)]

# ── Score transform for display ─────────────────────────────
f_display = f.copy()
f_display["OverallScoreDisplay"] = apply_score_mode(f_display["OverallScore"], SCORE_MODE)
for area_name in areas:
    col = f"{area_name}Score"
    if col in f_display.columns:
        f_display[f"{area_name}ScoreDisplay"] = apply_score_mode(f_display[col], SCORE_MODE)

low_thr_raw = 3.5   # always in 1-5 scale internally
display_low_thr = adjusted_threshold(low_thr_raw, SCORE_MODE)
scale_label = score_range_label(SCORE_MODE)
avg_raw = pd.to_numeric(f["OverallScore"], errors="coerce").mean()


# ─────────────────────────────────────────────────────────────
# Tabs
# ─────────────────────────────────────────────────────────────

tab_dash, tab_ai, tab_map, tab_complaints, tab_raw = st.tabs([
    "📊  Dashboard",
    "🤖  AI Assistant",
    "🗺️  Locations & Map",
    "⚠️  Complaints",
    "📋  Raw Data",
])


# ══════════════════════════════════════════════════════════════
# TAB 1 — DASHBOARD
# ══════════════════════════════════════════════════════════════

with tab_dash:

    # ── Location detail view (when exactly 1 selected) ──────
    if len(sel_locs) == 1:
        loc_name = sel_locs[0]
        loc_rows = f[f["LocationDisplay"] == loc_name]

        # Get manager(s) and inspector(s) for this location
        managers   = loc_rows["ManagerName"].dropna().unique()
        inspectors = loc_rows["InspectorNormalized"].dropna().unique()
        last_insp  = loc_rows["InspectionDateTime"].max()
        avg_loc    = loc_rows["OverallScore"].mean()
        avg_pct    = avg_loc / MAX_SCORE * 100 if pd.notna(avg_loc) else float("nan")
        maps_url   = loc_rows["MapsURL"].iloc[0] if len(loc_rows) else ""
        addr_us    = loc_rows["AddressUS"].iloc[0] if len(loc_rows) else "—"
        pct_below  = (loc_rows["OverallScore"] < low_thr_raw).mean() * 100
        loc_status = quality_status(avg_loc, pct_below)
        dot        = status_dot(loc_status)

        # Open complaints for this location
        n_open_comps = db.open_complaints_for_location(loc_name)

        st.markdown(f"""
        <div class="loc-detail-banner">
          <div style="display:flex;align-items:flex-start;gap:1.5rem;flex-wrap:wrap;">
            <div style="flex:1;min-width:200px;">
              <p style="margin:0;color:rgba(255,255,255,0.6);font-size:0.75rem;text-transform:uppercase;letter-spacing:0.08em;">
                Selected Location
              </p>
              <h2 style="margin:0.2rem 0 0.5rem;color:white;font-size:1.4rem;font-weight:700;">
                {dot} {loc_name}
              </h2>
              <p style="margin:0;color:rgba(255,255,255,0.75);font-size:0.84rem;">
                📍 {addr_us}
              </p>
            </div>
            <div style="display:flex;gap:2rem;flex-wrap:wrap;align-items:center;">
              <div style="text-align:center;">
                <p style="margin:0;color:rgba(255,255,255,0.55);font-size:0.72rem;text-transform:uppercase;">Avg Score</p>
                <p style="margin:0;color:white;font-size:1.8rem;font-weight:700;">
                  {fmt_score(avg_loc, SCORE_MODE)}
                </p>
                <p style="margin:0;color:rgba(255,255,255,0.6);font-size:0.72rem;">{scale_label}</p>
              </div>
              <div style="text-align:center;">
                <p style="margin:0;color:rgba(255,255,255,0.55);font-size:0.72rem;text-transform:uppercase;">Inspections</p>
                <p style="margin:0;color:white;font-size:1.8rem;font-weight:700;">{len(loc_rows)}</p>
              </div>
              <div style="text-align:center;">
                <p style="margin:0;color:rgba(255,255,255,0.55);font-size:0.72rem;text-transform:uppercase;">Open Issues</p>
                <p style="margin:0;color:{'#FCA5A5' if n_open_comps>0 else '#86EFAC'};font-size:1.8rem;font-weight:700;">
                  {n_open_comps}
                </p>
              </div>
              <div style="text-align:center;">
                <p style="margin:0;color:rgba(255,255,255,0.55);font-size:0.72rem;text-transform:uppercase;">Last Visit</p>
                <p style="margin:0;color:white;font-size:0.95rem;font-weight:600;">
                  {last_insp.strftime('%b %d, %Y') if pd.notna(last_insp) else '—'}
                </p>
              </div>
            </div>
          </div>
          <div style="margin-top:1rem;padding-top:0.75rem;border-top:1px solid rgba(255,255,255,0.15);
                      display:flex;gap:2rem;flex-wrap:wrap;">
            <div>
              <span style="color:rgba(255,255,255,0.55);font-size:0.75rem;">👤 Manager(s):&nbsp;</span>
              <span style="color:white;font-size:0.84rem;font-weight:500;">{' · '.join(managers) if len(managers) else '—'}</span>
            </div>
            <div>
              <span style="color:rgba(255,255,255,0.55);font-size:0.75rem;">🔍 Inspector(s):&nbsp;</span>
              <span style="color:white;font-size:0.84rem;font-weight:500;">{' · '.join(inspectors) if len(inspectors) else '—'}</span>
            </div>
            {'<a href="' + maps_url + '" target="_blank" style="color:rgba(255,255,255,0.75);font-size:0.82rem;margin-left:auto;">🗺️ Open in Google Maps →</a>' if maps_url else ''}
          </div>
        </div>
        """, unsafe_allow_html=True)

        # Inspection history for this location
        st.markdown(f'<p class="section-header">Inspection History — {loc_name}</p>', unsafe_allow_html=True)

        hist_cols = ["InspectionDateTime", "ManagerName", "InspectorNormalized", "OverallScore"]
        area_score_display_cols = [f"{k}Score" for k in areas if f"{k}Score" in loc_rows.columns]
        extra_cols = []
        for key in ["corrective_actions", "notes", "deadline"]:
            col = mapping.get(key)
            if col and col in loc_rows.columns:
                extra_cols.append(col)
        hist_show = hist_cols + area_score_display_cols + extra_cols

        hist_df = loc_rows[[c for c in hist_show if c in loc_rows.columns]].copy()
        # Format score columns
        for col in ["OverallScore"] + area_score_display_cols:
            if col in hist_df.columns:
                hist_df[col] = hist_df[col].apply(lambda v: fmt_score(v, SCORE_MODE))
        hist_df = hist_df.rename(columns={
            "InspectionDateTime": "Date",
            "ManagerName": "Manager",
            "InspectorNormalized": "Inspector",
            "OverallScore": f"Overall ({scale_label})",
        })
        st.dataframe(hist_df, use_container_width=True, hide_index=True)

        # Score trend for this location
        trend_loc = loc_rows.dropna(subset=["InspectionDateTime", "OverallScore"]).copy()
        trend_loc = trend_loc.sort_values("InspectionDateTime")
        if len(trend_loc) > 1:
            trend_loc["ScoreDisplay"] = apply_score_mode(trend_loc["OverallScore"], SCORE_MODE)
            fig = go.Figure()
            fig.add_trace(go.Scatter(
                x=trend_loc["InspectionDateTime"],
                y=trend_loc["ScoreDisplay"],
                mode="lines+markers+text",
                text=trend_loc["ScoreDisplay"].apply(lambda v: f"{v:.1f}" if pd.notna(v) else ""),
                textposition="top center",
                line=dict(color=SKY, width=2.5),
                marker=dict(color=NAVY, size=8),
                fill="tozeroy",
                fillcolor="rgba(41,182,246,0.10)",
            ))
            fig.add_hline(y=display_low_thr, line_dash="dash", line_color=YELLOW,
                          annotation_text="Threshold")
            fig.update_layout(
                title=f"Score Trend — {loc_name}",
                yaxis_title=f"Score ({scale_label})",
                **PLOTLY_LAYOUT
            )
            st.plotly_chart(fig, use_container_width=True)

        st.markdown("---")

    # ── Executive summary ────────────────────────────────────
    bullets = build_exec_summary(f, low_thr_raw, default_rpm)
    items_html = "\n".join(f'<li class="{b["cls"]}">{b["text"]}</li>' for b in bullets)
    st.markdown(f"""
    <div class="exec-summary">
      <h4>📋 Executive Summary</h4>
      <ul>{items_html}</ul>
    </div>
    """, unsafe_allow_html=True)

    # ── KPIs ─────────────────────────────────────────────────
    k1, k2, k3, k4, k5 = st.columns(5)
    low_count = (pd.to_numeric(f["OverallScore"], errors="coerce") < low_thr_raw).sum()
    with k1:
        st.metric("Total Inspections", int(len(f)))
    with k2:
        st.metric(f"Avg Score ({scale_label})", fmt_score(avg_raw, SCORE_MODE))
    with k3:
        st.metric("Locations Covered", int(f["LocationDisplay"].nunique()))
    with k4:
        st.metric(f"Below Threshold", int(low_count))
    with k5:
        if "Corrective Actions Required" in f.columns:
            ca = f[f["Corrective Actions Required"].astype(str).str.lower().isin(["yes","sim"])].shape[0]
            st.metric("Open Corrective Actions", int(ca))
        else:
            st.metric("Inspectors", int(f["InspectorNormalized"].nunique()))

    low_thr_display_slider = st.slider(
        f"Low-score threshold ({scale_label})",
        min_value=0.0 if SCORE_MODE == "Percentage (0–100%)" else 1.0,
        max_value=100.0 if SCORE_MODE == "Percentage (0–100%)" else 5.0,
        value=display_low_thr,
        step=1.0 if SCORE_MODE == "Percentage (0–100%)" else 0.1,
    )

    st.markdown("---")

    # ── Monthly Trend (12-month view) ────────────────────────
    if f["InspectionDateTime"].notna().any() and f["InspectionDateTime"].dt.to_period("M").nunique() >= 2:
        st.markdown('<p class="section-header">Monthly Performance Trends</p>', unsafe_allow_html=True)

        monthly_trend = (
            f.assign(_mo=f["InspectionDateTime"].dt.to_period("M"))
            .groupby("_mo")
            .agg(
                inspections=("OverallScore", "count"),
                avg_score=("OverallScore", "mean"),
            )
            .reset_index()
        )
        monthly_trend["_mo_str"] = monthly_trend["_mo"].astype(str)
        monthly_trend["avg_pct"] = (monthly_trend["avg_score"] / MAX_SCORE * 100).round(1)

        if "Corrective Actions Required" in f.columns:
            ca_monthly = (
                f.assign(_mo=f["InspectionDateTime"].dt.to_period("M"))
                .groupby("_mo")
                .apply(lambda g: g["Corrective Actions Required"].astype(str).str.lower().isin(["yes","sim","true"]).mean() * 100)
                .reset_index(name="ca_pct")
            )
            ca_monthly["_mo_str"] = ca_monthly["_mo"].astype(str)
            monthly_trend = monthly_trend.merge(ca_monthly[["_mo_str","ca_pct"]], on="_mo_str", how="left")
        else:
            monthly_trend["ca_pct"] = 0.0

        mt1, mt2 = st.columns(2)
        with mt1:
            fig_mt = go.Figure()
            fig_mt.add_trace(go.Scatter(
                x=monthly_trend["_mo_str"], y=monthly_trend["avg_pct"],
                mode="lines+markers+text",
                text=[f"{v:.0f}%" for v in monthly_trend["avg_pct"]],
                textposition="top center",
                line=dict(color=BLUE, width=3),
                marker=dict(color=NAVY, size=9),
                fill="tozeroy", fillcolor="rgba(21,101,192,0.08)",
                name="Avg Score %",
            ))
            fig_mt.update_layout(
                title="Monthly Avg Quality Score",
                yaxis_title="Score %", yaxis_range=[0, 110],
                **PLOTLY_LAYOUT
            )
            st.plotly_chart(fig_mt, use_container_width=True)

        with mt2:
            bar_colors = ["#EF4444" if v > 20 else "#FBBF24" if v > 5 else "#22C55E"
                          for v in monthly_trend["ca_pct"]]
            fig_ca = go.Figure(go.Bar(
                x=monthly_trend["_mo_str"], y=monthly_trend["ca_pct"].round(1),
                marker_color=bar_colors,
                text=[f"{v:.0f}%" for v in monthly_trend["ca_pct"]],
                textposition="outside",
                name="Corrective Actions %",
            ))
            fig_ca.update_layout(
                title="Monthly Corrective Action Rate",
                yaxis_title="% of Inspections", yaxis_range=[0, max(monthly_trend["ca_pct"].max() * 1.3, 10)],
                **PLOTLY_LAYOUT
            )
            st.plotly_chart(fig_ca, use_container_width=True)

        # Monthly inspections volume bar
        fig_vol = go.Figure(go.Bar(
            x=monthly_trend["_mo_str"], y=monthly_trend["inspections"],
            marker_color=SKY,
            text=monthly_trend["inspections"],
            textposition="outside",
            name="Inspections",
        ))
        fig_vol.update_layout(
            title="Inspections Volume by Month",
            yaxis_title="# Inspections",
            **PLOTLY_LAYOUT
        )
        st.plotly_chart(fig_vol, use_container_width=True)

        st.markdown("---")

    # ── Charts ───────────────────────────────────────────────
    c1, c2 = st.columns([2, 1])
    with c1:
        trend = f_display.dropna(subset=["InspectionDateTime"]).copy()
        trend["Day"] = trend["InspectionDateTime"].dt.date
        trend_g = trend.groupby("Day", as_index=False)["OverallScoreDisplay"].mean()
        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=trend_g["Day"], y=trend_g["OverallScoreDisplay"],
            mode="lines+markers",
            line=dict(color=BLUE, width=2.5), marker=dict(color=NAVY, size=6),
            fill="tozeroy", fillcolor="rgba(21,101,192,0.08)",
        ))
        fig.add_hline(y=low_thr_display_slider, line_dash="dash", line_color=YELLOW,
                      annotation_text=f"Threshold", annotation_position="top left")
        fig.update_layout(title=f"Overall Score Trend ({scale_label})",
                          yaxis_title=scale_label, **PLOTLY_LAYOUT)
        st.plotly_chart(fig, use_container_width=True)

    with c2:
        fig = px.histogram(f_display, x="OverallScoreDisplay", nbins=15,
                           title=f"Score Distribution ({scale_label})",
                           color_discrete_sequence=[BLUE])
        fig.update_layout(**PLOTLY_LAYOUT)
        st.plotly_chart(fig, use_container_width=True)

    c3, c4 = st.columns(2)
    with c3:
        top15 = (f_display.groupby("LocationDisplay", as_index=False)["OverallScoreDisplay"]
                 .mean().sort_values("OverallScoreDisplay").tail(15))
        fig = px.bar(top15, x="OverallScoreDisplay", y="LocationDisplay", orientation="h",
                     title="Top 15 Locations", color_discrete_sequence=[GREEN])
        fig.update_layout(**PLOTLY_LAYOUT)
        st.plotly_chart(fig, use_container_width=True)
    with c4:
        w15 = (f_display.groupby("LocationDisplay", as_index=False)["OverallScoreDisplay"]
               .mean().sort_values("OverallScoreDisplay").head(15))
        fig = px.bar(w15, x="OverallScoreDisplay", y="LocationDisplay", orientation="h",
                     title="Needs Attention — Bottom 15", color_discrete_sequence=[RED])
        fig.update_layout(**PLOTLY_LAYOUT)
        st.plotly_chart(fig, use_container_width=True)

    st.markdown("---")

    # ── Location status table ────────────────────────────────
    st.markdown(f'<p class="section-header">Location Status & Monthly Coverage</p>', unsafe_allow_html=True)

    if f["InspectionDateTime"].notna().any():
        months = sorted(f["InspectionDateTime"].dropna().dt.to_period("M").astype(str).unique())
    else:
        months = []
    cov_month = (
        st.selectbox("Coverage month", months, index=len(months)-1 if months else 0)
        if months else None
    )

    loc_sum = (
        f.groupby("LocationDisplay", as_index=False)
        .agg(total=("OverallScore","count"), avg=("OverallScore","mean"), rpm=("RequiredPerMonth","max"))
    )
    # Add manager info per location
    loc_managers = (
        f.groupby("LocationDisplay")["ManagerName"]
        .apply(lambda x: " · ".join(sorted(x.dropna().astype(str).unique())))
        .reset_index().rename(columns={"ManagerName": "Manager(s)"})
    )
    loc_sum = loc_sum.merge(loc_managers, on="LocationDisplay", how="left")

    below_f = (
        f.assign(_b=(pd.to_numeric(f["OverallScore"], errors="coerce") < low_thr_raw))
        .groupby("LocationDisplay")["_b"].mean().reset_index().rename(columns={"_b": "pct_below"})
    )
    below_f["pct_below"] *= 100
    loc_sum = loc_sum.merge(below_f, on="LocationDisplay", how="left")
    loc_sum["Status"] = loc_sum.apply(lambda r: quality_status(r["avg"], r["pct_below"]), axis=1)

    if cov_month:
        mf = f[f["InspectionDateTime"].dt.to_period("M").astype(str) == cov_month]
        mc = mf.groupby("LocationDisplay").size().reset_index(name="this_month")
    else:
        mc = pd.DataFrame({"LocationDisplay":[], "this_month":[]})
    loc_sum = loc_sum.merge(mc, on="LocationDisplay", how="left")
    loc_sum["this_month"] = loc_sum["this_month"].fillna(0).astype(int)
    loc_sum["rpm"] = pd.to_numeric(loc_sum["rpm"], errors="coerce").fillna(default_rpm).astype(int)
    loc_sum["Gap"] = (loc_sum["rpm"] - loc_sum["this_month"]).clip(lower=0)
    loc_sum["Status"] = pd.Categorical(loc_sum["Status"], ["Red","Yellow","Green","Unknown"], ordered=True)
    loc_sum = loc_sum.sort_values(["Status","Gap","avg"], ascending=[True,False,True])
    loc_sum[""] = loc_sum["Status"].apply(status_dot)
    loc_sum["avg_display"] = loc_sum["avg"].apply(lambda v: fmt_score(v, SCORE_MODE))

    display_tbl = loc_sum[[
        "", "LocationDisplay", "Manager(s)", "Status",
        "this_month", "rpm", "Gap", "total", "avg_display", "pct_below"
    ]].rename(columns={
        "LocationDisplay": "Location",
        "this_month": "This Month",
        "rpm": "Required/Month",
        "total": "Total",
        "avg_display": f"Avg ({scale_label})",
        "pct_below": "% Below",
    })
    st.dataframe(display_tbl, use_container_width=True, hide_index=True)

    # Colored bar chart
    loc_sum["avg_display_val"] = apply_score_mode(loc_sum["avg"], SCORE_MODE)
    fig = px.bar(
        loc_sum.head(30),
        x="avg_display_val", y="LocationDisplay", color="Status", orientation="h",
        title=f"Worst 30 Locations — Status ({scale_label})",
        category_orders={"Status": ["Red","Yellow","Green","Unknown"]},
        color_discrete_map={"Red":RED,"Yellow":"#FBBF24","Green":GREEN,"Unknown":"#94A3B8"},
        hover_data={"Manager(s)": True},
    )
    fig.update_layout(**PLOTLY_LAYOUT, xaxis_title=f"Avg Score ({scale_label})", yaxis_title="")
    st.plotly_chart(fig, use_container_width=True)

    st.markdown("---")

    # ── Area breakdown ───────────────────────────────────────
    st.markdown(f'<p class="section-header">Area Quality Breakdown</p>', unsafe_allow_html=True)
    area_cols = [f"{k}Score" for k in areas]
    area_present = [c for c in area_cols if c in f.columns and f[c].notna().any()]
    if area_present:
        area_avg = (
            f[area_present].apply(pd.to_numeric, errors="coerce").mean()
            .reset_index().rename(columns={"index":"Area",0:"AvgRaw"})
        )
        area_avg["Area"] = area_avg["Area"].str.replace("Score","",regex=False)
        area_avg["AvgDisplay"] = apply_score_mode(area_avg["AvgRaw"], SCORE_MODE)
        area_max = 5.0 if area_avg["AvgRaw"].max() > 4.5 else MAX_SCORE
        area_avg["Color"] = area_avg["AvgRaw"].apply(
            lambda s: GREEN if s >= area_max * 0.85 else (YELLOW if s >= area_max * 0.70 else RED)
        )
        fig = px.bar(area_avg.sort_values("AvgDisplay"), x="AvgDisplay", y="Area",
                     orientation="h", title=f"Avg Score by Area ({scale_label})",
                     color="Color", color_discrete_map={GREEN:GREEN,YELLOW:"#FBBF24",RED:RED})
        fig.update_layout(**PLOTLY_LAYOUT, showlegend=False)
        st.plotly_chart(fig, use_container_width=True)

    st.markdown("---")

    # ── Inspector performance ────────────────────────────────
    st.markdown(f'<p class="section-header">Inspector Performance</p>', unsafe_allow_html=True)
    insp_df = (
        f.groupby("InspectorNormalized", as_index=False)
        .agg(Inspections=("OverallScore","count"), AvgRaw=("OverallScore","mean"))
    )
    insp_df["Avg %"] = (insp_df["AvgRaw"] / MAX_SCORE * 100).round(1).astype(str) + "%"
    insp_df = insp_df.drop(columns=["AvgRaw"]).rename(
        columns={"InspectorNormalized": "Inspector"}
    ).sort_values("Avg %", ascending=False)
    st.dataframe(insp_df, use_container_width=True, hide_index=True)


# ══════════════════════════════════════════════════════════════
# TAB 2 — AI ASSISTANT
# ══════════════════════════════════════════════════════════════

with tab_ai:
    st.markdown(f"""
    <div style="background:linear-gradient(135deg,{NAVY} 0%,{BLUE} 100%);
                padding:1.5rem 2rem;border-radius:14px;margin-bottom:1.5rem;">
      <h3 style="color:white;margin:0 0 0.25rem;font-size:1.1rem;">🤖 AI Inspection Analyst</h3>
      <p style="color:rgba(255,255,255,0.72);margin:0;font-size:0.85rem;">
        Ask anything about your data. Enter API key in sidebar.
      </p>
    </div>
    """, unsafe_allow_html=True)

    if not ai_key:
        st.info("🔑 Enter your Anthropic API key in the sidebar to enable AI.")
        st.markdown("""**What you can ask:**
- *"Which locations have the lowest scores?"*
- *"Write an executive summary for my boss"*
- *"Which area needs the most attention?"*""")
    else:
        st.markdown("**⚡ Quick Questions:**")
        cols = st.columns(2)
        quick_q = None
        for i, q in enumerate(QUICK_QUESTIONS):
            if cols[i%2].button(q, key=f"qbtn_{i}", use_container_width=True):
                quick_q = q

        st.markdown("---")
        custom_q = st.text_area("Or type your own:", placeholder="e.g. Which locations are behind on inspections?", height=80)
        ask_btn = st.button("Ask Claude →", type="primary")

        question = quick_q or (custom_q.strip() if ask_btn and custom_q.strip() else None)
        if question:
            with st.spinner("Analyzing…"):
                answer = ask_claude(question, build_ai_context(f), ai_key)
            st.markdown(f"""
            <div style="background:white;border-radius:12px;padding:1.25rem 1.5rem;
                        box-shadow:0 2px 8px rgba(0,0,0,0.07);border-left:4px solid {BLUE};margin-top:1rem;">
              <p style="color:{MUTED};font-size:0.8rem;margin:0 0 0.75rem;font-weight:600;">Q: {question}</p>
            """, unsafe_allow_html=True)
            st.markdown(answer)
            st.markdown("</div>", unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════
# TAB 3 — LOCATIONS & MAP
# ══════════════════════════════════════════════════════════════

with tab_map:
    addr_tbl = (
        f.groupby(["LocationDisplay","BuildingName","AddressUS","MapsURL"], as_index=False)
        .agg(inspections=("OverallScore","count"), avg=("OverallScore","mean"))
        .sort_values("LocationDisplay")
    )
    # Add manager names per location
    mgr_by_loc = (
        f.groupby("LocationDisplay")["ManagerName"]
        .apply(lambda x: " · ".join(sorted(x.dropna().astype(str).unique())))
        .reset_index()
    )
    addr_tbl = addr_tbl.merge(mgr_by_loc, on="LocationDisplay", how="left")

    search = st.text_input("🔍 Search location", placeholder="Name or address…")
    if search:
        mask = (addr_tbl["LocationDisplay"].str.contains(search, case=False, na=False) |
                addr_tbl["BuildingName"].str.contains(search, case=False, na=False) |
                addr_tbl["AddressUS"].str.contains(search, case=False, na=False))
        addr_tbl = addr_tbl[mask]

    m1, m2, m3 = st.columns(3)
    m1.metric("Locations shown", len(addr_tbl))
    m2.metric("Total inspections", int(addr_tbl["inspections"].sum()))
    m3.metric(f"Avg score ({scale_label})",
              fmt_score(addr_tbl["avg"].mean(), SCORE_MODE) if addr_tbl["avg"].notna().any() else "N/A")

    st.markdown("---")

    for _, row in addr_tbl.iterrows():
        sc = row["avg"]
        s = quality_status(sc, 0) if pd.notna(sc) else "Unknown"
        dot = status_dot(s)
        sc_str = fmt_score(sc, SCORE_MODE)
        mgr_str = row.get("ManagerName", "—") or "—"

        c_info, c_btn = st.columns([4, 1])
        with c_info:
            st.markdown(f"""
            <div style="background:white;border-radius:12px;padding:0.85rem 1.2rem;
                        box-shadow:0 1px 6px rgba(0,0,0,0.06);
                        border-left:4px solid {status_color(s)};margin-bottom:0.4rem;">
              <div style="font-weight:600;color:{NAVY};font-size:0.96rem;">{dot} {row['LocationDisplay']}</div>
              <div style="color:{MUTED};font-size:0.8rem;margin-top:0.2rem;">
                📍 {row['AddressUS']}&nbsp;&nbsp;·&nbsp;&nbsp;
                👤 {mgr_str}&nbsp;&nbsp;·&nbsp;&nbsp;
                ⭐ {sc_str}&nbsp;&nbsp;·&nbsp;&nbsp;
                {int(row['inspections'])} inspection{'s' if row['inspections']!=1 else ''}
              </div>
            </div>
            """, unsafe_allow_html=True)
        with c_btn:
            if row["MapsURL"]:
                st.link_button("Maps →", row["MapsURL"], use_container_width=True)

    st.markdown("---")
    addr_export = addr_tbl[["LocationDisplay","BuildingName","AddressUS","ManagerName","inspections","avg","MapsURL"]].rename(
        columns={"LocationDisplay":"Location","BuildingName":"Building","AddressUS":"US Address",
                 "ManagerName":"Manager(s)","inspections":"Inspections","avg":"Avg Score (1-5)","MapsURL":"Google Maps URL"}
    )
    st.download_button("⬇️ Download location list (CSV)",
                       data=addr_export.to_csv(index=False).encode("utf-8"),
                       file_name="blumont_locations.csv", mime="text/csv")


# ══════════════════════════════════════════════════════════════
# TAB 4 — COMPLAINTS
# ══════════════════════════════════════════════════════════════

with tab_complaints:
    comps_df = db.get_complaints()

    # ── Two columns: submit form + list ─────────────────────
    col_form, col_list = st.columns([1, 2])

    with col_form:
        st.markdown(f'<p class="section-header">➕ Submit New Complaint</p>', unsafe_allow_html=True)

        with st.form("complaint_form", clear_on_submit=True):
            source_opt = st.selectbox("Source", ["Client", "Manager / Inspector", "Other"])
            loc_opts = sorted(df["LocationDisplay"].dropna().astype(str).unique())
            comp_location = st.selectbox("Location", loc_opts)
            comp_date = st.date_input("Date reported", value=date.today())
            comp_area = st.selectbox("Area / Category", COMPLAINT_AREAS)
            comp_notes = st.text_area("Description / Notes", height=110,
                                      placeholder="Describe the issue clearly…")
            comp_deadline = st.date_input("Target fix date", value=date.today())
            submitted = st.form_submit_button("Submit Complaint", type="primary", use_container_width=True)

        if submitted:
            if comp_notes.strip():
                db.add_complaint(
                    source=source_opt,
                    location=comp_location,
                    date_reported=comp_date.isoformat(),
                    area=comp_area,
                    notes=comp_notes.strip(),
                    deadline=comp_deadline.isoformat(),
                )
                st.success(f"✅ Complaint submitted for **{comp_location}**")
                st.rerun()
            else:
                st.error("Please add a description before submitting.")

        st.markdown("---")

        # ── Auto-flag from bad inspections ──────────────────
        st.markdown(f'<p class="section-header">⚡ Auto-flag from Inspection</p>', unsafe_allow_html=True)
        bad = f[f["OverallScore"] < low_thr_raw].copy()
        if bad.empty:
            st.info("No inspections below threshold in current filter.")
        else:
            bad_opts = bad.apply(
                lambda r: f"{r['LocationDisplay']} — {r['InspectionDateTime'].strftime('%b %d') if pd.notna(r['InspectionDateTime']) else '?'} (score {fmt_score(r['OverallScore'], SCORE_MODE)})",
                axis=1
            ).tolist()
            sel_bad_idx = st.selectbox("Select inspection to flag", range(len(bad_opts)),
                                       format_func=lambda i: bad_opts[i])
            flag_area = st.selectbox("Area of concern", COMPLAINT_AREAS, key="flag_area")
            if st.button("🚩 Create complaint from this inspection", use_container_width=True):
                row = bad.iloc[sel_bad_idx]
                auto_complaint_from_inspection(
                    location=row["LocationDisplay"],
                    insp_date=row["InspectionDateTime"].strftime("%Y-%m-%d") if pd.notna(row["InspectionDateTime"]) else "",
                    score=float(row["OverallScore"]) if pd.notna(row["OverallScore"]) else 0.0,
                    area=flag_area,
                    notes=str(row.get("Inspector Notes / Observations (Optional)", "")) if "Inspector Notes / Observations (Optional)" in row.index else "",
                    insp_name=str(row["InspectorNormalized"]),
                )
                st.success("Complaint created!")
                st.rerun()

    with col_list:
        st.markdown(f'<p class="section-header">Complaint Tracker</p>', unsafe_allow_html=True)

        # ── Stats bar ──────────────────────────────────────
        stats = db.complaint_stats()
        cs1, cs2, cs3, cs4 = st.columns(4)
        cs1.metric("Total", stats["total"])
        cs2.metric("🔴 Open", stats["open"])
        cs3.metric("🟡 In Progress", stats["in_progress"])
        cs4.metric("🟢 Resolved", stats["resolved"])

        st.markdown("---")

        # Filters for complaint list
        flt_col1, flt_col2, flt_col3 = st.columns(3)
        flt_status = flt_col1.selectbox("Status", ["All"] + ALL_STATUSES, key="flt_s")
        all_comp_locs = sorted(comps_df["location"].unique().tolist()) if not comps_df.empty else []
        flt_loc    = flt_col2.selectbox("Location", ["All"] + all_comp_locs, key="flt_l")
        flt_area   = flt_col3.selectbox("Area", ["All"] + COMPLAINT_AREAS, key="flt_a")

        # Re-query with filters applied at DB level
        view_df = db.get_complaints(
            location=flt_loc if flt_loc != "All" else None,
            status=flt_status if flt_status != "All" else None,
            area=flt_area if flt_area != "All" else None,
        )

        if view_df.empty:
            st.info("No complaints match the selected filters.")
        else:
            for _, comp in view_df.iterrows():
                s = comp["status"]
                border_col = {STATUS_OPEN:RED, STATUS_IN_PROGRESS:YELLOW, STATUS_RESOLVED:GREEN}.get(s,"#94A3B8")

                with st.expander(
                    f"{s}  |  **{comp['location']}** — {comp['area']}  ({comp['date_reported']})",
                    expanded=(s == STATUS_OPEN)
                ):
                    st.markdown(f"""
                    <div style="display:grid;grid-template-columns:1fr 1fr;gap:0.5rem;
                                font-size:0.84rem;margin-bottom:0.75rem;color:{TEXT};">
                      <div><b>Source:</b> {comp['source']}</div>
                      <div><b>Area:</b> {comp['area']}</div>
                      <div><b>Reported:</b> {comp['date_reported']}</div>
                      <div><b>Fix by:</b> {comp['deadline'] or '—'}</div>
                      <div><b>ID:</b> <code style="font-size:0.72rem;color:{MUTED};">{comp['id']}</code></div>
                    </div>
                    <div style="background:#F8FAFC;border-radius:8px;padding:0.75rem;
                                font-size:0.88rem;margin-bottom:0.75rem;border-left:3px solid {border_col};">
                      {comp['notes']}
                    </div>
                    """, unsafe_allow_html=True)

                    if comp.get("resolved_notes"):
                        st.success(f"Resolution: {comp['resolved_notes']}")

                    if s != STATUS_RESOLVED:
                        uc1, uc2 = st.columns(2)
                        new_status = uc1.selectbox(
                            "Update status",
                            [st for st in ALL_STATUSES if st != comp["status"]],
                            key=f"us_{comp['id']}",
                        )
                        res_note = uc2.text_input("Resolution notes", key=f"rn_{comp['id']}", placeholder="What was done?")
                        if st.button("💾 Save update", key=f"upd_{comp['id']}", type="primary"):
                            db.update_complaint(comp["id"], new_status, res_note)
                            st.success("✅ Status updated!")
                            st.rerun()
                    else:
                        st.markdown(f"✅ **Resolved on** {comp['resolved_date']}")
                        if st.button("↩️ Re-open", key=f"reopen_{comp['id']}"):
                            db.update_complaint(comp["id"], STATUS_OPEN)
                            st.rerun()

        # Download complaints
        if not comps_df.empty:
            st.markdown("---")
            st.download_button(
                "⬇️ Export all complaints (CSV)",
                data=comps_df.to_csv(index=False).encode("utf-8"),
                file_name="blumont_complaints.csv",
                mime="text/csv",
            )


# ══════════════════════════════════════════════════════════════
# TAB 5 — RAW DATA
# ══════════════════════════════════════════════════════════════

with tab_raw:
    st.markdown(f'<p class="section-header">Filtered Inspections — {len(f)} rows</p>', unsafe_allow_html=True)

    preferred = []
    for key in ["location_name","location_address","inspector","status",
                "submission_date","submission_time","overall_score",
                "deadline","corrective_actions","notes"]:
        col = mapping.get(key)
        if col and col in f.columns:
            preferred.append(col)
    preferred += ["LocationDisplay","BuildingName","AddressUS","ManagerName",
                  "InspectorNormalized","InspectionDateTime","OverallScore","Month"]
    seen: set = set()
    preferred = [x for x in preferred if not (x in seen or seen.add(x))]
    cols_show = preferred + [c for c in f.columns if c not in preferred]

    st.dataframe(f[cols_show], use_container_width=True, hide_index=True)

    dl1, dl2 = st.columns(2)
    with dl1:
        st.download_button("⬇️ Download filtered data (CSV)",
                           data=f.to_csv(index=False).encode("utf-8"),
                           file_name="blumont_inspections.csv", mime="text/csv")
    with dl2:
        st.download_button("⬇️ Download location summary (CSV)",
                           data=display_tbl.to_csv(index=False).encode("utf-8"),
                           file_name="blumont_location_summary.csv", mime="text/csv")

    st.markdown("---")
    st.caption("BluMont Building Services · Inspection Quality Dashboard · Designed by Nefi Leite · blumontservices.com")
