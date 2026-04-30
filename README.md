# Financial EDA Analyst
![alt text](image.png)

**Upload. Analyze. Understand. — No API keys. No cloud. Just local AI.**

Automated financial intelligence for finance teams: upload a CSV or Excel file and get instant KPI analysis, anomaly detection, category breakdowns, and an AI-generated executive summary — all running locally on your machine.

---

## Why this exists

Finance teams spend hours formatting data and writing the same analysis reports.
This tool automates the first pass: load raw transaction data, surface the key numbers, flag the outliers, and generate a narrative ready for review.

Useful for:
- CFO dashboards and monthly reporting prep
- Audit preparation (anomaly flagging, category review)
- Expense monitoring and budget vs. actuals analysis
- Financial analysts who want narrative output from tabular data

---

## Architecture

```
CSV / Excel
    │
    ▼
┌─────────────────────────────────────────────────────────┐
│                   Streamlit App                         │
│                                                         │
│  ┌──────────────┐   ┌──────────────┐   ┌─────────────┐ │
│  │FinancialAnaly│   │  Plotly      │   │ LocalLLM    │ │
│  │zer           │   │  Charts      │   │ Client      │ │
│  │              │   │              │   │             │ │
│  │ • KPIs       │   │ • Monthly    │   │ Ollama      │ │
│  │ • Anomalies  │   │   cash flow  │   │ (port 11434)│ │
│  │ • Categories │   │ • Category   │   │     OR      │ │
│  │ • Cash flow  │   │   breakdown  │   │ LM Studio   │ │
│  └──────────────┘   └──────────────┘   │ (port 1234) │ │
│                                        └─────────────┘ │
│                         ┌──────────┐                    │
│                         │  fpdf2   │                    │
│                         │ PDF Export│                   │
│                         └──────────┘                    │
└─────────────────────────────────────────────────────────┘
```

---

## Features

- **Auto column detection** — works with any CSV that has date, amount, and category-like columns
- **KPI dashboard** — revenue, expenses, net result, expense ratio, avg transaction
- **Monthly cash flow chart** — revenue vs. expenses vs. net per month
- **Category breakdown** — pie + bar charts by spending category

![alt text](image-1.png)
![alt text](image-2.png)

- **Anomaly detection** — IQR-based outlier flagging with visual scatter plot

![alt text](image-3.png)

- **AI executive summary** — local LLM generates a 3-paragraph CFO-ready narrative

![alt text](image-4.png)

- **PDF export** — full report with KPIs, anomalies table, and AI narrative

![alt text](image-5.png)

- **No API keys required** — uses Ollama or LM Studio running locally

---

## Setup

```bash
# Install dependencies
pip install -r requirements.txt

# Run the app
streamlit run app/main.py
```

Open `http://localhost:8501` in your browser.

---

## Local LLM Setup

The AI narrative tab requires a local LLM. Two options:

### Option A — Ollama (recommended)

```bash
# Install from https://ollama.com
ollama pull llama3
ollama serve
```

The app auto-detects Ollama on `localhost:11434`.

### Option B — LM Studio

1. Download from lmstudio.ai
2. Load any chat model (e.g., Mistral 7B, Llama 3)
3. Start the local server — it runs on `localhost:1234`

The app auto-detects LM Studio via its OpenAI-compatible API.

If no LLM is running, all other features (KPIs, anomalies, charts, PDF) still work normally.

---

## Sample Data

A demo dataset is included at `data/sample_transactions.csv`.

200 transactions for a fictional company across 2024, with:
- Multiple categories: Revenue, Salaries, Marketing, IT Infrastructure, Legal, Travel, Consulting
- Realistic income and expense distributions
- 4 injected anomalies (large outlier transactions)

Expected columns format: `date, description, category, type, amount, currency`

---

## Supported Input Formats

The app uses heuristic column detection — no rigid schema required.

| Column type | Detected by name patterns |
|---|---|
| Date | `date`, `time`, `period`, `month` |
| Amount | `amount`, `value`, `total`, `price`, `cost`, `revenue`, `expense` |
| Category | `category`, `type`, `label`, `group`, `segment` |
| Description | `description`, `desc`, `note`, `narration` |

---

*Author: Vanella Dzikang — Data Analysis & System Design Engineer*
