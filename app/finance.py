"""
Financial analysis engine.
Handles column detection, KPI computation, anomaly detection, and summaries.
"""

from __future__ import annotations

import re
import numpy as np
import pandas as pd


# Column name patterns for heuristic detection
_DATE_PATTERNS = re.compile(r"date|time|period|month|year|day", re.I)
_AMOUNT_PATTERNS = re.compile(r"amount|value|sum|total|price|cost|revenue|expense|debit|credit|montant", re.I)
_CATEGORY_PATTERNS = re.compile(r"category|type|label|group|classe|nature|segment", re.I)
_DESC_PATTERNS = re.compile(r"description|desc|label|note|libelle|narration|detail", re.I)
_DEBIT_PATTERNS = re.compile(r"debit|outflow|expense|withdrawal", re.I)
_CREDIT_PATTERNS = re.compile(r"credit|inflow|income|deposit|revenue", re.I)


class FinancialAnalyzer:
    """
    Analyzes a financial DataFrame.

    Designed to work with real-world finance CSVs that may have inconsistent
    column naming — uses heuristic detection rather than strict schemas.
    """

    def __init__(self, df: pd.DataFrame):
        self.df = df.copy()
        self.cols = self.detect_columns()
        self._prepare()

    # ------------------------------------------------------------------
    # Column detection
    # ------------------------------------------------------------------

    def detect_columns(self) -> dict:
        """
        Heuristically identify key columns by name pattern.
        Returns a dict with keys: date, amount, category, description, debit, credit.
        Values are column names (str) or None if not found.
        """
        cols = {
            "date": None,
            "amount": None,
            "category": None,
            "description": None,
            "debit": None,
            "credit": None,
        }
        for col in self.df.columns:
            if not cols["date"] and _DATE_PATTERNS.search(col):
                cols["date"] = col
            if not cols["amount"] and _AMOUNT_PATTERNS.search(col):
                cols["amount"] = col
            if not cols["category"] and _CATEGORY_PATTERNS.search(col):
                cols["category"] = col
            if not cols["description"] and _DESC_PATTERNS.search(col):
                cols["description"] = col
            if not cols["debit"] and _DEBIT_PATTERNS.search(col):
                cols["debit"] = col
            if not cols["credit"] and _CREDIT_PATTERNS.search(col):
                cols["credit"] = col

        # If separate debit/credit detected but no amount — derive amount
        if not cols["amount"] and cols["debit"] and cols["credit"]:
            self.df["_derived_amount"] = (
                pd.to_numeric(self.df[cols["credit"]], errors="coerce").fillna(0)
                - pd.to_numeric(self.df[cols["debit"]], errors="coerce").fillna(0)
            )
            cols["amount"] = "_derived_amount"

        return cols

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _prepare(self) -> None:
        if self.cols["date"]:
            self.df[self.cols["date"]] = pd.to_datetime(
                self.df[self.cols["date"]], errors="coerce"
            )
        if self.cols["amount"]:
            self.df[self.cols["amount"]] = pd.to_numeric(
                self.df[self.cols["amount"]], errors="coerce"
            )

    def _amount_series(self) -> pd.Series | None:
        if not self.cols["amount"]:
            return None
        return self.df[self.cols["amount"]].dropna()

    # ------------------------------------------------------------------
    # KPI computation
    # ------------------------------------------------------------------

    def compute_kpis(self) -> dict:
        """
        Compute core financial KPIs.
        Returns a dict with numeric values; missing data results in None entries.
        """
        amounts = self._amount_series()
        if amounts is None:
            return {}

        revenue = amounts[amounts > 0].sum()
        expenses = amounts[amounts < 0].sum()
        net = revenue + expenses
        expense_ratio = abs(expenses) / revenue if revenue != 0 else None
        avg_tx = amounts.mean()
        tx_count = len(amounts)
        largest_expense = amounts.min()
        largest_income = amounts.max()

        return {
            "total_revenue": round(revenue, 2),
            "total_expenses": round(expenses, 2),
            "net_result": round(net, 2),
            "expense_ratio": round(expense_ratio, 4) if expense_ratio is not None else None,
            "avg_transaction": round(avg_tx, 2),
            "transaction_count": tx_count,
            "largest_expense": round(largest_expense, 2),
            "largest_income": round(largest_income, 2),
        }

    # ------------------------------------------------------------------
    # Anomaly detection
    # ------------------------------------------------------------------

    def detect_anomalies(self) -> pd.DataFrame:
        """
        Flag outlier transactions using the IQR method.
        Returns a DataFrame of anomalous rows (empty if no amount column).
        """
        amounts = self._amount_series()
        if amounts is None:
            return pd.DataFrame()

        q1 = amounts.quantile(0.25)
        q3 = amounts.quantile(0.75)
        iqr = q3 - q1
        lower = q1 - 3 * iqr
        upper = q3 + 3 * iqr

        mask = (self.df[self.cols["amount"]] < lower) | (self.df[self.cols["amount"]] > upper)
        return self.df[mask].copy()

    # ------------------------------------------------------------------
    # Summaries
    # ------------------------------------------------------------------

    def monthly_summary(self) -> pd.DataFrame:
        """
        Returns a monthly aggregation of amounts.
        Returns empty DataFrame if date or amount columns are missing.
        """
        if not self.cols["date"] or not self.cols["amount"]:
            return pd.DataFrame()

        df = self.df[[self.cols["date"], self.cols["amount"]]].dropna()
        df = df.copy()
        df["month"] = df[self.cols["date"]].dt.to_period("M")

        monthly = (
            df.groupby("month")[self.cols["amount"]]
            .agg(
                revenue=lambda x: x[x > 0].sum(),
                expenses=lambda x: x[x < 0].sum(),
                net=lambda x: x.sum(),
                transactions="count",
            )
            .reset_index()
        )
        monthly["month"] = monthly["month"].astype(str)
        return monthly

    def category_breakdown(self) -> pd.DataFrame:
        """
        Returns amount totals grouped by category.
        Returns empty DataFrame if category or amount columns are missing.
        """
        if not self.cols["category"] or not self.cols["amount"]:
            return pd.DataFrame()

        df = self.df[[self.cols["category"], self.cols["amount"]]].dropna()
        breakdown = (
            df.groupby(self.cols["category"])[self.cols["amount"]]
            .agg(total="sum", count="count", avg="mean")
            .reset_index()
            .sort_values("total")
        )
        breakdown.columns = ["category", "total", "count", "avg"]
        return breakdown

    def cash_flow_summary(self) -> dict:
        """
        Returns inflow/outflow/net from the amount column.
        """
        amounts = self._amount_series()
        if amounts is None:
            return {}

        inflow = amounts[amounts > 0].sum()
        outflow = amounts[amounts < 0].sum()
        return {
            "inflow": round(inflow, 2),
            "outflow": round(outflow, 2),
            "net": round(inflow + outflow, 2),
        }
