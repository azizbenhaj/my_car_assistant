import pandas as pd
from sqlalchemy import create_engine

DATABASE_URL = "postgresql://ahmedazizbenhajhmidagmail.com@localhost/cars_db"
CSV_FALLBACKS = {
    "cars": "car_dataset.csv",
    "cars_2025": "car_dataset_2025.csv",
}

def get_engine():
    return create_engine(DATABASE_URL, pool_pre_ping=True)

def save_dataframe(df: pd.DataFrame, table_name: str):
    """Save DataFrame to PostgreSQL."""
    try:
        engine = get_engine()
        df.to_sql(table_name, engine, if_exists="replace", index=False)
        print(f"✅ Saved {len(df)} rows to '{table_name}'")
    except Exception as e:
        print(f"❌ Error: {e}")

def load_dataframe(table_name: str) -> pd.DataFrame:
    """Load DataFrame from PostgreSQL."""
    try:
        engine = get_engine()
        return pd.read_sql(f"SELECT * FROM {table_name}", engine)
    except Exception as e:
        print(f"❌ Error loading table '{table_name}' from PostgreSQL: {e}")
        fallback_csv = CSV_FALLBACKS.get(table_name)
        if not fallback_csv:
            return pd.DataFrame()
        try:
            # Fallback to local CSV so the chatbot can still work without DB.
            df = pd.read_csv(fallback_csv, low_memory=False)
            df.columns = [c.lower() for c in df.columns]
            print(f"ℹ️ Loaded {len(df)} rows from local CSV fallback: {fallback_csv}")
            return df
        except Exception as csv_error:
            print(f"❌ Error loading local CSV fallback: {csv_error}")
            return pd.DataFrame()

