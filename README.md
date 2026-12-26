# Heat Island

Find the hottest streets in your city and where trees should go first.

**Heat Island** is an interactive **Streamlit web app** powered by **Google Earth Engine** that combines **Landsat 8/9 thermal imagery** with **Sentinel-2 NDVI** to map urban heat islands, identify low-canopy zones, simulate tree-planting cooling impact, and rank the Top 10 priority planting spots.

---

## Features

- **Adaptive Heat Map** — City-specific **5th–95th percentile** color scale (blue → yellow → red) over Esri World Street Map tiles with a layer toggle for **Surface Heat (°C)** and **Tree Cover (NDVI)**.
- **Preset Cities & Custom Coordinates** — Analyze **Nashik, Jalgaon, Pune, Nagpur, Mumbai, and Aurangabad**, or enter any custom latitude/longitude worldwide.
- **Adjustable Study Radius** — Switch between **5 km**, **10 km**, and **15 km** circles.
- **Compass Zone Breakdown** — Instant **Center, North, East, South, and West** comparison with a radar chart and low tree cover bar chart.
- **Heat & Tree Cover Analytics** — Interactive Plotly temperature histogram and heat-vs-NDVI scatter plot with a measured cooling trendline.
- **Tree Planting Cooling Simulator** — Live what-if sliders showing projected hotspot cooling, city-wide average drop, target area (`km²`), and estimated trees needed.
- **Side-by-Side City Comparison** — Compare metrics and overlaid temperature distributions for any two cities.
- **5-Year Summer Heat Trend** — Batched Earth Engine query across the last 5 summers (Mar–May) showing average temp, hotspot p95, and low tree cover %.
- **Top 10 Planting Spots & Native Species Guide** — Ranked distinct coordinates matched with native Maharashtra shade trees (`Neem`, `Karanj`, `Rain Tree`, `Jamun`, `Peepal`, `Banyan`).
- **One-Click Exports** — Download **CSV** coordinates or a **printable HTML / PDF-ready report**.

---

## Tech Stack

- **Frontend / Web App:** Python, Streamlit, custom dark-theme CSS
- **Satellite Backend:** Google Earth Engine (`LANDSAT/LC08/C02/T1_L2`, `LANDSAT/LC09/C02/T1_L2`, `COPERNICUS/S2_SR_HARMONIZED`)
- **Maps & Visualization:** Folium, `streamlit-folium`, Plotly
- **Data Processing:** Pandas, NumPy

---

## Run Locally

1. **Clone the repository**
   ```bash
   git clone https://github.com/PavanMalpani78/heat-island-detector.git
   cd heat-island-detector
   ```

2. **Create a virtual environment and install dependencies**
   ```bash
   python -m venv venv
   # Windows PowerShell:
   .\venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

3. **Authenticate with Google Earth Engine**
   Make sure you have an Earth Engine project ID (update `EE_PROJECT_ID` in `app.py` if using your own project):
   ```bash
   earthengine authenticate
   ```

4. **Start the web app**
   ```bash
   streamlit run app.py
   ```

---

## Deploying as a Live Website

This project is a **web application** (built with Streamlit), so anyone can open it in a browser once hosted online — no installation needed for visitors.

The easiest free host is **[Streamlit Community Cloud](https://share.streamlit.io/)**:
1. Push this repo to GitHub.
2. Connect the repo on Streamlit Community Cloud and select `app.py`.
3. Because Earth Engine requires authentication in the cloud, add a **Google Cloud service account JSON** to Streamlit Secrets (instead of running interactive `earthengine authenticate`).

---

## License

Built by [Pavan Malpani](https://github.com/PavanMalpani78).
