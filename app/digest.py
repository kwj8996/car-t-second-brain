import sqlite3
from pathlib import Path
from datetime import datetime, timedelta

BASE_DIR = Path(__file__).resolve().parents[1]
DB_PATH = BASE_DIR / "data" / "papers.db"
OUT_DIR = BASE_DIR / "data" / "digests"


def fetch_recent_papers(days=7, limit=50):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    since = (datetime.utcnow() - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")

    cur.execute("""
    SELECT
        p.pmid,
        p.title,
        p.journal,
        p.pub_date,
        p.source_link,
        s.priority,
        s.score,
        s.summary_text,
        s.why_it_matters,
        s.scoring_notes,
        s.created_at
    FROM summaries s
    JOIN papers p ON p.pmid = s.pmid
    WHERE s.created_at >= ?
    ORDER BY
        CASE s.priority
            WHEN 'High' THEN 1
            WHEN 'Medium' THEN 2
            ELSE 3
        END,
        s.score DESC,
        s.created_at DESC
    LIMIT ?
    """, (since, limit))

    rows = cur.fetchall()
    conn.close()
    return rows


def group_by_priority(rows):
    grouped = {"High": [], "Medium": [], "Low": []}
    for row in rows:
        pr = row["priority"] or "Low"
        if pr not in grouped:
            pr = "Low"
        grouped[pr].append(row)
    return grouped


def shorten(text, n=280):
    text = (text or "").replace("\n", " ").strip()
    if len(text) <= n:
        return text
    return text[:n].rstrip() + "..."


def build_digest_text(rows, days=7):
    grouped = group_by_priority(rows)

    total = len(rows)
    high_n = len(grouped["High"])
    med_n = len(grouped["Medium"])
    low_n = len(grouped["Low"])

    lines = []
    lines.append(f"Weekly CAR-T Digest | last {days} days")
    lines.append("=" * 80)
    lines.append(f"Total papers: {total}")
    lines.append(f"High: {high_n} | Medium: {med_n} | Low: {low_n}")
    lines.append("")

    for priority in ["High", "Medium", "Low"]:
        papers = grouped[priority]
        if not papers:
            continue

        lines.append(f"[{priority}]")
        lines.append("-" * 80)

        for i, row in enumerate(papers, start=1):
            lines.append(f"{i}. {row['title']}")
            lines.append(f"   Journal: {row['journal']} | PMID: {row['pmid']} | Score: {row['score']}")
            lines.append(f"   Date: {row['pub_date']}")
            lines.append(f"   Summary: {shorten(row['summary_text'], 260)}")
            lines.append(f"   Why it matters: {shorten(row['why_it_matters'], 220)}")
            lines.append(f"   Notes: {shorten(row['scoring_notes'], 220)}")
            lines.append(f"   Link: {row['source_link']}")
            lines.append("")

    return "\n".join(lines)


def save_digest(text):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    out_path = OUT_DIR / f"digest_{ts}.txt"
    out_path.write_text(text, encoding="utf-8")
    return out_path


def main():
    rows = fetch_recent_papers(days=7, limit=50)

    if not rows:
        print("No recent summarized papers found.")
        return

    digest_text = build_digest_text(rows, days=7)
    out_path = save_digest(digest_text)

    print(digest_text)
    print("\nSaved to:", out_path)


if __name__ == "__main__":
    main()
