"""
Report generation: LLM prompt builder and PDF export.
"""

from __future__ import annotations

from datetime import date
import pandas as pd
from fpdf import FPDF


def _safe(text: str) -> str:
    """Sanitize text for fpdf built-in fonts (latin-1 range only)."""
    return text.encode("latin-1", errors="replace").decode("latin-1")


def build_llm_prompt(
    kpis: dict,
    anomaly_count: int,
    top_categories: list[str],
    monthly_trend: str,
) -> str:
    """
    Builds a concise prompt for the local LLM to generate an executive financial summary.
    """
    revenue = kpis.get("total_revenue", "N/A")
    expenses = kpis.get("total_expenses", "N/A")
    net = kpis.get("net_result", "N/A")
    expense_ratio = kpis.get("expense_ratio")
    tx_count = kpis.get("transaction_count", "N/A")

    expense_ratio_str = f"{expense_ratio:.1%}" if expense_ratio is not None else "N/A"
    categories_str = ", ".join(top_categories) if top_categories else "N/A"

    return f"""You are a senior financial analyst. Write a concise 3-paragraph executive summary based on the following financial data.

KEY METRICS:
- Total Revenue: {revenue:,.2f}
- Total Expenses: {expenses:,.2f}
- Net Result: {net:,.2f}
- Expense Ratio: {expense_ratio_str}
- Transaction Count: {tx_count}
- Anomalous Transactions Detected: {anomaly_count}
- Top Expense/Revenue Categories: {categories_str}
- Monthly Trend: {monthly_trend}

INSTRUCTIONS:
- Paragraph 1: Overall financial health assessment (2-3 sentences).
- Paragraph 2: Key observations about spending patterns, anomalies, and category concentration.
- Paragraph 3: Recommendations or areas requiring attention.
- Tone: professional, direct, suitable for a CFO or finance director.
- Do not invent data. Base your analysis strictly on the numbers above.
- Keep total length under 250 words.
"""


class _FinancialPDF(FPDF):
    def header(self):
        self.set_font("Helvetica", "B", 14)
        self.set_text_color(27, 79, 114)
        self.cell(0, 10, "Financial EDA Analyst - Executive Report", align="C", new_x="LMARGIN", new_y="NEXT")
        self.set_font("Helvetica", "", 9)
        self.set_text_color(100, 100, 100)
        self.cell(0, 6, f"Generated: {date.today().isoformat()}", align="C", new_x="LMARGIN", new_y="NEXT")
        self.ln(4)

    def footer(self):
        self.set_y(-15)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(150, 150, 150)
        self.cell(0, 10, f"Page {self.page_no()}", align="C")


def generate_pdf_report(
    kpis: dict,
    anomaly_df: pd.DataFrame,
    llm_narrative: str | None,
    filename: str = "financial_report.pdf",
) -> bytes:
    """
    Generate a PDF report and return it as bytes for Streamlit download.
    """
    pdf = _FinancialPDF()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=15)

    # --- KPI Section ---
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_text_color(27, 79, 114)
    pdf.cell(0, 8, "Key Performance Indicators", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    kpi_labels = {
        "total_revenue": "Total Revenue",
        "total_expenses": "Total Expenses",
        "net_result": "Net Result",
        "expense_ratio": "Expense Ratio",
        "avg_transaction": "Avg Transaction",
        "transaction_count": "Transaction Count",
        "largest_expense": "Largest Expense",
        "largest_income": "Largest Income",
    }

    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(33, 33, 33)
    col_w = 90

    for i, (key, label) in enumerate(kpi_labels.items()):
        value = kpis.get(key)
        if value is None:
            continue
        if key == "transaction_count":
            formatted = str(int(value))
        elif key == "expense_ratio":
            formatted = f"{value:.1%}"
        else:
            formatted = f"{value:,.2f}"

        pdf.set_fill_color(244, 246, 247) if i % 2 == 0 else pdf.set_fill_color(255, 255, 255)
        pdf.cell(col_w, 7, label, fill=True)
        pdf.cell(col_w, 7, formatted, fill=True, new_x="LMARGIN", new_y="NEXT")

    pdf.ln(6)

    # --- Anomaly Section ---
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_text_color(27, 79, 114)
    pdf.cell(0, 8, f"Anomaly Detection ({len(anomaly_df)} anomalies found)", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    if not anomaly_df.empty:
        pdf.set_font("Helvetica", "", 9)
        pdf.set_text_color(33, 33, 33)
        # Print first 10 anomalies
        preview = anomaly_df.head(10).to_string(index=False)
        for line in preview.split("\n"):
            pdf.cell(0, 5, _safe(line[:120]), new_x="LMARGIN", new_y="NEXT")
        if len(anomaly_df) > 10:
            pdf.set_text_color(120, 120, 120)
            pdf.cell(0, 5, f"... and {len(anomaly_df) - 10} more (see CSV export)", new_x="LMARGIN", new_y="NEXT")
    else:
        pdf.set_font("Helvetica", "I", 10)
        pdf.set_text_color(80, 80, 80)
        pdf.cell(0, 7, "No anomalies detected.", new_x="LMARGIN", new_y="NEXT")

    pdf.ln(6)

    # --- AI Narrative Section ---
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_text_color(27, 79, 114)
    pdf.cell(0, 8, "AI Executive Summary", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(33, 33, 33)

    narrative = llm_narrative or "AI narrative not generated (local LLM not available)."
    pdf.multi_cell(0, 6, _safe(narrative))

    return bytes(pdf.output())
