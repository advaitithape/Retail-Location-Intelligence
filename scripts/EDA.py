import geopandas as gpd
import pandas as pd

# ===================================
# CONFIG: change only this path
# ===================================
PATH = r"B:\Retail Location Intelligence\osm_geojson_files\osm_pune_transport_access.geojson"

# ===================================
# LOAD
# ===================================
gdf = gpd.read_file(PATH)

print("\n================ BASIC INFO ================\n")
print("Total rows:", len(gdf))
print("CRS:", gdf.crs)

print("\n================ GEOMETRY TYPES ================\n")
print(gdf.geometry.type.value_counts())

print("\n================ AVAILABLE COLUMNS ================\n")
print(list(gdf.columns))

# ===================================
# COMMON TAG DISTRIBUTIONS (if present)
# ===================================
common_tags = [
    "amenity",
    "shop",
    "cuisine",
    "brand",
    "tourism",
    "leisure"
]

for col in common_tags:
    if col in gdf.columns:
        print(f"\n================ {col.upper()} COUNTS ================\n")
        print(gdf[col].value_counts(dropna=False).head(20))

# ===================================
# NAME UNIQUENESS
# ===================================
if "name" in gdf.columns:
    print("\n================ NAME UNIQUENESS ================\n")
    print("Unique names:", gdf["name"].nunique(dropna=True))

# ===================================
# CREATE REPRESENTATIVE POINT
# ===================================
gdf = gdf.to_crs(epsg=32643)

gdf["point_geom"] = gdf.geometry
mask = gdf.geometry.type != "Point"
gdf.loc[mask, "point_geom"] = gdf.loc[mask].geometry.centroid

gdf = gdf.set_geometry("point_geom").to_crs(epsg=4326)

gdf["lat"] = gdf.geometry.y
gdf["lon"] = gdf.geometry.x

# ===================================
# DUPLICATE CHECKS
# ===================================
print("\n================ DUPLICATES ================\n")

latlon_dups = gdf.duplicated(subset=["lat", "lon"], keep=False)
print("Duplicate lat-lon rows:", latlon_dups.sum())

if "name" in gdf.columns:
    name_latlon_dups = gdf.duplicated(subset=["name", "lat", "lon"], keep=False)
    print("Duplicate name + lat-lon rows:", name_latlon_dups.sum())

print("\n================ SUMMARY ================\n")
print("Total rows:", len(gdf))
print("Unique POI locations:", gdf[["lat", "lon"]].drop_duplicates().shape[0])

print("\nEDA complete. No rows dropped.")
