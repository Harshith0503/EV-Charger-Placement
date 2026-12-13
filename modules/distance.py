import numpy as np
import pandas as pd


class DistanceCalculator:
    EARTH_RADIUS = 6371.0

    @staticmethod
    def haversine(lat1, lon1, lat2, lon2):
        #Convert degrees to radians
        lat1 = np.radians(lat1)
        lon1 = np.radians(lon1)
        lat2 = np.radians(lat2)
        lon2 = np.radians(lon2)
        #Difference in coordinates
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        #Haverine formula
        a = (
            np.sin(dlat / 2) ** 2
            + np.cos(lat1) * np.cos(lat2)
            * np.sin(dlon / 2) ** 2
        )
        c = 2 * np.arctan2(
            np.sqrt(a),
            np.sqrt(1 - a)
        )
        distance = DistanceCalculator.EARTH_RADIUS * c
        return distance

    @staticmethod
    def distance_matrix(locations):
        coordinates = locations[
            ["latitude", "longitude"]
        ].to_numpy()
        latitudes = coordinates[:, 0]
        longitudes = coordinates[:, 1]
        lat1 = latitudes[:, np.newaxis]
        lon1 = longitudes[:, np.newaxis]
        lat2 = latitudes[np.newaxis, :]
        lon2 = longitudes[np.newaxis, :]
        matrix = DistanceCalculator.haversine(
            lat1, lon1, lat2, lon2
        )
        return matrix

    @staticmethod
    def add_nearest_distance(locations):
        matrix = DistanceCalculator.distance_matrix(locations)
        matrix[matrix == 0] = np.inf
        nearest_distances = np.min(matrix, axis=1)
        result = locations.copy()
        result["nearest_distance_km"] = nearest_distances
        return result