"""CSV import and export helpers for the Finance Dashboard.

Canonical CSV format (4 columns, signed amounts):

    date,description,amount,category
    2026-08-03,Grocery shopping,-85.40,Groceries
    2026-08-01,Monthly salary,3200.00,Salary

Legacy support: files produced by the old Personal-Finance-Tracker use
all-positive amounts and the category "income" to mark income rows. The
importer detects that layout automatically and converts it.
"""

from __future__ import annotations

import io

import pandas as pd

REQUIRED_COLUMNS = ["date", "description", "amount", "category"]

VALID_MODES = ("auto", "signed", "positive")

TEMPLATE_ROWS = [
    {"date": "2026-08-03", "description": "Grocery shopping", "amount": -85.40, "category": "Groceries"},
    {"date": "2026-08-01", "description": "Monthly salary", "amount": 3200.00, "category": "Salary"},
]


def export_csv(df: pd.DataFrame) -> bytes:
    """Serialize transactions to CSV bytes for download (signed amounts)."""
    out = df[REQUIRED_COLUMNS].copy()
    return out.to_csv(index=False).encode("utf-8")


def template_csv() -> bytes:
    """A two-row example CSV users can download as a starting point."""
    frame = pd.DataFrame(TEMPLATE_ROWS, columns=REQUIRED_COLUMNS)
    return frame.to_csv(index=False).encode("utf-8")


def _parse_amounts(series: pd.Series) -> pd.Series:
    """Coerce a column to numeric, tolerating '1,234.50' style values."""
    as_text = series.astype(str).str.replace(",", "", regex=False).str.strip()
    return pd.to_numeric(as_text, errors="coerce")


def _apply_mode(amounts: pd.Series, categories: pd.Series, mode: str) -> pd.Series:
    """Convert amounts to the signed convention used in the database.

    * "signed": amounts are already signed; income positive, expense negative.
    * "positive": all amounts are absolute; rows whose category is "income"
      become positive (income), every other row becomes negative (expense).
    * "auto": caller already resolved the mode to one of the two above.
    """
    if mode == "signed":
        return amounts
    is_income = categories.str.strip().str.lower().eq("income")
    result = amounts.astype(float).copy()
    result.loc[is_income] = result.loc[is_income].abs()
    result.loc[~is_income] = -result.loc[~is_income].abs()
    return result


def load_csv(raw: bytes, mode: str = "auto") -> tuple[pd.DataFrame, list[str]]:
    """Parse and validate an uploaded CSV file.

    Returns (clean_dataframe, problems). The DataFrame always has exactly the
    columns date (ISO string), description, amount (signed float) and category.
    problems is a list of human-readable notes about dropped rows and the
    detected amount convention.

    Raises ValueError when the file is missing required columns.
    """
    if mode not in VALID_MODES:
        raise ValueError(f"Unknown import mode: {mode}")

    problems: list[str] = []

    try:
        df = pd.read_csv(io.BytesIO(raw), encoding="utf-8-sig")
    except UnicodeDecodeError:
        df = pd.read_csv(io.BytesIO(raw), encoding="latin-1")
        problems.append("File is not UTF-8; parsed with a latin-1 fallback.")

    df.columns = [str(column).strip().lower() for column in df.columns]

    missing = [column for column in REQUIRED_COLUMNS if column not in df.columns]
    if missing:
        raise ValueError(
            "Missing required column(s): "
            + ", ".join(missing)
            + ". Expected header: "
            + ", ".join(REQUIRED_COLUMNS)
        )

    df = df[REQUIRED_COLUMNS].copy()

    # Clean text columns.
    df["description"] = df["description"].fillna("").astype(str).str.strip()
    df["category"] = df["category"].fillna("Other").astype(str).str.strip()
    df.loc[df["category"].isin(["", "nan", "none"]), "category"] = "Other"

    # Parse dates and amounts.
    parsed_dates = pd.to_datetime(df["date"], errors="coerce", format="mixed")
    parsed_amounts = _parse_amounts(df["amount"])

    valid = (
        parsed_dates.notna()
        & parsed_amounts.notna()
        & (df["description"].str.len() > 0)
        & (df["description"].str.lower() != "nan")
    )
    dropped = len(df) - int(valid.sum())
    if dropped:
        problems.append(
            f"{dropped} row(s) dropped: missing/invalid date, invalid amount or empty description."
        )
    df = df[valid]
    parsed_dates = parsed_dates[valid]
    parsed_amounts = parsed_amounts[valid]

    # Resolve the amount convention.
    if mode == "auto":
        if (parsed_amounts < 0).any():
            mode = "signed"
        elif df["category"].str.lower().eq("income").any():
            mode = "positive"
        else:
            mode = "signed"
        problems.append(f"Amount format detected: {mode}.")

    signed_amounts = _apply_mode(parsed_amounts, df["category"], mode).round(2)

    zero = signed_amounts == 0
    if zero.any():
        problems.append(f"{int(zero.sum())} row(s) skipped: amount was zero.")
        df = df[~zero]
        parsed_dates = parsed_dates[~zero]
        signed_amounts = signed_amounts[~zero]

    clean = pd.DataFrame(
        {
            "date": parsed_dates.dt.strftime("%Y-%m-%d"),
            "description": df["description"],
            "amount": signed_amounts,
            "category": df["category"].str.title(),
        }
    ).reset_index(drop=True)

    return clean, problems
