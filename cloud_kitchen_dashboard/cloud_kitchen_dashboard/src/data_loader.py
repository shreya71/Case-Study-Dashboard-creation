

from __future__ import annotations

from pathlib import Path
from typing import Final

import numpy as np
import pandas as pd
import streamlit as st



DEFAULT_DATA_PATH: Final[Path] = (
    Path(__file__).resolve().parent.parent / "data" / "Kittchen_PNL_Data.xlsx"
)


REVENUE_BUCKETS: Final[list[tuple[str, float, float]]] = [
    ("(a) Below INR 15 lacs", -np.inf, 15_00_000),
    ("(b) INR 15 to 25 lacs", 15_00_000, 25_00_000),
    ("(c) INR 25 to 35 lacs", 25_00_000, 35_00_000),
    ("(d) INR 35 to 45 lacs", 35_00_000, 45_00_000),
    ("(e) Above INR 45 lacs", 45_00_000, np.inf),
]

VARIANCE_BUCKETS: Final[list[tuple[str, float, float]]] = [
    ("(a) Var < 2%",   -np.inf, 2.0),
    ("(b) Var 2% to 3%", 2.0, 3.0),
    ("(c) Var 3% to 5%", 3.0, 5.0),
    ("(d) Var > 5%",     5.0, np.inf),
]


def _assign_bucket(value: float, buckets: list[tuple[str, float, float]]) -> str:
   
    for label, lo, hi in buckets:
        if lo <= value < hi:
            return label
    return buckets[-1][0] 


def assign_revenue_bucket(series: pd.Series) -> pd.Categorical:
    
    edges = [b[1] for b in REVENUE_BUCKETS] + [REVENUE_BUCKETS[-1][2]]
    labels = [b[0] for b in REVENUE_BUCKETS]
   
    return pd.cut(series, bins=edges, labels=labels, right=False, ordered=True)


def assign_variance_bucket(series: pd.Series) -> pd.Categorical:
    
    edges = [b[1] for b in VARIANCE_BUCKETS] + [VARIANCE_BUCKETS[-1][2]]
    labels = [b[0] for b in VARIANCE_BUCKETS]
    return pd.cut(series, bins=edges, labels=labels, right=False, ordered=True)




def _parse_month(month_str: pd.Series) -> pd.Series:
  
    return pd.to_datetime(month_str, format="%b-%Y")


def _safe_div(num: pd.Series, den: pd.Series) -> pd.Series:
    
    return np.where(den != 0, num / den, 0.0)


def preprocess(df_raw: pd.DataFrame) -> pd.DataFrame:
   
    df = df_raw.copy()

    
    
    str_cols = df.select_dtypes(include="object").columns
    for col in str_cols:
        df[col] = df[col].str.strip()

    
    df["MONTH_DT"] = _parse_month(df["MONTH"])
    df["MONTH_LABEL"] = df["MONTH_DT"].dt.strftime("%b %Y")

    
    df["GM %"]       = _safe_div(df["GROSS MARGIN"],   df["NET REVENUE"]) * 100
    df["EBITDA %"]   = _safe_div(df["KITCHEN EBITDA"], df["NET REVENUE"]) * 100
    df["VARIANCE %"] = _safe_div(df["VARIANCE"],       df["CART SALES"])  * 100
    df["DISCOUNT %"] = _safe_div(df["DISCOUNT"],       df["CART SALES"])  * 100
    df["AOV"]        = _safe_div(df["NET REVENUE"],    df["ORDER COUNT"])

    
    df["REVENUE BUCKET"]  = assign_revenue_bucket(df["NET REVENUE"])
    df["VARIANCE BUCKET"] = assign_variance_bucket(df["VARIANCE %"])

    
    int_cols = ["ORDER COUNT"]
    float_cols = [
        "CART SALES", "DISCOUNT", "NET REVENUE", "IDEAL FOOD COST",
        "GROSS MARGIN", "KITCHEN EBITDA", "VARIANCE",
        "GM %", "EBITDA %", "VARIANCE %", "DISCOUNT %", "AOV",
    ]
    df[int_cols]   = df[int_cols].apply(pd.to_numeric, downcast="integer")
    df[float_cols] = df[float_cols].apply(pd.to_numeric, downcast="float")

    return df






@st.cache_data(show_spinner="Loading kitchen P&L data...", ttl=3600)
def load_data(file_path: str | Path | None = None) -> pd.DataFrame:
  
    path = Path(file_path) if file_path else DEFAULT_DATA_PATH
    if not path.exists():
        raise FileNotFoundError(
            f"Dataset not found at {path}. Place Kittchen_PNL_Data.xlsx in the data/ folder."
        )

    
    raw = pd.read_excel(path, sheet_name=0, header=1, engine="openpyxl")
    return preprocess(raw)


def month_order(df: pd.DataFrame) -> list[str]:
    
    return (
        df[["MONTH_DT", "MONTH_LABEL"]]
        .drop_duplicates()
        .sort_values("MONTH_DT")["MONTH_LABEL"]
        .tolist()
    )
