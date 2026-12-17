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

CATEGORY_WEIGHTS = {
    "Petrol Pump": 5,
    "Public Parking": 5,
    "Shopping Mall": 4,
    "Market": 4,
    "Educational Institution": 3
}
CANDIDATE_CATEGORIES = list(CATEGORY_WEIGHTS.keys())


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


# ---------------- DATASETS ----------------
# Current prototype uses weighted points of interest as demand proxies.
# The same POI records are also candidate sites; these are not yet
# independently sourced datasets, so interpret results accordingly.

existing = locations[
    locations["category"] == "EV Charging Station"
].copy()

demand = locations[
    locations["category"].isin(CANDIDATE_CATEGORIES)
].copy()

candidates = locations[
    locations["category"].isin(CANDIDATE_CATEGORIES)
].copy()

demand["weight"] = demand["category"].map(CATEGORY_WEIGHTS).fillna(1)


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


# ---------------- KPI CARDS ----------------

st.subheader("📊 Infrastructure Overview")
c1, c2, c3, c4 = st.columns(4)
c1.metric("Total Locations", len(locations))
c2.metric("Existing EV Stations", len(existing))
c3.metric("Demand Proxies", len(demand))
c4.metric("Candidate Sites", len(candidates))
st.caption(
    "Demand proxies are weighted points of interest, not measured EV charging demand."
)
st.divider()


# ---------------- CATEGORY ANALYSIS ----------------

st.subheader("📍 Location Distribution")
st.bar_chart(locations["category"].value_counts())


# ---------------- MAP FUNCTION ----------------

def create_map(locations, existing, selected=None):
    center = [locations["latitude"].mean(), locations["longitude"].mean()]
    m = folium.Map(location=center, zoom_start=13, tiles="OpenStreetMap")

    demand_layer = folium.FeatureGroup(name="Points of Interest")
    for _, row in locations[
        locations["category"] != "EV Charging Station"
    ].iterrows():
        folium.CircleMarker(
            location=[row["latitude"], row["longitude"]],
            radius=4,
            color="blue",
            fill=True,
            fill_opacity=0.6,
            popup=f"{row['name']}<br>{row['category']}"
        ).add_to(demand_layer)
    demand_layer.add_to(m)

    existing_layer = folium.FeatureGroup(name="Existing EV Stations")
    for _, row in existing.iterrows():
        folium.Marker(
            location=[row["latitude"], row["longitude"]],
            popup=f"Existing EV Station: {row['name']}",
            icon=folium.Icon(color="green", icon="bolt", prefix="fa")
        ).add_to(existing_layer)
    existing_layer.add_to(m)

    if selected is not None:
        recommended_layer = folium.FeatureGroup(name="Recommended New Stations")
        for index, row in selected.iterrows():
            folium.Marker(
                location=[row["latitude"], row["longitude"]],
                popup=(
                    f"Recommended Station {index + 1}<br>"
                    f"Candidate: {row['name']}<br>"
                    f"Type: {row['category']}"
                ),
                icon=folium.Icon(color="red", icon="star")
            ).add_to(recommended_layer)
        recommended_layer.add_to(m)

    folium.LayerControl().add_to(m)
    return m


# ---------------- INFRASTRUCTURE MAP ----------------

st.subheader("🗺️ Mangaluru EV Infrastructure Map")
st_folium(
    create_map(locations, existing),
    use_container_width=True,
    height=500,
    key="infrastructure_map"
)


# ---------------- OPTIMIZATION ----------------

st.divider()
st.subheader("🚀 Find Recommended Locations")

if candidates.empty or demand.empty:
    st.warning("Insufficient candidate or demand data.")
elif st.button("Run Optimization", type="primary", use_container_width=True):
    if num_stations > len(candidates):
        st.error("Requested stations exceed available candidate sites.")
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
                st.session_state["baseline_objective"] = results[
                    "baseline_objective_value"
                ]
                st.session_state["optimized_count"] = len(selected)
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
        selected[["name", "category", "latitude", "longitude"]],
        use_container_width=True,
        hide_index=True
    )

    st.subheader("🗺️ Optimized Infrastructure Map")
    st_folium(
        create_map(locations, existing, selected),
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
