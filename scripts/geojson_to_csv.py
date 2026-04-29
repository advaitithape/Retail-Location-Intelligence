'''
import geopandas as gpd
import pandas as pd

# -----------------------------------
# PATHS
# -----------------------------------
INPUT_GEOJSON = r"B:\Retail Location Intelligence\osm_pune_education_pois.geojson"
OUTPUT_CSV = r"B:\Retail Location Intelligence\pune_education_pois.csv"

# -----------------------------------
# LOAD GEOJSON
# -----------------------------------
gdf = gpd.read_file(INPUT_GEOJSON)

# -----------------------------------
# KEEP ONLY EDUCATION POIs
# -----------------------------------
valid_amenities = ["school", "college", "university", "training"]
gdf = gdf[gdf["amenity"].isin(valid_amenities)].copy()

# -----------------------------------
# FIX GEOMETRY
# Convert polygons/multipolygons → centroid
# -----------------------------------
# Project to metric CRS for correct centroid calculation
gdf = gdf.to_crs(epsg=32643)

gdf["point_geom"] = gdf.geometry
mask = gdf.geometry.type != "Point"
gdf.loc[mask, "point_geom"] = gdf.loc[mask].geometry.centroid

# Convert back to lat/lon
gdf = gdf.set_geometry("point_geom").to_crs(epsg=4326)

# -----------------------------------
# EXTRACT LAT / LON
# -----------------------------------
gdf["lat"] = gdf.geometry.y
gdf["lon"] = gdf.geometry.x

# -----------------------------------
# CREATE EDUCATION TYPE
# -----------------------------------
def education_type(amenity):
    if amenity == "school":
        return "school"
    if amenity == "college":
        return "college"
    if amenity == "university":
        return "university"
    if amenity == "training":
        return "coaching"
    return "other"

gdf["education_type"] = gdf["amenity"].apply(education_type)

# -----------------------------------
# SELECT FINAL COLUMNS FOR CSV
# -----------------------------------
final_columns = [
    "@id",
    "name",
    "amenity",
    "education_type",
    "brand",
    "operator",
    "lat",
    "lon",
]

existing_columns = [c for c in final_columns if c in gdf.columns]
df = gdf[existing_columns].copy()

df.rename(columns={"@id": "poi_id"}, inplace=True)

# -----------------------------------
# SAVE CSV
# -----------------------------------
df.to_csv(OUTPUT_CSV, index=False)

print("CSV created successfully")
print("Rows:", len(df))
print("Saved at:", OUTPUT_CSV)
'''



'''
import geopandas as gpd
import pandas as pd

# -----------------------------------
# PATHS
# -----------------------------------
INPUT_GEOJSON = r"B:\Retail Location Intelligence\osm_pune_dessert_competition.geojson"
OUTPUT_CSV = r"B:\Retail Location Intelligence\pune_dessert_competition_pois.csv"

# -----------------------------------
# LOAD GEOJSON
# -----------------------------------
gdf = gpd.read_file(INPUT_GEOJSON)

# -----------------------------------
# FIX GEOMETRY
# Convert polygons/multipolygons → centroid
# -----------------------------------
# Project to metric CRS for correct centroid calculation
gdf = gdf.to_crs(epsg=32643)

gdf["point_geom"] = gdf.geometry
mask = gdf.geometry.type != "Point"
gdf.loc[mask, "point_geom"] = gdf.loc[mask].geometry.centroid

# Convert back to lat/lon
gdf = gdf.set_geometry("point_geom").to_crs(epsg=4326)

# -----------------------------------
# EXTRACT LAT / LON
# -----------------------------------
gdf["lat"] = gdf.geometry.y
gdf["lon"] = gdf.geometry.x

# -----------------------------------
# DEFINE COMPETITION TYPE (OPTIONAL, SIMPLE)
# -----------------------------------
def competition_type(row):
    if row.get("shop") in ["bakery", "pastry", "confectionery", "chocolate", "ice_cream"]:
        return row["shop"]
    if row.get("amenity") == "ice_cream":
        return "ice_cream"
    if isinstance(row.get("cuisine"), str) and "dessert" in row["cuisine"].lower():
        return "dessert_place"
    return "other"

gdf["competition_type"] = gdf.apply(competition_type, axis=1)

# -----------------------------------
# SELECT FINAL COLUMNS
# -----------------------------------
final_columns = [
    "@id",
    "name",
    "shop",
    "amenity",
    "cuisine",
    "brand",
    "competition_type",
    'opening_hours',
    'smoking',
    "lat",
    "lon",
]

existing_columns = [c for c in final_columns if c in gdf.columns]
df = gdf[existing_columns].copy()

df.rename(columns={"@id": "poi_id"}, inplace=True)

# -----------------------------------
# SAVE CSV
# -----------------------------------
df.to_csv(OUTPUT_CSV, index=False)

print("Dessert competition POI CSV created")
print("Rows:", len(df))
print("Saved at:", OUTPUT_CSV)
'''




'''
import geopandas as gpd
import pandas as pd

INPUT_GEOJSON = r"B:\Retail Location Intelligence\osm_geojson_files\osm_pune_food_demand.geojson"
OUTPUT_CSV = r"B:\Retail Location Intelligence\pune_food_demand_pois.csv"

gdf = gpd.read_file(INPUT_GEOJSON)

# fix geometry → single point per POI
gdf = gdf.to_crs(epsg=32643)
gdf["point_geom"] = gdf.geometry
mask = gdf.geometry.type != "Point"
gdf.loc[mask, "point_geom"] = gdf.loc[mask].geometry.centroid
gdf = gdf.set_geometry("point_geom").to_crs(epsg=4326)

gdf["lat"] = gdf.geometry.y
gdf["lon"] = gdf.geometry.x

# food category
def food_type(row):
    if row.get("amenity") == "restaurant":
        return "restaurant"
    if row.get("amenity") == "cafe":
        return "cafe"
    if row.get("amenity") == "fast_food":
        return "fast_food"
    if row.get("amenity") in ["bar", "pub"]:
        return "bar_pub"
    if row.get("amenity") == "food_court":
        return "food_court"
    if row.get("tourism") in ["hotel", "resort", "guest_house"]:
        return "hotel"
    return "other"

gdf["food_type"] = gdf.apply(food_type, axis=1)

# brand food flag
brand_list = [
    "McDonald's", "KFC", "Domino's", "Pizza Hut", "Subway",
    "Burger King", "Starbucks", "Cafe Coffee Day", "Taco Bell"
]

def is_brand_food(x):
    if isinstance(x, str):
        for b in brand_list:
            if b.lower() in x.lower():
                return 1
    return 0

gdf["brand_food_flag"] = gdf["brand"].apply(is_brand_food)

cols = [
    "@id", "name", "amenity", "tourism", "brand",
    "food_type", "brand_food_flag", "lat", "lon"
]
df = gdf[[c for c in cols if c in gdf.columns]].copy()
df.rename(columns={"@id": "poi_id"}, inplace=True)

df.to_csv(OUTPUT_CSV, index=False)
print("POI CSV saved:", OUTPUT_CSV, "rows:", len(df))
'''




'''
import geopandas as gpd
import pandas as pd

INPUT_GEOJSON = r"B:\Retail Location Intelligence\osm_geojson_files\osm_pune_social_entertainment_events.geojson"
OUTPUT_CSV = r"B:\Retail Location Intelligence\pune_social_event_pois.csv"

gdf = gpd.read_file(INPUT_GEOJSON)

# geometry → point
gdf = gdf.to_crs(epsg=32643)
gdf["point_geom"] = gdf.geometry
mask = gdf.geometry.type != "Point"
gdf.loc[mask, "point_geom"] = gdf.loc[mask].geometry.centroid
gdf = gdf.set_geometry("point_geom").to_crs(epsg=4326)

gdf["lat"] = gdf.geometry.y
gdf["lon"] = gdf.geometry.x

# classify type
def social_type(row):
    if row.get("amenity") in ["cinema", "theatre"]:
        return "cinema_theatre"
    if row.get("amenity") in ["bar", "pub", "nightclub"]:
        return "nightlife"
    if row.get("amenity") in [
        "event_venue", "banquet_hall", "community_centre",
        "community_hall", "social_centre", "townhall"
    ]:
        return "event_venue"
    if row.get("shop") == "mall":
        return "big_mall"
    if row.get("leisure") in ["amusement_arcade", "bowling_alley", "escape_game"]:
        return "game_zone"
    return "other"

gdf["social_type"] = gdf.apply(social_type, axis=1)

cols = [
    "@id", "name", "amenity", "shop", "leisure",
    "brand", "social_type", "lat", "lon"
]
df = gdf[[c for c in cols if c in gdf.columns]].copy()
df.rename(columns={"@id": "poi_id"}, inplace=True)

df.to_csv(OUTPUT_CSV, index=False)
print("POI CSV saved:", OUTPUT_CSV, "rows:", len(df))
'''




'''

import geopandas as gpd
import pandas as pd

INPUT_GEOJSON = r"B:\Retail Location Intelligence\osm_geojson_files\osm_pune_transport_access.geojson"
OUTPUT_CSV = r"B:\Retail Location Intelligence\pune_transport_pois.csv"

# -------------------------------
# Load data
# -------------------------------
gdf = gpd.read_file(INPUT_GEOJSON)

# Convert all geometries to a single representative point
gdf = gdf.to_crs(epsg=32643)
gdf["point_geom"] = gdf.geometry
mask = gdf.geometry.type != "Point"
gdf.loc[mask, "point_geom"] = gdf.loc[mask].geometry.centroid
gdf = gdf.set_geometry("point_geom").to_crs(epsg=4326)

# Extract coordinates
gdf["lat"] = gdf.geometry.y
gdf["lon"] = gdf.geometry.x

# -------------------------------
# Transport type classification
# -------------------------------
def transport_type(row):
    # PMPML bus stops
    if row.get("highway") == "bus_stop" or row.get("public_transport") == "platform":
        return "bus_stop"

    # MSRTC / large bus terminals
    if row.get("amenity") == "bus_station":
        return "bus_station"

    # Metro
    if row.get("station") == "subway":
        return "metro_station"

    # Railways
    if row.get("railway") in ["station", "halt"]:
        return "railway_station"

    # Transport hubs / interchanges
    if row.get("public_transport") == "stop_area" or row.get("transport") == "hub":
        return "transport_hub"

    # Airports
    if row.get("aeroway") == "aerodrome":
        return "airport"

    # Taxi stands
    if row.get("amenity") == "taxi":
        return "taxi_stand"

    return "other"

gdf["transport_type"] = gdf.apply(transport_type, axis=1)

# -------------------------------
# Select columns
# -------------------------------
cols = [
    "@id", "name", "highway", "amenity", "railway",
    "station", "public_transport", "transport", "aeroway",
    "transport_type", "lat", "lon"
]

df = gdf[[c for c in cols if c in gdf.columns]].copy()
df.rename(columns={"@id": "poi_id"}, inplace=True)

# -------------------------------
# Save
# -------------------------------
df.to_csv(OUTPUT_CSV, index=False)

print("Transport POI CSV created")
print("Rows:", len(df))
print("Saved at:", OUTPUT_CSV)
print("\nTransport type counts:")
print(df["transport_type"].value_counts())
'''


'''
import geopandas as gpd
import pandas as pd

INPUT_GEOJSON = r"B:\Retail Location Intelligence\osm_geojson_files\osm_pune_healthcare.geojson"
OUTPUT_CSV = r"B:\Retail Location Intelligence\pune_healthcare_pois.csv"

gdf = gpd.read_file(INPUT_GEOJSON)

# geometry → point
gdf = gdf.to_crs(epsg=32643)
gdf["point_geom"] = gdf.geometry
mask = gdf.geometry.type != "Point"
gdf.loc[mask, "point_geom"] = gdf.loc[mask].geometry.centroid
gdf = gdf.set_geometry("point_geom").to_crs(epsg=4326)

gdf["lat"] = gdf.geometry.y
gdf["lon"] = gdf.geometry.x

# healthcare type
def healthcare_type(row):
    if row.get("amenity") == "hospital" or row.get("healthcare") == "hospital" or row.get("building") == "hospital":
        return "hospital"
    if row.get("amenity") in ["clinic", "medical_centre"] or row.get("healthcare") == "clinic":
        return "clinic"
    if row.get("amenity") == "doctors" or row.get("healthcare") == "doctor":
        return "doctor"
    if row.get("amenity") == "dentist" or row.get("healthcare") == "dentist":
        return "dentist"
    if row.get("amenity") == "pharmacy":
        return "pharmacy"
    return "other"

gdf["healthcare_type"] = gdf.apply(healthcare_type, axis=1)

cols = [
    "@id", "name", "amenity", "healthcare", "building",
    "healthcare_type", "lat", "lon"
]
df = gdf[[c for c in cols if c in gdf.columns]].copy()
df.rename(columns={"@id": "poi_id"}, inplace=True)

df.to_csv(OUTPUT_CSV, index=False)
print("Healthcare POI CSV saved:", OUTPUT_CSV, "rows:", len(df))
'''



import geopandas as gpd
import pandas as pd
import os
from pathlib import Path

# Base paths
BASE_DIR = r"B:\Retail Location Intelligence"
GEOJSON_DIR = os.path.join(BASE_DIR, "osm_geojson_files")
OUTPUT_DIR = os.path.join(BASE_DIR, "csv_pois")
Path(OUTPUT_DIR).mkdir(exist_ok=True)

# File mapping with category-specific processing functions
FILES_CONFIG = {
    "osm_pune_all_buildings.geojson": {
        "category": "buildings",
        "type_func": lambda row: "residential" if row.get("building") in ["house", "residential", "apartments"] 
                                 else "commercial" if row.get("building") in ["commercial", "office", "retail"] 
                                 else row.get("building", "other")
    },
    "osm_pune_dessert_competition.geojson": {
        "category": "dessert_competition", 
        "type_func": lambda row: "cake_shop" if "cake" in str(row.get("name", "")).lower() 
                                 else "bakery" if row.get("shop") == "bakery" or row.get("amenity") == "bakery"
                                 else "ice_cream" if row.get("shop") == "ice_cream"
                                 else "other"
    },
    "osm_pune_education_pois.geojson": {
        "category": "education",
        "type_func": lambda row: "university" if row.get("amenity") == "university" 
                                 else "school" if row.get("amenity") == "school"
                                 else "kindergarten" if row.get("amenity") == "kindergarten"
                                 else "other"
    },
    "osm_pune_food_demand.geojson": {
        "category": "food_demand",
        "type_func": lambda row: "restaurant" if row.get("amenity") == "restaurant"
                                 else "cafe" if row.get("amenity") == "cafe"
                                 else "fast_food" if row.get("amenity") == "fast_food"
                                 else "other"
    },
    "osm_pune_healthcare.geojson": {
        "category": "healthcare",
        "type_func": lambda row: "hospital" if row.get("amenity") == "hospital" or row.get("healthcare") == "hospital" 
                                 else "clinic" if row.get("amenity") in ["clinic", "medical_centre"] 
                                 else "doctor" if row.get("amenity") == "doctors" 
                                 else "dentist" if row.get("amenity") == "dentist"
                                 else "pharmacy" if row.get("amenity") == "pharmacy"
                                 else "other"
    },
    "osm_pune_landuse.geojson": {
        "category": "landuse",
        "type_func": lambda row: row.get("landuse", "unknown")
    },
    "osm_pune_roads.geojson": {
        "category": "roads",
        "type_func": lambda row: "highway" if row.get("highway") in ["primary", "secondary", "tertiary"] 
                                 else "local" if row.get("highway") == "residential"
                                 else "other"
    },
    "osm_pune_social_entertainment_events.geojson": {
        "category": "social_entertainment",
        "type_func": lambda row: "cinema" if row.get("amenity") == "cinema"
                                 else "theatre" if row.get("amenity") == "theatre"
                                 else "place_of_worship" if row.get("amenity") == "place_of_worship"
                                 else "park" if row.get("leisure") == "park"
                                 else "other"
    },
    "osm_pune_transport_access.geojson": {
        "category": "transport",
        "type_func": lambda row: "bus_stop" if row.get("highway") == "bus_stop"
                                 else "railway_station" if row.get("railway") == "station"
                                 else "metro" if "metro" in str(row.get("railway", ""))
                                 else "other"
    }
}

def process_geojson(geojson_path, config):
    """Process single GeoJSON file to CSV using category-specific logic"""
    print(f"Processing: {os.path.basename(geojson_path)}")
    
    gdf = gpd.read_file(geojson_path)
    if len(gdf) == 0:
        print(f"  -> Empty file, skipping")
        return
    
    # Reproject to UTM 43N then back to WGS84 points
    gdf = gdf.to_crs(epsg=32643)
    gdf["point_geom"] = gdf.geometry
    mask = gdf.geometry.geom_type != "Point"
    gdf.loc[mask, "point_geom"] = gdf.loc[mask].geometry.centroid
    gdf = gdf.set_geometry("point_geom").to_crs(epsg=4326)
    
    # Extract lat/lon
    gdf["lat"] = gdf.geometry.y
    gdf["lon"] = gdf.geometry.x
    
    # Apply category-specific type classification
    gdf["poi_type"] = gdf.apply(config["type_func"], axis=1)
    
    # Common columns + category specific
    cols = ["@id", "name", "amenity", "highway", "building", "landuse", "poi_type", "lat", "lon"]
    available_cols = [c for c in cols if c in gdf.columns]
    df = gdf[available_cols].copy()
    
    if "@id" in df.columns:
        df.rename(columns={"@id": "poi_id"}, inplace=True)
    else:
        df["poi_id"] = range(len(df))
    
    # Save CSV
    output_csv = os.path.join(OUTPUT_DIR, f"pune_{config['category']}_pois.csv")
    df.to_csv(output_csv, index=False)
    print(f"  -> Saved {len(df)} rows to {output_csv}")
    return len(df)

# Batch process all files
total_rows = 0
for filename, config in FILES_CONFIG.items():
    geojson_path = os.path.join(GEOJSON_DIR, filename)
    if os.path.exists(geojson_path):
        rows = process_geojson(geojson_path, config)
        total_rows += rows if rows else 0
    else:
        print(f"WARNING: {filename} not found!")

print(f"\n=== BATCH CONVERSION COMPLETE ===")
print(f"Output directory: {OUTPUT_DIR}")
print(f"Total POIs processed: {total_rows}")
print(f"CSV files created: pune_*_pois.csv")
