from __future__ import annotations

import html as html_lib
import json
import math
from datetime import date
from typing import Any

import ee
import folium
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from streamlit_folium import st_folium

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
EE_PROJECT_ID = "heat-island-detector"
STUDY_RADIUS_M = 10_000  # default 10 km circle around each city center
RADIUS_OPTIONS: dict[int, dict[str, int]] = {
    5: {"scale": 250, "zoom": 13},
    10: {"scale": 420, "zoom": 12},
    15: {"scale": 620, "zoom": 11},
}
CLOUD_COVER_LIMIT = 20
LOW_NDVI_THRESHOLD = 0.20

NATIVE_TREES: list[dict[str, str]] = [
    {
        "icon": "🌿",
        "name": "Neem",
        "botanical": "Azadirachta indica",
        "best_for": "Extreme heat & narrow roads",
        "cooling": "High",
        "water_need": "Very low",
        "canopy": "10–12 m",
        "note": "Thrives in harsh summer heat, low rainfall, and dusty urban corridors.",
    },
    {
        "icon": "🍃",
        "name": "Karanj",
        "botanical": "Pongamia pinnata",
        "best_for": "Parking lots & dividers",
        "cooling": "High",
        "water_need": "Low",
        "canopy": "8–10 m",
        "note": "Tough evergreen shade tree that tolerates polluted air and compacted soil.",
    },
    {
        "icon": "🌳",
        "name": "Rain Tree",
        "botanical": "Samanea saman",
        "best_for": "Wide avenues & open markets",
        "cooling": "Very high",
        "water_need": "Moderate",
        "canopy": "18–25 m",
        "note": "Fast-growing umbrella canopy ideal for cooling wide asphalt roads and junctions.",
    },
    {
        "icon": "🫐",
        "name": "Jamun",
        "botanical": "Syzygium cumini",
        "best_for": "Streets & school campuses",
        "cooling": "High",
        "water_need": "Moderate",
        "canopy": "12–15 m",
        "note": "Dense evergreen foliage, resilient in Maharashtra summers, and supports urban birds.",
    },
    {
        "icon": "🙏",
        "name": "Peepal",
        "botanical": "Ficus religiosa",
        "best_for": "Large plazas & community parks",
        "cooling": "Very high",
        "water_need": "Low–mod",
        "canopy": "15–20 m",
        "note": "Deep shade year-round and high oxygen/evapotranspiration cooling effect.",
    },
    {
        "icon": "🌴",
        "name": "Banyan",
        "botanical": "Ficus benghalensis",
        "best_for": "Anchor parks & open grounds",
        "cooling": "Extreme",
        "water_need": "Low–mod",
        "canopy": "20–30+ m",
        "note": "Creates an entire micro-climate cooler oasis where space allows wide root growth.",
    },
]

CITIES: dict[str, dict[str, float]] = {
    "Nashik": {"lat": 19.9975, "lon": 73.7898},
    "Jalgaon": {"lat": 21.0077, "lon": 75.5626},
    "Pune": {"lat": 18.5204, "lon": 73.8567},
    "Nagpur": {"lat": 21.1458, "lon": 79.0882},
    "Mumbai": {"lat": 19.0760, "lon": 72.8777},
    "Aurangabad": {"lat": 19.8762, "lon": 75.3433},
}

ESRI_STREET_TILES = (
    "https://server.arcgisonline.com/ArcGIS/rest/services/"
    "World_Street_Map/MapServer/tile/{z}/{y}/{x}"
)
HEAT_PALETTE = ["#1d4ed8", "#38bdf8", "#fde047", "#fb923c", "#dc2626"]
NDVI_PALETTE = ["#7c2d12", "#c8a26a", "#d9f99d", "#4ade80", "#15803d"]

st.set_page_config(
    page_title="Heat Island",
    page_icon="🔥",
    layout="wide",
    initial_sidebar_state="collapsed",
)


# ---------------------------------------------------------------------------
# Custom Dark Theme & Modern CSS
# ---------------------------------------------------------------------------
def inject_styles() -> None:
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

        :root {
            --bg: #0a0d12;
            --bg-elevated: #121722;
            --bg-card: rgba(18, 23, 34, 0.88);
            --border: rgba(255, 255, 255, 0.08);
            --border-strong: rgba(255, 122, 47, 0.35);
            --text: #f4f6fb;
            --text-muted: #98a2b3;
            --text-soft: #6f7a8e;
            --accent-start: #ff8a3d;
            --accent-mid: #ff5722;
            --accent-end: #e53935;
            --grad: linear-gradient(135deg, #ff8a3d 0%, #ff5722 52%, #e53935 100%);
        }

        html, body, [class*="css"] {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
        }

        .stApp {
            background:
                radial-gradient(900px 480px at 50% -80px, rgba(255, 94, 34, 0.20), transparent 65%),
                radial-gradient(650px 380px at 88% 12%, rgba(229, 57, 53, 0.10), transparent 60%),
                radial-gradient(600px 360px at 10% 35%, rgba(255, 138, 61, 0.07), transparent 60%),
                var(--bg);
            color: var(--text);
        }

        /* Clean up Streamlit chrome */
        #MainMenu, footer, [data-testid="stToolbar"], [data-testid="stDecoration"] {
            visibility: hidden;
            height: 0;
        }
        header[data-testid="stHeader"] {
            background: transparent;
            height: 0;
        }
        .block-container {
            max-width: 1180px;
            padding-top: 2rem;
            padding-bottom: 3.5rem;
        }

        /* Typography helpers */
        .gradient-text {
            background: var(--grad);
            -webkit-background-clip: text;
            background-clip: text;
            -webkit-text-fill-color: transparent;
            color: transparent;
        }

        /* Landing Hero */
        .hero-wrap {
            text-align: center;
            padding: 3.2rem 1rem 1.8rem 1rem;
        }
        .eyebrow {
            display: inline-flex;
            align-items: center;
            gap: 0.5rem;
            padding: 0.38rem 0.95rem;
            border-radius: 999px;
            background: rgba(255, 107, 53, 0.10);
            border: 1px solid rgba(255, 107, 53, 0.28);
            color: #ffb085;
            font-size: 0.78rem;
            font-weight: 600;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            margin-bottom: 1.3rem;
        }
        .eyebrow-dot {
            width: 7px;
            height: 7px;
            border-radius: 50%;
            background: #ff6b35;
            box-shadow: 0 0 10px #ff6b35;
        }
        .hero-title {
            font-size: clamp(3.1rem, 7vw, 5.2rem);
            font-weight: 800;
            letter-spacing: -0.04em;
            line-height: 1.02;
            margin: 0 0 1.05rem 0;
        }
        .hero-tagline {
            font-size: clamp(1.05rem, 2vw, 1.28rem);
            color: var(--text-muted);
            max-width: 590px;
            margin: 0 auto;
            line-height: 1.6;
            font-weight: 400;
        }

        /* Landing control card */
        div[data-testid="stVerticalBlockBorderWrapper"] {
            background: var(--bg-card);
            border: 1px solid var(--border) !important;
            border-radius: 22px !important;
            padding: 0.65rem 0.85rem 0.85rem 0.85rem !important;
            box-shadow: 0 24px 60px rgba(0, 0, 0, 0.45), inset 0 1px 0 rgba(255, 255, 255, 0.04);
            backdrop-filter: blur(14px);
        }

        .control-label {
            font-size: 0.82rem;
            font-weight: 600;
            color: #c7cedb;
            letter-spacing: 0.02em;
            margin-bottom: 0.25rem;
        }
        .control-hint {
            text-align: center;
            color: var(--text-soft);
            font-size: 0.82rem;
            margin-top: 0.65rem;
            margin-bottom: 0.1rem;
        }

        /* Selectbox dark styling */
        div[data-baseweb="select"] > div {
            background-color: #0e131d !important;
            border: 1px solid rgba(255, 255, 255, 0.12) !important;
            border-radius: 14px !important;
            min-height: 52px !important;
            color: var(--text) !important;
            font-size: 1rem !important;
            font-weight: 500 !important;
            transition: border-color 0.2s ease, box-shadow 0.2s ease;
        }
        div[data-baseweb="select"] > div:hover {
            border-color: rgba(255, 138, 61, 0.45) !important;
        }
        div[data-baseweb="select"] > div:focus-within {
            border-color: #ff6b35 !important;
            box-shadow: 0 0 0 3px rgba(255, 107, 53, 0.18) !important;
        }
        div[data-baseweb="select"] span,
        div[data-baseweb="select"] svg {
            color: var(--text) !important;
            fill: var(--text-muted) !important;
        }
        ul[role="listbox"] {
            background: #141a27 !important;
            border: 1px solid rgba(255, 255, 255, 0.10) !important;
            border-radius: 12px !important;
        }
        li[role="option"] {
            color: var(--text) !important;
            font-size: 0.96rem !important;
        }
        li[role="option"]:hover,
        li[role="option"][aria-selected="true"] {
            background: rgba(255, 107, 53, 0.18) !important;
        }

        /* Primary Search button */
        div.stButton > button[kind="primary"] {
            background: var(--grad) !important;
            color: #ffffff !important;
            border: none !important;
            border-radius: 14px !important;
            min-height: 54px !important;
            font-size: 1.05rem !important;
            font-weight: 700 !important;
            letter-spacing: 0.01em !important;
            box-shadow: 0 10px 28px rgba(255, 87, 34, 0.34), inset 0 1px 0 rgba(255, 255, 255, 0.22);
            transition: transform 0.18s ease, box-shadow 0.18s ease, filter 0.18s ease !important;
        }
        div.stButton > button[kind="primary"]:hover {
            transform: translateY(-2px);
            box-shadow: 0 14px 36px rgba(255, 87, 34, 0.48), inset 0 1px 0 rgba(255, 255, 255, 0.28);
            filter: brightness(1.05);
        }
        div.stButton > button[kind="primary"]:active {
            transform: translateY(0px);
        }

        /* Secondary buttons */
        div.stButton > button[kind="secondary"],
        div.stDownloadButton > button {
            background: rgba(255, 255, 255, 0.05) !important;
            color: var(--text) !important;
            border: 1px solid rgba(255, 255, 255, 0.12) !important;
            border-radius: 12px !important;
            min-height: 44px !important;
            font-weight: 600 !important;
            transition: background 0.18s ease, border-color 0.18s ease !important;
        }
        div.stButton > button[kind="secondary"]:hover,
        div.stDownloadButton > button:hover {
            background: rgba(255, 255, 255, 0.10) !important;
            border-color: rgba(255, 138, 61, 0.42) !important;
            color: #ffffff !important;
        }

        /* Feature cards below landing hero */
        .feature-grid {
            display: grid;
            grid-template-columns: repeat(3, minmax(0, 1fr));
            gap: 1rem;
            margin-top: 2.2rem;
        }
        .feature-card {
            background: rgba(18, 23, 34, 0.72);
            border: 1px solid var(--border);
            border-radius: 18px;
            padding: 1.25rem 1.35rem;
            transition: border-color 0.2s ease, transform 0.2s ease;
        }
        .feature-card:hover {
            border-color: rgba(255, 122, 47, 0.30);
            transform: translateY(-2px);
        }
        .feature-icon {
            width: 38px;
            height: 38px;
            border-radius: 11px;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 1.15rem;
            background: rgba(255, 107, 53, 0.12);
            border: 1px solid rgba(255, 107, 53, 0.22);
            margin-bottom: 0.85rem;
        }
        .feature-title {
            font-size: 0.98rem;
            font-weight: 700;
            color: var(--text);
            margin-bottom: 0.28rem;
        }
        .feature-desc {
            font-size: 0.86rem;
            color: var(--text-muted);
            line-height: 1.5;
        }

        /* Results header */
        .results-brand {
            font-size: 1.55rem;
            font-weight: 800;
            letter-spacing: -0.03em;
            line-height: 1.1;
            margin: 0;
        }
        .results-city-title {
            font-size: clamp(1.9rem, 3.6vw, 2.55rem);
            font-weight: 800;
            letter-spacing: -0.03em;
            margin: 0.2rem 0 0.35rem 0;
            line-height: 1.12;
        }
        .results-meta {
            color: var(--text-muted);
            font-size: 0.92rem;
            display: flex;
            flex-wrap: wrap;
            gap: 0.55rem;
            align-items: center;
            margin-bottom: 1.25rem;
        }
        .meta-pill {
            display: inline-flex;
            align-items: center;
            gap: 0.35rem;
            background: rgba(255, 255, 255, 0.05);
            border: 1px solid var(--border);
            border-radius: 999px;
            padding: 0.28rem 0.72rem;
            font-size: 0.8rem;
            color: #cbd3e1;
        }
        .meta-pill-warn {
            background: rgba(255, 138, 61, 0.12);
            border-color: rgba(255, 138, 61, 0.32);
            color: #ffbe94;
        }

        /* Metric cards */
        .metric-grid {
            display: grid;
            grid-template-columns: repeat(3, minmax(0, 1fr));
            gap: 1.1rem;
            margin: 0.4rem 0 1.65rem 0;
        }
        .metric-card {
            position: relative;
            overflow: hidden;
            background: var(--bg-card);
            border: 1px solid var(--border);
            border-radius: 20px;
            padding: 1.35rem 1.45rem;
            box-shadow: 0 14px 36px rgba(0, 0, 0, 0.30);
        }
        .metric-card::before {
            content: "";
            position: absolute;
            top: 0; left: 0; right: 0;
            height: 3px;
            background: var(--accent, var(--grad));
        }
        .metric-top {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 0.75rem;
        }
        .metric-label {
            font-size: 0.84rem;
            font-weight: 600;
            color: var(--text-muted);
            text-transform: uppercase;
            letter-spacing: 0.06em;
        }
        .metric-badge {
            font-size: 1.05rem;
            width: 34px;
            height: 34px;
            border-radius: 10px;
            display: flex;
            align-items: center;
            justify-content: center;
            background: rgba(255, 255, 255, 0.05);
            border: 1px solid rgba(255, 255, 255, 0.07);
        }
        .metric-value {
            font-size: clamp(2rem, 3.2vw, 2.55rem);
            font-weight: 800;
            color: var(--text);
            letter-spacing: -0.03em;
            font-variant-numeric: tabular-nums;
            line-height: 1.08;
            margin-bottom: 0.42rem;
        }
        .metric-sub {
            font-size: 0.84rem;
            color: var(--text-soft);
            line-height: 1.45;
        }

        /* Section headers */
        .section-card {
            background: var(--bg-card);
            border: 1px solid var(--border);
            border-radius: 22px;
            padding: 1.45rem 1.55rem;
            margin-top: 1.35rem;
            box-shadow: 0 18px 46px rgba(0, 0, 0, 0.34);
        }
        .section-title {
            font-size: 1.28rem;
            font-weight: 700;
            color: var(--text);
            letter-spacing: -0.02em;
            margin: 0 0 0.25rem 0;
        }
        .section-sub {
            font-size: 0.9rem;
            color: var(--text-muted);
            margin: 0 0 1rem 0;
            line-height: 1.5;
        }

        /* Map frame polish */
        iframe[title*="st_folium"] {
            border-radius: 16px !important;
            border: 1px solid rgba(255, 255, 255, 0.10) !important;
            overflow: hidden;
            box-shadow: 0 12px 32px rgba(0, 0, 0, 0.35);
        }

        /* Legend strip under map */
        .legend-grid {
            display: grid;
            grid-template-columns: repeat(2, minmax(0, 1fr));
            gap: 1.1rem;
            margin-top: 0.95rem;
            padding: 1rem 1.2rem;
            background: rgba(11, 15, 23, 0.85);
            border: 1px solid var(--border);
            border-radius: 16px;
        }
        .legend-title {
            font-size: 0.79rem;
            font-weight: 600;
            color: #c7cedb;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            margin-bottom: 0.45rem;
        }
        .legend-bar {
            height: 11px;
            border-radius: 999px;
            width: 100%;
            margin-bottom: 0.4rem;
        }
        .legend-bar-heat {
            background: linear-gradient(90deg, #1d4ed8 0%, #38bdf8 25%, #fde047 52%, #fb923c 78%, #dc2626 100%);
        }
        .legend-bar-ndvi {
            background: linear-gradient(90deg, #7c2d12 0%, #c8a26a 25%, #d9f99d 52%, #4ade80 76%, #15803d 100%);
        }
        .legend-labels {
            display: flex;
            justify-content: space-between;
            font-size: 0.78rem;
            color: var(--text-muted);
            font-variant-numeric: tabular-nums;
        }

        /* Top 10 table */
        .table-wrap {
            overflow-x: auto;
            overflow-y: auto;
            max-height: 460px;
            border-radius: 16px;
            border: 1px solid var(--border);
            background: #0d111a;
        }
        table.priority-table {
            width: 100%;
            border-collapse: collapse;
            font-size: 0.92rem;
        }
        table.priority-table thead th {
            position: sticky;
            top: 0;
            z-index: 1;
            text-align: left;
            padding: 0.88rem 1rem;
            font-size: 0.76rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.07em;
            color: var(--text-muted);
            background: #141925;
            border-bottom: 1px solid var(--border);
            white-space: nowrap;
        }
        table.priority-table tbody td {
            padding: 0.85rem 1rem;
            color: var(--text);
            border-bottom: 1px solid rgba(255, 255, 255, 0.05);
            font-variant-numeric: tabular-nums;
            white-space: nowrap;
        }
        table.priority-table tbody tr:last-child td {
            border-bottom: none;
        }
        table.priority-table tbody tr:hover {
            background: rgba(255, 107, 53, 0.06);
        }
        .rank-pill {
            display: inline-flex;
            align-items: center;
            justify-content: center;
            min-width: 34px;
            height: 26px;
            padding: 0 0.5rem;
            border-radius: 999px;
            font-size: 0.8rem;
            font-weight: 700;
            background: rgba(255, 255, 255, 0.08);
            color: var(--text);
        }
        .rank-pill-top {
            background: var(--grad);
            color: #ffffff;
            box-shadow: 0 4px 12px rgba(255, 87, 34, 0.35);
        }
        .score-cell {
            display: flex;
            align-items: center;
            gap: 0.65rem;
            min-width: 150px;
        }
        .score-track {
            flex: 1;
            height: 7px;
            border-radius: 999px;
            background: rgba(255, 255, 255, 0.09);
            overflow: hidden;
        }
        .score-fill {
            height: 100%;
            border-radius: 999px;
            background: var(--grad);
        }
        .temp-chip {
            color: #ff9c6e;
            font-weight: 600;
        }
        .ndvi-chip {
            display: inline-block;
            padding: 0.2rem 0.55rem;
            border-radius: 8px;
            font-size: 0.82rem;
            font-weight: 600;
            background: rgba(200, 162, 106, 0.14);
            color: #e6c690;
            border: 1px solid rgba(200, 162, 106, 0.28);
        }
        .maps-link {
            color: #ff9a62 !important;
            text-decoration: none;
            font-weight: 600;
            font-size: 0.85rem;
        }
        .maps-link:hover {
            color: #ffd0b3 !important;
            text-decoration: underline;
        }

        /* Guide cards */
        .guide-grid {
            display: grid;
            grid-template-columns: repeat(2, minmax(0, 1fr));
            gap: 0.95rem;
        }
        .guide-item {
            background: rgba(11, 15, 23, 0.72);
            border: 1px solid var(--border);
            border-radius: 15px;
            padding: 1rem 1.15rem;
        }
        .guide-item-title {
            font-size: 0.94rem;
            font-weight: 700;
            color: var(--text);
            margin-bottom: 0.28rem;
        }
        .guide-item-text {
            font-size: 0.87rem;
            color: var(--text-muted);
            line-height: 1.55;
        }

        /* Error card */
        .error-card {
            background: rgba(229, 57, 53, 0.10);
            border: 1px solid rgba(229, 57, 53, 0.35);
            border-radius: 18px;
            padding: 1.5rem 1.6rem;
            margin: 1.2rem 0;
        }
        .error-title {
            color: #ff9e9b;
            font-size: 1.1rem;
            font-weight: 700;
            margin-bottom: 0.4rem;
        }
        .error-body {
            color: #f3d6d5;
            font-size: 0.93rem;
            line-height: 1.55;
        }

        /* Spinner styling */
        div[data-testid="stSpinner"] > div {
            background: var(--bg-card);
            border: 1px solid rgba(255, 107, 53, 0.25);
            border-radius: 16px;
            padding: 1rem 1.35rem;
            color: var(--text);
            font-weight: 500;
        }

        /* Smooth scrolling & custom dark scrollbar */
        html, body, .stApp, [data-testid="stAppViewContainer"], section.main {
            scroll-behavior: smooth !important;
            overflow-y: auto !important;
        }
        ::-webkit-scrollbar {
            width: 10px;
            height: 10px;
        }
        ::-webkit-scrollbar-track {
            background: #0d111a;
        }
        ::-webkit-scrollbar-thumb {
            background: rgba(255, 255, 255, 0.18);
            border-radius: 999px;
            border: 2px solid #0d111a;
        }
        ::-webkit-scrollbar-thumb:hover {
            background: linear-gradient(180deg, #ff8a3d, #e53935);
        }
        * {
            scrollbar-width: thin;
            scrollbar-color: rgba(255, 255, 255, 0.20) #0d111a;
        }

        /* Quick-jump scroll bar */
        .jump-nav {
            display: flex;
            flex-wrap: wrap;
            gap: 0.5rem;
            margin: 0.25rem 0 1.2rem 0;
        }
        .jump-pill {
            display: inline-flex;
            align-items: center;
            gap: 0.35rem;
            padding: 0.42rem 0.9rem;
            border-radius: 999px;
            background: rgba(18, 23, 34, 0.88);
            border: 1px solid rgba(255, 255, 255, 0.10);
            color: #d6dce8 !important;
            font-size: 0.83rem;
            font-weight: 600;
            text-decoration: none !important;
            transition: border-color 0.18s ease, background 0.18s ease, color 0.18s ease, transform 0.18s ease;
        }
        .jump-pill:hover {
            border-color: rgba(255, 138, 61, 0.50);
            background: rgba(255, 107, 53, 0.14);
            color: #ffffff !important;
            transform: translateY(-1px);
        }

        /* Floating Back-to-Top button */
        .back-to-top {
            position: fixed;
            right: 24px;
            bottom: 24px;
            z-index: 999;
            display: inline-flex;
            align-items: center;
            gap: 0.35rem;
            padding: 0.55rem 0.95rem;
            border-radius: 999px;
            background: linear-gradient(135deg, #ff8a3d 0%, #e53935 100%);
            color: #ffffff !important;
            font-size: 0.84rem;
            font-weight: 700;
            text-decoration: none !important;
            box-shadow: 0 10px 24px rgba(255, 87, 34, 0.40);
            border: 1px solid rgba(255, 255, 255, 0.22);
            transition: transform 0.18s ease, box-shadow 0.18s ease, filter 0.18s ease;
        }
        .back-to-top:hover {
            transform: translateY(-2px);
            box-shadow: 0 14px 30px rgba(255, 87, 34, 0.55);
            filter: brightness(1.06);
        }

        /* Scroll anchor offset */
        .scroll-anchor {
            scroll-margin-top: 1.5rem;
            height: 0;
        }

        /* Toggle switch accent */
        div[data-testid="stToggle"] label p {
            color: #cbd3e1 !important;
            font-size: 0.86rem !important;
            font-weight: 600 !important;
        }

        /* Insight & simulator cards */
        .insight-pill {
            display: inline-flex;
            align-items: center;
            gap: 0.45rem;
            padding: 0.36rem 0.85rem;
            border-radius: 999px;
            background: rgba(56, 189, 248, 0.12);
            border: 1px solid rgba(56, 189, 248, 0.30);
            color: #93e2ff;
            font-size: 0.82rem;
            font-weight: 600;
            margin-bottom: 0.85rem;
        }
        .sim-grid {
            display: grid;
            grid-template-columns: repeat(3, minmax(0, 1fr));
            gap: 0.95rem;
            margin: 0.85rem 0 1.05rem 0;
        }
        .sim-card {
            background: rgba(11, 15, 23, 0.78);
            border: 1px solid var(--border);
            border-radius: 16px;
            padding: 1.05rem 1.2rem;
            position: relative;
            overflow: hidden;
        }
        .sim-card::before {
            content: "";
            position: absolute;
            top: 0; left: 0; right: 0;
            height: 3px;
            background: var(--sim-accent, linear-gradient(90deg, #38bdf8, #4ade80));
        }
        .sim-label {
            font-size: 0.76rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: var(--text-muted);
            margin-bottom: 0.4rem;
        }
        .sim-value {
            font-size: clamp(1.55rem, 2.5vw, 2.05rem);
            font-weight: 800;
            color: var(--text);
            letter-spacing: -0.03em;
            font-variant-numeric: tabular-nums;
            line-height: 1.1;
            margin-bottom: 0.3rem;
        }
        .sim-value-cool {
            background: linear-gradient(135deg, #38bdf8 0%, #4ade80 100%);
            -webkit-background-clip: text;
            background-clip: text;
            -webkit-text-fill-color: transparent;
            color: transparent;
        }
        .sim-sub {
            font-size: 0.81rem;
            color: var(--text-soft);
            line-height: 1.4;
        }
        .sim-stage-badge {
            display: inline-block;
            padding: 0.22rem 0.65rem;
            border-radius: 999px;
            background: rgba(74, 222, 128, 0.12);
            border: 1px solid rgba(74, 222, 128, 0.28);
            color: #86efac;
            font-size: 0.78rem;
            font-weight: 600;
            margin-top: -0.35rem;
            margin-bottom: 0.5rem;
        }
        .sim-note {
            font-size: 0.8rem;
            color: var(--text-soft);
            margin-top: 0.4rem;
            line-height: 1.45;
        }

        /* Slider & radio styling */
        div[data-testid="stSlider"] label p,
        div[data-testid="stRadio"] label p,
        div[data-testid="stNumberInput"] label p,
        div[data-testid="stTextInput"] label p {
            color: #d5dce8 !important;
            font-size: 0.86rem !important;
            font-weight: 600 !important;
        }
        div[data-testid="stTextInput"] input,
        div[data-testid="stNumberInput"] input {
            background-color: #0e131d !important;
            border: 1px solid rgba(255, 255, 255, 0.12) !important;
            border-radius: 12px !important;
            color: var(--text) !important;
        }

        /* Compass zone cards */
        .zone-grid {
            display: grid;
            grid-template-columns: repeat(5, minmax(0, 1fr));
            gap: 0.78rem;
            margin-bottom: 1.05rem;
        }
        .zone-card {
            background: rgba(11, 15, 23, 0.78);
            border: 1px solid var(--border);
            border-radius: 15px;
            padding: 0.9rem 0.95rem;
            text-align: center;
            transition: transform 0.18s ease, border-color 0.18s ease;
        }
        .zone-card:hover {
            transform: translateY(-2px);
            border-color: rgba(255, 138, 61, 0.35);
        }
        .zone-card-hot {
            border-color: rgba(229, 57, 53, 0.55);
            background: linear-gradient(180deg, rgba(229, 57, 53, 0.14) 0%, rgba(11, 15, 23, 0.86) 100%);
            box-shadow: 0 8px 24px rgba(229, 57, 53, 0.18);
        }
        .zone-dir {
            font-size: 0.76rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.08em;
            color: var(--text-muted);
            margin-bottom: 0.32rem;
        }
        .zone-temp {
            font-size: 1.45rem;
            font-weight: 800;
            color: var(--text);
            font-variant-numeric: tabular-nums;
            line-height: 1.1;
            margin-bottom: 0.25rem;
        }
        .zone-sub {
            font-size: 0.77rem;
            color: var(--text-soft);
        }
        .zone-badge-hot {
            display: inline-block;
            margin-top: 0.38rem;
            padding: 0.14rem 0.5rem;
            border-radius: 999px;
            font-size: 0.68rem;
            font-weight: 700;
            background: linear-gradient(135deg, #ff8a3d, #e53935);
            color: #ffffff;
        }

        /* City comparison delta cards */
        .cmp-grid {
            display: grid;
            grid-template-columns: repeat(4, minmax(0, 1fr));
            gap: 0.85rem;
            margin: 0.9rem 0 1.0rem 0;
        }
        .cmp-card {
            background: rgba(11, 15, 23, 0.78);
            border: 1px solid var(--border);
            border-radius: 15px;
            padding: 0.95rem 1.05rem;
        }
        .cmp-label {
            font-size: 0.74rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: var(--text-muted);
            margin-bottom: 0.35rem;
        }
        .cmp-vals {
            font-size: 1.06rem;
            font-weight: 700;
            color: var(--text);
            font-variant-numeric: tabular-nums;
            margin-bottom: 0.28rem;
        }
        .cmp-a { color: #ff9a62; }
        .cmp-b { color: #67e8f9; }
        .cmp-delta {
            font-size: 0.78rem;
            color: var(--text-soft);
            line-height: 1.35;
        }

        /* Native tree species cards */
        .species-grid {
            display: grid;
            grid-template-columns: repeat(3, minmax(0, 1fr));
            gap: 0.95rem;
        }
        .species-card {
            background: rgba(11, 15, 23, 0.78);
            border: 1px solid var(--border);
            border-radius: 16px;
            padding: 1.08rem 1.18rem;
            transition: transform 0.18s ease, border-color 0.18s ease;
        }
        .species-card:hover {
            transform: translateY(-2px);
            border-color: rgba(74, 222, 128, 0.42);
        }
        .species-head {
            display: flex;
            align-items: center;
            gap: 0.6rem;
            margin-bottom: 0.45rem;
        }
        .species-icon {
            width: 34px;
            height: 34px;
            border-radius: 10px;
            display: flex;
            align-items: center;
            justify-content: center;
            background: rgba(74, 222, 128, 0.12);
            border: 1px solid rgba(74, 222, 128, 0.28);
            font-size: 1.05rem;
        }
        .species-name {
            font-size: 1.0rem;
            font-weight: 700;
            color: var(--text);
            line-height: 1.15;
        }
        .species-bot {
            font-size: 0.76rem;
            color: var(--text-soft);
            font-style: italic;
        }
        .species-tags {
            display: flex;
            flex-wrap: wrap;
            gap: 0.35rem;
            margin: 0.5rem 0 0.55rem 0;
        }
        .species-tag {
            font-size: 0.72rem;
            font-weight: 600;
            padding: 0.18rem 0.52rem;
            border-radius: 999px;
            background: rgba(255, 255, 255, 0.06);
            border: 1px solid rgba(255, 255, 255, 0.09);
            color: #cbd3e1;
        }
        .species-tag-green {
            background: rgba(74, 222, 128, 0.12);
            border-color: rgba(74, 222, 128, 0.26);
            color: #86efac;
        }
        .species-note {
            font-size: 0.82rem;
            color: var(--text-muted);
            line-height: 1.48;
        }
        .tree-chip {
            display: inline-block;
            padding: 0.2rem 0.55rem;
            border-radius: 8px;
            font-size: 0.78rem;
            font-weight: 600;
            background: rgba(74, 222, 128, 0.12);
            color: #86efac;
            border: 1px solid rgba(74, 222, 128, 0.26);
        }

        /* Mobile responsiveness */
        @media (max-width: 960px) {
            .zone-grid {
                grid-template-columns: repeat(2, minmax(0, 1fr));
            }
            .cmp-grid {
                grid-template-columns: repeat(2, minmax(0, 1fr));
            }
            .species-grid {
                grid-template-columns: repeat(2, minmax(0, 1fr));
            }
        }
        @media (max-width: 820px) {
            .feature-grid,
            .metric-grid,
            .legend-grid,
            .guide-grid,
            .sim-grid,
            .zone-grid,
            .cmp-grid,
            .species-grid {
                grid-template-columns: 1fr;
            }
            .hero-wrap {
                padding-top: 2rem;
            }
            .back-to-top {
                right: 16px;
                bottom: 16px;
                padding: 0.48rem 0.82rem;
                font-size: 0.8rem;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------------------
# Earth Engine Initialization & Helpers
# ---------------------------------------------------------------------------
@st.cache_resource(show_spinner=False)
def init_earth_engine() -> bool:
    """Initialize Earth Engine using Streamlit Secrets (cloud) or local credentials."""
    sa_info: dict[str, Any] | None = None
    project_id = EE_PROJECT_ID

    try:
        if "EE_PROJECT_ID" in st.secrets:
            project_id = str(st.secrets["EE_PROJECT_ID"]).strip() or EE_PROJECT_ID
        if "gcp_service_account" in st.secrets:
            sa_info = dict(st.secrets["gcp_service_account"])
        elif "EE_SERVICE_ACCOUNT_JSON" in st.secrets:
            raw_json = st.secrets["EE_SERVICE_ACCOUNT_JSON"]
            sa_info = json.loads(raw_json) if isinstance(raw_json, str) else dict(raw_json)
    except Exception:
        # No local secrets.toml file — fall back to local Earth Engine credentials
        sa_info = None

    if sa_info:
        service_email = sa_info.get("client_email")
        if not service_email:
            raise RuntimeError(
                "Earth Engine service account secret is missing 'client_email'."
            )
        creds = ee.ServiceAccountCredentials(
            email=service_email,
            key_data=json.dumps(sa_info),
        )
        proj = str(sa_info.get("project_id") or project_id)
        ee.Initialize(credentials=creds, project=proj)
        return True

    ee.Initialize(project=project_id)
    return True


def get_summer_date_window(year: int | None = None) -> tuple[str, str, str]:
    """Return (start_date, end_date_exclusive, display_label) for Mar–May."""
    if year is None:
        today = date.today()
        year = today.year if today.month >= 6 else today.year - 1
    return f"{year}-03-01", f"{year}-06-01", f"Mar 1 – May 31, {year}"


def _mask_landsat_and_to_celsius(img: ee.Image) -> ee.Image:
    """Mask fill/cloud/shadow bits and convert ST_B10 to degrees Celsius."""
    qa = img.select("QA_PIXEL")
    # Bits 0 (fill), 1 (dilated cloud), 2 (cirrus), 3 (cloud), 4 (cloud shadow)
    clear_mask = qa.bitwiseAnd(0b11111).eq(0)
    st_c = (
        img.select("ST_B10")
        .multiply(0.00341802)
        .add(149.0)
        .subtract(273.15)
        .rename("temp")
    )
    valid_temp = st_c.gt(0).And(st_c.lt(80))
    return (
        st_c.updateMask(clear_mask)
        .updateMask(valid_temp)
        .copyProperties(img, ["system:time_start"])
    )


def _prep_sentinel_ndvi_and_scl(img: ee.Image) -> ee.Image:
    """Mask Sentinel-2 clouds/shadows using SCL and compute NDVI."""
    scl = img.select("SCL")
    # Keep dark features (2), vegetation (4), bare soil (5), water (6), unclassified (7)
    clear_mask = (
        scl.neq(0)  # no data
        .And(scl.neq(1))  # saturated/defective
        .And(scl.neq(3))  # cloud shadow
        .And(scl.neq(8))  # cloud medium probability
        .And(scl.neq(9))  # cloud high probability
        .And(scl.neq(10))  # thin cirrus
        .And(scl.neq(11))  # snow/ice
    )
    ndvi = img.normalizedDifference(["B8", "B4"]).rename("ndvi")
    return (
        ndvi.addBands(scl.rename("scl"))
        .updateMask(clear_mask)
        .copyProperties(img, ["system:time_start"])
    )


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = (
        math.sin(dphi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    )
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _select_distinct_top_spots(
    rows: list[dict[str, float]], count: int = 10
) -> pd.DataFrame:
    """Pick top-scoring planting locations spaced apart across the city."""
    if not rows:
        return pd.DataFrame(
            columns=["Rank", "Priority Score", "Temp (°C)", "NDVI", "Latitude", "Longitude", "Maps URL"]
        )

    sorted_rows = sorted(rows, key=lambda r: r["score"], reverse=True)
    selected: list[dict[str, float]] = []
    seen_coords: set[tuple[float, float]] = set()

    # Try well-spaced neighborhoods first, then relax if a city has fewer clusters
    for min_dist_km in (1.0, 0.6, 0.0):
        for row in sorted_rows:
            if len(selected) >= count:
                break
            coord_key = (round(row["lat"], 4), round(row["lon"], 4))
            if coord_key in seen_coords:
                continue
            if all(
                _haversine_km(row["lat"], row["lon"], s["lat"], s["lon"]) >= min_dist_km
                for s in selected
            ):
                selected.append(row)
                seen_coords.add(coord_key)
        if len(selected) >= count:
            break

    records = []
    for idx, spot in enumerate(selected, start=1):
        lat = round(float(spot["lat"]), 5)
        lon = round(float(spot["lon"]), 5)
        records.append(
            {
                "Rank": idx,
                "Priority Score": round(float(spot["score"]), 1),
                "Temp (°C)": round(float(spot["temp"]), 1),
                "NDVI": round(float(spot["ndvi"]), 2),
                "Latitude": lat,
                "Longitude": lon,
                "Maps URL": f"https://www.google.com/maps?q={lat},{lon}",
            }
        )
    return pd.DataFrame(records)


def _fetch_collections(area: ee.Geometry, start: str, end: str):
    """Build filtered Landsat 8/9 and Sentinel-2 collections."""
    ls_col = (
        ee.ImageCollection("LANDSAT/LC08/C02/T1_L2")
        .merge(ee.ImageCollection("LANDSAT/LC09/C02/T1_L2"))
        .filterBounds(area)
        .filterDate(start, end)
        .filter(ee.Filter.lt("CLOUD_COVER", CLOUD_COVER_LIMIT))
    )
    s2_col = (
        ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
        .filterBounds(area)
        .filterDate(start, end)
        .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", CLOUD_COVER_LIMIT))
    )
    return ls_col, s2_col


@st.cache_data(ttl=1800, show_spinner=False)
def analyze_city(
    city_name: str,
    lat: float,
    lon: float,
    radius_m: int = STUDY_RADIUS_M,
) -> dict[str, Any]:
    """Run Earth Engine heat island & tree cover analysis and cache results."""
    init_earth_engine()

    radius_km = int(round(radius_m / 1000))
    rad_cfg = RADIUS_OPTIONS.get(radius_km, {"scale": 420, "zoom": 12})
    sample_scale = rad_cfg["scale"]

    center = ee.Geometry.Point([lon, lat])
    area = center.buffer(radius_m)

    # Check latest summer first; fall back one year if no cloud-free scenes exist
    default_year = date.today().year if date.today().month >= 6 else date.today().year - 1
    used_fallback = False
    chosen_year = default_year
    ls_count = 0
    s2_count = 0
    ls_col = None
    s2_col = None

    for attempt_year in (default_year, default_year - 1):
        start, end, date_label = get_summer_date_window(attempt_year)
        cand_ls, cand_s2 = _fetch_collections(area, start, end)
        counts = ee.Dictionary(
            {"ls": cand_ls.size(), "s2": cand_s2.size()}
        ).getInfo()
        ls_count = int(counts.get("ls") or 0)
        s2_count = int(counts.get("s2") or 0)
        if ls_count > 0 and s2_count > 0:
            ls_col, s2_col = cand_ls, cand_s2
            chosen_year = attempt_year
            used_fallback = attempt_year != default_year
            break

    if ls_col is None or s2_col is None:
        _, _, primary_label = get_summer_date_window(default_year)
        raise RuntimeError(
            f"No clear Landsat 8/9 and Sentinel-2 satellite scenes (under {CLOUD_COVER_LIMIT}% cloud cover) "
            f"were available for {city_name} during {primary_label} or the previous summer."
        )

    _, _, date_label = get_summer_date_window(chosen_year)

    # Median land surface temperature (°C)
    temp_median = ls_col.map(_mask_landsat_and_to_celsius).median().clip(area).rename("temp")

    # Median Sentinel-2 NDVI + mode SCL to mask out permanent water bodies
    s2_prepped = s2_col.map(_prep_sentinel_ndvi_and_scl)
    ndvi_median = s2_prepped.select("ndvi").median().clip(area).rename("ndvi")
    scl_mode = s2_prepped.select("scl").mode().clip(area)
    land_mask = scl_mode.neq(6).And(ndvi_median.gt(-0.05))

    temp_land = temp_median.updateMask(land_mask)
    ndvi_land = ndvi_median.updateMask(land_mask)

    # Compute adaptive city temperature stats (p5, p50, p95, p99, mean)
    temp_reducer = ee.Reducer.percentile([5, 50, 95, 99]).combine(
        reducer2=ee.Reducer.mean(), sharedInputs=True
    )
    temp_stats = temp_land.reduceRegion(
        reducer=temp_reducer,
        geometry=area,
        scale=100,
        maxPixels=1_000_000_000,
        bestEffort=True,
        tileScale=4,
    ).getInfo()

    p5 = temp_stats.get("temp_p5")
    p95 = temp_stats.get("temp_p95")
    p99 = temp_stats.get("temp_p99")
    avg_temp = temp_stats.get("temp_mean")

    if p5 is None or p95 is None or avg_temp is None:
        raise RuntimeError(
            f"Could not compute valid temperature readings for {city_name}. "
            "Try another city or check your Earth Engine connection."
        )

    p5 = float(p5)
    p95 = float(p95)
    avg_temp = float(avg_temp)
    p99 = float(p99) if p99 is not None else p95
    if p95 <= p5 + 0.5:
        p95 = p5 + 1.0

    # Percent of land area with low tree cover (NDVI < 0.20)
    low_veg_stats = (
        ndvi_land.lt(LOW_NDVI_THRESHOLD)
        .rename("low_veg")
        .reduceRegion(
            reducer=ee.Reducer.mean(),
            geometry=area,
            scale=60,
            maxPixels=1_000_000_000,
            bestEffort=True,
            tileScale=4,
        )
        .getInfo()
    )
    low_veg_raw = low_veg_stats.get("low_veg")
    low_tree_pct = float(low_veg_raw) * 100.0 if low_veg_raw is not None else 0.0

    # Combined planting priority score: 60% normalized heat + 40% lack of greenery
    heat_norm = temp_land.subtract(p5).divide(p95 - p5).clamp(0, 1)
    veg_deficit = ee.Image(1).subtract(ndvi_land.clamp(0, 0.6).divide(0.6)).clamp(0, 1)
    priority_img = (
        heat_norm.multiply(0.6).add(veg_deficit.multiply(0.4)).multiply(100).rename("score")
    )

    # Sample deterministic grid across the full study circle (~1,250–1,850 points)
    # Gives an unbiased city-wide sample for analytics charts, zones, regression & Top 10 spots.
    sample_stack = (
        ee.Image.cat([temp_land, ndvi_land, priority_img, ee.Image.pixelLonLat()])
        .updateMask(temp_land.mask().And(ndvi_land.mask()))
    )
    sampled_fc = (
        sample_stack.sample(
            region=area,
            scale=sample_scale,
            geometries=False,
            tileScale=4,
        )
        .limit(2500)
        .getInfo()
    )

    candidate_rows: list[dict[str, float]] = []
    for feat in sampled_fc.get("features", []):
        props = feat.get("properties") or {}
        if (
            props.get("score") is not None
            and props.get("temp") is not None
            and props.get("ndvi") is not None
            and props.get("latitude") is not None
            and props.get("longitude") is not None
        ):
            candidate_rows.append(
                {
                    "score": float(props["score"]),
                    "temp": float(props["temp"]),
                    "ndvi": float(props["ndvi"]),
                    "lat": float(props["latitude"]),
                    "lon": float(props["longitude"]),
                }
            )

    sample_df = pd.DataFrame(candidate_rows)
    top_spots_df = _select_distinct_top_spots(candidate_rows, count=10)
    if not top_spots_df.empty:
        top_spots_df["Recommended Trees"] = [
            _recommend_trees_for_spot(float(t), float(n), p95)
            for t, n in zip(top_spots_df["Temp (°C)"], top_spots_df["NDVI"])
        ]

    # Generate Earth Engine tile URLs for Folium overlays
    heat_vis = {"min": p5, "max": p95, "palette": HEAT_PALETTE}
    ndvi_vis = {"min": 0.0, "max": 0.6, "palette": NDVI_PALETTE}

    heat_tile_url = temp_land.getMapId(heat_vis)["tile_fetcher"].url_format
    ndvi_tile_url = ndvi_land.getMapId(ndvi_vis)["tile_fetcher"].url_format

    return {
        "city": city_name,
        "lat": lat,
        "lon": lon,
        "radius_m": radius_m,
        "radius_km": radius_km,
        "sample_scale": sample_scale,
        "date_label": date_label,
        "used_fallback": used_fallback,
        "ls_count": ls_count,
        "s2_count": s2_count,
        "avg_temp": avg_temp,
        "p5": p5,
        "p95": p95,
        "p99": p99,
        "low_tree_pct": low_tree_pct,
        "heat_tile_url": heat_tile_url,
        "ndvi_tile_url": ndvi_tile_url,
        "top_spots": top_spots_df,
        "sample_df": sample_df,
    }


@st.cache_data(ttl=3600, show_spinner=False)
def compute_historical_trend(
    city_name: str,
    lat: float,
    lon: float,
    radius_m: int = STUDY_RADIUS_M,
    num_years: int = 5,
) -> pd.DataFrame:
    """Compute last N summers' average temp, p95 hotspot temp, and low tree cover %."""
    init_earth_engine()
    area = ee.Geometry.Point([lon, lat]).buffer(radius_m)
    latest_year = date.today().year if date.today().month >= 6 else date.today().year - 1
    years = list(range(latest_year - num_years + 1, latest_year + 1))

    def _build_year_dict(yr: int) -> ee.Dictionary:
        start, end, _ = get_summer_date_window(yr)
        ls_col, s2_col = _fetch_collections(area, start, end)
        ls_cnt = ls_col.size()
        s2_cnt = s2_col.size()

        def _calc_both() -> ee.Dictionary:
            s2_p = s2_col.map(_prep_sentinel_ndvi_and_scl)
            ndvi = s2_p.select("ndvi").median().clip(area)
            scl_mode = s2_p.select("scl").mode().clip(area)
            land_mask = scl_mode.neq(6).And(ndvi.gt(-0.05))
            ndvi_l = ndvi.updateMask(land_mask)
            temp_l = (
                ls_col.map(_mask_landsat_and_to_celsius)
                .median()
                .clip(area)
                .rename("temp")
                .updateMask(land_mask)
            )
            t_stats = temp_l.reduceRegion(
                reducer=ee.Reducer.mean().combine(ee.Reducer.percentile([95]), "", True),
                geometry=area,
                scale=220,
                maxPixels=1_000_000_000,
                bestEffort=True,
                tileScale=4,
            )
            v_stats = ndvi_l.lt(LOW_NDVI_THRESHOLD).rename("low_veg").reduceRegion(
                reducer=ee.Reducer.mean(),
                geometry=area,
                scale=180,
                maxPixels=1_000_000_000,
                bestEffort=True,
                tileScale=4,
            )
            return ee.Dictionary({
                "avg_temp": t_stats.get("temp_mean"),
                "p95_temp": t_stats.get("temp_p95"),
                "low_veg": v_stats.get("low_veg"),
            })

        def _calc_ls_only() -> ee.Dictionary:
            temp = ls_col.map(_mask_landsat_and_to_celsius).median().clip(area).rename("temp")
            t_stats = temp.reduceRegion(
                reducer=ee.Reducer.mean().combine(ee.Reducer.percentile([95]), "", True),
                geometry=area,
                scale=220,
                maxPixels=1_000_000_000,
                bestEffort=True,
                tileScale=4,
            )
            return ee.Dictionary({
                "avg_temp": t_stats.get("temp_mean"),
                "p95_temp": t_stats.get("temp_p95"),
                "low_veg": None,
            })

        stats = ee.Dictionary(
            ee.Algorithms.If(
                ls_cnt.gt(0).And(s2_cnt.gt(0)),
                _calc_both(),
                ee.Algorithms.If(ls_cnt.gt(0), _calc_ls_only(), ee.Dictionary({})),
            )
        )
        return ee.Dictionary({
            "year": yr,
            "ls_count": ls_cnt,
            "s2_count": s2_cnt,
            "avg_temp": stats.get("avg_temp"),
            "p95_temp": stats.get("p95_temp"),
            "low_veg": stats.get("low_veg"),
        })

    raw_list = ee.List([_build_year_dict(y) for y in years]).getInfo()
    records = []
    for item in raw_list:
        avg_t = item.get("avg_temp")
        if avg_t is None:
            continue
        p95_t = item.get("p95_temp")
        lv = item.get("low_veg")
        records.append(
            {
                "Year": int(item["year"]),
                "Avg Temp (°C)": round(float(avg_t), 1),
                "Hotspot p95 (°C)": round(float(p95_t), 1) if p95_t is not None else None,
                "Low Tree Cover (%)": round(float(lv) * 100.0, 1) if lv is not None else None,
                "Landsat Scenes": int(item.get("ls_count") or 0),
                "Sentinel-2 Scenes": int(item.get("s2_count") or 0),
            }
        )
    return pd.DataFrame(records)


def _recommend_trees_for_spot(temp: float, ndvi: float, p95: float) -> str:
    """Match native Maharashtra shade trees to a spot's heat and greenery profile."""
    if temp >= p95 and ndvi <= 0.14:
        return "Neem, Karanj"
    if ndvi <= 0.18:
        return "Rain Tree, Jamun"
    return "Peepal, Banyan"


def _bearing_deg(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Initial compass bearing from center (lat1, lon1) to point (lat2, lon2) in [0, 360)."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dlon = math.radians(lon2 - lon1)
    y = math.sin(dlon) * math.cos(phi2)
    x = math.cos(phi1) * math.sin(phi2) - math.sin(phi1) * math.cos(phi2) * math.cos(dlon)
    return (math.degrees(math.atan2(y, x)) + 360.0) % 360.0


def _compute_compass_zones(
    sample_df: pd.DataFrame,
    center_lat: float,
    center_lon: float,
    radius_km: float,
) -> pd.DataFrame:
    """Split city sample into 5 zones: Center, North, East, South, West."""
    order = ["Center", "North", "East", "South", "West"]
    if sample_df.empty:
        return pd.DataFrame(columns=["Zone", "Avg Temp (°C)", "Low Tree (%)", "Avg NDVI", "Points"])

    inner_km = radius_km * 0.35
    zones = []
    for lat, lon in zip(sample_df["lat"], sample_df["lon"]):
        dist = _haversine_km(center_lat, center_lon, float(lat), float(lon))
        if dist <= inner_km:
            zones.append("Center")
        else:
            b = _bearing_deg(center_lat, center_lon, float(lat), float(lon))
            if b >= 315 or b < 45:
                zones.append("North")
            elif b < 135:
                zones.append("East")
            elif b < 225:
                zones.append("South")
            else:
                zones.append("West")

    work = sample_df.copy()
    work["Zone"] = zones
    rows = []
    for z in order:
        sub = work[work["Zone"] == z]
        if sub.empty:
            continue
        rows.append(
            {
                "Zone": z,
                "Avg Temp (°C)": round(float(sub["temp"].mean()), 1),
                "Low Tree (%)": round(float((sub["ndvi"] < LOW_NDVI_THRESHOLD).mean() * 100.0), 1),
                "Avg NDVI": round(float(sub["ndvi"].mean()), 2),
                "Points": int(len(sub)),
            }
        )
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Map Builder
# ---------------------------------------------------------------------------
def build_heat_map(result: dict[str, Any], scroll_wheel_zoom: bool = False) -> folium.Map:
    """Create the interactive Folium map with Esri base map and layer toggles."""
    center = [result["lat"], result["lon"]]
    radius_m = int(result.get("radius_m", STUDY_RADIUS_M))
    radius_km = int(result.get("radius_km", round(radius_m / 1000)))
    zoom_start = RADIUS_OPTIONS.get(radius_km, {"zoom": 12})["zoom"]

    m = folium.Map(
        location=center,
        zoom_start=zoom_start,
        tiles=None,
        control_scale=True,
        prefer_canvas=True,
        scrollWheelZoom=scroll_wheel_zoom,
    )

    # Esri World Street Map base layer (avoids OSM/CARTO local blocking)
    folium.TileLayer(
        tiles=ESRI_STREET_TILES,
        attr="Tiles &copy; Esri &mdash; World Street Map",
        name="Street Map (Esri)",
        overlay=False,
        control=True,
    ).add_to(m)

    # Heat layer (adaptive 5th–95th percentile scale)
    folium.TileLayer(
        tiles=result["heat_tile_url"],
        attr="Google Earth Engine · Landsat 8/9",
        name="Surface Heat (°C)",
        overlay=True,
        control=True,
        show=True,
        opacity=0.72,
    ).add_to(m)

    # Tree cover (NDVI) layer
    folium.TileLayer(
        tiles=result["ndvi_tile_url"],
        attr="Google Earth Engine · Sentinel-2",
        name="Tree Cover (NDVI)",
        overlay=True,
        control=True,
        show=False,
        opacity=0.76,
    ).add_to(m)

    # Study boundary circle
    circle_group = folium.FeatureGroup(name=f"{radius_km} km Study Area", show=True)
    folium.Circle(
        location=center,
        radius=radius_m,
        color="#ff7a33",
        weight=2,
        opacity=0.85,
        dash_array="6, 6",
        fill=False,
    ).add_to(circle_group)
    circle_group.add_to(m)

    # Numbered markers for Top 10 places to plant trees
    spots_df: pd.DataFrame = result["top_spots"]
    if not spots_df.empty:
        spots_group = folium.FeatureGroup(name="Top 10 Planting Spots", show=True)
        for _, row in spots_df.iterrows():
            rank = int(row["Rank"])
            temp = float(row["Temp (°C)"])
            ndvi = float(row["NDVI"])
            score = float(row["Priority Score"])
            lat = float(row["Latitude"])
            lon = float(row["Longitude"])
            maps_url = row["Maps URL"]

            popup_html = f"""
            <div style="font-family: Inter, sans-serif; min-width: 190px; color: #111827;">
                <div style="font-weight: 800; font-size: 14px; color: #d84315; margin-bottom: 4px;">
                    #{rank} Priority Planting Spot
                </div>
                <div style="font-size: 12.5px; line-height: 1.55;">
                    <b>Priority Score:</b> {score:.1f} / 100<br/>
                    <b>Surface Temp:</b> {temp:.1f} °C<br/>
                    <b>Tree Cover (NDVI):</b> {ndvi:.2f}<br/>
                    <b>Coords:</b> {lat:.4f}, {lon:.4f}
                </div>
                <div style="margin-top: 7px;">
                    <a href="{maps_url}" target="_blank" style="color: #e53935; font-weight: 700; font-size: 12px; text-decoration: none;">
                        Open in Google Maps &rarr;
                    </a>
                </div>
            </div>
            """

            icon_html = f"""
            <div style="
                width: 28px;
                height: 28px;
                border-radius: 50%;
                background: linear-gradient(135deg, #ff8a3d 0%, #e53935 100%);
                color: #ffffff;
                font-family: Inter, sans-serif;
                font-size: 12px;
                font-weight: 800;
                display: flex;
                align-items: center;
                justify-content: center;
                border: 2px solid #ffffff;
                box-shadow: 0 3px 10px rgba(0, 0, 0, 0.45);
            ">{rank}</div>
            """

            folium.Marker(
                location=[lat, lon],
                icon=folium.DivIcon(
                    html=icon_html,
                    icon_size=(28, 28),
                    icon_anchor=(14, 14),
                ),
                tooltip=f"#{rank} · {temp:.1f}°C · NDVI {ndvi:.2f}",
                popup=folium.Popup(popup_html, max_width=240),
            ).add_to(spots_group)
        spots_group.add_to(m)

    folium.LayerControl(position="topright", collapsed=False).add_to(m)
    return m


# ---------------------------------------------------------------------------
# Analytics Charts & Cooling Simulator Helpers
# ---------------------------------------------------------------------------
def _interpolate_hex_color(t: float) -> str:
    """Map normalized t in [0, 1] onto HEAT_PALETTE (blue -> yellow -> red)."""
    t = max(0.0, min(1.0, t))
    stops = [
        (0.00, (29, 78, 216)),    # #1d4ed8
        (0.25, (56, 189, 248)),   # #38bdf8
        (0.52, (253, 224, 71)),   # #fde047
        (0.78, (251, 146, 60)),   # #fb923c
        (1.00, (220, 38, 38)),    # #dc2626
    ]
    for i in range(len(stops) - 1):
        t0, c0 = stops[i]
        t1, c1 = stops[i + 1]
        if t0 <= t <= t1:
            local = (t - t0) / (t1 - t0) if t1 > t0 else 0.0
            r = int(round(c0[0] + (c1[0] - c0[0]) * local))
            g = int(round(c0[1] + (c1[1] - c0[1]) * local))
            b = int(round(c0[2] + (c1[2] - c0[2]) * local))
            return f"rgb({r},{g},{b})"
    return "rgb(220,38,38)"


def _estimate_cooling_slope(sample_df: pd.DataFrame) -> tuple[float, float, bool]:
    """Return (deg_c_per_0_1_ndvi, r_squared, is_measured_negative)."""
    if sample_df.empty or len(sample_df) < 25:
        return 1.5, 0.0, False
    valid = sample_df[(sample_df["ndvi"] >= 0.0) & (sample_df["ndvi"] <= 0.75)]
    if len(valid) < 25:
        valid = sample_df
    x = valid["ndvi"].to_numpy(dtype=float)
    y = valid["temp"].to_numpy(dtype=float)
    if np.std(x) < 1e-4 or np.std(y) < 1e-4:
        return 1.5, 0.0, False
    slope, intercept = np.polyfit(x, y, 1)
    preds = slope * x + intercept
    ss_res = float(np.sum((y - preds) ** 2))
    ss_tot = float(np.sum((y - np.mean(y)) ** 2))
    r2 = max(0.0, 1.0 - (ss_res / ss_tot)) if ss_tot > 0 else 0.0
    if slope < -0.5:
        cooling_per_01 = float(np.clip(-slope * 0.1, 0.5, 4.0))
        return cooling_per_01, r2, True
    return 1.5, r2, False


def _build_temp_histogram(sample_df: pd.DataFrame, p5: float, p95: float, avg_temp: float) -> go.Figure:
    temps = sample_df["temp"].to_numpy(dtype=float)
    counts, edges = np.histogram(temps, bins=18)
    total = max(1, int(counts.sum()))
    pcts = (counts / total) * 100.0
    centers = (edges[:-1] + edges[1:]) / 2.0
    span = max(0.5, p95 - p5)
    colors = [_interpolate_hex_color((c - p5) / span) for c in centers]
    labels = [f"{edges[i]:.1f}–{edges[i + 1]:.1f} °C" for i in range(len(centers))]

    fig = go.Figure(
        data=[
            go.Bar(
                x=centers,
                y=pcts,
                width=(edges[1] - edges[0]) * 0.86,
                marker=dict(color=colors, line=dict(width=0)),
                customdata=labels,
                hovertemplate="<b>%{customdata}</b><br>Share of city: %{y:.1f}%<extra></extra>",
            )
        ]
    )
    fig.add_vline(
        x=avg_temp,
        line_dash="dash",
        line_color="#f8fafc",
        line_width=1.6,
        annotation_text=f"Avg {avg_temp:.1f}°C",
        annotation_position="top",
        annotation_font=dict(color="#e2e8f0", size=11),
    )
    fig.add_vline(
        x=p95,
        line_dash="dot",
        line_color="#ff6b6b",
        line_width=1.6,
        annotation_text=f"Top 5% ({p95:.1f}°C)",
        annotation_position="top right",
        annotation_font=dict(color="#ff9e9b", size=11),
    )
    fig.update_layout(
        title=dict(
            text="City Temperature Distribution",
            font=dict(color="#f4f6fb", size=15, family="Inter, sans-serif"),
            x=0.0,
        ),
        margin=dict(l=12, r=14, t=44, b=16),
        height=320,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(11,15,23,0.55)",
        xaxis=dict(
            title=dict(text="Surface Temperature (°C)", font=dict(color="#98a2b3", size=12)),
            tickfont=dict(color="#98a2b3", size=11),
            gridcolor="rgba(255,255,255,0.06)",
            zeroline=False,
        ),
        yaxis=dict(
            title=dict(text="% of Sampled Area", font=dict(color="#98a2b3", size=12)),
            tickfont=dict(color="#98a2b3", size=11),
            gridcolor="rgba(255,255,255,0.06)",
            zeroline=False,
        ),
        showlegend=False,
    )
    return fig


def _build_heat_ndvi_scatter(sample_df: pd.DataFrame, top_spots: pd.DataFrame) -> go.Figure:
    fig = go.Figure()

    fig.add_trace(
        go.Scatter(
            x=sample_df["ndvi"],
            y=sample_df["temp"],
            mode="markers",
            name="City zones",
            marker=dict(
                size=5.5,
                color=sample_df["score"],
                colorscale=[
                    [0.0, "#1d4ed8"],
                    [0.32, "#38bdf8"],
                    [0.58, "#fde047"],
                    [0.80, "#fb923c"],
                    [1.0, "#dc2626"],
                ],
                opacity=0.62,
                line=dict(width=0),
            ),
            customdata=np.stack([sample_df["score"], sample_df["lat"], sample_df["lon"]], axis=-1),
            hovertemplate=(
                "<b>NDVI:</b> %{x:.2f}<br>"
                "<b>Temp:</b> %{y:.1f} °C<br>"
                "<b>Priority:</b> %{customdata[0]:.1f}/100<extra></extra>"
            ),
        )
    )

    # Trendline across sampled land points
    if len(sample_df) >= 20 and float(sample_df["ndvi"].std()) > 1e-4:
        slope, intercept = np.polyfit(sample_df["ndvi"], sample_df["temp"], 1)
        x_line = np.linspace(float(sample_df["ndvi"].min()), float(sample_df["ndvi"].max()), 50)
        y_line = slope * x_line + intercept
        fig.add_trace(
            go.Scatter(
                x=x_line,
                y=y_line,
                mode="lines",
                name="Cooling trend",
                line=dict(color="#4ade80", width=2.2, dash="dash"),
                hoverinfo="skip",
            )
        )

    # Highlight Top 10 priority planting spots
    if not top_spots.empty:
        fig.add_trace(
            go.Scatter(
                x=top_spots["NDVI"],
                y=top_spots["Temp (°C)"],
                mode="markers",
                name="Top 10 spots",
                marker=dict(
                    symbol="star",
                    size=12,
                    color="#ffd166",
                    line=dict(color="#ffffff", width=1.1),
                ),
                customdata=np.stack([top_spots["Rank"], top_spots["Priority Score"]], axis=-1),
                hovertemplate=(
                    "<b>Spot #%{customdata[0]:.0f}</b><br>"
                    "<b>NDVI:</b> %{x:.2f}<br>"
                    "<b>Temp:</b> %{y:.1f} °C<br>"
                    "<b>Priority:</b> %{customdata[1]:.1f}/100<extra></extra>"
                ),
            )
        )

    fig.update_layout(
        title=dict(
            text="Surface Heat vs. Tree Cover (NDVI)",
            font=dict(color="#f4f6fb", size=15, family="Inter, sans-serif"),
            x=0.0,
        ),
        margin=dict(l=12, r=14, t=44, b=16),
        height=320,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(11,15,23,0.55)",
        xaxis=dict(
            title=dict(text="Tree Cover (NDVI)", font=dict(color="#98a2b3", size=12)),
            tickfont=dict(color="#98a2b3", size=11),
            gridcolor="rgba(255,255,255,0.06)",
            zeroline=False,
        ),
        yaxis=dict(
            title=dict(text="Surface Temp (°C)", font=dict(color="#98a2b3", size=12)),
            tickfont=dict(color="#98a2b3", size=11),
            gridcolor="rgba(255,255,255,0.06)",
            zeroline=False,
        ),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.01,
            xanchor="right",
            x=1.0,
            font=dict(color="#cbd3e1", size=11),
            bgcolor="rgba(0,0,0,0)",
        ),
    )
    return fig


def _build_simulator_chart(
    curr_avg: float,
    proj_avg: float,
    curr_hot: float,
    proj_hot: float,
) -> go.Figure:
    labels = ["City Average", "Hottest Zones (Top 1%)"]
    fig = go.Figure(
        data=[
            go.Bar(
                name="Current",
                y=labels,
                x=[curr_avg, curr_hot],
                orientation="h",
                marker=dict(color=["#ff8a3d", "#e53935"], line=dict(width=0)),
                text=[f"{curr_avg:.1f} °C", f"{curr_hot:.1f} °C"],
                textposition="inside",
                insidetextanchor="end",
                textfont=dict(color="#ffffff", size=12, family="Inter, sans-serif"),
                hovertemplate="<b>%{y} (Current)</b>: %{x:.1f} °C<extra></extra>",
            ),
            go.Bar(
                name="After Planting",
                y=labels,
                x=[proj_avg, proj_hot],
                orientation="h",
                marker=dict(color=["#38bdf8", "#4ade80"], line=dict(width=0)),
                text=[f"{proj_avg:.1f} °C", f"{proj_hot:.1f} °C"],
                textposition="inside",
                insidetextanchor="end",
                textfont=dict(color="#07111a", size=12, family="Inter, sans-serif"),
                hovertemplate="<b>%{y} (Projected)</b>: %{x:.1f} °C<extra></extra>",
            ),
        ]
    )
    min_x = max(0.0, min(proj_avg, curr_avg) - 4.0)
    max_x = max(curr_hot, proj_hot) + 1.5
    fig.update_layout(
        barmode="group",
        bargap=0.28,
        bargroupgap=0.14,
        height=205,
        margin=dict(l=12, r=18, t=30, b=14),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(11,15,23,0.55)",
        xaxis=dict(
            range=[min_x, max_x],
            title=dict(text="Surface Temperature (°C)", font=dict(color="#98a2b3", size=11)),
            tickfont=dict(color="#98a2b3", size=11),
            gridcolor="rgba(255,255,255,0.06)",
        ),
        yaxis=dict(
            tickfont=dict(color="#e2e8f0", size=12),
            autorange="reversed",
        ),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1.0,
            font=dict(color="#cbd3e1", size=11),
            bgcolor="rgba(0,0,0,0)",
        ),
    )
    return fig


def render_analytics_section(result: dict[str, Any]) -> None:
    sample_df: pd.DataFrame = result.get("sample_df", pd.DataFrame())
    if sample_df.empty:
        return

    cooling_per_01, r2, is_measured = _estimate_cooling_slope(sample_df)
    if is_measured:
        insight_text = (
            f"Measured trend: every <strong>+0.10 NDVI</strong> of extra tree cover aligns with "
            f"<strong>~{cooling_per_01:.1f} °C cooler</strong> surfaces in {result['city']} (R² = {r2:.2f})"
        )
    else:
        insight_text = (
            f"Sampled {len(sample_df):,} land zones across {result['city']}'s 10 km radius "
            "to map heat spread and vegetation overlap"
        )

    _render_html('<div id="section-analytics" class="scroll-anchor"></div>')
    with st.container(border=True):
        _render_html(
            f"""
            <div class="section-title">Heat &amp; Tree Cover Analytics</div>
            <div class="section-sub">
                See how temperatures are spread across {result['city']} and how strongly greenery cools nearby streets. Gold stars mark your Top 10 planting spots.
            </div>
            <div class="insight-pill">📉 {insight_text}</div>
            """
        )

        hist_col, scatter_col = st.columns(2, gap="medium")
        with hist_col:
            hist_fig = _build_temp_histogram(sample_df, result["p5"], result["p95"], result["avg_temp"])
            st.plotly_chart(hist_fig, use_container_width=True, config={"displayModeBar": False})
        with scatter_col:
            scatter_fig = _build_heat_ndvi_scatter(sample_df, result["top_spots"])
            st.plotly_chart(scatter_fig, use_container_width=True, config={"displayModeBar": False})


def render_cooling_simulator(result: dict[str, Any]) -> None:
    sample_df: pd.DataFrame = result.get("sample_df", pd.DataFrame())
    cooling_per_01, _, is_measured = _estimate_cooling_slope(sample_df)

    _render_html('<div id="section-simulator" class="scroll-anchor"></div>')
    with st.container(border=True):
        _render_html(
            f"""
            <div class="section-title">Tree Planting Cooling Simulator</div>
            <div class="section-sub">
                Adjust the sliders to explore a what-if greening scenario for {result['city']}'s hottest low-tree zones. Updates live using this city's satellite data.
            </div>
            """
        )

        s_col1, s_col2 = st.columns(2, gap="large")
        with s_col1:
            ndvi_boost = st.slider(
                "Target greenery boost (+NDVI in planted areas)",
                min_value=0.05,
                max_value=0.30,
                value=0.15,
                step=0.05,
                format="+%.2f",
                key=f"sim_ndvi_{result['city']}",
            )
            if ndvi_boost <= 0.10:
                stage_label = "🌱 Light street & median trees"
            elif ndvi_boost <= 0.15:
                stage_label = "🌿 Shaded avenues & pocket parks"
            elif ndvi_boost <= 0.25:
                stage_label = "🌳 Continuous canopy & mini-forests"
            else:
                stage_label = "🌲 Dense urban park canopy"
            _render_html(f'<div class="sim-stage-badge">{stage_label}</div>')

        with s_col2:
            share_pct = st.slider(
                "Low-tree land converted to green cover (%)",
                min_value=10,
                max_value=60,
                value=25,
                step=5,
                format="%d%%",
                key=f"sim_share_{result['city']}",
            )
            low_land_fraction = max(0.01, float(result["low_tree_pct"]) / 100.0)
            radius_km = float(result.get("radius_km", STUDY_RADIUS_M / 1000.0))
            cell_km = float(result.get("sample_scale", 420)) / 1000.0
            circle_area_km2 = math.pi * (radius_km ** 2)
            # Estimate total land area from sampled points using exact grid cell size
            est_land_km2 = (
                float(len(sample_df)) * (cell_km * cell_km)
                if not sample_df.empty
                else circle_area_km2
            )
            est_land_km2 = min(est_land_km2, circle_area_km2)
            target_area_km2 = est_land_km2 * low_land_fraction * (share_pct / 100.0)
            _render_html(
                f'<div class="sim-stage-badge">📍 ~{target_area_km2:.1f} km² of priority land</div>'
            )

        hotspot_drop = (ndvi_boost / 0.10) * cooling_per_01
        city_drop = hotspot_drop * low_land_fraction * (share_pct / 100.0)
        proj_hot = max(result["p5"], result["p99"] - hotspot_drop)
        proj_avg = max(result["p5"], result["avg_temp"] - city_drop)

        # Rough canopy equivalent: scale tree density with target NDVI boost (~100–350 trees/ha equivalent)
        trees_per_km2 = 40_000 * (ndvi_boost / 0.30)
        est_trees = int(round((target_area_km2 * trees_per_km2) / 500.0) * 500)
        est_trees = max(500, est_trees)

        _render_html(
            f"""
            <div class="sim-grid">
                <div class="sim-card" style="--sim-accent: linear-gradient(90deg, #38bdf8, #4ade80);">
                    <div class="sim-label">Hotspot Surface Cooling</div>
                    <div class="sim-value sim-value-cool">-{hotspot_drop:.1f} °C</div>
                    <div class="sim-sub">{result['p99']:.1f} °C &rarr; <strong>{proj_hot:.1f} °C</strong> in planted hotspots</div>
                </div>
                <div class="sim-card" style="--sim-accent: linear-gradient(90deg, #ff9a44, #38bdf8);">
                    <div class="sim-label">Projected City Average</div>
                    <div class="sim-value">{proj_avg:.1f} °C</div>
                    <div class="sim-sub"><strong>-{city_drop:.1f} °C</strong> average drop across {result['city']}</div>
                </div>
                <div class="sim-card" style="--sim-accent: linear-gradient(90deg, #4ade80, #16a34a);">
                    <div class="sim-label">Estimated Trees Needed</div>
                    <div class="sim-value">~{est_trees:,}</div>
                    <div class="sim-sub">Spread across ~{target_area_km2:.1f} km² of bare/low-tree land</div>
                </div>
            </div>
            """
        )

        sim_fig = _build_simulator_chart(result["avg_temp"], proj_avg, result["p99"], proj_hot)
        st.plotly_chart(sim_fig, use_container_width=True, config={"displayModeBar": False})

        slope_basis = (
            f"{result['city']}'s measured satellite cooling rate (~{cooling_per_01:.1f} °C per +0.10 NDVI)"
            if is_measured
            else f"a conservative urban forestry benchmark (~{cooling_per_01:.1f} °C per +0.10 NDVI)"
        )
        _render_html(
            f'<div class="sim-note">'
            f"Note: Planning estimate based on {slope_basis}. Real-world cooling varies by tree species, "
            "irrigation, street width, and building shade."
            "</div>"
        )


# ---------------------------------------------------------------------------
# New Feature Sections: Zones, Trend, Comparison, Species Guide & Report
# ---------------------------------------------------------------------------
def _build_zones_radar_chart(zones_df: pd.DataFrame) -> go.Figure:
    """Radar chart comparing average surface temperature across compass sectors."""
    dirs = zones_df["Zone"].tolist()
    temps = zones_df["Avg Temp (°C)"].tolist()
    # Close the loop cleanly when at least 3 zones exist
    if len(dirs) >= 3:
        dirs = dirs + [dirs[0]]
        temps = temps + [temps[0]]
    min_r = max(0.0, float(zones_df["Avg Temp (°C)"].min()) - 2.5)
    max_r = float(zones_df["Avg Temp (°C)"].max()) + 1.0

    fig = go.Figure(
        data=[
            go.Scatterpolar(
                r=temps,
                theta=dirs,
                fill="toself",
                fillcolor="rgba(255, 107, 53, 0.22)",
                line=dict(color="#ff7a33", width=2.5),
                marker=dict(size=7, color="#ff5722", line=dict(color="#ffffff", width=1)),
                hovertemplate="<b>%{theta}</b><br>Avg Temp: %{r:.1f} °C<extra></extra>",
            )
        ]
    )
    fig.update_layout(
        title=dict(
            text="Heat by Direction (°C)",
            font=dict(color="#f4f6fb", size=14, family="Inter, sans-serif"),
            x=0.0,
        ),
        height=300,
        margin=dict(l=28, r=28, t=44, b=24),
        paper_bgcolor="rgba(0,0,0,0)",
        polar=dict(
            bgcolor="rgba(11,15,23,0.55)",
            radialaxis=dict(
                range=[min_r, max_r],
                tickfont=dict(color="#98a2b3", size=10),
                gridcolor="rgba(255,255,255,0.08)",
            ),
            angularaxis=dict(
                tickfont=dict(color="#e2e8f0", size=12),
                gridcolor="rgba(255,255,255,0.08)",
            ),
        ),
        showlegend=False,
    )
    return fig


def _build_zones_veg_chart(zones_df: pd.DataFrame) -> go.Figure:
    """Horizontal bar chart of low tree cover % per compass sector."""
    ordered = zones_df.sort_values("Low Tree (%)", ascending=True)
    vals = ordered["Low Tree (%)"].tolist()
    max_v = max(vals) if vals else 1.0
    colors = ["#dc2626" if v >= max_v - 0.01 else "#ff8a3d" for v in vals]

    fig = go.Figure(
        data=[
            go.Bar(
                y=ordered["Zone"],
                x=vals,
                orientation="h",
                marker=dict(color=colors, line=dict(width=0)),
                text=[f"{v:.1f}%" for v in vals],
                textposition="outside",
                textfont=dict(color="#e2e8f0", size=11, family="Inter, sans-serif"),
                hovertemplate="<b>%{y}</b>: %{x:.1f}% low tree cover<extra></extra>",
            )
        ]
    )
    fig.update_layout(
        title=dict(
            text="Low Tree Cover Share by Zone (%)",
            font=dict(color="#f4f6fb", size=14, family="Inter, sans-serif"),
            x=0.0,
        ),
        height=300,
        margin=dict(l=12, r=42, t=44, b=18),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(11,15,23,0.55)",
        xaxis=dict(
            range=[0, min(100, max_v * 1.25 + 5)],
            tickfont=dict(color="#98a2b3", size=11),
            gridcolor="rgba(255,255,255,0.06)",
        ),
        yaxis=dict(tickfont=dict(color="#e2e8f0", size=12)),
        showlegend=False,
    )
    return fig


def render_compass_zones(result: dict[str, Any], zones_df: pd.DataFrame) -> None:
    if zones_df.empty:
        return

    hottest_idx = int(zones_df["Avg Temp (°C)"].idxmax())
    hottest = zones_df.loc[hottest_idx]
    coolest_idx = int(zones_df["Avg Temp (°C)"].idxmin())
    coolest = zones_df.loc[coolest_idx]
    radius_km = int(result.get("radius_km", 10))

    cards_html = []
    for idx, row in zones_df.iterrows():
        is_hot = idx == hottest_idx
        cls = "zone-card zone-card-hot" if is_hot else "zone-card"
        badge = '<div class="zone-badge-hot">Hottest Zone</div>' if is_hot else ""
        cards_html.append(
            f'<div class="{cls}">'
            f'<div class="zone-dir">{row["Zone"]}</div>'
            f'<div class="zone-temp">{row["Avg Temp (°C)"]:.1f} °C</div>'
            f'<div class="zone-sub">{row["Low Tree (%)"]:.0f}% low tree &middot; NDVI {row["Avg NDVI"]:.2f}</div>'
            f"{badge}"
            f"</div>"
        )

    _render_html('<div id="section-zones" class="scroll-anchor"></div>')
    with st.container(border=True):
        _render_html(
            f"""
            <div class="section-title">Compass Zone Breakdown</div>
            <div class="section-sub">
                Splits the {radius_km} km circle around {html_lib.escape(result['city'])} into 5 sectors so you can instantly spot which side needs cooling first.
            </div>
            <div class="insight-pill">
                🧭 <strong>{hottest['Zone']}</strong> is hottest ({hottest['Avg Temp (°C)']:.1f} °C, {hottest['Low Tree (%)']:.1f}% low tree cover) &mdash;
                <strong>{hottest['Avg Temp (°C)'] - coolest['Avg Temp (°C)']:.1f} °C warmer</strong> than {coolest['Zone']}.
            </div>
            <div class="zone-grid">{''.join(cards_html)}</div>
            """
        )

        z_col1, z_col2 = st.columns(2, gap="medium")
        with z_col1:
            st.plotly_chart(_build_zones_radar_chart(zones_df), use_container_width=True, config={"displayModeBar": False})
        with z_col2:
            st.plotly_chart(_build_zones_veg_chart(zones_df), use_container_width=True, config={"displayModeBar": False})


def _build_trend_chart(trend_df: pd.DataFrame) -> go.Figure:
    """Dual-axis historical summer trend: Avg/p95 surface temp & low tree cover %."""
    years = trend_df["Year"].astype(str).tolist()
    fig = go.Figure()

    if trend_df["Hotspot p95 (°C)"].notna().any():
        fig.add_trace(
            go.Scatter(
                x=years,
                y=trend_df["Hotspot p95 (°C)"],
                mode="lines+markers",
                name="Hotspot p95 (°C)",
                line=dict(color="#e53935", width=2.4, dash="dot"),
                marker=dict(size=7, color="#e53935"),
                hovertemplate="<b>%{x}</b> · Hotspot p95: %{y:.1f} °C<extra></extra>",
            )
        )

    fig.add_trace(
        go.Scatter(
            x=years,
            y=trend_df["Avg Temp (°C)"],
            mode="lines+markers",
            name="Avg Surface Temp (°C)",
            line=dict(color="#ff8a3d", width=3.0),
            marker=dict(size=8, color="#ff8a3d", line=dict(color="#ffffff", width=1.2)),
            hovertemplate="<b>%{x}</b> · Avg Temp: %{y:.1f} °C<extra></extra>",
        )
    )

    if trend_df["Low Tree Cover (%)"].notna().any():
        fig.add_trace(
            go.Scatter(
                x=years,
                y=trend_df["Low Tree Cover (%)"],
                mode="lines+markers",
                name="Low Tree Cover (%)",
                yaxis="y2",
                line=dict(color="#4ade80", width=2.4),
                marker=dict(size=7, color="#4ade80"),
                hovertemplate="<b>%{x}</b> · Low Tree Cover: %{y:.1f}%<extra></extra>",
            )
        )

    fig.update_layout(
        height=320,
        margin=dict(l=12, r=18, t=38, b=16),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(11,15,23,0.55)",
        xaxis=dict(
            title=dict(text="Summer Season (Mar–May)", font=dict(color="#98a2b3", size=12)),
            tickfont=dict(color="#e2e8f0", size=12),
            gridcolor="rgba(255,255,255,0.06)",
        ),
        yaxis=dict(
            title=dict(text="Surface Temp (°C)", font=dict(color="#ff9a62", size=12)),
            tickfont=dict(color="#ffbe94", size=11),
            gridcolor="rgba(255,255,255,0.06)",
        ),
        yaxis2=dict(
            title=dict(text="Low Tree Cover (%)", font=dict(color="#4ade80", size=12)),
            tickfont=dict(color="#86efac", size=11),
            overlaying="y",
            side="right",
            showgrid=False,
        ),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1.0,
            font=dict(color="#cbd3e1", size=11),
            bgcolor="rgba(0,0,0,0)",
        ),
    )
    return fig


def render_historical_trend(result: dict[str, Any]) -> pd.DataFrame | None:
    trend_key = f"trend_loaded_{result['city']}_{result['lat']:.4f}_{result['lon']:.4f}_{result['radius_m']}"

    _render_html('<div id="section-trend" class="scroll-anchor"></div>')
    with st.container(border=True):
        t_head, t_btn_col = st.columns([2.6, 1.1], vertical_alignment="center")
        with t_head:
            _render_html(
                f"""
                <div class="section-title">5-Year Summer Heat Trend</div>
                <div class="section-sub">
                    Compare how {html_lib.escape(result['city'])}'s summer temperatures and low-greenery share shifted across the last 5 summers (Mar–May).
                </div>
                """
            )
        with t_btn_col:
            btn_label = "Refresh 5-Year Trend" if st.session_state.get(trend_key) else "Load 5-Year Trend"
            if st.button(btn_label, type="secondary", use_container_width=True, key=f"btn_{trend_key}"):
                st.session_state[trend_key] = True

        if not st.session_state.get(trend_key):
            _render_html(
                '<div class="sim-note">'
                "Loaded on demand so your initial map opens fast. Click <strong>Load 5-Year Trend</strong> "
                "to pull 5 summers of satellite history in a single Earth Engine query (cached for 1 hour)."
                "</div>"
            )
            return None

        try:
            with st.spinner(f"Fetching 5 summers of Landsat & Sentinel-2 data for {result['city']}..."):
                trend_df = compute_historical_trend(
                    result["city"], result["lat"], result["lon"], result["radius_m"], num_years=5
                )
        except Exception as exc:
            st.warning(f"Could not load historical trend right now: {exc}")
            return None

        if trend_df.empty or len(trend_df) < 2:
            st.info("Not enough clear summer scenes were available across the last 5 years to chart a trend.")
            return None

        first_row = trend_df.iloc[0]
        last_row = trend_df.iloc[-1]
        temp_delta = float(last_row["Avg Temp (°C)"]) - float(first_row["Avg Temp (°C)"])
        delta_word = "warmer" if temp_delta > 0.2 else ("cooler" if temp_delta < -0.2 else "nearly unchanged")
        sign = "+" if temp_delta > 0 else ""

        _render_html(
            f'<div class="insight-pill">'
            f"📈 {int(first_row['Year'])} &rarr; {int(last_row['Year'])}: "
            f"<strong>{sign}{temp_delta:.1f} °C ({delta_word})</strong> average summer surface temperature"
            f"</div>"
        )
        st.plotly_chart(_build_trend_chart(trend_df), use_container_width=True, config={"displayModeBar": False})
        return trend_df


def _build_comparison_chart(res_a: dict[str, Any], res_b: dict[str, Any]) -> go.Figure:
    """Overlaid normalized temperature distributions for two cities."""
    fig = go.Figure()
    df_a = res_a.get("sample_df", pd.DataFrame())
    df_b = res_b.get("sample_df", pd.DataFrame())
    if not df_a.empty:
        fig.add_trace(
            go.Histogram(
                x=df_a["temp"],
                histnorm="percent",
                nbinsx=20,
                name=res_a["city"],
                marker=dict(color="rgba(255, 112, 48, 0.58)", line=dict(color="#ff8a3d", width=1)),
                hovertemplate=f"<b>{res_a['city']}</b><br>%{{x:.1f}} °C: %{{y:.1f}}%<extra></extra>",
            )
        )
    if not df_b.empty:
        fig.add_trace(
            go.Histogram(
                x=df_b["temp"],
                histnorm="percent",
                nbinsx=20,
                name=res_b["city"],
                marker=dict(color="rgba(56, 189, 248, 0.52)", line=dict(color="#67e8f9", width=1)),
                hovertemplate=f"<b>{res_b['city']}</b><br>%{{x:.1f}} °C: %{{y:.1f}}%<extra></extra>",
            )
        )
    fig.update_layout(
        barmode="overlay",
        height=290,
        title=dict(
            text="Temperature Distribution Comparison (% of City Area)",
            font=dict(color="#f4f6fb", size=14, family="Inter, sans-serif"),
            x=0.0,
        ),
        margin=dict(l=12, r=14, t=42, b=16),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(11,15,23,0.55)",
        xaxis=dict(
            title=dict(text="Surface Temperature (°C)", font=dict(color="#98a2b3", size=12)),
            tickfont=dict(color="#98a2b3", size=11),
            gridcolor="rgba(255,255,255,0.06)",
        ),
        yaxis=dict(
            title=dict(text="% of Sampled Area", font=dict(color="#98a2b3", size=12)),
            tickfont=dict(color="#98a2b3", size=11),
            gridcolor="rgba(255,255,255,0.06)",
        ),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1.0,
            font=dict(color="#cbd3e1", size=12),
            bgcolor="rgba(0,0,0,0)",
        ),
    )
    return fig


def render_city_comparison(result: dict[str, Any]) -> None:
    _render_html('<div id="section-compare" class="scroll-anchor"></div>')
    with st.container(border=True):
        _render_html(
            f"""
            <div class="section-title">Side-by-Side City Comparison</div>
            <div class="section-sub">
                Compare <strong>{html_lib.escape(result['city'])}</strong> against another city across the same {result['radius_km']} km radius.
            </div>
            """
        )

        choices = [c for c in CITIES.keys() if c != result["city"]]
        default_other = "Nagpur" if result["city"] != "Nagpur" else "Mumbai"
        def_idx = choices.index(default_other) if default_other in choices else 0

        c_sel, c_btn, _ = st.columns([1.8, 1.1, 1.8], vertical_alignment="center")
        with c_sel:
            other_city = st.selectbox(
                "Compare with",
                options=choices,
                index=def_idx,
                label_visibility="collapsed",
                key=f"cmp_select_{result['city']}",
            )
        active_key = f"cmp_active_{result['city']}_{result['radius_m']}"
        with c_btn:
            if st.button("Compare Cities", type="primary", use_container_width=True, key=f"cmp_btn_{result['city']}"):
                st.session_state[active_key] = other_city

        chosen_compare = st.session_state.get(active_key)
        if not chosen_compare or chosen_compare == result["city"]:
            _render_html(
                '<div class="sim-note">'
                "Pick a second city and click <strong>Compare Cities</strong> to load side-by-side metrics and overlaid temperature curves."
                "</div>"
            )
            return

        oc = CITIES[chosen_compare]
        try:
            with st.spinner(f"Loading {chosen_compare} ({result['radius_km']} km radius) for comparison..."):
                other_res = analyze_city(chosen_compare, oc["lat"], oc["lon"], result["radius_m"])
        except Exception as exc:
            st.warning(f"Could not compare with {chosen_compare}: {exc}")
            return

        slope_a, _, _ = _estimate_cooling_slope(result.get("sample_df", pd.DataFrame()))
        slope_b, _, _ = _estimate_cooling_slope(other_res.get("sample_df", pd.DataFrame()))

        def _delta_str(a: float, b: float, unit: str, lower_better: bool = True) -> str:
            diff = a - b
            if abs(diff) < 0.05:
                return "Nearly identical"
            if lower_better:
                winner = result["city"] if diff < 0 else other_res["city"]
                adj = "cooler" if unit == "°C" else "greener"
                return f"{winner} is {abs(diff):.1f}{unit} {adj}"
            winner = result["city"] if diff > 0 else other_res["city"]
            return f"{winner} cools {abs(diff):.1f}{unit} more"

        _render_html(
            f"""
            <div class="cmp-grid">
                <div class="cmp-card">
                    <div class="cmp-label">Average Temp</div>
                    <div class="cmp-vals"><span class="cmp-a">{result['avg_temp']:.1f}°C</span> vs <span class="cmp-b">{other_res['avg_temp']:.1f}°C</span></div>
                    <div class="cmp-delta">{_delta_str(result['avg_temp'], other_res['avg_temp'], '°C')}</div>
                </div>
                <div class="cmp-card">
                    <div class="cmp-label">Hottest Zone (p99)</div>
                    <div class="cmp-vals"><span class="cmp-a">{result['p99']:.1f}°C</span> vs <span class="cmp-b">{other_res['p99']:.1f}°C</span></div>
                    <div class="cmp-delta">{_delta_str(result['p99'], other_res['p99'], '°C')}</div>
                </div>
                <div class="cmp-card">
                    <div class="cmp-label">Low Tree Cover</div>
                    <div class="cmp-vals"><span class="cmp-a">{result['low_tree_pct']:.1f}%</span> vs <span class="cmp-b">{other_res['low_tree_pct']:.1f}%</span></div>
                    <div class="cmp-delta">{_delta_str(result['low_tree_pct'], other_res['low_tree_pct'], '%')}</div>
                </div>
                <div class="cmp-card">
                    <div class="cmp-label">Cooling / +0.1 NDVI</div>
                    <div class="cmp-vals"><span class="cmp-a">{slope_a:.1f}°C</span> vs <span class="cmp-b">{slope_b:.1f}°C</span></div>
                    <div class="cmp-delta">{_delta_str(slope_a, slope_b, '°C', lower_better=False)}</div>
                </div>
            </div>
            """
        )
        st.plotly_chart(
            _build_comparison_chart(result, other_res),
            use_container_width=True,
            config={"displayModeBar": False},
        )


def render_species_guide(city_name: str) -> None:
    cards = []
    for tree in NATIVE_TREES:
        cards.append(
            f'<div class="species-card">'
            f'<div class="species-head">'
            f'<div class="species-icon">{tree["icon"]}</div>'
            f'<div><div class="species-name">{tree["name"]}</div>'
            f'<div class="species-bot">{tree["botanical"]}</div></div>'
            f"</div>"
            f'<div class="species-tags">'
            f'<span class="species-tag species-tag-green">Cooling: {tree["cooling"]}</span>'
            f'<span class="species-tag">Water: {tree["water_need"]}</span>'
            f'<span class="species-tag">Canopy: {tree["canopy"]}</span>'
            f"</div>"
            f'<div class="species-note"><strong>Best for:</strong> {tree["best_for"]}. {tree["note"]}</div>'
            f"</div>"
        )

    _render_html('<div id="section-species" class="scroll-anchor"></div>')
    with st.container(border=True):
        _render_html(
            f"""
            <div class="section-title">Recommended Native Tree Species</div>
            <div class="section-sub">
                Climate-resilient Maharashtra shade trees matched to heat intensity, available road width, and watering needs in {html_lib.escape(city_name)}.
            </div>
            <div class="species-grid">{''.join(cards)}</div>
            """
        )


def _generate_html_report(
    result: dict[str, Any],
    zones_df: pd.DataFrame,
    trend_df: pd.DataFrame | None = None,
) -> str:
    """Create a standalone printable HTML report (Save as PDF via browser print)."""
    city_esc = html_lib.escape(str(result["city"]))
    date_esc = html_lib.escape(str(result["date_label"]))
    radius_km = int(result.get("radius_km", 10))
    generated_on = date.today().strftime("%B %d, %Y")

    spots_rows = []
    spots_df: pd.DataFrame = result.get("top_spots", pd.DataFrame())
    for _, r in spots_df.iterrows():
        trees = html_lib.escape(str(r.get("Recommended Trees", "Neem, Karanj")))
        spots_rows.append(
            f"<tr>"
            f"<td>#{int(r['Rank'])}</td>"
            f"<td><strong>{float(r['Priority Score']):.1f}</strong></td>"
            f"<td>{float(r['Temp (°C)']):.1f} °C</td>"
            f"<td>{float(r['NDVI']):.2f}</td>"
            f"<td>{trees}</td>"
            f"<td>{float(r['Latitude']):.4f}° N, {float(r['Longitude']):.4f}° E</td>"
            f'<td><a href="{html_lib.escape(str(r["Maps URL"]))}" target="_blank">Open Map</a></td>'
            f"</tr>"
        )

    zone_rows = []
    for _, z in zones_df.iterrows():
        zone_rows.append(
            f"<tr><td><strong>{html_lib.escape(str(z['Zone']))}</strong></td>"
            f"<td>{float(z['Avg Temp (°C)']):.1f} °C</td>"
            f"<td>{float(z['Low Tree (%)']):.1f}%</td>"
            f"<td>{float(z['Avg NDVI']):.2f}</td></tr>"
        )

    trend_section = ""
    if trend_df is not None and not trend_df.empty:
        t_rows = "".join(
            f"<tr><td>{int(t['Year'])}</td>"
            f"<td>{float(t['Avg Temp (°C)']):.1f} °C</td>"
            f"<td>{f'{float(t['Hotspot p95 (°C)']):.1f} °C' if pd.notna(t['Hotspot p95 (°C)']) else '—'}</td>"
            f"<td>{f'{float(t['Low Tree Cover (%)']):.1f}%' if pd.notna(t['Low Tree Cover (%)']) else '—'}</td></tr>"
            for _, t in trend_df.iterrows()
        )
        trend_section = (
            '<div class="card"><h2>5-Year Summer Heat Trend</h2>'
            "<table><thead><tr><th>Year</th><th>Avg Temp</th><th>Hotspot p95</th><th>Low Tree Cover</th></tr></thead>"
            f"<tbody>{t_rows}</tbody></table></div>"
        )

    species_rows = "".join(
        f"<tr><td><strong>{html_lib.escape(t['name'])}</strong> <em>({html_lib.escape(t['botanical'])})</em></td>"
        f"<td>{html_lib.escape(t['cooling'])}</td>"
        f"<td>{html_lib.escape(t['water_need'])}</td>"
        f"<td>{html_lib.escape(t['best_for'])}</td></tr>"
        for t in NATIVE_TREES
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>Heat Island Report — {city_esc}</title>
<style>
  body {{
    font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    background: #0b0f17; color: #f4f6fb; margin: 0; padding: 32px 18px; line-height: 1.5;
  }}
  .wrap {{ max-width: 960px; margin: 0 auto; }}
  .hero {{
    background: linear-gradient(135deg, rgba(255,138,61,0.18), rgba(229,57,53,0.14));
    border: 1px solid rgba(255,138,61,0.35); border-radius: 18px; padding: 24px 28px; margin-bottom: 20px;
    display: flex; justify-content: space-between; align-items: center; gap: 16px; flex-wrap: wrap;
  }}
  h1 {{ margin: 0 0 6px 0; font-size: 28px; letter-spacing: -0.02em; }}
  h2 {{ margin: 0 0 12px 0; font-size: 18px; }}
  .meta {{ color: #cbd3e1; font-size: 13px; }}
  .print-btn {{
    background: linear-gradient(135deg, #ff8a3d, #e53935); color: #fff; border: none;
    padding: 10px 18px; border-radius: 10px; font-weight: 700; cursor: pointer; font-size: 13px;
  }}
  .kpis {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; margin-bottom: 20px; }}
  .kpi {{
    background: #131926; border: 1px solid rgba(255,255,255,0.10); border-radius: 14px; padding: 16px 18px;
  }}
  .kpi-label {{ font-size: 11px; text-transform: uppercase; letter-spacing: 0.06em; color: #98a2b3; font-weight: 700; }}
  .kpi-val {{ font-size: 30px; font-weight: 800; margin: 6px 0 4px 0; }}
  .kpi-sub {{ font-size: 12px; color: #98a2b3; }}
  .card {{
    background: #131926; border: 1px solid rgba(255,255,255,0.10); border-radius: 14px;
    padding: 18px 20px; margin-bottom: 18px; overflow-x: auto;
  }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
  th {{ text-align: left; padding: 9px 10px; border-bottom: 1px solid rgba(255,255,255,0.14); color: #98a2b3; font-size: 11px; text-transform: uppercase; }}
  td {{ padding: 9px 10px; border-bottom: 1px solid rgba(255,255,255,0.06); }}
  a {{ color: #ff9a62; text-decoration: none; font-weight: 600; }}
  .foot {{ text-align: center; color: #6f7a8e; font-size: 12px; margin-top: 22px; }}
  @media print {{
    body {{ background: #ffffff; color: #111827; padding: 12px; }}
    .hero, .kpi, .card {{ background: #ffffff; border-color: #d1d5db; }}
    .meta, .kpi-label, .kpi-sub, th, .foot {{ color: #4b5563; }}
    td, th {{ border-color: #e5e7eb; }}
    .print-btn {{ display: none; }}
    a {{ color: #c2410c; }}
  }}
</style>
</head>
<body>
<div class="wrap">
  <div class="hero">
    <div>
      <h1>Heat Island Report: {city_esc}</h1>
      <div class="meta">
        {date_esc} &middot; {radius_km} km radius around {result['lat']:.4f}° N, {result['lon']:.4f}° E &middot;
        {result['ls_count']} Landsat 8/9 &amp; {result['s2_count']} Sentinel-2 scenes
      </div>
    </div>
    <button class="print-btn" onclick="window.print()">Print / Save PDF</button>
  </div>

  <div class="kpis">
    <div class="kpi">
      <div class="kpi-label">Average Surface Temp</div>
      <div class="kpi-val">{result['avg_temp']:.1f} °C</div>
      <div class="kpi-sub">Adaptive range: {result['p5']:.1f}–{result['p95']:.1f} °C</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">Hottest Zone (99th pct)</div>
      <div class="kpi-val">{result['p99']:.1f} °C</div>
      <div class="kpi-sub">Red on map marks &ge; {result['p95']:.1f} °C</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">Low Tree Cover Area</div>
      <div class="kpi-val">{result['low_tree_pct']:.1f}%</div>
      <div class="kpi-sub">Land with NDVI below {LOW_NDVI_THRESHOLD:.2f}</div>
    </div>
  </div>

  <div class="card">
    <h2>Top 10 Places to Plant Trees</h2>
    <table>
      <thead><tr><th>Rank</th><th>Score</th><th>Temp</th><th>NDVI</th><th>Suggested Trees</th><th>Coordinates</th><th>Map</th></tr></thead>
      <tbody>{''.join(spots_rows)}</tbody>
    </table>
  </div>

  <div class="card">
    <h2>Compass Zone Breakdown</h2>
    <table>
      <thead><tr><th>Zone</th><th>Avg Temp</th><th>Low Tree Cover</th><th>Avg NDVI</th></tr></thead>
      <tbody>{''.join(zone_rows)}</tbody>
    </table>
  </div>

  {trend_section}

  <div class="card">
    <h2>Recommended Native Maharashtra Trees</h2>
    <table>
      <thead><tr><th>Species</th><th>Cooling</th><th>Water Need</th><th>Best For</th></tr></thead>
      <tbody>{species_rows}</tbody>
    </table>
  </div>

  <div class="foot">
    Generated on {generated_on} by Heat Island &middot; Satellite data via Google Earth Engine (Landsat 8/9 &amp; Sentinel-2)
  </div>
</div>
</body>
</html>"""


# ---------------------------------------------------------------------------
# UI Helpers
# ---------------------------------------------------------------------------
def _render_html(html: str) -> None:
    """Render raw HTML safely in Streamlit without triggering code-block parsing."""
    cleaned = "\n".join(line.lstrip() for line in html.splitlines() if line.strip())
    st.markdown(cleaned, unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# UI Renderers
# ---------------------------------------------------------------------------
def render_landing() -> None:
    _render_html(
        """
        <div class="hero-wrap">
            <div class="eyebrow">
                <span class="eyebrow-dot"></span>
                Satellite Heat &amp; Greenery Explorer &middot; Maharashtra &amp; Beyond
            </div>
            <h1 class="hero-title"><span class="gradient-text">Heat Island</span></h1>
            <p class="hero-tagline">
                Find the hottest streets in your city and where trees should go first
            </p>
        </div>
        """
    )

    _, center_col, _ = st.columns([0.85, 2.2, 0.85])
    with center_col:
        with st.container(border=True):
            mode = st.radio(
                "Location mode",
                options=["Preset city", "Custom coordinates"],
                horizontal=True,
                label_visibility="collapsed",
                key="landing_mode",
            )

            default_city = st.session_state.get("selected_city", "Nashik")
            city_names = list(CITIES.keys())
            city_index = city_names.index(default_city) if default_city in city_names else 0
            default_rad = int(st.session_state.get("location_radius_km", 10))
            rad_choices = [5, 10, 15]
            rad_idx = rad_choices.index(default_rad) if default_rad in rad_choices else 1

            custom_name = "Custom Location"
            custom_lat = float(st.session_state.get("location_lat", 19.9975))
            custom_lon = float(st.session_state.get("location_lon", 73.7898))
            chosen_city = default_city

            if mode == "Preset city":
                c_col, r_col = st.columns([2.2, 1.0], vertical_alignment="center")
                with c_col:
                    _render_html('<div class="control-label">Select a city</div>')
                    chosen_city = st.selectbox(
                        "Select a city",
                        options=city_names,
                        index=city_index,
                        label_visibility="collapsed",
                        key="landing_city_select",
                    )
                with r_col:
                    _render_html('<div class="control-label">Radius</div>')
                    radius_km = st.selectbox(
                        "Radius",
                        options=rad_choices,
                        index=rad_idx,
                        format_func=lambda k: f"{k} km",
                        label_visibility="collapsed",
                        key="landing_radius_preset",
                    )
            else:
                n_col, r_col = st.columns([2.2, 1.0], vertical_alignment="center")
                with n_col:
                    custom_name = st.text_input(
                        "Place name",
                        value=st.session_state.get("custom_name_input", "My Area"),
                        placeholder="e.g., Nashik Road, Campus, Ward 12",
                        key="landing_custom_name",
                    ).strip() or "Custom Location"
                with r_col:
                    radius_km = st.selectbox(
                        "Radius",
                        options=rad_choices,
                        index=rad_idx,
                        format_func=lambda k: f"{k} km",
                        key="landing_radius_custom",
                    )
                lat_col, lon_col = st.columns(2)
                with lat_col:
                    custom_lat = st.number_input(
                        "Latitude (°N)",
                        min_value=-90.0,
                        max_value=90.0,
                        value=custom_lat,
                        format="%.5f",
                        key="landing_custom_lat",
                    )
                with lon_col:
                    custom_lon = st.number_input(
                        "Longitude (°E)",
                        min_value=-180.0,
                        max_value=180.0,
                        value=custom_lon,
                        format="%.5f",
                        key="landing_custom_lon",
                    )

            _render_html("<div style='height: 0.45rem'></div>")

            if st.button("Search Heat Map", type="primary", use_container_width=True, key="landing_search_btn"):
                if mode == "Preset city":
                    st.session_state["selected_city"] = chosen_city
                    st.session_state["location_name"] = chosen_city
                    st.session_state["location_lat"] = CITIES[chosen_city]["lat"]
                    st.session_state["location_lon"] = CITIES[chosen_city]["lon"]
                    st.session_state["is_custom_location"] = False
                else:
                    st.session_state["custom_name_input"] = custom_name
                    st.session_state["location_name"] = custom_name
                    st.session_state["location_lat"] = float(custom_lat)
                    st.session_state["location_lon"] = float(custom_lon)
                    st.session_state["is_custom_location"] = True
                st.session_state["location_radius_km"] = int(radius_km)
                st.session_state["view"] = "results"
                st.rerun()

            _render_html(
                '<div class="control-hint">'
                "Powered by Landsat 8/9 thermal &amp; Sentinel-2 satellite imagery &middot; No login required"
                "</div>"
            )

    _render_html(
        """
        <div class="feature-grid">
            <div class="feature-card">
                <div class="feature-icon">🌡️</div>
                <div class="feature-title">Adaptive Heat &amp; Zones</div>
                <div class="feature-desc">
                    Dynamic 5th–95th percentile heat maps with North, South, East, West, and Center sector breakdowns.
                </div>
            </div>
            <div class="feature-card">
                <div class="feature-icon">📊</div>
                <div class="feature-title">Analytics &amp; Simulator</div>
                <div class="feature-desc">
                    Heat-vs-greenery charts, 5-year summer trends, city comparison, and a live tree-planting cooling simulator.
                </div>
            </div>
            <div class="feature-card">
                <div class="feature-icon">🌳</div>
                <div class="feature-title">Spots, Trees &amp; Reports</div>
                <div class="feature-desc">
                    Top 10 planting coordinates paired with native shade trees, CSV export, and printable PDF-ready reports.
                </div>
            </div>
        </div>
        """
    )


def render_top_spots_table(spots_df: pd.DataFrame) -> None:
    if spots_df.empty:
        st.info("No valid land planting candidates were found for this area.")
        return

    rows_html = []
    for _, row in spots_df.iterrows():
        rank = int(row["Rank"])
        score = float(row["Priority Score"])
        temp = float(row["Temp (°C)"])
        ndvi = float(row["NDVI"])
        lat = float(row["Latitude"])
        lon = float(row["Longitude"])
        trees = html_lib.escape(str(row.get("Recommended Trees", "Neem, Karanj")))
        maps_url = html_lib.escape(str(row["Maps URL"]))
        rank_cls = "rank-pill rank-pill-top" if rank <= 3 else "rank-pill"
        bar_width = max(8.0, min(100.0, score))

        rows_html.append(
            f"<tr>"
            f'<td><span class="{rank_cls}">#{rank}</span></td>'
            f'<td><div class="score-cell">'
            f'<div class="score-track"><div class="score-fill" style="width: {bar_width:.1f}%"></div></div>'
            f"<strong>{score:.1f}</strong>"
            f"</div></td>"
            f'<td><span class="temp-chip">{temp:.1f} °C</span></td>'
            f'<td><span class="ndvi-chip">{ndvi:.2f}</span></td>'
            f'<td><span class="tree-chip">{trees}</span></td>'
            f"<td>{lat:.4f}° N</td>"
            f"<td>{lon:.4f}° E</td>"
            f'<td><a class="maps-link" href="{maps_url}" target="_blank">View map &rarr;</a></td>'
            f"</tr>"
        )

    table_html = (
        '<div class="table-wrap">'
        '<table class="priority-table">'
        "<thead><tr>"
        "<th>Rank</th>"
        "<th>Priority Score</th>"
        "<th>Surface Temp</th>"
        "<th>NDVI</th>"
        "<th>Suggested Trees</th>"
        "<th>Latitude</th>"
        "<th>Longitude</th>"
        "<th>Location</th>"
        "</tr></thead>"
        f"<tbody>{''.join(rows_html)}</tbody>"
        "</table></div>"
    )
    _render_html(table_html)


def render_results(
    location_name: str,
    lat: float,
    lon: float,
    radius_km: int = 10,
) -> None:
    city_names = list(CITIES.keys())
    city_index = city_names.index(location_name) if location_name in city_names else 0
    rad_choices = [5, 10, 15]
    rad_idx = rad_choices.index(radius_km) if radius_km in rad_choices else 1
    radius_m = int(radius_km) * 1000

    # Top bar with branding, quick city switch, radius & home button
    brand_col, select_col, rad_col, search_col, home_col = st.columns(
        [1.9, 1.45, 0.85, 0.9, 0.8], vertical_alignment="center"
    )
    with brand_col:
        _render_html('<div class="results-brand"><span class="gradient-text">Heat Island</span></div>')
    with select_col:
        new_city = st.selectbox(
            "City",
            options=city_names,
            index=city_index,
            label_visibility="collapsed",
            key="results_city_select",
        )
    with rad_col:
        new_rad = st.selectbox(
            "Radius",
            options=rad_choices,
            index=rad_idx,
            format_func=lambda k: f"{k} km",
            label_visibility="collapsed",
            key="results_radius_select",
        )
    with search_col:
        if st.button("Search", type="primary", use_container_width=True, key="results_search_btn"):
            st.session_state["selected_city"] = new_city
            st.session_state["location_name"] = new_city
            st.session_state["location_lat"] = CITIES[new_city]["lat"]
            st.session_state["location_lon"] = CITIES[new_city]["lon"]
            st.session_state["is_custom_location"] = False
            st.session_state["location_radius_km"] = int(new_rad)
            st.rerun()
    with home_col:
        if st.button("← Home", type="secondary", use_container_width=True, key="back_home_btn"):
            st.session_state["view"] = "landing"
            st.rerun()

    _render_html("<div style='height: 0.85rem'></div>")

    try:
        with st.spinner(
            f"Analyzing satellite heat & tree cover for {location_name} ({radius_km} km radius)... "
            "Results are cached so repeat searches load instantly."
        ):
            result = analyze_city(location_name, lat, lon, radius_m=radius_m)
    except Exception as exc:
        err_msg = html_lib.escape(str(exc))
        friendly_hint = (
            "Please verify your internet connection and confirm Earth Engine is authenticated "
            f"for project <code>{EE_PROJECT_ID}</code>."
        )
        if "No clear Landsat" in str(exc):
            friendly_hint = "Satellite imagery was too cloudy during the search window. Try another city or radius."
        elif any(k in str(exc).lower() for k in ("not initialized", "credentials", "authorize access", "authenticate")):
            friendly_hint = (
                f"Earth Engine authentication could not be loaded for project <code>{EE_PROJECT_ID}</code>. "
                "<strong>Local:</strong> run <code>earthengine authenticate</code> in your terminal. "
                "<strong>Streamlit Cloud:</strong> add your Google Cloud service account under "
                "<em>Settings &rarr; Secrets</em> as <code>[gcp_service_account]</code>."
            )

        _render_html(
            f"""
            <div class="error-card">
                <div class="error-title">Could not load heat data for {html_lib.escape(location_name)}</div>
                <div class="error-body">
                    {err_msg}<br/><br/>
                    <strong>What to try:</strong> {friendly_hint}
                </div>
            </div>
            """
        )
        c1, c2, _ = st.columns([1, 1, 2.5])
        with c1:
            if st.button("Try Again", type="primary", use_container_width=True):
                analyze_city.clear()
                st.rerun()
        with c2:
            if st.button("Back to Landing Page", type="secondary", use_container_width=True):
                st.session_state["view"] = "landing"
                st.rerun()
        return

    city_esc = html_lib.escape(str(result["city"]))
    fallback_pill = (
        '<span class="meta-pill meta-pill-warn">Using previous summer due to cloud cover</span>'
        if result["used_fallback"]
        else ""
    )
    custom_pill = (
        '<span class="meta-pill">📌 Custom location</span>'
        if st.session_state.get("is_custom_location")
        else ""
    )
    _render_html(
        f"""
        <div id="section-overview" class="scroll-anchor"></div>
        <div class="results-city-title">{city_esc} Urban Heat Profile</div>
        <div class="results-meta">
            <span class="meta-pill">📅 {result['date_label']}</span>
            <span class="meta-pill">📍 {result['lat']:.4f}° N, {result['lon']:.4f}° E ({radius_km} km radius)</span>
            <span class="meta-pill">🛰️ {result['ls_count']} Landsat 8/9 &middot; {result['s2_count']} Sentinel-2 scenes</span>
            {custom_pill}
            {fallback_pill}
        </div>
        <nav class="jump-nav" aria-label="Page sections">
            <a class="jump-pill" href="#section-overview">📊 Overview</a>
            <a class="jump-pill" href="#section-map">🗺️ Map</a>
            <a class="jump-pill" href="#section-zones">🧭 Zones</a>
            <a class="jump-pill" href="#section-analytics">📈 Analytics</a>
            <a class="jump-pill" href="#section-simulator">🌱 Simulator</a>
            <a class="jump-pill" href="#section-compare">⚖️ Compare</a>
            <a class="jump-pill" href="#section-trend">🕒 5-Yr Trend</a>
            <a class="jump-pill" href="#section-top10">📍 Top 10</a>
            <a class="jump-pill" href="#section-species">🌳 Trees</a>
            <a class="jump-pill" href="#section-guide">ℹ️ Guide</a>
        </nav>
        """
    )

    # Three metric cards
    _render_html(
        f"""
        <div class="metric-grid">
            <div class="metric-card" style="--accent: linear-gradient(90deg, #ff9a44, #ff6b35);">
                <div class="metric-top">
                    <span class="metric-label">Average Temperature</span>
                    <span class="metric-badge">🌡️</span>
                </div>
                <div class="metric-value">{result['avg_temp']:.1f} °C</div>
                <div class="metric-sub">
                    Mean land surface temperature across the {radius_km} km circle (typical range {result['p5']:.1f}–{result['p95']:.1f} °C)
                </div>
            </div>
            <div class="metric-card" style="--accent: linear-gradient(90deg, #ff5722, #e53935);">
                <div class="metric-top">
                    <span class="metric-label">Hottest Area Temperature</span>
                    <span class="metric-badge">🔥</span>
                </div>
                <div class="metric-value">{result['p99']:.1f} °C</div>
                <div class="metric-sub">
                    Peak hotspot zone (99th percentile). Red on the map marks areas at or above {result['p95']:.1f} °C.
                </div>
            </div>
            <div class="metric-card" style="--accent: linear-gradient(90deg, #d9a441, #4ade80);">
                <div class="metric-top">
                    <span class="metric-label">Low Tree Cover Area</span>
                    <span class="metric-badge">🌿</span>
                </div>
                <div class="metric-value">{result['low_tree_pct']:.1f}%</div>
                <div class="metric-sub">
                    Share of land with minimal greenery (NDVI below {LOW_NDVI_THRESHOLD:.2f} — concrete, roads &amp; bare ground)
                </div>
            </div>
        </div>
        """
    )

    # Interactive map section
    _render_html('<div id="section-map" class="scroll-anchor"></div>')
    with st.container(border=True):
        map_head_col, map_toggle_col = st.columns([2.6, 1.0], vertical_alignment="center")
        with map_head_col:
            _render_html(
                """
                <div class="section-title">Interactive Heat &amp; Tree Cover Map</div>
                <div class="section-sub">
                    Use the layer toggle in the top-right corner of the map to switch between <strong>Surface Heat</strong> and <strong>Tree Cover (NDVI)</strong>. Click any numbered marker to inspect a priority spot.
                </div>
                """
            )
        with map_toggle_col:
            scroll_zoom_on = st.toggle(
                "Scroll-wheel zoom on map",
                value=False,
                help="Turn ON to zoom the map with your mouse wheel. Leave OFF so scrolling smoothly moves down the page.",
                key="map_scroll_zoom_toggle",
            )

        heat_map = build_heat_map(result, scroll_wheel_zoom=scroll_zoom_on)
        st_folium(
            heat_map,
            height=540,
            use_container_width=True,
            returned_objects=[],
            key=f"heat_map_{result['city']}_{result['radius_m']}_{result['date_label']}_{scroll_zoom_on}",
        )

        mid_temp = (result["p5"] + result["p95"]) / 2.0
        _render_html(
            f"""
            <div class="legend-grid">
                <div>
                    <div class="legend-title">Surface Heat Scale (Adaptive 5th–95th Percentile)</div>
                    <div class="legend-bar legend-bar-heat"></div>
                    <div class="legend-labels">
                        <span>{result['p5']:.1f} °C (Cooler)</span>
                        <span>{mid_temp:.1f} °C</span>
                        <span>{result['p95']:.1f} °C (Hotter)</span>
                    </div>
                </div>
                <div>
                    <div class="legend-title">Tree Cover Index (Sentinel-2 NDVI)</div>
                    <div class="legend-bar legend-bar-ndvi"></div>
                    <div class="legend-labels">
                        <span>0.0 (Bare / Built-up)</span>
                        <span>0.3 (Sparse)</span>
                        <span>0.6+ (Dense Trees)</span>
                    </div>
                </div>
            </div>
            """
        )

    # Compass zone breakdown (instant from sample_df)
    zones_df = _compute_compass_zones(
        result.get("sample_df", pd.DataFrame()), result["lat"], result["lon"], float(radius_km)
    )
    _render_html("<div style='height: 1.05rem'></div>")
    render_compass_zones(result, zones_df)

    _render_html("<div style='height: 1.05rem'></div>")
    render_analytics_section(result)

    _render_html("<div style='height: 1.05rem'></div>")
    render_cooling_simulator(result)

    _render_html("<div style='height: 1.05rem'></div>")
    render_city_comparison(result)

    _render_html("<div style='height: 1.05rem'></div>")
    trend_df = render_historical_trend(result)

    _render_html("<div style='height: 1.05rem'></div>")

    # Top 10 places to plant trees + CSV & Printable HTML/PDF Report export
    _render_html('<div id="section-top10" class="scroll-anchor"></div>')
    with st.container(border=True):
        _render_html(
            """
            <div class="section-title">Top 10 Places to Plant Trees</div>
            <div class="section-sub">
                Ranked by a combined priority score (<strong>60% high heat</strong> + <strong>40% low tree cover</strong>), spaced across the area and paired with suitable native shade trees.
            </div>
            """
        )
        render_top_spots_table(result["top_spots"])

        _render_html("<div style='height: 0.85rem'></div>")
        dl1, dl2, _ = st.columns([1.25, 1.35, 1.8])
        safe_slug = "".join(ch if ch.isalnum() else "_" for ch in str(result["city"]).lower()).strip("_") or "location"
        with dl1:
            if not result["top_spots"].empty:
                csv_data = result["top_spots"].to_csv(index=False).encode("utf-8")
                st.download_button(
                    label="Download Top 10 (CSV)",
                    data=csv_data,
                    file_name=f"{safe_slug}_top_10_tree_spots.csv",
                    mime="text/csv",
                    use_container_width=True,
                )
        with dl2:
            report_html = _generate_html_report(result, zones_df, trend_df).encode("utf-8")
            st.download_button(
                label="Export Printable Report (HTML / PDF)",
                data=report_html,
                file_name=f"{safe_slug}_heat_island_report.html",
                mime="text/html",
                use_container_width=True,
            )

    _render_html("<div style='height: 1.05rem'></div>")
    render_species_guide(result["city"])

    _render_html("<div style='height: 1.05rem'></div>")

    # Plain-English guide
    _render_html('<div id="section-guide" class="scroll-anchor"></div>')
    with st.container(border=True):
        _render_html(
            f"""
            <div class="section-title">How to read this map</div>
            <div class="section-sub">A quick guide in plain words</div>
            <div class="guide-grid">
                <div class="guide-item">
                    <div class="guide-item-title">🎨 Blue, yellow, and red colors</div>
                    <div class="guide-item-text">
                        <strong>Blue</strong> areas are the coolest parts—usually parks, tree-lined lanes, or edges near water.
                        <strong>Yellow</strong> areas are moderately warm.
                        <strong>Red</strong> areas are the hottest—often packed with asphalt roads, concrete buildings, metal roofs, or bare open ground.
                    </div>
                </div>
                <div class="guide-item">
                    <div class="guide-item-title">📏 Why the scale adjusts per city</div>
                    <div class="guide-item-text">
                        Every city heats up differently. Using {city_esc}'s own 5th percentile ({result['p5']:.1f} °C) to 95th percentile ({result['p95']:.1f} °C) ensures the colors always show real street-to-street differences instead of turning the entire city one flat color.
                    </div>
                </div>
                <div class="guide-item">
                    <div class="guide-item-title">🌳 Checking where trees are missing</div>
                    <div class="guide-item-text">
                        Open the layer box in the top-right corner of the map and turn on <strong>Tree Cover (NDVI)</strong>. Brown and tan spots have very little greenery, while darker green patches have healthy trees and parks. Planting trees where <strong>red heat</strong> and <strong>brown low-greenery</strong> overlap gives the biggest cooling benefit.
                    </div>
                </div>
                <div class="guide-item">
                    <div class="guide-item-title">☀️ Surface heat vs. weather app temperature</div>
                    <div class="guide-item-text">
                        These temperatures come from Landsat satellites measuring the heat of the <strong>ground, roads, and roofs</strong>—not the air temperature in the shade. On sunny summer mornings, rooftops and asphalt are naturally several degrees hotter than what a weather forecast reports.
                    </div>
                </div>
            </div>
            """
        )

    _render_html('<a class="back-to-top" href="#section-overview" aria-label="Scroll back to top">&uarr; Top</a>')


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------
def main() -> None:
    inject_styles()

    if "view" not in st.session_state:
        st.session_state["view"] = "landing"
    if "selected_city" not in st.session_state:
        st.session_state["selected_city"] = "Nashik"
    if "location_name" not in st.session_state:
        st.session_state["location_name"] = "Nashik"
    if "location_lat" not in st.session_state:
        st.session_state["location_lat"] = CITIES["Nashik"]["lat"]
    if "location_lon" not in st.session_state:
        st.session_state["location_lon"] = CITIES["Nashik"]["lon"]
    if "location_radius_km" not in st.session_state:
        st.session_state["location_radius_km"] = 10

    if st.session_state["view"] == "results":
        render_results(
            st.session_state["location_name"],
            float(st.session_state["location_lat"]),
            float(st.session_state["location_lon"]),
            int(st.session_state["location_radius_km"]),
        )
    else:
        render_landing()


if __name__ == "__main__":
    main()
