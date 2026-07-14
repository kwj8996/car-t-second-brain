import sqlite3
import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
DB_PATH = BASE_DIR / "data" / "papers.db"


def get_conn():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def ensure_column(cur, table_name, column_name, column_type):
    cur.execute(f"PRAGMA table_info({table_name})")
    cols = [row[1] for row in cur.fetchall()]
    if column_name not in cols:
        cur.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_type}")


def init_db():
    conn = get_conn()
    cur = conn.cursor()

    cur.execute("""
    CREATE TABLE IF NOT EXISTS papers (
        pmid TEXT PRIMARY KEY,
        title TEXT,
        abstract TEXT,
        journal TEXT,
        pub_date TEXT,
        authors TEXT,
        doi TEXT,
        source_name TEXT,
        source_link TEXT,
        fetched_at TEXT DEFAULT CURRENT_TIMESTAMP
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS summaries (
        pmid TEXT PRIMARY KEY,
        summary_text TEXT,
        why_it_matters TEXT,
        modality TEXT,
        target TEXT,
        model_system TEXT,
        study_stage TEXT,
        priority TEXT,
        limitation TEXT,
        raw_json TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (pmid) REFERENCES papers (pmid)
    )
    """)

    ensure_column(cur, "papers", "publication_types", "TEXT")
    ensure_column(cur, "summaries", "score", "INTEGER")
    ensure_column(cur, "summaries", "scoring_notes", "TEXT")

    conn.commit()
    conn.close()


def paper_exists(pmid: str) -> bool:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT 1 FROM papers WHERE pmid = ?", (pmid,))
    row = cur.fetchone()
    conn.close()
    return row is not None


def summary_exists(pmid: str) -> bool:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT 1 FROM summaries WHERE pmid = ?", (pmid,))
    row = cur.fetchone()
    conn.close()
    return row is not None


def save_paper(paper: dict):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
    INSERT OR REPLACE INTO papers (
        pmid, title, abstract, journal, pub_date, authors, doi,
        source_name, source_link, publication_types
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        paper.get("pmid"),
        paper.get("title"),
        paper.get("abstract"),
        paper.get("journal"),
        paper.get("pub_date"),
        json.dumps(paper.get("authors", []), ensure_ascii=False),
        paper.get("doi"),
        paper.get("source_name"),
        paper.get("source_link"),
        json.dumps(paper.get("publication_types", []), ensure_ascii=False),
    ))
    conn.commit()
    conn.close()


def save_summary(pmid: str, summary: dict):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
    INSERT OR REPLACE INTO summaries (
        pmid, summary_text, why_it_matters, modality, target,
        model_system, study_stage, priority, limitation, raw_json,
        score, scoring_notes
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        pmid,
        summary.get("summary_text"),
        summary.get("why_it_matters"),
        summary.get("modality"),
        summary.get("target"),
        summary.get("model_system"),
        summary.get("study_stage"),
        summary.get("priority"),
        summary.get("limitation"),
        json.dumps(summary, ensure_ascii=False),
        summary.get("score"),
        summary.get("scoring_notes"),
    ))
    conn.commit()
    conn.close()
