# Finance Dashboard

A personal finance dashboard built with **Streamlit**, **SQLite** and **Plotly**.
Track income and expenses, explore them with interactive charts, and move your
data in and out with plain CSV files.

This project is the web-app evolution of the terminal-based
[Personal-Finacne-Tracker](https://github.com/NimaAmirnejad/Personal-Finacne-Tracker).

## Features

- **Dashboard** - KPI cards (income, expenses, balance, transaction count),
  monthly income-vs-expense bars, an expense donut chart by category, a
  cumulative balance line and a recent-transactions table, all filterable by
  date range.
- **Add transaction** - quick form with an expense/income toggle, categories
  and instant validation.
- **Transactions** - filter by date range, type and category, browse the
  table and delete entries by id.
- **Import / Export** - CSV import with validation, a preview of how each row
  will be classified, automatic duplicate skipping, plus CSV export and a
  downloadable template.
- **Local-first** - all data lives in a single SQLite file (`finance.db`)
  next to the app. No accounts, no cloud, no API keys.

## Quick start

Requires Python 3.9 or newer.

```bash
git clone https://github.com/NimaAmirnejad/finance-dashboard.git
cd finance-dashboard

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

pip install -r requirements.txt
streamlit run app.py
```

The browser opens automatically at `http://localhost:8501`.
On first run the app creates an empty `finance.db` automatically.

To try the dashboard right away, go to **Import / Export**, upload
`sample_data.csv` and press **Import into database**.

## CSV format

The canonical format is 4 columns with **signed amounts**
(expenses negative, income positive):

```csv
date,description,amount,category
2026-08-03,Grocery shopping,-85.40,Groceries
2026-08-01,Monthly salary,3200.00,Salary
```

Notes:

- Dates are read flexibly, but `YYYY-MM-DD` is recommended.
- Rows with invalid dates, invalid amounts or empty descriptions are dropped
  and reported before anything is imported.
- Existing rows are skipped when the "skip duplicates" option is on, so it is
  safe to import the same file twice.

### Compatibility with the old Personal-Finance-Tracker

The old tracker used all-positive amounts and the category `income` to mark
income rows. The importer detects that layout automatically and converts it
to the signed convention. If detection is ever wrong, pick the format
manually on the **Import / Export** page.

## Project structure

```
finance-dashboard/
├── app.py            # Streamlit UI: pages, forms, filters
├── db.py             # SQLite layer: schema, CRUD, filters, import
├── data_utils.py     # CSV import/export, validation, format detection
├── charts.py         # Plotly charts: bars, donut, balance line
├── sample_data.csv   # Example data to try the app
├── requirements.txt  # Dependencies
└── finance.db        # Created automatically on first run (gitignored)
```

## FAQ

**Where is my data stored?**
In `finance.db` in the project folder. Back that file up to keep your data.

**How do I reset everything?**
Stop the app and delete `finance.db`; it is recreated empty on the next run.

**Can I keep using the old terminal tracker?**
Yes - export its `transactions.csv` and import it here; the two formats are
compatible.
