import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Load with dtype safety
bld_grid = pd.read_csv("/content/pune_grid_building_assignment.csv", dtype={'grid_id': str})
ntl_grid = pd.read_csv("/content/pune_grid_ntl_features.csv", dtype={'grid_id': str})

# Convert grid_id to string (uniform dtype)
bld_grid['grid_id'] = bld_grid['grid_id'].astype(str)
ntl_grid['grid_id'] = ntl_grid['grid_id'].astype(str)

# Merge SAFELY
df = bld_grid.merge(ntl_grid, on='grid_id', how='inner')
print(f"📊 Total grids: {len(df)}")

print("\n" + "="*50)
print("1. BASIC STATISTICS")
print("="*50)
print("\nNTL Mean:")
print(df['ntl_mean'].describe(percentiles=[0.25, 0.5, 0.75, 0.90, 0.95]))
print("\nBuilding Count:")
print(df['building_count'].describe(percentiles=[0.25, 0.5, 0.75, 0.90, 0.95]))

print("\n" + "="*50)
print("2. CORRELATION")
print("="*50)
corr = df['ntl_mean'].corr(df['building_count'])
print(f"NTL vs Buildings correlation: {corr:.3f}")

print("\n" + "="*50)
print("3. FILTER OPTIONS")
print("="*50)
ntl_p75 = df['ntl_mean'].quantile(0.75)
ntl_p90 = df['ntl_mean'].quantile(0.90)
bld_p75 = df['building_count'].quantile(0.75)

print(f"A) NTL ≥ {ntl_p75:.3f} (75th): {len(df[df['ntl_mean'] >= ntl_p75])} grids ({len(df[df['ntl_mean'] >= ntl_p75])/len(df)*100:.1f}%)")
print(f"B) NTL ≥ {ntl_p90:.3f} (90th): {len(df[df['ntl_mean'] >= ntl_p90])} grids ({len(df[df['ntl_mean'] >= ntl_p90])/len(df)*100:.1f}%)")
print(f"C) NTL>0 + Bld≥10: {len(df[(df['ntl_mean'] > 0) & (df['building_count'] >= 10)])} grids ({len(df[(df['ntl_mean'] > 0) & (df['building_count'] >= 10)])/len(df)*100:.1f}%)")

# Simple scatter (no subplots to avoid errors)
plt.figure(figsize=(10,6))
plt.scatter(df['ntl_mean'], df['building_count'], alpha=0.5, s=10)
plt.axvline(ntl_p75, color='orange', linestyle='--', label=f'75th NTL={ntl_p75:.2f}')
plt.axvline(ntl_p90, color='red', linestyle='--', label=f'90th NTL={ntl_p90:.2f}')
plt.axhline(bld_p75, color='green', linestyle='--', label=f'75th Bld={bld_p75:.0f}')
plt.xlabel('NTL Mean')
plt.ylabel('Building Count')
plt.title('Urban Filter Decision Matrix')
plt.legend()
plt.show()

print("\n🎯 RECOMMENDATION:")
print("• Pick option with 10-25% of total grids")
print("• For Pune: Aim for 1,500-3,000 urban grids")
print("\n💾 SAVE YOUR CHOICE:")
print("urban_grids = df[YOUR_CHOSEN_FILTER].copy()")
print("urban_grids.to_csv('pune_urban_grids.csv', index=False)")




# --------------------------------------------------------------------------------------------------


import pandas as pd
import geopandas as gpd

# =============================================================================
# PATHS
# =============================================================================
GRID_GEOJSON = r"B:\Retail Location Intelligence\osm_geojson_files\pune_500m_grids.geojson"
NTL_CSV = r"B:\Retail Location Intelligence\grid_features\pune_grid_ntl_features.csv"
OUTPUT_CSV = r"B:\Retail Location Intelligence\pune_candidate_grids_v1.csv"

# =============================================================================
# LOAD GRIDS
# =============================================================================
grids = gpd.read_file(GRID_GEOJSON)

# compute centroids correctly using metric CRS
grids_metric = grids.to_crs(epsg=32643)
grids_metric["centroid_geom"] = grids_metric.geometry.centroid

centroids_wgs84 = gpd.GeoSeries(
    grids_metric["centroid_geom"], crs=32643
).to_crs(epsg=4326)

grids["centroid_lat"] = centroids_wgs84.y
grids["centroid_lon"] = centroids_wgs84.x

grids = grids[["grid_id", "centroid_lat", "centroid_lon"]]

# =============================================================================
# LOAD NTL
# =============================================================================
ntl = pd.read_csv(NTL_CSV)

# =============================================================================
# MERGE GRIDS + NTL
# =============================================================================
df = grids.merge(ntl, on="grid_id", how="left")

# =============================================================================
# COMPUTE 75th PERCENTILE THRESHOLD
# =============================================================================
ntl_threshold = df["ntl_mean"].quantile(0.75)

# =============================================================================
# FILTER CANDIDATE GRIDS (OPTION A)
# =============================================================================
candidates = df[df["ntl_mean"] >= ntl_threshold].copy()

# add metadata
candidates["grid_active_flag"] = 1
candidates["ntl_threshold_used"] = ntl_threshold

# =============================================================================
# SAVE BACKBONE
# =============================================================================
candidates.to_csv(OUTPUT_CSV, index=False)

print("✅ Candidate grid backbone created")
print("📄 Output file:", OUTPUT_CSV)
print("📊 Total candidate grids:", len(candidates))
print("📈 NTL threshold (75th percentile):", ntl_threshold)
