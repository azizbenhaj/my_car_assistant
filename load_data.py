import pandas as pd
from db import save_dataframe

# Load CSV
print("📂 Loading car_dataset.csv...")
df = pd.read_csv("car_dataset.csv", low_memory=False)

# Clean column names
df.columns = [c.lower() for c in df.columns]

print(f"✅ Loaded {len(df)} rows")
print(f"Columns: {list(df.columns)}")

# Save to database
print("💾 Saving to PostgreSQL...")
save_dataframe(df, "cars")
print("✅ Done!")
