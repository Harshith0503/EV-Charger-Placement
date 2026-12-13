
import numpy as np
import pandas as pd

from modules.distance import DistanceCalculator


class FacilityOptimizer:

    def __init__(
        self,
        demand_points,
        candidate_sites,
        num_facilities=5,
        existing_facilities=None,
        max_distance_km=None
    ):

        self.demand = demand_points.copy()
        self.candidates = candidate_sites.copy()

        self.existing = (
            existing_facilities.copy()
            if existing_facilities is not None
            else pd.DataFrame(
                columns=["latitude", "longitude"]
            )
        )

        self.num_facilities = num_facilities
        self.max_distance_km = max_distance_km

        self.selected_sites = None
        self.objective_value = None

    def validate_data(self):

        required = ["latitude", "longitude"]

        for name, df in [
            ("Demand points", self.demand),
            ("Candidate sites", self.candidates)
        ]:

            if df.empty:
                raise ValueError(f"{name} dataset is empty.")

            if not all(col in df.columns for col in required):
                raise ValueError(
                    f"{name} must contain latitude and longitude."
                )

            if df[required].isna().any().any():
                raise ValueError(
                    f"{name} contains missing coordinates."
                )

        if self.num_facilities < 1:
            raise ValueError("Number of facilities must be at least 1.")

        if self.num_facilities > len(self.candidates):
            raise ValueError(
                "Requested facilities exceed available candidate sites."
            )

    def get_weights(self):

        if "weight" in self.demand.columns:
            weights = pd.to_numeric(
                self.demand["weight"],
                errors="coerce"
            ).fillna(1).to_numpy(dtype=float)
        else:
            weights = np.ones(len(self.demand))

        if np.any(weights < 0) or weights.sum() == 0:
            raise ValueError(
                "Demand weights must be non-negative "
                "and at least one must be positive."
            )

        return weights

    def calculate_distances(self, points, sites):

        return DistanceCalculator.haversine(
            points["latitude"].to_numpy()[:, np.newaxis],
            points["longitude"].to_numpy()[:, np.newaxis],
            sites["latitude"].to_numpy()[np.newaxis, :],
            sites["longitude"].to_numpy()[np.newaxis, :]
        )

    def optimize(self):

        self.validate_data()

        weights = self.get_weights()

        # Distances from demand points to candidate sites
        candidate_distances = self.calculate_distances(
            self.demand,
            self.candidates
        )

        # Start with existing facility coverage
        if not self.existing.empty:

            existing_distances = self.calculate_distances(
                self.demand,
                self.existing
            )

            nearest_distances = np.min(
                existing_distances,
                axis=1
            )

        else:

            nearest_distances = np.full(
                len(self.demand),
                np.inf
            )

        selected_indices = []
        available = set(range(len(self.candidates)))

        # Greedy facility selection
        for _ in range(self.num_facilities):

            best_index = None
            best_cost = np.inf

            for index in available:

                new_distances = np.minimum(
                    nearest_distances,
                    candidate_distances[:, index]
                )

                # Optional maximum service distance
                if self.max_distance_km is not None:

                    new_distances = np.minimum(
                        new_distances,
                        self.max_distance_km
                    )

                cost = np.sum(weights * new_distances)

                if cost < best_cost:

                    best_cost = cost
                    best_index = index

            if best_index is None:
                break

            selected_indices.append(best_index)

            nearest_distances = np.minimum(
                nearest_distances,
                candidate_distances[:, best_index]
            )

            available.remove(best_index)

        self.selected_sites = self.candidates.iloc[
            selected_indices
        ].copy()

        self.selected_sites.reset_index(drop=True, inplace=True)

        # Final coverage distances
        final_distances = nearest_distances.copy()

        if self.max_distance_km is not None:
            final_distances = np.minimum(
                final_distances,
                self.max_distance_km
            )

        self.demand["nearest_facility_distance_km"] = (
            final_distances
        )

        self.objective_value = float(
            np.sum(weights * final_distances)
        )

        print("\nGeoOpt optimization completed!")
        print(f"Facilities selected: {len(selected_indices)}")
        print(
            f"Weighted distance objective: "
            f"{self.objective_value:.2f}"
        )

        return self.selected_sites

    def get_results(self):

        if self.selected_sites is None:
            raise ValueError("Run optimize() first.")

        return {
            "selected_sites": self.selected_sites,
            "objective_value": self.objective_value,
            "demand_analysis": self.demand
        }
