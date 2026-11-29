"""SQLite database layer for the Finance Dashboard.

Storage convention: amounts are signed.
  * positive amount -> income
  * negative amount -> expense

CSV files exported by this app use the same convention. Files created by the
older Personal-Finance-Tracker (all-positive amounts, category "income" for
income rows) are converted automatically on import - see data_utils.py.
"""

from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

import pandas as pd

DB_PATH = Path(__file__).resolve().parent / "finance.db"

EXPENSE_CATEGORIES = [
    "Food",
    "Groceries",
    "Housing",
    "Transport",
    "Utilities",
    "Health",
    "Entertainment",
    "Shopping",
    "Education",
    "Travel",
    "Other",
]

INCOME_CATEGORIES = [
    "Salary",
    "Freelance",
    "Investments",
    "Gifts",
    "Other",
]


def get_connection() -> sqlite3.Connection:
    """Open a connection with row access by column name."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Create the transactions table and index if they do not exist yet."""
    with closing(get_connection()) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS transactions (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                date        TEXT    NOT NULL,
                description TEXT    NOT NULL,
                amount      REAL    NOT NULL,
                category    TEXT    NOT NULL,
                created_at  TEXT    NOT NULL
            )
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_transactions_date ON transactions(date)"
        )
        conn.commit()


def add_transaction(date_str: str, description: str, amount: float, category: str) -> int:
    """Insert one transaction and return its new id."""
    description = (description or "").strip()
    if not description:
        raise ValueError("Description cannot be empty.")
    if amount == 0:
        raise ValueError("Amount cannot be zero.")
    with closing(get_connection()) as conn:
        cursor = conn.execute(
            "INSERT INTO transactions (date, description, amount, category, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (
                str(date_str),
                description,
                float(amount),
                category.strip(),
                datetime.now().isoformat(timespec="seconds"),
            ),
        )
        conn.commit()
        return int(cursor.lastrowid)


def delete_transaction(tx_id: int) -> bool:
    """Delete a transaction by id. Returns True if a row was removed."""
    with closing(get_connection()) as conn:
        cursor = conn.execute("DELETE FROM transactions WHERE id = ?", (int(tx_id),))
        conn.commit()
        return cursor.rowcount > 0


def get_transactions(
    start_date: str | None = None,
    end_date: str | None = None,
    category: str | None = None,
    tx_type: str | None = None,
) -> pd.DataFrame:
    """Load transactions as a DataFrame, newest first.

    Optional filters:
      * start_date / end_date: ISO date strings ("2026-01-31"), inclusive.
      * category: exact category name, or "All"/None for every category.
      * tx_type: "Income" (amount > 0), "Expense" (amount < 0) or None for both.
    """
    query = "SELECT id, date, description, amount, category, created_at FROM transactions"
    conditions: list[str] = []
    params: list[object] = []

    if start_date:
        conditions.append("date >= ?")
        params.append(str(start_date))
    if end_date:
        conditions.append("date <= ?")
        params.append(str(end_date))
    if category and category != "All":
        conditions.append("category = ?")
        params.append(str(category))
    if tx_type == "Income":
        conditions.append("amount > 0")
    elif tx_type == "Expense":
        conditions.append("amount < 0")

    if conditions:
        query += " WHERE " + " AND ".join(conditions)
    query += " ORDER BY date DESC, id DESC"

    with closing(get_connection()) as conn:
        return pd.read_sql_query(query, conn, params=params)


def import_dataframe(df: pd.DataFrame, skip_duplicates: bool = True) -> tuple[int, int]:
    """Insert the rows of a cleaned DataFrame (see data_utils.load_csv).

    Returns (inserted, skipped). A duplicate is a row whose
    (date, description, amount, category) tuple already exists.
    """
    inserted = 0
    skipped = 0
    with closing(get_connection()) as conn:
        existing: set[tuple] = set()
        if skip_duplicates:
            existing = {
                tuple(row)
                for row in conn.execute(
                    "SELECT date, description, amount, category FROM transactions"
                )
            }
        for row in df.itertuples(index=False):
            key = (str(row.date), str(row.description), float(row.amount), str(row.category))
            if skip_duplicates and key in existing:
                skipped += 1
                continue
            conn.execute(
                "INSERT INTO transactions (date, description, amount, category, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (key[0], key[1], key[2], key[3], datetime.now().isoformat(timespec="seconds")),
            )
            existing.add(key)
            inserted += 1
        conn.commit()
    return inserted, skipped
