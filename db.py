import pandas as pd
from sqlalchemy import create_engine

DATABASE_URL = "postgresql://ahmedazizbenhajhmidagmail.com@localhost/cars_db"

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
        print(f"❌ Error: {e}")
        return pd.DataFrame()

