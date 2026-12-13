
import requests
import pandas as pd
import time
from pathlib import Path


class OSMDataCollector:

    OVERPASS_URL = "https://maps.mail.ru/osm/tools/overpass/api/interpreter"

    SOUTH = 12.82
    WEST = 74.78
    NORTH = 12.99
    EAST = 74.91

    CATEGORIES = {
        "Petrol Pump": [("amenity", "fuel")],
        "EV Charging Station": [("amenity", "charging_station")],
        "Public Parking": [("amenity", "parking")],
        "Educational Institution": [
            ("amenity", "school"),
            ("amenity", "university"),
            ("amenity", "college")
        ],
        "Shopping Mall": [("shop", "mall")],
        "Market": [("amenity", "marketplace")]
    }

    def __init__(self):
        self.locations = []

    def build_query(self):

        filters = []

        for category_tags in self.CATEGORIES.values():

            for key, value in category_tags:

                for object_type in ["node", "way", "relation"]:

                    filters.append(
                        f'{object_type}["{key}"="{value}"]'
                        f'({self.SOUTH},{self.WEST},'
                        f'{self.NORTH},{self.EAST});'
                    )

        return f"""
        [out:json][timeout:120];
        (
            {"".join(filters)}
        );
        out center tags;
        """

    def get_category(self, tags):

        for category, category_tags in self.CATEGORIES.items():

            for key, value in category_tags:

                if tags.get(key) == value:
                    return category

        return "Other"

    def fetch_data(self):

        query = self.build_query()

        endpoints = [
            self.OVERPASS_URL,
            "https://overpass.private.coffee/api/interpreter",
            "https://overpass-api.de/api/interpreter"
        ]

        for endpoint in endpoints:

            for attempt in range(3):

                try:

                    print(f"Connecting to {endpoint}")
                    print(f"Attempt {attempt + 1}/3")

                    response = requests.post(
                        endpoint,
                        data={"data": query},
                        headers={"User-Agent": "GeoOpt/1.0"},
                        timeout=150
                    )

                    response.raise_for_status()

                    data = response.json()

                    if data.get("remark"):
                        raise RuntimeError(data["remark"])

                    self.locations = []

                    for item in data.get("elements", []):

                        tags = item.get("tags", {})

                        if "lat" in item:

                            lat = item["lat"]
                            lon = item["lon"]

                        elif "center" in item:

                            lat = item["center"]["lat"]
                            lon = item["center"]["lon"]

                        else:
                            continue

                        self.locations.append({
                            "name": tags.get("name", "Unnamed"),
                            "category": self.get_category(tags),
                            "latitude": lat,
                            "longitude": lon,
                            "osm_id": item["id"],
                            "osm_type": item["type"]
                        })

                    df = pd.DataFrame(self.locations)

                    if not df.empty:
                        df = df.drop_duplicates(
                            subset=["osm_type", "osm_id"]
                        )

                    print(
                        f"Successfully collected {len(df)} locations."
                    )

                    return df

                except (
                    requests.RequestException,
                    RuntimeError
                ) as error:

                    print(f"Request failed: {error}")

                    if attempt < 2:
                        wait = 5 * (2 ** attempt)
                        time.sleep(wait)

            print("Trying another Overpass server...")

        raise RuntimeError(
            "All Overpass servers failed. Try again later."
        )

    def save_data(self, df):

        output = (
            Path(__file__).resolve().parent.parent
            / "data"
            / "locations.csv"
        )

        output.parent.mkdir(parents=True, exist_ok=True)

        df.to_csv(output, index=False)

        print(f"Saved data to {output}")


if __name__ == "__main__":

    collector = OSMDataCollector()

    df = collector.fetch_data()

    if not df.empty:

        collector.save_data(df)

        print("\nCategory Summary:")
        print(df["category"].value_counts())

    else:
        print("No locations found.")
