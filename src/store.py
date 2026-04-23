"""SQLite persistence for ingested articles and scoring results."""
from __future__ import annotations

import hashlib
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, Iterator

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "news.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS articles (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    url_hash        TEXT    NOT NULL UNIQUE,
    url             TEXT    NOT NULL,
    title           TEXT    NOT NULL,
    summary         TEXT,
    source          TEXT    NOT NULL,
    region          TEXT    NOT NULL,
    source_trust    INTEGER NOT NULL DEFAULT 3,
    published_at    TEXT,
    fetched_at      TEXT    NOT NULL,

    scored          INTEGER NOT NULL DEFAULT 0,
    relevant        INTEGER,
    category        TEXT,
    severity        INTEGER,
    why_it_matters  TEXT,
    suggested_action TEXT,

    alerted         INTEGER NOT NULL DEFAULT 0,
    digested_at     TEXT
);

CREATE INDEX IF NOT EXISTS idx_articles_scored     ON articles(scored);
CREATE INDEX IF NOT EXISTS idx_articles_severity   ON articles(severity);
CREATE INDEX IF NOT EXISTS idx_articles_fetched_at ON articles(fetched_at);
CREATE INDEX IF NOT EXISTS idx_articles_alerted    ON articles(alerted, severity);
"""


def url_hash(url: str) -> str:
    return hashlib.sha256(url.encode("utf-8")).hexdigest()


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def connect(db_path: Path = DB_PATH) -> Iterator[sqlite3.Connection]:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db(db_path: Path = DB_PATH) -> None:
    with connect(db_path) as conn:
        conn.executescript(SCHEMA)


def insert_article(conn: sqlite3.Connection, article: dict) -> bool:
    """Insert if new; return True when inserted, False when it was a duplicate."""
    try:
        conn.execute(
            """
            INSERT INTO articles
                (url_hash, url, title, summary, source, region, source_trust,
                 published_at, fetched_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                url_hash(article["url"]),
                article["url"],
                article["title"],
                article.get("summary", ""),
                article["source"],
                article["region"],
                article.get("source_trust", 3),
                article.get("published_at"),
                utcnow_iso(),
            ),
        )
        return True
    except sqlite3.IntegrityError:
        return False


def fetch_unscored(conn: sqlite3.Connection, limit: int = 50) -> list[sqlite3.Row]:
    return list(
        conn.execute(
            "SELECT * FROM articles WHERE scored = 0 ORDER BY id ASC LIMIT ?",
            (limit,),
        )
    )


def save_score(conn: sqlite3.Connection, article_id: int, score: dict) -> None:
    conn.execute(
        """
        UPDATE articles
           SET scored = 1,
               relevant = ?,
               category = ?,
               severity = ?,
               why_it_matters = ?,
               suggested_action = ?
         WHERE id = ?
        """,
        (
            1 if score.get("relevant") else 0,
            score.get("category"),
            score.get("severity"),
            score.get("why_it_matters"),
            score.get("suggested_action"),
            article_id,
        ),
    )


def fetch_pending_alerts(
    conn: sqlite3.Connection, threshold: int
) -> list[sqlite3.Row]:
    return list(
        conn.execute(
            """
            SELECT * FROM articles
             WHERE scored = 1
               AND relevant = 1
               AND alerted = 0
               AND severity >= ?
             ORDER BY severity DESC, fetched_at ASC
            """,
            (threshold,),
        )
    )


def mark_alerted(conn: sqlite3.Connection, ids: Iterable[int]) -> None:
    conn.executemany("UPDATE articles SET alerted = 1 WHERE id = ?", [(i,) for i in ids])


def fetch_digest_items(conn: sqlite3.Connection, since_iso: str) -> list[sqlite3.Row]:
    return list(
        conn.execute(
            """
            SELECT * FROM articles
             WHERE scored = 1
               AND relevant = 1
               AND fetched_at >= ?
             ORDER BY severity DESC, source_trust DESC, fetched_at DESC
            """,
            (since_iso,),
        )
    )


def mark_digested(conn: sqlite3.Connection, ids: Iterable[int]) -> None:
    now = utcnow_iso()
    conn.executemany(
        "UPDATE articles SET digested_at = ? WHERE id = ?", [(now, i) for i in ids]
    )
