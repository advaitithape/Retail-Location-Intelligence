import geopandas as gpd
import pandas as pd
import numpy as np
from shapely.geometry import Point
from sklearn.neighbors import BallTree
import warnings
warnings.filterwarnings('ignore')

# =============================================================================
# CONFIG - YOUR FILES
# =============================================================================
GRID_BACKBONE = r"B:\Retail Location Intelligence\pune_candidate_grids_v1.csv"  # 15,940 urban grids
EDUCATION_POIS = r"B:\Retail Location Intelligence\csv_pois\pune_education_pois.csv"
OUTPUT_CSV = r"B:\Retail Location Intelligence\grid_features\pune_features_education.csv"

GRID_CRS = 4326  # WGS84 lat/lon
EARTH_RADIUS_KM = 6371.0
GRID_AREA_SQKM = 0.25  # 500m x 500m grid

print("🏫 EDUCATION FEATURE EXTRACTION STARTED")
print(f"📍 Backbone: {GRID_BACKBONE} (15,940 urban grids)")

# =============================================================================
# 1. LOAD YOUR URBAN BACKBONE (15,940 grids only)
# =============================================================================
print("\n📂 1. Loading urban backbone (15k grids)...")
master = pd.read_csv(GRID_BACKBONE)
print(f"   ✅ Loaded {len(master)} candidate grids")

# =============================================================================
# 2. LOAD EDUCATION POIS + CREATE POINTS
# =============================================================================
print("\n📍 2. Loading education POIs...")
edu_df = pd.read_csv(EDUCATION_POIS, low_memory=False)

# Convert to GeoDataFrame (lat/lon → points)
edu_gdf = gpd.GeoDataFrame(
    edu_df, 
    geometry=gpd.points_from_xy(edu_df.lon, edu_df.lat),
    crs=GRID_CRS
)
print(f"   ✅ {len(edu_gdf)} education POIs loaded")

# =============================================================================
# 3. POI CLASSIFICATION (Schools/Colleges/Coaching/Brands)
# =============================================================================
print("\n🏷️ 3. Classifying education POIs...")
def classify_education(row):
    amenity = str(row.get('amenity', '')).lower()
    name = str(row.get('name', '')).lower()

    # Brand coaching (HIGHEST PRIORITY)
    brands = [
        'allen', 'physics wallah', 'pw', 'aakash', 'resonance',
        'fiitjee', 'narayana', 'chaitanya'
    ]
    if any(brand in name for brand in brands):
        return 'brand_coaching'

    # Schools
    if amenity == 'school' or 'international' in str(row.get('school:type', '')).lower():
        return 'school'

    # Colleges / Universities
    if amenity in ['college', 'university']:
        return 'college'

    # Coaching institutes (non-brand)
    if amenity == 'training' or row.get('college:type') == 'coaching':
        return 'coaching'

    return 'other'


edu_gdf['edu_type'] = edu_gdf.apply(classify_education, axis=1)
print("   ✅ Classified: school/college/coaching/brand_coaching/other")

# =============================================================================
# 4. TYPE 1: GRID COUNTS (POIs INSIDE 500m×500m SQUARE)
# =============================================================================
print("\n🔲 4. Grid counts (POIs inside grid square)...")

# Load grid polygons (need geometry for spatial join)
grids = gpd.read_file(
    r"B:\Retail Location Intelligence\osm_geojson_files\pune_500m_grids.geojson"
).to_crs(GRID_CRS)

grids = grids[grids['grid_id'].isin(master['grid_id'])]  # Only urban grids

# SPATIAL JOIN: Which POIs fall INSIDE each grid square?
edu_in_grid = gpd.sjoin(edu_gdf, grids[['grid_id', 'geometry']], predicate='within')

# Count POIs per grid + type
grid_counts = edu_in_grid.groupby(['grid_id', 'edu_type']).size().unstack(fill_value=0)
grid_counts = grid_counts.reset_index().fillna(0)

# Merge to master
master = master.merge(grid_counts, on='grid_id', how='left').fillna(0)

# TOTAL COUNT PER GRID
master['education_total_count_500m'] = master[['school', 'college', 'coaching', 
                                             'brand_coaching']].sum(axis=1)

# DENSITY = count / 0.25 sq.km
master['education_density_sqkm'] = master['education_total_count_500m'] / GRID_AREA_SQKM

print("   ✅ Grid counts + density calculated")

# =============================================================================
# 5. TYPE 2: CIRCLE COUNTS (Distance from GRID CENTROID)
# =============================================================================
print("\n⭕ 5. Circle counts from grid centroid...")
coords = master[['centroid_lat', 'centroid_lon']].values

# BallTree = FAST radius searches from each grid centroid
def count_in_radius(poi_gdf, radius_km):
    """Safely count POIs within radius_km of each grid centroid"""
    if len(poi_gdf) == 0:
        return np.zeros(len(master), dtype=int)

    tree = BallTree(
        np.radians(poi_gdf[['lat', 'lon']].values),
        metric='haversine'
    )
    indices = tree.query_radius(
        np.radians(coords),
        r=radius_km / EARTH_RADIUS_KM
    )
    return np.array([len(ids) for ids in indices])


# Schools 500m circle, Colleges/Coaching 1km, Coaching 2km
master['education_schools_500m'] = count_in_radius(edu_gdf[edu_gdf['edu_type']=='school'], 0.5)
master['education_colleges_1km'] = count_in_radius(edu_gdf[edu_gdf['edu_type']=='college'], 1.0)
master['education_coaching_1km'] = count_in_radius(edu_gdf[edu_gdf['edu_type']=='coaching'], 1.0)
master['education_brand_coaching_1km'] = count_in_radius(edu_gdf[edu_gdf['edu_type']=='brand_coaching'], 1.0)
master['education_coaching_2km'] = count_in_radius(edu_gdf[edu_gdf['edu_type']=='coaching'], 2.0)

print("   ✅ Circle counts complete")

# =============================================================================
# 6. TYPE 3: DISTANCES TO NEAREST (Haversine formula)
# =============================================================================
print("\n📏 6. Distance to nearest POI...")
def nearest_distance(poi_gdf):
    """Safely compute nearest POI distance (km) from each grid centroid"""
    if len(poi_gdf) == 0:
        return np.full(len(master), np.nan)

    tree = BallTree(
        np.radians(poi_gdf[['lat', 'lon']].values),
        metric='haversine'
    )
    dist, _ = tree.query(np.radians(coords), k=1)
    return dist[:, 0] * EARTH_RADIUS_KM


# Distance to nearest college/coaching/brand
master['dist_nearest_college_km'] = nearest_distance(edu_gdf[edu_gdf['edu_type']=='college'])
master['dist_nearest_coaching_km'] = nearest_distance(edu_gdf[edu_gdf['edu_type']=='coaching'])
master['dist_nearest_brand_coaching_km'] = nearest_distance(edu_gdf[edu_gdf['edu_type']=='brand_coaching'])

print("   ✅ Distances calculated")

# =============================================================================
# 7. TYPE 4: DISTANCE-WEIGHTED + INTENSITY SCORE
# =============================================================================
print("\n⚖️ 7. Weighted scores...")
def distance_weighted_count(poi_gdf, max_radius_km=1.0):
    """Safely compute distance-weighted POI influence within radius"""
    if len(poi_gdf) == 0:
        return np.zeros(len(master))

    tree = BallTree(
        np.radians(poi_gdf[['lat', 'lon']].values),
        metric='haversine'
    )

    dist, _ = tree.query_radius(
        np.radians(coords),
        r=max_radius_km / EARTH_RADIUS_KM,
        return_distance=True
    )

    weighted = []
    for d in dist:
        if len(d) == 0:
            weighted.append(0)
        else:
            weighted.append(np.sum(1 / (d * EARTH_RADIUS_KM + 0.1)))

    return weighted


master['education_weighted_1km'] = distance_weighted_count(edu_gdf, 1.0)

# EDUCATION INTENSITY SCORE (your spec)
master['education_intensity_score'] = (
    1 * master['education_schools_500m'] +           # Family demand
    3 * master['education_colleges_1km'] +           # Youth demand  
    4 * master['education_coaching_1km'] +           # High-spending coaching
    5 * master['education_brand_coaching_1km']       # Premium coaching
)

print("   ✅ Intensity score calculated")

# =============================================================================
# 8. SAVE YOUR EDUCATION FEATURES
# =============================================================================
master.fillna(0, inplace=True)
master.to_csv(OUTPUT_CSV, index=False)

print("\n" + "="*60)
print("🎓 EDUCATION FEATURES COMPLETE!")
print(f"📊 Output: {OUTPUT_CSV}")
print(f"📈 Grids: {len(master)}")
print(f"📋 Features: {master.shape[1]}")
print("\n✅ Generated columns:")
feature_cols = [col for col in master.columns if 'education' in col]
for col in feature_cols:
    print(f"   • {col}")
print("\n🚀 Ready for COMPETITION features next!")








import geopandas as gpd
import pandas as pd
import numpy as np
from sklearn.neighbors import BallTree
import warnings
warnings.filterwarnings("ignore")

# =============================================================================
# CONFIG
# =============================================================================
GRID_BACKBONE = r"B:\Retail Location Intelligence\pune_candidate_grids_v1.csv"
COMP_POIS = r"B:\Retail Location Intelligence\csv_pois\pune_dessert_competition_pois.csv"
GRID_GEOJSON = r"B:\Retail Location Intelligence\osm_geojson_files\pune_500m_grids.geojson"
OUTPUT_CSV = r"B:\Retail Location Intelligence\grid_features\pune_features_competition_v1.csv"

GRID_CRS = 4326
EARTH_RADIUS_KM = 6371.0
GRID_AREA_SQKM = 0.25

print("🍰 COMPETITION FEATURE EXTRACTION STARTED")

# =============================================================================
# 1. LOAD BACKBONE
# =============================================================================
master = pd.read_csv(GRID_BACKBONE)
coords = master[['centroid_lat', 'centroid_lon']].values
print(f"✅ Loaded {len(master)} candidate grids")

# =============================================================================
# 2. LOAD COMPETITION POIs
# =============================================================================
comp_df = pd.read_csv(COMP_POIS, low_memory=False)

comp_gdf = gpd.GeoDataFrame(
    comp_df,
    geometry=gpd.points_from_xy(comp_df.lon, comp_df.lat),
    crs=GRID_CRS
)

print(f"✅ Loaded {len(comp_gdf)} competition POIs")

# =============================================================================
# 3. CLASSIFY COMPETITORS
# =============================================================================
def classify_competitor(row):
    name = str(row.get("name", "")).lower()
    shop = str(row.get("shop", "")).lower()
    cuisine = str(row.get("cuisine", "")).lower()

    # Brand competitors (highest priority)
    brands = ["99 bakers", "monginis", "kekiz", "kaka halwai", "ws bakers"]
    if any(b in name for b in brands):
        return "brand"

    # Core dessert shops
    if shop in ["bakery", "pastry", "cake", "confectionery"]:
        return "core"

    # Ice cream / chocolate
    if shop in ["ice_cream", "chocolate"]:
        return "icecream"

    # Other dessert-focused eateries
    if "dessert" in cuisine or "sweets" in cuisine:
        return "other"

    return "other"

comp_gdf["comp_type"] = comp_gdf.apply(classify_competitor, axis=1)

# =============================================================================
# 4. GRID COUNTS (INSIDE 500m × 500m GRID)
# =============================================================================
grids = gpd.read_file(GRID_GEOJSON).to_crs(GRID_CRS)
grids = grids[grids["grid_id"].isin(master["grid_id"])]

comp_in_grid = gpd.sjoin(
    comp_gdf,
    grids[["grid_id", "geometry"]],
    predicate="within"
)

grid_counts = (
    comp_in_grid
    .groupby(["grid_id", "comp_type"])
    .size()
    .unstack(fill_value=0)
    .reset_index()
)

# ensure all columns exist
expected = ["core", "brand", "icecream", "other"]
for c in expected:
    if c not in grid_counts.columns:
        grid_counts[c] = 0

master = master.merge(grid_counts, on="grid_id", how="left").fillna(0)

master["competition_total_count_500m"] = master[expected].sum(axis=1)
master["competition_density_sqkm"] = master["competition_total_count_500m"] / GRID_AREA_SQKM

print("✅ Grid-level competition counts done")

# =============================================================================
# 5. DISTANCE-BASED COUNTS
# =============================================================================
def count_in_radius(poi_df, radius_km):
    if len(poi_df) == 0:
        return np.zeros(len(master), dtype=int)

    tree = BallTree(
        np.radians(poi_df[["lat", "lon"]].values),
        metric="haversine"
    )
    idx = tree.query_radius(
        np.radians(coords),
        r=radius_km / EARTH_RADIUS_KM
    )
    return np.array([len(i) for i in idx])

master["competition_core_500m"] = count_in_radius(
    comp_gdf[comp_gdf["comp_type"] == "core"], 0.5
)
master["competition_icecream_500m"] = count_in_radius(
    comp_gdf[comp_gdf["comp_type"] == "icecream"], 0.5
)
master["competition_brand_1km"] = count_in_radius(
    comp_gdf[comp_gdf["comp_type"] == "brand"], 1.0
)

print("✅ Catchment counts done")

# =============================================================================
# 6. NEAREST DISTANCES
# =============================================================================
def nearest_distance(poi_df):
    if len(poi_df) == 0:
        return np.full(len(master), np.nan)

    tree = BallTree(
        np.radians(poi_df[["lat", "lon"]].values),
        metric="haversine"
    )
    dist, _ = tree.query(np.radians(coords), k=1)
    return dist[:, 0] * EARTH_RADIUS_KM

master["dist_nearest_competitor_km"] = nearest_distance(comp_gdf)
master["dist_nearest_brand_competitor_km"] = nearest_distance(
    comp_gdf[comp_gdf["comp_type"] == "brand"]
)

print("✅ Nearest distances computed")

# =============================================================================
# 7. DISTANCE-WEIGHTED PRESSURE
# =============================================================================
def distance_weighted_count(poi_df, radius_km=1.0):
    if len(poi_df) == 0:
        return np.zeros(len(master))

    tree = BallTree(
        np.radians(poi_df[["lat", "lon"]].values),
        metric="haversine"
    )

    dist, _ = tree.query_radius(
        np.radians(coords),
        r=radius_km / EARTH_RADIUS_KM,
        return_distance=True
    )

    out = []
    for d in dist:
        if len(d) == 0:
            out.append(0)
        else:
            out.append(np.sum(1 / (d * EARTH_RADIUS_KM + 0.1)))
    return out

master["competition_weighted_1km"] = distance_weighted_count(comp_gdf, 1.0)

# =============================================================================
# 8. DERIVED FEATURES
# =============================================================================
master["competition_direct_ratio"] = (
    master["core"] / (master["competition_total_count_500m"] + 1)
)

master["competition_brand_pressure"] = (
    master["competition_brand_1km"] * 2 +
    master["competition_weighted_1km"]
)

# =============================================================================
# 9. SAVE
# =============================================================================
master.fillna(0, inplace=True)
master.to_csv(OUTPUT_CSV, index=False)

print("=" * 60)
print("🍰 COMPETITION FEATURES COMPLETE")
print(f"📄 Output: {OUTPUT_CSV}")
print(f"📊 Grids: {len(master)}")
print("🚀 Ready for next category")







import geopandas as gpd
import pandas as pd
import numpy as np
from sklearn.neighbors import BallTree
import warnings
warnings.filterwarnings("ignore")

# =============================================================================
# CONFIG
# =============================================================================
GRID_BACKBONE = r"B:\Retail Location Intelligence\pune_candidate_grids_v1.csv"
FOOD_POIS = r"B:\Retail Location Intelligence\csv_pois\pune_food_demand_pois.csv"
GRID_GEOJSON = r"B:\Retail Location Intelligence\osm_geojson_files\pune_500m_grids.geojson"
OUTPUT_CSV = r"B:\Retail Location Intelligence\grid_features\pune_features_food_v1.csv"

GRID_CRS = 4326
EARTH_RADIUS_KM = 6371.0
GRID_AREA_SQKM = 0.25

print("🍽️ FOOD & DINING FEATURE EXTRACTION STARTED")

# =============================================================================
# 1. LOAD BACKBONE
# =============================================================================
master = pd.read_csv(GRID_BACKBONE)
coords = master[['centroid_lat', 'centroid_lon']].values
print(f"✅ Loaded {len(master)} candidate grids")

# =============================================================================
# 2. LOAD FOOD POIs
# =============================================================================
food_df = pd.read_csv(FOOD_POIS, low_memory=False)

food_gdf = gpd.GeoDataFrame(
    food_df,
    geometry=gpd.points_from_xy(food_df.lon, food_df.lat),
    crs=GRID_CRS
)

print(f"✅ Loaded {len(food_gdf)} food POIs")

# =============================================================================
# 3. CLASSIFY FOOD POIs
# =============================================================================
def classify_food(row):
    amenity = str(row.get("amenity", "")).lower()
    tourism = str(row.get("tourism", "")).lower()

    if amenity in ["restaurant", "cafe"]:
        return "restaurant_cafe"
    if amenity == "fast_food":
        return "fast_food"
    if tourism in ["hotel", "guest_house", "resort"]:
        return "hotel"
    if amenity in ["bar", "pub"]:
        return "bar_pub"
    if amenity == "food_court":
        return "food_court"

    return "other"

food_gdf["food_type"] = food_gdf.apply(classify_food, axis=1)

# =============================================================================
# 4. GRID COUNTS (INSIDE GRID)
# =============================================================================
grids = gpd.read_file(GRID_GEOJSON).to_crs(GRID_CRS)
grids = grids[grids["grid_id"].isin(master["grid_id"])]

food_in_grid = gpd.sjoin(
    food_gdf,
    grids[["grid_id", "geometry"]],
    predicate="within"
)

grid_counts = (
    food_in_grid
    .groupby(["grid_id", "food_type"])
    .size()
    .unstack(fill_value=0)
    .reset_index()
)

expected = ["restaurant_cafe", "fast_food", "hotel", "bar_pub", "food_court", "other"]
for c in expected:
    if c not in grid_counts.columns:
        grid_counts[c] = 0

master = master.merge(grid_counts, on="grid_id", how="left").fillna(0)

master["food_total_count_500m"] = master[expected].sum(axis=1)
master["food_density_sqkm"] = master["food_total_count_500m"] / GRID_AREA_SQKM

print("✅ Grid-level food counts done")

# =============================================================================
# 5. CATCHMENT COUNTS
# =============================================================================
def count_in_radius(poi_df, radius_km):
    if len(poi_df) == 0:
        return np.zeros(len(master), dtype=int)

    tree = BallTree(
        np.radians(poi_df[["lat", "lon"]].values),
        metric="haversine"
    )
    idx = tree.query_radius(
        np.radians(coords),
        r=radius_km / EARTH_RADIUS_KM
    )
    return np.array([len(i) for i in idx])

master["food_restaurant_cafe_500m"] = count_in_radius(
    food_gdf[food_gdf["food_type"] == "restaurant_cafe"], 0.5
)
master["food_fast_food_500m"] = count_in_radius(
    food_gdf[food_gdf["food_type"] == "fast_food"], 0.5
)
master["food_hotel_1km"] = count_in_radius(
    food_gdf[food_gdf["food_type"] == "hotel"], 1.0
)
master["food_bar_pub_1km"] = count_in_radius(
    food_gdf[food_gdf["food_type"] == "bar_pub"], 1.0
)
master["food_hotel_event_2km"] = count_in_radius(
    food_gdf[food_gdf["food_type"].isin(["hotel"])], 2.0
)

print("✅ Catchment counts done")

# =============================================================================
# 6. NEAREST DISTANCES
# =============================================================================
def nearest_distance(poi_df):
    if len(poi_df) == 0:
        return np.full(len(master), np.nan)

    tree = BallTree(
        np.radians(poi_df[["lat", "lon"]].values),
        metric="haversine"
    )
    dist, _ = tree.query(np.radians(coords), k=1)
    return dist[:, 0] * EARTH_RADIUS_KM

master["dist_nearest_restaurant_cafe_km"] = nearest_distance(
    food_gdf[food_gdf["food_type"] == "restaurant_cafe"]
)
master["dist_nearest_fast_food_km"] = nearest_distance(
    food_gdf[food_gdf["food_type"] == "fast_food"]
)
master["dist_nearest_hotel_km"] = nearest_distance(
    food_gdf[food_gdf["food_type"] == "hotel"]
)

print("✅ Nearest distances done")

# =============================================================================
# 7. DISTANCE-WEIGHTED FOOD INFLUENCE
# =============================================================================
def distance_weighted_count(poi_df, radius_km=1.0):
    if len(poi_df) == 0:
        return np.zeros(len(master))

    tree = BallTree(
        np.radians(poi_df[["lat", "lon"]].values),
        metric="haversine"
    )

    dist, _ = tree.query_radius(
        np.radians(coords),
        r=radius_km / EARTH_RADIUS_KM,
        return_distance=True
    )

    out = []
    for d in dist:
        if len(d) == 0:
            out.append(0)
        else:
            out.append(np.sum(1 / (d * EARTH_RADIUS_KM + 0.1)))
    return out

master["food_weighted_1km"] = distance_weighted_count(food_gdf, 1.0)

# =============================================================================
# 8. SAVE
# =============================================================================
master.fillna(0, inplace=True)
master.to_csv(OUTPUT_CSV, index=False)

print("=" * 60)
print("🍽️ FOOD FEATURES COMPLETE")
print(f"📄 Output: {OUTPUT_CSV}")
print(f"📊 Grids: {len(master)}")
print("🚀 Ready for next category")
'''




'''
import geopandas as gpd
import pandas as pd
import numpy as np
from sklearn.neighbors import BallTree
import warnings
warnings.filterwarnings("ignore")

# =============================================================================
# CONFIG
# =============================================================================
GRID_BACKBONE = r"B:\Retail Location Intelligence\pune_candidate_grids_v1.csv"
SOCIAL_POIS = r"B:\Retail Location Intelligence\csv_pois\pune_social_entertainment_pois.csv"
GRID_GEOJSON = r"B:\Retail Location Intelligence\osm_geojson_files\pune_500m_grids.geojson"
OUTPUT_CSV = r"B:\Retail Location Intelligence\grid_features\pune_features_social_v1.csv"

GRID_CRS = 4326
EARTH_RADIUS_KM = 6371.0
GRID_AREA_SQKM = 0.25

print("🎉 SOCIAL & ENTERTAINMENT FEATURE EXTRACTION STARTED")

# =============================================================================
# 1. LOAD BACKBONE
# =============================================================================
master = pd.read_csv(GRID_BACKBONE)
coords = master[['centroid_lat', 'centroid_lon']].values
print(f"✅ Loaded {len(master)} candidate grids")

# =============================================================================
# 2. LOAD SOCIAL POIs
# =============================================================================
soc_df = pd.read_csv(SOCIAL_POIS, low_memory=False)

soc_gdf = gpd.GeoDataFrame(
    soc_df,
    geometry=gpd.points_from_xy(soc_df.lon, soc_df.lat),
    crs=GRID_CRS
)

print(f"✅ Loaded {len(soc_gdf)} social POIs")

# =============================================================================
# 3. CLASSIFY SOCIAL / ENTERTAINMENT POIs
# =============================================================================
def classify_social(row):
    amenity = str(row.get("amenity", "")).lower()
    shop = str(row.get("shop", "")).lower()
    building = str(row.get("building", "")).lower()
    leisure = str(row.get("leisure", "")).lower()
    name = str(row.get("name", "")).lower()

    # Malls (highest pull)
    mall_names = [
        "phoenix", "seasons", "amanora", "pavilion",
        "westend", "sgs", "kumar pacific", "central", "nexus"
    ]
    if (shop == "mall" or building == "mall") and any(m in name for m in mall_names):
        return "mall"

    # Event venues (planned occasions)
    if amenity in [
        "event_venue", "banquet_hall", "community_centre",
        "community_hall", "social_centre", "townhall"
    ]:
        return "event_venue"

    # Entertainment venues
    if amenity in [
        "cinema", "theatre", "nightclub", "arts_centre",
        "concert_hall", "music_venue", "exhibition_centre"
    ]:
        return "entertainment_venue"

    # Bars / pubs
    if amenity in ["bar", "pub"]:
        return "bar_pub"

    # Gaming zones
    if leisure in ["amusement_arcade", "bowling_alley", "escape_game"]:
        return "gaming_zone"

    return "other_social"

soc_gdf["social_type"] = soc_gdf.apply(classify_social, axis=1)

# =============================================================================
# 4. GRID COUNTS (INSIDE GRID)
# =============================================================================
grids = gpd.read_file(GRID_GEOJSON).to_crs(GRID_CRS)
grids = grids[grids["grid_id"].isin(master["grid_id"])]

soc_in_grid = gpd.sjoin(
    soc_gdf,
    grids[["grid_id", "geometry"]],
    predicate="within"
)

grid_counts = (
    soc_in_grid
    .groupby(["grid_id", "social_type"])
    .size()
    .unstack(fill_value=0)
    .reset_index()
)

expected = [
    "event_venue", "entertainment_venue", "bar_pub",
    "mall", "gaming_zone", "other_social"
]
for c in expected:
    if c not in grid_counts.columns:
        grid_counts[c] = 0

master = master.merge(grid_counts, on="grid_id", how="left").fillna(0)

master["social_total_count_500m"] = master[expected].sum(axis=1)
master["social_density_sqkm"] = master["social_total_count_500m"] / GRID_AREA_SQKM

print("✅ Grid-level social counts done")

# =============================================================================
# 5. CATCHMENT COUNTS
# =============================================================================
def count_in_radius(poi_df, radius_km):
    if len(poi_df) == 0:
        return np.zeros(len(master), dtype=int)

    tree = BallTree(
        np.radians(poi_df[['lat', 'lon']].values),
        metric="haversine"
    )
    idx = tree.query_radius(
        np.radians(coords),
        r=radius_km / EARTH_RADIUS_KM
    )
    return np.array([len(i) for i in idx])

master["social_event_1km"] = count_in_radius(
    soc_gdf[soc_gdf["social_type"] == "event_venue"], 1.0
)
master["social_entertainment_1km"] = count_in_radius(
    soc_gdf[soc_gdf["social_type"] == "entertainment_venue"], 1.0
)
master["social_entertainment_2km"] = count_in_radius(
    soc_gdf[soc_gdf["social_type"] == "entertainment_venue"], 2.0
)
master["social_bar_pub_500m"] = count_in_radius(
    soc_gdf[soc_gdf["social_type"] == "bar_pub"], 0.5
)
master["social_mall_2km"] = count_in_radius(
    soc_gdf[soc_gdf["social_type"] == "mall"], 2.0
)

print("✅ Catchment counts done")

# =============================================================================
# 6. NEAREST DISTANCES
# =============================================================================
def nearest_distance(poi_df):
    if len(poi_df) == 0:
        return np.full(len(master), np.nan)

    tree = BallTree(
        np.radians(poi_df[['lat', 'lon']].values),
        metric="haversine"
    )
    dist, _ = tree.query(np.radians(coords), k=1)
    return dist[:, 0] * EARTH_RADIUS_KM

master["dist_nearest_entertainment_km"] = nearest_distance(
    soc_gdf[soc_gdf["social_type"] == "entertainment_venue"]
)
master["dist_nearest_event_km"] = nearest_distance(
    soc_gdf[soc_gdf["social_type"] == "event_venue"]
)
master["dist_nearest_mall_km"] = nearest_distance(
    soc_gdf[soc_gdf["social_type"] == "mall"]
)
master["dist_nearest_bar_pub_km"] = nearest_distance(
    soc_gdf[soc_gdf["social_type"] == "bar_pub"]
)

print("✅ Nearest distances done")

# =============================================================================
# 7. DISTANCE-WEIGHTED EVENT INFLUENCE
# =============================================================================
def distance_weighted_count(poi_df, radius_km=2.0):
    if len(poi_df) == 0:
        return np.zeros(len(master))

    tree = BallTree(
        np.radians(poi_df[['lat', 'lon']].values),
        metric="haversine"
    )

    dist, _ = tree.query_radius(
        np.radians(coords),
        r=radius_km / EARTH_RADIUS_KM,
        return_distance=True
    )

    out = []
    for d in dist:
        if len(d) == 0:
            out.append(0)
        else:
            out.append(np.sum(1 / (d * EARTH_RADIUS_KM + 0.1)))
    return out

master["social_event_weighted_2km"] = distance_weighted_count(
    soc_gdf[soc_gdf["social_type"] == "event_venue"], 2.0
)

# =============================================================================
# 8. DERIVED INDICES
# =============================================================================
master["occasion_demand_index"] = (
    3 * master["social_event_1km"] +
    4 * master["social_mall_2km"]
)

master["evening_night_activity_index"] = (
    2 * master["social_entertainment_1km"] +
    2 * master["social_bar_pub_500m"] +
    1 * master["social_entertainment_2km"]
)

# =============================================================================
# 9. SAVE
# =============================================================================
master.fillna(0, inplace=True)
master.to_csv(OUTPUT_CSV, index=False)

print("=" * 60)
print("🎉 SOCIAL & ENTERTAINMENT FEATURES COMPLETE")
print(f"📄 Output: {OUTPUT_CSV}")
print(f"📊 Grids: {len(master)}")
print("🚀 Ready for next category")
'''



'''
import geopandas as gpd
import pandas as pd
import numpy as np
from sklearn.neighbors import BallTree
import warnings
warnings.filterwarnings("ignore")

# =============================================================================
# CONFIG
# =============================================================================
GRID_BACKBONE = r"B:\Retail Location Intelligence\pune_candidate_grids_v1.csv"
HEALTHCARE_POIS = r"B:\Retail Location Intelligence\csv_pois\pune_healthcare_pois.csv"
GRID_GEOJSON = r"B:\Retail Location Intelligence\osm_geojson_files\pune_500m_grids.geojson"
OUTPUT_CSV = r"B:\Retail Location Intelligence\grid_features\pune_features_healthcare_v1.csv"

GRID_CRS = 4326
EARTH_RADIUS_KM = 6371.0
GRID_AREA_SQKM = 0.25

print("🏥 HEALTHCARE FEATURE EXTRACTION STARTED")

# =============================================================================
# 1. LOAD BACKBONE
# =============================================================================
master = pd.read_csv(GRID_BACKBONE)
coords = master[['centroid_lat', 'centroid_lon']].values
print(f"✅ Loaded {len(master)} candidate grids")

# =============================================================================
# 2. LOAD HEALTHCARE POIs
# =============================================================================
hc_df = pd.read_csv(HEALTHCARE_POIS, low_memory=False)

hc_gdf = gpd.GeoDataFrame(
    hc_df,
    geometry=gpd.points_from_xy(hc_df.lon, hc_df.lat),
    crs=GRID_CRS
)

print(f"✅ Loaded {len(hc_gdf)} healthcare POIs")

# =============================================================================
# 3. CLASSIFY HEALTHCARE POIs
# =============================================================================
def classify_healthcare(row):
    amenity = str(row.get("amenity", "")).lower()
    healthcare = str(row.get("healthcare", "")).lower()
    building = str(row.get("building", "")).lower()

    # Hospitals (highest impact)
    if amenity == "hospital" or healthcare == "hospital" or building == "hospital":
        return "hospital"

    # Clinics / doctors
    if amenity in ["clinic", "medical_centre", "doctors"] or healthcare in ["clinic", "doctor"]:
        return "clinic_doctor"

    # Pharmacies
    if amenity == "pharmacy":
        return "pharmacy"

    return "other_healthcare"

hc_gdf["healthcare_type"] = hc_gdf.apply(classify_healthcare, axis=1)

# =============================================================================
# 4. GRID COUNTS (INSIDE GRID)
# =============================================================================
grids = gpd.read_file(GRID_GEOJSON).to_crs(GRID_CRS)
grids = grids[grids["grid_id"].isin(master["grid_id"])]

hc_in_grid = gpd.sjoin(
    hc_gdf,
    grids[["grid_id", "geometry"]],
    predicate="within"
)

grid_counts = (
    hc_in_grid
    .groupby(["grid_id", "healthcare_type"])
    .size()
    .unstack(fill_value=0)
    .reset_index()
)

expected = ["hospital", "clinic_doctor", "pharmacy", "other_healthcare"]
for c in expected:
    if c not in grid_counts.columns:
        grid_counts[c] = 0

master = master.merge(grid_counts, on="grid_id", how="left").fillna(0)

master["healthcare_total_count_500m"] = master[expected].sum(axis=1)
master["healthcare_density_sqkm"] = master["healthcare_total_count_500m"] / GRID_AREA_SQKM

print("✅ Grid-level healthcare counts done")

# =============================================================================
# 5. CATCHMENT COUNTS
# =============================================================================
def count_in_radius(poi_df, radius_km):
    if len(poi_df) == 0:
        return np.zeros(len(master), dtype=int)

    tree = BallTree(
        np.radians(poi_df[['lat', 'lon']].values),
        metric="haversine"
    )
    idx = tree.query_radius(
        np.radians(coords),
        r=radius_km / EARTH_RADIUS_KM
    )
    return np.array([len(i) for i in idx])

master["healthcare_hospital_1km"] = count_in_radius(
    hc_gdf[hc_gdf["healthcare_type"] == "hospital"], 1.0
)
master["healthcare_hospital_2km"] = count_in_radius(
    hc_gdf[hc_gdf["healthcare_type"] == "hospital"], 2.0
)
master["healthcare_clinic_doctor_500m"] = count_in_radius(
    hc_gdf[hc_gdf["healthcare_type"] == "clinic_doctor"], 0.5
)

print("✅ Catchment counts done")

# =============================================================================
# 6. NEAREST DISTANCES
# =============================================================================
def nearest_distance(poi_df):
    if len(poi_df) == 0:
        return np.full(len(master), np.nan)

    tree = BallTree(
        np.radians(poi_df[['lat', 'lon']].values),
        metric="haversine"
    )
    dist, _ = tree.query(np.radians(coords), k=1)
    return dist[:, 0] * EARTH_RADIUS_KM

master["dist_nearest_hospital_km"] = nearest_distance(
    hc_gdf[hc_gdf["healthcare_type"] == "hospital"]
)

print("✅ Nearest distances done")

# =============================================================================
# 7. DISTANCE-WEIGHTED HEALTHCARE INFLUENCE
# =============================================================================
def distance_weighted_count(poi_df, radius_km=1.0):
    if len(poi_df) == 0:
        return np.zeros(len(master))

    tree = BallTree(
        np.radians(poi_df[['lat', 'lon']].values),
        metric="haversine"
    )

    dist, _ = tree.query_radius(
        np.radians(coords),
        r=radius_km / EARTH_RADIUS_KM,
        return_distance=True
    )

    out = []
    for d in dist:
        if len(d) == 0:
            out.append(0)
        else:
            out.append(np.sum(1 / (d * EARTH_RADIUS_KM + 0.1)))
    return out

master["healthcare_weighted_1km"] = distance_weighted_count(hc_gdf, 1.0)

# =============================================================================
# 8. DERIVED FEATURE
# =============================================================================
master["daily_visit_activity_index"] = (
    master["clinic_doctor"] +
    master["pharmacy"]
)

# =============================================================================
# 9. SAVE
# =============================================================================
master.fillna(0, inplace=True)
master.to_csv(OUTPUT_CSV, index=False)

print("=" * 60)
print("🏥 HEALTHCARE FEATURES COMPLETE")
print(f"📄 Output: {OUTPUT_CSV}")
print(f"📊 Grids: {len(master)}")
print("🚀 Ready for next category")
'''






'''
import geopandas as gpd
import pandas as pd
import numpy as np
from sklearn.neighbors import BallTree
from sklearn.cluster import DBSCAN
import warnings
warnings.filterwarnings("ignore")

# =============================================================================
# CONFIG
# =============================================================================
GRID_BACKBONE = r"B:\Retail Location Intelligence\pune_candidate_grids_v1.csv"
TRANSPORT_POIS = r"B:\Retail Location Intelligence\csv_pois\pune_transport_pois.csv"
GRID_GEOJSON = r"B:\Retail Location Intelligence\osm_geojson_files\pune_500m_grids.geojson"
OUTPUT_CSV = r"B:\Retail Location Intelligence\grid_features\pune_features_transport_v1.csv"

GRID_CRS = 4326
EARTH_RADIUS_KM = 6371.0
GRID_AREA_SQKM = 0.25
BUS_CLUSTER_METERS = 75  # clustering radius

print("🚉 TRANSPORT FEATURE EXTRACTION STARTED")

# =============================================================================
# 1. LOAD BACKBONE
# =============================================================================
master = pd.read_csv(GRID_BACKBONE)
coords = master[['centroid_lat', 'centroid_lon']].values
print(f"✅ Loaded {len(master)} candidate grids")

# =============================================================================
# 2. LOAD TRANSPORT POIs
# =============================================================================
tr_df = pd.read_csv(TRANSPORT_POIS, low_memory=False)

tr_gdf = gpd.GeoDataFrame(
    tr_df,
    geometry=gpd.points_from_xy(tr_df.lon, tr_df.lat),
    crs=GRID_CRS
)

print(f"✅ Loaded {len(tr_gdf)} transport POIs")

# =============================================================================
# 3. CLASSIFY TRANSPORT POIs
# =============================================================================
def classify_transport(row):
    amenity = str(row.get("amenity", "")).lower()
    highway = str(row.get("highway", "")).lower()
    railway = str(row.get("railway", "")).lower()
    station = str(row.get("station", "")).lower()
    public_transport = str(row.get("public_transport", "")).lower()
    transport = str(row.get("transport", "")).lower()
    aeroway = str(row.get("aeroway", "")).lower()
    parking = str(row.get("parking", "")).lower()

    if highway == "bus_stop" or amenity == "bus_station":
        return "bus_stop"

    if station == "subway":
        return "metro"

    if railway in ["station", "halt"]:
        return "railway"

    if public_transport in ["station", "stop_area"] or transport == "hub":
        return "major_hub"

    if amenity == "parking" and parking == "park_and_ride":
        return "parking"

    if amenity == "taxi":
        return "taxi"

    if aeroway in ["aerodrome", "terminal"]:
        return "airport"

    return "other_transport"

tr_gdf["transport_type"] = tr_gdf.apply(classify_transport, axis=1)

# =============================================================================
# 4. BUS STOP CLUSTERING (OPTION A)
# =============================================================================
bus_stops = tr_gdf[tr_gdf["transport_type"] == "bus_stop"].copy()

if len(bus_stops) > 0:
    radians = np.radians(bus_stops[['lat', 'lon']].values)
    clustering = DBSCAN(
        eps=BUS_CLUSTER_METERS / 1000 / EARTH_RADIUS_KM,
        min_samples=1,
        metric="haversine"
    ).fit(radians)

    bus_stops["cluster_id"] = clustering.labels_

    # Create cluster centroids
    bus_clusters = (
        bus_stops
        .groupby("cluster_id")[["lat", "lon"]]
        .mean()
        .reset_index()
    )

    bus_cluster_gdf = gpd.GeoDataFrame(
        bus_clusters,
        geometry=gpd.points_from_xy(bus_clusters.lon, bus_clusters.lat),
        crs=GRID_CRS
    )
else:
    bus_cluster_gdf = gpd.GeoDataFrame(columns=["lat", "lon", "geometry"], crs=GRID_CRS)

print(f"🚌 Bus stops clustered into {len(bus_cluster_gdf)} functional stops")

# =============================================================================
# 5. GRID COUNTS (INSIDE GRID)
# =============================================================================
grids = gpd.read_file(GRID_GEOJSON).to_crs(GRID_CRS)
grids = grids[grids["grid_id"].isin(master["grid_id"])]

# Combine clustered bus stops with other transport POIs
non_bus = tr_gdf[tr_gdf["transport_type"] != "bus_stop"]
bus_cluster_gdf["transport_type"] = "bus_cluster"

transport_all = pd.concat([non_bus, bus_cluster_gdf], ignore_index=True)

tr_in_grid = gpd.sjoin(
    transport_all,
    grids[["grid_id", "geometry"]],
    predicate="within"
)

grid_counts = (
    tr_in_grid
    .groupby(["grid_id", "transport_type"])
    .size()
    .unstack(fill_value=0)
    .reset_index()
)

expected = [
    "bus_cluster", "metro", "railway", "major_hub",
    "parking", "taxi", "airport", "other_transport"
]
for c in expected:
    if c not in grid_counts.columns:
        grid_counts[c] = 0

master = master.merge(grid_counts, on="grid_id", how="left").fillna(0)

master["transport_total_count_500m"] = master[expected].sum(axis=1)
master["transport_density_sqkm"] = master["transport_total_count_500m"] / GRID_AREA_SQKM

print("✅ Grid-level transport counts done")

# =============================================================================
# 6. CATCHMENT COUNTS
# =============================================================================
def count_in_radius(poi_gdf, radius_km):
    if len(poi_gdf) == 0:
        return np.zeros(len(master), dtype=int)

    tree = BallTree(
        np.radians(poi_gdf[['lat', 'lon']].values),
        metric="haversine"
    )
    idx = tree.query_radius(
        np.radians(coords),
        r=radius_km / EARTH_RADIUS_KM
    )
    return np.array([len(i) for i in idx])

master["bus_cluster_500m"] = count_in_radius(bus_cluster_gdf, 0.5)
master["metro_1km"] = count_in_radius(
    tr_gdf[tr_gdf["transport_type"] == "metro"], 1.0
)
master["railway_1km"] = count_in_radius(
    tr_gdf[tr_gdf["transport_type"] == "railway"], 1.0
)
master["parking_500m"] = count_in_radius(
    tr_gdf[tr_gdf["transport_type"] == "parking"], 0.5
)
master["major_hub_1km"] = count_in_radius(
    tr_gdf[tr_gdf["transport_type"] == "major_hub"], 1.0
)

# =============================================================================
# 7. NEAREST DISTANCES
# =============================================================================
def nearest_distance(poi_gdf):
    if len(poi_gdf) == 0:
        return np.full(len(master), np.nan)

    tree = BallTree(
        np.radians(poi_gdf[['lat', 'lon']].values),
        metric="haversine"
    )
    dist, _ = tree.query(np.radians(coords), k=1)
    return dist[:, 0] * EARTH_RADIUS_KM

master["dist_nearest_metro_km"] = nearest_distance(
    tr_gdf[tr_gdf["transport_type"] == "metro"]
)
master["dist_nearest_parking_km"] = nearest_distance(
    tr_gdf[tr_gdf["transport_type"] == "parking"]
)
master["dist_nearest_bus_cluster_km"] = nearest_distance(bus_cluster_gdf)

# =============================================================================
# 8. BINARY FLAGS
# =============================================================================
master["metro_within_1km"] = (master["metro_1km"] > 0).astype(int)
master["major_hub_within_2km"] = (
    count_in_radius(tr_gdf[tr_gdf["transport_type"] == "major_hub"], 2.0) > 0
).astype(int)

# =============================================================================
# 9. DISTANCE-WEIGHTED PARKING ACCESS
# =============================================================================
def distance_weighted_count(poi_gdf, radius_km=1.0):
    if len(poi_gdf) == 0:
        return np.zeros(len(master))

    tree = BallTree(
        np.radians(poi_gdf[['lat', 'lon']].values),
        metric="haversine"
    )

    dist, _ = tree.query_radius(
        np.radians(coords),
        r=radius_km / EARTH_RADIUS_KM,
        return_distance=True
    )

    return [
        np.sum(1 / (d * EARTH_RADIUS_KM + 0.1)) if len(d) else 0
        for d in dist
    ]

master["parking_weighted_1km"] = distance_weighted_count(
    tr_gdf[tr_gdf["transport_type"] == "parking"], 1.0
)

# =============================================================================
# 10. DERIVED INDICES
# =============================================================================
master["high_capacity_transit_index"] = (
    master["metro_1km"] +
    master["railway_1km"] +
    master["major_hub_1km"]
)

master["pickup_convenience_score"] = (
    master["parking_500m"] +
    (1 / (master["dist_nearest_parking_km"] + 0.1)) +
    master["bus_cluster_500m"]
)

# =============================================================================
# 11. SAVE
# =============================================================================
master.fillna(0, inplace=True)
master.to_csv(OUTPUT_CSV, index=False)

print("=" * 60)
print("🚉 TRANSPORT FEATURES COMPLETE")
print(f"📄 Output: {OUTPUT_CSV}")
print(f"📊 Grids: {len(master)}")
print("✅ Bus-stop clustering applied correctly")
'''








'''
import geopandas as gpd
import pandas as pd
import numpy as np
from sklearn.neighbors import BallTree
import warnings
warnings.filterwarnings("ignore")

# =============================================================================
# CONFIG
# =============================================================================
GRID_BACKBONE = r"B:\Retail Location Intelligence\pune_candidate_grids_v1.csv"
BUILDING_POIS = r"B:\Retail Location Intelligence\csv_pois\pune_buildings_pois.csv"
GRID_GEOJSON = r"B:\Retail Location Intelligence\osm_geojson_files\pune_500m_grids.geojson"
OUTPUT_CSV = r"B:\Retail Location Intelligence\grid_features\pune_features_buildings_v1.csv"

GRID_CRS = 4326
EARTH_RADIUS_KM = 6371.0
GRID_AREA_SQKM = 0.25

print("🏢 BUILDING INFRASTRUCTURE FEATURE EXTRACTION STARTED")

# =============================================================================
# 1. LOAD BACKBONE
# =============================================================================
master = pd.read_csv(GRID_BACKBONE)
coords = master[['centroid_lat', 'centroid_lon']].values
print(f"✅ Loaded {len(master)} candidate grids")

# =============================================================================
# 2. LOAD BUILDING POIs
# =============================================================================
bld_df = pd.read_csv(BUILDING_POIS, low_memory=False)

bld_gdf = gpd.GeoDataFrame(
    bld_df,
    geometry=gpd.points_from_xy(bld_df.lon, bld_df.lat),
    crs=GRID_CRS
)

print(f"✅ Loaded {len(bld_gdf)} building POIs")

# =============================================================================
# 3. CLASSIFY BUILDINGS
# =============================================================================
def classify_building(row):
    building = str(row.get("building", "")).lower()
    landuse = str(row.get("landuse", "")).lower()
    name = str(row.get("name", "")).lower()

    # IT parks / corporate campuses
    if any(k in name for k in ["it park", "tech park", "software", "infotech", "sez"]):
        return "it_park"

    # Offices
    if building in ["office"] or landuse == "commercial":
        return "office"

    # Commercial
    if building in ["commercial", "retail"]:
        return "commercial"

    # Residential
    if building in ["house", "residential", "apartments", "bungalow"]:
        return "residential"

    # Mixed-use
    if building in ["mixed_use"]:
        return "mixed_use"

    return "other_building"

bld_gdf["building_type"] = bld_gdf.apply(classify_building, axis=1)

# =============================================================================
# 4. GRID COUNTS (INSIDE GRID)
# =============================================================================
grids = gpd.read_file(GRID_GEOJSON).to_crs(GRID_CRS)
grids = grids[grids["grid_id"].isin(master["grid_id"])]

bld_in_grid = gpd.sjoin(
    bld_gdf,
    grids[["grid_id", "geometry"]],
    predicate="within"
)

grid_counts = (
    bld_in_grid
    .groupby(["grid_id", "building_type"])
    .size()
    .unstack(fill_value=0)
    .reset_index()
)

expected = [
    "residential", "commercial", "mixed_use",
    "office", "it_park", "other_building"
]
for c in expected:
    if c not in grid_counts.columns:
        grid_counts[c] = 0

master = master.merge(grid_counts, on="grid_id", how="left").fillna(0)

master["building_total_count_500m"] = master[expected].sum(axis=1)
master["building_density_sqkm"] = master["building_total_count_500m"] / GRID_AREA_SQKM

print("✅ Grid-level building counts done")

# =============================================================================
# 5. NEAREST DISTANCES
# =============================================================================
def nearest_distance(poi_gdf):
    if len(poi_gdf) == 0:
        return np.full(len(master), np.nan)

    tree = BallTree(
        np.radians(poi_gdf[['lat', 'lon']].values),
        metric="haversine"
    )
    dist, _ = tree.query(np.radians(coords), k=1)
    return dist[:, 0] * EARTH_RADIUS_KM

master["dist_nearest_it_park_km"] = nearest_distance(
    bld_gdf[bld_gdf["building_type"] == "it_park"]
)
master["dist_nearest_office_km"] = nearest_distance(
    bld_gdf[bld_gdf["building_type"] == "office"]
)

print("✅ Nearest distances done")

# =============================================================================
# 6. DISTANCE-WEIGHTED BUILDING INTENSITY
# =============================================================================
def distance_weighted_count(poi_gdf, radius_km=1.0):
    if len(poi_gdf) == 0:
        return np.zeros(len(master))

    tree = BallTree(
        np.radians(poi_gdf[['lat', 'lon']].values),
        metric="haversine"
    )

    dist, _ = tree.query_radius(
        np.radians(coords),
        r=radius_km / EARTH_RADIUS_KM,
        return_distance=True
    )

    return [
        np.sum(1 / (d * EARTH_RADIUS_KM + 0.1)) if len(d) else 0
        for d in dist
    ]

master["building_weighted_1km"] = distance_weighted_count(bld_gdf, 1.0)

# =============================================================================
# 7. SAVE
# =============================================================================
master.fillna(0, inplace=True)
master.to_csv(OUTPUT_CSV, index=False)

print("=" * 60)
print("🏢 BUILDING FEATURES COMPLETE")
print(f"📄 Output: {OUTPUT_CSV}")
print(f"📊 Grids: {len(master)}")
print("🚀 All catchment-strength features ready")
'''




'''
import geopandas as gpd
import pandas as pd
import numpy as np
from shapely.geometry import Point
from sklearn.neighbors import BallTree
import warnings
warnings.filterwarnings("ignore")

# =============================================================================
# CONFIG
# =============================================================================
GRID_BACKBONE = r"B:\Retail Location Intelligence\pune_candidate_grids_v1.csv"
GRID_GEOJSON = r"B:\Retail Location Intelligence\osm_geojson_files\pune_500m_grids.geojson"
LANDUSE_GEOJSON = r"B:\Retail Location Intelligence\osm_geojson_files\osm_pune_landuse.geojson"
OUTPUT_CSV = r"B:\Retail Location Intelligence\grid_features\pune_features_landuse_v1.csv"

GRID_CRS = 4326
PROJECTED_CRS = 32643   # UTM zone for Pune (meters)
EARTH_RADIUS_KM = 6371.0

print("🏙️ LAND USE FEATURE EXTRACTION STARTED")

# =============================================================================
# 1. LOAD BACKBONE GRIDS
# =============================================================================
master = pd.read_csv(GRID_BACKBONE)

grids = gpd.read_file(GRID_GEOJSON)
grids = grids[grids["grid_id"].isin(master["grid_id"])]
grids = grids.to_crs(PROJECTED_CRS)

print(f"✅ Loaded {len(grids)} candidate grids")

# =============================================================================
# 2. LOAD LAND USE POLYGONS (FIXED)
# =============================================================================
lu = gpd.read_file(LANDUSE_GEOJSON).to_crs(PROJECTED_CRS)

# Keep only polygonal geometries
lu = lu[lu.geometry.type.isin(["Polygon", "MultiPolygon"])]

# Explode MultiPolygons into Polygons
lu = lu.explode(ignore_index=True)

# Drop invalid geometries (safety)
lu = lu[lu.is_valid]

print(f"✅ Loaded {len(lu)} polygonal land-use geometries")


# =============================================================================
# 3. CLASSIFY LAND USE TYPES
# =============================================================================
def classify_landuse(row):
    landuse = str(row.get("landuse", "")).lower()
    boundary = str(row.get("boundary", "")).lower()

    if landuse == "residential":
        return "residential"

    if landuse in ["commercial", "retail"]:
        return "commercial"

    if landuse in ["mixed_use", "institutional"]:
        return "mixed_use"

    if landuse == "industrial" or boundary == "industrial":
        return "industrial"

    if landuse in ["forest", "grass", "meadow", "greenfield"]:
        return "green"

    return "other"

lu["lu_type"] = lu.apply(classify_landuse, axis=1)

# =============================================================================
# 4. AREA-BASED COMPOSITION (500m GRID)
# =============================================================================
grid_area = grids.geometry.area.iloc[0]  # all grids same size

lu_clip = gpd.overlay(lu, grids, how="intersection")
lu_clip["area"] = lu_clip.geometry.area

area_by_type = (
    lu_clip
    .groupby(["grid_id", "lu_type"])["area"]
    .sum()
    .unstack(fill_value=0)
    .reset_index()
)

expected = ["residential", "commercial", "mixed_use", "industrial", "green", "other"]
for c in expected:
    if c not in area_by_type.columns:
        area_by_type[c] = 0

# Convert to percentages
for c in expected:
    area_by_type[f"{c}_pct_500m"] = area_by_type[c] / grid_area

area_by_type = area_by_type[["grid_id"] + [f"{c}_pct_500m" for c in expected]]

master = master.merge(area_by_type, on="grid_id", how="left").fillna(0)

print("✅ 500m land-use composition calculated")

# =============================================================================
# 5. BUFFER-BASED COMPOSITION (1km & 2km)
# =============================================================================
grids_centroid = grids.copy()
grids_centroid["geometry"] = grids_centroid.centroid

def buffer_landuse_pct(radius_m, lu_type):
    buffers = grids_centroid.copy()
    buffers["geometry"] = buffers.buffer(radius_m)

    inter = gpd.overlay(lu[lu["lu_type"] == lu_type], buffers, how="intersection")
    inter["area"] = inter.geometry.area

    buf_area = np.pi * radius_m * radius_m

    vals = (
        inter.groupby("grid_id")["area"]
        .sum()
        .reset_index(name=f"{lu_type}_pct_{radius_m//1000}km")
    )

    vals[f"{lu_type}_pct_{radius_m//1000}km"] /= buf_area
    return vals

# Industrial & green (1km)
for t in ["industrial", "green"]:
    master = master.merge(
        buffer_landuse_pct(1000, t),
        on="grid_id",
        how="left"
    )

# Residential & commercial (2km)
for t in ["residential", "commercial"]:
    master = master.merge(
        buffer_landuse_pct(2000, t),
        on="grid_id",
        how="left"
    )

master.fillna(0, inplace=True)
print("✅ Buffer-based land-use composition calculated")

# =============================================================================
# 6. DISTANCE TO NEAREST ZONE
# =============================================================================
coords = master[['centroid_lat', 'centroid_lon']].values

def nearest_landuse_distance(lu_type):
    gdf = lu[lu["lu_type"] == lu_type].copy()
    if len(gdf) == 0:
        return np.full(len(master), np.nan)

    gdf["centroid"] = gdf.geometry.centroid.to_crs(GRID_CRS)
    pts = np.array([[p.y, p.x] for p in gdf["centroid"]])

    tree = BallTree(np.radians(pts), metric="haversine")
    dist, _ = tree.query(np.radians(coords), k=1)
    return dist[:, 0] * EARTH_RADIUS_KM

master["dist_nearest_industrial_km"] = nearest_landuse_distance("industrial")
master["dist_nearest_commercial_km"] = nearest_landuse_distance("commercial")
master["dist_nearest_green_km"] = nearest_landuse_distance("green")

print("✅ Distance features calculated")

# =============================================================================
# 7. SAVE
# =============================================================================
master.to_csv(OUTPUT_CSV, index=False)

print("=" * 60)
print("🏙️ LAND USE FEATURES COMPLETE")
print(f"📄 Output: {OUTPUT_CSV}")
print(f"📊 Grids: {len(master)}")
print("🚀 Urban character features ready")









import geopandas as gpd
import pandas as pd
import numpy as np
from shapely.geometry import Point
from sklearn.neighbors import BallTree
import warnings
warnings.filterwarnings("ignore")

# =============================================================================
# CONFIG - COMPLETE ROAD FEATURES
# =============================================================================
GRID_BACKBONE = r"B:\Retail Location Intelligence\pune_candidate_grids_v1.csv"
GRID_GEOJSON = r"B:\Retail Location Intelligence\osm_geojson_files\pune_500m_grids.geojson"
ROADS_GEOJSON = r"B:\Retail Location Intelligence\osm_geojson_files\osm_pune_roads.geojson"
OUTPUT_CSV = r"B:\Retail Location Intelligence\grid_features\pune_features_roads.csv"

PROJECTED_CRS = 32643  # UTM Zone 43N (Pune) - METERS
GRID_AREA_SQKM = 0.25  # 500m x 500m

print("🛣️ COMPLETE ROAD FEATURE EXTRACTION STARTED")
print("Features: density, composition, proximity, accessibility")

# =============================================================================
# 1. LOAD URBAN BACKBONE + GRIDS
# =============================================================================
print("\n📍 1. Loading 15,940 urban grids...")
master = pd.read_csv(GRID_BACKBONE)

# Load ALL grids, filter to urban only
all_grids = gpd.read_file(GRID_GEOJSON)
urban_grids = all_grids[all_grids['grid_id'].isin(master['grid_id'])].copy()
urban_grids = urban_grids.to_crs(PROJECTED_CRS)
urban_grids['centroid'] = urban_grids.geometry.centroid

print(f"✅ {len(urban_grids)} urban grids ready")

# =============================================================================
# 2. LOAD + CLASSIFY ROADS (Primary/Secondary vs Local)
# =============================================================================
print("\n🗺️ 2. Loading roads...")
roads = gpd.read_file(ROADS_GEOJSON).to_crs(PROJECTED_CRS)

# Filter valid line geometries only
roads = roads[roads.geometry.type.isin(['LineString', 'MultiLineString'])]

# CLASSIFY ROAD HIERARCHY (Your OSM query)
def classify_road(row):
    """Major = visibility/delivery | Local = walkability"""
    highway = str(row.get('highway', '')).lower()
    
    # MAJOR ROADS (primary/secondary) = HIGH VISIBILITY
    if highway in ['primary', 'secondary']:
        return 'major'
    
    # LOCAL ROADS (tertiary/residential/service) = WALKABLE
    if highway in ['tertiary', 'residential', 'unclassified', 'service']:
        return 'local'
    
    return 'other'

roads['road_type'] = roads.apply(classify_road, axis=1)

# Split by type
roads_major = roads[roads['road_type'] == 'major']
roads_local = roads[roads['road_type'] == 'local']
roads_all = roads.copy()

print(f"✅ Classified:")
print(f"   • Major roads: {len(roads_major)} segments")
print(f"   • Local roads: {len(roads_local)} segments")
print(f"   • Total: {len(roads_all)} segments")

# =============================================================================
# 3. FEATURE 1-2: ROAD LENGTHS INSIDE GRID SQUARES
# =============================================================================
print("\n🔲 3. Road lengths inside 500m×500m grids...")
print("   • Total road km per grid")
print("   • Major vs local road km")

# SPATIAL JOIN: Roads inside each urban grid
roads_in_grid = gpd.sjoin(roads_all, urban_grids[['grid_id', 'geometry']], predicate='within')

# Calculate road length per grid
road_lengths = roads_in_grid.groupby('grid_id')['geometry'].apply(
    lambda geoms: sum(g.length / 1000 for g in geoms)  # meters → km
).reset_index(name='total_road_km_500m')

# Split by road type
major_lengths = roads_in_grid[roads_in_grid['road_type'] == 'major'].groupby('grid_id')['geometry'].apply(
    lambda geoms: sum(g.length / 1000 for g in geoms)
).reset_index(name='major_road_km_500m')

local_lengths = roads_in_grid[roads_in_grid['road_type'] == 'local'].groupby('grid_id')['geometry'].apply(
    lambda geoms: sum(g.length / 1000 for g in geoms)
).reset_index(name='local_road_km_500m')

# Merge all lengths
master = master.merge(road_lengths, on='grid_id', how='left').fillna(0)
master = master.merge(major_lengths, on='grid_id', how='left').fillna(0)
master = master.merge(local_lengths, on='grid_id', how='left').fillna(0)

print("   ✅ Road lengths calculated")

# =============================================================================
# 4. FEATURE 3: ROAD DENSITY (km per sq.km)
# =============================================================================
print("\n📊 4. Road density...")
master['road_density_sqkm'] = master['total_road_km_500m'] / GRID_AREA_SQKM
print("   ✅ Density = road km / 0.25 sq.km")

# =============================================================================
# 5. FEATURE 4: MAJOR ROAD PROXIMITY (Critical!)
# =============================================================================
print("\n📏 5. Distance to nearest major road...")
print("   • From grid CENTROID to closest major road")

# Fast distance from grid centroids to nearest major road
major_road_union = roads_major.geometry.unary_union
master['dist_nearest_major_road_m'] = urban_grids['centroid'].apply(
    lambda p: p.distance(major_road_union)  # meters
)
master['dist_nearest_major_road_km'] = master['dist_nearest_major_road_m'] / 1000

print("   ✅ Major road distances complete")

# =============================================================================
# 6. FEATURE 5-6: COMPOSITION RATIOS (Business Gold!)
# =============================================================================
print("\n⚖️ 6. Road composition ratios...")
master['major_road_ratio'] = master['major_road_km_500m'] / (master['total_road_km_500m'] + 0.1)
master['walkability_score'] = master['local_road_km_500m'] / (master['total_road_km_500m'] + 0.1)

print("   ✅ Ratios calculated:")
print("   • major_road_ratio = visibility signal")
print("   • walkability_score = pedestrian access")

# =============================================================================
# 7. FEATURE 7: ACCESSIBILITY INDEX (Composite Score)
# =============================================================================
print("\n🚶 7. Accessibility index...")
# Perfect = high major roads + high walkability + close to highway
master['road_accessibility_index'] = (
    master['major_road_km_500m'] * 2 +           # Visibility (high weight)
    master['local_road_km_500m'] * 1 +           # Walkability  
    (1 / (master['dist_nearest_major_road_km'] + 0.1)) * 10  # Proximity
)

print("   ✅ Composite accessibility score")

# =============================================================================
# 8. FINAL CLEANUP + SAVE
# =============================================================================
master.fillna(0, inplace=True)

# Select only road features + backbone
road_features = master[[
    'grid_id', 'centroid_lat', 'centroid_lon', 'ntl_mean',
    'total_road_km_500m', 'major_road_km_500m', 'local_road_km_500m',
    'road_density_sqkm', 'dist_nearest_major_road_km',
    'major_road_ratio', 'walkability_score', 'road_accessibility_index'
]]

road_features.to_csv(OUTPUT_CSV, index=False)

print("\n" + "="*70)
print("🛣️ COMPLETE ROAD FEATURES EXTRACTED!")
print(f"📄 Output: {OUTPUT_CSV}")
print(f"📊 Grids: {len(road_features)}")
print(f"📈 12 road features generated:")
print("\n🗺️  Infrastructure:")
print("   • total_road_km_500m")
print("   • major_road_km_500m") 
print("   • local_road_km_500m")
print("   • road_density_sqkm")
print("\n📏  Accessibility:")
print("   • dist_nearest_major_road_km ← MOST IMPORTANT")
print("\n⚖️  Business Signals:")
print("   • major_road_ratio")
print("   • walkability_score")
print("   • road_accessibility_index")
print("\n🚀 Ready for next category!")
