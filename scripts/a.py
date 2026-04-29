import pandas as pd

MASTER_PATH = r"B:\Retail Location Intelligence\master_grid_features.csv"

df = pd.read_csv(MASTER_PATH)

cols = ["ntl_mean", "ntl_threshold_used"]

for col in cols:
    print("=" * 60)
    print(f"FEATURE: {col}")
    print("-" * 60)

    s = df[col]

    print(f"dtype: {s.dtype}")
    print(f"min: {s.min()}")
    print(f"max: {s.max()}")
    print(f"mean: {s.mean()}")
    print(f"median: {s.median()}")
    print(f"std: {s.std()}")
    print(f"missing %: {s.isna().mean() * 100:.2f}%")
    print(f"unique values: {s.nunique()}")

    print("\nTop 10 most frequent values:")
    print(s.value_counts().head(10))

    print("\nBottom 10 values:")
    print(s.sort_values().head(10))

    print("\nTop 10 values:")
    print(s.sort_values(ascending=False).head(10))
