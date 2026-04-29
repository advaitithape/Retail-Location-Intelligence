# Retail Location Intelligence — Cake Story

A geospatial location intelligence system to recommend optimal outlet locations for **Cake Story**, a bakery chain in Pune, India. Built using open-source geospatial data (OSM + VIIRS), the system scores every 500m grid cell across Pune across multiple demand, competition, accessibility, and urban character pillars.

---

## 📋 Case Study

> **[Cake Story Location Intelligence — Case Study (PDF)](docs/cake_story_case_study.pdf)**

The case study documents the full analytical approach — from problem framing and data sourcing to feature engineering, scoring methodology, and final location recommendations. Start here for a complete picture of the project.

---

## 📁 Repository Structure

```
retail-location-intelligence/
│
├── scripts/                        # Data pipeline scripts (run in order)
│   ├── generate_grid.py            # 1. Generate 500m grid over Pune boundary
│   ├── geojson_to_csv.py           # 2. Convert raw OSM GeoJSONs to flat CSVs
│   ├── candidate_universe.py       # 3. Filter active urban grids using NTL data
│   ├── adding_features_to_grid.py  # 4. Compute spatial features per grid cell
│   ├── EDA.py                      # Exploratory script for GeoJSON inspection
│   └── a.py                        # One-off feature inspection utility
│
├── notebooks/
│   └── cake-story-case-study.ipynb # Kaggle notebook — full analysis & scoring
│
├── docs/                           # Project documentation
│   ├── cake_story_case_study.pdf   # ⭐ Primary case study document
│   ├── Project Concept and System Design.pdf
│   ├── Project Documentation.pdf
│   ├── Data Science Lifecycle.pdf
│   ├── Data preparation.pdf
│   ├── Feature Engineering (set 1).pdf
│   └── Modelling and validation.docx
│
├── .gitignore
└── README.md
```

---

## 🗃️ Dataset

All data is published on Kaggle:

> **[Pune GeoSpatial Data: OSM + VIIRS Dataset](https://www.kaggle.com/datasets/adiithape/pune-geospatial-data-osm-viirs-dataset)**

### Folder breakdown

| Folder | Description |
|---|---|
| `osm_geojson_files/` | Raw OSM exports for Pune — buildings, roads, transport, food, competition, education, healthcare, social/entertainment, landuse, 500m grid, city boundary |
| `csv_pois/` | Cleaned flat CSVs derived from GeoJSONs. Each POI reduced to a single lat/lon point with a classified type column. Includes `pune_candidate_grids_v1.csv` — the ~15,940 active urban grid backbone |
| `grid_features/` | Per-grid spatial feature tables — counts within grid, catchment radius counts (500m/1km/2km), nearest distances, distance-weighted scores, composite indices. One CSV per POI category |
| `normalized_features/` | Min-max normalized versions of grid features, ready for modeling. Includes `Own outlets.csv` with Cake Story's existing store locations |
| `VNL_npp_2024...tif` | VIIRS Nighttime Light raster (NOAA, 2024) — used to measure economic activity per grid. *(To be added in dataset v2. Download directly from [NOAA EOG](https://eogdata.mines.edu/products/vnl/))* |

---

## 🔄 Pipeline

```
pune_boundary.geojson
        ↓
  generate_grid.py          →  pune_500m_grids.geojson
        ↓
  geojson_to_csv.py         →  csv_pois/*.csv
        ↓
  candidate_universe.py     →  pune_candidate_grids_v1.csv  (NTL ≥ 75th percentile)
        ↓
  adding_features_to_grid.py →  grid_features/*.csv
        ↓
  cake-story-case-study.ipynb  (scoring, analysis, recommendations)
```

---

## 📊 Data Sources

| Source | License |
|---|---|
| [OpenStreetMap](https://www.openstreetmap.org/) | © OpenStreetMap contributors — [ODbL](https://www.openstreetmap.org/copyright) |
| [NOAA VIIRS Nighttime Light](https://eogdata.mines.edu/products/vnl/) | Public Domain (US Government) |

This dataset is released under **ODbL (Open Database License)** in compliance with OSM's attribution requirements.

---

## 🔧 Requirements

```
geopandas
pandas
numpy
scikit-learn
shapely
rasterio
```
