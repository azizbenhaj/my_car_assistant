import pandas as pd
from db import load_dataframe

ALIASES = {
    "body_type": ["body_type", "bodytype"],
    "engine_size": ["engine_size", "engin_size"],
    "maker": ["maker", "brand"],
    "model": ["model"],
    "year": ["year"],
    "km": ["km", "mileage"],
    "fuel_type": ["fuel_type", "fuel"],
    "gearbox": ["gearbox", "transmission"],
    "country": ["country"],
}


def _resolve_column(df: pd.DataFrame, logical_name: str) -> str | None:
    for candidate in ALIASES.get(logical_name, [logical_name]):
        if candidate in df.columns:
            return candidate
    return None


def _normalize_fuel(value):
    if value is None:
        return None
    text = str(value).strip().lower()
    mapping = {
        "petrol": "gasoline",
        "gasoline": "gasoline",
        "diesel": "diesel",
        "electric": "electric",
        "hybrid": "hybrid",
    }
    return mapping.get(text, text)


def _normalize_numeric(value):
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def find_similar_cars(extracted_car_data: dict) -> pd.DataFrame:
    """
    Finds similar cars in the database based on the extracted car data.
    Returns the top 50 similar items.
    """
    df = load_dataframe("cars")
    if df.empty:
        return pd.DataFrame()

    df.columns = [c.lower() for c in df.columns]
    # Normalize dataset values used by filtering logic.
    for col in ("maker", "model", "bodytype", "fuel_type", "gearbox", "country"):
        if col in df.columns:
            df[col] = df[col].astype(str).str.strip()
    if "fuel_type" in df.columns:
        df["fuel_type"] = df["fuel_type"].str.lower().replace({"petrol": "gasoline"})
    if "engin_size" in df.columns:
        df["engin_size"] = (
            df["engin_size"]
            .astype(str)
            .str.extract(r"(\d+(?:\.\d+)?)", expand=False)
            .astype(float)
        )
    if "year" in df.columns:
        df["year"] = pd.to_numeric(df["year"], errors="coerce")
    if "km" in df.columns:
        df["km"] = pd.to_numeric(df["km"], errors="coerce")

    filtered_df = df.copy()
    for key, value in extracted_car_data.items():
        if value is None:
            continue

        col = _resolve_column(filtered_df, key)
        if not col:
            continue

        if key in {"maker", "model", "gearbox", "body_type", "country"}:
            value_text = str(value).strip()
            if value_text:
                series = filtered_df[col].astype(str)
                filtered_df = filtered_df[
                    (series.str.lower() == value_text.lower())
                    | (series.str.contains(value_text, case=False, na=False))
                ]
        elif key == "fuel_type":
            norm = _normalize_fuel(value)
            if norm:
                series = filtered_df[col].astype(str).str.lower()
                filtered_df = filtered_df[series == norm]
        elif key == "year":
            num_value = _normalize_numeric(value)
            if num_value is not None:
                filtered_df = filtered_df[
                    (filtered_df[col] >= num_value - 2) & (filtered_df[col] <= num_value + 2)
                ]
        elif key == "km":
            num_value = _normalize_numeric(value)
            if num_value is not None:
                if num_value == 0:
                    filtered_df = filtered_df[filtered_df[col] <= 5000]
                else:
                    filtered_df = filtered_df[
                        (filtered_df[col] >= num_value * 0.5) & (filtered_df[col] <= num_value * 1.5)
                    ]
        elif key == "engine_size":
            num_value = _normalize_numeric(value)
            if num_value is not None:
                filtered_df = filtered_df[
                    (filtered_df[col] >= num_value - 0.5) & (filtered_df[col] <= num_value + 0.5)
                ]
    
    # For now, "similarity" is just filtering.
    # If the filtered_df is still large, we could add more sophisticated sorting or embedding-based similarity here.
    
    return filtered_df.head(50)


def get_new_car_variants(maker: str | None, model: str | None) -> pd.DataFrame:
    """
    Returns available variants from the 2025 dataset for the selected maker/model,
    including different engines and characteristics.
    """
    if not maker and not model:
        return pd.DataFrame()

    df = load_dataframe("cars_2025")
    if df.empty:
        return pd.DataFrame()

    df.columns = [c.lower() for c in df.columns]
    filtered = df.copy()

    if maker:
        maker_text = str(maker).strip()
        if maker_text and "maker" in filtered.columns:
            filtered = filtered[
                filtered["maker"].astype(str).str.contains(maker_text, case=False, na=False)
            ]

    if model:
        model_text = str(model).strip()
        if model_text and "model" in filtered.columns:
            filtered = filtered[
                filtered["model"].astype(str).str.contains(model_text, case=False, na=False)
            ]

    if filtered.empty:
        return pd.DataFrame()

    preferred_cols = [
        "maker",
        "model",
        "engines",
        "cc/battery capacity",
        "horse_power",
        "top_speed",
        "performance(0-100)km/h",
        "fuel_type",
        "seat_num",
        "torque",
        "price",
    ]
    available_cols = [col for col in preferred_cols if col in filtered.columns]
    if available_cols:
        filtered = filtered[available_cols]

    dedupe_cols = [col for col in ["maker", "model", "engines", "cc/battery capacity"] if col in filtered.columns]
    if dedupe_cols:
        filtered = filtered.drop_duplicates(subset=dedupe_cols, keep="first")
    else:
        filtered = filtered.drop_duplicates()

    return filtered.sort_values(
        by=[col for col in ["maker", "model", "engines"] if col in filtered.columns]
    ).reset_index(drop=True)


def get_market_avg_price_by_year(maker: str | None, model: str | None) -> pd.DataFrame:
    """
    Used-car market: average listing price per year for the given maker and model
    across the full inventory (not limited to the top-50 similar listings).
    """
    if not maker and not model:
        return pd.DataFrame()

    df = load_dataframe("cars")
    if df.empty:
        return pd.DataFrame()

    df = df.copy()
    df.columns = [c.lower() for c in df.columns]
    if "maker" not in df.columns or "model" not in df.columns:
        return pd.DataFrame()

    for col in ("maker", "model"):
        if col in df.columns:
            df[col] = df[col].astype(str).str.strip()

    filtered = df
    if maker:
        m = str(maker).strip()
        if m:
            filtered = filtered[
                filtered["maker"].astype(str).str.contains(m, case=False, na=False)
            ]
    if model:
        mo = str(model).strip()
        if mo:
            filtered = filtered[
                filtered["model"].astype(str).str.contains(mo, case=False, na=False)
            ]

    if filtered.empty or "year" not in filtered.columns or "price" not in filtered.columns:
        return pd.DataFrame()

    filtered = filtered.copy()
    filtered["year"] = pd.to_numeric(filtered["year"], errors="coerce")
    filtered["price"] = pd.to_numeric(filtered["price"], errors="coerce")
    filtered = filtered.dropna(subset=["year", "price"])

    if filtered.empty:
        return pd.DataFrame()

    out = (
        filtered.groupby("year", as_index=False)
        .agg(avg_price=("price", "mean"), listings=("price", "count"))
        .sort_values("year")
        .reset_index(drop=True)
    )
    return out
