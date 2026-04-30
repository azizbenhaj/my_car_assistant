import pandas as pd
from db import save_dataframe


print("📂 Loading car_dataset_2025.csv...")
df = pd.read_csv("car_dataset_2025.csv", low_memory=False)
df.columns = [c.lower() for c in df.columns]

print(f"✅ Loaded {len(df)} rows")
print(f"Columns: {list(df.columns)}")

print("💾 Saving to PostgreSQL table 'cars_2025'...")
save_dataframe(df, "cars_2025")
print("✅ Done!")
