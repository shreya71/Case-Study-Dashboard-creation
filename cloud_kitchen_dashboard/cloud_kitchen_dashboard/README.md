# Cloud Kitchen P&L — Streamlit Dashboard

Interactive Profit & Loss dashboard for a cloud-kitchen operator, built with **Streamlit + Plotly**. Two main dashboards (Kitchen Level P&L, Variance Level P&L) plus a bonus insights tab.

---

## What's inside

### Dashboard 1 — Kitchen Level P&L

- **9 filters** in the sidebar: Store, City, Month, Zone, Status, Revenue Cohort, CM Cohort, EBITDA Category, EBITDA Cohort
- **3 range sliders**: GM %, EBITDA (₹), Net Revenue (₹)
- **8 KPI tiles**: Net Revenue, EBITDA, Gross Margin, Active Stores, Orders, AOV, Variance, Discount %
- **Charts**: Revenue/EBITDA trend, margin funnel, city revenue + store count, store scatter (Revenue × EBITDA), margin-quality scatter (GM × EBITDA %), Top-N / Bottom-N performers (configurable metric & N), variance distribution, variance-by-city box
- **Kitchen Snapshot table** with conditional formatting

### Dashboard 2 — Variance Level P&L

- Top-of-page **variance category filter** (`< 2%`, `2-3%`, `3-5%`, `> 5%`)
- **Sub-dashboard 1**: Avg variance % by revenue bucket × month (pivot + bar + heatmap)
- **Sub-dashboard 2**: Distinct store count by revenue bucket × month (pivot + heatmap)

### Bonus tab — Extra Insights

- Correlation heatmap across all numeric drivers
- Zone-wise summary
- Cohort-wise drill-down (choose any cohort dimension)
- Auto-generated narrative observations

---

## Quick start

```bash
# 1. Clone / unzip this folder, then:
cd cloud_kitchen_dashboard

# 2. Create + activate a virtualenv (recommended)
python3 -m venv .venv
source .venv/bin/activate          # macOS / Linux
# .venv\Scripts\activate            # Windows PowerShell

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run
streamlit run app.py
```

The dashboard opens at <http://localhost:8501>.

If you swap the dataset, drop the new file in `data/Kittchen_PNL_Data.xlsx` (same name and header layout) and hit the **🔄 Refresh data** button in the top right.

---

## Project layout

```
cloud_kitchen_dashboard/
├── app.py                    # Streamlit entry point — layout + orchestration
├── requirements.txt
├── README.md
├── data/
│   └── Kittchen_PNL_Data.xlsx
├── notebooks/
│   └── EDA.ipynb             # Exploratory analysis
└── src/
    ├── __init__.py
    ├── data_loader.py        # Excel loader + preprocessing + bucket assignment
    ├── metrics.py            # KPI + aggregation helpers
    ├── charts.py             # Reusable Plotly figure builders
    └── ui_components.py      # Sidebar filters, KPI strip, downloads, table styling
```

Every layer is pure-Python-function so each piece is independently testable.

---

## Performance & real-time refresh

The brief calls out optimisation for real-time refresh. Concretely:

| Optimisation                                     | Where              | Effect                                                                      |
| ------------------------------------------------ | ------------------ | --------------------------------------------------------------------------- |
| `@st.cache_data` on `load_data`                  | `data_loader.py`   | Loads + preprocesses the Excel **once** until the file changes              |
| `pd.to_datetime(..., format=...)`                | `data_loader.py`   | Skips inference — ~10× faster than the default path                         |
| Numeric downcasting (`float32`, smaller ints)    | `data_loader.py`   | Cuts the in-memory frame from ~1.6 MB to ~1.4 MB, helps on bigger datasets  |
| Single boolean mask in `apply_filters`           | `ui_components.py` | One pass through the index instead of N chained boolean indexing operations |
| `groupby(..., observed=True)` everywhere         | `metrics.py`       | Avoids materialising empty categorical cross-products                       |
| `pd.cut(..., right=False)` for bucket assignment | `data_loader.py`   | Vectorised, runs in microseconds                                            |

To scale further (millions of rows), the next steps would be: (a) replace the Excel source with Parquet, (b) wrap `load_data` in `@st.cache_resource` with explicit invalidation on file mtime, (c) move aggregations to DuckDB / Polars.

---

## Versions

|           | Tested                 |
| --------- | ---------------------- |
| Python    | **3.10 / 3.11 / 3.12** |
| Streamlit | 1.32+                  |
| Plotly    | 5.20+                  |
| Pandas    | 2.1+                   |
| NumPy     | 1.26+                  |
| openpyxl  | 3.1+                   |

See `requirements.txt` for exact pins.

---

## Reproducing the analysis without Streamlit

Every aggregation lives in `src/metrics.py` and takes a plain DataFrame. You can use them in any notebook:

```python
from src.data_loader import load_data, month_order
from src.metrics import compute_kpis, store_summary, variance_by_revenue_summary

df = load_data()
months = month_order(df)

kpis = compute_kpis(df)
stores = store_summary(df)
pivot = variance_by_revenue_summary(df, months)
```

See `notebooks/EDA.ipynb` for the full exploration.

---

## Design notes

- **All percentages are weighted at roll-up time.** Averaging per-row percentages would over-weight small stores. The dashboard always computes `Σ numerator / Σ denominator`.
- **Buckets follow the template exactly**, even though the dataset's actual variance % range (0.14% – 1.22%) sits entirely inside the first bucket. The four-bucket structure is preserved so the dashboard remains correct on future, wider-spread data.
- **Empty filter == 'all'.** A multiselect with nothing selected is treated as 'show everything in this column' — a common UX shortcut that avoids the user having to tick every option.
- **Cache invalidates on file change.** Streamlit's hashing keys on the path argument; replacing the Excel file triggers a fresh load.
- **No PII handling.** Store names are fictional (`Acevedo Inc`, `Smith Ltd`, etc.) so the dashboard is safe to demo as-is.

---

## Troubleshooting

**`FileNotFoundError`** — make sure `data/Kittchen_PNL_Data.xlsx` exists. The loader looks for that exact path relative to the project root.

**`Empty DataFrame after filters`** — widen one of the range sliders; the sidebar shows a warning when the active slice has zero rows.

**Slow first load** — the `@st.cache_data` decorator means the first load reads the Excel; subsequent reruns are instant. If the Excel itself is slow, convert it to Parquet:

```python
import pandas as pd
pd.read_excel("data/Kittchen_PNL_Data.xlsx", sheet_name=0, header=1) \
  .to_parquet("data/kitchen_pnl.parquet")
```

…and update `load_data` to read from Parquet.
