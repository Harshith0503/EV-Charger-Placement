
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

DATA_PATH = (
    Path(__file__).resolve().parent
    / "data"
    / "locations.csv"
)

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

    required = [
        "name",
        "category",
        "latitude",
        "longitude"
    ]

    for column in required:
        if column not in df.columns:
            raise ValueError(
                f"Missing column: {column}"
            )

    df["latitude"] = pd.to_numeric(
        df["latitude"], errors="coerce"
    )

    df["longitude"] = pd.to_numeric(
        df["longitude"], errors="coerce"
    )

    df = df.dropna(
        subset=["latitude", "longitude"]
    )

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


# ---------------- SEPARATE DATASETS ----------------

existing = locations[
    locations["category"] == "EV Charging Station"
].copy()

demand = locations[
    locations["category"].isin(CANDIDATE_CATEGORIES)
].copy()

candidates = locations[
    locations["category"].isin(CANDIDATE_CATEGORIES)
].copy()

demand["weight"] = (
    demand["category"]
    .map(CATEGORY_WEIGHTS)
    .fillna(1)
)


# ---------------- SIDEBAR ----------------

st.sidebar.title("⚙️ Optimization Settings")

num_stations = st.sidebar.slider(
    "New charging stations",
    min_value=1,
    max_value=20,
    value=5
)

max_distance = st.sidebar.slider(
    "Maximum service-distance penalty (km)",
    min_value=1.0,
    max_value=20.0,
    value=5.0,
    step=0.5
)

st.sidebar.caption(
    "The distance setting caps the distance penalty. "
    "It does not guarantee complete coverage."
)

st.sidebar.divider()

st.sidebar.info(
    "Study area: Mangaluru"
)


# ---------------- KPI CARDS ----------------

st.subheader("📊 Infrastructure Overview")

c1, c2, c3, c4 = st.columns(4)

c1.metric(
    "Total Locations",
    len(locations)
)

c2.metric(
    "Existing EV Stations",
    len(existing)
)

c3.metric(
    "Demand Points",
    len(demand)
)

c4.metric(
    "Candidate Sites",
    len(candidates)
)

st.divider()


# ---------------- CATEGORY ANALYSIS ----------------

st.subheader("📍 Location Distribution")

st.bar_chart(
    locations["category"].value_counts()
)


# ---------------- MAP FUNCTION ----------------

def create_map(
    locations,
    existing,
    selected=None
):

    center = [
        locations["latitude"].mean(),
        locations["longitude"].mean()
    ]

    m = folium.Map(
        location=center,
        zoom_start=13,
        tiles="OpenStreetMap"
    )

    # Demand locations

    demand_layer = folium.FeatureGroup(
        name="Demand Locations"
    )

    for _, row in locations[
        locations["category"] != "EV Charging Station"
    ].iterrows():

        folium.CircleMarker(
            location=[
                row["latitude"],
                row["longitude"]
            ],
            radius=4,
            color="blue",
            fill=True,
            fill_opacity=0.6,
            popup=(
                f"{row['name']}<br>"
                f"{row['category']}"
            )
        ).add_to(demand_layer)

    demand_layer.add_to(m)

    # Existing EV stations

    existing_layer = folium.FeatureGroup(
        name="Existing EV Stations"
    )

    for _, row in existing.iterrows():

        folium.Marker(
            location=[
                row["latitude"],
                row["longitude"]
            ],
            popup=f"Existing EV Station: {row['name']}",
            icon=folium.Icon(
                color="green",
                icon="bolt",
                prefix="fa"
            )
        ).add_to(existing_layer)

    existing_layer.add_to(m)

    # Recommended locations

    if selected is not None:

        recommended_layer = folium.FeatureGroup(
            name="Recommended New Stations"
        )

        for index, row in selected.iterrows():

            folium.Marker(
                location=[
                    row["latitude"],
                    row["longitude"]
                ],
                popup=(
                    f"Recommended Station {index + 1}<br>"
                    f"Candidate: {row['name']}<br>"
                    f"Type: {row['category']}"
                ),
                icon=folium.Icon(
                    color="red",
                    icon="star"
                )
            ).add_to(recommended_layer)

        recommended_layer.add_to(m)

    folium.LayerControl().add_to(m)

    return m


# ---------------- INFRASTRUCTURE MAP ----------------

st.subheader("🗺️ Mangaluru EV Infrastructure Map")

infrastructure_map = create_map(
    locations,
    existing
)

st_folium(
    infrastructure_map,
    use_container_width=True,
    height=500,
    key="infrastructure_map"
)


# ---------------- OPTIMIZATION ----------------

st.divider()

st.subheader("🚀 Find Recommended Locations")

if candidates.empty or demand.empty:

    st.warning(
        "Insufficient candidate or demand data."
    )

elif st.button(
    "Run Optimization",
    type="primary",
    use_container_width=True
):

    if num_stations > len(candidates):

        st.error(
            "Requested stations exceed available candidate sites."
        )

    else:

        try:

            with st.spinner(
                "Calculating recommended locations..."
            ):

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

                st.session_state["demand_analysis"] = (
                    results["demand_analysis"]
                )

                st.session_state["objective"] = (
                    results["objective_value"]
                )

                st.session_state["optimized_count"] = (
                    num_stations
                )

            st.success("Optimization completed!")

        except Exception as error:

            st.error(f"Optimization failed: {error}")


# ---------------- DISPLAY RESULTS ----------------

if "selected_sites" in st.session_state:

    selected = st.session_state["selected_sites"]

    analyzed = st.session_state["demand_analysis"]

    st.divider()

    st.subheader("⭐ Recommended EV Charging Locations")

    st.metric(
        "Weighted Distance Objective",
        f"{st.session_state['objective']:.2f} weight × km"
    )

    st.dataframe(
        selected[
            [
                "name",
                "category",
                "latitude",
                "longitude"
            ]
        ],
        use_container_width=True,
        hide_index=True
    )

    st.subheader("🗺️ Optimized Infrastructure Map")

    optimized_map = create_map(
        locations,
        existing,
        selected
    )

    st_folium(
        optimized_map,
        use_container_width=True,
        height=550,
        key="optimized_map"
    )

    # Coverage analysis

    st.subheader("📈 Coverage Analysis")

    distances = analyzed[
        "nearest_facility_distance_km"
    ]

    a, b, c = st.columns(3)

    a.metric(
        "Average Distance",
        f"{distances.mean():.2f} km"
    )

    b.metric(
        "Within Distance Target",
        f"{(distances <= max_distance).sum()} / {len(distances)}"
    )

    c.metric(
        "Recommended Stations",
        len(selected)
    )

    st.caption(
        "Coverage uses straight-line distance, not road travel distance."
    )

    # Download

    st.download_button(
        "⬇️ Download Recommendations",
        data=selected.to_csv(index=False).encode("utf-8"),
        file_name="GeoOpt_Mangaluru_Recommendations.csv",
        mime="text/csv"
    )


# ---------------- FOOTER ----------------

st.divider()

st.caption(
    "GeoOpt | EV Charging Infrastructure Optimization | Mangaluru"
)
