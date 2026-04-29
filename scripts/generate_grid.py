import geopandas as gpd
from shapely.geometry import box
import numpy as np

# -----------------------------
# 1. Load Pune district boundary
# -----------------------------
boundary_path = r"B:\Retail Location Intelligence\export.geojson"
pune = gpd.read_file(boundary_path)

# Ensure single geometry
pune = pune.dissolve()

# -----------------------------
# 2. Project to metric CRS (UTM 43N for Pune)
# -----------------------------
pune_utm = pune.to_crs(epsg=32643)

# -----------------------------
# 3. Create 500m grid
# -----------------------------
minx, miny, maxx, maxy = pune_utm.total_bounds
grid_size = 500  # meters

xs = np.arange(minx, maxx, grid_size)
ys = np.arange(miny, maxy, grid_size)

grid_cells = []
grid_ids = []

gid = 0
for x in xs:
    for y in ys:
        cell = box(x, y, x + grid_size, y + grid_size)
        grid_cells.append(cell)
        grid_ids.append(gid)
        gid += 1

grid = gpd.GeoDataFrame(
    {"grid_id": grid_ids},
    geometry=grid_cells,
    crs=pune_utm.crs
)

# -----------------------------
# 4. Clip grid to Pune boundary
# -----------------------------
pune_grid = gpd.overlay(grid, pune_utm, how="intersection")

# -----------------------------
# 5. Add centroids (lat/lon)
# -----------------------------
pune_grid["centroid"] = pune_grid.geometry.centroid
pune_grid_latlon = pune_grid.to_crs(epsg=4326)

pune_grid_latlon["centroid_lat"] = pune_grid_latlon.centroid.y
pune_grid_latlon["centroid_lon"] = pune_grid_latlon.centroid.x

# -----------------------------
# 6. Save output
# -----------------------------
output_path = r"B:\Retail Location Intelligence\pune_500m_grids.geojson"
pune_grid_latlon.drop(columns=["centroid"]).to_file(
    output_path, driver="GeoJSON"
)

print("✅ Pune 500m grid created:", output_path)
