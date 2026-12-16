"""
BluMont — Database layer
Supports: SQLite (local dev) + PostgreSQL (Supabase / cloud)

Local:  set nothing — uses blumont.db automatically
Cloud:  set DATABASE_URL in Streamlit secrets or environment variable
        e.g. postgresql://user:pass@host:5432/db
"""

import os
import uuid
from datetime import datetime, date
from typing import Optional
import pandas as pd
import streamlit as st

try:
    import sqlalchemy as sa
    from sqlalchemy import text
    _HAS_SA = True
except ImportError:
    _HAS_SA = False

import sqlite3  # always available as fallback

STATUS_OPEN        = "🔴 Open"
STATUS_IN_PROGRESS = "🟡 In Progress"
STATUS_RESOLVED    = "🟢 Resolved"

_CREATE_TABLE = """
    CREATE TABLE IF NOT EXISTS complaints (
        id             TEXT PRIMARY KEY,
        source         TEXT NOT NULL,
        location       TEXT NOT NULL,
        date_reported  TEXT NOT NULL,
        area           TEXT NOT NULL,
        notes          TEXT NOT NULL,
        deadline       TEXT DEFAULT '',
        status         TEXT NOT NULL DEFAULT '🔴 Open',
        resolved_date  TEXT DEFAULT '',
        resolved_notes TEXT DEFAULT '',
        created_at     TEXT NOT NULL
    )
"""

_CREATE_IDX_LOC    = "CREATE INDEX IF NOT EXISTS idx_loc    ON complaints(location)"
_CREATE_IDX_STATUS = "CREATE INDEX IF NOT EXISTS idx_status ON complaints(status)"


# ─────────────────────────────────────────────────────────────
# Connection helpers
# ─────────────────────────────────────────────────────────────

def _db_url() -> str:
    """Return the database URL — PostgreSQL if configured, otherwise SQLite."""
    def _is_real(url: str) -> bool:
        """Reject blank strings and unfilled template placeholders."""
        return bool(url) and "YOUR-HOST" not in url and "YOUR-PASSWORD" not in url

    # 1. Streamlit secrets (cloud deployment)
    try:
        url = str(st.secrets.get("DATABASE_URL", ""))
        if _is_real(url):
            return url
    except Exception:
        pass

    # 2. Environment variable
    url = os.getenv("DATABASE_URL", "")
    if _is_real(url):
        return url

    # 3. Local SQLite default
    base = os.path.dirname(os.path.abspath(__file__))
    return f"sqlite:///{os.path.join(base, 'blumont.db')}"


def _is_postgres(url: str) -> bool:
    return url.startswith("postgres")


@st.cache_resource(show_spinner=False)
def _engine():
    """Cached SQLAlchemy engine (created once per session)."""
    url = _db_url()
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql://", 1)
    return sa.create_engine(url, pool_pre_ping=True, pool_size=5, max_overflow=10) \
        if _is_postgres(url) \
        else sa.create_engine(url, connect_args={"check_same_thread": False})


def _exec(sql: str, params: dict | None = None, fetch: bool = False):
    """Run a SQL statement, return rows if fetch=True."""
    url = _db_url()
    if _HAS_SA:
        eng = _engine()
        with eng.connect() as conn:
            result = conn.execute(text(sql), params or {})
            if fetch:
                rows = result.fetchall()
                conn.close()
                return rows
            conn.commit()
    else:
        # Pure sqlite3 fallback (no SQLAlchemy installed)
        db_path = url.replace("sqlite:///", "")
        with sqlite3.connect(db_path) as conn:
            cur = conn.execute(sql, params or {})
            if fetch:
                return cur.fetchall()
            conn.commit()
    return []


# ─────────────────────────────────────────────────────────────
# Init
# ─────────────────────────────────────────────────────────────

def init_db() -> None:
    """Create tables + indexes. Safe to call every startup."""
    _exec(_CREATE_TABLE)
    try:
        _exec(_CREATE_IDX_LOC)
        _exec(_CREATE_IDX_STATUS)
    except Exception:
        pass  # indexes already exist or not supported


# ─────────────────────────────────────────────────────────────
# Complaints — CRUD
# ─────────────────────────────────────────────────────────────

def add_complaint(
    source: str,
    location: str,
    date_reported: str,
    area: str,
    notes: str,
    deadline: str = "",
) -> str:
    comp_id = f"COMP-{datetime.now().strftime('%Y%m%d%H%M%S')}-{str(uuid.uuid4())[:4].upper()}"
    _exec(
        """
        INSERT INTO complaints
            (id, source, location, date_reported, area, notes,
             deadline, status, resolved_date, resolved_notes, created_at)
        VALUES
            (:id, :source, :location, :date_reported, :area, :notes,
             :deadline, :status, :resolved_date, :resolved_notes, :created_at)
        """,
        {
            "id": comp_id, "source": source, "location": location,
            "date_reported": date_reported, "area": area, "notes": notes,
            "deadline": deadline or "", "status": STATUS_OPEN,
            "resolved_date": "", "resolved_notes": "",
            "created_at": datetime.now().isoformat(),
        },
    )
    return comp_id


def get_complaints(
    location: Optional[str] = None,
    status: Optional[str] = None,
    area: Optional[str] = None,
) -> pd.DataFrame:
    where, params = ["1=1"], {}
    if location:
        where.append("location = :location")
        params["location"] = location
    if status:
        where.append("status = :status")
        params["status"] = status
    if area:
        where.append("area = :area")
        params["area"] = area

    sql = f"SELECT * FROM complaints WHERE {' AND '.join(where)} ORDER BY created_at DESC"

    url = _db_url()
    if _HAS_SA:
        eng = _engine()
        df = pd.read_sql_query(text(sql), eng, params=params)
    else:
        db_path = url.replace("sqlite:///", "")
        with sqlite3.connect(db_path) as conn:
            conn.row_factory = sqlite3.Row
            df = pd.read_sql_query(sql, conn, params=params)

    for col in ["resolved_date", "resolved_notes", "deadline"]:
        if col in df.columns:
            df[col] = df[col].fillna("")

    return df


def update_complaint(
    comp_id: str,
    new_status: str,
    resolved_notes: str = "",
) -> None:
    resolved_date = date.today().isoformat() if new_status == STATUS_RESOLVED else ""
    _exec(
        """
        UPDATE complaints
        SET status=:status, resolved_date=:resolved_date, resolved_notes=:resolved_notes
        WHERE id=:id
        """,
        {"status": new_status, "resolved_date": resolved_date,
         "resolved_notes": resolved_notes, "id": comp_id},
    )


def delete_complaint(comp_id: str) -> None:
    _exec("DELETE FROM complaints WHERE id=:id", {"id": comp_id})


def complaint_stats() -> dict:
    rows = _exec(
        "SELECT status, COUNT(*) AS cnt FROM complaints GROUP BY status",
        fetch=True,
    )
    counts = {r[0]: r[1] for r in rows}
    return {
        "total":       sum(counts.values()),
        "open":        counts.get(STATUS_OPEN, 0),
        "in_progress": counts.get(STATUS_IN_PROGRESS, 0),
        "resolved":    counts.get(STATUS_RESOLVED, 0),
    }


def open_complaints_for_location(location: str) -> int:
    rows = _exec(
        "SELECT COUNT(*) FROM complaints WHERE location=:loc AND status != :res",
        {"loc": location, "res": STATUS_RESOLVED},
        fetch=True,
    )
    return rows[0][0] if rows else 0
