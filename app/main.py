"""
Financial EDA Analyst — Streamlit application entry point.
"""

import io
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from finance import FinancialAnalyzer
from llm import LocalLLMClient
from report import build_llm_prompt, generate_pdf_report

# ------------------------------------------------------------------
# Page config
# ------------------------------------------------------------------

st.set_page_config(
    page_title="Financial EDA Analyst",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ------------------------------------------------------------------
# Session state
# ------------------------------------------------------------------

if "llm_narrative" not in st.session_state:
    st.session_state.llm_narrative = None
if "llm_prompt" not in st.session_state:
    st.session_state.llm_prompt = None

# ------------------------------------------------------------------
# LLM client (cached per session)
# ------------------------------------------------------------------


@st.cache_resource
def get_llm_client(model: str) -> LocalLLMClient:
    return LocalLLMClient(preferred_model=model)


# ------------------------------------------------------------------
# Sidebar
# ------------------------------------------------------------------

with st.sidebar:
    st.title("Financial EDA Analyst")
    st.caption("Automated financial intelligence powered by local AI")
    st.divider()

    llm_model = st.text_input("Local LLM model name", value="llama3", help="Ollama model name or LM Studio model ID")
    llm_client = get_llm_client(llm_model)

    if llm_client.is_available():
        st.success(f"Local AI connected ({llm_client.backend_name()})")
    else:
        st.warning("AI narrative unavailable — no local LLM detected")
        with st.expander("How to enable AI narrative"):
            st.markdown("""
**Option A — Ollama**
```bash
# Install: https://ollama.com
ollama pull llama3
ollama serve
```

**Option B — LM Studio**
- Download LM Studio at lmstudio.ai
- Load any model
- Start the local server (port 1234)
""")

    st.divider()
    st.markdown("**Sample data**")
    st.caption("No data? Use `data/sample_transactions.csv` from the project.")

# ------------------------------------------------------------------
# Main area
# ------------------------------------------------------------------

st.header("Financial EDA Analyst")
st.caption("Upload a financial CSV or Excel file to begin analysis.")

tab_upload, tab_kpis, tab_anomaly, tab_ai, tab_export = st.tabs(
    ["Upload & Overview", "KPIs & Health", "Anomaly Detection", "AI Narrative", "Export"]
)

# ------------------------------------------------------------------
# Tab 1 — Upload & Overview
# ------------------------------------------------------------------

with tab_upload:
    uploaded = st.file_uploader(
        "Upload financial data",
        type=["csv", "xlsx", "xls"],
        help="Supports CSV and Excel. Columns should include date, amount, and optionally category.",
    )

    if uploaded is None:
        st.info("Upload a file to start. You can use `data/sample_transactions.csv` as a demo.")
        st.stop()

    @st.cache_data
    def load_file(file_bytes: bytes, filename: str) -> pd.DataFrame:
        if filename.endswith((".xlsx", ".xls")):
            return pd.read_excel(io.BytesIO(file_bytes))
        return pd.read_csv(io.BytesIO(file_bytes))

    df_raw = load_file(uploaded.read(), uploaded.name)
    analyzer = FinancialAnalyzer(df_raw)

    col1, col2, col3 = st.columns(3)
    col1.metric("Rows", f"{len(df_raw):,}")
    col2.metric("Columns", len(df_raw.columns))
    col3.metric("Missing values", int(df_raw.isna().sum().sum()))

    st.subheader("Detected column mapping")
    cols_detected = {k: v or "—" for k, v in analyzer.cols.items()}
    st.table(pd.DataFrame.from_dict(cols_detected, orient="index", columns=["Column"]))

    st.subheader("Data preview")
    st.dataframe(df_raw.head(10), use_container_width=True)

    st.subheader("Data types")
    dtypes_df = df_raw.dtypes.reset_index()
    dtypes_df.columns = ["Column", "Type"]
    st.dataframe(dtypes_df, use_container_width=True)

# ------------------------------------------------------------------
# Helper — require file to be uploaded for remaining tabs
# ------------------------------------------------------------------


def require_upload():
    if "uploaded" not in dir() or uploaded is None:
        st.info("Upload a file in the **Upload & Overview** tab first.")
        st.stop()


# ------------------------------------------------------------------
# Tab 2 — KPIs & Health
# ------------------------------------------------------------------

with tab_kpis:
    if uploaded is None:
        st.info("Upload a file in the **Upload & Overview** tab first.")
    else:
        kpis = analyzer.compute_kpis()

        if not kpis:
            st.warning("Could not compute KPIs — no numeric amount column detected.")
        else:
            col1, col2, col3, col4 = st.columns(4)
            col1.metric("Total Revenue", f"{kpis.get('total_revenue', 0):,.2f}")
            col2.metric("Total Expenses", f"{kpis.get('total_expenses', 0):,.2f}")

            net = kpis.get("net_result", 0)
            col3.metric("Net Result", f"{net:,.2f}", delta=f"{net:,.2f}", delta_color="normal")

            er = kpis.get("expense_ratio")
            col4.metric("Expense Ratio", f"{er:.1%}" if er else "N/A")

            col5, col6 = st.columns(2)
            col5.metric("Avg Transaction", f"{kpis.get('avg_transaction', 0):,.2f}")
            col6.metric("Transaction Count", f"{kpis.get('transaction_count', 0):,}")

            st.divider()

            monthly = analyzer.monthly_summary()
            if not monthly.empty:
                st.subheader("Monthly cash flow")
                fig_monthly = go.Figure()
                fig_monthly.add_bar(x=monthly["month"], y=monthly["revenue"], name="Revenue", marker_color="#1B4F72")
                fig_monthly.add_bar(x=monthly["month"], y=monthly["expenses"].abs(), name="Expenses", marker_color="#E74C3C")
                fig_monthly.add_scatter(x=monthly["month"], y=monthly["net"], name="Net", line=dict(color="#27AE60", width=2))
                fig_monthly.update_layout(barmode="group", xaxis_title="Month", yaxis_title="Amount")
                st.plotly_chart(fig_monthly, use_container_width=True)

            cat = analyzer.category_breakdown()
            if not cat.empty:
                st.subheader("Category breakdown")
                fig_cat = px.pie(
                    cat,
                    values="total",
                    names="category",
                    title="Distribution by category",
                    color_discrete_sequence=px.colors.sequential.Blues_r,
                )
                col_pie, col_bar = st.columns(2)
                col_pie.plotly_chart(fig_cat, use_container_width=True)

                fig_bar = px.bar(
                    cat.sort_values("total"),
                    x="total",
                    y="category",
                    orientation="h",
                    title="Total by category",
                    color="total",
                    color_continuous_scale="Blues",
                )
                col_bar.plotly_chart(fig_bar, use_container_width=True)

# ------------------------------------------------------------------
# Tab 3 — Anomaly Detection
# ------------------------------------------------------------------

with tab_anomaly:
    if uploaded is None:
        st.info("Upload a file in the **Upload & Overview** tab first.")
    else:
        anomalies = analyzer.detect_anomalies()
        amount_col = analyzer.cols.get("amount")

        col1, col2 = st.columns([1, 3])
        col1.metric("Anomalies detected", len(anomalies))
        col1.caption("Method: IQR × 3 (extreme outliers)")

        if amount_col and amount_col in df_raw.columns:
            amounts = df_raw[amount_col].dropna()
            is_anomaly = df_raw.index.isin(anomalies.index)

            fig_scatter = go.Figure()
            fig_scatter.add_scatter(
                y=df_raw.loc[~is_anomaly, amount_col],
                x=df_raw.loc[~is_anomaly].index,
                mode="markers",
                name="Normal",
                marker=dict(color="#1B4F72", size=4, opacity=0.5),
            )
            if not anomalies.empty:
                fig_scatter.add_scatter(
                    y=anomalies[amount_col],
                    x=anomalies.index,
                    mode="markers",
                    name="Anomaly",
                    marker=dict(color="#E74C3C", size=8, symbol="x"),
                )
            fig_scatter.update_layout(title="Transaction amounts — anomalies highlighted", xaxis_title="Row index", yaxis_title="Amount")
            col2.plotly_chart(fig_scatter, use_container_width=True)

        if not anomalies.empty:
            st.subheader("Anomalous transactions")
            st.dataframe(anomalies, use_container_width=True)
        else:
            st.success("No anomalies detected in this dataset.")

# ------------------------------------------------------------------
# Tab 4 — AI Narrative
# ------------------------------------------------------------------

with tab_ai:
    if uploaded is None:
        st.info("Upload a file in the **Upload & Overview** tab first.")
    elif not llm_client.is_available():
        st.warning("No local LLM detected.")
        st.markdown("""
To enable the AI narrative, start a local LLM:

**Ollama**
```bash
ollama pull llama3
ollama serve
```

**LM Studio**
- Load a model and start the local server on port 1234.

Then reload this page.
""")
    else:
        kpis = analyzer.compute_kpis()
        anomalies = analyzer.detect_anomalies()
        cat = analyzer.category_breakdown()
        monthly = analyzer.monthly_summary()

        top_cats = cat["category"].tolist()[-5:] if not cat.empty else []

        if not monthly.empty:
            best_month = monthly.loc[monthly["net"].idxmax(), "month"]
            worst_month = monthly.loc[monthly["net"].idxmin(), "month"]
            trend_str = f"Best month: {best_month}, Worst month: {worst_month}"
        else:
            trend_str = "Monthly trend data unavailable"

        prompt = build_llm_prompt(
            kpis=kpis,
            anomaly_count=len(anomalies),
            top_categories=top_cats,
            monthly_trend=trend_str,
        )
        st.session_state.llm_prompt = prompt

        if st.button("Generate Executive Summary", type="primary"):
            with st.spinner(f"Generating via {llm_client.backend_name()} ({llm_model})..."):
                narrative = llm_client.generate(prompt)
                st.session_state.llm_narrative = narrative

        if st.session_state.llm_narrative:
            st.subheader("Executive Summary")
            st.markdown(st.session_state.llm_narrative)

        with st.expander("View prompt sent to LLM"):
            st.code(prompt, language="text")

# ------------------------------------------------------------------
# Tab 5 — Export
# ------------------------------------------------------------------

with tab_export:
    if uploaded is None:
        st.info("Upload a file in the **Upload & Overview** tab first.")
    else:
        kpis = analyzer.compute_kpis()
        anomalies = analyzer.detect_anomalies()
        monthly = analyzer.monthly_summary()

        st.subheader("Download reports")

        col1, col2, col3 = st.columns(3)

        with col1:
            pdf_bytes = generate_pdf_report(
                kpis=kpis,
                anomaly_df=anomalies,
                llm_narrative=st.session_state.llm_narrative,
            )
            st.download_button(
                label="Download PDF Report",
                data=pdf_bytes,
                file_name="financial_report.pdf",
                mime="application/pdf",
            )
            st.caption("Full report with KPIs, anomalies, and AI narrative (if generated)")

        with col2:
            if not anomalies.empty:
                st.download_button(
                    label="Download Anomalies CSV",
                    data=anomalies.to_csv(index=False).encode(),
                    file_name="anomalies.csv",
                    mime="text/csv",
                )
                st.caption(f"{len(anomalies)} anomalous transactions")
            else:
                st.info("No anomalies to export.")

        with col3:
            if not monthly.empty:
                st.download_button(
                    label="Download Monthly Summary CSV",
                    data=monthly.to_csv(index=False).encode(),
                    file_name="monthly_summary.csv",
                    mime="text/csv",
                )
                st.caption("Month-by-month revenue, expenses, and net")
            else:
                st.info("No monthly summary available.")
