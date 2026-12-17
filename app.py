import streamlit as st
import pandas as pd
import folium

from pathlib import Path
from streamlit_folium import st_folium

from modules.optimizer import FacilityOptimizer


# ---------------- CONFIGURATION ----------------

st.set_page_config(
    page_title="GeoOpt | Mangaluru",
    page_icon="⚡",
    layout="wide"
)

DATA_PATH = Path(__file__).resolve().parent / "data" / "locations.csv"

# Demand proxies and candidate eligibility are deliberately separated.
# These are modelling assumptions, not confirmed site permissions.
DEMAND_WEIGHTS = {
    "Shopping Mall": 4,
    "Market": 4,
    "Educational Institution": 3
}
DEMAND_CATEGORIES = list(DEMAND_WEIGHTS.keys())
CANDIDATE_CATEGORIES = ["Public Parking", "Petrol Pump"]


# ---------------- HEADER ----------------

st.markdown("""
<h1 style="color:#16A085;">⚡ GeoOpt</h1>
<h4>EV Charging Station Location Optimizer</h4>
<p>Mangaluru, Karnataka, India</p>
""", unsafe_allow_html=True)
st.divider()


# ---------------- LOAD DATA ----------------

@st.cache_data
def load_data():
    df = pd.read_csv(DATA_PATH)
    required = ["name", "category", "latitude", "longitude"]

    for column in required:
        if column not in df.columns:
            raise ValueError(f"Missing column: {column}")

    df["latitude"] = pd.to_numeric(df["latitude"], errors="coerce")
    df["longitude"] = pd.to_numeric(df["longitude"], errors="coerce")
    df = df.dropna(subset=["latitude", "longitude"])
    df = df[
        df["latitude"].between(12.82, 12.99)
        & df["longitude"].between(74.78, 74.91)
    ]
    return df.reset_index(drop=True)


try:
    locations = load_data()
except Exception as error:
    st.error(f"Could not load location data: {error}")
    st.stop()

if locations.empty:
    st.error("No valid Mangaluru location data found.")
    st.stop()


# ---------------- DISTINCT MODEL INPUTS ----------------

existing = locations[
    locations["category"] == "EV Charging Station"
].copy()

# Demand proxies represent destinations/activities that may generate
# charging interest. They are not measured EV trips or charging sessions.
demand = locations[
    locations["category"].isin(DEMAND_CATEGORIES)
].copy()
demand["weight"] = demand["category"].map(DEMAND_WEIGHTS).astype(float)

# Candidate sites are restricted to mapped parking areas and petrol pumps.
# OSM presence alone does not prove land ownership, access, electrical
# capacity, available space, or permission to install a charger.
candidates = locations[
    locations["category"].isin(CANDIDATE_CATEGORIES)
].copy()
candidates["candidate_basis"] = candidates["category"].map({
    "Public Parking": "Mapped public parking location",
    "Petrol Pump": "Mapped petrol pump location"
})
candidates["feasibility_status"] = "Unverified - field assessment required"

# Guard against accidental reuse of the same OSM feature in both inputs.
identity_columns = ["osm_type", "osm_id"]
if all(column in demand.columns and column in candidates.columns
       for column in identity_columns):
    demand_ids = set(
        zip(demand["osm_type"].astype(str), demand["osm_id"].astype(str))
    )
    candidate_ids = set(
        zip(candidates["osm_type"].astype(str), candidates["osm_id"].astype(str))
    )
    overlap = demand_ids.intersection(candidate_ids)
    if overlap:
        st.error(
            f"Data preparation error: {len(overlap)} OSM features appear "
            "in both demand and candidate datasets."
        )
        st.stop()


# ---------------- SIDEBAR ----------------

st.sidebar.title("⚙️ Optimization Settings")
num_stations = st.sidebar.slider(
    "New charging stations", min_value=1, max_value=20, value=5
)
max_distance = st.sidebar.slider(
    "Maximum service-distance penalty (km)",
    min_value=1.0, max_value=20.0, value=5.0, step=0.5
)
st.sidebar.caption(
    "This caps the distance penalty in the objective function. "
    "It does not guarantee that every demand point is within this distance."
)
st.sidebar.divider()
st.sidebar.info("Study area: Mangaluru")


# ---------------- INFRASTRUCTURE OVERVIEW ----------------

st.subheader("📊 Infrastructure Overview")
c1, c2, c3, c4 = st.columns(4)
c1.metric("Total Mapped Locations", len(locations))
c2.metric("Existing EV Stations", len(existing))
c3.metric("Demand Proxies", len(demand))
c4.metric("Candidate Sites", len(candidates))
st.caption(
    "Demand proxies are weighted POIs (schools, markets and malls). "
    "Candidate sites are mapped public parking areas and petrol pumps. "
    "Neither represents measured charging demand or confirmed installation permission."
)
st.divider()


# ---------------- CATEGORY ANALYSIS ----------------

st.subheader("📍 Location Distribution")
st.bar_chart(locations["category"].value_counts())


# ---------------- MAP FUNCTION ----------------

def create_map(locations, existing, demand, candidates, selected=None):
    center = [locations["latitude"].mean(), locations["longitude"].mean()]
    m = folium.Map(location=center, zoom_start=13, tiles="OpenStreetMap")

    demand_layer = folium.FeatureGroup(name="Demand proxy locations")
    for _, row in demand.iterrows():
        folium.CircleMarker(
            location=[row["latitude"], row["longitude"]],
            radius=4,
            color="blue",
            fill=True,
            fill_opacity=0.6,
            popup=f"Demand proxy: {row['name']}<br>{row['category']}"
        ).add_to(demand_layer)
    demand_layer.add_to(m)

    candidate_layer = folium.FeatureGroup(name="Potential candidate sites")
    for _, row in candidates.iterrows():
        folium.CircleMarker(
            location=[row["latitude"], row["longitude"]],
            radius=5,
            color="orange",
            fill=True,
            fill_opacity=0.65,
            popup=(
                f"Potential candidate: {row['name']}<br>"
                f"{row['category']}<br>"
                "Feasibility: unverified"
            )
        ).add_to(candidate_layer)
    candidate_layer.add_to(m)

    existing_layer = folium.FeatureGroup(name="Existing EV stations")
    for _, row in existing.iterrows():
        folium.Marker(
            location=[row["latitude"], row["longitude"]],
            popup=f"Existing EV Station: {row['name']}",
            icon=folium.Icon(color="green", icon="bolt", prefix="fa")
        ).add_to(existing_layer)
    existing_layer.add_to(m)

    if selected is not None:
        recommended_layer = folium.FeatureGroup(name="Recommended new stations")
        for index, row in selected.iterrows():
            folium.Marker(
                location=[row["latitude"], row["longitude"]],
                popup=(
                    f"Recommended Station {index + 1}<br>"
                    f"Candidate: {row['name']}<br>"
                    f"Type: {row['category']}<br>"
                    "Recommendation is model-based; feasibility unverified."
                ),
                icon=folium.Icon(color="red", icon="star")
            ).add_to(recommended_layer)
        recommended_layer.add_to(m)

    folium.LayerControl().add_to(m)
    return m


# ---------------- INFRASTRUCTURE MAP ----------------

st.subheader("🗺️ Mangaluru EV Infrastructure Map")
st_folium(
    create_map(locations, existing, demand, candidates),
    use_container_width=True,
    height=520,
    key="infrastructure_map"
)


# ---------------- OPTIMIZATION ----------------

st.divider()
st.subheader("🚀 Find Recommended Locations")

if candidates.empty or demand.empty:
    st.warning(
        "Insufficient data. The model requires at least one demand proxy "
        "and one candidate site."
    )
elif st.button("Run Optimization", type="primary", use_container_width=True):
    if num_stations > len(candidates):
        st.error(
            f"Only {len(candidates)} candidate sites are available, "
            f"but {num_stations} were requested."
        )
    else:
        try:
            with st.spinner("Calculating recommended locations..."):
                optimizer = FacilityOptimizer(
                    demand_points=demand,
                    candidate_sites=candidates,
                    existing_facilities=existing,
                    num_facilities=num_stations,
                    max_distance_km=max_distance
                )
                selected = optimizer.optimize()
                results = optimizer.get_results()

                st.session_state["selected_sites"] = selected
                st.session_state["demand_analysis"] = results["demand_analysis"]
                st.session_state["objective"] = results["objective_value"]
                st.session_state["baseline_objective"] = (
                    results["baseline_objective_value"]
                )
                st.session_state["distance_threshold"] = max_distance

            st.success("Optimization completed!")
        except Exception as error:
            st.error(f"Optimization failed: {error}")


# ---------------- DISPLAY RESULTS ----------------

if "selected_sites" in st.session_state:
    selected = st.session_state["selected_sites"]
    analyzed = st.session_state["demand_analysis"]
    threshold = st.session_state["distance_threshold"]

    st.divider()
    st.subheader("⭐ Recommended EV Charging Locations")

    objective_col, baseline_col, reduction_col = st.columns(3)
    objective_col.metric(
        "Optimized Weighted Objective",
        f"{st.session_state['objective']:.2f} weight × km"
    )
    baseline_col.metric(
        "Existing-Infrastructure Baseline",
        f"{st.session_state['baseline_objective']:.2f} weight × km"
    )

    baseline_obj = st.session_state["baseline_objective"]
    optimized_obj = st.session_state["objective"]
    if baseline_obj > 0 and pd.notna(baseline_obj):
        reduction = (baseline_obj - optimized_obj) / baseline_obj * 100
        reduction_col.metric("Objective Reduction", f"{reduction:.1f}%")
    else:
        reduction_col.metric("Objective Reduction", "N/A")

    st.dataframe(
        selected[
            [
                "name", "category", "latitude", "longitude",
                "candidate_basis", "feasibility_status"
            ]
        ],
        use_container_width=True,
        hide_index=True
    )

    st.info(
        "Why are these locations eligible? The current prototype considers "
        "OSM-mapped public parking areas and petrol pumps as candidate locations. "
        "This is an initial screening rule, not proof that a site can host a charger."
    )

    st.subheader("🗺️ Optimized Infrastructure Map")
    st_folium(
        create_map(locations, existing, demand, candidates, selected),
        use_container_width=True,
        height=550,
        key="optimized_map"
    )

    st.subheader("📈 Coverage Analysis")
    actual_distances = analyzed["nearest_facility_distance_km"]
    baseline_distances = analyzed["baseline_nearest_distance_km"]

    within_after = int((actual_distances <= threshold).sum())
    within_before = int((baseline_distances <= threshold).sum())
    average_after = float(actual_distances.mean())
    average_before = float(baseline_distances.mean())

    a, b, c = st.columns(3)
    a.metric(
        "Average Distance After",
        f"{average_after:.2f} km",
        delta=f"{average_after - average_before:.2f} km vs. baseline",
        delta_color="inverse"
    )
    b.metric(
        f"Demand Proxies Within {threshold:g} km",
        f"{within_after} / {len(actual_distances)}",
        delta=f"{within_after - within_before:+d} vs. baseline"
    )
    c.metric("New Stations Selected", len(selected))

    st.caption(
        "Distances are straight-line Haversine distances, not road travel distances. "
        "The objective uses capped distance penalties; coverage figures use actual "
        "uncapped distances. Demand points are weighted POI proxies."
    )

    st.download_button(
        "⬇️ Download Recommendations",
        data=selected.to_csv(index=False).encode("utf-8"),
        file_name="GeoOpt_Mangaluru_Recommendations.csv",
        mime="text/csv"
    )


# ---------------- FOOTER ----------------

st.divider()
st.caption("GeoOpt | EV Charging Infrastructure Optimization | Mangaluru")
