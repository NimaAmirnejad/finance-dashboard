"""Plotly chart builders for the Finance Dashboard.

Every function takes the transactions DataFrame produced by db.get_transactions
(columns: id, date, description, amount, category, created_at) with signed
amounts: income positive, expenses negative.
"""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

TEMPLATE = "plotly_white"
INCOME_COLOR = "#2563eb"
EXPENSE_COLOR = "#dc2626"
BALANCE_COLOR = "#16a34a"

MARGIN = dict(l=10, r=10, t=30, b=10)


def monthly_income_expense(df: pd.DataFrame) -> go.Figure:
    """Grouped bar chart: income vs expense for each month."""
    data = df.copy()
    data["month"] = pd.to_datetime(data["date"]).dt.to_period("M").astype(str)
    data["income"] = data["amount"].clip(lower=0)
    data["expense"] = (-data["amount"]).clip(lower=0)
    grouped = data.groupby("month", as_index=False)[["income", "expense"]].sum()

    figure = go.Figure()
    figure.add_bar(
        x=grouped["month"],
        y=grouped["income"],
        name="Income",
        marker_color=INCOME_COLOR,
    )
    figure.add_bar(
        x=grouped["month"],
        y=grouped["expense"],
        name="Expense",
        marker_color=EXPENSE_COLOR,
    )
    figure.update_layout(
        barmode="group",
        template=TEMPLATE,
        xaxis_title="Month",
        yaxis_title="Amount",
        legend_title_text=None,
        margin=MARGIN,
    )
    return figure


def expense_by_category(df: pd.DataFrame) -> go.Figure:
    """Donut chart: share of expenses per category."""
    expenses = df[df["amount"] < 0].copy()
    expenses["spent"] = -expenses["amount"]
    grouped = (
        expenses.groupby("category", as_index=False)["spent"]
        .sum()
        .sort_values("spent", ascending=False)
    )
    figure = px.pie(
        grouped,
        names="category",
        values="spent",
        hole=0.45,
        template=TEMPLATE,
    )
    figure.update_traces(textposition="inside", textinfo="percent+label")
    figure.update_layout(legend_title_text=None, margin=MARGIN)
    return figure


def cumulative_balance(df: pd.DataFrame) -> go.Figure:
    """Line chart: running balance over time within the selected data."""
    data = df.sort_values("date", kind="stable").copy()
    data["balance"] = data["amount"].cumsum()
    figure = px.line(
        data,
        x="date",
        y="balance",
        template=TEMPLATE,
        markers=True,
    )
    figure.update_traces(line_color=BALANCE_COLOR)
    figure.update_layout(
        xaxis_title="Date",
        yaxis_title="Balance",
        margin=MARGIN,
    )
    return figure
