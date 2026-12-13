import folium
import pandas as pd

from folium.plugins import MarkerCluster


class EVMapVisualizer:
    CATEGORY_COLORS = {
        "Petrol Pump": "orange",
        "EV Charging Station": "green",
        "Public Parking": "blue",
        "Educational Institution": "purple",
        "Shopping Mall": "red",
        "Market": "cadetblue",
        "Other": "gray"
    }

    @staticmethod
    def create_map(locations, selected_sites):
        #Calculate map center
        center_lat = locations["latitude"].mean()
        center_lon = locations["longitude"].mean()
        #Create map
        m = folium.Map(
            location=[center_lat, center_lon],
            zoom_start=13,
            tiles="OpenStreetMap"
        )
        #Demand locations layer
        demand_layer = folium.FeatureGroup(
            name="Demand locations"
        )
        cluster = MarkerCluster().add_to(demand_layer)
        for _, row in locations.iterrows():
            category = row["category"]
            color = EVMapVisualizer.CATEGORY_COLORS.get(
                category, "gray"
            )
            folium.CircleMarker(
                location=[
                    row["latitude"],
                    row["longitude"]
                ],
                radius=5,
                color=color,
                fill=True,
                fill_opacity=0.7,
                popup=f"""
                Name: {row['name']}<br>
                Category: {category}
                """
            ).add_to(cluster)
        demand_layer.add_to(m)
        # Existing EV charging stations
        existing_layer = folium.FeatureGroup(
            name="Existing EV Stations"
        )
        existing = locations[
            locations["category"] == "EV Charging Station"
        ]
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
        recommended_layer = folium.FeatureGroup(
            name="Recommended EV Stations"
        )

        for index, row in selected_sites.iterrows():
            folium.Marker(
                location=[
                    row["latitude"],
                    row["longitude"]
                ],
                popup=f"""
                Recommended Station {index + 1}<br>
                Location: {row['name']}<br>
                Category: {row['category']}
                """,
                icon=folium.Icon(
                    color="red",
                    icon="star",
                    prefix="fa"
                )
            ).add_to(recommended_layer)
        recommended_layer.add_to(m)
        # Layer controls
        folium.LayerControl().add_to(m)
        return m

    @staticmethod
    def save_map(map_object):
        output_path = "data/ev_chargeopt_map.html"
        map_object.save(output_path)
        print(f"Map saved to {output_path}")