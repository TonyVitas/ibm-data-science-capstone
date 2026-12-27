# IBM Applied Data Science Capstone: Falcon 9 landing prediction

Reproduction of the IBM Skills Network historical SpaceX capstone analysis, prepared with AI-assisted coding and independently executed against the fixed course datasets. The goal is to estimate first-stage landing success, an input to launch cost and competitive-bidding analysis.

## Reproduce

```bash
python -m venv .venv
# activate the environment
python -m pip install -r requirements.txt
python download_data.py
python run_analysis.py
python spacex_dash_app.py
```

Open the dashboard at http://127.0.0.1:8050. The HTML maps in results/ are interactive when opened in a browser with network access for Leaflet assets. Vector basemaps use Natural Earth (regional) and OpenStreetMap geometry (local), because automated tile access was refused.

## Executed notebooks

1. [SpaceX API collection](notebooks/01_data_collection_api.ipynb)
2. [Web scraping](notebooks/02_web_scraping.ipynb)
3. [Data wrangling](notebooks/03_data_wrangling.ipynb)
4. [EDA with visualization](notebooks/04_eda_visualization.ipynb)
5. [EDA with SQL](notebooks/05_eda_sql.ipynb)
6. [Folium visual analytics](notebooks/06_folium_maps.ipynb)
7. [Predictive analysis](notebooks/07_predictive_analysis.ipynb)
8. [Plotly Dash application](spacex_dash_app.py)

## Findings and caveats

- The official API archive contains 107 records; the course Falcon 9 filter yields 90 single-core, single-payload records through 2020-11-05. Eight overlapping core fields match the official enriched snapshot. SpaceX live metadata endpoints returned HTTP 522, so enrichment uses the official IBM snapshot.
- The EDA/model sample has 90 launches, 60 Class 1 and 30 Class 0. SQL uses a separate 101-row snapshot. Folium and Dash use a separate 56-row sample.
- The 121 parsed Wikipedia rows come from the historical revision specified by the course, not the modeling table. Missing or undisclosed masses stay missing.
- Label definition: Class 1 includes successful ocean landings, not necessarily recovered boosters; Class 0 includes failed, unattempted and unknown outcomes. Mission success is a different variable.
- SVM achieved the highest 10-fold training CV accuracy (87.68%) and 83.33% held-out accuracy (15/18), tied on the latter with decision tree and KNN. Standardization is fit only within the training pipeline. The single small, random holdout and full course feature matrix do not establish prospective performance; a temporal split and pre-launch feature audit are recommended.
- Proximity distances use mapped OpenStreetMap ways in a fixed bounding box and local segment projection with Haversine distance. They are approximate and must not be used for navigation or engineering. The course site point is almost coincident with an OSM rail way; that reflects map geometry and coordinate precision, not surveyed physical clearance.

## Sources

See [data/sources.json](data/sources.json) for exact URLs, byte lengths and SHA-256 hashes. Input files are downloaded directly from IBM Skills Network, the historical Wikipedia revision, Natural Earth country boundaries, and OpenStreetMap (© OpenStreetMap contributors, ODbL). IBM course lab authors are credited for the assignment structure and supplied source data. The implementation and outputs here were reconstructed, rather than copied from student repositories.
