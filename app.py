"""Finance Dashboard - personal finance app built with Streamlit, SQLite and Plotly.

Run with:
    streamlit run app.py
"""

from __future__ import annotations

from datetime import date, timedelta

import pandas as pd
import streamlit as st

import charts
import data_utils
import db

st.set_page_config(page_title="Finance Dashboard", layout="wide")

PAGE_NAMES = ["Dashboard", "Add transaction", "Transactions", "Import / Export"]

IMPORT_MODES = {
    "Auto-detect (recommended)": "auto",
    "Signed (negative = expense)": "signed",
    "All positive (category 'income' = income)": "positive",
}


def fmt(value: float, symbol: str) -> str:
    """Format a signed amount with a currency symbol, e.g. '-$12.50'."""
    sign = "-" if value < 0 else ""
    return f"{sign}{symbol}{abs(value):,.2f}"


def empty_state() -> None:
    st.info(
        "No transactions yet. Add one on the **Add transaction** page or "
        "import a CSV file on the **Import / Export** page."
    )


def show_dashboard(symbol: str) -> None:
    st.header("Dashboard")

    txs = db.get_transactions()
    if txs.empty:
        empty_state()
        return

    data_min = pd.to_datetime(txs["date"]).min().date()
    data_max = pd.to_datetime(txs["date"]).max().date()

    col_from, col_to = st.columns(2)
    default_start = min(max(data_min, date.today() - timedelta(days=365)), data_max)
    start = col_from.date_input(
        "From", value=default_start, min_value=data_min, max_value=data_max
    )
    end = col_to.date_input("To", value=data_max, min_value=data_min, max_value=data_max)

    if start > end:
        st.error("The start date must not be after the end date.")
        return

    df = txs[(txs["date"] >= start.isoformat()) & (txs["date"] <= end.isoformat())]
    if df.empty:
        st.warning("No transactions in the selected date range.")
        return

    income = df.loc[df["amount"] > 0, "amount"].sum()
    expenses = -df.loc[df["amount"] < 0, "amount"].sum()
    balance = income - expenses
    savings_rate = (balance / income * 100) if income else 0.0

    kpi_income, kpi_expenses, kpi_balance, kpi_count = st.columns(4)
    kpi_income.metric("Income", fmt(income, symbol))
    kpi_expenses.metric("Expenses", fmt(expenses, symbol))
    kpi_balance.metric("Balance", fmt(balance, symbol))
    kpi_count.metric("Transactions", f"{len(df)}")
    st.caption(f"Savings rate for this period: {savings_rate:.1f}%")

    st.plotly_chart(charts.monthly_income_expense(df), width="stretch")

    chart_left, chart_right = st.columns(2)
    chart_left.plotly_chart(charts.expense_by_category(df), width="stretch")
    chart_right.plotly_chart(charts.cumulative_balance(df), width="stretch")

    st.subheader("Recent transactions")
    recent = df.head(10)[["id", "date", "description", "category", "amount"]].copy()
    recent["amount"] = recent["amount"].map(lambda value: fmt(value, symbol))
    st.dataframe(recent, width="stretch", hide_index=True)


def show_add_transaction(symbol: str) -> None:
    st.header("Add transaction")

    with st.form("add_form", clear_on_submit=True):
        col_date, col_type = st.columns(2)
        tx_date = col_date.date_input("Date", value=date.today())
        tx_type = col_type.selectbox("Type", ["Expense", "Income"])
        description = st.text_input(
            "Description", max_chars=120, placeholder="e.g. Grocery shopping"
        )
        amount = st.number_input("Amount", min_value=0.01, value=10.0, format="%.2f")
        if tx_type == "Expense":
            category = st.selectbox("Category", db.EXPENSE_CATEGORIES)
        else:
            category = st.selectbox("Category", db.INCOME_CATEGORIES)
        submitted = st.form_submit_button("Add transaction", type="primary")

    if submitted:
        signed_amount = -abs(amount) if tx_type == "Expense" else abs(amount)
        try:
            new_id = db.add_transaction(tx_date.isoformat(), description, signed_amount, category)
        except ValueError as exc:
            st.error(str(exc))
        else:
            st.success(
                f"Transaction #{new_id} added: {description} ({fmt(signed_amount, symbol)})"
            )


def show_transactions(symbol: str) -> None:
    st.header("Transactions")

    txs = db.get_transactions()
    if txs.empty:
        empty_state()
        return

    categories = ["All"] + sorted(txs["category"].unique().tolist())

    col_type, col_category, col_from, col_to = st.columns(4)
    tx_type = col_type.selectbox("Type", ["All", "Income", "Expense"])
    category = col_category.selectbox("Category", categories)

    data_min = pd.to_datetime(txs["date"]).min().date()
    data_max = pd.to_datetime(txs["date"]).max().date()
    start = col_from.date_input("From", value=data_min, min_value=data_min, max_value=data_max)
    end = col_to.date_input("To", value=data_max, min_value=data_min, max_value=data_max)

    if start > end:
        st.error("The start date must not be after the end date.")
        return

    df = db.get_transactions(
        start_date=start.isoformat(),
        end_date=end.isoformat(),
        category=category,
        tx_type=tx_type,
    )

    st.caption(f"{len(df)} transaction(s)")

    if df.empty:
        st.warning("No transactions match the selected filters.")
    else:
        table = df[["id", "date", "description", "category", "amount"]].copy()
        table["amount"] = table["amount"].map(lambda value: fmt(value, symbol))
        st.dataframe(table, width="stretch", hide_index=True)

    with st.expander("Delete a transaction"):
        tx_id = st.number_input("Transaction ID (see the id column above)", min_value=1, step=1)
        if st.button("Delete transaction", type="primary"):
            if db.delete_transaction(int(tx_id)):
                st.success(f"Transaction #{int(tx_id)} deleted.")
                st.rerun()
            else:
                st.error(f"No transaction with id {int(tx_id)}.")


def show_import_export(symbol: str) -> None:
    st.header("Import / Export")
    st.caption(
        "CSV format: `date,description,amount,category` - expenses negative, "
        "income positive. Files from the old Personal-Finance-Tracker "
        "(all-positive amounts with category `income`) are detected automatically."
    )

    import_col, export_col = st.columns(2)

    with import_col:
        st.subheader("Import CSV")
        uploaded = st.file_uploader("Upload a CSV file", type=["csv"])
        if uploaded is not None:
            mode_label = st.radio("How should amounts be read?", list(IMPORT_MODES))
            df = None
            problems: list[str] = []
            try:
                df, problems = data_utils.load_csv(uploaded.getvalue(), IMPORT_MODES[mode_label])
            except ValueError as exc:
                st.error(str(exc))

            if df is not None:
                for problem in problems:
                    st.warning(problem)
                if df.empty:
                    st.error("No valid rows found in the file.")
                else:
                    preview = df.head(15).copy()
                    preview["type"] = preview["amount"].map(
                        lambda value: "Income" if value >= 0 else "Expense"
                    )
                    preview["amount"] = preview["amount"].map(lambda value: fmt(value, symbol))
                    st.dataframe(preview, width="stretch", hide_index=True)
                    skip_duplicates = st.checkbox(
                        "Skip rows that already exist in the database", value=True
                    )
                    if st.button("Import into database", type="primary"):
                        inserted, skipped = db.import_dataframe(df, skip_duplicates=skip_duplicates)
                        st.success(f"Imported {inserted} row(s); skipped {skipped} duplicate(s).")

    with export_col:
        st.subheader("Export CSV")
        st.download_button(
            "Download all transactions as CSV",
            data=data_utils.export_csv(db.get_transactions()),
            file_name="transactions.csv",
            mime="text/csv",
            width="stretch",
        )
        st.caption("Columns: date, description, amount, category (signed amounts).")

        st.subheader("CSV template")
        st.download_button(
            "Download template",
            data=data_utils.template_csv(),
            file_name="template.csv",
            mime="text/csv",
            width="stretch",
        )
        st.caption("A small example file that shows the expected format.")


PAGES = {
    "Dashboard": show_dashboard,
    "Add transaction": show_add_transaction,
    "Transactions": show_transactions,
    "Import / Export": show_import_export,
}


def main() -> None:
    db.init_db()

    if "currency" not in st.session_state:
        st.session_state["currency"] = "$"

    st.sidebar.markdown("## Finance Dashboard")
    page = st.sidebar.radio("Go to", PAGE_NAMES)
    st.sidebar.text_input("Currency symbol", key="currency", max_chars=4)

    PAGES[page](st.session_state["currency"])


if __name__ == "__main__":
    main()
