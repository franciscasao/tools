"""SQLite persistence layer for scraped LimitlessTCG data."""

import sqlite3
from datetime import datetime

from parsers import Archetype, CardEntry, SetInfo
from aggregate import CardScore, AGGREGATION_SQL


SCHEMA = """
CREATE TABLE IF NOT EXISTS archetypes (
    deck_id    TEXT PRIMARY KEY,
    name       TEXT NOT NULL,
    is_ex      INTEGER DEFAULT 0,
    points     INTEGER,
    share      REAL,
    scraped_at TEXT
);

CREATE TABLE IF NOT EXISTS sets (
    setcode      TEXT PRIMARY KEY,
    full_name    TEXT,
    release_date TEXT
);

CREATE TABLE IF NOT EXISTS deck_cards (
    deck_id   TEXT NOT NULL,
    setcode   TEXT NOT NULL,
    number    TEXT NOT NULL,
    name      TEXT,
    category  TEXT,
    avg_count REAL,
    price_usd REAL,
    PRIMARY KEY (deck_id, setcode, number),
    FOREIGN KEY (deck_id) REFERENCES archetypes(deck_id)
);

CREATE INDEX IF NOT EXISTS idx_deck_cards_card ON deck_cards(setcode, number);
"""


class Database:
    """Thin wrapper around a SQLite connection for this project's schema."""

    def __init__(self, db_path: str):
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path)
        self.conn.execute("PRAGMA foreign_keys = ON")

    def init_schema(self) -> None:
        """Create tables/indexes if they don't already exist."""
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    def upsert_archetypes(self, archetypes: list[Archetype]) -> None:
        """Insert or update archetype rows."""
        now = datetime.now().isoformat()
        self.conn.executemany(
            """
            INSERT INTO archetypes (deck_id, name, is_ex, points, share, scraped_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(deck_id) DO UPDATE SET
                name=excluded.name,
                is_ex=excluded.is_ex,
                points=excluded.points,
                share=excluded.share,
                scraped_at=excluded.scraped_at
            """,
            [
                (a.deck_id, a.name, int(a.is_ex), a.points, a.share, now)
                for a in archetypes
            ],
        )
        self.conn.commit()

    def upsert_deck_cards(self, deck_id: str, cards: list[CardEntry]) -> None:
        """Insert or update the card rows for a single deck."""
        self.conn.executemany(
            """
            INSERT INTO deck_cards (deck_id, setcode, number, name, category, avg_count, price_usd)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(deck_id, setcode, number) DO UPDATE SET
                name=excluded.name,
                category=excluded.category,
                avg_count=excluded.avg_count,
                price_usd=excluded.price_usd
            """,
            [
                (deck_id, c.setcode, c.number, c.name, c.category, c.avg_count, c.price_usd)
                for c in cards
            ],
        )
        self.conn.commit()

    def upsert_sets(self, sets: list[SetInfo]) -> None:
        """Insert or update set/expansion rows."""
        self.conn.executemany(
            """
            INSERT INTO sets (setcode, full_name, release_date)
            VALUES (?, ?, ?)
            ON CONFLICT(setcode) DO UPDATE SET
                full_name=excluded.full_name,
                release_date=excluded.release_date
            """,
            [(s.setcode, s.full_name, s.release_date) for s in sets],
        )
        self.conn.commit()

    def fetch_aggregation(self) -> list[CardScore]:
        """Run the sellability aggregation query, grouped by set.

        Returns rows ordered by set code, then sellability score
        descending within each set.
        """
        cursor = self.conn.execute(AGGREGATION_SQL)
        columns = [col[0] for col in cursor.description]
        return [CardScore(**dict(zip(columns, row))) for row in cursor.fetchall()]

    def close(self) -> None:
        """Close the underlying connection."""
        self.conn.close()
